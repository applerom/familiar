# START_MODULE_CONTRACT: MOD-FAMILY-GATE
# PURPOSE: Separate own-item intake validation from family-wide publication form guarantees.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - draft frames may be read locally and prevent external release of their feeds [test: tests/gate/test_data_guarantees.py::test_draft_frames_stay_home]
# - guest output checks adopted forms and the outside projection without materializing unrelated feeds [review: engine lead]
# - chapter media omissions report the host and reader projections as advice [review: engine lead]
# - delivered feed status contains only public review state and page identifiers [test: tests/gate/test_data_guarantees.py::test_f8_review_binds_exact_bytes]
# - every engine function that mutates, publishes or reads family data is a registered boundary and serializes only the sealed projection [review: engine lead]
# - research lookups (forms, compare, person) are registered boundaries without the family verdict; they publish nothing [review: engine lead]
# - one verdict or one checked call reads fixed inputs: derived reads are shared inside it; the final fingerprint comparison still rejects any change [review: engine lead]
# - a transaction lays its proposed bytes over the live files of one read scope; readers of a changed path use file_bytes, is_file, files_under and modified [review: engine lead]
# CHANGES_WITH:
# - MOD-HOST-TEXT (private host views use snapshot and a non-publishable working seal)
# - MOD-RESEARCH-COVERAGE-DISPLAY (the host-private reader graph gets a person coverage block from the host instance)
# - MOD-CHECKS-ENGINE
# - MOD-INSTANCE-VALIDATION
# - MOD-OUTPUT-REVIEW
# - MOD-SUBJECT-CLOSURE
# - docs/reader-export.md (private review material uses current reader units)
# :END_MODULE_CONTRACT
"""The family gate: forms, recursive acceptance, and publication privacy together.

Registered adapters share validation. Reader serialization accepts only declared
projections produced here; the engine writer enforces own-item validation and
checked generation commits. Private transforms do not certify their inputs.
Historical truth and semantic interpretation of prose still require review.
"""
import gc
import os
import stat
import time
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from pathlib import Path

from familiar.instance.research_forms import CLEAN, PREVIEW

from .research_forms import acceptance_error

BOUNDARIES = {}
QUARANTINE = {}  # family root -> rows the last verdict left waiting; desk build names them, publish counts them
_FIXED = ContextVar('familiar_fixed_inputs', default=None)
_OBSERVE = ContextVar('diagnostic_observer', default=None)


def observed(path):
    """Include a literal reference outside the usual data folders in a CLI diagnostic's inputs."""
    if observe := _OBSERVE.get():
        observe(path)
    return path


@contextmanager
def fixed_inputs(proposed=None):
    """One verdict or one checked call reads fixed inputs: derived reads are computed once.

    Checked calls compare input fingerprints before and after, so a change during the
    scope still fails. proposed: {path: bytes, or None for a removal} a transaction lays
    over the live files in a scope of its own, before any of them is written.
    """
    if proposed is None and _FIXED.get() is not None:
        yield
        return
    token = _FIXED.set({('bytes', str(path)): raw for path, raw in (proposed or {}).items()}
                       | ({'proposed': {str(path): raw for path, raw in proposed.items()}} if proposed else {}))
    try:
        with resting_collector():
            yield
    finally:
        _FIXED.reset(token)


@contextmanager
def resting_collector():
    """A check or a build holds the whole family as millions of small objects and drops few of them: every pass of
    the cycle collector walks them all for nothing. Reference counting goes on freeing the rest."""
    collecting = gc.isenabled()
    gc.disable()
    try:
        yield
    finally:
        if collecting:
            gc.enable()


def shared(instance, name, produce):
    """produce() once per fixed-inputs scope and family view; callers treat the value as read-only."""
    memo = _FIXED.get()
    if memo is None:
        return produce()
    if (view := instance.__dict__.get('_shared_view')) is None:
        view = instance._shared_view = (str(instance.root), repr(sorted(instance.host_paths.items())))
    key = (name, *view,
           *(bool(getattr(instance, flag, False)) for flag in (
               '_display_scope', '_host_feedback', '_immutable_snapshot')))
    if key not in memo:
        memo[key] = produce()
    return memo[key]


def file_bytes(path):
    """The file as this check first saw it: one read for all its consumers."""
    memo = _FIXED.get()
    if memo is None:
        return path.read_bytes()
    key = ('bytes', str(path))
    if key not in memo:
        memo[key] = path.read_bytes()
    if memo[key] is None:
        raise FileNotFoundError(str(path))
    return memo[key]


def is_file(path):
    """path.is_file(), seeing what a transaction proposes to write or remove."""
    proposed = (_FIXED.get() or {}).get('proposed', {})
    return proposed[str(path)] is not None if str(path) in proposed else path.is_file()


def modified(path):
    """The file's modification time; a proposed file is written now."""
    return time.time() if str(path) in (_FIXED.get() or {}).get('proposed', {}) else path.stat().st_mtime


def file_text(path, encoding='utf-8'):
    """path.read_text over file_bytes, with the same newline translation."""
    raw = file_bytes(path)
    text = raw.decode(encoding)
    return text.replace('\r\n', '\n').replace('\r', '\n') if b'\r' in raw else text


def corpus_records(instance, *, known=None):
    """The records collectors keep under research/team/**/corpus/records, from one walk of the folders.

    known: an earlier answer of the same command. Only its folders are listed again, not the whole research tree."""
    memo = _FIXED.get() or {}
    if known is None and (key := ('corpus-records', instance.root)) in memo:
        return memo[key]
    walk = (os.walk(instance.root / 'research/team') if known is None else
            ((folder, (), os.listdir(folder)) for folder in {str(path.parent) for path in known} if os.path.isdir(folder)))
    return [Path(folder) / name for folder, _, names in walk
            if folder.replace(os.sep, '/').endswith('/corpus/records') for name in names if name.endswith('.json')]


def files_under(path):
    """Every file below a directory in path order, listed once per fixed set of inputs."""
    def listed():
        return sorted(Path(folder) / name for folder, _, names in os.walk(path) for name in names)
    memo = _FIXED.get()
    if memo is None:
        return listed()
    key = ('files', str(path))
    if key not in memo:
        found = listed()
        if below := {p: raw for p, raw in memo.get('proposed', {}).items() if within(p, path)}:
            found = sorted({p for p in found if str(p) not in below} | {Path(p) for p, raw in below.items() if raw is not None})
        memo[key] = found
    return memo[key]


def within(path, root):
    """path.is_relative_to(root) for absolute paths, without walking Path.parents."""
    path, root = os.path.normcase(str(path)), os.path.normcase(str(root))
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def hidden(path, root):
    """Whether the root's own name or anything on the way from it to the path starts with a dot."""
    return os.sep + '.' in os.sep + str(path)[len(str(root.parent)):].lstrip(os.sep)


def packed(path):
    """Whether this reading took the file from the family pack: an ordinary file whose stamp has not moved."""
    return str(path) in (_FIXED.get() or {}).get('packed-files', ())


def reading_path(path):
    """Only for file_text reads. Packed bytes already passed lstat as ordinary files."""
    memo = _FIXED.get()
    if memo is not None and str(path) in memo.get('packed-files', ()):
        return _in_directory(path, memo)
    return resolved(path)


def resolved(path):
    """Path.resolve that follows a shared parent directory once per fixed set of inputs, every final link anew."""
    observed(path)
    memo = _FIXED.get()
    if memo is None:
        return path.resolve()
    try:
        info = path.lstat()
        link = stat.S_ISLNK(info.st_mode) or (getattr(info, 'st_file_attributes', 0)
                                              & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0))
    except FileNotFoundError:
        link = False  # A missing name has nothing to follow below its directory.
    except OSError:
        link = True
    if link or path.name in ('', '..'):
        return path.resolve()
    return _in_directory(path, memo)


def _in_directory(path, memo):
    key = ('directory', str(path.parent))
    if key not in memo:
        memo[key] = path.parent.resolve()
    return memo[key] / path.name


class GateBlocked(ValueError):
    pass


def boundary(kind):
    """Register adapters at their definition, and enforce before their body runs."""
    def decorate(fn):
        @wraps(fn)
        def guarded(instance, *args, **kwargs):
            private_display = (kwargs.get('host_private') is True or
                (kind == 'tree-view' and kwargs.get('view') == 'working') or
                (fn.__name__ == 'publication' and (args[0] if args else kwargs.get('kind')) == 'reader-private'))
            host_working = (kind == 'working' or
                (fn.__name__ == 'publication' and (args[0] if args else kwargs.get('kind')) == 'host'))
            if private_display:
                from .writer import display_instance
                instance = display_instance(instance)
            elif host_working:
                from .writer import host_instance
                instance = host_instance(instance)
            elif kind in {'output', 'research', 'tree-view'} and (
                    getattr(instance, '_display_scope', False) or getattr(instance, '_host_feedback', False)):
                from .writer import fresh
                instance = fresh(instance)
                instance._display_scope = False  # A private scope cannot narrow a public adapter.
                instance._host_feedback = False
            # Research lookups (forms, compare, person) answer the researcher from what they read and
            # publish nothing: no family-wide verdict, so a half-written record never blocks them.
            checked_output = kind in {'output', 'tree-view', 'working'}
            working_tree = (kind == 'working' or (kind == 'tree-view' and kwargs.get('view') == 'working') or
                            kwargs.get('host_private') is True or
                            (fn.__name__ == 'publication' and (args[0] if args else kwargs.get('kind')) in {'host', 'correspondence', 'reader-private'}))
            gated = kind not in {'diagnostic', 'transaction', 'writer', 'consume', 'research'} and not working_tree

            def verdict():
                active = getattr(instance, 'instance', instance)
                if not (getattr(active, '_legacy_rules', False) and 'schema_version' not in active.config):
                    require(active)
            if not checked_output:
                if gated:
                    verdict()
                return fn(instance, *args, **kwargs)
            from .writer import fingerprints
            # A guest has a narrower, sealed snapshot. Validate it once inside publication,
            # before using any graph data. Its own check replays the same dependency policy.
            if fn.__name__ == 'publication' and (args[0] if args else kwargs.get('kind')) == 'guest':
                with fixed_inputs():
                    return fn(instance, *args, **kwargs)
            with fixed_inputs():
                before = fingerprints(instance)
                if gated:
                    verdict()
                if before != fingerprints(instance):
                    raise GateBlocked('Family gate blocked: inputs changed during validation')
                result = fn(instance, *args, **kwargs)
                if before != fingerprints(instance):
                    raise GateBlocked('Family gate blocked: inputs changed during output')
                return result
        BOUNDARIES[fn.__module__ + '.' + fn.__qualname__] = (kind, guarded)
        return guarded
    return decorate


def assertions(value):
    if isinstance(value, dict):
        if error := acceptance_error(value):
            yield error
        for child in value.values():
            yield from assertions(child)
    elif isinstance(value, list):
        for child in value:
            yield from assertions(child)


def require_assertions(value):
    errors = list(assertions(value))
    if errors:
        raise ValueError('; '.join(errors))


def evaluate(instance, registry=None, *, editorial=False, feeds=None):
    with fixed_inputs():
        return _evaluate(instance, registry, editorial=editorial, selected=feeds)


def _evaluate(instance, registry=None, *, editorial=False, selected=None):
    """selected: feed ids a writer asks about. Only their files and pages are read; require() never narrows."""
    from familiar.checks.engine import _inspect_family
    from familiar.rules.cascade import Registry
    from familiar.rules.roles import method_root

    from .validation import _forms
    from .writer import fresh
    from familiar.check_policy import decision, finding
    try:
        instance = fresh(instance)
        registry = Registry(method_root() / 'rules', instance)
    except (ValueError, OSError) as exc:
        forms = {'valid': False, 'errors': [{'location': 'configuration', 'message': str(exc), 'weight': 'family-gate'}],
                 'data_files': {}, 'first_chapter_missing': ['resolve validation errors'],
                 'full_cycle_missing': ['resolve validation errors'], 'unverified': []}
        configuration = finding({'certainty': 'finding', 'rule': 'FORMS', 'check': 'family-gate',
                              'scope': 'family', 'chapter_id': None, 'location': 'configuration',
                              'mode': 'block', 'exception': None, 'message': str(exc)}, 'family-gate')
        blocked = configuration['mode'] == 'block'
        return {'valid': not blocked, 'blocked': blocked, 'forms': forms, 'coverage': [],
                'findings': [configuration]}
    if selected:
        own = {path for feed in selected for path in (instance.path('feeds') / feed).glob('*.json')}
        forms = _forms(instance, {str(path) for path in own}, own=own)
    else:
        forms = _forms(instance, editorial=editorial)
        QUARANTINE[str(getattr(instance, '_snapshot_source_root', instance.root))] = forms.get('quarantine', [])
    try:
        result = _inspect_family(registry, selected)
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
        result = {'findings': [], 'coverage': [], 'blocked': True}
        forms['errors'].append({'location': 'family data', 'message': str(exc), 'weight': 'family-gate'})
    for error in forms['errors']:
        result['findings'].append({'certainty': 'finding', 'rule': 'TRUST-04' if 'accept' in error['message'] else 'FORMS',
            'check': 'family-gate', 'scope': 'family', 'chapter_id': None,
            'location': error['location'], 'mode': 'block', 'exception': None,
            'weight': error.get('weight'), 'message': error['message']})
    for advice in forms.get('advice', []):
        result['findings'].append(dict(advice, certainty='review', rule='UNWEIGHTED', check='unweighted',
                                       scope='family', chapter_id=None, mode='advise', exception=None))
    result['blocked'] = result['blocked'] or bool(forms['errors'])
    result['valid'] = not result['blocked']
    result['forms'] = forms
    if not result['blocked']:
        from familiar.feeds.service import _materialize, folders

        from .narrative import prose_review
        from .publication import media_omissions, scan, scan_assets
        asset_errors, asset_seen = [], set()
        feeds = []
        try:
            for folder in folders(instance):
                if selected and folder.name not in selected:
                    continue
                data, details = _materialize(instance, folder)
                if editorial:
                    from familiar.feeds.rhythm import advice, measure
                    result['findings'].append(dict(certainty='review', rule='UNWEIGHTED', check='feed-rhythm',
                        scope='feed:' + folder.name, chapter_id=None, location=folder.name,
                        mode='advise', exception=None, message=advice(data, *measure(instance, data, registry))))
                result['findings'].extend(dict(certainty='review', rule='UNWEIGHTED', check='unweighted',
                    scope='feed:' + folder.name, chapter_id=None, location=folder.name,
                    mode='advise', exception=None, message=note) for note in details.get('advice', []))
                result['findings'].extend(dict(certainty='review', rule='TRUST-06', check='narrative-attribution',
                    scope='feed:' + folder.name, chapter_id=None, location=where,
                    mode='advise', exception=None, message=note) for where, note in prose_review(instance, data))
                feeds.append(data)
                projected = scan(instance, data, 'feed')
                scan_assets(instance, projected, errors=asset_errors, seen=asset_seen)
                from familiar.checks.engine import inspect_text
                coverage = next(c for c in result['coverage'] if c['feed'] == folder.name)
                for i, chapter in enumerate(data['chapters']):
                    result['findings'].extend(inspect_text(registry, chapter,
                        f'feed:{folder.name}/chapter:{i}', coverage=coverage))
                result['findings'].extend(inspect_text(registry,
                    {k: v for k, v in data.items() if k != 'chapters'},
                    f'feed:{folder.name}', shape='feed', coverage=coverage))
            # Advise from the outside view of all feeds, with shared media attribution.
            for row in media_omissions(instance, feeds) if feeds else ():
                result['findings'].append(dict(certainty='review', rule='TRUST-06', check='media-omitted',
                    scope='feed:' + row['feed'], chapter_id=row['chapter'], location=row['field'],
                    mode='advise', exception=None, message=f"Outside view withholds {row['field']} {row['item']}: {row['reason']}. For public delivery, use a deceased-only picture or a separately attributed literal excerpt.", omission=row))
            if editorial:
                result['editorial_feeds'] = feeds
        except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
            result['blocked'], result['valid'] = True, False
            message = str(exc)
            rule = next((f'TRUST-{n:02}' for n in range(1, 13) if f'TRUST-{n:02}' in message), 'FORMS')
            result['findings'].append({'certainty': 'finding', 'rule': rule, 'check': 'publication-projection',
                'scope': 'family', 'chapter_id': None, 'location': 'publication', 'mode': 'block',
                'exception': None, 'message': message})
        for error in asset_errors:
            result['blocked'], result['valid'] = True, False
            result['findings'].append({'certainty': 'finding', 'rule': 'FORMS',
                'check': 'publication-projection', 'scope': 'family', 'chapter_id': None,
                'location': error['location'], 'mode': 'block', 'exception': None,
                'message': error['message']})
    result['findings'] = [finding(f, f.get('weight', f['check'])) for f in result['findings']
                          if decision(f.get('weight', f['check'])) != 'delete']
    result['blocked'] = any(f['mode'] == 'block' and f['certainty'] == 'finding' for f in result['findings'])
    result['valid'] = not result['blocked']
    return result


def require(instance):
    try:
        result = evaluate(instance)
    except (ValueError, OSError, TypeError) as exc:
        raise GateBlocked('Family gate blocked: FORMS: ' + str(exc)) from exc
    if result['blocked']:
        raise GateBlocked('Family gate blocked: ' + '; '.join(f"{f['rule']}: {f['message']}" for f in result['findings'] if f['mode'] == 'block' and f['certainty'] == 'finding'))
    return result


@boundary('consume')
def guest_preview(instance, text):
    """A preview runs the same policy and byte checks as delivery."""
    return publication(instance, 'guest', for_review=True, selection=text)


@boundary('output')
def publication(instance, kind, feed=None, *, for_review=False, tree_enrich=None,
                host_view='summary', selection=None, desk_notes=False):
    """Only serializer input factory: closed output kinds, private immutable source copy."""
    import json

    from familiar.feeds import service
    from familiar.feeds.flow import require_finished

    from .publication import PaperWords, _seal, check_public_files, public_references, restrict_graph, scan, scan_assets
    from .review import _output_uses, _review_manifest, _review_units
    from .writer import snapshot

    if tree_enrich is not None and (kind != 'tree' or not callable(tree_enrich)):
        raise ValueError('tree_enrich must be callable and is only supported for tree publications')
    guest_scans = None
    if kind == 'guest':
        from familiar.reader.guest import prepare
        selection, guest_scans = prepare(selection)
    with snapshot(instance, guest_scans=guest_scans) as (active, inputs):
        private = kind == 'reader-private'
        paper_words = PaperWords()
        if kind == 'guest':
            from .validation import _forms
            forms = _forms(active)
            if forms['errors']:
                raise GateBlocked('; '.join(e['message'] for e in forms['errors']))
            verdict = {'valid': True, 'forms': forms}
        elif kind in {'host', 'correspondence', 'reader-private'}:
            verdict = {'valid': True, 'state': 'host-private' if private else 'working'}
        else:
            verdict = require(active)
        def original_locations(value):
            if isinstance(value, dict):
                return {k: original_locations(v) for k, v in value.items()}
            if isinstance(value, list):
                return [original_locations(v) for v in value]
            if isinstance(value, str):
                return value.replace(str(active.root), str(instance.root))
            return value
        verdict = original_locations(verdict)
        if kind == 'correspondence':
            from .correspondence_view import project
            from .writer import encode
            try:
                projected = project(active)
            except ValueError as exc:
                message = original_locations(str(exc))
                if message != str(exc):
                    raise ValueError(message) from exc
                raise
            data = scan(active, projected, 'correspondence-view')
            result = _seal(inputs, {'correspondence.json': encode(data)}, data, verdict,
                           {'state': 'working', 'kind': 'correspondence'})
            result.check(instance)
            return result
        if kind == 'host':
            from .host_text import _build
            try:
                data, source_review, uses = _build(active, host_view, selection, feed)
            except ValueError as exc:
                message = original_locations(str(exc))
                if message != str(exc):
                    raise ValueError(message) from exc
                raise
            data = scan(active, data, 'host-text')
            files = {'host.txt': (data['text'] + '\n').encode('utf-8')}
            review = source_review or _review_manifest(
                active, _review_units(active, 'host', data, files), uses)
            review = dict(review, state='working', kind='host')
            result = _seal(inputs, files, data, verdict, review)
            result.check(instance)
            return result
        elif kind == 'feeds':
            data = []
            for folder in service.folders(active, feed):
                result, _ = service._materialize(active, folder)
                require_finished([result])
                data.append(scan(active, result, 'feed', paper_words=paper_words))
            uses = _output_uses(active, kind, data, feed)
            data = public_references(active, data)
            files = {'feeds.json': (json.dumps(data, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2) + '\n').encode()}
        elif kind == 'guest':
            from familiar.reader.guest import paper_surfaces, piece
            data, files, uses, omitted, anchors = piece(active, selection, paper_words)
            # The packaged runtime and bundled vocabulary are identical on every
            # desk. Only the marked-up index, graph, profile, readings and sheets
            # contain family material. Review still binds every deployed byte.
            check_public_files(active, {k: v for k, v in paper_surfaces(files, data) if not k.startswith(
                ('piece/assets/', 'piece/desk/')) and k not in ('piece/LICENSE', 'piece/THIRD_PARTY_NOTICES.txt')}, paper_words)
            review = _review_manifest(active, _review_units(active, kind, data, files), uses, languages=active.reader_languages)
            from familiar.reader.guest import verify_piece
            verify_piece(files, data, review['review_units'])
            if not for_review and (review['state'] != CLEAN or not review['attestations']):
                raise GateBlocked('Guest cut needs independent reading of these exact files and permissions')
            review.update(kind=kind, feed=None, languages=list(active.reader_languages))
            if for_review:
                review['state'] = PREVIEW
            result = _seal(inputs, files, data, dict(verdict, omitted=omitted,
                           state='working' if for_review else CLEAN), review, guest_scans=guest_scans,
                           guest_anchors=anchors)
            result.check(instance)
            return result
        elif kind == 'tree':
            from familiar.tree.builder import _build
            from familiar.tree.canonical import encode
            from familiar.reader.card_reading import separate_notes
            graph = _build(active, enrich=tree_enrich)
            for source in graph['sources'].values():
                source.pop('image', None)
                source.pop('photoAsset', None)
            graph = restrict_graph(active, graph, paper_words=paper_words)
            separate_notes(active, graph, None)
            data = scan(active, graph, 'graph')
            scan_assets(active, data)
            uses = _output_uses(active, kind, data, feed)
            data = public_references(active, data, graph=data)
            files = {'graph.json': encode(data).encode('utf-8')}
        elif kind in {'reader', 'reader-private'}:
            from familiar.instance.edition import announcements
            from familiar.reader.assets import catalog, dependencies, tree_icons, used_assets
            from familiar.reader.documents import _local_sources
            from familiar.reader.export import encode, external_links
            from familiar.reader.graph import _assemble, paper_attribution, show_probable_identities
            from familiar.reader.card_reading import OWNER_NOTES, apply_places
            from familiar.rules.cascade import Registry
            from familiar.rules.roles import method_root
            from .paper_withdrawals import Withdrawals
            withdrawals = Withdrawals(active)
            owner_notes = {} if private and desk_notes else None
            graph = _assemble(active, for_review=for_review, host_private=private,
                              paper_words=None if private else paper_words, withdrawals=withdrawals,
                              owner_notes=owner_notes)
            if private:
                # The display snapshot holds no search journals; the host's own instance supplies the coverage block.
                from familiar.research.coverage_display import attach
                attach(instance, graph, inputs=inputs)
            withdrawn_assets = {name.lstrip('/') for name in withdrawals.assets}
            omitted = paper_words.withheld_assets | withdrawn_assets
            digests = paper_words.withheld_media_digests | withdrawals.digests
            # Erased media may still have an authored manifest reference.
            media = catalog(active, omitted=withdrawn_assets)
            # Document rendering can create new URLs after the graph has been projected.
            # Bind that stage to the same decision before following any asset dependency.
            media = {name: item for name, item in media.items() if name not in omitted}
            documents, scan_sources = _local_sources(active, graph, media, host_private=private, withheld=digests,
                withdrawn_records={ref for kind, ref in withdrawals.refs if kind == 'record'})
            paper_attribution(graph)
            if private:
                show_probable_identities(graph)
                if owner_notes:
                    for alias, pid in graph.get('presentationAliases', {}).items():
                        if alias in owner_notes:
                            rows = owner_notes.pop(alias)
                            existing = owner_notes.setdefault(pid, [])
                            existing.extend(row for row in rows if row not in existing)
            apply_places(active, graph)
            allowed = Registry(method_root() / 'rules', active).resolve_setting('media.external_embeds').value
            graph = external_links(graph, allowed)
            hidden = list(announcements(active, graph, 'hide_announcements'))
            if news := [row for row in announcements(active, graph) if row not in hidden
                        and {'feed': row.get('feed')} not in hidden]:
                graph['announcements'] = news
            if private and hidden:
                graph['hiddenAnnouncements'] = hidden
            graph = scan(active, graph, 'graph', host_private=private)
            family = dict(active.config['family'], languages=list(active.reader_languages))
            family.setdefault('fictional', False)
            profile = scan(active, {'schema_version': 1, 'family': family, 'data': 'graph.json', 'reader_names': {}}, 'profile')
            # An older desk can register the very page we now generate. Its
            # references should resolve to the newly checked reading.
            for name in media.keys() & documents.keys():
                legacy = media[name][0]
                owner = graph['sources'].get(legacy.get('source_id'), {})
                if legacy.get('kind') == 'record-page' and owner.get('asset') == '/' + name:
                    del media[name]
            if clash := sorted(media.keys() & documents.keys()):
                raise ValueError(f'{len(clash)} registered media rows in media/manifest.json export a document page '
                                 f'the engine now generates ({", ".join(clash[:3])}{", ..." if len(clash) > 3 else ""}); '
                                 'remove those rows from the manifest and keep the files')
            faces = {}
            if not private:
                from .gallery import external_faces, photographs
                from .writer import reader_media

                uses = _output_uses(active, kind, graph, feed)
                graph, faces, originals = external_faces(
                    graph, photographs(active), lambda name: reader_media(media[name][1], media[name][0], name))
                media = {name: item for name, item in media.items() if name not in originals}
                if faces.keys() & (media.keys() | documents.keys()):
                    raise ValueError('A face rendition takes a registered reader asset name')
                documents.update(faces)
            used = dependencies(used_assets(graph, media.keys() | documents.keys() | omitted), media, documents,
                                omitted=omitted)
            if not private:
                graph = public_references(active, graph, graph=graph)
            files = {'reader-profile.json': encode(profile),
                     **{key: value for key, value in documents.items() if key in used}}
            for name in sorted(used):
                if name in media:
                    row, source = media[name]
                    from .writer import reader_media
                    files[name] = reader_media(source, row, name)
            tree_icons(graph, files, scan_sources)
            files['graph.json'] = encode(graph)
            from .writer import content_digest
            manifest = {'schema_version': 1, 'family_id': active.id, 'state': 'host-private' if private else CLEAN,
                        'files': {name: {'sha256': content_digest(value),
                                          **({'source_sha256': scan_sources[name]} if name in scan_sources else {}),
                                          **({'id': media[name][0]['id'], 'kind': media[name][0]['kind']} if name in media else {})}
                                  for name, value in sorted(files.items())}}
            if digests and any(row['sha256'] in digests or row.get('source_sha256') in digests
                               or name in media and media[name][0].get('source_sha256') in digests
                               for name, row in manifest['files'].items()):
                raise ValueError('TRUST-06: reader output contains a withheld image or a derivative of its bytes')
            if private:
                manifest['inputs'] = inputs
                if owner_notes is not None and (owner_notes or any(
                        p.get('storyTranslationsStale') for p in graph['people'].values())):
                    files[OWNER_NOTES] = encode(owner_notes)
                    manifest['files'][OWNER_NOTES] = {'sha256': content_digest(files[OWNER_NOTES])}
            files['bundle.json'] = encode(manifest)
            data = manifest
        else:
            raise ValueError('unknown declared publication kind')
        if private:
            review = {'kind': kind, 'state': 'host-private', 'unreviewed': []}
            if for_review:
                # Review the exact local projection, using the reader's existing
                # units and binding. Never transfer approval of different bytes.
                review = _review_manifest(active, _review_units(active, 'reader', graph, files),
                                          _output_uses(active, 'reader', graph), languages=active.reader_languages)
                review.update(kind=kind, feed=None, languages=list(active.reader_languages), state='host-private')
            result = _seal(inputs, files, data, verdict, review)
            result.check(instance)
            return result
        content = graph if kind == 'reader' else data
        languages = active.reader_languages if kind == 'reader' else active.languages
        review = _review_manifest(active, _review_units(active, kind, content, files), uses, languages=languages)
        if kind == 'reader':
            data['state'] = review['state']
            files['bundle.json'] = encode(data)
        if kind == 'feeds':
            reports = {item['id']: {'output': {'state': review['state'], 'unreviewed': [
                page for page in review['unreviewed'] if page.startswith('feed:' + item['id'] + '/')]}}
                for item in data}
            if active.config.get('family', {}).get('fictional'):
                reports = {'_about': 'Build status of an invented family.', 'fictional': True, **reports}
            files['status.json'] = (json.dumps(reports, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2) + '\n').encode()
        check_public_files(active, files, paper_words)
        if kind == 'reader' and not for_review and review['state'] == PREVIEW:
            raise GateBlocked('Unreviewed reader pages: ' + ', '.join(review['unreviewed']))
        review['kind'] = kind
        review['feed'] = feed
        review['languages'] = list(languages)
        result = _seal(inputs, files, data, verdict, review)
        result.check(instance)
        return result
