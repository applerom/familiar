# START_MODULE_CONTRACT: MOD-PERSON-CARD-OVERVIEW
# PURPOSE: Fit the author's discovery entrance into one reading while retaining every observation locator.
# PRD_REF: docs/PRD.md#PERSON-CARD
# INVARIANTS:
# - every open observation has a row locator that recovers its whole body and original source locators [review: engine lead]
# - summaries report retrieval and supplied qualifications without adjudicating namesakes [review: engine lead]
# - the short card reads the tree, the recorded versions and cited records only, and gives a protected person name and kinship [review: engine lead]
# CHANGES_WITH:
# - MOD-PERSON-CARD (uncompressed private diagnostic)
# :END_MODULE_CONTRACT
import json
import re
import shutil
import subprocess
from collections import Counter, defaultdict

from .card_context import table_view
from .card_relations import SCRIPT


def short(value, limit=160):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    text = re.sub(r'<[^>]+>', ' ', text)
    text = ' '.join(text.split())
    return text if len(text) <= limit else text[:limit - 1] + '…'


def describe(data, limit=160):
    if not isinstance(data, dict):
        return short(data, limit)
    bits = []
    for parent in ('fields', 'source'):
        nested = data.get(parent)
        if isinstance(nested, dict):
            for key in ('year', 'date', 'type', 'place', 'parish'):
                if nested.get(key):
                    bits.append(f'{key}: {short(nested[key], 35)}')
    # Stable typed facts precede prose; no inference from a matching name.
    for key in ('year', 'date', 'event', 'type', 'place', 'parish', 'literal', 'text', 'reading',
                'person', 'fields', 'title', 'label', 'summary', 'note', 'heading'):
        if key in data and data[key] not in (None, '', {}, []):
            bits.append((f'{key}: ' if key not in {'literal', 'text', 'reading', 'title'} else '') + short(data[key], limit))
    return short('; '.join(bits) or data, limit)


def host_relations(graph, selected):
    if not selected:
        return {'unestablished': 'Query is absent from the canonical tree; no relationship to the family host is asserted.'}
    node = shutil.which('node')
    if not node:
        return {'unavailable': 'Reader relationship calculation requires Node.js; no substitute calculation used.'}
    result = subprocess.run([node, '--input-type=module', '-e', SCRIPT], check=False,
                            input=json.dumps({'graph': graph, 'selected': sorted(selected)}, ensure_ascii=False),
                            capture_output=True, text=True, encoding='utf-8', timeout=15)
    if result.returncode:
        raise ValueError('reader relationship calculation failed: ' + result.stderr[:500])
    return json.loads(result.stdout)


def overview(card, entries, graph, selected, max_chars):
    card['relationship_to_host'] = host_relations(graph, selected)
    card['reading_mode'] = 'overview; truncated prose is marked …; every body and qualification is at its locator or in --full --max-chars 10000000'
    card['complete_bodies'] = False
    card['folded'] = {'literal_bodies': len(entries),
                      'import_envelopes': sum(len(e.get('representations', [])) for e in entries),
                      'container_contexts': sum(len(e.get('origins', [])) for e in entries),
                      'copy_pointers': sum(len(e.get('copies', [])) for e in entries)}
    # Literal family configurations already live in observations; reference those
    # rows instead of repeating their fields and source manifests a second time.
    by_locator = {ref: i for i, entry in enumerate(entries) for ref in entry['locators']}
    card['folded']['literal_family_configurations'] = len(card['families_as_recorded'])
    card['family_configuration_rows'] = sorted({by_locator[ref] for row in card.pop('families_as_recorded') for ref in row['locators'] if ref in by_locator})
    for row in card['people_and_nearest']:
        person = row['person']
        row['person'] = {k: person[k] for k in ('id', 'name', 'names', 'events', 'life_assessment', 'confirmation', 'relationshipUncertain') if k in person}
        row['full_person_locator'] = 'built-tree#people/' + row['id']
    # Each group is a retrieval neighbourhood, never a proposed merged identity.
    groups = defaultdict(list)
    stories = []
    for i, entry in enumerate(entries):
        data = entry['data']
        name = data.get('person', {}) if isinstance(data, dict) else {}
        group = (name.get('norm') or ' '.join(str(name.get(k) or '') for k in ('name', 'surname')).strip()) if isinstance(name, dict) else short(name, 60)
        group = group or entry['retrieval']
        groups[group].append(i)
        if entry['kind'] in {'author_argument', 'context', 'versions'} or any('/feeds/' in ref for ref in entry['locators']):
            stories.append(i)
    card['namesake_groups'] = dict(groups)
    card['group_note'] = 'Same written name or retrieval scope only; not an identity decision. Row indices refer to observations.'
    card['already_told_or_context'] = stories
    card['already_told_closed'] = [i for i, row in enumerate(card['closed']) if any('/feeds/' in ref or '/story/' in ref for ref in row['locators'])]
    # The manifest and qualifications survive even when excerpts must be shortened.
    collections = sorted({e['collection'] for e in entries})
    scopes = sorted({e['retrieval'] for e in entries})
    card['collections'], card['retrieval_scopes'] = collections, scopes
    card['observations'] = [{'locators': e['locators'], 'collection': collections.index(e['collection']),
                                 'retrieval': scopes.index(e['retrieval']), 'summary': describe(e['data'], 65),
                                 'qualification': short(e['data'].get('match', {}), 60) if isinstance(e['data'], dict) and e['data'].get('match') else ''} for e in entries]
    card['row_codes'] = 'collection and retrieval are zero-based indices in collections and retrieval_scopes.'
    counts = Counter(row[k] for row in card['observations'] for k in ('summary', 'qualification'))
    shared = sorted(s for s, n in counts.items() if len(s) > 10 and n > 1)
    card['overview_values'] = shared
    ids = {s: i for i, s in enumerate(shared)}
    for row in card['observations']:
        for key in ('summary', 'qualification'):
            row[key] = ids.get(row[key], row[key])
    card['row_codes'] += ' Integer summary/qualification cells index overview_values.'
    card['omitted'] = []
    for row in card['closed']:
        row.pop('copies', None)
        row.pop('names_and_kinship', None)
    reasons = sorted({r['reason'] for r in card['closed']})
    card['closure_reasons'] = {str(i): reason for i, reason in enumerate(reasons)}
    for row in card['closed']:
        row['reason'] = str(reasons.index(row['reason']))
    card['folded']['source_locators'] = sum(len(e['locators']) for e in entries)
    for row in card['observations']:
        row.pop('locators')
    for i, row in enumerate(card['closed']):
        row['locators'] = [i]
    card['locator_note'] = 'The zero-based observations ROW INDEX N is its locator: use the SAME query, aliases, relative seeds and catalog plus --observation N. It returns every original file/line/JSON/SQLite locator, copy, body and import envelope. Closed integer locators point into --full --inline closed[N]. Inputs must be unchanged between calls.'
    result = table_view(card)
    if len(json.dumps(result, ensure_ascii=False, separators=(',', ':'))) > max_chars:
        raise ValueError('overview locator manifest exceeds budget; increase --max-chars or narrow collections')
    return result


def _plain(value, language, limit=0):
    if isinstance(value, dict):
        value = value.get(language) or next((v for v in value.values() if v), '')
    text = ' '.join(str(value or '').split())
    return text if not limit or len(text) <= limit else text[:limit - 1] + '…'


def _address(instance, graph, sid):
    """Where one cited paper lies: its title, the nearest copy and its record; never a certified reading."""
    source = dict(graph['sources'].get(sid) or {})
    record = instance.path('records') / f'{sid}.json'
    if re.fullmatch(r'[\w.-]+', sid) and record.is_file():
        data = json.loads(record.read_text(encoding='utf-8-sig'))
        held = data.get('source') if isinstance(data.get('source'), dict) else {}
        source = {**held, 'title': data.get('title'), **{k: v for k, v in source.items() if v}, 'record': 'records/' + record.name}
    copy = next((str(source[k]) for k in ('local', 'image', 'url') if isinstance(source.get(k), str) and source[k]), '')
    place = '' if copy else _plain(', '.join(str(source[k]) for k in ('locator', 'holder') if isinstance(source.get(k), str)), '', 200)
    record = source['record'] if str(source.get('record', '')).startswith('records/') else ''
    return ' · '.join(filter(None, [sid, _plain(source.get('title') or source.get('description'), '', 90), copy or place, record]))


def brief(instance, query, *, papers=False):
    """One screen about one person: who, the leading version, the papers with their addresses, what is open."""
    from familiar.tree.builder import read_graph

    from .card_sources import fold
    from .person_card import _names, _neighbours, _protected
    graph = read_graph(instance)
    people, language = graph['people'], instance.source_language
    query = graph.get('identityAliases', {}).get(query, query)
    protected = _protected(instance, graph)[0]

    def year(value):
        found = re.search(r'\d{4}', str(value or ''))
        return found[0] if found else ''

    def dates(pid):
        if pid in protected:
            return {}
        person = people.get(pid, {})
        card = person.get('cardPresentation') or {}
        result = {}
        for field, tag in (('birth', 'BIRT'), ('death', 'DEAT')):
            if card.get(field + 'Kind') == 'withheld':
                continue
            if card.get(field):
                result[field] = _plain(card[field], language, 64)
                continue
            # The source tree can have an event but no display override.
            # Do not silently settle a conflict or promote a working guess.
            values = {_plain(e['date'], language, 64) for e in person.get('events', [])
                      if (e.get('type') == field or e.get('tag') == tag) and e.get('date')
                      and e.get('status') in (None, '', 'verified', 'export', 'confirmed')
                      and not any(e.get(k) for k in ('derived', 'estimated', 'inferred', 'viaIdentity'))}
            if len(values) == 1:
                result[field] = values.pop()
        return result

    def who(pid):
        person = people.get(pid, {})
        name = _names(person)[0] if _names(person) else pid
        shown = {} if pid in protected else person.get('cardPresentation') or {}
        values = dates(pid)
        born, died = year(values.get('birth')), year(values.get('death'))
        span = f'{born or "?"}–{died}' if died else born
        return f'{name} ({", ".join(filter(None, [pid, span, _plain(shown.get("place"), language)]))})'

    if query in people:
        chosen = [query]
    else:
        words = set(fold(query).split())
        chosen = [pid for pid, p in people.items() if words and any(words <= set(fold(n).split()) for n in _names(p))]
        exact = [pid for pid in chosen if fold(query) in {fold(n) for n in _names(people[pid])}]
        chosen = exact if len(exact) == 1 else chosen
    if not chosen:
        return f'No tree person {query!r}. A person absent from the tree and the surname neighbourhood: add --wide.'
    if len(chosen) > 1:
        rows = []
        for pid in chosen[:40]:
            parents = [who(k).split(' (')[0] for k, roles in _neighbours(graph, {pid}).items() if any(r['role'] == 'parent' for r in roles)]
            rows.append(f'- {who(pid)}' + (f', of {" and ".join(parents[:2])}' if parents else ''))
        more = f'\n… and {len(chosen) - 40} more' if len(chosen) > 40 else ''
        return f'{len(chosen)} people bear the name {query!r}; ask again with one ID:\n' + '\n'.join(rows) + more
    pid, = chosen
    person = people[pid]
    out = [who(pid)]
    kin = {}
    for other, roles in _neighbours(graph, {pid}).items():
        role = roles[0]['role'].split(';')[0].split(' or ')[0]
        basis = roles[0]['basis'] if isinstance(roles[0]['basis'], dict) else {}
        mark = '/'.join(str(basis[k]) for k in ('status', 'confidence') if basis.get(k)) if role == 'parent' else ''
        kin.setdefault(role, []).append(who(other) + (f' [{mark}]' if mark else ''))
    for role, most in (('parent', 6), ('spouse', 4), ('child', 6), ('sibling', 3)):
        if rows := kin.get(role):
            out.append(f'{role}: ' + '; '.join(rows[:most]) + (f'; … {len(rows) - most} more' if len(rows) > most else ''))
    if pid in protected:
        return '\n'.join([*out, 'living or unknown: name and kinship only'])
    shown, confirmation = person.get('cardPresentation') or {}, person.get('confirmation', {})
    prints = [f'{k} {date}' + ('' if shown.get(k) else ' (event)') for k, date in dates(pid).items()]
    out.append('Card and events: ' + ('; '.join(filter(None, [*prints, _plain(shown.get('dateBasis'), language, 220), _plain(person.get('summary'), language, 220)])) or 'no single date to display'))
    if confirmation:
        out.append(f"Standing: {confirmation.get('level', '?')}, research {confirmation.get('research', '?')}. {_plain(confirmation.get('basis'), language, 260)}")
    cited, questions = [], []
    for path in sorted(instance.path('versions').glob('*.json')):
        text = path.read_text(encoding='utf-8-sig')
        if pid not in text:
            continue
        data = json.loads(text)
        rivals = sorted((v for v in data.get('versions', []) if isinstance(v, dict)), key=lambda v: -(v.get('weight') or 0)) if isinstance(data, dict) else []
        if not rivals or pid not in [*data.get('people', []), *(k for v in rivals for k in v.get('people', []))]:
            continue
        weights = '; '.join(f"{_plain(v.get('label'), language, 70)} {v.get('weight')}" for v in rivals[:3])
        # The person's own question stands before the questions that only name them.
        own = pid in data.get('people', [])[:1] or pid in rivals[0].get('people', [])
        row = [f"- {_plain(data.get('title'), language, 90)} [{data.get('status')}, {data.get('updated', '')}]: {weights} · versions/{path.name}"]
        if data.get('status') == 'open':
            row += [f"    to ask: {_plain(t.get('text') or t.get('would'), language, 110)} — {_plain(t.get('where'), language, 80)}" for t in data.get('tests', [])[:2] if isinstance(t, dict)]
        questions.append((not own, data.get('status') != 'open', row, [s for a in rivals[0].get('for', []) if isinstance(a, dict) for s in a.get('sources', [])]))
    questions.sort(key=lambda q: q[:2])
    most = len(questions) if papers else 4
    for _, _, _, sources in questions[:most]:
        cited += sources
    if questions:
        out += ['Versions, the leading one first:', *(line for q in questions[:most] for line in (q[2] if papers else q[2][:3]))]
        if len(questions) > most:
            out.append(f'  … {len(questions) - most} more questions name this person: --papers')
    facts = [f for f in person.get('facts', []) if isinstance(f, dict) and f.get('scope') != 'search']
    cited += confirmation.get('sources', [])
    cited += [s for e in graph.get('edges', []) if pid in (e.get('child'), e.get('to')) for s in e.get('sources', [])]
    cited += [s for f in sorted(facts, key=lambda f: f.get('status') != 'verified') for s in f.get('sources', [])]
    cited = [s for s in dict.fromkeys(cited) if isinstance(s, str) and s != 'snapshot']
    limit = len(cited) if papers else 10
    if cited:
        out += [f'Papers ({len(cited)}):', *(f'- {_address(instance, graph, sid)}' for sid in cited[:limit])]
        if len(cited) > limit:
            out.append(f'  … {len(cited) - limit} more: --papers')
    out.append(f'More: --papers every question and paper, --said what the family said, --wide the surname neighbourhood (slow), tree person {pid}.')
    return '\n'.join(out)
