# START_MODULE_CONTRACT: MOD-RESEARCH-PACKET
# PURPOSE: Recover primary line evidence independently of an owner's selection and stage its argument for review.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - packet selection uses applied working people rather than unvalidated declarations [review: engine lead]
# - graph-only people and additive evidence retain their contribution locators [review: engine lead]
# - reviewer evidence uses literal fields only and withholds working links, ranks and arguments [review: engine lead]
# - household and version excerpts never count as delivered evidence bodies [review: engine lead]
# - bounded packets give linked evidence first and count omissions by collection [test: tests/gate/test_data_guarantees.py::test_f1_shown_reference_resolves]
# - the packet declares its internal audience in its own bytes [review: engine lead]
# CHANGES_WITH:
# - MOD-RESEARCH-KIN (private working context)
# - MOD-PUBLICATION (declared reader surfaces and default-deny policy)
# - MOD-FAMILY-WRITER (the sole filesystem and generation boundary)
# - docs/PRD.md#FORMS
# :END_MODULE_CONTRACT
import json
from collections import defaultdict
from itertools import zip_longest
from pathlib import Path, PureWindowsPath

from familiar.instance.gate import boundary, evaluate, file_text, files_under, fixed_inputs, hidden, is_file


def _collect(path):
    files = [path] if is_file(path) else files_under(path)
    result = []
    for file in files:
        if file.suffix not in {'.json', '.jsonl'} or hidden(file, path):
            continue
        try:
            text = file_text(file, 'utf-8-sig')
            lines = enumerate(text.splitlines(), 1) if file.suffix == '.jsonl' else [(None, text)]
            for line, raw in lines:
                if line and not raw.strip():
                    continue
                value = json.loads(raw)
                for row in value if isinstance(value, list) else [value]:
                    if not isinstance(row, dict):
                        raise TypeError(f'expected object: {file}')
                    entry = {'locator': str(file), 'data': row}
                    if line:
                        entry['line'] = line
                    result.append(entry)
        except (ValueError, OSError) as exc:
            raise ValueError(f'unreadable collection {path}, file {file}: {exc}') from exc
    return result


@boundary('diagnostic')
def packet(instance, *, case=None, people=(), mode='owner', stage='evidence', max_chars=None, kin_only=False):
    """Assemble the line packet; locators are relative to the family root, never host paths."""
    if mode not in ('owner', 'second-look') or stage not in ('evidence', 'argument'):
        raise ValueError('unknown packet mode or stage')
    if max_chars is None:
        max_chars = 5000 if kin_only else 24000
    with fixed_inputs():
        if kin_only:
            return _packet(instance, case=case, people=people, mode=mode, stage=stage,
                           max_chars=max_chars, kin_only=True, envelope={'audience': 'internal',
                           'output': {'state': 'preview'}, 'trust': {'checked': False}})
        verdict = evaluate(instance)
        envelope = {'audience': 'internal', 'output': {'state': 'preview'},
                    'trust': {'blocked': verdict['blocked'], 'findings_count': len(verdict['findings'])}}
        return _packet(instance, case=case, people=people, mode=mode, stage=stage,
                       max_chars=max_chars, envelope=envelope)


def _relative(value, root, *, exclude=()):
    if isinstance(value, dict):
        return {k: _locator(v, root) if k == 'locator' else _relative(v, root, exclude=exclude)
                for k, v in value.items() if k not in exclude}
    if isinstance(value, list):
        return [_relative(v, root, exclude=exclude) for v in value]
    return value


def _locator(text, root):
    path, base = Path(str(text)), Path(root)
    if not path.is_absolute():
        if PureWindowsPath(str(text)).is_absolute():
            return 'host:' + PureWindowsPath(str(text)).name
        return text
    try:
        return path.relative_to(base).as_posix()
    except ValueError:
        return 'host:' + path.name


def _partition(rows, matches):
    linked, other = [], []
    for row in rows:
        (linked if matches(row['data']) else other).append(row)
    return linked, other


def _size(value):
    return len(json.dumps(value, ensure_ascii=False))


def _literal(row, fields):
    return {k: row[k] for k in fields.split() if isinstance(row.get(k), (str, int, float))}


def _evidence(kind, data):
    """Project literal testimony. Never try to strip opinions from a working card or an analysis."""
    if kind == 'records':
        out = _literal(data, 'id kind date reading literal')
        source = data.get('source')
        if isinstance(source, dict):
            out['source'] = _literal(source, 'holder locator collection volume page number image')
        fields = data.get('fields')
        if isinstance(fields, dict):
            keys = {'name', 'surname', 'given', 'patronymic', 'maiden', 'father', 'mother', 'spouse', 'age', 'date',
                    'year', 'place', 'parish', 'occupation', 'residence', 'written', 'literal', 'birth date',
                    'birthplace', 'date of birth', 'date of death', 'date of baptism', 'name of child'}
            out['fields'] = {k: v for k, v in fields.items() if k.casefold() in keys
                             and isinstance(v, (str, int, float))}
        for act in data.get('acts', []):
            item = _literal(act, 'event date number place parish')
            item['named'] = [_literal(p, 'role written doubt') for p in act.get('named', [])]
            out.setdefault('acts', []).append(item)
        return out
    if kind == 'memory':
        return {**_literal(data, 'id date told_by visibility'),
                'items': [_literal(item, 'id text witness strength visibility') for item in data.get('items', [])]}
    if kind == 'answers':
        return _literal(data, 'id request by at text witness strength')
    if kind == 'requests':
        return _literal(data, 'id holder question')
    if kind == 'searches':
        out = _literal(data, 'id at source hits result_state')
        coverage = data.get('coverage')
        if isinstance(coverage, dict):
            out['coverage'] = _literal(coverage, 'years read total')
            for key in ('years', 'forms'):
                if isinstance(coverage.get(key), list):
                    out['coverage'][key] = [v for v in coverage[key] if isinstance(v, (str, int))]
        return out
    raise ValueError(f'no blind projection for {kind}')


def _entry(entry, root, mode, section, kind):
    collection = kind.removesuffix('_superset')
    exclude = ()
    if mode == 'second-look':
        if section == 'primary_evidence':
            entry = dict(entry, data=_evidence(collection, entry['data']))
        else:
            exclude = {'second_looks', 'narrative', 'story', 'stories', 'verdict', 'reviews'}
    elif collection in {'person_cards', 'contributions', 'associations'}:
        exclude = {'weight', 'accepted', 'decision', 'verdict', 'confidence'}
    return _relative(entry, root, exclude=exclude)


def _context(graph, focus, aliases, versions, language, budget, records, protected):
    """Spend on paths and one line per question before giving any argument a second turn."""
    from .kin import grounds, household, question

    lines = list(household(graph, focus, language, aliases, compact=budget < 3000))
    samples = [line for turn in zip_longest(*(grounds(row, language) for row in versions))
               for line in turn if line]
    skipped = {'kin_lines': len(lines), 'questions': len(versions), 'argument_samples': len(samples)}
    if protected:
        skipped['protected_questions'] = protected
    result = {'kin': [], 'version_index': [], 'argument_samples': [], 'skipped': skipped}
    if records:
        result['linked_record_ids'] = []
        skipped['linked_record_ids'] = len(records)
    room = budget - _size(result)
    if room < 0:
        return {}

    def add(key, line):
        nonlocal room
        cost = _size(line) + (2 if result[key] else 0)
        if cost > room:
            return False
        room -= cost
        result[key].append(line)
        return True

    reserve = min(room // 3, 340 * len(versions))
    if records:
        reserve += min(room // 6, 250 * len(samples) + 32 * len(records))
    for line in lines:
        if (len(result['kin']) > len(focus) and room < reserve) or not add('kin', line):
            break
    ids = [row['data']['id'] + ' …' for row in versions]
    left = sum(_size(q) + 2 for q in ids) + min(room // 3, 220 * len(samples))
    for row, qid in zip(versions, ids):
        left -= _size(qid) + 2
        for width in (92, 40, 16):
            line = question(row, language, width)
            if _size(line) + 2 + left <= room:
                break
        else:
            line = qid
        if not add('version_index', line):
            break
    for line in samples[:2]:
        if not add('argument_samples', line):
            break
    for record in records:
        if not add('linked_record_ids', record['data'].get('id') or Path(record['locator']).name):
            break
        skipped['linked_record_ids'] -= 1
    for line in samples[len(result['argument_samples']):]:
        if not add('argument_samples', line):
            break
    for line in lines[len(result['kin']):]:
        if not add('kin', line):
            break
    skipped['kin_lines'] -= len(result['kin'])
    skipped['questions'] -= len(result['version_index'])
    skipped['argument_samples'] -= len(result['argument_samples'])
    result['skipped'] = {k: v for k, v in skipped.items() if v}
    return result


def _bounded(result, sections, root, max_chars, context=None):
    # Reserve one count per collection. A large omitted corpus then costs only
    # its collection name and count, leaving space for whole evidence entries.
    omitted = {section: {kind: len(rows) for kind, rows in groups.items() if rows}
               for section, groups in sections}
    result['omitted'] = omitted
    size = _size(result)
    if sections and size + 500 > max_chars and context:
        result['selection_note'] = 'Excerpts. Increase --max-chars for omitted rows.'
        size = _size(result)
    if size > max_chars:
        raise ValueError('selection metadata and omission counts exceed budget; narrow people or increase max_chars')
    if context:
        room = max_chars - size
        budget = room if not sections else min(16000, max(room // 2, min(room, 5000)))
        if sections and (records := sections[0][1].get('records')):
            first = _size({'records': [_relative(records[0], root)]}) - 2
            if first <= room and (first <= room // 2 or room < 3000):
                budget = min(budget, room - first)
        result = {**context(budget), **result}
        size = _size(result)

    # Give each linked collection a turn, then spend the remainder on wider context.
    # No need to traverse thousands of unused objects once even an empty row cannot fit.
    minimum = _size({'locator': '', 'data': {}})
    record_target = size + (max_chars - size) // 3
    for wider in (False, True):
        queues = [(section, kind, iter(rows)) for section, groups in sections for kind, rows in groups.items()
                  if rows and (kind.endswith('_superset') or kind in ('contributions', 'contribution_arguments', 'identity_decisions')) == wider]
        while queues and size + minimum <= max_chars:
            again = []
            for section, kind, entries in queues:
                target = result[section]
                opening = 2 if kind in target else _size({kind: []}) - 2 + (2 if target else 0)
                space = max_chars - size - opening - minimum
                if space < 0:
                    continue
                for entry in entries:
                    data = entry['data']
                    if len(str(data.get('id', ''))) + len(str(data.get('reading') or '')) > space:
                        continue
                    row = _entry(entry, root, result['mode'], section, kind)
                    cost = _size(row) + opening
                    if size + cost <= max_chars:
                        target.setdefault(kind, []).append(row)
                        size += cost
                        omitted[section][kind] -= 1
                        if kind == 'records' and size < record_target:
                            opening = 2
                            space = max_chars - size - opening - minimum
                            continue
                        again.append((section, kind, entries))
                        break
            queues = again
    result['omitted'] = {section: {kind: count for kind, count in counts.items() if count}
                         for section, counts in omitted.items() if any(counts.values())}
    return result


def _packet(instance, *, case=None, people=(), mode='owner', stage='evidence', max_chars=24000,
            envelope=None, kin_only=False):
    from familiar.instance.subjects import explicit_subjects
    from familiar.tree.builder import people_index, read_graph

    if max_chars < 1000:
        raise ValueError('max_chars must be at least 1000 including the diagnostic envelope')
    blind = mode == 'second-look' and stage == 'evidence'
    if kin_only and blind:
        raise ValueError('save your independent evidence table before --stage argument --kin-only')
    keys = ('cases', 'versions', 'memory', 'answers', 'records', 'searches', 'asks')
    collections = {k: _collect(instance.path(k)) for k in ('cases', 'versions')}
    selected_cases = [r for r in collections['cases'] if r['data'].get('id') == case] if case else []
    if case and not selected_cases:
        raise ValueError(f'unknown case {case}')
    qids = {r['data']['question'] for r in selected_cases}
    graph = read_graph(instance)
    if not blind:
        # Apply the same leading corrections as the working tree, privately on the changed cards.
        from copy import deepcopy
        from familiar.tree.amendments import current, lead
        graph = dict(graph, people=graph['people'].copy())
        for amendment in current(instance, graph):
            if amendment['leading']:
                pid = amendment['person']
                person = graph['people'][pid] = deepcopy(graph['people'][pid])
                refs = [s for s in amendment.get('sources', []) if s in graph['sources']]
                lead(person, amendment, refs, instance.source_language, with_basis=True)
    known = people_index(graph)

    def canonical(ids):
        return {known[p]['id'] if p in known else p for p in ids if isinstance(p, str)}

    selected_people = set(people)
    requested = canonical(selected_people)
    versions = [r for r in collections['versions'] if r['data'].get('id') in qids or requested.intersection(canonical(r['data'].get('people', [])))]
    for row in versions:
        qids.add(row['data']['id'])
        selected_people.update(row['data']['people'])
    if not case:
        selected_cases = [r for r in collections['cases'] if r['data'].get('question') in qids]
    if selected_people - known.keys():
        raise ValueError(f'unknown people: {sorted(selected_people - known.keys())}; inspect ids with tree build --view working')
    selected_people = {known[p]['id'] for p in selected_people}
    if not selected_people:
        raise ValueError('select a case or at least one person')
    focus = requested or selected_people
    parents = {e['parent'] for e in graph['edges'] if e['child'] in focus}

    def relevance(row):
        members = canonical(row['data']['people'])
        return -len(focus & members), -len(parents & members)

    versions.sort(key=relevance)
    aliases = defaultdict(list)
    for pid in sorted(set(people) - focus):
        aliases[known[pid]['id']].append(pid)
    envelope = {'mode': mode, 'stage': stage, **(envelope or {})}

    def context(budget, linked_records=()):
        historical = [r for r in versions if all(known[p].get('life_assessment', {}).get('status') == 'dead'
                                                 for p in r['data']['people'])]
        return _context(graph, sorted(focus), aliases, historical, instance.source_language, budget, linked_records,
                        len(versions) - len(historical))

    if kin_only:
        envelope['excerpts'] = True
        return _bounded(envelope, [], instance.root, max_chars, context)

    collections.update({k: _collect(instance.path(k)) for k in keys[2:]})
    snapshot = instance.path('tree_snapshot') / 'people.json'
    contributions = [] if blind else _collect(instance.path('contributions'))
    ask_versions = qids | {v['id'] for row in versions for v in row['data'].get('versions', []) if v.get('id')}
    requests = [r for r in collections['asks'] if r['data'].get('aim', {}).get('version') in ask_versions or r['data'].get('case') == case and case]
    request_ids = {r['data']['id'] for r in requests}
    cards = [known[pid] for pid in sorted(selected_people, key=lambda pid: (pid not in focus, pid))]
    sources = graph['sources']
    cited = {sid for card in cards if card['id'] in focus
             for row in card.get('events', []) + card.get('facts', [])
             for sid in (row.get('provenance') or []) + (row.get('sources') or [])}
    cited_records = {sources.get(sid, {}).get('record', sid) for sid in cited}

    def named_record(record):
        if record.get('id') in cited_records:
            return True
        try:
            return bool(focus & canonical(explicit_subjects(record)))
        except (ValueError, TypeError, AttributeError):
            return False  # The diagnostic verdict already reports malformed record shapes.

    if mode == 'second-look':
        collections['records'] = [r for r in collections['records'] if not r['data'].get('record_role')]
    records, other_records = _partition(collections['records'], named_record)
    if not blind:
        records.sort(key=lambda row: row['data'].get('id') not in cited_records)
    answers, other_answers = _partition(
        collections['answers'], lambda row: row.get('request') in request_ids or
        bool(focus & canonical(row.get('people', []))))
    memory, other_memory = _partition(
        collections['memory'], lambda row: any(
            item.get('id') in cited or bool(focus & canonical([item.get('person')]))
            for item in row.get('items', []) if isinstance(item, dict)))
    primary = {
        'records': records,
        'answers': answers,
        'memory': memory,
        'searches': [r for r in collections['searches'] if r['data'].get('question') in qids],
        'requests': requests,
        'memory_superset': other_memory,
        'answers_superset': other_answers,
        'records_superset': other_records,
    }
    if mode == 'owner':
        applied = {instance.root / row['file'] for row in graph['research']['contributions']['applied']}
        locators = {pid: row['locator'] for row in contributions if Path(row['locator']) in applied
                    for pid in row['data'].get('people', {})}
        linked, other = _partition(
            contributions, lambda row: bool(cited.intersection(row.get('sources', {}))) or
            any(focus & canonical(row.get(kind, {})) for kind in ('people', 'events', 'facts', 'media')))
        associations, other_associations = _partition(
            _collect(instance.path('associations')),
            lambda row: bool(focus & canonical([row.get('from'), row.get('to')])))
        primary.update(person_cards=[{'locator': locators.get(r['id'], str(snapshot)), 'data': r} for r in cards],
                       contributions=linked, associations=associations,
                       evidence_superset=_collect(instance.path('evidence')),
                       associations_superset=other_associations, contributions_superset=other)
    result = {**envelope, 'people': sorted(requested if blind else selected_people),
              'missing_collections': [k for k in keys if not instance.path(k).exists()] + ([] if snapshot.exists() else ['person_cards']),
              'selection_note': 'Excerpts first. Protected cards excluded from summaries. Retry with larger --max-chars for omitted rows. Images not inspected.',
              'primary_evidence': {}}
    if not blind and selected_people != focus and _size(result) + 900 > max_chars:
        result.update(people=sorted(focus), additional_people_omitted=len(selected_people - focus))
    sections = [('primary_evidence', primary)]
    if mode == 'second-look':
        result['selection_note'] = 'Selected literal fields, family testimony and coverage only. No assessed cards or analysis records. Inspect originals separately.'
    if not blind:
        argument = {'versions': versions, 'cases': selected_cases,
                    'contribution_arguments': contributions,
                    'identity_decisions': _collect(instance.path('identity_decisions'))}
        result['owner_argument_open_after_own_evidence_table'] = {}
        sections.append(('owner_argument_open_after_own_evidence_table', argument))
    else:
        result['argument_gate'] = 'Save your own evidence table before --stage argument. Other reviews and stories remain closed.'
    return _bounded(result, sections, instance.root, max_chars, None if blind else lambda room: context(room, records))
