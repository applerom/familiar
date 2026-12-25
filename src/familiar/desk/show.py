# START_MODULE_CONTRACT: MOD-DESK-SHOW
# PURPOSE: Derive a dateless investigation from recorded alternatives, search coverage and accepted tree changes.
# PRD_REF: docs/PRD.md#FAMILY-DESK
# INVARIANTS:
# - research labels and their recorded arguments are available to the signed-in family [review: engine lead]
# - commit messages, search queries and paths never enter the show; guest proposals have an owner-only list [review: engine lead]
# - commits outside the watched history leave the investigation unchanged [review: engine lead]
# - output contains ordered event pages and numeric weight history, never research timestamps [review: engine lead]
# - absent reasons, source types and readings are never invented [review: engine lead]
# - unfinished collector records and journal lines do not block or invalidate the derived investigation summary [review: engine lead]
# - open, dropped, confirmed awaiting tree and included outcomes are distinct in the work-volume summary [review: browser walk]
# - letters moved from owner correspondence do not become shared prompts [review: engine lead]
# CHANGES_WITH:
# - MOD-DESK-BUILD (selected inputs and history binding)
# - MOD-DESK-SHOW-CLIENT (show.json contract)
# - MOD-DESK-TREE-ADD (pending and reviewed feedback)
# :END_MODULE_CONTRACT
import hashlib
import html
import json
import math
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from familiar.instance.gate import fixed_inputs, shared

FIRM = {'firm', 'accepted', 'established'}
DROPPED = {'rejected', 'refuted', 'discarded', 'dropped', 'ruled-out'}
PAGE_SIZE = 24


def public_line(value, fallback=''):
    """Literal short editorial fields only; dated or internal lines stay private."""
    if not isinstance(value, str):
        return fallback
    if (len(value) > 240 or re.search(
            r'[/\\`]|\b\w+\.(?:jsonl?|md|csv|py)\b|https?:|[A-Z]:|'
            r'\b\d{4}[-.]\d{2}[-.]\d{2}|\b\d{1,2}:\d{2}', value)):
        return fallback
    return value.strip() or fallback


def weight(value):
    if isinstance(value, (float, int)) and not isinstance(value, bool) and math.isfinite(value):
        return max(0, min(1, value))
    return 0


def _git(active, *args, payload=None):
    def query():
        try:
            result = subprocess.run(['git', '-C', str(active.root), *args], input=payload,
                                    capture_output=True, timeout=30, check=False)
            if result.returncode == 0:
                return result.stdout
        except (OSError, subprocess.TimeoutExpired):
            pass
        if args[0] in ('log', 'cat-file'):
            shared(active, 'incomplete-history', list).append(args[0])
        return None
    return shared(active, ('desk-history', args, payload), query)


def _watched(active):
    return [active.path(k).relative_to(active.root).as_posix()
            for k in ('versions', 'records', 'contributions', 'evidence')]


def _watch_history(active, inputs):
    """Keep HEAD in the live watch. Only changes along the watched paths alter the investigation."""
    repository = (_git(active, 'rev-parse', '--show-toplevel') or b'').decode().strip()
    if not repository or Path(repository).resolve() != active.root:
        return False
    git_dir = (_git(active, 'rev-parse', '--absolute-git-dir') or b'').decode().strip()
    if git_dir:
        def watch(path):
            inputs[path] = path.read_bytes() if path.is_file() else None
            return inputs[path]
        raw = watch(Path(git_dir) / 'HEAD')
        if raw and raw.startswith(b'ref: '):
            watch(Path(git_dir) / raw.decode().strip()[5:])
        watch(Path(git_dir) / 'packed-refs')
        watch(Path(git_dir) / 'shallow')
    return True


def history_key(active, inputs):
    if not _watch_history(active, inputs):
        return None
    # A commit unchanged from its first parent on every watched path is skipped
    # by the path-limited history below, including a story-only commit.
    latest = _git(active, 'log', '-1', '--first-parent', '--no-renames',
                  '--format=%H', '--', *_watched(active))
    shallow = next((raw for p, raw in inputs.items() if p.name == 'shallow'), None)
    return [latest, shallow]


def project(active, graph, w, *, asks=()):
    """Read once; dates order events internally and are discarded before delivery."""
    inputs, listings = {}, {}
    collector_roots = {active.path(k) for k in ('records', 'searches')}
    def read(path):
        raw = path.read_bytes() if path.is_file() else None
        inputs[path] = raw
        return raw
    def select(root, pattern):
        from .model import listing
        paths, listings[root, pattern] = listing(root, pattern)
        return paths
    def read_rows(root, pattern, working):
        from familiar.instance.gate import file_bytes
        for path in sorted(root.glob(pattern)) if working else select(root, pattern):
            try:
                raw = file_bytes(path) if working else read(path)
            except OSError:
                if not working:
                    raise
                continue
            for line in raw.splitlines() if path.suffix == '.jsonl' else [raw]:
                if not line.strip():
                    continue
                try:
                    value = json.loads(line)
                except ValueError:
                    if not working:
                        raise
                    continue
                if (not working or isinstance(value, dict)
                        or (root == active.path('searches') and isinstance(value, list))):
                    yield path, value
    def rows(root, pattern='*.json'):
        if root in collector_roots:
            return shared(active, ('desk-collector-rows', root, pattern),
                          lambda: list(read_rows(root, pattern, True)))
        return read_rows(root, pattern, False)
    def opaque(value):
        return hashlib.sha256(str(value).encode()).hexdigest()[:16]
    def relative(path):
        return path.relative_to(active.root).as_posix()
    people = graph.get('people', {})
    from familiar.instance.publication import quotation_filter
    from familiar.tree.builder import read_graph
    with fixed_inputs():
        original = read_graph(active)['sources']
        closed = {sid: original.get(sid, {}).get('record') or sid for sid, source in graph.get('sources', {}).items()
                  if source.keys() <= {'id', 'kind'}}
        quotes_record = quotation_filter(active, set(closed.values()))

    def label(value, fallback=''):
        return quotes_record(public_line(value, fallback))

    def against(argument):
        if not isinstance(argument, dict):
            return label(argument)
        cited = [closed.get(sid, sid) for sid in argument.get('sources', [])]
        return quotes_record(public_line(argument.get('text')), cited)
    events, versions, lanes, pending = [], [], [], []
    lanes.append({'id': 'tree', 'title': w['tree'], 'kind': 'tree'})
    lane_ids, version_paths = {}, {}
    def event(at, lane, kind, line, **extra):
        events.append({'_order': (str(at), len(events)), 'lane': lane, 'kind': kind,
                       'line': line, **extra})
    for index, (path, row) in enumerate(rows(active.path('versions')), 1):
        subjects = row.get('people', [])
        if not subjects or not set(subjects) <= set(people):
            continue
        identity = row.get('id', path.stem)
        lane = opaque(identity)
        lane_ids[identity] = lane
        title = label(row.get('headline') or row.get('title'), w['branch'].format(n=index))
        # The real question ID is needed by the researcher's feedback inbox, but
        # only safe opaque/token IDs may cross this boundary, never file paths.
        question = identity if re.fullmatch(r'[\w.-]{1,160}', str(identity)) else lane
        lanes.append({'id': lane, 'question': question, 'title': title, 'kind': 'question',
                      'open': row.get('status', row.get('state')) not in {'closed', 'resolved'}})
        version_paths[path] = (lane, row)
    log = (_git(active, 'log', '--reverse', '--no-renames', '--raw', '--no-abbrev',
                '--format=%x01%H %cI', '--', *_watched(active)) or b'').decode(
                    'utf-8', 'replace') if _watch_history(active, inputs) else ''
    changes = defaultdict(list)
    at = ''
    for line in log.splitlines():
        if line.startswith('\x01'):
            at = line.partition(' ')[2]
        elif line.startswith(':'):
            metadata, _, name = line.partition('\t')
            fields = metadata.split()
            if len(fields) == 5:
                changes[name].append((at, fields[4], fields[3]))
    # One batch process reads all selected historical blobs, rather than one
    # git show per commit. Raw blob bytes never leave this projection.
    objects = {oid for path in version_paths for _, status, oid in changes[relative(path)]
               if status != 'D'}
    blobs, offset = {}, 0
    raw = (_git(active, 'cat-file', '--batch', payload=('\n'.join(sorted(objects)) + '\n').encode())
           or b'') if objects else b''
    while offset < len(raw):
        end = raw.index(b'\n', offset)
        header = raw[offset:end].split()
        if len(header) != 3:
            break
        size = int(header[2])
        blobs[header[0].decode()] = json.loads(raw[end + 1:end + 1 + size])
        offset = end + size + 2
    if objects - blobs.keys():
        shared(active, 'incomplete-history', list).append('missing blob')
    latest = max((entries[-1][0] for entries in changes.values() if entries), default='') + '~'
    for path, (lane, row) in version_paths.items():
        items, history = {}, []
        for at, status, oid in changes[relative(path)]:
            if status != 'D' and oid in blobs:
                old = blobs[oid]
                # Keep only entries for the same people as the current question.
                if old.get('people') == row.get('people'):
                    history.append((at, old.get('versions', [])))
        history.append((latest, row.get('versions', [])))
        for at, entries in history:
            born = []
            for n, item in enumerate(entries, 1):
                key, value = item.get('id', str(n)), weight(item.get('weight'))
                status = item.get('status', item.get('state'))
                refs = set(item.get('sources', []))
                for argument in item.get('for', []):
                    if isinstance(argument, dict):
                        refs.update(argument.get('sources', []))
                state = ('firm' if status in FIRM and refs & graph.get('sources', {}).keys()
                         else 'confirmed' if status in FIRM else 'dropped'
                         if status in DROPPED or value < .05 else 'open')
                target = items.get(key)
                previous = target['w'] if target else None
                previous_state = target['state'] if target else None
                if target is None:
                    target = {'id': opaque(lane + ':' + str(key)), 'lane': lane, 'series': []}
                    items[key] = target
                    born.append(target['id'])
                target.update(label=label(item.get('headline') or item.get('label'),
                                          w['version_n'].format(n=n)), w=value, state=state)
                # Only literal contrary arguments, never test plans or inferred reasons.
                target['reason'] = next((text for a in item.get('against', [])
                    if (text := against(a))), '')
                if previous != value:
                    target['series'].append(value)
                if previous is not None and (abs(value - previous) >= .05 - 1e-9 or state != previous_state):
                    kind = ('settle' if state == 'firm' else 'cool' if value < previous or state == 'dropped' else 'weight')
                    word = ('version_confirmed' if state in {'firm', 'confirmed'} else 'version_dropped'
                            if state == 'dropped' else 'version_strengthened' if value > previous else 'version_weakened')
                    event(at, lane, kind, w[word], w_from=previous, w_to=value, versions=[target['id']])
            if born:
                event(at, lane, 'fork', w['version_started'] if len(born) == 1 else w['versions_started'].format(n=len(born)), versions=born)
        versions.extend(items.values())
    source_counts, outcomes = Counter(), Counter()
    searches = []
    for pattern in ('**/*.json', '**/*.jsonl'):
        for _, data in rows(active.path('searches'), pattern):
            searches.extend(data if isinstance(data, list) else [data])
    from .search_volume import Sources, coverage
    catalog = Sources(active, read)
    searched = coverage(searches, catalog)
    searches = [r for r in searches if isinstance(r, dict)
                if isinstance(r.get('source_id') or r.get('source'), (str, dict))
                and isinstance(r.get('question'), str)
                and type(r.get('hits')) in (int, float) and math.isfinite(r['hits'])
                and r['hits'] >= 0]
    sources, sheets, sheets_known = set(), 0, False
    batch = None
    for row in sorted(searches, key=lambda r: str(r.get('at', ''))):
        source = row.get('source_id') or row.get('source')
        if source:
            sources.add(catalog.canonical(source))
        source_info = graph.get('sources', {}).get(source, {}) if isinstance(source, str) else source or {}
        kind = row.get('source_kind') or row.get('source_type') or source_info.get('kind')
        kind = {'archive-record': 'archive', 'index-entry': 'index', 'document': 'archive'}.get(kind, kind) if isinstance(kind, str) else 'unknown'
        kind = kind if kind in {'archive', 'index', 'database', 'home-paper', 'website', 'memory'} else 'unknown'
        source_counts[kind] += 1
        state = row.get('result_state')
        outcome = 'gap' if state == 'access-gap' else 'zero' if row.get('hits') == 0 else 'results'
        outcomes[outcome] += 1
        pages = row.get('sheets_read', row.get('pages'))
        if isinstance(pages, int) and not isinstance(pages, bool) and pages >= 0:
            sheets_known = True
            sheets += pages
        lane = lane_ids.get(row.get('question'), 'tree')
        # Bounded portions preserve recorded order, without hourly/day buckets.
        if batch is None or batch['lane'] != lane or batch['source_kind'] != kind or batch['count'] == 60:
            batch = {'_order': (str(row.get('at', '')), len(events)), 'lane': lane,
                     'kind': 'work', 'source_kind': kind, 'count': 0, 'zero': 0, 'gap': 0}
            events.append(batch)
        batch['count'] += 1
        batch['zero'] += outcome == 'zero'
        batch['gap'] += outcome == 'gap'
        batch['_order'] = (str(row.get('at', '')), batch['_order'][1])
        batch['line'] = w['checks'].format(n=batch['count'])
    record_rows = [(p, r) for p, r in rows(active.path('records'), '**/*.json')
                   if r.get('kind') in ('archive-record', 'home-paper', 'index-entry')
                   and isinstance(r.get('fields'), dict)]
    documents_read = 0
    for path, row in record_rows:
        if row.get('kind') in {'archive-record', 'home-paper'} and (row.get('reading') or row.get('fields')):
            documents_read += 1
        entries = changes.get(relative(path), [])
        event(next((at for at, status, _ in entries if status == 'A'), latest), 'tree', 'record', w['record_found'])
    documents = {sid for sid, s in graph.get('sources', {}).items()
                 if s.get('kind') in {'record', 'archive-record', 'home-paper', 'document', 'document-scan'} or s.get('type') == 'document'}
    for name, entries in changes.items():
        if name.startswith(relative(active.path('contributions')) + '/'):
            for at, status, _ in entries:
                if status == 'A':
                    event(at, 'tree', 'person', w['tree_extended'])
    from .feedback import guest_person_proposal, guest_proposal_source
    reviewed_pending, guest_pending = [], []
    feedback = dict(rows(active._inside('family/feedback/inbox')))
    revised = {row.get('previous') for row in feedback.values()
               if row.get('guest_cut') and row.get('kind') in {'add_person', 'withdraw_person'}}
    for path, row in feedback.items():
        if row.get('kind') != 'add_person':
            continue
        mark = read(active._inside('family/feedback/read/' + path.name))
        if guest_person_proposal(row):
            if not mark and row['id'] not in revised:
                original = feedback.get(path.with_name(row['proposal'] + '.json'), row) if row.get('proposal') else row
                guest_pending.append({'id': row['id'], 'text': row['text'],
                                      'source': guest_proposal_source(active, row, read),
                                      'files': len(original.get('files', []))})
        elif mark:
            reviewed_pending.append(row.get('id', path.stem))
        elif row.get('anchor') in people or (not people and row.get('anchor') == 'self'):
            pending.append({k: row.get(k, '') for k in ('id', 'anchor', 'relation', 'text', 'place', 'client_time')})
    events.sort(key=lambda e: e['_order'], reverse=True)
    shifts, latest_changes = [], {}
    by_id = {v['id']: v for v in versions}
    for e in events:
        if e['kind'] in {'weight', 'cool', 'settle'}:
            prior = latest_changes.get(e['lane'])
            if prior is None or (e['_order'][0], e['w_to']) > (prior['_order'][0], prior['w_to']):
                latest_changes[e['lane']] = e.copy()
        e.pop('_order')
    for e in sorted(latest_changes.values(), key=lambda e: e['_order'], reverse=True):
        v = by_id[e['versions'][0]]
        shifts.append({'lane': e['lane'], 'label': v['label'], 'w_from': e['w_from'],
                       'w_to': e['w_to'], 'state': v['state'], 'line': e['line']})
    states = Counter(v['state'] for v in versions)
    return {'counters': {'queries': len(searches), 'sources': len(sources),
                         'sheets': sheets if sheets_known else None, 'grains': len(record_rows),
                         'finds': len(documents), 'documents_read': documents_read},
            'summary': {'questions': len(lanes) - 1, 'versions': len(versions),
                        'dropped': states['dropped'], 'firm': states['firm'],
                        'open': states['open'], 'confirmed': states['confirmed']},
            'source_counts': dict(source_counts), 'outcomes': dict(outcomes), 'search_coverage': searched,
            'lanes': lanes, 'versions': versions, 'shifts': shifts[:4],
            'event_pages': [events[i:i + PAGE_SIZE] for i in range(0, len(events), PAGE_SIZE)],
            'asks': [a | {'lane': lane_ids.get(a['lane'], 'tree')} for a in asks],
            'pending': pending, 'reviewed_pending': reviewed_pending, 'guest_pending': guest_pending}, inputs, listings


def research_front(active):
    from familiar.instance.writer import desk_checked
    from familiar.research.coverage import line_front, planning_coverage
    try:
        return desk_checked(active, 'line_front', lambda: line_front(planning_coverage(active)))
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        return None

def line_section(active, graph, w, front, *, language=None, texts=None):
    from familiar.research.coverage import format_line_chain

    if front is None:
        return ''  # The private reader tolerates unreadable working coverage as well.
    people, esc = graph.get('people', {}), html.escape
    mode = front['collateral_mode']
    language, texts = language or active.source_language, texts or {}
    def local_name(pid):
        shown = (people[pid].get('namePresentation') or {}).get('byLanguage') or {}
        form = shown.get(language) if language != active.source_language else None
        return form if isinstance(form, str) and form.strip() else people[pid].get('name') or ''
    tr = lambda value: texts.get(value.strip(), value) if isinstance(value, str) and value.strip() else value
    rows = []
    for line in front['lines']:
        if not people.keys() >= set(line['people']):
            continue
        name = tr(line['surname']) or '—'
        if line['secondary']:
            name += f" ({w['lines_secondary']})"
        chain = [step | {'name': local_name(step['id'])} for step in line['chain']]
        chain_label = format_line_chain(chain, w['lines_decimal'])
        counts = w['lines_counts'].format(**line)
        if 'living_or_possibly_living' in line:
            counts += ' · ' + w['lines_outside_queue'].format(**line)
        versions = [f"{public_line(tr(v['label']), w['branch'].format(n=n))} ({v['weight'] * 100:g}%)"
                    for n, v in enumerate(line['versions'], 1) if people.keys() >= set(v['people'])]
        details = ' · '.join(versions) or ('—' if line['versions'] else w['lines_no_versions'])
        rows.append(f'<li><div><strong>{esc(name)}</strong><div>{esc(chain_label)}</div></div>'
                    f'<span>{esc(details)}</span><small>{esc(counts)}</small></li>')
    return ('<section class="line-front" aria-labelledby="line-front-title"><h3 id="line-front-title" class="h2">'
            + esc(w['lines_title']) + '</h3><p class="sub">' + esc(w['collateral_' + mode])
            + ' <code>familiar.toml</code> · <code>[settings]</code> · '
            + f'<code>"research.collateral" = "{mode}"</code> (off / hints / full)</p>'
            + ('<ul>' + ''.join(rows) + '</ul>' if rows else '<p>' + esc(w['lines_empty']) + '</p>') + '</section>')


def page(active, w, supplemental=False, *, lines='', language=None, data='desk/show.json', strips=False):
    esc, s = html.escape, w['show']
    language = language or active.source_language
    from .feed_strip import PAGE as STRIP_PAGE, words as strip_words
    strip_link = (f'<p data-local-feed-strip><a href="/{STRIP_PAGE}">{esc(strip_words(language)[0])}</a></p>'
                  if strips else '')
    title = active.config['family']['title']
    title = (title.get(language) or title.get(active.source_language, '')) if isinstance(title, dict) else title
    extras = ('<p class="desk-extra"><a href="/desk/journal.html">' + esc(w['journal'])
              + ' · ' + esc(w['stories']) + '</a></p>') if supplemental else ''
    return ('<!doctype html><html lang="' + esc(language) + '"><head>'
            '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="familiar-show-data" content="' + esc(data) + '">'
            '<meta name="robots" content="noindex,nofollow,noarchive"><title>' + esc(s['progress'])
            + ' · ' + esc(title) + '</title><link rel="stylesheet" href="/desk/show.css">'
            '<script defer src="/desk/show.js"></script></head><body class="familiar-show">'
            '<main class="wrap"><section class="show-intro"><h1>' + esc(s['progress']) + '</h1><p>' + esc(s['intro'])
            + '</p>' + ''.join('<div id="intro-' + key + '" hidden><h2>' + esc(s['intro_' + key]) + '</h2><ul></ul></div>'
                               for key in ('now', 'found', 'help')) + '</section>'
            '<h2 class="show-workshop">' + esc(s['workshop']) + '</h2>' + strip_link + '<section class="since" hidden>'
            '<div class="kicker">' + esc(s['ongoing']) + '</div><h2 class="since-title">' + esc(s['latest_shifts'])
            + '</h2><ul id="show-shifts"></ul></section>'
            '<section id="show-added" class="added" hidden><h2 class="h2">' + esc(s['added_title'])
            + '</h2><ul id="show-added-list"></ul></section>'
            '<section class="volume"><h2 class="h2">' + esc(s['work_volume']) + '</h2>'
            '<div class="counts" id="show-summary"></div><p id="show-volume"></p>'
            '<section id="show-searched" class="searched" hidden aria-labelledby="searched-title">'
            '<h3 id="searched-title" class="h2">' + esc(s['searched_title']) + '</h3>'
            '<div class="searched-layout"><div><p id="searched-sources" class="searched-total"></p>'
            '<p id="searched-growth" class="sub"></p><p id="searched-repeat"></p></div>'
            '<div><p id="searched-requests" class="searched-total"></p>'
            '<div id="searched-days" class="searched-days" role="list"></div>'
            '<p id="searched-undated" class="sub" hidden></p></div></div>'
            '<p class="sub">' + esc(s['searched_categories']) + '</p><div id="show-sources"></div>'
            '<p class="searched-note">' + esc(s['searched_note']) + '</p></section>'
            + lines + '</section>'
            '<div class="show"><section><h2 class="h2">' + esc(s['log']) + '</h2><p class="sub">'
            + esc(s['log_hint']) + '</p><div class="log"><ol id="show-asks"></ol><ol id="show-log"></ol></div>'
            '<nav id="show-pagination" aria-label="' + esc(s['log']) + '"></nav></section><aside class="rail">'
            '<section><h2 class="h2">' + esc(s['versions']) + '</h2><p class="sub">'
            + esc(s['versions_hint']) + '</p><div class="vmap" id="show-versions"></div></section></aside></div>'
            + extras + '</main></body></html>').encode()
