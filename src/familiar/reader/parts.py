# START_MODULE_CONTRACT: MOD-READER-PARTS
# PURPOSE: Divide a finished reader graph by the moment a page needs it: the tree first, cards, papers and feeds after.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - parts are made only from the graph bytes that leave with them, so nothing withheld from the graph is in a part [test: tests/gate/test_reader_parts.py::test_parts_hold_the_delivered_graph_and_nothing_else]
# - opening rows are drawn from the delivered tree and replaced in full before the desk uses the graph [review: engine lead]
# CHANGES_WITH:
# - MOD-DESK-BUILD (every exit that writes graph.json divides it again)
# - MOD-READER-SHELL-BUILD (reader-src/app/parts.ts joins the parts)
# - src/familiar/desk/paper_erase.py (a part goes with the graph it was made from)
# :END_MODULE_CONTRACT
import hashlib
import json
import re

from .export import encode

FOLDER = 'graph/'
TREE = FOLDER + 'tree.json'
START = FOLDER + 'start.json'

# What the first drawn tree does not read. A new field of a person goes to the tree until it is named here,
# so a forgotten name costs bytes, never a missing line of the tree.
PERSON_LATER = {'coverage', 'retiredFacts', 'story', 'storyMore', 'storyTranslationsStale', 'summary', 'origin',
                'amendments', 'public_fact', 'reportedKinship', 'identityAliases', 'status'}
NAME_LATER = {'sourceName', 'maidenStatus', 'maidenSources', 'note', 'patronymic'}
CARD_LATER = {'connectionNote', 'connectionShort', 'dateBasis', 'leadingKin'}
MEDIA_LATER = {'description', 'originalAsset', 'mentionRole', 'record', 'credit'}
LINK_LATER = {'basis', 'text'}
FACT_FIRST = {'status', 'derived', 'confidence', 'eventType', 'type', 'tag', 'sources', 'provenance', 'testimony'}
# A birth or baptism told only in a fact: the tile dates come from its words (datesFromFacts in tree/model.ts).
DATED = re.compile(r'рожд|родил|крещ|birth|born|bapti|urodz|chrz|föd|dop|döp', re.IGNORECASE)
CHAPTER_INDEX = {'id', 'title', 'year', 'person', 'people', 'keepsakes'}
CHAPTER_COVER = {'picture', 'figures', 'record', 'records'}  # a feed without a cover shows its first picture
CARD_STATUS = ('in_original_tree', 'family_memory')
PAPERS = {'archive-record', 'home-paper', 'record', 'document', 'document-scan'}
LATER = {'sources', 'markedSheets', 'placeNames', 'worldMap', 'announcements', 'hiddenAnnouncements', 'research'}


def _split(row, later):
    return ({k: v for k, v in row.items() if k not in later}, {k: v for k, v in row.items() if k in later})


def _words(value):
    return ' '.join(v for v in value.values() if isinstance(v, str)) if isinstance(value, dict) else str(value or '')


def _facts(person):
    card = person.get('cardPresentation') or {}
    undated = card.get('birthKind') != 'withheld' and not (card.get('birth') or '').strip()
    first, later = [], []
    for fact in person['facts']:
        dated = undated and (fact.get('eventType') in {'birth', 'baptism'}
                             or DATED.search(_words(fact.get('label')) + ' ' + _words(fact.get('text'))))
        keep = FACT_FIRST | ({'text', 'label', 'weight', 'detailOnly'} if dated else set())
        a, b = _split(fact, fact.keys() - keep)
        first.append(a)
        later.append(b)
    return first, later


def _person(person):
    first, later = _split(person, PERSON_LATER)
    for key, names in (('namePresentation', NAME_LATER), ('cardPresentation', CARD_LATER)):
        if isinstance(person.get(key), dict):
            first[key], rest = _split(person[key], names)
            if rest:
                later[key] = rest
    if person.get('facts'):
        first['facts'], later['facts'] = _facts(person)
    if person.get('media'):
        first['media'], later['media'] = _rows(person['media'], MEDIA_LATER)
    story = person.get('story')
    if any(story.values()) if isinstance(story, dict) else (story or '').strip():
        first['storied'] = True
    return first, later


def _rows(rows, later):
    pairs = [_split(row, later) for row in rows]
    return [a for a, _ in pairs], [b for _, b in pairs]


def _first_sources(graph):
    """The sources a person, a couple or a parent link rests on, with what tells a paper from a memory."""
    used = set()

    def refs(rows):
        for row in rows or []:
            used.update(row.get('sources') or [])
            used.update(row.get('provenance') or [])

    for person in graph['people'].values():
        for key in ('names', 'events', 'facts', 'notes'):
            refs(person.get(key))
        for media in person.get('media') or []:
            used.update(media.get(key) for key in ('sourceSid', 'sid'))
    refs(graph.get('edges'))
    for family in graph.get('families') or []:
        refs(family.get('events'))
    first = {}
    for sid, source in graph.get('sources', {}).items():
        if sid in used or source.get('named'):
            row = {k: source[k] for k in ('kind', 'named', 'asset') if source.get(k)}
            if not row.get('asset'):
                # Its title, or any other visible word, stands for the source until the rest arrives.
                shown = [k for k in ('title', *source) if source.get(k) and k not in {'id', 'kind', '_research_trace'}]
                row |= {k: source[k] for k in shown[:1]}
            first[sid] = row
    return first


def _feed_stub(feed):
    """What the tree shows of a feed before it arrives: that it has chapters, and the sign of its line."""
    stub = {k: feed[k] for k in ('id', 'line', 'title', 'sign_at') if k in feed}
    if sign := (feed.get('poster') or {}).get('sign'):
        stub['poster'] = {'sign': sign}
    chapters = feed.get('chapters') or []
    arms = next((row for c in chapters for row in c.get('keepsakes') or [] if row.get('sign')), None)
    return stub | {'chapters': [{'keepsakes': [arms]} if arms else {}] if chapters else []}


def _turns(value, found):
    """Every print the house straightened, as the reader's own walk finds it (upright.tsx)."""
    if isinstance(value, dict):
        recipe = value.get('recipe')
        if isinstance(recipe, dict) and isinstance(recipe.get('original_asset'), str) and recipe.get('straighten_deg'):
            found[recipe['original_asset']] = recipe['straighten_deg']
        value = value.values()
    elif not isinstance(value, list):
        return found
    for child in value:
        _turns(child, found)
    return found


def _has_papers(graph):
    return (any(s.get('image') or s.get('asset') and (s.get('kind') in PAPERS or s.get('paperPlace'))
                for s in graph.get('sources', {}).values())
            or any(m.get('asset') for p in graph['people'].values()
                   for m in [*(p.get('media') or []), *(p.get('illustrations') or [])]))


def divide(graph, stamp):
    """Named parts of one graph. `stamp` is the graph's digest: a page never joins parts of two builds."""
    tree = {k: v for k, v in graph.items() if k not in LATER}
    cards = {k: graph[k] for k in graph if k in LATER and k != 'sources'}
    pairs = {pid: _person(person) for pid, person in graph['people'].items()}
    tree['people'] = {pid: first for pid, (first, _) in pairs.items()}
    cards['people'] = {pid: later for pid, (_, later) in pairs.items() if later or 'clans' not in graph}
    holders = {pid for pid, person in graph['people'].items() if person.get('placeholder')}
    for key in ('edges', 'families', 'associations'):
        if key in graph:
            tree[key], cards[key] = [], []
            for row in graph[key]:
                first, later = ((row, {}) if row.get('parent') in holders else _split(row, LINK_LATER))
                tree[key].append(first)
                cards[key].append(later)
    if 'cardStatuses' in graph:
        # The page reads two marks of a card; the rest of the research state stays with the whole graph.
        tree['cardStatuses'] = {pid: kept for pid, row in graph['cardStatuses'].items()
                                if (kept := {k: row[k] for k in CARD_STATUS if row.get(k)})}
    tree['sources'] = _first_sources(graph)
    feeds = graph.get('feeds') or []
    tree['feeds'] = [_feed_stub(feed) for feed in feeds]
    cards['feeds'], names, bodies = [], {}, {}
    for n, feed in enumerate(feeds):
        index = CHAPTER_INDEX if feed.get('poster') or feed.get('cover') else CHAPTER_INDEX | CHAPTER_COVER
        chapters = [_split(chapter, chapter.keys() - index) for chapter in feed.get('chapters') or []]
        cards['feeds'].append(feed | {'chapters': [first for first, _ in chapters]})
        names[feed['id']] = f'feed-{n}.json'
        bodies[FOLDER + names[feed['id']]] = {'graph': stamp, 'chapters': [later for _, later in chapters]}
    keepers = {pid for feed in feeds for chapter in feed.get('chapters') or []
               for row in chapter.get('keepsakes') or [] for pid in row.get('owners') or []}
    tree['parts'] = {'graph': stamp, 'cards': ['cards.json', 'sources.json'], 'feeds': names,
                     'papers': bool(_has_papers(graph)), 'keepers': sorted(keepers),
                     'turns': _turns(graph, {})}
    return {TREE: tree, FOLDER + 'cards.json': {'graph': stamp} | cards,
            FOLDER + 'sources.json': {'graph': stamp, 'sources': graph.get('sources', {})}} | bodies


def _opening(tree, family):
    """Names and the ties a finger can follow, in the order of the tree. Other islands can wait."""
    from collections import defaultdict
    people = tree['people']
    language = family.get('source_language')
    links = defaultdict(set)
    for row in [*tree.get('edges', []), *tree.get('families', []), *tree.get('associations', [])]:
        if row.get('type') not in (None, 'parent', 'spouse', 'sibling', 'possible_parent', 'possible_ancestor'):
            continue
        a = row.get('parent') or row.get('husband') or row.get('from')
        b = row.get('child') or row.get('wife') or row.get('to')
        if a in people and b in people:
            links[a].add(b)
            links[b].add(a)
    queue = [tree['root']] if tree.get('root') in people else list(people)
    # An unjoined household belongs on the first guest map too.
    near = set(people) if 'clans' in tree else set(queue)
    for pid in queue:
        queue.extend(links[pid] - near)
        near.update(links[pid])

    def tile(pid):
        p = people[pid]
        if 'clans' in tree and not p.get('name'):
            return [pid, {k: v for k, v in p.items() if k != 'id'}]
        names, card = p.get('namePresentation') or {}, p.get('cardPresentation') or {}
        name = (names.get('byLanguage') or {}).get(language) or names.get('display') or p.get('name', '')
        other = {k: p[k] for k in ('placeholder', 'relationshipUncertain', 'storied', 'birthYear', 'estimatedYear') if p.get(k)}
        status = tree.get('cardStatuses', {}).get(pid, {})
        if status.get('in_original_tree'):
            other['original'] = True
        if status.get('family_memory'):
            other['memory'] = True
        if p.get('living'):
            other['living'] = True
        for kind in ('birthKind', 'deathKind'):
            if card.get(kind) and card[kind] != 'source':
                other[kind] = card[kind]
        if guess := p.get('birthGuess'):
            other['guess'] = guess.get('exact')
        # A returning reader may open in any language, even before the full tree arrives.
        if names.get('marriedBySpouse') or any(value != names.get('byLanguage', {}).get(lang)
                                                for lang, value in names.get('birthNameByLanguage', {}).items()):
            other['forms'] = {k: names[k] for k in ('birthSurnameByLanguage', 'givenByLanguage',
                              'birthNameByLanguage', 'marriedBySpouse') if names.get(k)}
        if home := names.get('homeName'):
            other.setdefault('forms', {})['homeName'] = home
        return [pid, name, p.get('sex', ''), card.get('birth', ''), card.get('death', '')] + ([other] if other else [])

    def group(here):
        ids = {pid: i for i, pid in enumerate(pid for pid in people if (pid in near) == here)}
        # Keep names in the chosen language even on a slow first visit. The tile order is shared.
        translations = {lang: [((people[pid].get('namePresentation') or {}).get('byLanguage') or {}).get(lang)
                               for pid in ids] for lang in family.get('languages', []) if lang != language}

        def ties(rows, left, right):
            for row in rows:
                a, b = row.get(left), row.get(right)
                if a in ids and b in ids:
                    flags = {k: row[k] for k in ('likelihood', 'derived', 'main_line', 'missing', 'missing_max')
                             if row.get(k)}
                    role = row.get('role')
                    if role in ('отец', 'мать') and role != {'M': 'отец', 'F': 'мать'}.get(people[a].get('sex')):
                        flags['role'] = role
                    if left == 'from':
                        flags['type'] = row.get('type')
                    if 'snapshot' in (row.get('sources') or []):
                        flags['sources'] = ['snapshot']
                    yield [ids[a], ids[b], row.get('status'), row.get('weight')] + ([flags] if flags else [])
        return {'graph': tree['parts']['graph'], 'tiles': [tile(pid) for pid in ids],
                'translations': translations,
                'parents': list(ties(tree.get('edges', []), 'parent', 'child')),
                'pairs': list(ties(tree.get('families', []), 'husband', 'wife')),
                'ties': list(ties(tree.get('associations', []), 'from', 'to'))}

    first = {k: tree[k] for k in ('root', 'clans', 'lineOnly', 'unjoined', 'householdCount', 'connection', 'guestAncestor', 'identityAliases', 'presentationAliases', 'defaultViewer', 'narrator',
                                   'readerLabels', 'parts', 'feeds') if k in tree}
    out = {START: first | group(True)}
    if people.keys() - near:
        out[START]['more'] = 'others.json'
        out[FOLDER + 'others.json'] = group(False)
    return out


def with_parts(files, read=lambda value: value):
    """The delivery with its graph divided anew. The whole graph stays for the desk's own side; pages read the parts."""
    files = {name: value for name, value in files.items() if not name.startswith(FOLDER)}
    if 'graph.json' not in files:
        return files
    raw = read(files['graph.json'])
    divided = divide(json.loads(raw), hashlib.sha256(raw).hexdigest())
    if 'reader-profile.json' in files:
        profile = json.loads(read(files['reader-profile.json']))
        divided.update(_opening(divided[TREE], profile.get('family', {})))
    parts = {name: encode(value) for name, value in divided.items()}
    files.update(parts)
    changed = dict(parts)
    if 'reader-profile.json' in files:
        files['reader-profile.json'] = changed['reader-profile.json'] = encode(profile | {'data': TREE, 'opening': START})
    if 'reader-manifest.json' in files:
        manifest = json.loads(read(files['reader-manifest.json']))
        manifest['files'] = {name: row for name, row in manifest['files'].items() if not name.startswith(FOLDER)} | {
            name: hashlib.sha256(data).hexdigest() for name, data in changed.items()}
        files['reader-manifest.json'] = encode(manifest)
    return files
