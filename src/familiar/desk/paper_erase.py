"""Explicit, read-only by default inventory of a withdrawn document's copies."""

import json
import os
import re
from contextlib import nullcontext
from hashlib import sha256 as text_hash
from pathlib import Path

from familiar.checks.engine import load, record_path, record_paths
from familiar.instance.paper_withdrawals import rows
from familiar.instance.subjects import explicit_subjects
from familiar.instance.writer import _desk_lock, _replace_input, desk_cloud, encode
from familiar.reader.assets import contained, sha256
from familiar.reader.scans import CaptureReference, candidates, capture_path

from .model import output
from .papers import lock, paper, save


def existing(reference, *instances):
    """Resolve a declared locator through the working and serving instances."""
    for instance in instances:
        path = capture_path(instance, reference)
        if path and path.is_file():
            return path
    return None


def nodes(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from nodes(child)


def original_paths(instance, active, graph, record, aliases):
    paths = {path for ref in candidates(record, all_references=True)
             if (path := existing(ref, instance, active))}
    for key in aliases:
        local = graph.get('sources', {}).get(key, {}).get('local')
        if local and (path := existing(CaptureReference(local), instance, active)):
            paths.add(path)
    assets = {node['asset'] for node in nodes(graph) if isinstance(node.get('asset'), str)
              and any(isinstance(node.get(key), str) and node[key] in aliases for key in ('record', 'sourceSid', 'sid'))}
    assets.update(key for key in aliases if key.startswith('/'))
    for family in (instance, active):
        base = family.path('media')
        for item in load(base / 'manifest.json', {}).get('assets', []):
            origin = item.get('origin')
            rid = origin.get('record') if isinstance(origin, dict) else None
            export = '/' + item['export']
            if rid in aliases or item.get('source_id') in aliases or export in assets:
                assets.add(export)
                path = contained(base, item['file'])
                if path.is_file():
                    paths.add(path)
    for path in paths:
        for family in (instance, active):
            if path.is_relative_to(family.root):
                parts = path.relative_to(family.root).parts
                if {'.git', '.secrets'} & set(parts):
                    raise ValueError('Paper locator points at a protected folder')
    return paths, assets


def shared_paths(instance, active, rid, originals):
    """A numbered page may point at a PDF held for another paper as well."""
    shared = set()
    if originals:
        for key, file in record_paths(active).items():
            if key != rid:
                for ref in candidates(load(file, {}), all_references=True):
                    if (path := existing(ref, instance, active)) in originals:
                        shared.add(path)
    return shared


def family_files(root, *, skip=()):
    """Walk physical files only, with each declared storage root visited once."""
    for folder, directories, names in os.walk(root, followlinks=False):
        base = Path(folder)
        directories[:] = [name for name in directories if name != '.git'
                          and base / name not in skip
                          and not (base / name).is_symlink() and not (base / name).is_junction()]
        for name in names:
            path = base / name
            if not path.is_symlink() and path.is_file():
                yield path


def archive_roots(instance, active):
    roots = {host.path('originals').resolve() for host in (instance, active)}
    return {path for path in roots if not any(path != root and path.is_relative_to(root) for root in roots)}


def archive_copies(roots, sizes, digests):
    if not sizes or not digests:
        return {}
    found = {}
    for root in roots:
        for path in family_files(root):
            if path.stat().st_size in sizes and (digest := sha256(path)) in digests:
                found[path] = digest
    return found


def inventory(instance, active, graph, rid, record, aliases, previous):
    originals, assets = original_paths(instance, active, graph, record, aliases)
    shared = shared_paths(instance, active, rid, originals)
    found = {path: sha256(path) for path in originals}
    sizes = {path.stat().st_size for path in found} | set(previous.get('sizes', []))
    digests = set(found.values()) | set(previous.get('sha256', []))
    prefixes = tuple(digest[:20] + '-' for digest in digests)
    scan_name = re.compile(r'^([0-9a-f]{20})-([0-9a-f]{64})(?:-thumb)?\.(?:jpg|pdf)$')
    pages = {text_hash(sid.encode()).hexdigest()[:20] for sid in aliases}
    roots = {instance.root, instance.path('state'), active.path('state'), output(instance)}
    roots = {path for path in roots if not any(path != root and path.is_relative_to(root) for root in roots)}
    archives = archive_roots(instance, active)
    generated = (output(instance), instance._inside('.secrets/desk-reader-cache'),
                 instance.path('state'), active.path('state'), instance.path('export'), instance.path('build'))
    record_files = {file for host in (instance, active) if (file := record_path(host, rid)).is_file()}
    record_hashes = {sha256(file) for file in record_files}
    for path in (path for root in roots if root not in archives for path in family_files(root, skip=archives)):
        is_output = any(path.is_relative_to(root) for root in generated) and (
            instance.root == active.root or not path.is_relative_to(active.root)
            or path.is_relative_to(active.path('state')))
        if is_output and path.parent.name == 'sources' and path.name.split('.')[0] in pages:
            found[path] = sha256(path)
        elif is_output and prefixes and path.name.startswith(prefixes) and scan_name.fullmatch(path.name):
            digest = found[path] = sha256(path)
            digests.add(digest)
            sizes.add(path.stat().st_size)
        elif is_output and path.name == 'graph.json':
            data = load(path, {})
            if aliases.intersection(data.get('sources', {})):
                # The parts a page reads were made from this graph and tell the same paper.
                for file in (path, *path.parent.glob('graph/*.json')):
                    found[file] = sha256(file)
        elif is_output and path not in record_files and path.name == rid + '.json' and record_hashes:
            if (digest := sha256(path)) in record_hashes:
                found[path] = digest
        elif path.suffix not in {'.json', '.jsonl', '.toml', '.txt', '.md', '.html'} and (
                path.name in digests or path.stat().st_size in sizes):
            if (digest := sha256(path)) in digests:
                found[path] = digest
    # A cached rendered page is JSON-wrapped. Recognize only the private document renderer's output.
    markers = tuple(f'data-paper-removal=\\"{sid}\\"'.encode() for sid in aliases)
    cache_dirs = {host.path('state') / 'build-cache' for host in (instance, active)}
    for cache in cache_dirs:
        for path in (cache / 'objects').glob('*.json'):
            raw = path.read_bytes()
            if b'document-page' in raw and any(marker in raw for marker in markers):
                found[path] = sha256(path)
        for path in (cache / 'scans').glob('*.ref'):
            if path.read_text(encoding='ascii', errors='replace') in digests:
                found[path] = sha256(path)
    protected = {found[path] for path in shared}
    kept = {path for path, digest in found.items() if digest in protected}
    archived = archive_copies(archives, sizes, digests)
    archived.update({path: digest for path, digest in found.items()
                     if any(path.is_relative_to(root) for root in archives)})
    return found | archived, digests, sizes, assets, kept - archived.keys(), archived


def redact_record(record, rid):
    return {key: record[key] for key in ('kind', 'language', 'fictional', 'privacy', 'place_scope')
            if key in record} | {'id': rid, 'title': 'Withdrawn paper', 'subjects': explicit_subjects(record),
                                 'source': {}, 'fields': {}, 'erased': True}


def erase(instance, ident, *, apply=False):
    with (desk_cloud(instance, 'desk paper erase') if apply else nullcontext()):
        with (lock(instance) if apply else nullcontext()):
            active, graph, rid, record, aliases = paper(instance, ident)
            decisions = rows(instance)
            previous = decisions.get(rid, {})
            if apply and not previous:
                raise ValueError('Withdraw the paper first')
            cache_lock = active.path('state') / 'build-cache/.publish.lock'
            with (_desk_lock(cache_lock, 'desk paper erase') if apply else nullcontext()):
                return _erase(instance, active, graph, rid, record, aliases, decisions, previous, apply)


def _erase(instance, active, graph, rid, record, aliases, decisions, previous, apply):
    found, digests, sizes, assets, kept, archived = inventory(instance, active, graph, rid, record, aliases, previous)
    if not previous and not found and not record:
        raise ValueError('No paper bytes located')
    current = record_path(instance, rid)
    if not current.is_file():
        current = None
    elif any(current.resolve().is_relative_to(root) for root in archive_roots(instance, active)):
        archived[current] = sha256(current)
        current = None
    expected_record = sha256(current) if current and apply else None
    removed, failed = [], []
    if apply:
        decisions[rid] = previous | {'erased': True, 'sha256': sorted(digests), 'sizes': sorted(sizes),
                                     'assets': sorted(assets | set(previous.get('assets', []))),
                                     'aliases': sorted(aliases)}
        save(instance, decisions)
        for path, digest in sorted(found.items()):
            if path in kept or path in archived:
                continue
            try:
                if path.resolve(strict=True) != path or sha256(path) != digest:
                    raise ValueError('file changed after inventory')
                path.unlink()
                removed.append(str(path))
            except (OSError, ValueError) as error:
                failed.append({'path': str(path), 'reason': str(error)})
        if current and not failed and (stub := redact_record(record, rid)) != record:
            try:
                if current.resolve(strict=True) != current or sha256(current) != expected_record:
                    raise ValueError('record changed after inventory')
                _replace_input(current, encode(stub))
                removed.append(str(current) + ' (reading replaced by an ID stub)')
            except (OSError, ValueError) as error:
                failed.append({'path': str(current), 'reason': str(error)})
    return {'state': ('incomplete' if failed or kept else 'erased') if apply else 'dry-run', 'paper': rid,
            'withdrawn': bool(previous), 'found': [str(path) for path in sorted(found)],
            'reading': str(current) if current else None, 'removed': removed, 'failed': failed,
            'shared_kept': [str(path) for path in sorted(kept)],
            'archive_kept': [str(path) for path in sorted(archived)],
            'outside': {
                'published site': 'desk publish --build removes current delivery objects and invalidates the CDN',
                'Git history, if tracked': 'git log --all -- <relative paths>; owner may use git filter-repo on a separate copy',
                'other backups or old bucket versions': 'search owner backups and the bucket version list; remove the matching copies there',
            }}
