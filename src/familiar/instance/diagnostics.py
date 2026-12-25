"""Repeat a private terminal report while the working files have not changed."""
# START_MODULE_CONTRACT: MOD-CLI-DIAGNOSTICS
# PURPOSE: Save repeated, read-only host reports between processes: the checks, the plan, the search map and its next steps.
# PRD_REF: docs/PRD.md#INSTANCE
# INVARIANTS:
# - a next-question index can survive journal and record changes only while its other inputs and adopted evidence stand [review: engine lead]
# - only plain CLI output can be reused, never a validation or publication decision [review: engine lead]
# - missing and present literal references are dependencies alongside the authored data [review: engine lead]
# - one collected journal reading serves every search report of the same inputs; it loads as plain containers, never as code [review: engine lead]
# - the remembered tree is dropped once a changed record or journal is cited by adopted evidence, or a question, case, letter or feed cites otherwise [review: engine lead]
# CHANGES_WITH:
# - MOD-CLI
# - MOD-FAMILY-GATE
# :END_MODULE_CONTRACT
import io
import json
import os
import pickle
import stat
import sys
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path

from .directory import directory
from .gate import _FIXED, _OBSERVE, corpus_records, fixed_inputs, resting_collector
from .model import DEFAULTS
from .writer import content_digest, read_family, semantic_digest, state_memory, state_reading


def _entry(path, listings):
    parent = path.parent
    if parent not in listings:
        listings[parent] = directory(parent)
    return listings[parent].get(path.name)


def _inventory(instance, check, corpus=()):
    """scandir supplies Windows metadata with the listing, avoiding thousands of file opens."""
    from familiar import __version__
    from familiar.rules.roles import method_root
    from .validation import APPLIED
    skip = {'build', 'state', 'export', 'captures', 'originals'}
    if not check:
        skip.update(('media', 'media_archive', 'imports'))
    roots = [instance.path(key) for key in DEFAULTS if key not in skip]
    roots += [instance.root / name for name in ('familiar.toml', 'exceptions.toml', 'family/feedback/inbox')]
    roots.extend(pack['path'].parent for pack in [*instance.packs, *instance.language_pack_data.values()])
    roots.extend((method_root(), Path(__file__).resolve().parents[1]))
    roots.append(instance.path('state') / APPLIED)
    if check:
        roots.append(instance.path('state') / 'attestations.json')
        roots.append(instance.root / 'family/requests')
        roots.extend((instance.root / 'research').glob('*.md'))
    else:
        roots.extend(corpus)
    files = {}

    def visit(name, info):
        if not info or stat.S_ISLNK(info[0]):
            raise ValueError('linked input')
        if stat.S_ISDIR(info[0]):
            files[name] = 'directory'
            for child, entry in directory(name).items():
                if child != '__pycache__':
                    visit(os.path.join(name, child), entry)
        else:
            files[name] = info

    listings = {}
    for path in roots:
        try:
            entry = _entry(path, listings)
        except FileNotFoundError:
            entry = None
        if entry is None:
            if path.exists():
                raise ValueError('ambiguous input name')
            files[str(path)] = None
        else:
            visit(str(path), entry)
    if not check:  # A feed's drafts and pictures are nothing to a search report; what the feed cites is in its JSON.
        feeds = str(instance.path('feeds')) + os.sep
        files = {k: v for k, v in files.items() if v == 'directory' or not k.startswith(feeds) or k.endswith(('.json', '.jsonl'))}
    common = [instance.root, instance.host_paths, instance.config, date.today(), __version__, sys.version,
              sys.executable, os.environ.get('FAMILIAR_ASK')]
    journals = str(instance.path('searches')) + os.sep
    # Neither the tree nor the records read these three; everything else can move them.
    apart = {str(instance.path(key)) for key in ('series', 'access', 'source_recipes')}
    loose = {} if check else _loose(instance, files)
    stable = semantic_digest([common, {k: v for k, v in files.items() if not k.startswith(journals) and k not in apart
                                       and k not in loose and not (not check and v == 'directory' and CORPUS in k + os.sep)}])
    code = (str(method_root()), str(Path(__file__).resolve().parents[1]))
    engine = semantic_digest([common, {k: v for k, v in files.items() if k.startswith(code)}])
    return semantic_digest([common, files]), files, (stable, engine), loose


def _reference(path, listings):
    try:
        info = _entry(path, listings)
        if not info:
            if path.exists():
                raise ValueError('ambiguous reference')
            return None
        if stat.S_ISLNK(info[0]):
            raise ValueError('linked reference')
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as error:
        if getattr(error, 'winerror', None) == 123:  # prose that resembles a filename
            return None
        raise
    return [str(path.resolve()), *info]


def _same_references(refs):
    listings = {}
    return all(_reference(Path(p), listings) == value for p, value in refs.items())


def journal_memory(instance):
    """Only a private plain-text report may retain work across journal additions."""
    memo = _FIXED.get()
    return memo.get(('journal-memory', instance.root)) if memo is not None else None


# The tree reads these only through adoption: a record or a journal row that adopted evidence cites. A question, a case,
# a letter or a feed adopts by what it cites; the questions to the family adopt nothing.
AUTHORED = ('versions', 'cases', 'correspondence', 'feeds')
LOOSE = ('records', 'searches', 'asks', *AUTHORED)
CORPUS = os.sep + os.path.join('corpus', 'records') + os.sep


def _loose(instance, files):
    """The files a new reading can add or change without moving the tree, with their stamps."""
    roots = tuple(str(instance.path(key)) + os.sep for key in LOOSE)
    return {p: list(info) for p, info in files.items()
            if info not in ('directory', None) and (p.startswith(roots) or CORPUS in p)}


def _cites(path):
    from .display import _references
    return sorted(_references(Path(path), False, ())[0])


def _unmoved(instance, parts, now):
    """Nothing added, changed or removed since is adopted, and no question, case, letter or feed cites otherwise."""
    from .subjects import normalized
    cited, before = set(parts['cited']), parts['stamps']
    changed = {p for p in now.keys() | before.keys() if now.get(p) != before.get(p)}
    if changed & set(parts['adopted']):
        return False
    journals, records = (str(instance.path(key)) + os.sep for key in ('searches', 'records'))
    authored = tuple(str(instance.path(key)) + os.sep for key in AUTHORED)
    for path in sorted(changed):
        if path.startswith(authored):
            if path.endswith(('.json', '.jsonl')) and (_cites(path) if path in now else []) != parts['authored'].get(path, []):
                return False
        elif path not in now or not path.endswith(('.json', '.jsonl')):
            continue
        elif path.startswith(records):
            if normalized(Path(path).stem) in cited:
                return False
        elif path.startswith(journals):
            text = Path(path).read_text(encoding='utf-8-sig')
            for line in text.splitlines() if path.endswith('.jsonl') else [text]:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict) and isinstance(row.get('id'), str) and 'search:' + normalized(row['id']) in cited:
                    return False
    return True


def _sealed(stable, refs, body):
    return content_digest((json.dumps([stable, refs], sort_keys=True) + body).encode())


READING = 'research-reading.bin'
NEXT = 'next-reading.bin'
NOTES = ('protected', 'frontier')  # small answers of the same inputs that reports work out for themselves
_PLAIN = {('collections', 'Counter'), (type(Path()).__module__, type(Path()).__name__), ('familiar.research.coverage', 'SearchLine')}


class _Plain(pickle.Unpickler):
    """Containers, numbers and text. A state folder that came from elsewhere cannot run anything here."""

    def find_class(self, module, name):
        if (module, name) not in _PLAIN:
            raise pickle.UnpicklingError(f'{module}.{name} is no part of a kept reading')
        return super().find_class(module, name)


def _kept_reading(state, key, filename=READING):
    """(refs, notes, payload, reading) collected by an earlier search report from exactly these inputs, or None."""
    try:
        with (state / filename).open('rb') as stream:
            head = json.loads(stream.readline())
            if head['key'] != key:
                return None
            payload = stream.read()
        if (head['digest'] == semantic_digest([key, head['refs'], head['notes'], content_digest(payload)])
                and _same_references(head['refs'])):
            return head['refs'], head['notes'], payload, _Plain(io.BytesIO(payload)).load()
    except (OSError, ValueError, TypeError, KeyError, AttributeError, EOFError, IndexError, ImportError, pickle.PickleError):
        pass
    return None


def _keep_reading(instance, key, refs, notes, payload, filename=READING):
    head = {'key': key, 'refs': refs, 'notes': notes, 'digest': semantic_digest([key, refs, notes, content_digest(payload)])}
    state_reading(instance, filename, json.dumps(head, ensure_ascii=False).encode() + b'\n' + payload)


def _next_reading(instance, key, stamps):
    held = _kept_reading(instance.path('state'), key, NEXT)
    if not held:
        return None
    refs, notes, _, saved = held
    previous = saved['stamps']
    changed = {p for p in previous.keys() | stamps.keys() if previous.get(p) != stamps.get(p)}
    if changed and not _unmoved(instance, dict(notes, stamps=previous), stamps):
        return None
    return refs, dict(notes, next_index=saved['projection'], changes=changed)


def run(instance, name, produce):
    with resting_collector():
        return _run(instance, name, produce)


def _run(instance, name, produce):
    """A changed input during the run, an unreadable file or a damaged memo costs a fresh reading."""
    folder, _, last = name.rpartition('/')
    filename = f"{folder}/{last}.json" if folder else 'terminal-' + name + '.json'
    corpus = [] if name == 'check' else corpus_records(instance)
    try:
        key, listed, stable, loose = _inventory(instance, name == 'check', corpus)
    except (OSError, ValueError):
        return produce()
    try:
        saved = json.loads((instance.path('state') / filename).read_bytes())
        refs, text = saved['refs'], saved['text']
        if (saved['digest'] == semantic_digest([key, refs, text])
                and _same_references(refs)):
            sys.stdout.write(text)
            return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass

    refs = {}
    listings = {}
    state = instance.path('state')
    journals = str(instance.path('searches')) + os.sep
    parts, spare = {}, None
    quick = None
    questions = name.startswith('reports/next-')
    if questions:
        # A new reading can change any line's rank. Update its evidence, then rank again.
        working = (journals, str(instance.path('records')) + os.sep)
        # The map alone joins the series list to the access ledger. Recipes still govern every question.
        map_only = {str(instance.path(k)) for k in ('series', 'access')}
        next_key = semantic_digest([stable, {p: v for p, v in listed.items() if p not in map_only and not p.startswith(working)}])
        stamps = {p: v for p, v in loose.items() if p.startswith(working)}
        quick = _next_reading(instance, next_key, stamps)
    held = None if name == 'check' or questions else _kept_reading(state, key)
    part_name = 'terminal-' + ('check' if name == 'check' else 'plan') + '-parts.json'
    try:
        if held or quick:
            raise ValueError('the whole reading is at hand')
        prior = json.loads((state / part_name).read_bytes())
        if prior['digest'] == _sealed(prior['stable'], prior['refs'], prior['body']) and prior['stable'][1] == stable[1]:
            kept = json.loads(prior['body'])
            if prior['stable'][0] == stable[0] and _same_references(prior['refs']) and (
                    name == 'check' or _unmoved(instance, kept, loose)):
                parts = kept
                spare = {*kept, *kept.get('journals', ()), *kept.get('visits', ())}
                refs.update(prior['refs'])
            elif name != 'check':  # the tree is read anew; what a row says against the same tree still holds
                parts = {k: kept[k] for k in ('journals', 'visits', 'reviews', 'facts_key') if k in kept}
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass

    if quick:
        refs, parts = quick
    elif held:
        refs.update(held[0])
        parts = {**held[1], 'reading': held[3]}

    def observe(path):
        p = str(path)
        if (p not in listed or p.startswith(journals)) and p not in refs and path != state:
            try:
                refs[p] = _reference(path, listings)
            except (OSError, ValueError):
                refs[p] = False  # cannot match a stamp

    reports = {}
    output = io.StringIO()
    token = _OBSERVE.set(observe)
    try:
        with redirect_stdout(output), fixed_inputs():
            _FIXED.get()['journal-memory', instance.root] = parts
            if name == 'check':
                status = produce()  # A full check already loads the family pack.
            else:
                _FIXED.get()['corpus-records', instance.root] = corpus
                with fixed_inputs():
                    if not held and not quick:
                        read_family(instance)
                    status = produce()
                    if name == 'plan' and status == 0:
                        # The next command asks for this subset of the very same journal.
                        from familiar.research.coverage import line_front, markdown_lines, planning_coverage
                        try:
                            data = planning_coverage(instance)
                            reports['terminal-lines.json'] = markdown_lines(line_front(data), data['language']) + '\n'
                        except (ValueError, OSError, KeyError, TypeError):
                            pass  # Only the coverage command owns its diagnostics.
                    if parts and not held and not quick:
                        if 'cited' not in parts:
                            from .display import research_adoption
                            files, cited, *_ = research_adoption(instance)
                            authored = tuple(str(instance.path(key)) + os.sep for key in AUTHORED)
                            parts.update(cited=sorted(cited), adopted=sorted(str(p) for p in files if str(p) in loose),
                                         authored={p: _cites(p) for p in loose if p.startswith(authored) and p.endswith(('.json', '.jsonl'))})
                        parts['stamps'] = loose
    finally:
        _OBSERVE.reset(token)
    projection = parts.pop('next_index', None)
    made = parts.pop('collected', None) or (held and held[2])
    notes = {k: parts[k] for k in NOTES if k in parts}
    text = output.getvalue()
    sys.stdout.write(text)
    if status == 0:
        try:
            if (key == _inventory(instance, name == 'check', None if name == 'check' else corpus_records(instance, known=corpus))[0]
                    and _same_references(refs)):
                reports[filename] = text
                for target, body in reports.items():
                    state_memory(instance, target, dict(refs=refs, text=body, digest=semantic_digest([key, refs, body])),
                                 keep=60 if '/' in target else None)
                if projection is not None and (not quick or parts['changes']):
                    payload = pickle.dumps(dict(projection=projection, stamps=stamps), pickle.HIGHEST_PROTOCOL)
                    bindings = {k: parts[k] for k in ('protected', 'adopted', 'cited')}
                    _keep_reading(instance, next_key, refs, bindings, payload, NEXT)
                if made and name != 'check' and not (held and notes == held[1]):
                    _keep_reading(instance, key, refs, notes, made)
                # A few new journals beside a memory that still holds are cheaper to read again than to rewrite it.
                if parts and not held and not quick and (spare is None or parts.keys() - spare
                              or len({*parts.get('journals', ()), *parts.get('visits', ())} - spare) > 24):
                    body = json.dumps(parts, ensure_ascii=False, separators=(',', ':'), default=str)
                    state_memory(instance, part_name, dict(body=body, refs=refs, stable=stable, digest=_sealed(stable, refs, body)))
        except (OSError, ValueError, TypeError):
            pass
    return status
