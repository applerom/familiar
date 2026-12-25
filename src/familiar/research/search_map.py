# START_MODULE_CONTRACT: MOD-SEARCH-MAP
# PURPOSE: Show, per family line, how much of the open record was read: record series year by year, name bases by form and place, and the empty cells ranked as the plan.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - only a recorded hit or zero opens a base. Refusals and missing outcomes stay distinct [review: engine lead]
# - the map reads existing ledger, series and journal scopes; it writes nothing and adds no step to a collector [review: engine lead]
# - a year read while looking for one name, or only in another's index, never counts as a read year [review: engine lead]
# - where the data cannot tell, the map says unknown, never a guess [review: engine lead]
# - downloading frames cannot establish depth, and a partial reading cannot close a year [test: tests/research/test_coverage_ledger.py::test_search_map_uses_reported_reading_evidence]
# - one reported pass contributes one basis per series, year and section, even when a later row summarizes it [review: engine lead]
# CHANGES_WITH:
# - MOD-RESEARCH-PLAN (open record in the frontier window keeps a line from its ceiling)
# - MOD-SEARCH-LEDGER (coverage.series and coverage.depth on a row)
# - MOD-DESK-SEARCH-MAP (the host's page)
# - MOD-JOINT-QUESTIONS (research next)
# - MOD-NEXT-INDEX (terminal questions)
# :END_MODULE_CONTRACT
"""The search map: what of the open record has been read for a line, and what has not."""
import json
import re

from familiar.instance.gate import boundary

from .coverage_context import contains

# Best reading first. A surname column serves people born with the surname, not brides, mothers or godparents;
# a named reading and someone else's index answer only the question they were made for.
DEPTHS = ('full', 'surname', 'named', 'index')
RANK = {'full': 5, 'surname': 4, 'named': 3, 'index': 2, 'unknown': 1}
READ_STATES = set(RANK)
EMPTY_STATES = ('online', 'login', 'archive', 'missing', 'blocked')
KINDS = (('birth', r'bapt|birth|christ|рожд|крещ|chrzt|urodz|nasc'),
         ('marriage', r'marri|banns|wedd|брак|венч|оглаш|ślub|slub|małż|malz|casam'),
         ('death', r'death|burial|buri|смерт|погреб|умер|zgon|pogrz|óbit|obit'))
LOGIN = {'host-login', 'login', 'paid', 'request'}
# A copy the series itself calls paid or on request is ordered, not opened.
ORDERED = {'paid': 'copy', 'request': 'letter'}
# What a person's own records say of their community: a faith, a rite, a parish or a baptism. A catalogue base
# that declares `communities` holds only those; it fits a line whose people are recorded in one of them.
COMMUNITIES = {
    'jewish': r'jew|jüd|juif|евре|иуде|синагог|кагал|kahal|kahał|żyd|zyd|izraelit|mojżesz|mosaic|старозакон',
    'christian': r'cathol|католи|костел|костёл|kości|kosci|rzymsk|orthodox|правосл|церк|cerk|prawosł|prawosl|'
                 r'uniat|униат|грекокат|greckokat|lutheran|лютер|ewangel|евангел|protestant|parafi|parish|'
                 r'приход|chrzest|chrzt|chrzcz|baptis|крещ|крест',
}


def years_of(value):
    """Years written as 1870, "1870-1879", "1870–1872, 1875", [1870, 1879] (a range) or a list of these."""
    if value is None or isinstance(value, bool):
        return set()
    if isinstance(value, int):
        return {value} if 1000 <= value <= 2100 else set()
    if isinstance(value, list):
        if len(value) == 2 and all(type(v) is int for v in value) and value[0] < value[1]:
            return set(range(value[0], value[1] + 1)) if value[1] - value[0] <= 400 else set()
        return set().union(*(years_of(v) for v in value)) if value else set()
    found = set()
    for first, last in re.findall(r'([12]\d{3})(?:\s*[-–—]\s*([12]\d{3}))?', str(value)):
        a, b = int(first), int(last or first)
        if a <= b <= a + 400:
            found.update(range(a, b + 1))
    return found


def runs(years):
    """Consecutive years as [first, last] pairs."""
    out = []
    for year in sorted(years):
        if out and year == out[-1][1] + 1:
            out[-1][1] = year
        else:
            out.append([year, year])
    return out


def run_label(pair):
    return str(pair[0]) if pair[0] == pair[1] else f'{pair[0]}–{pair[1]}'


def kind_class(kind):
    word = str(kind or '').casefold()
    return next((name for name, pattern in KINDS if re.search(pattern, word)), 'life')


def validate(data):
    """Problems of a series list, as (series id or index, message); an empty list is a valid file."""
    problems = []
    if not isinstance(data, dict) or not isinstance(data.get('series'), list):
        return [('series', 'expected {"series": [ ... ]}; see research form series')]
    seen = set()
    for n, row in enumerate(data['series']):
        where = row.get('id') if isinstance(row, dict) and isinstance(row.get('id'), str) else f'#{n}'
        if not isinstance(row, dict):
            problems.append((where, 'a series is an object'))
            continue
        if not isinstance(row.get('id'), str) or not re.fullmatch(r'[a-z0-9][a-z0-9._-]*', row['id']):
            problems.append((where, 'id: lower-case slug, e.g. ponta-do-moinho-baptisms'))
        elif row['id'] in seen:
            problems.append((where, 'id repeats'))
        seen.add(row.get('id'))
        for key in ('kind', 'place'):
            if not isinstance(row.get(key), str) or not row[key].strip():
                problems.append((where, f'{key}: nonempty text'))
        if not years_of(row.get('years')):
            problems.append((where, 'years: which years exist, e.g. "1850-1900" or [[1850, 1876], 1880]'))
        if 'access' in row and not (isinstance(row['access'], list) and all(isinstance(v, str) for v in row['access'])):
            problems.append((where, 'access: list of access-ledger row ids'))
        if 'missing' in row and not years_of(row['missing']) and row['missing'] not in ([], '', None):
            problems.append((where, 'missing: years absent from the copy'))
        if not isinstance(row.get('lines', []), list) or not all(isinstance(v, str) for v in row.get('lines', [])):
            problems.append((where, 'lines: list of line surnames'))
        online = row.get('online', [])
        if not isinstance(online, list) or not all(isinstance(v, dict) and isinstance(v.get('source'), str)
                                                    for v in online):
            problems.append((where, 'online: list of {source, years?, access?}'))
        else:
            for item in online:
                if item.get('access') not in (None, 'open', 'login', 'paid', 'request', 'host-login'):
                    problems.append((where, f"online {item['source']}: access is open, login, paid or request"))
    gaps = data.get('unknown_by_place', [])
    if not isinstance(gaps, list) or not all(isinstance(g, dict) and all(isinstance(g.get(k), str) and g[k].strip() for k in ('place', 'note'))
                                             and isinstance(g.get('lines', []), list) for g in gaps):
        problems.append(('unknown_by_place', 'list of {place, lines, note}: books whose existence is not established'))
    return problems


def read_series(instance):
    path = instance.path('series')
    if not path.is_file():
        return path, None, []
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
    except (ValueError, OSError) as exc:
        return path, None, [('series', f'unreadable: {exc}')]
    problems = validate(data)
    rows = [row for row in data.get('series', []) if isinstance(row, dict) and isinstance(row.get('id'), str)
            and years_of(row.get('years')) and isinstance(row.get('place'), str)] if isinstance(data, dict) else []
    return path, rows, problems


def row_readings(row):
    """(series id, years, depth, entries) a journal row names; depth is None when the row does not say."""
    coverage = row.get('coverage') if isinstance(row.get('coverage'), dict) else {}
    download = download_only(row, coverage)
    named = coverage.get('series')
    items = named if isinstance(named, list) else [named] if named else []
    out = []
    for item in items:
        if isinstance(item, str):
            item = {'id': item}
        if not isinstance(item, dict) or not isinstance(sid := item.get('id') or item.get('series'), str):
            continue
        depth = None if download else item.get('depth', coverage.get('depth'))
        out.append((sid, years_of(item.get('years', coverage.get('years'))),
                    depth if depth in DEPTHS else None, item.get('entries', coverage.get('entries'))))
    return out


def download_only(row, coverage):
    query = row.get('query')
    # Older machine-written frame rows assigned the requested depth when all requested frames arrived.
    return coverage.get('activity') == 'download' or (
        isinstance(query, dict) and query.get('mode') == 'frame' and bool(row.get('family_basis'))
        and not coverage.get('reading_basis'))


def readings(obs):
    """The same, once per observation: every line and every series asks it again."""
    if 'readings' not in obs:
        obs['readings'] = row_readings(obs['row'])
    return obs['readings']


def series_sources(series, resolver):
    """The ledger ids a row of this series' online copies carries: catalogue ids, or a site as the ledger groups it."""
    from familiar.desk.search_volume import domain, name_key
    ids = set()
    for item in series.get('online', []):
        sid = item['source']
        ids |= {sid, '~' + (domain(sid) or name_key(sid))[:60]}
        if resolver is not None and (resolved := resolver.row_source({'source': sid})):
            ids.add(resolved)
    return ids


def place_names(value):
    """The names a place is written with: "Parish (village, village)" gives each of them."""
    return [n for n in (re.sub(r'\s+', ' ', part).strip().casefold().replace('ё', 'е')
                        for part in re.split(r'[,;()/]+', str(value or ''))) if n]


def place_match(a, b):
    """Two places are one when one of their names is the same word, allowing a case ending; never a substring."""
    for x in place_names(a):
        for y in place_names(b):
            short, long = sorted((x, y), key=len)
            if x == y or (len(short) >= 5 and long.startswith(short) and len(long) - len(short) <= 2
                          and ' ' not in long[len(short):]):
                return True
    return False


def ledger_scopes(series, ledger, language):
    """Years declared for this parish and exactly one kind of act."""
    from .access_ledger import say
    kind = kind_class(series['kind'])
    parish = place_names(series['place'])[:1]
    if kind == 'life' or not parish:
        return
    for place in ledger:
        if not any(place_match(parish[0], name) for name in place_names(place['place'])[:1]):
            continue
        for row in place['books']:
            title = say(row.get('title'), language)
            kinds = {key for key, pattern in KINDS if re.search(pattern, title.casefold())}
            if row['kind'] == 'parish' and not row.get('doubtful') and kinds == {kind}:
                yield row, years_of(row.get('years'))


# How a year that is not online is reached, the easiest first. `part`: it opens from home, but not whole.
REACH = ('part', 'copy', 'letter', 'room', 'unknown')
WAY = {'home': 'part', 'read': 'part', 'copy': 'copy', 'letter': 'letter', 'room': 'room', 'known': 'unknown', 'unknown': 'unknown'}


def cited_rows(series, ledger):
    """The access-ledger rows a series stands on: named in `access`, by id in its note, or else by one call number."""
    named = series.get('access')
    wanted = {*(named if isinstance(named, list) else []), *re.findall(r'\b[a-z]\d+\b', str(series.get('note') or ''))}
    rows = [row for place in ledger for row in place['books']]
    if cited := [row for row in rows if row.get('id') in wanted]:
        return cited
    from .access_ledger import say

    def numbers(text):
        return set(re.findall(r'\d+/\d+/\d+', text))
    held = numbers(str(series.get('holder') or ''))
    return [row for row in rows if held & numbers(say(row.get('reference')))]


def ways(series, grid, ledger, online=()):
    """Year → {way, row, holder} for the years that are not online: what the ledger knows of reaching them."""
    out, rows = {}, [(row, years_of(row.get('years'))) for row in cited_rows(series, ledger) if row['state'] in WAY]
    for item in series.get('online', []):
        if item.get('access') in ORDERED:
            for year in years_of(item.get('years') or series['years']):
                out[year] = {'way': ORDERED[item['access']], 'holder': item['source']}
    for year, state in grid.items():
        if state == 'full' or year in online:
            out.pop(year, None)
            continue
        # A row that names this year speaks before a row without years.
        near = [r for r, years in rows if year in years] or [r for r, years in rows if not years]
        if near:
            row = min(near, key=lambda r: REACH.index(WAY[r['state']]))
            if year not in out or REACH.index(WAY[row['state']]) < REACH.index(out[year]['way']):
                out[year] = {'way': WAY[row['state']], 'row': row['id'], 'holder': row.get('holder')}
    return out


def unknown_books(instance):
    """Places whose books nobody has established: [{place, lines, note}], kept beside the series."""
    path = instance.path('series')
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
    except (ValueError, OSError):
        return []
    rows = data.get('unknown_by_place') if isinstance(data, dict) else None
    return [r for r in rows if isinstance(r, dict) and isinstance(r.get('place'), str) and isinstance(r.get('note'), str)
            ] if isinstance(rows, list) else []


def film_numbers(value):
    """Full film numbers, including a short end as in 1234567–569."""
    for first, short in re.findall(r'\b(\d{7,10})(?:\s*[-–—]\s*(\d{1,10}))?', str(value)):
        yield int(first)
        if short:
            end = int(first[:-len(short)] + short)
            if 0 < end - int(first) <= 20:
                yield from range(int(first) + 1, end + 1)


def year_grid(series, observations, resolver, ledger=(), language=''):
    """Year → best reading, with the rows that support it."""
    exists = years_of(series['years'])
    missing = years_of(series.get('missing')) & exists
    online = {}
    for item in series.get('online', []):
        years = years_of(item.get('years')) & exists if item.get('years') else set(exists)
        access = item.get('access')
        if access in ORDERED:
            continue
        if access is None and resolver is not None:
            access = resolver.catalog.sources.get(resolver.row_source({'source': item['source']}) or '', {}).get('access')
        for year in years - missing:
            if online.get(year, ('', 'login'))[1] != 'open':
                online[year] = (item['source'], 'login' if access in LOGIN else 'open')
    sources = series_sources(series, resolver)
    best, basis, blocked, passes = {}, {}, set(), {}
    from .access_ledger import fully_read, say
    film_years = {}
    for row, years in ledger_scopes(series, ledger, language):
        for film in film_numbers(say(row.get('reference'), language)):
            film_years.setdefault(film, set()).update(years)
        unit = say(row.get('unit'), language).casefold()
        # An act count may cover one page. A partial count across years
        # cannot identify which years were read.
        if (not fully_read(row) or row.get('read') != len(years)
                or not re.fullmatch(r'years?|лет|год[аов]*|lat|years? by surname|лет по фамилии|lat według nazwiska', unit)):
            continue
        depth = 'surname' if re.search(r'surname|фамили|nazwisk', unit) else 'full'
        for year in years & (exists - missing):
            if RANK[depth] > RANK.get(best.get(year), 0):
                best[year] = depth
            basis.setdefault(year, []).append({'id': row['id'], 'depth': depth, 'at': row.get('at')})
    for obs in observations:
        row = obs['row']
        named = [r for r in readings(obs) if r[0] == series['id']]
        if not named and obs['source'] in sources and not readings(obs):
            # A row that does not name its series still touched this place in this source: depth unknown.
            query = row.get('query') if isinstance(row.get('query'), dict) else {}
            places = [v for k, v in query.items() if isinstance(v, str) and re.search(r'place|parish|village|town|loc', k)]
            coverage = row.get('coverage') or {}
            years = years_of(coverage.get('years'))
            kind = kind_class(query.get('section'))
            same_kind = kind != 'life' and kind == kind_class(series['kind'])
            films = set(film_numbers(query.get('dgs'))) | set(film_numbers(query.get('film')))
            film_scope = set().union(*(film_years.get(film, ()) for film in films)) if same_kind else set()
            if any(place_match(p, series['place']) for p in places) or film_scope:
                depth = None
                if (same_kind and not download_only(row, coverage) and type(coverage.get('read')) is int
                        and coverage['read'] > 0 and coverage.get('forms')):
                    depth = 'surname' if coverage.get('complete') is True else 'named'
                if film_scope and not places:
                    years &= film_scope
                named = [(series['id'], years, depth, coverage.get('read'))]
        for _, years, depth, entries in named:
            years = years & exists
            if obs['kind'] == 'gap':
                blocked |= years
                continue
            scope = row.get('coverage') or {}
            state = 'named' if scope.get('partial') is True and depth in {'full', 'surname'} else depth or 'unknown'
            query = row.get('query') if isinstance(row.get('query'), dict) else {}
            report = scope.get('reading_basis') or query.get('report')
            section = scope.get('section') or query.get('section')
            pass_key = (obs['source'], report, section if isinstance(section, str) else None)
            if not isinstance(report, str) or not report:
                pass_key = row['id'] if isinstance(row.get('id'), str) else id(row)
            direct = query.get('mode') == 'book-reading' or type(scope.get('read')) is int and scope['read'] > 0
            priority = direct, RANK[state]
            for year in years:
                if download_only(row, scope):
                    best.setdefault(year, 'unknown')
                    continue
                key = year, pass_key
                if key not in passes or priority > passes[key][0]:
                    passes[key] = (priority, state, {'id': row.get('id'), 'depth': depth or 'unknown',
                        'entries': entries, 'at': str(row.get('at') or '')[:10],
                        **{field: scope[field] for field in ('partial', 'section', 'frames', 'reading_basis') if field in scope}})
    for (year, _), (_, state, evidence) in passes.items():
        if RANK[state] > RANK.get(best.get(year), 0):
            best[year] = state
        basis.setdefault(year, []).append(evidence)
    grid = {}
    for year in sorted(exists):
        if year in best:
            grid[year] = best[year]
        elif year in blocked:
            grid[year] = 'blocked'
        elif year in missing:
            grid[year] = 'missing'
        elif year in online:
            grid[year] = online[year][1] if online[year][1] == 'login' else 'online'
        else:
            grid[year] = 'archive'
    return grid, basis, online


def line_questions(data, line, people):
    """Open questions of the line: named for it, or about one of its people."""
    from .coverage import OPEN_EXCLUSIONS
    from .research_plan import matches_line
    aliases = data['tree'].aliases
    return [q for q in data['versions'].values() if q.get('status', q.get('state')) not in OPEN_EXCLUSIONS and (
        matches_line(line, people, data, q) or any(aliases.get(p, p) in people for p in q.get('people', [])))]


# How much a year can move the line's open question: the frontier person's own years first, then the people
# of the open versions about him, then anyone else an open question of the line names.
FRONTIER, ABOUT_FRONTIER, OTHER_QUESTION = 1.0, 0.6, 0.3


def line_windows(data, line, people):
    """Birth windows, weighted: the frontier person, the people of open questions about him, other question people."""
    from .coverage_context import planning_windows
    graph = data['tree'].graph['people']
    aliases = data['tree'].aliases
    frontier = line.chain[-1]
    weights = {frontier: FRONTIER}
    for question in line_questions(data, line, people):
        named = [aliases.get(p, p) for p in question.get('people', [])]
        weight = ABOUT_FRONTIER if frontier in named else OTHER_QUESTION
        for pid in named:
            weights[pid] = max(weights.get(pid, 0), weight)
    windows = []
    for pid, weight in sorted(weights.items()):
        if pid in data.get('living', ()) or pid not in graph:
            continue
        person = graph[pid]
        (lo, hi), _ = planning_windows(person | {'events': person.get('events', []) + data['planning_events'].get(pid, [])})
        if lo is not None:
            windows.append({'person': pid, 'born': [lo, hi], 'weight': weight})
    return windows


def spans(kind, windows):
    """Years in which a record of this kind can name the window's people: birth, marriage, death or life."""
    out = []
    for window in windows:
        lo, hi = window['born']
        out.append({'birth': (lo - 2, hi + 2), 'marriage': (lo + 15, hi + 45), 'death': (lo, hi + 90)}.get(kind, (lo, hi + 60)))
    return out


def in_window(year, kind, windows):
    return any(a <= year <= b for a, b in spans(kind, windows))


def window_weight(year, kind, windows):
    """The weight of the most telling window this year of this kind of record falls in; 0 outside all."""
    return max((w.get('weight', FRONTIER) for w, (a, b) in zip(windows, spans(kind, windows)) if a <= year <= b), default=0)


CORE = 12  # years either side of the most telling birth: his own baptism, his parents' marriage, his siblings


def nearness(year, windows):
    """Distance to the middle of the most telling person's birth window, whatever the kind of record."""
    top = max((w.get('weight', FRONTIER) for w in windows), default=0)
    return min((abs(year - sum(w['born']) / 2) for w in windows if w.get('weight', FRONTIER) == top), default=0)


def leading_places(data, line, people):
    from .coverage import CLOSED_OPTIONS
    places = []
    for question in line_questions(data, line, people):
        options = [o for o in question.get('versions') or [] if isinstance(o, dict)
                   and o.get('status', o.get('state')) not in CLOSED_OPTIONS | {'disproved'}]
        chosen = (question.get('story_choice') or {}).get('version')
        lead = next((o for o in options if o.get('id') == chosen), None) or max(
            options, key=lambda o: o.get('weight') if type(o.get('weight')) in (int, float) else 0, default=None)
        if lead and isinstance(lead.get('place'), str):
            places.append(lead['place'])
    return places


def series_for_line(series, line, data, places):
    from .coverage import surname_keys
    if series.get('lines'):
        return any(surname_keys(name, data['language']) & line.forms for name in series['lines'])
    return any(place_match(series['place'], place) for place in places)


def empty_cells(series, grid, online, windows, leading, reached=None):
    kind = kind_class(series['kind'])
    lead = any(place_match(series['place'], place) for place in leading)
    cells = []
    for year, state in grid.items():
        if state in {'full', 'surname'} and not (state == 'surname' and kind == 'marriage'):
            continue
        weight = window_weight(year, kind, windows)
        near = nearness(year, windows)
        value = round(weight * (1.5 if weight and near <= CORE else 1) + .25 * lead, 2)
        cost = {'online': 0, 'login': 1, 'unknown': 0, 'index': 0, 'named': 0, 'surname': 0,
                'blocked': 1, 'archive': 2, 'missing': 2}[state]
        if state in {'unknown', 'index', 'named', 'surname'}:
            cost = 0 if year in online and online[year][1] == 'open' else 1 if year in online else 2
        gap = {'online': 3, 'login': 3, 'archive': 3, 'missing': 3, 'blocked': 3, 'unknown': 2, 'index': 2,
               'named': 2, 'surname': 1}[state]
        cells.append({'series': series['id'], 'year': year, 'state': state, 'value': value, 'cost': cost, 'gap': gap,
                      'in_window': weight >= ABOUT_FRONTIER,
                      'near': near,
                      'where': online[year][0] if year in online else series.get('holder'),
                      **{k: v for k, v in (reached or {}).get(year, {}).items() if k != 'holder' and cost == 2}})
    return cells


def ranked(cells, limit=10):
    """Runs of neighbouring empty years of one series and state, by value, then cost, then how unread."""
    groups = {}
    for cell in sorted(cells, key=lambda c: (c['series'], c['state'], c['value'], c['cost'], c['year'])):
        key = (cell['series'], cell['state'], cell['value'], cell['cost'], cell.get('way'), cell.get('row'))
        bucket = groups.setdefault(key, [])
        if bucket and cell['year'] == bucket[-1]['years'][1] + 1:
            bucket[-1]['years'][1] = cell['year']
            bucket[-1]['near'] = min(bucket[-1]['near'], cell['near'])
        else:
            bucket.append({'series': cell['series'], 'state': cell['state'], 'value': cell['value'],
                           'in_window': cell['in_window'],
                           'cost': cell['cost'], 'gap': cell['gap'], 'where': cell['where'], 'near': cell['near'],
                           'years': [cell['year'], cell['year']], **{k: cell[k] for k in ('way', 'row') if k in cell}})
    flat = [run for bucket in groups.values() for run in bucket]
    flat.sort(key=lambda r: (-r['value'], r['cost'], REACH.index(r.get('way', 'unknown')) if r['cost'] == 2 else 0, r['near'], -r['gap'], -(r['years'][1] - r['years'][0]), r['years'][0]))
    return flat[:limit] if limit else flat


def line_communities(data, members):
    """Communities the line's people are recorded in, from their own records' words; empty when none says."""
    from .coverage_context import person_text
    graph = data['tree'].graph['people']
    found = set()
    for pid in members:
        person = graph.get(pid)
        if not person:
            continue
        words = ' '.join(str(person.get(k) or '') for k in ('religion', 'faith', 'rite', 'confession'))
        raw = (person_text(person | {'events': person.get('events', []) + data['planning_events'].get(pid, [])})
               + ' ' + words).casefold()
        found |= {name for name, pattern in COMMUNITIES.items() if re.search(pattern, raw)}
    return found


def name_bases(data, line, observations, people_places, communities=frozenset()):
    """Catalogue name bases that fit the line's places, period and community, opened or not, with forms and rows.

    A base that holds one community's records fits only a line recorded in it; where nobody's community is
    recorded, its fit is unknown (None), never a hole."""
    from .coverage import applicability, planning_context
    from .research_plan import recorded_places
    from .search_cells import SOUND, asked, asking, fitting_forms, form_states, line_forms
    from .search_plays import query_places
    from .search_variants import norm
    catalogue = data['resolver'].catalog.sources
    graph = data['tree'].graph['people']
    departed = [pid for pid in line.chain if pid not in data.get('living', ())]
    dead = [pid for pid in departed if recorded_places(graph[pid])]
    # Without a recorded place the period and the community still tell which bases can hold the line.
    dead = dead or [pid for pid in departed if (data['contexts'].get(pid) or planning_context(data, pid))[0][0][0] is not None]
    forms = line_forms(data, line)
    folded = [norm(f) for f in forms]
    linked, named = {id(obs['row']) for obs in observations}, asking(data, folded)
    by_source, rows = {}, {}
    for ask in asked(data):
        # A question belongs to the line through its people or through the surname it asked.
        if id(ask) not in named and id(ask['obs']['row']) not in linked:
            continue
        obs, row = ask['obs'], ask['obs']['row']
        sid = ask['source']
        by_source.setdefault(sid, []).append(ask)
        entry = rows.setdefault(sid, {'rows': 0, 'read': 0, 'hits': 0, 'unknown_counts': 0, 'gaps': 0,
                                      'forms': set(), 'places': set(), 'last': ''})
        coverage = row.get('coverage') if isinstance(row.get('coverage'), dict) else {}
        entry['rows'] += 1
        entry['gaps'] += obs['kind'] == 'gap'
        if obs['kind'] not in SOUND:
            reason = 'refused' if obs['kind'] == 'gap' else 'unrecorded' if obs['kind'] == 'unrecorded' else 'dubious'
            entry[reason] = max(entry.get(reason, ''), ask['at'])
        else:
            entry['opened'] = True
        read, hits = coverage.get('read'), row.get('hits')
        if obs['kind'] in SOUND and type(read) in (int, float) and type(hits) in (int, float):
            entry['read'] += read
            entry['hits'] += hits
        else:
            entry['unknown_counts'] += obs['kind'] != 'gap'
        if obs['kind'] in SOUND:
            words = coverage.get('forms')
            entry['forms'].update(f.strip() for f in (words if isinstance(words, list) else [words]) if isinstance(f, str) and f.strip())
            entry['places'].update(query_places(row))
        entry['last'] = max(entry['last'], ask['at'])

    def spelled(sid):
        known = fitting_forms(data, sid, forms)
        states = form_states(by_source.get(sid, ()), known)
        return {'forms_known': known, 'form_states': states,
                'forms_missing': [f for f in known if states[f]['state'] not in ('found', 'zero')],
                'forms_read': [f for f in known if states[f]['state'] in ('found', 'zero')],
                'again': [c for f in known for c in states[f]['again']]}
    out = []
    for sid, source in catalogue.items():
        if source.get('kind') in {'archive', 'finding-aid', 'registry'}:
            continue
        fits = any(not applicability(data, pid, sid, data['contexts'].get(pid)) for pid in dead) if dead else None
        held = set(source.get('communities') or ())
        doubt = bool(dead and fits is not False and held and not communities)
        if held and fits is not False:
            fits = None if doubt else fits if held & communities else False
        if sid not in rows and (source.get('kind') != 'index' or not (fits or doubt)):
            continue
        out.append({'source': sid, 'title': source.get('title') or sid, 'fits': fits, 'access': source.get('access'),
                    'catalogued': True, 'communities': sorted(held), 'community_unknown': doubt})
    for sid in rows:
        if sid in catalogue:
            continue
        out.append({'source': sid, 'title': data['titles'].get(sid, sid.lstrip('~')), 'fits': None, 'access': None})
    for item in out:
        sid = item['source']
        tried = rows.get(sid, {})
        item.update(spelled(sid), opened=bool(tried.get('opened')))
        if tried:
            item.update({k: v for k, v in tried.items() if k not in ('places', 'forms')},
                        words_read=len(tried['forms']), places=sorted(tried['places']),
                        places_missing=[p for p in people_places if not any(place_match(p, q) for q in tried['places'])])
    out.sort(key=lambda b: (b['fits'] is not True, b['opened'], -b.get('rows', 0), b['title']))
    return out, len(dead), [pid for pid in departed if not recorded_places(graph[pid])]


def map_line(data, group, series_rows, *, ledger=None):
    """One section for every chain of one surname: their people, searches and series together."""
    from .research_plan import line_observations, recorded_places, variants_for_place
    from .access_ledger import line_places
    from .coverage import line_members
    from .search_ledger import row_digest
    group = group if isinstance(group, list) else [group]  # the plan maps one chain
    line = group[0]
    if len(group) > 1:
        chain = list(dict.fromkeys(pid for one in group for pid in one.chain))
        line = line._replace(chain=chain, forms=set().union(*(one.forms for one in group)),
                             main_order=min(one.main_order for one in group),
                             secondary=all(one.secondary for one in group),
                             focus_order=min(one.focus_order for one in group))
    members = set().union(*(line_members(data, one.chain) for one in group))
    graph = data['tree'].graph['people']
    places = list(dict.fromkeys(p for pid in line.chain for p in recorded_places(graph[pid])))
    entries = data['place_entries']
    names = {form for entry in entries for form in entry['names']}
    leading = list(dict.fromkeys(p for one in group for p in leading_places(data, one, members)))
    if ledger is None:
        ledger = line_places(data, data['access'], line, members)
    known_places = places + leading + [p['place'] for p in ledger]
    for entry in variants_for_place(known_places, entries):
        known_places.extend(f['text'] for f in entry['forms'])
    observations, seen, unplayed = [], set(), set()
    for one in group:
        groups, unknown, _ = line_observations(data, one, members, names, set())
        unplayed.update(unknown)
        for obs in (obs for rows in groups.values() for obs in rows):
            if id(obs['row']) not in seen:
                seen.add(id(obs['row']))
                observations.append(obs)
    observations += [obs for obs in data['observations'] if id(obs['row']) not in seen
                     and (obs['row'].get('id_as_written') or obs['row'].get('id') or row_digest(obs['row'])) in unplayed]
    # Rows that name a series belong to the line of that series, whatever their people say.
    mine = [s for s in series_rows or [] if series_for_line(s, line, data, known_places)]
    ids = {s['id'] for s in mine}
    seen = {id(obs['row']) for obs in observations}
    observations += [obs for obs in data['observations'] if id(obs['row']) not in seen
                     and any(r[0] in ids for r in readings(obs))]
    windows = {}
    for one in group:
        for window in line_windows(data, one, members):
            if window['weight'] > windows.get(window['person'], {}).get('weight', 0):
                windows[window['person']] = window
    windows = list(windows.values())
    view_series, cells = [], []
    for series in mine:
        grid, basis, online = year_grid(series, observations, data['resolver'], ledger, data['language'])
        reached = ways(series, grid, data['access'], online)
        counts = {}
        for state in grid.values():
            counts[state] = counts.get(state, 0) + 1
        kind = kind_class(series['kind'])
        view_series.append({'id': series['id'], 'kind': series['kind'], 'place': series['place'],
                            'title': series.get('title'), 'holder': series.get('holder'),
                            'online': [item['source'] for item in series.get('online', [])],
                            'years': {str(y): s for y, s in grid.items()}, 'counts': counts,
                            'window': sorted(y for y in grid if window_weight(y, kind, windows) >= ABOUT_FRONTIER),
                            'read_by': {str(y): rows for y, rows in basis.items()}, 'note': series.get('note'),
                            'ways': {str(y): way for y, way in reached.items()}})
        cells += empty_cells(series, grid, online, windows, leading, reached)
    communities = line_communities(data, members)
    bases, fit_people, placeless = name_bases(data, line, observations, places, communities)
    # Online with the host's login is online: FamilySearch years count.
    window_open = [c for c in cells if c['in_window'] and c['cost'] <= 1
                   and c['state'] in {'online', 'login', 'unknown', 'index', 'named'}]
    questions = {q.get('id') or n for one in group for n, q in enumerate(line_questions(data, one, members))}
    return {'surname': line.surname, 'start': line.chain[0], 'frontier': group[0].chain[-1],
            'who': next((data['tree'].people[pid]['name'] for pid in line.chain if pid not in data.get('living', ())
                         and data['tree'].people[pid]['name'] != pid), ''),
            'chains': len(group), 'main': not line.secondary, 'order': (line.focus_order, line.main_order),
            'questions': len(questions), 'last': max((str(o['row'].get('at') or '')[:10] for o in observations), default=''),
            'access': ledger,
            'communities': sorted(communities), 'windows': windows,
            'leading_places': leading, 'series': view_series,
            'unknown_books': [g for g in unknown_books(data['instance']) if series_for_line(g, line, data, known_places)], 'bases': bases, 'fit_people': fit_people,
            'departed': [{'id': pid} for pid in line.chain if pid not in data.get('living', ())],
            'placeless': [{'id': pid, 'name': data['tree'].people[pid]['name']} for pid in placeless],
            'open_online_in_window': len(window_open), 'next_online': ranked(window_open, 3), 'next': ranked(cells),
            'totals': {state: sum(s['counts'].get(state, 0) for s in view_series)
                       for state in (*RANK, *EMPTY_STATES)}}


def line_groups(lines):
    """Chains of one surname are one line of the family; a chain without a surname stays alone."""
    groups = {}
    for line in lines:
        groups.setdefault(line.surname.casefold() or id(line), []).append(line)
    return list(groups.values())


def working_first(lines):
    """The lines the family works on now open the map: its main lines, then open questions, then recent searches."""
    return sorted(lines, key=lambda l: (not l['main'], not l['questions'], l['order'],
                                        not l['last'], [-ord(c) for c in l['last']], not l['surname']))


def prepare(instance, data=None):
    from .coverage import planning_coverage
    from .research_plan import place_entries
    from .search_plays import links_to_living
    if data is None:
        data = planning_coverage(instance).copy()
        data['living'], data['linked'] = links_to_living(data['tree'].graph)
    data['instance'] = instance
    if 'place_entries' not in data:
        data['place_entries'] = place_entries(instance)
    if 'access' not in data:
        from .access_ledger import read
        data['access'] = read(instance)[1]
    return data


def masked(instance, text):
    """The text without names of people still protected; a terminal report remembers their patterns with the tree."""
    from familiar.instance.diagnostics import journal_memory
    from familiar.instance.subjects import _any_name, _protected_patterns
    memory = journal_memory(instance)
    patterns = memory.get('protected') if memory is not None else None
    if patterns is None:
        patterns = [[pattern, first] for pattern, first, _ in _protected_patterns(instance)]
        if memory is not None:
            memory['protected'] = patterns
    folded = text.casefold()  # a pattern whose first word is not in the text cannot match it
    return _any_name({pattern for pattern, first in patterns if first in folded}).sub('…', text)


@boundary('diagnostic')
def search_map(instance, *, line=None):
    view = build(instance, line=line)
    return view, masked(instance, markdown_map(view, 'ru' if instance.source_language == 'ru' else 'en'))


def build(instance, *, line=None, data=None):
    """The map view itself; the desk page and the plan read it inside their own gate."""
    from .coverage import selected_lines
    path, series_rows, problems = read_series(instance)
    data = data or prepare(instance)
    lines = working_first([map_line(data, group, series_rows) for group in line_groups(selected_lines(data, line))])
    view = {'schema': 1, 'series_file': path.relative_to(instance.root).as_posix() if path.is_relative_to(instance.root) else str(path),
            'series_list': series_rows is not None, 'access': data['access'], 'problems': [{'series': w, 'message': m} for w, m in problems],
            'lines': lines}
    return view


@boundary('diagnostic')
def next_steps(instance, *, line=None, limit=5, voided=False):
    """What to ask next: questions about the people at the open joint of one line, or of every main line."""
    from .coverage import selected_lines
    from .joint_questions import markdown, questions
    from .search_cells import again
    from familiar.instance.diagnostics import journal_memory
    from . import next_index
    memory = journal_memory(instance)
    lang = 'ru' if instance.source_language == 'ru' else 'en'
    data = next_index.prepare(instance, memory) if memory is not None else prepare(instance)
    if voided:
        cells = again(data)
        text = '\n'.join('\t'.join((c['source'], c['forms'], c['with'], c['at'], c['why'])) for c in cells)
        return cells, masked(instance, text)
    result, blocks = [], []
    for group in line_groups(selected_lines(data, line)):
        one = group[0]
        if not line and (all(g.secondary for g in group) or not one.surname):
            continue
        cells = questions(data, group)
        if not line and not cells:
            continue
        result.append({'line': one.surname, 'start': one.chain[0], 'questions': cells})
        blocks.append(markdown(one.surname or one.chain[0], cells, limit, lang))
    return result, masked(instance, '\n'.join(blocks))


def base_groups(line):
    """The field of a line: bases that fit (holes first, then the least read); the rest sits behind a tap."""
    known = bool(line['fit_people'])
    field = [b for b in line['bases'] if b['fits'] is True or (not known and b.get('catalogued') and not b.get('communities'))]
    rest = [b for b in line['bases'] if b not in field]

    def share(b):
        return len(b.get('forms_read', [])) / len(b['forms_known']) if b['forms_known'] else 1
    field.sort(key=lambda b: (b['opened'], share(b) if b['opened'] else 0, -b.get('rows', 0), b['title']))
    return field, rest


def line_name(line, w):
    return line['surname'] or w['no_surname'] + (f": {line['who']}" if line.get('who') else '')


def line_counts(line):
    read = sum(line['totals'].get(s, 0) for s in ('full', 'surname'))
    years = sum(sum(s['counts'].values()) for s in line['series'])
    return {'opened': sum(b['opened'] for b in line['bases']), 'read': read, 'years': years}


def working(line):
    """A line the family works on now: a main line with a surname, or one with open questions."""
    return line['main'] and bool(line['surname'] or line['questions'])


WORDS = {
    'en': {'title': 'Search map', 'no_list': 'No series list yet ({file}): which books exist is unknown; list them with `research form series`.',
           'series': 'Record series', 'bases': 'Name bases', 'next': 'Where to read next', 'none': 'nothing',
           'states': {'full': 'read in full', 'surname': 'surname column', 'named': 'named entries', 'index': 'index only',
                      'unknown': 'depth unknown', 'online': 'online, unread', 'login': 'online with login, unread',
                      'archive': 'archive only', 'missing': 'missing from the copy', 'blocked': 'did not open'},
           'window': 'window', 'opened': 'opened', 'never': 'fits, never opened', 'rows': 'returned {hits} · read {read}',
           'forms': 'forms', 'missing_forms': 'not read', 'open_online': 'Open online years in the window, unread: {n}',
           'fit_unknown': 'Which bases fit is unknown: no place and no years are recorded for {who}.',
           'by_time': 'No place is recorded for {who}; the bases are chosen by period alone.', 'again': 'ask again',
           'field': 'fit and opened {opened} of {fit}', 'holes': 'never opened', 'refused': 'asked, did not answer',
           'unrecorded': 'outcome not recorded', 'dubious': 'query needs review', 'partial': 'not every form',
           'rest': 'also opened, outside the catalogue or not for this line: {n}',
           'community': 'only if the line was {c}: {names}', 'no_surname': 'Line without a surname',
           'others': 'Other lines', 'questions': 'open questions', 'last': 'last search',
           'one_row': 'bases opened {opened} · years read {read} of {years}',
           'cost': {0: 'online now', 1: 'needs the host login', 2: 'how to reach it is not recorded'},
           'ways': {'part': 'opens from home, not whole', 'copy': 'a paid copy is ordered from home', 'letter': 'by letter or on request',
                    'room': 'only in a reading room', 'unknown': 'how to reach it is not established'},
           'unknown_books': 'Books not established'},
    'ru': {'title': 'Карта поиска', 'no_list': 'Списка рядов книг ещё нет ({file}): что существует — неизвестно; составить: `research form series`.',
           'series': 'Ряды книг', 'bases': 'Базы имён', 'next': 'Что читать дальше', 'none': 'ничего',
           'states': {'full': 'целиком', 'surname': 'графа фамилий', 'named': 'по именам', 'index': 'только индекс',
                      'unknown': 'глубина неизвестна', 'online': 'онлайн, не читано', 'login': 'онлайн со входом, не читано',
                      'archive': 'только в архиве', 'missing': 'нет в копии', 'blocked': 'не открылось'},
           'window': 'окно', 'opened': 'открыта', 'never': 'подходит, не открывали', 'rows': 'выдано {hits} · прочитано {read}',
           'forms': 'формы', 'missing_forms': 'не читали', 'open_online': 'Открытых онлайн-лет в окне не прочитано: {n}',
           'fit_unknown': 'Какие базы подходят, неизвестно: ни места, ни лет не записано у {who}.',
           'by_time': 'Место не записано: {who}. Базы подобраны только по времени.', 'again': 'спросить заново',
           'field': 'подходят и открыты {opened} из {fit}', 'holes': 'не открывали', 'refused': 'спрашивали, сайт не ответил',
           'unrecorded': 'итог не записан', 'dubious': 'запрос требует проверки', 'partial': 'не все формы',
           'rest': 'ещё открывали, вне каталога или не для этой линии: {n}',
           'community': 'только если линия — {c}: {names}', 'no_surname': 'Линия без фамилии',
           'others': 'Другие линии', 'questions': 'открытых вопросов', 'last': 'последний поиск',
           'one_row': 'баз открыто {opened} · лет прочитано {read} из {years}',
           'cost': {0: 'онлайн сейчас', 1: 'нужен вход хозяина', 2: 'как добраться, не записано'},
           'ways': {'part': 'дома открывается, но не целиком', 'copy': 'платную копию заказывают из дома', 'letter': 'письмом или по запросу',
                    'room': 'только в читальном зале', 'unknown': 'как добраться, не установлено'},
           'unknown_books': 'Каких книг не установили'},
}
COMMUNITY_WORDS = {'en': {'jewish': 'Jewish', 'christian': 'Christian'},
                   'ru': {'jewish': 'еврейская', 'christian': 'христианская'}}


def cell_words(run, series, w, books=None, lang='', rows=None):
    title = series.get('title') or f"{series['kind']} · {series['place']}"
    if run.get('way'):
        from .access_ledger import state_words
        row = (rows or {}).get(run.get('row'))
        told = state_words(row, books, lang) if row else ''
        how = [(told if len(told) <= 240 else told[:240].rstrip() + '…') + f" [{row['id']}]"] if row else [str(run.get('where') or '')]
        if not row or run['way'] == 'part':
            how.insert(0, w['ways'][run['way']])
        if run['state'] != 'archive':  # read by an index or by names, or absent from the copy: say so before the way
            how.insert(0, w['states'][run['state']])
        return f"{title} {run_label(run['years'])}: {' · '.join(filter(None, how))}"
    return f"{title} {run_label(run['years'])}: {w['states'][run['state']]} · {w['cost'][run['cost']]}" + (
        f" ({run['where']})" if run.get('where') else '')


def strip_text(grid, reached=None):
    """One row per series: the first decade, then ten marks a decade, decades apart."""
    by_way = {'part': 'p', 'copy': 'c', 'letter': 'l', 'room': 'r'}
    marks = {'full': '█', 'surname': '▓', 'named': '▒', 'index': '░', 'unknown': '?', 'online': '·', 'login': ':',
             'archive': 'a', 'missing': 'x', 'blocked': '!'}
    decades = sorted({int(y) // 10 * 10 for y in grid})

    def mark(year):
        way = (reached or {}).get(year, {}).get('way')
        return by_way.get(way, 'a') if grid[year] == 'archive' else marks[grid[year]]
    return f'{decades[0]} ' + ' '.join(''.join(mark(str(y)) if str(y) in grid else ' ' for y in range(d, d + 10))
                                      for d in range(decades[0], decades[-1] + 10, 10)) if decades else ''


def markdown_map(view, lang):
    from familiar.desk.model import bundled_words
    w, books = WORDS[lang], bundled_words(lang)['search_map']['books']
    rows = {row['id']: row for place in view['access'] for row in place['books'] if row.get('id')}
    out = [f"# {w['title']}", '']
    if not view['series_list']:
        out += [w['no_list'].format(file=view['series_file']), '']
    for problem in view['problems']:
        out.append(f"- {problem['series']}: {problem['message']}")
    shown = [line for line in view['lines'] if line['series'] or line['bases']]
    main = [line for line in shown if working(line)] or shown[:1]
    for line in main:
        facts = [f"{w['questions']} {line['questions']}" if line['questions'] else '',
                 f"{w['last']} {line['last']}" if line['last'] else '']
        out += [f"## {line_name(line, w)}" + ''.join(f' · {f}' for f in facts if f), '']
        if line['series']:
            out += [f"### {w['series']}", '', '```']
            for series in line['series']:
                read = sum(series['counts'].get(k, 0) for k in ('full', 'surname'))
                out += [f"{series.get('title') or series['kind'] + ' · ' + series['place']} · {read}/{sum(series['counts'].values())}",
                        strip_text(series['years'], series['ways'])]
            out.append('```')
            out += [' · '.join(f'{m} {w["states"][k]}' for k, m in (
                ('full', '█'), ('surname', '▓'), ('named', '▒'), ('index', '░'), ('unknown', '?'), ('online', '·'),
                ('login', ':'), ('archive', 'a'), ('missing', 'x'), ('blocked', '!')))
                    + ' · ' + ' · '.join(f'{m} {w["ways"][k]}' for k, m in (('part', 'p'), ('copy', 'c'), ('letter', 'l'), ('room', 'r'))), '']
        for gap in line.get('unknown_books', ()):
            out += [f"{w['unknown_books']} · {gap['place']}: {gap['note']}", '']
        field, rest = base_groups(line)
        if line['placeless'] and not any(p['id'] not in {x['id'] for x in line['placeless']} for p in line['departed']):
            out.append(w['by_time' if line['fit_people'] else 'fit_unknown'].format(
                who=', '.join(p['name'] for p in line['placeless'])))
        out.append(f"{w['bases']}: {w['field'].format(opened=sum(b['opened'] for b in field), fit=len(field))}")
        if holes := [b['title'] for b in field if 'rows' not in b]:
            out.append(f"- {w['holes']}: {', '.join(holes)}")
        for reason in ('refused', 'unrecorded', 'dubious'):
            if pending := [b['title'] + (f" ({b[reason]})" if b[reason] else '') for b in field if reason in b and not b['opened']]:
                out.append(f"- {w[reason]}: {', '.join(pending)}")
        if partial := [f"{b['title']} {len(b.get('forms_read', []))}/{len(b['forms_known'])}" for b in field
                       if b['opened'] and b['forms_missing']]:
            out.append(f"- {w['partial']}: {', '.join(partial)}")
        if void := [f"{b['title']} ({', '.join(dict.fromkeys(c['form'] for c in b['again']))})" for b in line['bases'] if b['again']]:
            out.append(f"- {w['again']}: {', '.join(void)}")
        doubt = {}
        for b in rest:
            if b.get('community_unknown') and not b['opened']:
                doubt.setdefault(tuple(b['communities']), []).append(b['title'])
        for held, names in doubt.items():
            c = ', '.join(COMMUNITY_WORDS[lang].get(x, x) for x in held)
            out.append(f"- {w['community'].format(c=c, names=', '.join(names))}")
        if opened_rest := [b for b in rest if b['opened']]:
            out.append(f"- {w['rest'].format(n=len(opened_rest))}")
        by_id = {s['id']: s for s in line['series']}
        if line['next']:
            out += ['', f"### {w['next']}", '']
            out += [f"{n}. {cell_words(run, by_id[run['series']], w, books, lang, rows)}" for n, run in enumerate(line['next'], 1)]
        if line['open_online_in_window']:
            out += ['', w['open_online'].format(n=line['open_online_in_window'])]
        out.append('')
    if others := [line for line in shown if line not in main]:
        out += [f"## {w['others']}", '']
        out += [f"- {line_name(line, w)}: {w['one_row'].format(**line_counts(line))}" for line in others]
        out.append('')
    return '\n'.join(out)
