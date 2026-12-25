# START_MODULE_CONTRACT: MOD-INSTANCE-TIMELINE-LINE
# PURPOSE: Follow a family line through dated events, linked records and places without a known land.
# PRD_REF: docs/PRD.md#REGION-PACK
# INVARIANTS:
# - a line retains places outside the bank and includes evidence within the chosen period [test: tests/research/test_timeline.py::test_timeline_for_the_page_and_line]
# CHANGES_WITH:
# - MOD-INSTANCE-TIMELINE (historical context and place selection)
# :END_MODULE_CONTRACT
"""Dated evidence for a family line, including papers entered in its working tree."""
import re

from .gate import fixed_inputs
from .timeline import _find_land, _place_index, _tree_events, date_bounds, labels


def line_events(instance, line, first, last, bank, cards):
    from familiar.tree.builder import read_graph
    from familiar.tree.surnames import birth_names, clan_key

    graph = read_graph(instance)
    people, aliases = graph['people'], graph.get('identityAliases', {})
    members = {pid for pid, row in people.items() if row.get('surnameDisplay', {}).get('clan') == line}
    if not members:
        members = {pid for pid, names in birth_names(graph).items()
                   if any(clan_key(name.get('surname')) == clan_key(line) for name in names)}
    members.update(aliases.get(pid, pid) for _, _, _, fields, _ in cards
                   if line in fields.get('lines', '').split() for pid in fields.get('people', '').split())
    members.intersection_update(people)
    rows, skipped = _tree_events(graph, members, first, last, language=instance.source_language, details=True)
    with fixed_inputs():
        rows.extend(_documents(instance, graph, members, first, last, rows))
    index = _place_index(bank, cards)
    for row in rows:
        row['land'] = _find_land(row['where'], index)
        row['names'] = [people[pid].get('name') or pid for pid in row['people']]
    return members, rows, skipped


def _documents(instance, graph, members, first, last, events):
    document_date = labels(instance.source_language)['document_date']
    from familiar.checks.engine import record_path
    from familiar.tree.builder import read_json

    cited = {}
    for row in events:
        for sid in row['basis']:
            if isinstance(sid, str):
                rid = graph['sources'].get(sid, {}).get('record') or sid
                for pid in row['people']:
                    cited.setdefault((pid, rid), []).append((row['start'], row['end']))
    papers = {}
    for pid in sorted(members):
        for fact in graph['people'][pid].get('facts', []):
            if fact.get('label') == 'document':
                for sid in fact.get('sources', []):
                    entry = graph['sources'].get(sid, {})
                    rid = entry.get('record') or sid
                    papers.setdefault(rid, (set(), entry))[0].add(pid)

    for rid, (people, entry) in papers.items():
        record = read_json(record_path(instance, rid), {})
        raw = str(record.get('date') or '')
        if not re.fullmatch(r'\d{4}(?:-\d{2}(?:-\d{2})?)?', raw):
            continue
        try:
            begin, end = date_bounds(raw)
        except ValueError:
            continue
        if begin > last or end < first:
            continue
        low, high = begin.isoformat(), end.isoformat()
        people = sorted(pid for pid in people if not any(start <= high and low <= finish
                                                       for start, finish in cited.get((pid, rid), [])))
        if not people:
            continue
        citation = record.get('source') or {}
        place = (record.get('place_scope') or {}).get('place') or record.get('place') or entry.get('place') or ''
        yield dict(id=f'record/{rid}', land=None, scope='tree', role='person', kind='tree-document',
                   where=place, date=raw, start=low, end=high,
                   timing='day' if begin == end else 'interval', fact=record.get('title') or rid,
                   people=people, groups=[], lenses=[], basis=[rid],
                   citation={key: citation[key] for key in ('holder', 'locator', 'url') if isinstance(citation.get(key), str)},
                   holds=document_date)


def land_groups(result, language):
    """Keep places without a bank land beside the places already in the bank."""
    unknown = labels(language)['no_place']
    groups = {}
    for land in (*result['selected'], *result['comparison']):
        groups[land] = dict(land=land, label=land, rows=[], measurements=[])
    for row in result['rows']:
        place = row['land'] or str(row['where']).partition(',')[0].strip()
        key = row['land'] or ('unmapped', place.casefold())
        group = groups.setdefault(key, dict(land=row['land'], label=place or unknown,
                                            rows=[], measurements=[]))
        group['rows'].append(row)
    for series in result['measurements']:
        groups[series['land']]['measurements'].append(series)
    return [group for group in groups.values() if group['rows'] or group['measurements']]
