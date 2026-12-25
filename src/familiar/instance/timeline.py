# START_MODULE_CONTRACT: MOD-INSTANCE-TIMELINE
# PURPOSE: Compare local events with dated historical series on the scale of the source.
# PRD_REF: docs/PRD.md#REGION-PACK
# INVARIANTS:
# - keep the date of an administrative change distinct from the period when it took effect [test: tests/research/test_timeline.py::test_a_register_transfer_can_apply_after_its_letter]
# CHANGES_WITH:
# - MOD-INSTANCE-PACKS (historical context and place selection)
# :END_MODULE_CONTRACT
"""Chronological research lookup over the same sourced cards used for everyday life."""
import calendar
import math
import re
from collections import Counter
from datetime import date
from functools import lru_cache

from .gate import boundary
from .model import require
from .packs import bundled_root, pack_file, read, reference_cards, reference_lands


@lru_cache(maxsize=8)
def labels(language):
    return {key: words.get(language, words['en'])
            for key, words in read(bundled_root() / 'timeline-labels.toml').items()}


def lenses(language='en'):
    rows = read(bundled_root() / 'timeline-lenses.toml')
    for row in rows.values():
        for key in ('name', 'question', 'source'):
            row[key] = row[key].get(language, row[key]['en'])
    return rows


def date_bounds(value):
    """Expand only the precision supplied, on the comparison (Gregorian) calendar."""
    require(isinstance(value, str) and re.fullmatch(r'[0-9]{4}(?:-[0-9]{2}(?:-[0-9]{2})?)?', value),
            f'expected YYYY, YYYY-MM or YYYY-MM-DD: {value}')
    parts = [int(n) for n in value.split('-')]
    year = parts[0]
    if len(parts) == 1:
        return date(year, 1, 1), date(year, 12, 31)
    month = parts[1]
    if len(parts) == 2:
        return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])
    day = date(*parts)
    return day, day


def _card_dates(fields):
    years = fields['years'].split('-')
    start = fields.get('when', years[0])
    end = fields.get('until', start if 'when' in fields else years[-1])
    first, last = date_bounds(start)[0], date_bounds(end)[1]
    require(int(years[0]) <= first.year <= last.year <= int(years[-1]) and first <= last,
            f"{fields['id']}: dated interval falls outside its declared years or is reversed")
    return first, last, start if start == end else f'{start}…{end}'


def _match_window(fields, first, last):
    a, b, label = _card_dates(fields)
    active = None
    if 'activefrom' in fields or 'activeto' in fields:
        require(all(fields.get(key) for key in ('activefrom', 'activeto', 'activebasis')),
                f"{fields['id']}: a period of applicability requires both bounds and its basis")
        low, high = date_bounds(fields['activefrom'])[0], date_bounds(fields['activeto'])[1]
        require(low <= high, f"{fields['id']}: reversed period of applicability")
        active = (low, high)
    if a <= last and first <= b:
        return a, b, label, 'day' if a == b else 'interval'
    if active and active[0] <= last and first <= active[1]:
        return active[0], active[1], label, 'attested-period'
    return None


def _tree_window(raw, style):
    from .calendar import convert
    from familiar.tree.life import _birth_bounds
    months = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
    marked = re.fullmatch(r'@#D(JULIAN|GREGORIAN)@\s+(.+)', raw, re.I)
    text = marked[2] if marked else raw
    style = (marked[1] if marked else str(style or '')).lower()
    if style in ('julian', 'gregorian'):
        iso = text if re.fullmatch(r'\d{4}-\d{2}-\d{2}', text) else None
        ged = re.fullmatch(r'(\d{1,2}) ([A-Z]{3}) (\d{4})', text.upper())
        if ged and ged[2] in months:
            iso = f'{ged[3]}-{months.index(ged[2]) + 1:02d}-{int(ged[1]):02d}'
        if iso:
            try:
                day = date.fromisoformat(convert(iso, style)['gregorian'])
                return day, day, 'tree-day'
            except ValueError:
                return None
    years = _birth_bounds(text)
    if years:
        return date(max(1, years[0]), 1, 1), date(min(9999, years[1]), 12, 31), 'tree-year-band'
    return None


def _person_events(instance, person_id, first, last):
    from familiar.tree.builder import read_graph

    graph = read_graph(instance)
    person_id = graph.get('identityAliases', {}).get(person_id, person_id)
    require(person_id in graph['people'], f'unknown person: {person_id}')
    rows, skipped = _tree_events(graph, {person_id}, first, last, language=instance.source_language)
    return person_id, rows, skipped


def _tree_events(graph, people, first, last, *, language, details=False):
    msg = labels(language)
    owners = [(pid, graph['people'][pid], {pid}) for pid in sorted(people)]
    for family in graph.get('families', []):
        if members := people.intersection((family.get('husband'), family.get('wife'))):
            owners.append((family['id'], family, members))
    result = []
    skipped_dates = 0
    for owner_id, owner, members in owners:
        for index, event in enumerate(owner.get('events', [])):
            raw = str(event.get('date') or '')
            window = _tree_window(raw, event.get('calendar'))
            if not window:
                skipped_dates += 1
                continue
            low, high, timing = window
            if low > last or high < first:
                continue
            fact = (event.get('value') if details else None) or event.get('type') or 'event'
            result.append(dict(id=f'tree/{owner_id}/{index}', land=None, scope='tree', role='person',
                               where=event.get('place') or '', kind='tree-event', date=raw,
                               start=low.isoformat(), end=high.isoformat(),
                               timing=timing, fact=str(fact),
                               status=event.get('status') or owner.get('status') or 'as-entered', people=sorted(members),
                               groups=[], lenses=[], basis=event.get('provenance') or owner.get('provenance') or [],
                               holds=msg['tree_day_note' if timing == 'tree-day' else 'tree_year_note']))
    return result, skipped_dates


def _locate_events(events, bank):
    aliases = {}
    for land, (_, definition) in bank.items():
        for alias in definition.get('aliases', []):
            aliases.setdefault(alias.strip().casefold(), set()).add(land)
    for event in events:
        raw = event.get('where') or ''
        matches = aliases.get(raw.strip().casefold(), set()) if isinstance(raw, str) else set()
        if len(matches) == 1:
            event['land'] = next(iter(matches))


def _place_index(bank, cards):
    """Use explicit land aliases first, then unambiguous place names already filed there."""
    aliases, places = {}, {}

    def add_place(land, where):
        where = where.strip().casefold()
        for name in (where, where.partition(',')[0].strip()):
            if name:
                places.setdefault(name, set()).add(land)

    for land, (pack, definition) in bank.items():
        for alias in (land, land.replace('-', ' '), *definition.get('aliases', [])):
            aliases.setdefault(alias.strip().casefold(), set()).add(land)
        for sheet in definition.get('measurements', []):
            for series in read(pack_file(pack, sheet))['series']:
                add_place(land, series['where'])
    for land, _, _, fields, _ in cards:
        add_place(land, fields.get('where', ''))
    return aliases, places


def _find_land(value, index):
    aliases, places = index
    if not isinstance(value, str):
        return None
    value = value.strip().casefold()
    for name in dict.fromkeys((value, value.partition(',')[0].strip())):
        matches = aliases.get(name) or places.get(name, set())
        if matches:
            return next(iter(matches)) if len(matches) == 1 else None
    return None


def _parallels(rows, bank):
    """Keep place and time tests attached to each event even across a move."""
    for anchor in rows:
        if anchor.get('role') not in ('person', 'family', 'lead') or not anchor.get('land'):
            continue
        nearby = bank[anchor['land']][1].get('context', [])
        for item in rows:
            if item is anchor or item['scope'] == 'tree':
                continue
            if item['land'] != anchor['land'] and item['land'] not in nearby:
                continue
            bounds = [(item['start'], item['end'], item['timing'])]
            if item.get('activefrom'):
                lo, hi = date_bounds(item['activefrom'])[0], date_bounds(item['activeto'])[1]
                bounds.append((lo.isoformat(), hi.isoformat(), 'attested-period'))
            for lo, hi, timing in bounds:
                if lo <= anchor['end'] and anchor['start'] <= hi:
                    same_day = lo == hi == anchor['start'] == anchor['end']
                    relation = ('source-day' if same_day else 'attested-period' if timing == 'attested-period'
                                else 'overlapping-interval')
                    yield dict(anchor=anchor['id'], context=item['id'], time=relation,
                               place='same-land' if item['land'] == anchor['land'] else 'comparison-land',
                               common_groups=sorted(set(anchor['groups']).intersection(item['groups'])))
                    break


def _comparisons(rows, bank):
    """Test a cited historical explanation even when its date misses the query."""
    targets = {ref for row in rows for ref in row.get('compare', [])}
    places = {ref.partition('/')[0] for ref in targets}
    relevant = {key: bank[key] for key in places & bank.keys()}
    cards = {}
    for land, _, _, fields, sheet in reference_cards(relevant, timeline=True):
        ref = f"{land}/{fields['id']}"
        if ref in targets:
            cards[ref] = fields, sheet, land
    for row in rows:
        for ref in row.get('compare', []):
            if ref not in cards:
                yield dict(anchor=row['id'], context=ref, time='source-gap')
                continue
            fields, sheet, land = cards[ref]
            start, end, label = _card_dates(fields)
            first, last = date_bounds(row['eventstart'])[0], date_bounds(row['eventend'])[1]
            active = _match_window(fields, first, last)
            if active and active[3] == 'attested-period':
                relation = 'attested-period'
            elif start > last:
                relation = 'context-later'
            elif end < first:
                relation = 'context-earlier'
            else:
                relation = 'source-day' if first == last == start == end else 'overlapping-interval'
            yield dict(anchor=row['id'], context=ref, time=relation, date=label,
                       where=fields.get('where') or land, fact=fields['fact'], holds=fields['holds'],
                       activebasis=fields.get('activebasis', ''), basis=fields['basis'],
                       sheet=sheet, pack=bank[land][0]['id'])


def _regional_series(packs, countries, first, last, wanted):
    topics = {'calendar': {'records'}, 'border': {'landscape', 'state', 'faith', 'mobility', 'conflict'},
              'record_language': {'records', 'culture', 'state', 'faith'}}
    entries = {}
    for pack in packs:
        sheet = pack['data'].get('pack', {}).get('files', {}).get('chronology')
        if not sheet:
            continue
        for series, values in read(pack_file(pack, sheet)).items():
            if series not in topics or (wanted and not wanted.intersection(topics[series])):
                continue
            for entry in values:
                begin, finish = entry['years']
                if countries.intersection(entry['countries']) and begin <= last.year and first.year <= finish:
                    result = dict(entry, series=series, pack=pack['id'], sheet=sheet)
                    if isinstance(result.get('checked'), date):
                        result['checked'] = result['checked'].isoformat()
                    entries[series, entry['id']] = result
    return list(entries.values())


def _measurements(lands, selected, first, last, wanted, groups):
    """Keep the original units and sampling period of each local series."""
    for land, (pack, entry) in sorted(lands.items()):
        for sheet in entry.get('measurements', []):
            for series in read(pack_file(pack, sheet))['series']:
                if wanted and wanted.isdisjoint(series['lenses']):
                    continue
                if groups and groups.isdisjoint(series.get('groups', [])):
                    continue
                points = []
                for period, value in sorted(series['values'].items()):
                    begin, end = date_bounds(period)
                    if begin <= last and first <= end:
                        require(type(value) in (int, float) and math.isfinite(value),
                                f"{sheet}: expected a finite number at {period}")
                        points.append(dict(date=period, value=value))
                if points:
                    yield dict(id=f"{land}/{series['id']}", land=land,
                               scope='selected' if land in selected else 'comparison',
                               pack=pack['id'], sheet=sheet, points=points,
                               **{k: series[k] for k in ('title', 'unit', 'where', 'basis', 'holds', 'lenses')})


def _card_rows(bank, cards, first, last, selected, registry, wanted, groups, *, anchor=None, page=False):
    for land, _, _, fields, sheet in cards:
        window = _match_window(fields, first, last)
        if window is None:
            continue
        a, b, label, timing = window
        related = bool(anchor and anchor(fields))
        if anchor and (fields.get('lines') or fields.get('people')) and not related:
            continue
        explicit = set(fields.get('lenses', '').split())
        require(not (explicit - registry.keys()), f"{fields['id']}: unknown lenses {sorted(explicit - registry.keys())}")
        tags = explicit | {key for key, info in registry.items() if fields['theme'].casefold() in info['themes']}
        audience = fields.get('groups', '').split()
        if not related and ((wanted and not tags & wanted) or (groups and not groups.intersection(audience))):
            continue
        eventstart, eventend, _ = _card_dates(fields)
        yield dict(id=f"{land}/{fields['id']}", land=land, scope='selected' if land in selected else 'comparison',
                   where=fields.get('where') or land, kind=fields.get('kind', 'context'),
                   date=label, start=a.isoformat(), end=b.isoformat(),
                   eventstart=eventstart.isoformat(), eventend=eventend.isoformat(),
                   compare=fields.get('compare', '').split(),
                   timing=timing, original=fields.get('original', ''),
                   activefrom=fields.get('activefrom', ''), activeto=fields.get('activeto', ''),
                   activebasis=fields.get('activebasis', ''),
                   lenses=sorted(tags), groups=audience, lines=fields.get('lines', '').split(),
                   people=fields.get('people', '').split(), anchor=related,
                   role=fields.get('role', 'person' if fields.get('people') else 'context'),
                   **{key: fields.get(key, '') for key in ('fact', 'holds', 'basis', 'test', 'alternative', 'show', 'today')},
                   **{key: fields[key] for key in ('turns', 'record', 'source') if page and key in fields},
                   pack=bank[land][0]['id'], sheet=sheet)


def _row_order(row):
    return row['start'], row['end'], row['id']


def _comparison_lands(bank, selected):
    return {other for land in selected for other in bank[land][1].get('context', [])} - selected


@boundary('research')
def timeline(instance, start, end=None, *, lands=(), line=None, person=None, filters=(), groups=()):
    first = date_bounds(start)[0]
    last = date_bounds(end or start)[1]
    require(first <= last, '--from must be on or before --to')
    bank = reference_lands(instance.packs)
    registry = lenses(instance.source_language)
    selected, wanted, requested_groups = set(lands), set(filters), set(groups)
    require(not (wanted - registry.keys()), 'unknown lens: ' + ', '.join(sorted(wanted - registry.keys())))
    require(not (selected - bank.keys()), 'unknown land: ' + ', '.join(sorted(selected - bank.keys())))
    require(selected or line or person, 'select --land, --line or --person')
    rows, skipped_dates, line_people, line_cards = [], 0, set(), None
    if person:
        person, rows, skipped_dates = _person_events(instance, person, first, last)
        _locate_events(rows, bank)
    if line:
        from .timeline_line import line_events
        line_cards = list(reference_cards(bank, timeline=True))
        line_people, rows, skipped_dates = line_events(instance, line, first, last, bank, line_cards)

    def matching_cards(available):
        if line_cards is None:
            yield from reference_cards(available, first.year, last.year, timeline=True)
        else:
            yield from (card for card in line_cards if card[0] in available)

    def is_anchor(fields):
        people = fields.get('people', '').split()
        return bool((line and (line in fields.get('lines', '').split() or line_people.intersection(people))) or
                    (person and person in people))

    if not selected:
        selected.update(row['land'] for row in rows if row['land'])
        for land, _, _, fields, _ in matching_cards(bank):
            if is_anchor(fields) and _match_window(fields, first, last):
                selected.add(land)
    comparison = _comparison_lands(bank, selected)
    missing = sorted(comparison - bank.keys())
    available = {land: bank[land] for land in (selected | comparison) & bank.keys()}
    cards = list(_card_rows(bank, matching_cards(available), first, last, selected, registry, wanted,
                            requested_groups, anchor=is_anchor if line or person else None))
    counts = Counter(tag for card in cards for tag in card['lenses'])
    rows.extend(cards)
    rows.sort(key=_row_order)
    countries = {country for land in selected for country in bank[land][1]['countries']}
    result = dict(start=first.isoformat(), end=last.isoformat(), selected=sorted(selected),
                comparison=sorted(comparison & bank.keys()), missing_lands=missing,
                family_anchor_gap=bool((line or person) and not any(
                    r['scope'] == 'tree' or r.get('anchor') for r in rows)),
                tree_events_without_date=skipped_dates, rows=rows, parallels=list(_parallels(rows, bank)),
                comparisons=list(_comparisons(rows, bank)),
                regional_series=_regional_series(instance.packs, countries, first, last, wanted),
                measurements=list(_measurements(available, selected, first, last, wanted, requested_groups)),
                coverage={key: counts[key] for key in registry},
                coverage_note=labels(instance.source_language)['coverage'])
    if line:
        from .timeline_line import land_groups
        result['lands'] = land_groups(result, instance.source_language)
    return result


def describe(result, language='en'):
    msg = labels(language)
    yield f"{result['start']} … {result['end']}  |  {', '.join(result['selected']) or msg['no_land']}"
    if result['comparison']:
        yield msg['neighbours'] + ' · ' + ', '.join(result['comparison'])
    if result['missing_lands']:
        yield msg['missing'] + ' · ' + ', '.join(result['missing_lands'])
    lands = result.get('lands')
    groups = lands if lands is not None else [{'rows': result['rows'], 'measurements': []}]
    for group in groups:
        if lands is not None:
            yield '\n## ' + group['label']
        yield from _describe_rows(group['rows'], msg)
        yield from _describe_measurements(group['measurements'], msg)
    if not result['rows']:
        yield msg['no_cards']
    if not result['selected']:
        yield msg['add_land']
    if result['family_anchor_gap']:
        yield msg['missing_link']
    if result['tree_events_without_date']:
        yield f"{msg['undated']} · {result['tree_events_without_date']}"
    yield from _describe_context(result, msg)
    if lands is None:
        yield from _describe_measurements(result['measurements'], msg)
    yield from _describe_coverage(result, msg)


def _describe_rows(rows, msg):
    for row in rows:
        yield (f"\n{row['date']}  |  {row['where'] or msg['no_place']}  |  {row['kind']}  "
               f"[{msg[row['scope']]}, {msg[row['timing']]}]")
        yield row['fact']
        if row.get('original'):
            yield msg['original'] + ' · ' + row['original']
        if row.get('names'):
            yield msg['people'] + ' · ' + ', '.join(row['names'])
        if row.get('activebasis'):
            yield f"{msg['applies']} · {row['activefrom']}…{row['activeto']}. {row['activebasis']}"
        yield row['holds']
        yield f"  {row['basis']}" + (f"  ({row['pack']}/{row['sheet']})" if row.get('sheet') else '')
        if row.get('citation'):
            yield '  ' + ' · '.join(row['citation'].values())
        if row.get('alternative'):
            yield msg['alternative'] + ' · ' + row['alternative']
        if row.get('test'):
            yield msg['test'] + ' · ' + row['test']


def _describe_context(result, msg):
    if result['parallels']:
        yield '\n' + msg['parallels']
        for pair in result['parallels']:
            place = msg['same-land' if pair['place'] == 'same-land' else 'comparison']
            yield f"  {pair['anchor']} ↔ {pair['context']}  [{place}, {msg[pair['time']]}]"
    if result['comparisons']:
        yield '\n' + msg['checks']
        for pair in result['comparisons']:
            yield f"  {pair['anchor']} ↔ {pair['context']} · {msg[pair['time']]}"
            if 'basis' in pair:
                yield f"  {pair['date']} · {pair['where']}. {pair['fact']} {pair['holds']} {pair['basis']}"


def _describe_measurements(measurements, msg):
    for series in measurements:
        yield f"\n{series['title']} · {series['where']} · {series['unit']} [{msg[series['scope']]}]"
        yield ' · '.join(f"{p['date']} = {p['value']}" for p in series['points'])
        yield f"{series['holds']} {series['basis']}"


def _describe_coverage(result, msg):
    if result['regional_series']:
        yield '\n' + msg['regional']
        for ref in result['regional_series']:
            yield (f"  {ref['years'][0]}–{ref['years'][1]} · {ref['id']} [{ref.get('status', 'unverified')}] "
                   f"{ref['text']} {ref.get('basis', '')} ({ref['pack']}/{ref['sheet']})")
    yield '\n' + result['coverage_note']
    yield ' · '.join(f'{key} {count}' for key, count in result['coverage'].items())
