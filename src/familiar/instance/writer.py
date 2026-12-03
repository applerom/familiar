# START_MODULE_CONTRACT: MOD-FAMILY-WRITER
# PURPOSE: Own engine filesystem mutation, staged item validation and checked atomic generations.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - generation permission checks resolve merged person references [review: engine lead]
# - engine modules cannot write around this component [review: engine lead]
# - upload staging excludes owner correspondence for shared login; loopback feedback origin is explicit [review: engine lead]
# - single-file correspondence edits validate under a lock and replace only the letter [review: engine lead]
# - carrying over relative letters verifies the source and rolls back both sides of an interrupted in-process move [review: engine lead]
# - unadopted collector records and journals never enter output snapshots; selected-input race rejection remains complete [review: engine lead]
# - studio import binds one feed and its tree and paper dependencies across the staged save [review: engine lead]
# - unit translation saves replace one table atomically under the same lock as studio import [review: engine lead]
# - changed inputs cannot commit a clean generation [review: engine lead]
# - saved photo restoration versions are append-only across family transactions [review: engine lead]
# - a pinned reader snapshot is invalidated by input additions, removals or metadata changes [review: engine lead]
# - absent or invalid-name dependencies stay absent in snapshots and watches until a real input appears [test: tests/journeys/test_installed_engine.py::test_installed_engine]
# - an edited index record binds the presence of its saved result even before it is adopted [review: engine lead]
# - private diagnostics cannot alias declared family inputs [review: engine lead]
# - release provenance is stored only under the instance's work directory [review: engine lead]
# - competing publishers refuse clearly and can retry without corrupting generations [review: engine lead]
# - desk news compares the checked graph of the last successful build while replacing that edition under the same lock [review: engine lead]
# - desk cloud locks are kernel-owned; transition intent is atomic non-data bookkeeping under .state [review: engine lead]
# - generated output is withdrawn on a living correction in public output [review: engine lead]
# - desk cache integrity and metadata-bound media reuse are checked here; a cache never supplies public publication authority [test: tests/journeys/test_installed_engine.py::test_installed_engine]
# - completed desks retain only the cache used for the delivery; an aborted build never sweeps its predecessor [test: tests/journeys/test_installed_engine.py::test_installed_engine]
# - build-local input projections bind file identity and metadata; referenced paths are resolved again by each dependency check [review: engine lead]
# - a search journal carry-over changes only paths.searches and keeps the race and input checks while old row flaws do not stop it [review: engine lead]
# - standalone demo desks require a fictional family and an empty output, retaining the checked reader and host decision [review: engine lead]
# - an access-ledger verdict rewrites that file alone, under a lock and by atomic replacement [review: engine lead]
# - an amendment proposal writes its own file alone; envelopes that answer proposals are tree inputs [review: engine lead]
# CHANGES_WITH:
# - MOD-FAMILY-GATE
# - MOD-OUTPUT-REVIEW
# - MOD-READER-BOOK (flat print artifacts consume a sealed reader directly)
# - docs/gate.md
# :END_MODULE_CONTRACT
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import time
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from familiar.instance.research_forms import PREVIEW

from .gate import boundary
from .model import DEFAULTS, Instance

_REAPED = set()
_SNAPSHOT_LEASE = 'familiar-snapshot-v1'
_BUILD_CACHE = ContextVar('familiar_build_cache', default=None)
_SELECTED_ROOTS = {'captures', 'originals', 'imports', 'media', 'media_archive', 'records', 'searches'}


def _metadata(path, info=None):
    info = path.stat() if info is None else info
    # No change time: a hard link the build makes changes it on POSIX, and the
    # build would then take its own work for a changed source.
    return [info.st_size, info.st_mtime_ns, info.st_ino]


@dataclass(frozen=True)
class StoredFile:
    """Writer-verified immutable cache payload; consumers never open its body."""
    path: Path
    digest: str
    metadata: list


def content_digest(value):
    if isinstance(value, StoredFile):
        before = value.metadata
        after = _metadata(value.path)
        if after != before:
            # POSIX updates ctime when a hard link is added or removed.
            if after[:2] != before[:2] or after[3] != before[3] or input_digest(value.path) != value.digest:
                raise ValueError('cached payload changed during build')
        return value.digest
    return hashlib.sha256(value).hexdigest()


def semantic_digest(value):
    return content_digest(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':'), default=str).encode())


class _BuildCache:
    """Disposable, per-instance memoization. Never a public publication authority."""

    folders = ('objects', 'blobs', 'scans', 'media')

    def __init__(self, instance):
        self.root = instance.path('state') / 'build-cache'
        if self.root.resolve() != self.root or any(
                (self.root / name).resolve() != self.root / name
                for name in (*self.folders, '.publish.lock')):
            raise ValueError('Unsafe desk cache path')
        self.root.mkdir(parents=True, exist_ok=True)
        self.index = self.root / 'index.json'
        self.hashes = {}
        self.used = set()
        self.kept = set()
        self.unlinked = set()
        self.reader_sources = {}
        self.reader_unlinked = False
        self.metrics = {}
        self.code = {}
        self.projections = {}

    def load(self):
        # Load under the publisher lock so another build cannot leave us a stale index.
        try:
            saved = json.loads(self.index.read_bytes())
            if isinstance(saved, dict):
                self.hashes = saved
        except (OSError, ValueError):
            pass

    def digest(self, path, info=None):
        info = path.stat() if info is None else info
        metadata = _metadata(path, info)
        # Hard-linked immutable media in a new snapshot have the same identity.
        key = f'{info.st_dev}:{metadata[-1]}' if metadata[-1] else str(path)
        old = self.hashes.get(key, {})
        if not isinstance(old, dict) or old.get('metadata') != metadata:
            old = {'metadata': metadata, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
            if _metadata(path) != metadata:
                raise ValueError('file changed while hashing: ' + key)
            self.hashes[key] = old
        self.used.add(key)
        return old['sha256']

    def contract(self):
        if not self.code:
            from familiar.rules.roles import method_root
            package = Path(__file__).resolve().parents[1]
            # UI, CLI and the release number are provenance, not data dependencies.
            self.code = {p.relative_to(package).as_posix(): self.digest(p)
                         for folder in ('instance', 'tree', 'reader', 'feeds', 'checks', 'rules')
                         for p in sorted((package / folder).glob('*.py'))
                         if p.name not in {'cli.py', 'server.py', 'host_text.py'}}
            self.code.update({'method/' + p.relative_to(method_root()).as_posix(): self.digest(p)
                              for p in sorted(method_root().rglob('*')) if p.is_file()})
            self.code['check-weights.json'] = self.digest(package / 'check-weights.json')
        if not hasattr(self, '_contract'):
            self._contract = semantic_digest(self.code)
        return self._contract

    def read(self, path):
        # Changed cache metadata triggers a byte check, never blind reuse.
        info = path.stat()
        return StoredFile(path, self.digest(path, info), _metadata(path, info))

    def object(self, namespace, identity, dependencies, produce):
        key = semantic_digest([self.contract(), dependencies])
        slot = semantic_digest([namespace, identity, key])
        path = self.root / 'objects' / (slot + '.json')
        self.kept.add(path)
        try:
            row = json.loads(path.read_bytes())
            if row['key'] == key and content_digest(encode(row['value'])) == row['sha256']:
                self.metrics[namespace + '_reused'] = self.metrics.get(namespace + '_reused', 0) + 1
                return row['value']
        except (OSError, ValueError, KeyError, TypeError):
            pass
        value = produce()
        self.metrics[namespace + '_rebuilt'] = self.metrics.get(namespace + '_rebuilt', 0) + 1
        path.parent.mkdir(parents=True, exist_ok=True)
        _replace_input(path, encode({'key': key, 'sha256': content_digest(encode(value)), 'value': value}))
        return json.loads(encode(value))

    @cached_property
    def decoders(self):
        from importlib.metadata import PackageNotFoundError, version
        versions = {}
        for distribution in ('Pillow', 'pillow-heif', 'pypdfium2'):
            try:
                versions[distribution] = version(distribution)
            except PackageNotFoundError:
                versions[distribution] = None
        return versions

    @cached_property
    def research_code(self):
        package = Path(__file__).resolve().parents[1]
        paths = [*(package / 'research').glob('*.py'), package / 'desk/search_volume.py']
        return {p.relative_to(package).as_posix(): self.digest(p) for p in paths}

    def blob(self, digest, produce, *, validate=None):
        path = self.root / 'blobs' / digest
        if path.is_file() and (stored := self.read(path)).digest == digest:
            if validate is not None:
                validate(lambda: payload_bytes(stored))
        else:
            raw = produce()
            if content_digest(raw) != digest:
                raise ValueError('cache payload checksum mismatch')
            if validate is not None:
                validate(lambda: raw)
            path.parent.mkdir(parents=True, exist_ok=True)
            _replace_input(path, raw)
            stored = self.read(path)
        self.kept.add(path)
        return stored

    def rendition(self, kind, dependencies, produce, validate):
        from familiar.reader.scans import RENDITION_VERSION
        decoders = ('Pillow', 'pillow-heif') if kind == 'jpg' else ('Pillow', 'pypdfium2')
        key = semantic_digest([RENDITION_VERSION, kind, dependencies,
                               [self.decoders[name] for name in decoders]])
        index = self.root / 'scans' / (key + '.ref')
        validation = None
        if validate is not None:
            self.contract()

            def validation(read):
                stamp = 'scan-validation:' + digest
                policy = self.code['reader/assets.py']
                if self.hashes.get(stamp) != policy:
                    validate(read())
                    self.hashes[stamp] = policy
                self.used.add(stamp)

        try:
            digest = index.read_bytes().decode('ascii')
        except (OSError, UnicodeError):
            digest = ''
        if (re.fullmatch('[0-9a-f]{64}', digest) and (path := self.root / 'blobs' / digest).is_file()
                and (stored := self.read(path)).digest == digest):
            if validation is not None:
                validation(lambda: payload_bytes(stored))
            self.kept.add(path)
            self.metrics['scans_reused'] = self.metrics.get('scans_reused', 0) + 1
        else:
            if (raw := produce()) is None:
                return None
            digest = content_digest(raw)
            stored = self.blob(digest, lambda: raw, validate=validation)
            # A build interrupted after rendering can reuse the finished pixels.
            index.parent.mkdir(parents=True, exist_ok=True)
            _replace_input(index, digest.encode('ascii'))
            self.metrics['scans_rebuilt'] = self.metrics.get('scans_rebuilt', 0) + 1
        self.kept.add(index)
        return stored

    def put(self, path, data, digest, shared):
        source = shared.get(digest) or self.reader_sources.get(digest) or data
        linked = _put(path, source)
        if linked is False:
            self.unlinked.add(digest)
            if digest in self.reader_sources:
                self.reader_unlinked = True
        shared[digest] = StoredFile(path, digest, _metadata(path))

    @contextmanager
    def finish(self, record, saved):
        for digest in self.unlinked:
            self.kept.discard(self.root / 'blobs' / digest)
        obsolete = []
        size = removed_bytes = 0
        for name in self.folders:
            folder = self.root / name
            if folder.resolve() != folder:
                raise ValueError('Unsafe desk cache path')
            if not folder.is_dir():
                continue
            for path in folder.iterdir():
                info = path.stat()
                if name == 'scans' and path in self.kept and self.unlinked:
                    if path.read_text(encoding='ascii') in self.unlinked:
                        self.kept.remove(path)
                if path in self.kept:
                    size += info.st_size
                elif path.is_file():
                    obsolete.append(path)
                    removed_bytes += info.st_size
        hashes = {key: self.hashes[key] for key in sorted(self.used & self.hashes.keys())}
        control = {self.index: hashes, self.root / 'metrics.json': self.metrics, record: None}
        if saved is not None:
            control[record] = dict(saved, files=[path for path in saved['files'] if self.root / path in self.kept],
                                   keys=sorted(hashes.keys() & set(saved['keys'])))
        removed = len(obsolete)
        for path in self.root.iterdir():
            if path.is_file() and path.suffix == '.tmp':
                obsolete.append(path)
                removed += 1
                removed_bytes += path.stat().st_size
            elif (path.is_dir() and re.fullmatch(r'desk-cache-[a-z0-9_]{8}', path.name)
                  and path.resolve() == path):
                # The previous process may have been interrupted during a sweep.
                obsolete.append(path)
                for file in path.rglob('*'):
                    if file.is_file():
                        removed += 1
                        removed_bytes += file.stat().st_size
        # Keep every obsolete inode available for rollback until the reader cache is installed.
        with tempfile.TemporaryDirectory(prefix='desk-cache-', dir=self.root) as directory, ExitStack() as rollback:
            for n, path in enumerate([*obsolete, *control]):
                if path.exists():
                    retired = Path(directory) / str(n)
                    path.rename(retired)
                    rollback.callback(retired.rename, path)
            for path, data in control.items():
                if data is not None:
                    _replace_input(path, encode(data))
                    rollback.callback(path.unlink, missing_ok=True)
            size += sum(path.stat().st_size for path in self.root.iterdir() if path.is_file())
            yield size, removed, removed_bytes
            rollback.pop_all()


def cached(namespace, identity, dependencies, produce):
    """Pure projections only. The calling gate still validates/seals their result."""
    cache = _BUILD_CACHE.get()
    return produce() if cache is None else cache.object(namespace, identity, dependencies, produce)


def cached_rendition(kind, dependencies, produce, *, validate=None):
    cache = _BUILD_CACHE.get()
    if cache is not None:
        return cache.rendition(kind, dependencies, produce, validate)
    raw = produce()
    if raw is not None and validate is not None:
        validate(raw)
    return raw


def payload_bytes(value):
    if isinstance(value, StoredFile):
        raw = value.path.read_bytes()
        if content_digest(raw) != value.digest:
            raise ValueError('cached payload changed during read')
        return raw
    return value


def input_digest(path, info=None):
    cache = _BUILD_CACHE.get()
    if cache:
        return cache.digest(path, info)
    from .gate import _FIXED
    memo = _FIXED.get()
    if memo is None:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    # Within one checked call, like the build cache: unchanged metadata reuses the digest.
    key = ('digest', str(path), *_metadata(path, info))
    if key not in memo:
        memo[key] = hashlib.sha256(path.read_bytes()).hexdigest()
    return memo[key]


def input_projection(path, context, produce):
    """Read-only derived references, reused only within this writer's build."""
    cache = _BUILD_CACHE.get()
    if cache is None:
        return produce()
    metadata = _metadata(path)
    key = (str(path), context)
    old = cache.projections.get(key)
    if old is None or old[0] != metadata:
        value = produce()
        if _metadata(path) != metadata:
            raise ValueError('input changed while reading references: ' + str(path))
        cache.projections[key] = (metadata, value)
    return cache.projections[key][1]


def reader_media(source, row, name):
    """Reuse checked media only inside a desk build; full export still reads bytes."""
    from familiar.reader.assets import publication_bytes
    cache = _BUILD_CACHE.get()
    if input_digest(source) != row['sha256']:
        raise ValueError('media changed during export: ' + name)
    if cache is None or name.endswith(('.html', '.svg')):
        content = source.read_bytes()
        publication_bytes(content, name, source=source)
        return content
    digest = row['sha256']
    stamp = 'media-contract:' + digest + ':' + Path(name).suffix
    policy = cache.contract()

    def validate(read):
        if cache.hashes.get(stamp) != policy:
            publication_bytes(read(), name, source=source)
            cache.hashes[stamp] = policy
            metric = 'media_rebuilt'
        else:
            metric = 'media_reused'
        cache.used.add(stamp)
        cache.metrics[metric] = cache.metrics.get(metric, 0) + 1

    return cache.blob(digest, source.read_bytes, validate=validate)


def _process_alive(pid):
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return ctypes.get_last_error() != 87  # Access denied/unknown is retained.
        try:
            code = wintypes.DWORD()
            return not kernel.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value == 259
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


@boundary('writer')
def reap_snapshots(instance):
    """Only new, leased per-family snapshots; legacy system-temp directories are untouched."""
    root = (instance.path('state') / 'snapshots').resolve()
    if root in _REAPED:
        return
    _REAPED.add(root)
    removed = failed = 0
    for path in root.glob('familiar-gate-*'):
        if path.is_symlink() or not path.is_dir() or path.resolve().parent != root:
            continue
        try:
            lease = json.loads((path / 'owner.json').read_text(encoding='utf-8'))
            if (lease.get('format') != _SNAPSHOT_LEASE or type(lease.get('pid')) is not int
                    or not 0 < lease['pid'] <= 0xFFFFFFFF or type(lease.get('created')) not in (int, float)
                    or not 0 < lease['created'] < time.time() - 86400 or _process_alive(lease['pid'])):
                continue
        except (ValueError, OSError, TypeError):
            continue  # Unmarked, malformed and ambiguous directories are never ours to delete.
        try:
            shutil.rmtree(path)
            removed += 1
        except OSError:
            failed += 1
    if removed or failed:
        print(f'Familiar snapshots: removed {removed} expired directories; retained {failed} unavailable.', file=sys.stderr)


def _stage_input(source, target, digest, bulk_roots):
    """Copy mutable forms; link immutable archives, falling back to a verified copy."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if digest.startswith(PRESENT):
        # Existence is the whole dependency; its bytes never enter the snapshot.
        target.write_bytes(b'')
        return
    if (source.suffix.lower() not in {'.json', '.jsonl', '.toml', '.md'} and not source.is_symlink()
            and source.stat().st_mode & stat.S_IWRITE
            and any(source.is_relative_to(root) for root in bulk_roots)):
        try:
            os.link(source, target)
            return
        except OSError:
            pass
    content = source.read_bytes()
    if hashlib.sha256(content).hexdigest() != digest:
        raise ValueError('family inputs changed while copying snapshot: ' + str(source))
    _put(target, content)
    shutil.copystat(source, target)  # Contribution ordering uses preserved source modification times.


def encode(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + '\n').encode('utf-8')


def fresh(instance):
    active = Instance(instance.root, host_paths={str(instance.root): instance.host_paths},
                      host_packs=instance._host_packs, legacy_rules=instance._legacy_rules)
    active._display_scope = getattr(instance, '_display_scope', False)
    active._carry_over_asks = getattr(instance, '_carry_over_asks', False)
    active._research_work_scope = getattr(instance, '_research_work_scope', False)
    if hasattr(instance, '_photo_choice_inbox'):
        active._photo_choice_inbox = instance._photo_choice_inbox
    return active


def display_instance(instance):
    """Private display dependency policy; never used by public publication."""
    active = fresh(instance)
    active._display_scope = True
    return active


def _input_paths(instance):
    """Names, including absent and explicitly linked inputs, are dependencies."""
    return _inputs(instance)[0]


def _inputs(instance, studio=None):
    """(all paths, presence-only paths, record refs); see display.dependencies."""
    from familiar.rules.roles import method_root
    instance = fresh(instance)
    paths = {instance.root / 'familiar.toml', instance.root / 'exceptions.toml'}
    for key in DEFAULTS:
        if studio is not None and key not in {'tree_snapshot', 'identity_decisions', 'evidence',
                                               'contributions', 'privacy'}:
            continue
        if key in {'build', 'state', 'export', 'access'} | _SELECTED_ROOTS:
            continue  # The access ledger is no output's input: a verdict never makes a reading stale.
        if key == 'questions' and not getattr(instance, '_carry_over_asks', False):
            continue  # The retired path is read only by the carry-over command.
        if instance._display_scope:
            from .display import EXCLUDED
            if key in EXCLUDED:
                continue
        base = instance.path(key)
        paths.update([base] if not base.is_dir() else (p for p in base.rglob('*') if p.is_file()))
    if instance._research_work_scope and studio is None:
        # Own-item transactions may adopt another working record in this edit.
        # Output adapters never request this scope.
        paths.update(p for key in ('records', 'searches')
                     for p in instance.path(key).rglob('*') if p.is_file())
    paths.update(p for p in method_root().rglob('*') if p.is_file())
    for pack in [*instance.packs, *instance.language_pack_data.values()]:
        paths.update(p for p in pack['path'].parent.rglob('*') if p.is_file())
    def settings(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key in {'privacy.closed_topics_file', 'privacy.present_day_politics_file', 'lang.lexicon'} and isinstance(child, str) and child:
                    paths.add(instance._inside(child))
                else:
                    settings(child)
        elif isinstance(value, list):
            for child in value:
                settings(child)
    settings(instance.config)
    for pack in [*instance.packs, *instance.language_pack_data.values()]:
        settings(pack['data'])
    if studio is not None:
        folder, changes = studio
        from .display import _references
        refs, presence = set(), set()
        paths.update(folder / name for name in ('feed.json', 'chapters.json', 'pictures.json', 'keepsakes.json', 'documents.json'))
        for path in paths:
            if not path.is_file() or path.suffix != '.json':
                continue
            found, _, local, _ = _references(path, False, set())
            refs.update(found)
            if path.is_relative_to(instance.path('contributions')):
                for name, _ in local:
                    target = (instance.root / name).resolve()
                    if target.is_relative_to(instance.root):
                        presence.add(target)
        from .subjects import normalized
        docs = changes.get(folder / 'documents.json')
        if docs:
            refs.update(normalized(doc['record']) for doc in json.loads(docs).values() if doc.get('record'))
        paths.update(p for p in instance.path('records').rglob('*.json') if normalized(p.stem) in refs)
        paths.update(changes)
        return paths | presence, presence - paths, refs

    from familiar.tree.amendments import answer_files
    paths.update(answer_files(instance))
    if instance._display_scope:
        from familiar.desk.photo_choices import choice_files, choice_inbox
        paths.update(choice_files(choice_inbox(instance)))
    from .display import dependencies
    from .gate import shared
    # Shared within one checked call: a changed reference changes its own file's digest.
    public = not instance._display_scope
    if public:
        paths.update(instance.path('imports').rglob('*.json'))
    files, refs, presence = shared(instance, ('dependencies', public), lambda: dependencies(instance, public=public))
    paths.update(files)
    presence = presence - paths
    return paths | presence, presence, refs


PRESENT = 'present:'


def fingerprints(instance, *, studio=None, present_inputs=()):
    """Reload config and packs; names and bytes, including absence, are dependencies.

    A presence dependency of a private display binds name, size and time only:
    the reader tests that a research original exists and never reads it.
    """
    paths, presence, _ = _inputs(instance, studio)
    presence.update(set(present_inputs) - paths)
    paths.update(present_inputs)
    def digest(p):
        try:
            info = p.stat()
        except OSError:
            if p.is_file():
                raise
            return None  # Preserve Path.is_file's invalid/missing-name policy.
        if not stat.S_ISREG(info.st_mode):
            return None
        if p in presence:
            return PRESENT if studio is not None else f'{PRESENT}{info.st_size}:{info.st_mtime_ns}'
        return input_digest(p, info)
    return {str(p): digest(p) for p in sorted(paths)}


def desk_checked(instance, name, produce, *, inputs=None):
    """Cache checks and research views that do not consume literal chapter prose."""
    cache = _BUILD_CACHE.get()
    if cache is None:
        return produce()

    def hide_text(row, fields):
        for field in fields:
            if isinstance(row.get(field), str) and row[field]:
                row[field] = 'text'

    def chapter_shape(path, digest):
        try:
            chapters = json.loads(path.read_text(encoding='utf-8-sig'))
        except ValueError:
            return digest  # The normal check reports the malformed catalogue.
        if not isinstance(chapters, list):
            return digest
        for chapter in chapters:
            if not isinstance(chapter, dict):
                continue
            hide_text(chapter, ('text', 'text_kids', 'more'))
            prose = chapter.get('prose')
            if not isinstance(prose, dict):
                continue
            for blocks in prose.values():
                for block in blocks if isinstance(blocks, list) else ():
                    if isinstance(block, dict):
                        hide_text(block, ('text',))
                        if isinstance(other := block.get('otherwise'), dict):
                            hide_text(other, ('text',))
        return semantic_digest(chapters)

    from datetime import date

    from .validation import applied_before
    inputs = dict(fingerprints(instance) if inputs is None else inputs)
    feeds = instance.path('feeds')
    for name_path, digest in inputs.items():
        path = Path(name_path)
        if digest is not None and path.name == 'chapters.json' and path.parent.parent == feeds:
            inputs[name_path] = input_projection(path, 'chapter-shape', lambda: chapter_shape(path, digest))
    identity = [str(instance.root), getattr(instance, '_display_scope', False)]
    return cache.object(name, identity, [inputs, coverage_inputs(instance), sorted(applied_before(instance)),
                                         date.today().isoformat(), cache.research_code], produce)


class InputWatch:
    """Cheap invalidation, not byte verification. Recreate only after a checked read."""

    def __init__(self, instance):
        from familiar.rules.roles import method_root
        instance = fresh(instance)
        self.paths, _, refs = _inputs(instance)
        self.choice_inbox = None
        self.choice_listing = None
        self.choice_paths = ()
        if instance._display_scope:
            from familiar.desk.photo_choices import choice_inbox
            self.choice_inbox = choice_inbox(instance)
        self.record_root = instance.path('records')
        self.import_root = None if instance._display_scope else instance.path('imports')
        from .display import EXCLUDED
        self.record_refs = refs
        excluded = ({'build', 'state', 'export'} | _SELECTED_ROOTS
                    | (EXCLUDED if instance._display_scope else set()))
        self.roots = [instance.path(key) for key in DEFAULTS if key not in excluded]
        self.roots += [method_root(), *(pack['path'].parent for pack in
                                      [*instance.packs, *instance.language_pack_data.values()])]

    def stamp(self):
        result = {}

        def visit(path, info=None, descend=True):
            name = str(path)
            if name in result:
                return
            try:
                info = info or path.stat()
            except OSError:
                if path.exists():
                    raise
                # Match Path.is_file() in fingerprints: Windows placeholders
                # such as <snapshot>/scan.jpg are absent, not a startup crash.
                # Permission and other unexpected errors still propagate from exists().
                result[name] = None
                return
            result[name] = (info.st_size, info.st_mtime_ns, info.st_ino)
            if stat.S_ISDIR(info.st_mode) and descend:
                with os.scandir(path) as entries:
                    for entry in entries:
                        visit(Path(entry.path), entry.stat(), not entry.is_symlink())

        for path in [*self.roots, *self.paths]:
            visit(path)
        if self.choice_inbox is not None:
            from familiar.desk.photo_choices import choice_files, inbox_stamp
            listing = inbox_stamp(self.choice_inbox)
            if self.choice_listing != listing:
                self.choice_listing = listing
                self.choice_paths = tuple(choice_files(self.choice_inbox))
            for path in self.choice_paths:
                visit(path)
        if self.record_root:
            from .subjects import normalized
            for path in self.record_root.rglob('*.json'):
                if normalized(path.stem) in self.record_refs:
                    visit(path)  # Detect newly saved references, without reading draft contents.
        if self.import_root:
            for path in self.import_root.rglob('*.json'):
                visit(path)
        return result


def checked_snapshot(instance, out):
    """Pin verified bytes; metadata guards subsequent in-memory consumption."""
    _, manifest = _generation_manifest(instance, out)
    if manifest.get('review', {}).get('state') == 'host-private':
        instance = display_instance(instance)
    watch = InputWatch(instance)
    before = watch.stamp()
    files = read_generation(instance, out)
    if watch.stamp() != before:
        raise ValueError('reader inputs changed during verification; rebuild')
    return files, watch, before


def _put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, StoredFile):
        content_digest(data)
        try:
            os.link(data.path, path)
        except OSError:
            shutil.copyfile(data.path, path)
            if input_digest(path) != data.digest:
                raise ValueError('cached payload changed during copy')
            content_digest(data)
            return False
        if not path.samefile(data.path):
            raise ValueError('cached payload changed during link')
        content_digest(data)
        return True
    else:
        path.write_bytes(data)


def _relative(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('writer path escapes root')
    return path


def _mutation_target(instance, path):
    if any(part in {'.generations', 'CURRENT.json', 'generation.json', '.CURRENT.tmp'} for part in path.relative_to(instance.root).parts):
        raise ValueError('family mutation cannot manufacture a publication generation')
    if path in {instance.root / 'familiar.toml', instance.root / 'exceptions.toml'}:
        return
    if any(path.is_relative_to(instance._inside(base)) for base in ('inputs', 'family/feedback/read')):
        return
    for key, default in DEFAULTS.items():
        if key in {'build', 'export'}:
            continue
        base = instance.path(key)
        if path == base or (not Path(default).suffix and path.is_relative_to(base)):
            return
    # Explicit file-valued settings are authored family data too.
    def values(node):
        if isinstance(node, dict):
            for key, child in node.items():
                if key in {'privacy.closed_topics_file', 'privacy.present_day_politics_file', 'lang.lexicon'} and isinstance(child, str) and child:
                    yield instance._inside(child)
                else:
                    yield from values(child)
        elif isinstance(node, list):
            for child in node:
                yield from values(child)
    if path in set(values(instance.config)):
        return
    raise ValueError('family mutation target is not a declared family input')


def _output_root(instance, out):
    candidate = Path(out)
    if candidate.is_symlink():
        raise ValueError('output cannot be a symlink')
    out = candidate.resolve()
    if out == instance.root or instance.root.is_relative_to(out):
        raise ValueError('output overlaps family root')
    for key in DEFAULTS:
        if key in {'export', 'build'}:
            continue
        source = instance.path(key)
        if key == 'feed_graph' and not source.exists() and source.parent == out:
            continue
        if out == source or out.is_relative_to(source) or source.is_relative_to(out):
            raise ValueError('output overlaps family inputs: ' + key)
    return out


@contextmanager
def snapshot(instance, *, studio=None, present_inputs=()):
    """Private input copy. Its fingerprint is checked before it is used and committed."""
    instance = fresh(instance)
    before = fingerprints(instance, studio=studio, present_inputs=present_inputs)
    reap_snapshots(instance)
    scratch = instance.path('state') / 'snapshots'
    scratch.mkdir(parents=True, exist_ok=True)
    bulk_roots = [instance.path(k) for k in ('originals', 'captures', 'imports', 'media', 'media_archive', 'feeds')]
    size = sum(Path(name).stat().st_size for name, digest in before.items()
               if digest is not None and not digest.startswith(PRESENT))
    if size >= 256 * 1024 * 1024:
        print(f'Familiar snapshot: {size / 1024**2:.1f} MiB declared inputs; archive files use hard links where possible ({scratch}).', file=sys.stderr)
    with tempfile.TemporaryDirectory(prefix='familiar-gate-', dir=scratch) as directory:
        _put(Path(directory) / 'owner.json', encode({'format': _SNAPSHOT_LEASE,
             'pid': os.getpid(), 'created': time.time()}))
        root = Path(directory) / 'family'
        root.mkdir()
        # Only fingerprinted, declared inputs belong to the private family copy.
        # Host mappings remain read-only in place; the final fingerprint rejects races.
        for name in before:
            source = Path(name)
            if source.is_relative_to(instance.root) and before[name] is not None:
                target = root / source.relative_to(instance.root)
                _stage_input(source, target, before[name], bulk_roots)
        state = instance.path('state') / 'attestations.json'
        if state.is_relative_to(instance.root) and state.is_file():
            _put(root / state.relative_to(instance.root), state.read_bytes())
        mapping = dict(instance.host_paths)
        for key in ('records', 'searches'):
            if key not in mapping:
                continue
            # A host-mapped corpus needs the same selected, immutable copy.
            record_root = instance.path(key)
            for name in before:
                source = Path(name)
                if source.is_relative_to(record_root) and before[name] is not None:
                    _stage_input(source, root / ('__selected_' + key) / source.relative_to(record_root), before[name], [])
            mapping[key] = str(root / ('__selected_' + key))
        active = Instance(root, host_paths={str(root): mapping}, host_packs=instance._host_packs,
                          legacy_rules=instance._legacy_rules)
        active._display_scope = instance._display_scope
        if hasattr(instance, '_photo_choice_inbox'):
            from familiar.desk.photo_choices import choice_inbox
            inbox = choice_inbox(instance)
            active._photo_choice_inbox = root / 'family/feedback/inbox'
            for name, digest in before.items():
                if Path(name).parent == inbox and not Path(name).is_relative_to(instance.root):
                    _stage_input(Path(name), active._photo_choice_inbox / Path(name).name, digest, [])
        active._immutable_snapshot = True
        active._snapshot_source_root = instance.root
        active._snapshot_state = instance.path('state')
        if before != fingerprints(instance, studio=studio, present_inputs=present_inputs):
            raise ValueError('family inputs changed while taking snapshot')
        if instance._display_scope:
            from .validation import _forms

            def check_forms():
                selected = {str(p) for key in ('records', 'searches') for p in active.path(key).rglob('*')
                            if p.is_file() and p.suffix in {'.json', '.jsonl'}}
                errors = _forms(active, selected)['errors']
                if errors:
                    raise ValueError('; '.join(f"{e['location']}: {e['message']}" for e in errors))
                return True

            desk_checked(instance, 'display_forms', check_forms, inputs=before)
        yield active, before


@boundary('transaction')
def mutate(instance, changes=None, *, exclusive=(), working_journals=False, remove=None, expect=None,
           studio=None, verify_inputs=None):
    """Validate the changed items before touching a destination file.

    working_journals: a carry-over of search journals, which are working research; the
    files must stay inside paths.searches and existing form flaws of old rows do not stop it.

    A failed in-process commit restores old bytes. Multi-file family edits are
    serialized by the host; a process/OS crash during that edit is not a database transaction.
    """
    if not changes and not remove:
        return
    changes = {Path(p).resolve(): encode(v) if not isinstance(v, bytes) else v for p, v in (changes or {}).items()}
    remove = {Path(p).resolve(): v for p, v in (remove or {}).items()}
    if changes.keys() & remove.keys():
        raise ValueError('Cannot write and remove the same family input')
    targets = changes.keys() | remove.keys()
    for path in targets:
        if not path.is_relative_to(instance.root):
            raise ValueError('family writer cannot modify host-mapped external inputs')
        _mutation_target(instance, path)
        if working_journals and not path.is_relative_to(instance.path('searches')):
            raise ValueError('working journal carry-over may only change paths.searches')
    if any(Path(p).exists() for p in exclusive):
        raise ValueError('refusing to replace existing family data')
    from .restorations import preserve
    for path, value in changes.items():
        if path.suffix == '.json' and path.is_file():
            try:
                before_json = json.loads(path.read_bytes())
            except ValueError:
                before_json = {}  # An invalid old JSON file may still be repaired.
            preserve(before_json, json.loads(value))
    transaction = fresh(instance)
    transaction._research_work_scope = True
    transaction._carry_over_asks = any(p.is_relative_to(instance.path('questions')) for p in remove)
    selection = (studio, changes) if studio is not None else None
    from .research_forms import saved_result_path
    saved_results = set()
    for path, raw in changes.items():
        if path.suffix == '.json' and path.is_relative_to(instance.path('records')):
            row = json.loads(raw)
            if isinstance(row, dict) and row.get('kind') == 'index-entry':
                if result := saved_result_path(instance, row.get('saved_result')):
                    saved_results.add(result)
    with snapshot(transaction, studio=selection, present_inputs=saved_results) as (staged, before):
        if any(Path(p).exists() for p in exclusive):
            raise ValueError('refusing to replace existing family data')
        for path, expected in (dict(expect or {}) | remove).items():
            target = _relative(staged.root, path.relative_to(instance.root))
            raw = target.read_bytes() if target.is_file() else None
            if raw is None or (raw if isinstance(expected, bytes) else json.loads(raw)) != expected:
                raise ValueError('family input changed before mutation')
            if path in remove:
                target.unlink()
        for path, value in changes.items():
            target = _relative(staged.root, path.relative_to(instance.root))
            target.unlink(missing_ok=True)  # Detach an archive hard link before a staged edit.
            _put(target, value)
        from .validation import validate_changes
        candidates = [] if working_journals else validate_changes(
            staged, [staged.root / p.relative_to(instance.root) for p in changes])
        if fingerprints(transaction, studio=selection, present_inputs=saved_results) != before:
            raise ValueError('family inputs changed before mutation')
        if verify_inputs is not None:
            verify_inputs()
        old = {p: p.read_bytes() if p.exists() else None for p in targets}
        try:
            for path, value in changes.items():
                _put(path, value)
            for path in remove:
                path.unlink()
        except BaseException:
            for path, value in old.items():
                if value is None:
                    path.unlink(missing_ok=True)
                else:
                    _put(path, value)
            raise
        return candidates


def initialize(root, config):
    """The only bootstrap: validate a config in isolation, then create exclusively."""
    root = Path(root)
    if (root / 'familiar.toml').exists():
        raise FileExistsError('family configuration already exists')
    with tempfile.TemporaryDirectory(prefix='familiar-init-') as directory:
        staged = Path(directory) / 'family'
        if root.exists():
            shutil.copytree(root, staged, ignore=shutil.ignore_patterns('.git', '.build', '.generations', '__pycache__'))
        _put(staged / 'familiar.toml', config.encode('utf-8'))
        from .gate import require
        require(Instance(staged))
    root.mkdir(parents=True, exist_ok=True)
    for name, content in {'.gitattributes': '* -text\n', '.gitignore': '.venv/\nvenv/\n__pycache__/\n.state/\n.build/\nexport/\nreader-bundles/\n.secrets/\n'}.items():
        if not (root / name).exists():
            with (root / name).open('xb') as stream:
                stream.write(content.encode('utf-8'))
    ignore = root / '.gitignore'
    ignored = ignore.read_text(encoding='utf-8')
    if '.secrets/' not in ignored.splitlines():
        with ignore.open('ab') as stream:
            stream.write(('' if ignored.endswith('\n') else '\n').encode() + b'.secrets/\n')
    with (root / 'familiar.toml').open('xb') as stream:
        stream.write(config.encode('utf-8'))


def legacy_exception(registry, text):
    """Rules-only compatibility has no family or publication capability."""
    from familiar.rules.cascade import Registry
    if 'schema_version' in registry.instance.config or 'family' in registry.instance.config:
        raise ValueError('legacy exception writer cannot modify a versioned family')
    path = registry.root / 'exceptions.toml'
    value = (path.read_bytes() if path.exists() else b'') + text.encode('utf-8')
    with tempfile.TemporaryDirectory(prefix='familiar-legacy-rules-') as directory:
        staged = Path(directory) / 'family'
        shutil.copytree(registry.root, staged)
        _put(staged / 'exceptions.toml', value)
        Registry(registry.engine, staged)
    _put(path, value)


def state_memory(instance, name, value, keep=None):
    """Engine memory in the state location (in the family or host-mapped); never family data or output.

    keep: also drop all but the newest `keep` JSON files of that folder (a disposable cache)."""
    base = instance.path('state')
    path = (base / name).resolve()
    if not path.is_relative_to(base) or path.suffix != '.json' or any(
            path.is_relative_to(instance.path(key)) for key in DEFAULTS if key not in {'state', 'build', 'export'}
            and instance.path(key) != instance.root):
        raise ValueError('state memory must be a JSON file in the state location')
    _put(path, encode(value))
    if keep and path.parent != base:
        for old in sorted(path.parent.glob('*.json'), key=lambda p: p.stat().st_mtime_ns, reverse=True)[keep:]:
            old.unlink(missing_ok=True)


def diagnostic(instance, name, value):
    """Private rejection reports cannot certify family state or become publications."""
    path = _relative(instance.path('state'), name)
    if path in {instance.root / 'familiar.toml', instance.root / 'exceptions.toml'} or any(
            part in {'.generations', 'CURRENT.json', 'generation.json', '.CURRENT.tmp'}
            for part in path.relative_to(instance.root).parts):
        raise ValueError('diagnostic cannot write family data or publication files')
    for key, default in DEFAULTS.items():
        if key not in {'state', 'build', 'export'}:
            base = instance.path(key)
            if path == base or (not Path(default).suffix and path.is_relative_to(base)):
                raise ValueError('diagnostic path overlaps family inputs')
    _put(path, encode({**value, 'output': {'state': PREVIEW}}))


@contextmanager
def _publisher(out, *, name='.publish.lock'):
    out.mkdir(parents=True, exist_ok=True)
    lock = out / name
    try:
        stream = lock.open('xb')
    except FileExistsError as exc:
        raise ValueError('Publication in progress for this output; retry after the other publisher finishes') from exc
    try:
        with stream:
            yield
    finally:
        lock.unlink(missing_ok=True)


@boundary('writer')
def write_studio(instance, changes, *, out=None, feed=None, verify_inputs=None):
    """Save authored catalogs under the studio lock, or write a private draft."""
    if out is None:
        if verify_inputs is not None:
            verify_inputs()
        pending = {p: content for p, content in changes.items()
                   if not p.is_file() or p.read_bytes() != content}
        mutate(instance, pending, studio=feed, verify_inputs=verify_inputs)
        return list(pending)
    root = _output_root(instance, out)
    with _publisher(root), tempfile.TemporaryDirectory(prefix='studio-', dir=root) as tmp:
        staged = Path(tmp)
        pending = {}
        for path, content in changes.items():
            base = Path(out).absolute()
            rel = path.absolute().relative_to(base)
            target = _relative(root, rel)
            if path.is_symlink() or target != path.resolve():
                raise ValueError(f'Invalid draft output: {path}')
            if not target.is_file() or target.read_bytes() != content:
                source = staged / rel
                _put(source, content)
                pending[source] = target
        if verify_inputs is not None:
            verify_inputs()
        for source, target in pending.items():
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(source, target)
        return list(pending.values())


@boundary('writer')
def record_review(instance, publication, marks):
    """Merge acceptance under one lock, retaining other bindings of the same unit."""
    from familiar.checks.engine import load

    from .review import mark_key
    path = instance.path('state') / 'attestations.json'
    with _publisher(path.parent, name='attestations.lock'):
        rows = load(path, {})
        before = dict(rows)
        for key, row in marks.items():
            old = rows.get(key)
            if old and mark_key(key, old) != mark_key(key, row):
                rows[mark_key(key, old)] = old
            rows[key] = row
        if rows != before:
            mutate(instance, {path: rows}, verify_inputs=lambda: publication.check(instance))
        return rows


def publish(instance, out, publication):
    """One publisher per destination; contention is a retryable, explicit refusal."""
    from .publication import Publication
    if type(publication) is not Publication:
        raise TypeError('writer accepts only a gate Publication')
    if publication.working:
        raise ValueError('private working text cannot be published to readers')
    if publication.host_private:
        raise ValueError('host-private reader is not for publication or clean release')
    publication.check(instance)
    out = _output_root(instance, out)
    if (out / 'working-tree.json').exists():
        raise ValueError('reader publication needs a separate directory from the private working tree')
    with _publisher(out):
        return _publish(instance, out, publication)


def save_private_reader(instance, out, publication, *, build_cache=None):
    """Store a labelled local generation; ordinary publish refuses this seal."""
    if not publication.host_private:
        raise ValueError('private reader writer requires a host-private seal')
    out = _output_root(instance, out)
    with _publisher(out):
        return _publish(instance, out, publication, build_cache=build_cache)


def _publish(instance, out, publication, *, build_cache=None):
    """Commit an immutable generation, then atomically switch its only authority."""
    from .publication import Publication
    if type(publication) is not Publication:
        raise TypeError('writer accepts only a gate Publication')
    publication.check(instance)
    out = _output_root(instance, out)
    out.parent.mkdir(parents=True, exist_ok=True)
    # Build entirely aside, without exposing a half-written payload/manifest pair.
    with tempfile.TemporaryDirectory(prefix='familiar-generation-', dir=out.parent) as directory:
        staged = Path(directory) / 'generation'
        staged.mkdir()
        files = publication.files()
        shared = {}
        for name, data in files.items():
            path = _relative(staged, name)
            if build_cache is None:
                _put(path, data)
            else:
                build_cache.put(path, data, content_digest(data), shared)
        from importlib.metadata import version

        from familiar.rules.roles import method_root
        method_digest = hashlib.sha256(encode({p.relative_to(method_root()).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                                              for p in sorted(method_root().rglob('*')) if p.is_file()})).hexdigest()
        manifest = {'inputs': publication.inputs, 'files': {k: content_digest(v) for k, v in files.items()},
                    'review': publication.manifest, 'engine': {'version': version('familiar'), 'method': method_digest}}
        public = not publication.host_private
        if public:
            manifest['payload_only'] = True
        manifest_bytes = encode(manifest)
        identity = hashlib.sha256(manifest_bytes).hexdigest()
        if not public:
            _put(staged / 'generation.json', manifest_bytes)
        publication.check(instance)
        out.mkdir(parents=True, exist_ok=True)
        target = out / '.generations' / identity
        target.parent.mkdir(exist_ok=True)
        if not target.parent.resolve().is_relative_to(out) or not target.resolve().is_relative_to(out):
            raise ValueError('generation directory escapes output root')
        if target.exists():
            expected = files if public else {**files, 'generation.json': manifest_bytes}
            try:
                valid = ({p.relative_to(target).as_posix() for p in target.rglob('*') if p.is_file()} == set(expected)
                         and all(_relative(target, name).read_bytes() == value for name, value in expected.items()))
            except OSError:
                valid = False
            if not valid:
                # A corrupt generation is not reusable. Quarantine it aside so
                # the complete replacement is renamed into place in one step.
                target.rename(Path(directory) / 'rejected')
        if not target.exists():
            staged.rename(target)
        if public:
            sidecar = target.with_suffix('.json')
            if sidecar.is_symlink():
                raise ValueError('generation metadata cannot be a symlink')
            if not sidecar.is_file() or sidecar.read_bytes() != manifest_bytes:
                metadata = Path(directory) / 'generation.json'
                _put(metadata, manifest_bytes)
                os.replace(metadata, sidecar)
        # This check occurs after all payload bytes and before the atomic commit.
        publication.check(instance)
        if (out / '.CURRENT.tmp').is_symlink():
            raise ValueError('generation pointer cannot be a symlink')
        pointer = _relative(out, '.CURRENT.tmp')
        _put(pointer, encode({'generation': identity}))
        try:
            publication.check(instance)
            os.replace(pointer, out / 'CURRENT.json')
        finally:
            pointer.unlink(missing_ok=True)
    return target


def review_material(instance, out, publication):
    """Store exact private preview bytes and their ticket together, never a generation."""
    from .review import review_ticket
    out = _output_root(instance, out)
    if out.exists():
        raise ValueError('review material directory already exists; use a new directory')
    publication.check(instance)
    try:
        for name, content in publication.files().items():
            _put(_relative(out, name), content)
        _put(out / 'review-ticket.json', encode(review_ticket(publication)))
        publication.check(instance)
    except BaseException:
        if out.exists():
            shutil.rmtree(out)
        raise
    return out / 'review-ticket.json'


def save_book(instance, out, publication, *, language, kids, page_size):
    """Commit a portable print artifact from checked reader bytes, never raw input.

    This is a final offline copy, not a reusable reader generation: it cannot
    recheck family inputs after leaving the machine, just like a printed paper book.
    """
    from familiar.reader.book import compose
    from familiar.reader.export import output_path

    from .publication import Publication
    if type(publication) is not Publication or publication.working:
        raise ValueError('book writer requires a sealed reader projection')
    if publication.manifest.get('kind') not in {'reader', 'reader-private'}:
        raise ValueError('book writer requires reader review material')
    out = output_path(instance, out)
    publication.check(instance)
    files, result = compose(instance, publication, language=language, kids=kids, page_size=page_size)
    out.parent.mkdir(parents=True, exist_ok=True)
    lock = out.parent / ('.' + out.name + '.book.lock')
    try:
        stream = lock.open('xb')
    except FileExistsError as exc:
        raise ValueError('Book build in progress for this output; use another empty directory') from exc
    try:
        with stream, tempfile.TemporaryDirectory(prefix='familiar-book-', dir=out.parent) as directory:
            staged = Path(directory) / 'book'
            staged.mkdir()
            for name, content in files.items():
                _put(_relative(staged, name), content)
            publication.check(instance)
            output_path(instance, out)
            if out.exists():
                out.rmdir()  # Only an empty destination; a concurrent file refuses.
            staged.rename(out)
    finally:
        lock.unlink(missing_ok=True)
    return dict(result, output=str(out))


def save_working(instance, out, graph, inputs):
    """A private working artifact has no generation pointer or publication verdict."""
    out = _output_root(instance, out)
    if (out / 'CURRENT.json').exists():
        raise ValueError('working tree needs a separate directory from reader generations')
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='familiar-working-', dir=out) as directory:
        staged = Path(directory) / 'working-tree.json'
        _put(staged, encode({'view': 'working', 'graph': graph}))
        if inputs != fingerprints(instance):
            raise ValueError('family inputs changed before saving working tree')
        os.replace(staged, out / 'working-tree.json')


def generation(instance, out):
    """The mandatory reader: checks live inputs and every byte on every use."""
    return _checked_generation(instance, out)[0]


def _checked_generation(instance, out):
    root, manifest = _generation_manifest(instance, out)
    _check_uses(instance, manifest)
    _check_file_set(root, manifest)
    for name, digest in manifest['files'].items():
        if hashlib.sha256(_relative(root, name).read_bytes()).hexdigest() != digest:
            raise ValueError('generation payload checksum mismatch')
    return root, manifest


def _generation_manifest(instance, out):
    out = _output_root(instance, out)
    pointer = json.loads((out / 'CURRENT.json').read_text(encoding='utf-8'))
    ident = pointer.get('generation', '')
    if not isinstance(ident, str) or len(ident) != 64 or any(c not in '0123456789abcdef' for c in ident):
        raise ValueError('invalid generation pointer')
    root = out / '.generations' / ident
    if not root.resolve().is_relative_to(out):
        raise ValueError('generation escapes output root')
    sidecar = root.with_suffix('.json')
    if sidecar.is_symlink():
        raise ValueError('generation metadata cannot be a symlink')
    public = sidecar.is_file()
    manifest = json.loads((sidecar if public else root / 'generation.json').read_text(encoding='utf-8'))
    if hashlib.sha256(encode(manifest)).hexdigest() != ident:
        raise ValueError('generation manifest checksum mismatch')
    if public != bool(manifest.get('payload_only')):
        raise ValueError('generation metadata is misplaced')
    if not public and manifest.get('review', {}).get('state') != 'host-private':
        raise ValueError('older public generation contains private metadata; rebuild it')
    return root, manifest


def _check_file_set(root, manifest):
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    expected = set(manifest['files'])
    if not manifest.get('payload_only'):
        expected.add('generation.json')
    if actual != expected:
        raise ValueError('generation file set differs')


def read_generation(instance, out):
    """Read once, verify those exact immutable bytes, then recheck dependencies."""
    root, manifest = _generation_manifest(instance, out)
    _check_file_set(root, manifest)
    files = {name: _relative(root, name).read_bytes() for name in manifest['files']}
    for name, data in files.items():
        if hashlib.sha256(data).hexdigest() != manifest['files'][name]:
            raise ValueError('generation changed during read')
    _check_uses(instance, manifest)
    from .memory_visibility import check_delivery
    check_delivery(fresh(instance), files)
    return files


def _check_uses(instance, manifest):
    from familiar.checks.engine import _known_people, life_status, load

    from .review import _safety_inputs, digest
    instance = fresh(instance)
    if manifest.get('review', {}).get('state') == 'host-private':
        if manifest['inputs'] != fingerprints(display_instance(instance)):
            raise ValueError('private reader inputs changed; rebuild the local view')
        return
    uses = manifest.get('review', {}).get('uses', [])
    known, privacy = _known_people(instance), load(instance.path('privacy'), {})
    removed = []
    review = manifest.get('review', {})
    for row in review.get('attestations', []):
        if row.get('inspection_digest') != digest([row.get('page'), row.get('language'), row.get('digest'), row.get('safety_digest')]):
            removed.append(str(row.get('page')) + ':review-again:inspection-ticket')
    for use in uses:
        pid, field = use['person'], use['field']
        if field == 'archive-rights':
            continue
        if field == 'document' and use.get('record'):
            from familiar.checks.engine import record_path

            from .subjects import closure
            path = record_path(instance, use['record'])
            record = load(path, {})
            resolved = closure(instance, {'record': use['record'], **({'excerpt': use['excerpt']} if use.get('excerpt') else {})}, shape='source', people=known)
            if (not use.get('excerpt') and record.get('privacy') in {'living', 'living-possible'}) or any(
                    life_status(known[subject], privacy) != 'dead' for subject in resolved.people):
                removed.append(use['item'] + ':document')
            continue
        status = life_status(known.get(pid, {'id': pid}), privacy)
        if use.get('generated') and (status != 'dead' or use.get('subject_child')):
            removed.append(use['item'] + ':generated:' + str(pid))
        if use.get('permission') == 'never-if-living' and status != 'dead':
            removed.append(use['item'] + ':' + field + ':' + str(pid))
        if pid not in known or (status != 'dead' and field not in {'name', 'kinship'}):
            removed.append(use['item'] + ':' + field + ':' + pid)
    safety = _safety_inputs(instance, {u['person'] for u in uses if u['person']}, uses)
    old = manifest.get('review', {}).get('safety', {})
    if safety.get('people') != old.get('people'):
        removed.extend(u['item'] + ':review-again:person-safety' for u in uses if u['person'])
    for key in ('closed_topics', 'lists', 'archive_rights', 'trust'):
        if safety.get(key) != old.get(key):
            removed.extend(u['item'] + ':review-again:' + key for u in uses if key != 'archive_rights' or u['field'] == 'archive-rights')
            if not uses:
                removed.extend(manifest['files'])
    if removed:
        raise ValueError('withdrawn generation; remove: ' + ', '.join(sorted(set(removed))))


def generation_status(instance, out):
    _, manifest = _checked_generation(instance, out)
    if manifest.get('review', {}).get('state') == 'host-private':
        instance = display_instance(instance)
    changed = manifest['inputs'] != fingerprints(instance)
    return {'state': 'outdated' if changed else manifest['review']['state'],
            'changed_inputs': [p for p, value in fingerprints(instance).items() if manifest['inputs'].get(p) != value],
            'remove': [], 'unreviewed': manifest['review']['unreviewed']}


@boundary('writer')
def desk_secret(instance, value):
    """Desk credentials and deployment coordinates have exactly one ignored file."""
    from familiar.desk.model import secret_path
    path = secret_path(instance)
    ignore = instance.root / '.gitignore'
    if not ignore.is_file() or '.secrets/' not in ignore.read_text(encoding='utf-8').splitlines():
        raise ValueError('Add .secrets/ to the instance .gitignore before provisioning')
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    if temporary.is_symlink() or path.is_symlink():
        raise ValueError('Desk secret cannot be a symlink')
    _put(temporary, encode(value))
    temporary.chmod(0o600)
    os.replace(temporary, path)


def desk_private(instance, name, value):
    """Ignored desk handouts and transient CLI inputs; never delivery files."""
    if not re.fullmatch(r'[A-Za-z0-9_.-]+\.json', name):
        raise ValueError('Unsafe private desk filename')
    path = instance._inside('.secrets/' + name)
    ignore = instance.root / '.gitignore'
    if not ignore.is_file() or '.secrets/' not in ignore.read_text(encoding='utf-8').splitlines():
        raise ValueError('Add .secrets/ to the instance .gitignore before managing users')
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError('Desk secret cannot be a symlink')
    if value is None:
        path.unlink(missing_ok=True)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        _put(path, encode(value))
        path.chmod(0o600)
    return path


@contextmanager
def desk_cloud(instance, command):
    """One foreground cloud operation per family; kernel locks die with the process."""
    with _desk_lock(instance._inside('.state/desk-cloud.lock'), command):
        yield


@contextmanager
def desk_loopback(instance):
    with _desk_lock(instance.path('state') / 'feedback-upload.lock', 'desk feedback', blocking=True):
        yield


@contextmanager
def _desk_lock(path, command, *, blocking=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Keep the inode: unlinking a released lock permits two different lock owners.
    with path.open('a+b') as stream:
        stream.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK if blocking else msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
        except OSError:
            stream.seek(1)
            active = stream.read().decode('utf-8', errors='replace').strip() or 'desk cloud command'
            raise RuntimeError(f'{active} is running; retry {command} after it finishes') from None
        try:
            stream.seek(1)
            stream.truncate()
            stream.write(command.encode('utf-8'))
            stream.flush()
            yield
        finally:
            stream.seek(0)
            if os.name == 'nt':
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream, fcntl.LOCK_UN)


def correspondence_lock(instance):
    return _desk_lock(instance.path('state') / 'correspondence.lock', 'family correspondence', blocking=True)


def studio_lock(instance):
    return _desk_lock(instance.path('state') / 'studio-inputs.lock', 'studio inputs', blocking=True)


@boundary('writer')
def write_translation(instance, folder, key, change):
    """Read, merge and replace one translation table within the studio lock."""
    path = folder / 'translations.json'
    if (folder.parent != instance.path('feeds') or not path.is_relative_to(instance.root)
            or path.resolve() != path):
        raise ValueError('family writer cannot modify this translation path')
    _mutation_target(instance, path)
    with studio_lock(instance):
        if path.resolve() != path:
            raise ValueError('translation table path changed')
        table = json.loads(path.read_bytes()) if path.is_file() else {}
        row = change(table.get(key, {}))
        if table.get(key) != row:
            table[key] = row
            _replace_input(path, encode(table))
        return row


def _replace_input(path, raw):
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix='.tmp', delete=False) as stream:
        temporary = Path(stream.name)
    try:
        _put(temporary, raw)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


@boundary('writer')
def write_correspondence(instance, path, row, *, create=False):
    """Validate and atomically replace one letter while its read-modify-write lock is held."""
    from .restorations import preserve
    from .validation import validate_changes

    root = instance.path('correspondence')
    if path.parent != root or path.resolve() != path or not path.is_relative_to(instance.root):
        raise ValueError('family writer cannot modify this correspondence path')
    _mutation_target(instance, path)
    if path.exists():
        if create:
            raise ValueError('refusing to replace existing family data')
        preserve(json.loads(path.read_bytes()), row)
    elif not create:
        raise ValueError('No such correspondence')
    raw = encode(row)
    validate_changes(instance, [path], pending_letter=(path, row))
    path.parent.mkdir(parents=True, exist_ok=True)
    _replace_input(path, raw)


def access_verdict(instance, change, printed, *, first=False, reconcile=None):
    """Rewrite the access ledger alone. Nothing references it and executors hand in side by side while others write
    the family, so a verdict takes a lock and an atomic swap instead of a family-wide snapshot. A mismatched
    Markdown print can only be renewed by a reconciliation that validates the edits under the same lock."""
    from familiar.research.access_ledger import RECONCILE_HINT, print_path
    path, page = instance.path('access'), print_path(instance)
    if not path.is_relative_to(instance.root):
        raise ValueError('family writer cannot modify host-mapped external inputs')
    with _desk_lock(instance.path('state') / 'access-ledger.lock', 'research access', blocking=True):
        original = path.read_bytes() if path.is_file() else None
        data = json.loads(original) if original is not None else None
        kept = page.read_bytes() if page.is_file() else None
        if reconcile is not None and (original is None or kept is None):
            raise ValueError(f'reconciliation requires both {path.name} and {page.name}')
        if kept is not None:
            current = kept.decode('utf-8-sig').replace('\r\n', '\n')
            expected = printed({'places': []} if data is None else data)
            if reconcile is not None and current == expected:
                return
            if current != expected and reconcile is None:
                raise ValueError(f'{page} differs from the print of {path.name}. {RECONCILE_HINT}')
        value = reconcile(data, current) if reconcile is not None else change(data)
        new_page = printed(value).encode('utf-8') if first or kept is not None else None
        path.parent.mkdir(parents=True, exist_ok=True)
        if not first:
            _replace_input(path, encode(value))
        try:
            if new_page is not None:
                if (page.read_bytes() if page.is_file() else None) != kept:
                    raise ValueError(f'{page} changed while preparing the access ledger')
                _replace_input(page, new_page)
        except BaseException:
            if not first:
                if original is None:
                    path.unlink()
                else:
                    _replace_input(path, original)
            raise


def amendment_proposal(instance, row):
    """Write one proposal file: a correction kept beside the statement never waits for a family-wide snapshot."""
    path = instance.path('amendments') / (row['id'] + '.json')
    if not path.is_relative_to(instance.root):
        raise ValueError('family writer cannot modify host-mapped external inputs')
    with _desk_lock(instance.path('state') / 'amendments.lock', 'research amend', blocking=True):
        if path.exists():
            before = json.loads(path.read_text(encoding='utf-8-sig'))
            if any(before.get(k) != row[k] for k in ('person', 'field', 'original')):
                raise ValueError(f'{path.name} amends another statement; give this proposal its own --id')
        temporary = path.with_suffix('.tmp')
        _put(temporary, encode(row))
        os.replace(temporary, path)


def desk_transition(instance, value):
    """Resumable deployment bookkeeping, not a stored family data form."""
    path = instance._inside('.state/desk-transition.json')
    if value is None:
        path.unlink(missing_ok=True)
    else:
        temporary = path.with_suffix('.tmp')
        _put(temporary, encode(value))
        os.replace(temporary, path)


def coverage_inputs(instance):
    """Name, size and time of every file the host-private coverage block reads."""
    paths = set()
    for key in ('searches', 'records', 'versions'):
        base = instance.path(key)
        if base.is_dir():
            paths.update(p for p in base.rglob('*') if p.suffix in {'.json', '.jsonl'})
    paths.update((instance.root / 'research' / 'team').glob('**/corpus/records/*.json'))
    paths.add(instance.path('variant_overrides'))
    paths.add(instance.path('series'))
    paths.add(instance.path('access'))
    found = {}
    for p in sorted(paths):
        try:
            info = p.stat()
        except OSError:
            continue
        found[str(p)] = _metadata(p, info)
    return found


@contextmanager
def desk_reader(instance, active, *, save=False):
    """Reuse a private seal only while all of its semantic dependencies still match."""
    from .gate import publication
    from familiar.rules.roles import method_root
    active = display_instance(active)
    if active.root != instance.root:
        from familiar.desk.photo_choices import choice_inbox
        active._photo_choice_inbox = choice_inbox(instance)
    cache = _BuildCache(active)
    with _desk_lock(cache.root / '.publish.lock', 'desk build'):
        cache.load()
        token = _BUILD_CACHE.set(cache)
        try:
            watch = InputWatch(active)
            stamp = watch.stamp()
            inputs = fingerprints(active)
            selected = dict(inputs)
            # Pack UI prose is not reader data. Pack rules and every other byte
            # remain dependencies; only the desk dictionary is separated here.
            for pack in active.language_pack_data.values():
                selected[str(pack['path'])] = semantic_digest(
                    {k: v for k, v in pack['data'].items() if k != 'desk'})
            config = dict(active.config)
            selected[str(active.root / 'familiar.toml')] = semantic_digest(config)
            # The coverage block reads the selected source's journals and records,
            # including those not copied to the private display snapshot.
            selected['coverage'] = coverage_inputs(active)
            from datetime import date
            key = content_digest(encode([selected, cache.contract(), cache.research_code, date.today().isoformat(),
                {str(p): input_digest(p) for p in method_root().rglob('*') if p.is_file()}]))
            record = cache.root / 'reader.json'
            try:
                saved = json.loads(record.read_bytes())
                if not isinstance(saved, dict):
                    saved = {}
            except (OSError, ValueError):
                saved = {}
            secrets_root = instance._inside('.secrets')
            secrets_root.mkdir(parents=True, exist_ok=True)
            out = secrets_root / 'desk-reader-cache'

            def open_reader(path):
                root, manifest = _generation_manifest(active, path)
                if manifest.get('review', {}).get('state') != 'host-private':
                    raise ValueError('desk cache is not a private reader seal')
                _check_file_set(root, manifest)
                files, sources = {}, {}
                for name, digest in manifest['files'].items():
                    path = _relative(root, name)
                    value = cache.read(path)
                    if value.digest != digest:
                        raise ValueError('desk cache payload checksum mismatch: ' + name)
                    sources[digest] = value
                    files[name] = payload_bytes(value) if name.endswith(('.json', '.html', '.svg', '.js')) else value
                cache.reader_sources = sources
                return files

            # Keep the temporary generation shallower than its permanent cache.
            with tempfile.TemporaryDirectory(prefix='dr-', dir=secrets_root) as directory:
                staged = Path(directory) / 'r'
                files = None
                if saved.get('key') == key:
                    try:
                        files = open_reader(out)
                    except (OSError, ValueError, KeyError, TypeError):
                        pass  # The private seal can always be regenerated from checked inputs.
                if files is not None:
                    cache.kept.update(cache.root / path for path in saved['files'])
                    cache.used.update(saved['keys'])
                    cache.metrics['reader_reused'] = 1
                else:
                    reader = publication(active, 'reader-private')
                    save_private_reader(active, staged, reader, build_cache=cache)
                    files = open_reader(staged)
                    saved = {'key': key, 'files': sorted(p.relative_to(cache.root).as_posix() for p in cache.kept),
                             'keys': sorted(cache.used)}
                    cache.metrics['reader_rebuilt'] = 1
                if watch.stamp() != stamp or fingerprints(active) != inputs or coverage_inputs(active) != selected['coverage']:
                    raise ValueError('desk reader inputs changed during build')
                yield files, watch, stamp
                if save:
                    old = Path(directory) / 'old'
                    with cache.finish(record, None if cache.reader_unlinked else saved) as storage:
                        if (staged.exists() or cache.reader_unlinked) and out.exists():
                            out.rename(old)
                        try:
                            if staged.exists() and not cache.reader_unlinked:
                                staged.rename(out)
                        except BaseException:
                            if old.exists():
                                old.rename(out)
                            raise
                    size, removed, removed_bytes = storage
                    print(f'Desk storage: cache {size:,} bytes, site {cache.site_size:,} bytes, '
                          f'removed {removed:,} cache files ({removed_bytes:,} bytes)'
                          + (' and the reader copy' if cache.reader_unlinked else ''),
                          flush=True)
        finally:
            _BUILD_CACHE.reset(token)


@boundary('writer')
def store_desk(instance, bundle):
    """Commit only a decision-bound desk delivery, separate from reader releases."""
    from familiar.desk.build import DeskBundle
    from familiar.desk.model import decision, output, relative, secret_path, sha
    from familiar.desk.news import for_delivery
    from familiar.desk.photo_choices import choice_files, choice_inbox, choice_state
    if type(bundle) is not DeskBundle:
        raise TypeError('Desk writer requires a checked DeskBundle')
    bundle.check(instance)
    out = output(instance)
    secrets_root = instance._inside('.secrets')
    if not out.is_relative_to(secrets_root) or out == secrets_root or secret_path(instance).is_relative_to(out):
        raise ValueError('Desk output must be a separate directory below .secrets')
    if out.is_relative_to(secrets_root / 'desk-reader-cache'):
        raise ValueError('Desk output overlaps the private reader cache')
    # The lock belongs to the stable parent, never the directory being swapped.
    with _publisher(out.parent), tempfile.TemporaryDirectory(prefix='desk-build-', dir=out.parent) as directory:
        marker = instance._inside('.secrets/desk-build.json')
        staged = Path(directory) / 'site'
        staged.mkdir()
        try:
            old_manifest = json.loads(marker.read_bytes())
        except (OSError, ValueError):
            old_manifest = {}
        delivery = dict(bundle.files)
        graph = json.loads(payload_bytes(delivery['graph.json']))
        previous_rows = graph.get('announcements', [])
        has_hidden = 'hiddenAnnouncements' in graph
        for_delivery(graph, out, old_manifest, instance.id)
        if has_hidden or graph.get('announcements', []) != previous_rows:
            delivery['graph.json'] = encode(graph)
            reader_manifest = json.loads(delivery['reader-manifest.json'])
            reader_manifest['files']['graph.json'] = sha(delivery['graph.json'])
            delivery['reader-manifest.json'] = encode(reader_manifest)
        files, metadata = {}, {}
        cache = _BUILD_CACHE.get()
        shared = {}
        for name, content in delivery.items():
            path = relative(name)
            digest = files[name] = content_digest(content)
            if (not isinstance(content, StoredFile) and (cache is None or digest not in cache.reader_sources)
                    and old_manifest.get('files', {}).get(name) == digest):
                old = _relative(out, path)
                if old.is_file() and old_manifest.get('metadata', {}).get(name) == (info := _metadata(old)):
                    content = StoredFile(old, digest, info)
            target = staged / path
            if cache is None:
                _put(target, content)
            else:
                cache.put(target, content, digest, shared)
        metadata = {name: _metadata(staged / name) for name in files}
        if cache is not None:
            cache.site_size = sum(info[0] for info in metadata.values())
        _, decision_bytes = decision(instance)
        from datetime import UTC, datetime

        from familiar import __version__
        photo_choices = choice_state(choice_files(choice_inbox(instance)).values())
        manifest = {'schema_version': 1, 'family_id': instance.id,
                    'engine_version': __version__, 'built_at': datetime.now(UTC).isoformat(timespec='seconds'),
                    'decision_sha256': sha(decision_bytes), 'files': files, 'metadata': metadata,
                    'photo_choices': photo_choices}
        prepared = Path(directory) / 'build.json'
        _put(prepared, encode(manifest))
        bundle.check(instance)
        previous = Path(directory) / 'previous'
        if out.exists():
            out.rename(previous)
        try:
            staged.rename(out)
            os.replace(prepared, marker)
        except BaseException:
            if out.exists():
                out.rename(staged)
            if previous.exists():
                previous.rename(out)
            raise


@contextmanager
def desk_upload(instance, *, personal):
    """Stage only the verified hosted projection; local owner bytes stay intact."""
    from familiar.desk.build import CheckedDesk, hosted_files
    from familiar.desk.feedback import owner_only, research_feedback
    from familiar.desk.model import source
    from .gallery import photographs
    checked = CheckedDesk(instance)
    active = source(instance)
    public_ids = {p.stem for p in active._inside('family/feedback/inbox').glob('*.json')
                  if not owner_only(row := json.loads(p.read_bytes())) and not research_feedback(row)}
    files = hosted_files(checked.files, personal=personal, feedback_ids=public_ids,
                         shared_person=instance.config.get('publication', {}).get('shared_person'),
                         photos=photographs(active), allow_draft_frames=True)
    from .memory_visibility import check_delivery
    check_delivery(active, files)
    with tempfile.TemporaryDirectory(prefix='familiar-desk-upload-') as directory:
        root = Path(directory)
        for name, content in files.items():
            _put(_relative(root, name), content)
        checked.check()
        yield root, len(files)


@boundary('writer')
def save_demo_site(instance, out, bundle):
    """Store a checked fictional desk without granting real private publication."""
    from familiar.desk.build import DeskBundle
    if type(bundle) is not DeskBundle:
        raise TypeError('Demo writer requires a checked DeskBundle')
    if instance.config.get('family', {}).get('fictional') is not True:
        raise ValueError('Static demo export requires a fictional family')
    bundle.check(instance)
    out = _output_root(instance, out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError('output must be an empty directory')
    out.parent.mkdir(parents=True, exist_ok=True)
    with _publisher(out), tempfile.TemporaryDirectory(prefix='demo-site-', dir=out.parent) as directory:
        staged = Path(directory)
        for name, content in bundle.files.items():
            _put(_relative(staged, name), content)
        bundle.check(instance)
        for item in staged.iterdir():
            item.rename(out / item.name)


def attachment_path(instance, identity, n, kind, digest=None):
    """A received scan or photograph lies with the family's originals (outside git), by message and number."""
    import uuid
    if type(n) is not int or not 1 <= n <= 99 or not re.fullmatch(r'[a-z]{3,4}', kind or ''):
        raise ValueError('invalid attachment')
    if digest is not None and not re.fullmatch('[0-9a-f]{64}', digest):
        raise ValueError('invalid attachment digest')
    return instance.path('originals') / 'feedback' / str(uuid.UUID(identity)) / f'{digest or n}.{kind}'


def attachment_catalog(instance, identity):
    path = attachment_path(instance, identity, 1, 'pdf').with_name('added.json')
    rows = json.loads(path.read_bytes()) if path.is_file() else []
    if not isinstance(rows, list):
        raise ValueError('invalid received attachment catalog')
    return rows


def _feedback_uploads(instance):
    return instance.path('state') / 'feedback-upload'


@boundary('writer')
def desk_upload_ledger(instance, value=None):
    path = _feedback_uploads(instance) / 'slots.json'
    if value is None:
        return json.loads(path.read_bytes()) if path.is_file() else {}
    temporary = path.with_suffix('.tmp')
    _put(temporary, encode(value))
    os.replace(temporary, path)


def _publish_once(path, raw, staging=None):
    # Stage on the same filesystem, then publish atomically without replacing accepted bytes.
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = staging or path.parent
    staging.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=staging, suffix='.tmp', delete=False) as stream:
        staged = Path(stream.name)
        try:
            stream.write(raw)
            stream.close()
            if os.name == 'nt':
                staged.rename(path)  # Windows rename fails if the destination exists.
            else:
                os.link(staged, path)
        finally:
            staged.unlink(missing_ok=True)


@boundary('writer')
def desk_attachment_stage(instance, identity, first, n, part, raw=None):
    """Immutable, bounded bytes still on their way; None reads a part."""
    import uuid
    path = _feedback_uploads(instance) / str(uuid.UUID(identity)) / str(first) / f'{n}.{part}'
    if raw is None:
        return path.read_bytes() if path.is_file() else None
    try:
        _publish_once(path, raw)
    except FileExistsError:
        if path.read_bytes() != raw:
            raise ValueError('Upload part already received with different bytes') from None


def desk_attachment_parts(instance, identity, first):
    path = _feedback_uploads(instance) / identity / str(first)
    return {file.name for file in path.iterdir()} if path.is_dir() else set()


@boundary('writer')
def desk_expire_uploads(instance, ledger):
    root = _feedback_uploads(instance)
    for identity in root.iterdir() if root.is_dir() else ():
        if not identity.is_dir() or identity.is_symlink() or not identity.resolve().is_relative_to(root.resolve()):
            continue
        slot = ledger.get(identity.name)
        for path in identity.iterdir():
            if slot and path.name == str(slot['first']):
                continue
            if path.is_dir() and not path.is_symlink() and path.resolve().is_relative_to(root.resolve()):
                shutil.rmtree(path)
            else:
                path.unlink()
        if not any(identity.iterdir()):
            identity.rmdir()


@boundary('writer')
def desk_expire_feedback_writes(instance, now):
    """Reap temporary files abandoned by a process crash before atomic publication."""
    roots = (instance._inside('family/feedback/inbox'), instance.path('originals') / 'feedback')
    for root in roots:
        staging = root / '.incoming'
        if not staging.resolve().is_relative_to(root.resolve()):
            continue
        for path in staging.glob('*.tmp'):
            try:
                if path.stat().st_mtime + 86400 <= now:
                    path.unlink()
            except FileNotFoundError:
                pass


@boundary('writer')
def desk_feedback_file(instance, identity, n, kind, raw, digest=None):
    target = attachment_path(instance, identity, n, kind, digest)
    try:
        _publish_once(target, raw, target.parent.parent / '.incoming')
    except FileExistsError:
        if target.read_bytes() != raw:
            raise ValueError('Attachment collision; the received original was retained') from None


@boundary('writer')
def desk_add_feedback_file(instance, envelope, item, raw):
    """Publish a verified original, then index it without rewriting the words. Caller holds desk_loopback."""
    identity = envelope['id']
    catalog = attachment_catalog(instance, identity)
    for row in catalog:
        if row['sha256'] == item['sha256']:
            present = attachment_path(instance, identity, row['n'], row['kind'], row['sha256']).is_file()
            desk_feedback_file(instance, identity, row['n'], row['kind'], raw, row['sha256'])
            return not present
    legacy = envelope.get('files', [])
    existing = next((row for row in legacy if row['sha256'] == item['sha256']), None)
    number = existing['n'] if existing else max((row['n'] for row in legacy + catalog), default=0) + 1
    row = item | {'n': number}
    from familiar.desk.attachments import stored_attachment
    stored_attachment(row)
    desk_feedback_file(instance, identity, number, row['kind'], raw, row['sha256'])
    path = attachment_path(instance, identity, number, row['kind']).with_name('added.json')
    temporary = path.with_suffix('.tmp')
    _put(temporary, encode(catalog + [row]))
    os.replace(temporary, path)
    return True


@boundary('writer')
def desk_feedback(instance, identity, content, *, local=False, attachments=()):
    """Publish the immutable words first so each original has a durable record."""
    import uuid
    identity = str(uuid.UUID(identity))
    path = instance._inside('family/feedback/inbox/' + identity + '.json')
    try:
        _publish_once(path, content, path.parent / '.incoming')
    except FileExistsError:
        if path.read_bytes() != content:
            raise ValueError('Feedback collision; original narrator words were retained') from None
    for n, kind, raw in attachments:
        desk_feedback_file(instance, identity, n, kind, raw)
    from .correspondence import apply_feedback
    return apply_feedback(instance, json.loads(content), local=local)
