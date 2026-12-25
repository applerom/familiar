# START_MODULE_CONTRACT: MOD-DISPLAY-INPUTS
# PURPOSE: Select adopted research and archive dependencies without copying unrelated collector work.
# PRD_REF: docs/PRD.md#INSTANCE
# INVARIANTS:
# - research adoption without a media manifest follows the same nested citations without resolving images [review: engine lead]
# - display references select corpus records recursively by exact normalized filename stem, including papers explicitly scoped to a place in the family view [review: engine lead]
# - links from the separate association file and their adopted sources bind the display snapshot [test: tests/gate/test_data_guarantees.py::test_waiting_contribution_is_quarantined_then_applied_and_never_quietly_lost]
# - original, capture, import and media files enter a display snapshot only through declared references or its media manifest [review: engine lead]
# - a placed image adopts a registered paper even when its asset uses a different export name for the same bytes [test: tests/gate/test_clan_sign.py::test_clan_sign_obeys_picture_and_card_disclosure]
# - an image's provenance can adopt the rights record through registered original and treatment links [review: engine lead]
# - a path reference that the reader only tests for existence is a presence dependency: its name, size and time bind the snapshot, never its bytes [review: engine lead]
# - selected captures and alternate marked sheets bind their contents, including crops stored in a record [review: engine lead]
# - absolute originals resolve only within the family or its host-mapped originals root [test: tests/journeys/test_installed_engine.py::test_installed_engine]
# - build-local reference indexes reuse unchanged JSON; each check resolves distinct local paths anew [review: engine lead]
# - working search files enter output snapshots and watches only through explicit adoption [review: engine lead]
# - correspondence reply originals bind literal bytes, not existence placeholders [review: engine lead]
# - the gallery binds both archive pixels and any display derivative [review: engine lead]
# - feed assets enter a guest snapshot through their registered source or reader reference [review: engine lead]
# CHANGES_WITH:
# - MOD-FAMILY-WRITER
# - MOD-READER-ASSETS
# :END_MODULE_CONTRACT
import json
import os
import re
import stat
from collections import defaultdict
from functools import cache

from familiar.reader.crop_match import bound_reference, sheet_references
from familiar.reader.scans import CaptureReference, candidates, capture_path, paper_place

from .gate import file_text, files_under, is_file, within as _within
from .subjects import normalized

EXCLUDED = {'records', 'searches', 'originals', 'captures', 'imports', 'media', 'media_archive',
            'cases', 'versions', 'asks', 'questions', 'answers', 'correspondence', 'research_permission', 'variant_overrides',
            'working_version', 'card_reviews'}


def _references(path, record, derived, *, literal_originals=False, sheets=(), citations_only=False):
    refs, assets, local = set(), set(), set()

    def walk(value, key='', owner=False):
        if isinstance(value, dict):
            if key == 'sources':
                refs.update(normalized(k) for k in value)
            mine = owner or bool(derived) and any(isinstance(v, str) and v in derived
                                for v in (value.get('id'), value.get('sid'), key))
            for k, child in value.items():
                walk(child, k, mine and k == 'local')
        elif isinstance(value, list):
            for child in value:
                walk(child, key)
        elif isinstance(value, str):
            if key in {'record', 'records', 'sources', 'provenance', 'intake', 'basis', 'saved'}:
                refs.add(normalized(value))
            if citations_only:
                return
            if not record and key in {'local', 'saved_result', 'original', 'image', 'scan'} and value and not re.match(r'(?:[a-z]+:)?//|[a-z]+://', value, re.IGNORECASE):
                local.add((value, owner or literal_originals and key == 'original'))
            if key in {'asset', 'full', 'orig', 'originalAsset', 'cover'} and value.startswith('/') and not value.startswith('//'):
                assets.add(value[1:])
            assets.update(re.findall(r'(?:src=["\']|\]\()/([^"\'\s)<>]+)', value))

    values = []
    try:
        text = file_text(path, 'utf-8-sig')
        for line in text.splitlines() if path.suffix == '.jsonl' else [text]:
            try:
                values.append(json.loads(line))
            except ValueError:
                pass  # Copied forms own their complete diagnostics, including partial lines.
    except OSError:
        pass
    for value in values:
        walk(value)
    if citations_only:
        return refs, assets, local, ((), ())
    value = values[0] if values else None
    if (record and isinstance(value, dict) and value.get('kind') == 'index-entry'
            and isinstance(value.get('saved_result'), str) and value['saved_result'].strip()):
        local.add((value['saved_result'], False))
    captures, placed = (), []
    if record and isinstance(value, dict):
        captures = candidates(value)
        if sheets:
            placed.extend(ref for ref in sheet_references(value) if ref.locator in sheets)
        if isinstance(crops := value.get('crops'), list):
            for crop in crops:
                if (isinstance(crop, dict) and isinstance(crop.get('image'), str)
                        and (sheet := bound_reference(value, crop.get('cut_placement'), crop.get('sha256')))):
                    placed.extend((sheet, CaptureReference(crop['image'])))
    return refs, assets, local, (captures, tuple(placed))


def adopting_roots(instance):
    roots = [instance.path(k) for k in ('tree_snapshot', 'tree_metadata', 'feed_graph',
        'evidence', 'contributions', 'feeds', 'edition', 'gallery', 'world_map', 'memory',
        'identity_decisions', 'privacy', 'versions', 'cases')]
    if not getattr(instance, '_display_scope', False):
        roots.append(instance.path('correspondence'))
    return roots


def reference_paths(instance):
    """Authored state can adopt research by exact reference, regardless of directory."""
    return {p for root in adopting_roots(instance) for p in ([root] if is_file(root) else files_under(root))
            if p.suffix in {'.json', '.jsonl'}}


def research_adoption(instance):
    """(files, references, ...) of that closure, once per fixed set of inputs."""
    from .gate import shared
    return shared(instance, 'research-inputs', lambda: dependencies(instance, research_only=True))


def research_inputs(instance):
    """The same adoption closure used by validation, life assessment and snapshots."""
    if getattr(instance, '_immutable_snapshot', False) and hasattr(instance, '_research_inputs'):
        return instance._research_inputs
    files = research_adoption(instance)[0]
    if getattr(instance, '_immutable_snapshot', False):
        instance._research_inputs = files
    return files


def _place_record(path):
    try:
        record = json.loads(file_text(path, 'utf-8-sig'))
    except (OSError, ValueError):
        return False
    return (isinstance(record, dict) and normalized(record.get('id')) == normalized(path.stem)
            and bool(paper_place(record)))


def dependencies(instance, *, public=False, research_only=False, guest_scans=None, adopters=None):
    """Return (content files, record refs, presence files) for snapshot selection.

    The reader binds the bytes of selected record captures, registered media and
    originals that a registered derivative uses. Other reference checks bind presence.
    """
    from .writer import input_projection

    refs, files, assets, presence = set(), set(), set(), set()
    record_root, search_root = instance.path('records'), instance.path('searches')
    manifest = instance.path('media') / 'manifest.json'
    rows = []
    if (not research_only or adopters is not None) and is_file(manifest):
        try:
            value = json.loads(file_text(manifest, 'utf-8-sig'))
            rows = value.get('assets', []) if isinstance(value, dict) else []
        except ValueError:
            pass  # The manifest itself is fingerprinted; its consumer owns diagnostics.
    rows = [row for row in rows if isinstance(row, dict)
            and isinstance(row.get('file'), str)] if isinstance(rows, list) else []
    derived = {row['source_id'] for row in rows if isinstance(row.get('source_id'), str)}
    marked = defaultdict(set)
    if not research_only and not public:
        for row in rows:
            positions = row.get('cut_placements')
            if isinstance(positions, dict):
                for rid, placement in positions.items():
                    if isinstance(placement, dict) and isinstance(sheet := placement.get('sheet'), str):
                        marked[normalized(rid)].add(sheet)

    originals = None if research_only else instance.path('originals')

    @cache
    def directory(path):
        return path.resolve()

    def resolve(path):
        # Recheck final reparse points; shared parent directories resolve once
        # per dependency check, never across checks that might observe a retarget.
        try:
            info = path.lstat()
        except OSError:
            return path.resolve()
        if (path.name == '..' or stat.S_ISLNK(info.st_mode) or
                getattr(info, 'st_file_attributes', 0) &
                getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0)):
            return path.resolve()
        return directory(path.parent) / path.name

    @cache
    def local(value, needed=True):
        target = files if needed else presence
        if value.startswith('archive:'):
            from familiar.reader.documents import archive_member
            path = archive_member(originals, value[8:], resolve=resolve)
            if path is None:
                raise ValueError('display archive reference escapes originals')
            target.add(path)
        else:
            path = resolve(instance.root / value)
            if 'originals' in instance.host_paths and _within(path, originals):
                target.add(path)
            elif not _within(path, instance.root):
                raise ValueError('path leaves family root: ' + value)
            else:
                # Data kept outside git (captures, originals) resolves through the host map.
                target.add(instance.local(value) if instance.host_paths else path)

    context = tuple(sorted(derived))
    # Unused local links only participate in joins. A selected record capture
    # supplies real bytes to both the family and the signed-in guest reader.
    from .paper_withdrawals import Withdrawals
    paths_only = guest_scans is not None and not Withdrawals(instance)
    # Without a manifest no asset can adopt a record. Tree research only needs citations.
    citations_only = research_only and adopters is None
    def read(path, *, record=False):
        literal_originals = not citations_only and path.is_relative_to(instance.path('correspondence'))
        sheets = tuple(sorted(marked.get(normalized(path.stem), ()))) if record else ()
        found, media, links, (captures, placed) = input_projection(path, (record, context, literal_originals, sheets, citations_only),
            lambda: _references(path, record, derived, literal_originals=literal_originals, sheets=sheets,
                                citations_only=citations_only))
        refs.update(found)
        assets.update(media)
        if not research_only:
            for value, needed in links:
                local(value, (needed or public and record) and (not paths_only or literal_originals))
            for reference in captures:
                capture = capture_path(instance, reference, resolve=resolve)
                if capture is not None:
                    files.add(capture)
                    if capture.is_file():
                        break
            if not public:
                for reference in placed:
                    if capture := capture_path(instance, reference, resolve=resolve):
                        files.add(capture)

    paths = reference_paths(instance) if adopters is None else adopters
    if not research_only:
        from familiar.tree.amendments import read as proposals
        for path, row, problem in proposals(instance):
            if not problem and row.get('state') != 'declined':
                paths.add(path)
                refs.add(normalized(row['original']['source']))
    for path in paths:
        read(path)
    if research_only and not (refs or assets):
        return files, refs, set()
    from familiar.reader.assets import image_parents
    media_rows = {row['export']: row for row in rows if isinstance(row.get('export'), str)}
    media_digests = {name: row['sha256'] for name, row in media_rows.items() if isinstance(row.get('sha256'), str)}
    origin_records = defaultdict(set)
    ancestors = defaultdict(set)
    for row in rows:
        if not isinstance(digest := row.get('sha256'), str):
            continue
        parents = image_parents(row, media_rows)
        ancestors[digest].update(parents)
        origin = row.get('origin')
        if isinstance(origin, dict) and isinstance(origin.get('record'), str):
            for key in parents | {digest}:
                origin_records[key].add(normalized(origin['record']))
    adopted_assets = set()
    adopted_digests = set()
    records = set()
    candidates = [p for p in files_under(record_root) if p.suffix == '.json']
    if not research_only and not public:
        refs.update(normalized(path.stem) for path in candidates
                    if input_projection(path, 'place-paper', lambda: _place_record(path)))
    stems = [(p, normalized(p.stem)) for p in candidates]
    @cache
    def search_rows():
        searches = []
        for path in files_under(search_root):
            if path.suffix not in {'.json', '.jsonl'}:
                continue
            # Malformed/unreferenced working rows never become dependencies.
            try:
                text = file_text(path, 'utf-8-sig')
                ids = set()
                for line in text.splitlines() if path.suffix == '.jsonl' else [text]:
                    try:
                        row = json.loads(line)
                        if isinstance(row, dict) and isinstance(row.get('id'), str):
                            ids.add('search:' + normalized(row['id']))
                    except ValueError:
                        pass
                searches.append((path, ids))
            except OSError:
                pass
        return searches
    while True:
        digests = {media_digests[name] for name in assets - adopted_assets if name in media_digests}
        while digests:
            digest = digests.pop()
            if digest not in adopted_digests:
                adopted_digests.add(digest)
                refs.update(origin_records.get(digest, ()))
                digests.update(ancestors[digest] - adopted_digests)
        adopted_assets.update(assets)
        cited_searches = {p for p, ids in search_rows() if ids & refs} if any(ref.startswith('search:') for ref in refs) else set()
        added = ({p for p, stem in stems if stem in refs} | cited_searches) - records
        if not added:
            break
        records.update(added)
        for path in added:
            read(path, record=_within(path, record_root))
    files.update(records)
    if research_only:
        return files, refs, set()
    for path in instance.path('imports').glob('*.json'):
        if normalized(path.stem) in refs:
            files.add(path)
    files.add(manifest)  # Absence is also a dependency, including legacy media.
    if guest_scans is not None and manifest.is_file():
        # Materialize the same pictures and readings as the family. The guest
        # projection below the snapshot decides which of these bytes may leave.
        films = list(instance.path('feeds').glob('*/film.json'))
        for row in rows:
            path = resolve(manifest.parent / row['file'])
            if not _within(path, manifest.parent):
                raise ValueError('display media path escapes its root')
            if row.get('export') in assets or row.get('source_id'):
                files.add(path)
        from .gallery import files as photo_files, photographs
        for asset, photo in photographs(instance).items():
            if asset in assets:
                files.update(photo_files(instance, asset, photo))
        if films:
            from familiar.desk.film import MAX_BYTES
            from familiar.reader.assets import contained
            for film in films:
                path = contained(manifest.parent, f'films/{film.parent.name}.mp4')
                if path.is_file() and path.stat().st_size <= MAX_BYTES:
                    files.add(path)
                else:
                    presence.add(path)
        return files, refs, presence - files
    from .gallery import files as photo_files, photographs
    try:
        for asset, photo in photographs(instance).items():
            files.update(photo_files(instance, asset, photo))
    except (ValueError, OSError, TypeError):
        pass  # The staged gallery check names invalid rows.
    if manifest.is_file():
        for row in rows:
            path = resolve(manifest.parent / row['file'])
            if not _within(path, manifest.parent):
                raise ValueError('display media path escapes its root')
            files.add(path)
    else:
        for asset in assets:
            for key in instance.config.get('media_roots', ['media', 'media_archive']):
                root = instance.path(key)
                path = (root / asset).resolve()
                if not path.is_relative_to(root):
                    raise ValueError('display asset escapes its root')
                files.add(path)
    return files, refs, presence - files
