# START_MODULE_CONTRACT: MOD-INSTANCE-VALIDATION
# PURPOSE: Check authored family forms and references before reporting content readiness.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - protected life conflicts advise with participants, death evidence and a resolution [review: engine lead]
# - photo-treatment is a distinct image kind whose frame binding is checked at publication [review: engine lead]
# - misplaced family/requests data reports the configured asks path instead of silently disappearing [review: engine lead]
# - invalid settings and dangling adopted references cannot receive a valid report; collector-only form errors remain separate [review: engine lead]
# - empty folders do not count as chapter or cycle content [review: engine lead]
# - own-file checks name every selected finding without certifying unrelated files or publication [review: engine lead]
# - a transaction checks its own files and what they name; the whole tree is assessed only when its roots change [test: tests/instance/test_letters_page.py::test_a_write_does_not_read_the_whole_family]
# - absent source details remain null; literal fields need no invented transcript [review: engine lead]
# - editorial completeness does not block data validation [review: engine lead]
# - malformed documents, chapters and evidence containers report their file and repair form together [review: engine lead]
# - an index reading resolves its corpus record and can omit image snippets [review: engine lead]
# - full checks expose nonblocking birth-clan surname differences after identity resolution [review: engine lead]
# - search journal rows outside the ledger form are advice that names the migration command, never a refusal [review: engine lead]
# - a controlled saved zero supports only against arguments; missing read scope or doubtful queries remain unusable [review: engine lead]
# - whole and selected-file checks report rejected contributions with their claim and cause [review: engine lead]
# - all person references use applied contributions and resolve merged ids to active people [review: engine lead]
# - a correspondence aim resolves its people and linked research version [review: engine lead]
# - a change resolves only the people it names: snapshot cards directly, others through applied contributions and identities; a letter never merges the tree [test: tests/instance/test_letters_page.py::test_a_write_does_not_read_the_whole_family]
# - galleries bind each preserved original and rendition; opaque originals are not family forms [review: engine lead]
# - whole-instance storage advice reflects live disposable output even when the data verdict is reused [review: engine lead]
# - memoized verdicts recheck observed capture and archive dependencies; writes check the records adopted through their full citation chain [review: engine lead]
# CHANGES_WITH:
# - MOD-FAMILY-GATE (the shared family boundary contract)
# - docs/PRD.md#FORMS
# - MOD-RULES-CASCADE
# - MOD-INSTANCE-RESEARCH-FORMS
# - MOD-SEARCH-LEDGER (ledger findings)
# :END_MODULE_CONTRACT
import hashlib
import json
import math
import os
import re
import sys
import unicodedata
from collections.abc import Mapping
from functools import cached_property
from pathlib import Path

from .gate import boundary, file_bytes, file_text, files_under, fixed_inputs, hidden, is_file, within
from .research_forms import request_storage_errors
from familiar.check_policy import decision as check_decision


APPLIED = 'contributions-applied.json'


def applied_before(instance):
    """Contributions a full check of this root has seen applied: losing one is an error, not quarantine."""
    state = Path(getattr(instance, '_snapshot_state', None) or instance.path('state'))
    root = str(getattr(instance, '_snapshot_source_root', instance.root))
    try:
        rows = json.loads((state / APPLIED).read_text(encoding='utf-8')).get('roots', {})
        return set(rows.get(root, []))
    except (OSError, ValueError, AttributeError):
        return set()


def remember_applied(instance, report):
    """After a full check: what applied now, plus what applied before and still waits (stays an error)."""
    from .writer import state_memory
    root = str(instance.root)
    try:
        rows = json.loads((instance.path('state') / APPLIED).read_text(encoding='utf-8')).get('roots', {})
    except (OSError, ValueError, AttributeError):
        rows = {}
    lost = {e['location'] for e in report.get('errors', []) if 'applied before' in e.get('message', '')}
    keep = {f for f in rows.get(root, []) if str(instance.root / f) in lost}
    now = sorted(set(report.get('applied_contributions', [])) | keep)
    if rows.get(root) != now:
        state_memory(instance, APPLIED, {'roots': dict(rows, **{root: now})})


class InvalidChanges(ValueError):
    def __init__(self, instance, errors):
        super().__init__('; '.join(e['message'] for e in errors))
        self.details = '\n'.join(
            f"{e['location'].removeprefix(str(instance.root) + os.sep)}: {e['message']}"
            for e in errors)


# The roots of the tree: an edit here can change who is alive or joined anywhere, so the whole tree is assessed.
# An ask is put to a living holder and an editorial card to a known person of that same assessed tree.
TREE_ROOTS = ('tree_snapshot', 'identity_decisions', 'evidence', 'associations', 'privacy', 'tree_metadata', 'edition', 'asks')


class _Later(Mapping):
    """References read when something first names one. known: ids that need no reading of the rest."""

    def __init__(self, read, known=None):
        self.read, self.known = read, {} if known is None else known

    @cached_property
    def rows(self):
        return self.read()

    def __contains__(self, key):
        return key in self.known or key in self.rows

    def __getitem__(self, key):
        return self.known[key] if key in self.known else self.rows[key]

    def __iter__(self):
        return iter(dict.fromkeys([*self.known, *self.rows]))

    def __len__(self):
        return len(list(iter(self)))


def validate_changes(instance, paths):
    """Own-item validation; unrelated drafts are neither preconditions nor waivers.

    The caller lays the proposed bytes over the live files with fixed_inputs. paths: the files it writes.
    """
    from familiar.rules.cascade import Registry
    from familiar.rules.roles import method_root

    from .gate import require_assertions
    from .research_forms import numeric_errors
    Registry(method_root() / 'rules', instance)
    selected, incoming = set(), set()
    for path in paths:
        selected.add(str(path))
        if any(path.is_relative_to(instance.path(key)) for key in ('originals', 'captures')):
            continue  # A received JSON file remains opaque evidence, just like a scan.
        if path.parent == instance.path('tree_snapshot'):
            selected.add(str(path.parent))
        if path == instance.path('privacy'):
            selected.add('privacy')
        if path == instance.path('evidence'):
            selected.update({'evidence', 'evidence source'})
        if path.suffix not in {'.json', '.jsonl'}:
            continue
        text = file_text(path)
        values = [json.loads(line) for line in ([text] if path.suffix == '.json' else text.splitlines()) if line.strip()]
        for value in values:
            try:
                require_assertions(value)
            except ValueError as exc:
                raise InvalidChanges(instance, [{'location': str(path), 'message': str(exc)}]) from exc
            if path.is_relative_to(instance.path('contributions')) and isinstance(value, dict):
                incoming.update(value.get('people', {}))
            if path.parent == instance.path('tree_snapshot'):
                selected.update(p['id'] for p in value.get('people', []))
            if not path.is_relative_to(instance.path('state')):
                errors = list(numeric_errors(value))
                if errors:
                    raise InvalidChanges(instance, [{'location': str(path), 'message': '; '.join(errors)}])
    try:
        result = _check(instance, selected, incoming=incoming, own=[p for p in paths if p.suffix in {'.json', '.jsonl'}])
    except (TypeError, AttributeError, KeyError) as exc:
        raise ValueError('malformed changed item: ' + str(exc)) from exc
    # Draft catalogues may point to a record not saved yet; the output gate
    # still checks every reference. This is the sole reference relaxation.
    errors = [e for e in result['errors'] if not (
        e['message'].startswith('unknown record ') and
        any(p.parent.parent == instance.path('feeds') and str(p) == e['location'] for p in paths))]
    if any(p.is_relative_to(instance.path('contributions')) for p in paths):
        from familiar.tree.builder import _build_pre_identity
        _build_pre_identity(instance)  # The tree every reader builds would refuse the same package.
    if errors:
        raise InvalidChanges(instance, errors)
    return result.get('duplicate_candidates', [])


def snapshot_key(instance):
    """A clean git worktree (a family served from its commit): the verdict is a function of the commit's tree,
    the attestations, the engine code and the host map. Anything else has no key and is checked in full."""
    import subprocess
    from familiar import __version__
    if not (instance.root / '.git').is_file():
        return None  # only a linked worktree (the serving copy); a working family folder pays nothing here
    try:
        def git(*args):
            return subprocess.run(['git', '-C', str(instance.root), *args], capture_output=True, text=True,
                                  timeout=30, check=True).stdout
        if Path(git('rev-parse', '--show-toplevel').strip()).resolve() != instance.root or git('status', '--porcelain').strip():
            return None
        tree = git('rev-parse', 'HEAD^{tree}').strip()
    except (OSError, subprocess.SubprocessError):
        return None
    package = Path(__file__).resolve().parents[1]
    code = sorted((p.relative_to(package).as_posix(), p.stat().st_size, p.stat().st_mtime_ns)
                  for p in package.rglob('*') if p.suffix in {'.py', '.json', '.md', '.toml'})
    attestations = instance.path('state') / 'attestations.json'
    seal = hashlib.sha256(attestations.read_bytes()).hexdigest() if attestations.is_file() else None
    return hashlib.sha256(json.dumps([tree, seal, __version__, code, sorted(instance.host_paths.items())],
                                     sort_keys=True).encode()).hexdigest()[:32]


def _cached_check(instance, key):
    from .diagnostics import _reference, _same_references
    from .gate import _OBSERVE
    from .writer import state_memory

    filename = 'verdicts/' + key + '.json'
    state = instance.path('state')
    parent = _OBSERVE.get()
    try:
        saved = json.loads((state / filename).read_bytes())
        refs = saved['references']
        if _same_references(refs):
            if parent:
                for path in refs:
                    parent(Path(path))
            return dict(saved['result'], verdict_cache='reused')
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass

    references, listings = {}, {}

    def observe(path):
        if parent:
            parent(path)
        if path == state:
            return  # Saving diagnostic state changes this directory, independent of validation.
        name = str(path)
        if name not in references:
            try:
                references[name] = _reference(path, listings)
            except (OSError, ValueError):
                references[name] = False  # Unsafe or unreadable inputs cannot match a stamp.

    token = _OBSERVE.set(observe)
    try:
        result = _full_check(instance)
    finally:
        _OBSERVE.reset(token)
    try:
        if _same_references(references):
            state_memory(instance, filename, {'result': result, 'references': references}, keep=8)
    except (OSError, ValueError):
        pass  # The just-computed result can still be returned without a reusable memo.
    return result


@boundary('diagnostic')
def check(instance, *, paths=None, prefix=None):
    if not (paths or prefix) and (key := snapshot_key(instance)):
        return _cached_check(instance, key)
    if paths or prefix:
        selected = set()
        for value in paths or []:
            path = (instance.root / value).resolve()
            if not path.is_relative_to(instance.root):
                raise ValueError('check path must stay inside the family root')
            if not path.exists():
                raise ValueError('check path does not exist: ' + str(value))
            selected.update(p for p in ([path] if path.is_file() else path.rglob('*'))
                            if p.is_file() and p.suffix in {'.json', '.jsonl'})
        if prefix:
            start = (instance.root / prefix).resolve()
            if not start.is_relative_to(instance.root):
                raise ValueError('check prefix must stay inside the family root')
            selected.update(p for p in start.parent.rglob('*') if p.is_file()
                            and str(p).startswith(str(start)) and p.suffix in {'.json', '.jsonl'})
        if not selected:
            raise ValueError('no JSON/JSONL files selected; nothing was checked')
        locations = {str(p) for p in selected}
        if instance.path('tree_snapshot') / 'people.json' in selected:
            locations.add(str(instance.path('tree_snapshot')))
            locations.update(p['id'] for p in json.loads((instance.path('tree_snapshot') / 'people.json').read_text(encoding='utf-8'))['people'])
        if instance.path('tree_snapshot') / 'families.json' in selected:
            locations.add(str(instance.path('tree_snapshot')))
        if instance.path('privacy') in selected:
            locations.add('privacy')
        if instance.path('evidence') in selected:
            locations.update({'evidence', 'evidence source'})
        result = _forms(instance, locations)
        return dict(result, scope='selected-files', files=sorted(str(p.relative_to(instance.root)) for p in selected),
                    unverified=['unselected files, family readiness and publication guarantees'])
    return _full_check(instance)


def _full_check(instance):
    from .writer import media_memory, read_family
    with fixed_inputs():
        read_family(instance)
        with media_memory(instance):
            result = _check_and_explain(instance)
    remember_applied(instance, result)
    return result


def _check_and_explain(instance):
    from .citations import temporary_references
    from .diagnostics import journal_memory
    from .gate import evaluate
    from .writer import semantic_digest
    memory = journal_memory(instance)
    if memory is not None and 'explained' in memory:
        # A journal can change references, readiness or advice. Always revalidate all forms.
        # Reuse the editorial/graph findings only if the forms give the same verdict and
        # the only other difference is the separate list of work still in progress.
        previous = memory['forms']
        forms = _forms(instance, editorial=True)
        if (previous == memory['forms'] and forms.get('valid')
                and memory['citations'] == semantic_digest(temporary_references(instance))):
            return dict(memory['explained'], research_in_progress=forms['research_in_progress'])
    verdict = evaluate(instance, editorial=True)
    result = verdict['forms']
    result['valid'] = not verdict['blocked']
    result['errors'] = [{'location': f['location'], 'message': f['message']} for f in verdict['findings'] if f['mode'] == 'block' and f['certainty'] == 'finding']
    result['advice'] = [f for f in verdict['findings'] if f['mode'] != 'block']
    citations = temporary_references(instance)
    for name, file in sorted(citations.items()):
        location = file.relative_to(instance.root) if file.is_relative_to(instance.root) else file
        result['advice'].append({'check': 'temporary-citations',
            'location': f'{name} ({location.as_posix()})',
            'message': 'Evidence cited under a temporary path. Run instance keep-citations --dry-run.'})
    if result['valid']:
        from familiar.tree.builder import read_graph, read_json
        from familiar.tree.surnames import findings, name_findings
        graph = read_graph(instance)
        metadata = read_json(instance.path('tree_metadata'), {})
        from familiar.research.name_key import findings as key_findings
        result['surname_findings'] = findings(graph, metadata, instance.source_language) + key_findings(instance, graph, metadata)
        result['name_findings'] = name_findings(graph, instance.languages, instance.source_language)
        from familiar.tree.parent_advice import single_parent_findings
        result['advice'].extend(single_parent_findings(graph))
        from familiar.reader.scans import missing_images
        result['image_findings'] = missing_images(instance, graph)
    from familiar.reader.scans import paper_findings
    try:
        feeds = verdict.get('editorial_feeds')
        if feeds is None:
            from familiar.feeds.service import _materialize, folders
            feeds = [_materialize(instance, folder)[0] for folder in folders(instance)]
        result['paper_findings'] = paper_findings(instance, feeds)
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as error:
        result['advice'].append({'check': 'paper-reachability', 'location': 'family view',
                                 'message': f'Paper reachability could not be counted: {error}'})
    if memory is not None and 'forms' in memory and result['valid']:
        memory.update(explained=result, citations=semantic_digest(citations))
    return result


def _forms(instance, selected=None, *, own=None, editorial=False):
    try:
        forms = _check(instance, selected, own=own, editorial=editorial)
        if editorial and selected is None:
            from .diagnostics import journal_memory
            from .writer import semantic_digest
            if (memory := journal_memory(instance)) is not None:
                memory['forms'] = semantic_digest({k: v for k, v in forms.items() if k != 'research_in_progress'})
        return forms
    except (ValueError, OSError, TypeError, AttributeError, KeyError) as exc:
        return {'valid': False, 'errors': [{'location': 'family data', 'weight': 'instance.required-identity-privacy-fields-or-executable-collection-container',
                                           'message': f'malformed form: {exc}'}],
                'data_files': {}, 'first_chapter_missing': ['resolve validation errors'],
                'full_cycle_missing': ['resolve validation errors'],
                'unverified': ['readiness withheld after malformed form']}


def series_check(instance, searches, chosen, fail):
    """The series list and the rows that name a series: advice only, the map shows what it can read."""
    from familiar.research.search_map import DEPTHS, read_series, row_readings
    path, rows, problems = read_series(instance)
    if chosen(path):
        for where, message in problems:
            fail(path, f'series {where}: {message}')
    known = {row['id'] for row in rows or []}
    for where, row in searches:
        if not chosen(where) or not isinstance(row, dict):
            continue
        coverage = row.get('coverage') if isinstance(row.get('coverage'), dict) else {}
        named = coverage.get('series')
        for item in named if isinstance(named, list) else [named] if named else []:
            depth = item.get('depth', coverage.get('depth')) if isinstance(item, dict) else coverage.get('depth')
            if depth is not None and depth not in DEPTHS:
                fail(where, f"{row.get('id')}: coverage depth {depth!r} is one of {', '.join(DEPTHS)}")
        for sid, years, _, _ in row_readings(row):
            if sid not in known:
                fail(where, f"{row.get('id')}: coverage.series {sid!r} is not in {path.name}; research form series")
            elif not years:
                fail(where, f"{row.get('id')}: coverage.series {sid}: which years were read (coverage.years)")


def story_hints(instance, versions_rows, evidence, graph, chosen, fail):
    """Where the family can say no more, the story does not wait: name its leading version; keep the tree with it."""
    from .asks import closed_line, horizons
    path = instance.path('horizons')
    try:
        closed = horizons(instance)
    except (ValueError, TypeError) as exc:
        fail(path, str(exc), 'instance.message')
        closed = {}
    # A weak link drawn on the main line (evidence association, edge or probable identity) is the tree's own choice.
    drawn = [(e.get('to') or e.get('child'), e.get('from') or e.get('parent'))
             for e in [*graph.get('associations', []), *evidence.get('edges', []), *graph.get('edges', [])]
             if isinstance(e, dict) and e.get('main_line') is True]
    for where, row in versions_rows:
        if not chosen(where) or not isinstance(row.get('versions'), list):
            continue
        choice = row.get('story_choice')
        if not choice and row.get('status') in {'open', 'leaning'} and len(row['versions']) > 1 and isinstance(
                row.get('line'), str) and (hit := closed_line(instance, [row['line']], closed)):
            fail(where, f"line {hit[0]}: the family can say no more (horizon closed {hit[1]['since']}); name the "
                 'leading version for the story: story_choice {version, by: weight|interest, basis, date}')
        if not isinstance(choice, dict):
            continue
        options = {v.get('id'): set(v.get('people') or []) for v in row['versions'] if isinstance(v, dict)}
        told = options.get(choice.get('version'))
        if not told:
            continue
        for person, other in drawn:
            if person in row.get('people', []) and other not in told and any(
                    other in people for vid, people in options.items() if vid != choice.get('version')):
                fail(where, f"story_choice tells {choice['version']}, but the tree draws {other} above {person} "
                     'on the main line from another version; move main_line or the choice')


def known_people(instance):
    """Working people by id for a change that names a few. A snapshot card stays known: a merge keeps its id as an
    alias and only a recorded withdrawal takes it away. Any other id needs the tree with its contributions and
    identities applied; who is alive, and since when, is never asked."""
    from familiar.tree.builder import merged_snapshot, people_index, read_json
    from familiar.tree.contributions import _clone
    from familiar.tree.identities import _apply_identities
    raw = _Later(lambda: read_json(instance.path('tree_snapshot') / 'people.json', {}))
    decisions = _Later(lambda: read_json(instance.path('identity_decisions'), {}))

    def cards():
        withdrawn = {row['person'] for row in decisions.get('withdraw_snapshot_cards', [])}
        found = {person['id']: person for person in raw.get('people', []) if person['id'] not in withdrawn}
        for row in decisions.get('merges', []):
            if row.get('status') != 'probable' and found.pop(row['alias'], None) and row['canonical'] in found:
                found[row['alias']] = found[row['canonical']]
        return found
    return _Later(lambda: people_index(_apply_identities(_clone(merged_snapshot(instance, raw.rows)), decisions.rows)),
                  _Later(cards))


def _check(instance, selected=None, *, own=None, incoming=(), editorial=False):
    """own: the files of one transaction. Only they are checked, against what they name, and no advice is
    gathered: the full check owns the rest of the family."""
    from familiar.rules.cascade import Registry
    from familiar.rules.roles import method_root

    def touched(*keys):
        return own is None or any(within(path, instance.path(key)) for key in keys for path in own)

    errors = []
    advice = []
    research_work = []
    work_paths = set()
    waiting = []  # quarantine: a contribution or version waits for a reference not committed yet
    from .display import adopting_roots, dependencies, research_inputs
    adopted = research_inputs(instance) if selected is None else set()
    research_roots = {key: instance.path(key) for key in ('records', 'searches')}
    reached = set()
    if selected is not None:
        roots = [*adopting_roots(instance), research_roots['records'], research_roots['searches']]
        adopters = {path for name in selected if (path := Path(name)).suffix in {'.json', '.jsonl'}
                    and any(within(path, root) for root in roots) and is_file(path)}
        if adopters:
            reached = dependencies(instance, research_only=True, adopters=adopters)[0]
            selected = selected | {str(path) for path in reached}
    from .archive import declaration
    try:
        declaration(instance)
    except (ValueError, TypeError, OSError) as exc:
        if selected is None or str(instance.path('archive_rights')) in selected:
            errors.append({'location': 'archive_rights', 'message': str(exc), 'weight': 'instance.archive-rights'})
    registry = Registry(method_root() / 'rules', instance)
    data_files = {}
    for scope in [] if own is not None and instance.root / 'familiar.toml' not in own else [None] + sorted({target for _, target, _ in registry.layers if target}):
        for key in ('privacy.closed_topics_file', 'privacy.present_day_politics_file'):
            result = instance.data_file(registry.resolve_setting(key, scope).value)
            data_files[f'{scope or "family"}:{key}'] = result
            if result['status'] in {'missing', 'unreadable'} and (selected is None or str(instance.root / 'familiar.toml') in selected):
                if key != 'lang.lexicon':
                    errors.append({'location': key, 'message': result['status'], 'weight': 'instance.restriction-list'})

    def fail(where, message, rule=None):
        if selected is None or str(where) in selected or any(str(where).startswith(p + ':') for p in selected):
            location = str(where)
            path = location if location in working_files else location.rpartition(':')[0]
            working = selected is None and path in working_files
            if working:
                work_paths.add(path)
            target = research_work if working else errors if check_decision(rule) == 'block' else advice
            target.append({'location': location, 'message': message, 'weight': rule})

    working_files = {str(p) for root in research_roots.values() for p in files_under(root)
                     if p not in adopted} if selected is None else set()

    gallery_path = instance.path('gallery')
    if selected is None or str(gallery_path) in selected:
        from .gallery import asset_file, photographs
        try:
            photos = photographs(instance)
            if photos:
                from familiar.checks.engine import _known_people
                known = _known_people(instance) if own is None else known_people(instance)
                for asset, photo in photos.items():
                    if missing := {pid for pid in photo['subjects'] if pid not in known}:
                        fail(gallery_path, f'{asset}: unknown photo subjects: {", ".join(sorted(missing))}', 'instance.message')
                    if getattr(instance, '_guest_scans', None) is None:
                        asset_file(instance, asset, photo)
        except (ValueError, OSError, TypeError) as exc:
            fail(gallery_path, str(exc), 'instance.message')

    parsed = {}

    def nonstandard(value):
        raise ValueError('Nonstandard JSON number: ' + value)

    def load(path, default):
        if not is_file(path):
            return default
        try:
            from .research_forms import require_container
            from .subjects import normalized_json
            raw = normalized_json(file_text(path), parse_constant=nonstandard)
            parsed[path] = raw
            return require_container(path, raw, form='evidence' if path == instance.path('evidence') else None)
        except (ValueError, OSError, TypeError) as exc:
            fail(path, str(exc), 'instance.str-exc')
            return default

    for path, message in request_storage_errors(instance):
        fail(path, message, 'instance.message')

    def rows(key, only=False, extra=()):
        path = instance.path(key)
        files = [path] if is_file(path) else files_under(path)
        if only:
            files = [file for file in files if file in own or file in extra]
        result = []
        for file in files:
            if hidden(file, path):
                continue
            if file.suffix == '.json':
                data = load(file, {})
                if key == 'records' and not isinstance(data, dict):
                    fail(file, 'record: expected one object per JSON file', 'instance.record-expected-one-object-per-json-file')
                    continue
                entries = data if isinstance(data, list) else [data]
            elif file.suffix == '.jsonl':
                entries = []
                try:
                    lines = file_text(file, 'utf-8-sig').splitlines()
                except (ValueError, OSError) as exc:
                    fail(file, str(exc), 'instance.str-exc')
                    continue
                for n, line in enumerate(lines, 1):
                    if line.strip():
                        try:
                            entries.append(json.loads(line))
                        except ValueError as exc:
                            fail(f'{file}:{n}', str(exc), 'instance.str-exc')
            else:
                continue
            for entry in entries:
                if isinstance(entry, dict):
                    result.append((file, entry))
                else:
                    fail(file, 'expected object', 'instance.expected-object')
        return result

    def required(row, fields, where, prefix=''):
        if not isinstance(row, dict):
            fail(where, f'{prefix or "form"}: expected object with {fields}', 'instance.f-prefix-or-form-expected-object-with')
            return False
        for field in fields.split():
            if field not in row or row[field] is None or row[field] == '':
                if where == 'privacy' or field in {'id', 'record', 'person'}:
                    fail(where, f'required data field {prefix}{field}', 'instance.required-identity-privacy-fields-or-executable-collection')
            elif (field in {'names', 'events', 'notes', 'children', 'provenance', 'items',
                           'language', 'versions', 'tests', 'for', 'against', 'basis',
                           'allowed', 'records', 'snippets', 'sources', 'people'}
                  and not isinstance(row[field], list)):
                fail(where, f'{prefix}{field} must be an array', 'instance.required-identity-privacy-fields-or-executable-collection-container')
        return True

    def index(entries, label):
        result = {}
        for path, row in entries:
            required(row, 'id', path)
            if not isinstance(row, dict):
                continue
            ident = row.get('id')
            if not isinstance(ident, str) or not ident.strip():
                fail(path, f'{label} id must be nonempty text', 'instance.f-label-id-must-be-nonempty-text')
                continue
            if ident in result:
                fail(path, f'duplicate {label} id {ident}', 'instance.f-duplicate-label-id-ident')
            result[ident] = row
        return result

    def question_ref(row, where):
        # A display snapshot holds only adopted research, never the versions folder;
        # the question reference is checked on the whole instance.
        if not getattr(instance, '_immutable_snapshot', False):
            ref(row.get('question'), versions, where)

    def waits(where, value):
        # A version citing what another wave has not committed yet waits; it never blocks the family.
        if selected is not None or not isinstance(value, str) or not str(where).startswith(str(instance.path('versions'))):
            return False
        file = str(Path(where).relative_to(instance.root)) if Path(where).is_relative_to(instance.root) else str(where)
        row = next((w for w in waiting if w['file'] == file), None)
        if row is None:
            waiting.append(row := {'file': file, 'author': Path(where).stem, 'waits': [],
                                   'message': 'version argument cites what is not in the family yet'})
        if value not in row['waits']:
            row['waits'].append(value)
        return True

    def ref(value, known, where):
        if value is not None and (not isinstance(value, str) or value not in known) and not waits(where, value):
            ids = sorted(known)
            hint = ', '.join(ids[:20]) or '(none declared)'
            if len(ids) > 20:
                hint += f', … ({len(ids)} total); inspect the family declarations with instance paths'
            if known is people:
                hint += '; inspect working person ids with tree build --view working or tree person'
            fail(where, f'unknown reference {value}; known ids: {hint}', 'instance.f-unknown-reference-value')

    def check_letters(letters, correspondence_versions):
        from .correspondence import validate as validate_correspondence
        for path, row in letters:
            if not chosen(path):
                continue
            try:
                validate_correspondence(row)
            except (ValueError, TypeError, KeyError) as exc:
                fail(path, str(exc), 'instance.required-identity-privacy-fields-or-executable-collection-container')
                continue
            if path.stem != row['id']:
                fail(path, 'correspondence id differs from filename', 'instance.required-identity-privacy-fields-or-executable-collection')
            for person in row['people']:
                ref(person, people, path)
            if aim := row.get('aim'):
                for person in aim.get('people', []):
                    ref(person, people, path)
                ref(aim.get('version'), correspondence_versions, path)
            if row.get('question'):
                question_ref(row, path)
            if row.get('request'):
                ref(row['request'], requests, path)
            for reply in row.get('replies', []):
                original = instance.local(reply['original'])
                if not original.is_relative_to(instance.path('originals')) or not is_file(original):
                    fail(path, 'reply original must exist inside originals', 'instance.required-identity-privacy-fields-or-executable-collection')
                else:
                    raw = file_bytes(original)
                    if reply.get('original_sha256') and hashlib.sha256(raw).hexdigest() != reply['original_sha256']:
                        fail(path, 'reply original bytes changed', 'instance.required-identity-privacy-fields-or-executable-collection')
                    if not reply.get('transcript') and unicodedata.normalize('NFC', raw.decode('utf-8-sig')) != reply['text']:
                        fail(path, 'reply differs from literal original', 'instance.required-identity-privacy-fields-or-executable-collection')

    def chosen(path):
        return selected is None or str(path) in selected

    from .correspondence import aim_versions
    snapshot = instance.path('tree_snapshot')
    whole = touched(*TREE_ROOTS)
    if whole and own is not None:
        print('Checking the whole tree: this edit can change who is alive or joined in it.', file=sys.stderr)
    merging = whole or touched('contributions')
    people_data = load(snapshot / 'people.json', {}) if merging else {}
    families_data = load(snapshot / 'families.json', {}) if whole else {}
    if selected is not None and str(snapshot / 'people.json') not in selected and not isinstance(people_data, dict):
        people_data = {}
    if selected is not None and str(snapshot / 'families.json') not in selected and not isinstance(families_data, dict):
        families_data = {}
    people_rows = people_data.get('people', [])
    family_rows = families_data.get('families', [])
    if selected is not None:
        if str(snapshot / 'people.json') not in selected:
            people_rows = [p for p in people_rows if isinstance(p, dict)] if isinstance(people_rows, list) else []
        if str(snapshot / 'families.json') not in selected:
            family_rows = [p for p in family_rows if isinstance(p, dict)] if isinstance(family_rows, list) else []
    snapshot_people = index([(snapshot, p) for p in people_rows], 'person')
    from familiar.tree.builder import merged_snapshot, people_index
    from familiar.tree.contributions import _clone
    graph = (_clone(merged_snapshot(instance, people_data)) if merging
             else {'people': {}, 'research': {'contributions': {'errors': [], 'applied': []}}})
    if merging and (selected is None or any(within(path, instance.path('contributions')) for path in selected)):
        for error in graph['research']['contributions']['errors']:
            fail(instance.root / error['file'], error['error'], 'instance.contribution-not-applied')
        for item in graph['research']['contributions'].get('unread', []):
            fail(instance.root / item['file'], f"{item['key']}: {item['message']}", 'instance.contribution-unread-key')
        shown = applied_before(instance) if selected is None else set()
        for item in graph['research']['contributions'].get('quarantine', []):
            if item['file'] in shown:  # it was in the tree; losing it is never quiet
                fail(instance.root / item['file'], item['error'] + '; applied before, now waits for '
                     + ', '.join(item['waits']), 'instance.contribution-not-applied')
            else:
                waiting.append({'file': item['file'], 'author': item['author'], 'waits': item['waits'],
                                'message': item['error']})
    applied_files = [a['file'] for a in graph['research']['contributions']['applied']]
    from familiar.tree.identities import _apply_identities, marked_for_deletion
    from familiar.tree.builder import read_json
    from familiar.tree.life import _assess
    identity_path = instance.path('identity_decisions')
    decisions = read_json(identity_path, {})
    if whole:
        _assess(instance, graph)
    if selected is None:
        for pid, person in graph['people'].items():
            if stale := person['life_assessment'].get('stale_living_flag'):
                path = (snapshot / 'people.json' if snapshot_people.get(pid, {}).get('living') is True
                        else instance.path('contributions'))
                advice.append({'location': str(path), 'message':
                               f'{pid}: stale living=true ({stale}); correct the stored flag at its source'})
    if merging:
        graph = _apply_identities(graph, decisions)
    if whole:
        graph = _assess(instance, graph)
    duplicates = []
    if incoming:
        from familiar.tree.duplicates import compare
        duplicates = compare(instance, graph, people=incoming & graph['people'].keys())
    people = people_index(graph) if merging else known_people(instance)
    withdrawn = graph.get('_withdrawnSnapshotCards', [])
    edition = instance.path('edition')
    # A studio snapshot carries its own catalogues and dependencies, so omitted editorial cards
    # only matter when checking the whole family or validating the editorial input itself.
    if selected is None or str(edition) in selected or (edition.is_dir() and any(
            Path(path).is_relative_to(edition) for path in selected)):
        from .edition import errors as edition_errors
        for message in edition_errors(instance, withdrawn=withdrawn):
            fail(edition, message, 'instance.message')
    snapshot_refs = people | {pid: snapshot_people[pid] for pid in withdrawn} if merging else people
    for pid, person in snapshot_people.items() if own is None else ():
        if pid in graph['people'] and marked_for_deletion(person) and marked_for_deletion(people[pid]):
            advice.append({'location': str(identity_path), 'message':
                           f'{pid}: snapshot is marked for deletion; ask the family whether to withdraw this card '
                           'and record its decision in withdraw_snapshot_cards'})
    for person in graph['people'].values() if own is None else ():
        for message in person['life_assessment'].get('conflicts', []):
            advice.append({'location': str(instance.path('identity_decisions')), 'message': message})
    for item in decisions.get('name_forms', []) if own is None else ():
        if graph.get('identityAliases', {}).get(item.get('person'), item.get('person')) not in graph['people']:
            advice.append({'location': str(instance.path('identity_decisions')), 'message':
                           f"name form for {item.get('person')}: no such person in the tree (renamed or merged?); "
                           'move the form to the current id or drop it'})
    from familiar.tree.surnames import decision_errors
    metadata_path = instance.path('tree_metadata')
    metadata = load(metadata_path, {}) if whole else {}
    for message in decision_errors(metadata):
        fail(metadata_path, message, 'instance.message')

    def referable(key, label):
        """A collection with its ids: read whole when the change adds to it, otherwise when something names one."""
        if touched(key):
            return (found := rows(key)), index(found, label)
        return [], _Later(lambda: index(rows(key), label))

    records_rows = rows('records', only=own is not None, extra=reached)
    if own is None:
        records = index([(p, r) for p, r in records_rows if p in adopted or selected is not None], 'record')
        index([(p, r) for p, r in records_rows if p not in adopted and selected is None], 'working record')
    else:
        # A record is named by its file, so nobody else's has to be opened to resolve one.
        from familiar.checks.engine import record_paths
        from .subjects import normalized
        records = record_paths(instance)
        for path, _ in records_rows:
            if any(p != path and p.suffix == '.json' and normalized(p.stem) == normalized(path.stem)
                   for p in files_under(instance.path('records'))):
                fail(path, f'duplicate record id {path.stem}', 'instance.f-duplicate-label-id-ident')
    searches, search_index = referable('searches', 'search')
    memory_rows, _ = referable('memory', 'memory')
    items = _Later(lambda: index([(path, item) for path, row in memory_rows or rows('memory') for item in (
        row.get('items', []) if isinstance(row.get('items', []), list) else [])], 'memory item'))
    if touched('memory'):
        len(items)  # Report a repeated item id even when nothing names it yet.
    versions_rows, versions = referable('versions', 'question')
    cases_rows, cases = referable('cases', 'case')
    asks_rows, requests = referable('asks', 'ask')
    answers_rows, answers = referable('answers', 'answer')
    _, imports = referable('imports', 'import')
    grounds = _Later(lambda: imports, _Later(lambda: dict.fromkeys([*items, 'host']), records))

    def provenance(values, where, pack=False, search=False, against=False):
        if not isinstance(values, list) or not values:
            fail(where, 'nonempty provenance/source array required', 'instance.nonempty-provenance-source-array-required')
            return
        for value in values:
            if pack and isinstance(value, str) and re.fullmatch(r'pack:[^/\s]+/[^\s]+', value):
                continue
            if search and isinstance(value, str) and value.startswith('search:'):
                if value[7:] not in search_index and waits(where, value):
                    continue
                observation = search_index.get(value[7:], {})
                hits = observation.get('hits')
                from familiar.research.coverage import outcome
                controlled_zero = (against and type(hits) in (int, float) and hits == 0
                                   and observation.get('result_state') == 'zero-with-control'
                                   and outcome(observation) == 'zero-controlled')
                if not controlled_zero and (type(hits) not in (int, float) or not math.isfinite(hits) or hits <= 0
                        or observation.get('result_state') in {'access-gap', 'refused', 'not_ready', 'empty'}):
                    fail(where, f'{value}: weak argument requires saved findings, or a controlled zero for against', 'instance.f-value-weak-argument-requires-a-saved')
                continue
            ref(value, grounds, where)

    def walk(row, where):
        if isinstance(row, dict):
            for key, value in row.items():
                if key == 'provenance':
                    provenance(value, where)
                elif key == 'open_question':
                    ref(value, versions, where)
                else:
                    walk(value, where)
        elif isinstance(row, list):
            for value in row:
                walk(value, where)

    for ident, person in snapshot_people.items():
        if not chosen(ident):
            continue
        required(person, 'id names events notes', ident)
        if person.get('living') is not None and type(person.get('living')) is not bool:
            fail(ident, 'living must be boolean or null (unknown)', 'instance.living-must-be-boolean-or-null-unknown')
        if person.get('sex') is not None and not isinstance(person['sex'], str):
            fail(ident, 'sex must be text or null', 'instance.sex-must-be-text-or-null')
        for name in person.get('names', []):
            required(name, 'type provenance', ident)
            inferred = name.get('inferred_parts', {})
            if not isinstance(inferred, dict) or set(inferred) - {'given', 'patronymic', 'surname'}:
                fail(ident, 'names[].inferred_parts: expected given/patronymic/surname object', 'instance.names-inferred-parts-expected-given-patronymic-surname')
            else:
                for part, explanation in inferred.items():
                    if not isinstance(explanation, dict) or not isinstance(explanation.get('basis'), str) or not explanation['basis'].strip():
                        fail(ident, f'names[].inferred_parts.{part}.basis: nonempty inference explanation required', 'instance.f-names-inferred-parts-part-basis-nonempty')
                    elif not name.get(part):
                        fail(ident, f'names[].inferred_parts.{part}: missing name part', 'instance.f-names-inferred-parts-part-missing-name')
            for key in ('given', 'surname'):
                if name.get(key) is not None and not isinstance(name[key], str):
                    fail(ident, f'name {key} must be text; empty means unrecorded', 'instance.f-name-key-must-be-text-empty')
            if name.get('patronymic') is not None and not isinstance(name['patronymic'], str):
                fail(ident, 'patronymic must be literal text', 'instance.patronymic-must-be-literal-text')
        for event in person.get('events', []):
            required(event, 'type provenance', ident)
            if event.get('date') is not None and not isinstance(event['date'], str):
                fail(ident, 'event date must be literal text; empty means unrecorded', 'instance.event-date-must-be-literal-text-empty')
        walk(person, ident)
    for family in family_rows if chosen(snapshot) else []:
        required(family, 'id children events provenance', snapshot)
        for member in [family.get('husband'), family.get('wife'), *family.get('children', [])]:
            ref(member, snapshot_refs, snapshot)
        walk(family, snapshot)
    from .research_forms import record_form_issues, saved_result_issue
    from .paper_withdrawals import rows as paper_withdrawals
    erased_papers = {rid for rid, decision in paper_withdrawals(instance).items() if decision.get('erased')}
    if editorial:
        from familiar.research.act_names import needs_acts
        if count := sum(row.get('id') not in erased_papers and needs_acts(row) for _, row in records_rows):
            advice.append({'location': 'records', 'message':
                           f'{count} parish record(s) mention godparents or witnesses without structured acts. '
                           'Use familiar research form record.'})
    for path, row in records_rows:
        if not chosen(path):
            continue
        required(row, 'id kind title source fields', path)
        if not isinstance(row.get('fields'), dict):
            fail(path, 'fields must be a literal field map', 'instance.fields-must-be-a-literal-field-map')
        erased = row.get('erased') is True and row.get('id') in erased_papers
        if not erased and ((row.get('reading') is not None and not isinstance(row['reading'], str))
                           or not (row.get('reading') or row.get('fields'))):
            fail(path, 'reading/fields: provide nonempty literal reading text or a nonempty fields object', 'instance.reading-fields-provide-nonempty-literal-reading-text')
        from .subjects import normalized
        if row.get('id') != normalized(path.stem):
            fail(path, 'record id must equal filename stem', 'instance.record-id-must-equal-filename-stem')
        for rule, message in record_form_issues(row):
            fail(path, message, rule)
        if 'subjects' in row:
            if not isinstance(row['subjects'], list):
                fail(path, 'subjects must be an array', 'instance.subjects-must-be-an-array')
            else:
                for subject in row['subjects']:
                    if isinstance(subject, str):
                        ref(subject, people, path)
                        continue  # A card attachment supplies no invented written name or role.
                    if not required(subject, 'person role written', path, 'subjects[].'):
                        continue
                    ref(subject.get('person'), people, path)
        if issue := saved_result_issue(instance, row):
            fail(path, issue[1], issue[0])
        for person in (row.get('people', {}).values() if isinstance(row.get('people'), dict) else []):
            ref(person, people, path)
        from .subjects import explicit_subjects
        try:
            for person in explicit_subjects(row):
                ref(person, people, path)
        except (ValueError, TypeError, AttributeError) as exc:
            fail(path, str(exc), 'instance.str-exc')
    for path, row in memory_rows:
        if not chosen(path):
            continue
        required(row, 'id told_by date items', path)
        if row.get('visibility', 'family') not in ('family', 'search-only'):
            fail(path, 'memory visibility must be family or search-only', 'instance.required-identity-privacy-fields-or-executable-collection')
        for item in row.get('items', []):
            required(item, 'id text strength witness', path)
            if item.get('strength') not in {'firm', 'hearsay'}:
                fail(path, 'invalid memory strength', 'instance.invalid-memory-strength')
    for path, row in versions_rows:
        if not chosen(path):
            continue
        required(row, 'id title line people status unknown_weight versions tests', path)
        for person in row.get('people', []):
            ref(person, people, path)
        weights = [v.get('weight') for v in row.get('versions', [])] + [row.get('unknown_weight')]
        if not all(type(w) in (float, int) and 0 <= w <= 1 for w in weights):
            fail(path, 'weights must be numbers in [0,1]', 'instance.weights-must-be-numbers-in-0-1')
        elif abs(sum(weights) - 1) > 1e-8:
            fail(path, 'version weights plus unknown_weight must sum to one', 'instance.version-weights-plus-unknown-weight-must-sum')
        from .research_forms import story_errors
        for message in story_errors(row):
            fail(path, message, 'instance.story-choice')
        for version in row.get('versions', []):
            required(version, 'id label weight for against', path)
            for side in ('for', 'against'):
                arguments = version.get(side, [])
                if not isinstance(arguments, list):
                    continue  # required() reports the array error.
                for n, argument in enumerate(arguments):
                    field = f'versions[{version.get("id", "?")}].{side}[{n}]'
                    if not isinstance(argument, dict):
                        fail(path, field + ': expected object with text, sources, dependency_group', 'instance.field-expected-object-with-text-sources-dependency')
                        continue
                    for key in ('text', 'sources'):
                        if not argument.get(key):
                            fail(path, f'{field}.{key}: required', 'instance.f-field-key-required')
                    if not isinstance(argument.get('text'), str):
                        fail(path, field + '.text: expected text', 'instance.field-text-expected-text')
                    if not isinstance(argument.get('sources'), list):
                        fail(path, field + '.sources: expected array', 'instance.field-sources-expected-array')
                    else:
                        provenance(argument['sources'], path, pack=True, search=True, against=side == 'against')
    for path, row in cases_rows:
        if not chosen(path):
            continue
        required(row, 'id state question story_level basis', path)
        question_ref(row, path)
        if row.get('state') == 'waiting-for-family':
            ref(row.get('waiting_on'), requests, path)
        provenance(row.get('basis'), path)
    from .asks import validate as validate_ask
    correspondence_versions = _Later(lambda: aim_versions(versions.values()))
    for path, row in asks_rows:
        if not chosen(path):
            continue
        try:
            validate_ask(row, people, correspondence_versions)
        except (ValueError, TypeError, KeyError) as exc:
            fail(path, str(exc), 'instance.required-identity-privacy-fields-or-executable-collection-container')
        ref(row.get('answer'), answers, path)
        ref(row.get('case'), cases, path)
    check_letters(rows('correspondence', only=own is not None), correspondence_versions)
    for path, row in answers_rows:
        if not chosen(path):
            continue
        required(row, 'id request by at text', path)
        ref(row.get('request'), requests, path)
    for path, row in searches:
        if not chosen(path):
            continue
        required(row, 'id at by source question query coverage hits', path)
        for person in row.get('people', []):
            ref(person, people, path)
        question_ref(row, path)
        coverage = row.get('coverage', {})
        if not isinstance(coverage, dict):
            fail(path, 'coverage: expected object with years, forms, read, note', 'instance.coverage-expected-object-with-years-forms-read')
            coverage = {}
        for label, value in [('hits', row.get('hits')), ('coverage.read', coverage.get('read'))]:
            if value is not None and (type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 9007199254740991):
                fail(path, f'search {label} must be a finite nonnegative count', 'instance.f-search-label-must-be-a-finite')
        from familiar.research.search_ledger import is_review
        if row.get('hits') == 0 and not is_review(row):
            required(row, 'meaning', path)
            required(coverage, 'years forms read note', path, 'coverage.')
            if row.get('result_state') not in {'access-gap', 'zero-uncontrolled'}:
                if (not coverage.get('years') or not coverage.get('forms') or
                        type(coverage.get('read')) not in (int, float) or not math.isfinite(coverage['read']) or coverage['read'] <= 0):
                    fail(path, 'coverage.years/coverage.forms/coverage.read: negative evidence requires nonempty years/forms and positive read coverage', 'instance.coverage-years-coverage-forms-coverage-read-negative')
            elif row.get('meaning') != row.get('result_state'):
                fail(path, 'access gap or uncontrolled zero cannot claim negative evidence; meaning must name result_state', 'instance.zero-read-access-gap-cannot-claim-negative')
    ledger_rows = {}
    for path, row in searches if own is None else ():
        if chosen(path):
            ledger_rows.setdefault(path, []).append(row)
    if ledger_rows:
        from familiar.research.search_ledger import findings as ledger_findings
        for where, message in ledger_findings(instance, ledger_rows):
            fail(where, message, 'instance.search-ledger')  # advice: the matrix reads these fields, nothing refuses without them
    if own is None:
        series_check(instance, searches, chosen, fail)
        from familiar.research.access_ledger import check as access_check
        access_check(instance, versions_rows, searches, chosen, fail)
    if own is None and graph.get('people'):
        from familiar.tree.amendments import check as amendment_check
        from .blanks import check as blank_check
        amendment_check(instance, graph, chosen, fail)
        if selected is None:
            from .subjects import check as subjects_check
            from familiar.tree.birth_guess import check as birth_check
            birth_check(instance, graph, fail)
            subjects_check(instance, graph, {r.get('id'): r for _, r in records_rows if isinstance(r, dict)}, fail)
        blank_check(instance, graph, [r for _, r in versions_rows], [r for _, r in searches if isinstance(r, dict)], chosen, fail)
    from .gate import assertions
    from .model import DEFAULTS
    # Acceptance is a storage policy, not a list of favoured collections.
    seen = set()
    for key in DEFAULTS if own is None else ():  # validate_changes has read a transaction's own files.
        if key in {'build', 'state', 'export', 'originals', 'captures', 'imports', 'media', 'media_archive'}:
            continue
        base = instance.path(key)
        for path in [base] if base.is_file() else files_under(base):
            if not chosen(path) or path.suffix not in {'.json', '.jsonl'} or path in seen:
                continue
            seen.add(path)
            try:
                text = '' if path in parsed else file_text(path, 'utf-8-sig')
                for n, line in enumerate(text.splitlines() if path.suffix == '.jsonl' else [text], 1):
                    if path not in parsed and not line.strip():
                        continue
                    try:
                        value = parsed[path] if path in parsed else json.loads(line, parse_constant=nonstandard)
                    except ValueError as exc:
                        fail(f'{path}:{n}' if path.suffix == '.jsonl' else path, str(exc), 'instance.str-exc')
                        continue
                    try:
                        for error in assertions(value):
                            fail(path, error, 'instance.error')
                        from .research_forms import numeric_errors
                        for error in set(numeric_errors(value)):
                            fail(path, error, 'instance.error')
                    except (TypeError, AttributeError, KeyError) as exc:
                        fail(path, f'malformed form: {exc}', 'instance.f-malformed-form-exc')
            except (ValueError, OSError) as exc:
                fail(path, str(exc), 'instance.str-exc')
    for value in (people_rows, family_rows, [r for _, r in versions_rows]) if selected is None else []:
        for error in assertions(value):
            fail(snapshot, error, 'instance.error')
    privacy = load(instance.path('privacy'), {}) if whole else {}
    for index, decision in enumerate(privacy.get('life_decisions', []) if chosen('privacy') else []):
        if not required(decision, 'person status by at', 'privacy'):
            continue
        ref(decision.get('person'), people, 'privacy')
        if decision.get('status') not in {'dead', 'living', 'unknown'}:
            fail('privacy', 'life decision status must be dead, living or unknown', 'instance.life-decision-status-must-be-dead-living')
        if not all(isinstance(decision.get(k), str) and decision[k].strip() for k in ('basis', 'by', 'at')):
            fail('privacy', 'life decision needs a written basis, author and date', 'instance.life-decision-needs-a-written-basis-author')
        if 'revoked' in decision and type(decision['revoked']) is not bool:
            fail('privacy', 'life decision revoked must be boolean', 'instance.life-decision-revoked-must-be-boolean')
        if not decision.get('revoked') and 'scope' not in decision:
            scope = '"home" for a family age decision or "everywhere" for recorded death or established age over 100' if decision.get('status') == 'dead' else '"everywhere" to protect both views'
            advice.append({'location': str(instance.path('privacy')),
                           'message': f'life_decisions[{index}]: set scope {scope} with a written basis'})
        if 'scope' in decision and (decision['scope'] not in ('home', 'everywhere') or
                                    decision['scope'] == 'home' and decision['status'] != 'dead'):
            fail('privacy', 'life decision scope must be everywhere, or home for a death decision', 'instance.life-decision-scope')
    evidence = load(instance.path('evidence'), {}) if whole else {}
    for source in evidence.get('sources', []) if chosen(instance.path('evidence')) else []:
        required(source, 'id kind record', 'evidence source')
        if source.get('kind') == 'memory':
            ref(source.get('record'), items, 'evidence source')
        elif source.get('kind') == 'import':
            ref(source.get('record'), imports, 'evidence source')
        else:
            ref(source.get('record'), records, 'evidence source')
        if source.get('sheet') is not None:
            ref(source.get('sheet'), records, 'evidence source')
    for edge in evidence.get('edges', []) if chosen(instance.path('evidence')) else []:
        required(edge, 'type from to sources confidence', 'evidence')
        ref(edge.get('from'), snapshot_refs, 'evidence')
        ref(edge.get('to'), snapshot_refs, 'evidence')
        provenance(edge.get('sources'), 'evidence')
    if own is None:
        story_hints(instance, versions_rows, evidence, graph, chosen, fail)
    chapter_count = 0
    feeds = instance.path('feeds')
    feed_ids = set()
    for directory in (sorted({p.parent for p in own if p.parent.parent == feeds}) if own is not None else
                      sorted(feeds.iterdir()) if feeds.exists() else []):
        if own is None and selected is not None and not any(str(p) in selected for p in directory.glob('*.json')):
            continue
        if directory.name.startswith('.') or not is_file(directory / 'feed.json'):
            continue
        head = load(directory / 'feed.json', {})
        chapters = load(directory / 'chapters.json', [])
        for error in assertions(chapters):
            fail(directory / 'chapters.json', error, 'instance.error')
        docs = load(directory / 'documents.json', {})
        required(head, 'id title lead persons profile', directory / 'feed.json')
        if head.get('id') in feed_ids:
            fail(directory / 'feed.json', 'duplicate feed id', 'instance.duplicate-feed-id')
        feed_ids.add(head.get('id'))
        if head.get('id') != directory.name:
            fail(directory / 'feed.json', 'feed id must match its directory', 'instance.feed-id-must-match-its-directory')
        aliases = head.get('persons', {})
        for person in aliases.values():
            ref(person, people, directory / 'feed.json')
        chapter_ids = set()
        for chapter in chapters:
            required(chapter, 'id title text people records', directory / 'chapters.json')
            cid = chapter.get('id')
            if cid in chapter_ids or (isinstance(cid, str) and (cid.startswith('__') or '/' in cid or '@' in cid)):
                fail(directory / 'chapters.json', 'duplicate or reserved chapter id: ' + str(cid), 'instance.duplicate-or-reserved-chapter-id-str-cid')
            chapter_ids.add(cid)
            for person in chapter.get('people', []):
                ref(person, aliases, directory / 'chapters.json')
            for record in chapter.get('records', []):
                ref(record.get('doc'), docs, directory / 'chapters.json')
            chapter_count += bool(chapter.get('text'))
        pictures = load(directory / 'pictures.json', {})
        images = [v for v in pictures.values() if isinstance(v, dict)]
        images += [c['picture'] for c in chapters if isinstance(c.get('picture'), dict)]
        for image in images:
            if 'kind' in image and image['kind'] not in {'period-picture', 'family-photograph', 'document-scan', 'derived-paper', 'photo-treatment', 'photo-restoration', 'generated-reconstruction', 'ours-drawing', 'reconstruction', 'generated'}:
                fail(directory / 'pictures.json', 'unknown image kind', 'instance.unknown-image-kind')
            if 'subjects' in image:
                if not isinstance(image['subjects'], list):
                    fail(directory / 'pictures.json', 'image subjects must be an array', 'instance.image-subjects-must-be-an-array')
                else:
                    for subject in image['subjects']:
                        if subject not in aliases and subject not in people:
                            fail(directory / 'pictures.json', 'unknown image subject', 'instance.unknown-image-subject')
        for ident, doc in docs.items():
            if ident.startswith('_'):
                continue
            fields = {'studio-cut': 'caption source snippets', 'derived-paper': 'caption source snippets',
                      'index': 'record caption source read'}
            required(doc, fields.get(doc.get('kind'), 'record caption source snippets'), directory / 'documents.json')
            target = doc.get('record')
            if (target is not None or doc.get('kind') not in {'studio-cut', 'derived-paper'}) and target not in records:
                fail(directory / 'documents.json', f'unknown record {target}', 'instance.f-unknown-record-target')
    if own is not None:
        return {'errors': errors, 'advice': advice, 'duplicate_candidates': duplicates}
    first = ([] if people else ['nonempty people']) + ([] if chapter_count else ['authored chapter'])
    cycle = [key for key, present in [('cases', cases), ('versions', versions), ('evidence', evidence.get('edges')), ('searches', searches)] if not present] if selected is None else []
    if errors:
        first.append('resolve validation errors')
        cycle.append('resolve validation errors')
    research_work = [dict(pair) for pair in dict.fromkeys(tuple(e.items()) for e in research_work)]
    return {'research_ready': bool(people) and not errors,
            'research_next': 'researcher: memory-first; name one bridge paper before searching indexes' if people and not errors else 'lead: resolve missing people or validation errors',
            'valid': not errors, 'errors': errors, 'advice': advice,
            'quarantine': waiting, 'applied_contributions': applied_files if selected is None else [],
            'research_in_progress': {'count': len(research_work),
                                     'paths': sorted(work_paths),
                                     'findings': research_work},
            'data_files': data_files, 'first_chapter_missing': first,
            'full_cycle_missing': cycle, 'unverified': ['historical truth and editorial judgement',
                                                     'media bytes and feed presentation: use feed check']}
