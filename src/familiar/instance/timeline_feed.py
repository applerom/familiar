# START_MODULE_CONTRACT: MOD-INSTANCE-TIMELINE-FEED
# PURPOSE: Find conditions that could have changed the lives on a selected studio page.
# PRD_REF: docs/PRD.md#REGION-PACK
# INVARIANTS:
# - keep the page window and distinguish the cards used on the page from those still in the bank [test: tests/research/test_timeline.py::test_timeline_for_the_page_and_line]
# CHANGES_WITH:
# - MOD-INSTANCE-TIMELINE (historical context and place selection)
# :END_MODULE_CONTRACT
"""Read the studio's historical bank from the scenarist's page window."""
import re
from datetime import date

from .gate import boundary, fixed_inputs
from .model import require
from .packs import reference_cards, reference_lands
from .timeline import (_card_rows, _comparison_lands, _find_land, _measurements, _place_index, _row_order,
                       _tree_events, labels, lenses)


RECORD_LINK = re.compile(r'\brecords/(?:[\w.-]+/)*([\w.-]+)\.json\b', re.I)


def _parts(value):
    return [part.strip() for part in re.split(r'[·→]', value or '') if part.strip() not in ('', '-')]


def _cast(chapter, generations, graph):
    aliases, people = graph.get('identityAliases', {}), graph['people']
    gen = chapter.get('gen', {})
    direct = {aliases.get(pid, pid) for pid in (*chapter.get('fates', []), *chapter.get('links', []))} & people.keys()
    cohort = {aliases.get(pid, pid) for n in gen.get('at', []) for pid in generations[n].get('ids', [])} & people.keys()
    names = _parts(gen.get('who'))
    if not names:
        return direct or (cohort if 'who' not in gen else set())
    pool = direct | cohort or people.keys()
    for who in names:
        wanted = {who.casefold(), *(name.casefold() for name in who.split('-'))}
        matches = set()
        for pid in pool:
            person = people[pid]
            display = person.get('name') or ''
            known = {pid, display, display.partition(' ')[0]}
            known.update(name.get('given') or '' for name in person.get('names', []))
            if wanted.intersection(name.casefold() for name in known):
                matches.add(pid)
        if len(matches) == 1:
            direct.update(matches)
    return direct


def _window(period, events):
    from familiar.feeds.pictures import BEFORE, PRESENT, YEARS

    years = YEARS.findall(period)
    if years:
        first = min(int(year) for year, _ in years)
        last = max(int(year) + (9 if decade else 0) for year, decade in years)
        return (date.min if BEFORE.search(period) else date(first, 1, 1),
                date.today() if PRESENT.search(period) else date(last, 12, 31))
    if PRESENT.search(period):
        return date.today(), date.today()
    dated = [(date.fromisoformat(row['start']), date.fromisoformat(row['end'])) for row in events]
    if dated:
        return min(start for start, _ in dated), max(end for _, end in dated)
    return None, None


def _paper_references(instance, chapter, documents):
    from familiar.checks.engine import record_path
    from familiar.tree.builder import read_json

    boxes = chapter.get('extras', []) + chapter.get('variants', [])
    refs = [section.get('more', '') for section in (chapter, *boxes)]
    papers = [paper for tag, paper, _ in chapter['flow'] if tag in ('R', 'L')]
    papers.extend(paper for box in boxes for paper, _ in box.get('records', []))
    for section in (chapter, *boxes):
        if section.get('picture') and section['picture'][0]:
            papers.append(section['picture'][0])
    for paper in papers:
        meta = paper.get('metadata') or {}
        doc = documents.get(paper.get('doc'), {})
        for item, keys in ((paper, ('doc', 'record', 'file', 'caption', 'reading')),
                           (meta, ('record', 'card', 'url', 'credit')),
                           (doc, ('record', 'source', 'where', 'caption'))):
            refs.extend(item[key] for key in keys if isinstance(item.get(key), str))
        rid = paper.get('record') or doc.get('record') or meta.get('record')
        if rid:
            record = read_json(record_path(instance, rid), {})
            refs.extend(str(value) for key, value in (record.get('source') or {}).items()
                        if key in ('url', 'holder', 'locator'))
    text = '\n'.join(refs).casefold()
    return '\n'.join((text, *RECORD_LINK.findall(text)))


def _used(item, references, *, point=None):
    ident = item['id']
    values = {ident, ident.rpartition('/')[2], item.get('record', ''), item.get('source', '')}
    if point:
        values.update(f"{value}#{point['date']}" for value in (ident, ident.rpartition('/')[2]))
    basis = item.get('basis', '')
    links = re.findall(r'\[[^\]]+\]\(([^)]+)\)', basis)
    if not links:
        values.add(basis)
    values.update(links)
    values.update(RECORD_LINK.findall(basis))
    return any(re.search(rf'(?<![\w/.-]){re.escape(value.casefold())}(?![\w/#-])', references)
               for value in values if value)


@boundary('research')
def feed_timeline(instance, feed, *, page=None, filters=(), groups=()):
    from familiar.feeds.studio import load
    from familiar.tree.builder import read_graph

    folder, sources, _, chapters, meta = load(instance, feed, draft=True)
    if page is not None:
        chapters = [chapter for chapter in chapters if chapter['id'] == page] or [
            chapter for chapter in chapters if f"{chapter['n']:02d}" == page.zfill(2)]
        require(chapters, f'unknown page in {feed}: {page}')
    documents = sources.json(folder / 'documents.json', {})
    bank = reference_lands(instance.packs)
    cards = list(reference_cards(bank, timeline=True))
    index = _place_index(bank, cards)
    registry = lenses(instance.source_language)
    wanted, groups = set(filters), set(groups)
    require(not (wanted - registry.keys()), 'unknown lens: ' + ', '.join(sorted(wanted - registry.keys())))
    graph = read_graph(instance)
    pages = []
    with fixed_inputs():
        for chapter in chapters:
            people = _cast(chapter, meta.get('gens', []), graph)
            events, _ = _tree_events(graph, people, date.min, date.max, language=instance.source_language)
            first, last = _window(chapter['year'], events)
            places = _parts(chapter.get('gen', {}).get('where')) + [item['name'] for item in chapter.get('places', [])]
            if not places and first and last:
                places = [row['where'] for row in events if isinstance(row['where'], str) and row['where'] and
                          row['start'] <= last.isoformat() and first.isoformat() <= row['end']]
            located = {place: _find_land(place, index) for place in places}
            lands = sorted({land for land in located.values() if land})
            unknown = [place for place, land in located.items() if not land]
            row = dict(id=chapter['id'], number=chapter['n'], title=chapter['title'], period=chapter['year'],
                       start=first.isoformat() if first else None, end=last.isoformat() if last else None,
                       selected=lands, comparison=[], unresolved_places=unknown, cards=[], measurements=[])
            pages.append(row)
            if not (first and last and lands):
                continue
            comparison = _comparison_lands(bank, set(lands)) & bank.keys()
            available = {land: bank[land] for land in set(lands) | comparison}
            candidates = (card for card in cards if card[0] in available)
            matched = _card_rows(bank, candidates, first, last, lands, registry, wanted, groups, page=True)
            refs = _paper_references(instance, chapter, documents)
            row['comparison'] = sorted(comparison)
            row['cards'] = [dict(card, used=_used(card, refs)) for card in sorted(matched, key=_row_order)]
            row['measurements'] = list(_measurements(available, lands, first, last, wanted, groups))
            for series in row['measurements']:
                for point in series['points']:
                    point['used'] = _used(series, refs, point=point)
    return dict(feed=feed, pages=pages)


def describe_feed(result, language='en'):
    msg = labels(language)

    def status(used):
        return msg['used' if used else 'unused']

    for page in result['pages']:
        yield f"\n{page['number']:02d} · {page['title']} · {page['id']}"
        yield f"{page['start']} … {page['end']}" if page['start'] else f"{msg['open']} · {page['period']}"
        if page['selected']:
            yield msg['locations'] + ' · ' + ', '.join(page['selected'])
        if page['comparison']:
            yield msg['near'] + ' · ' + ', '.join(page['comparison'])
        if page['unresolved_places']:
            yield msg['outside'] + ' · ' + ', '.join(page['unresolved_places'])
        if not page['selected']:
            yield msg['unmatched']
        if page['start'] and page['selected'] and not (page['cards'] or page['measurements']):
            yield msg['empty']
        for card in page['cards']:
            yield f"\n{card.get('turns') or msg['unlinked']}  [{status(card['used'])}]"
            yield f"{card['id']} · {card['date']} · {card['where']}"
            yield card['fact']
            yield card['basis']
        for series in page['measurements']:
            yield f"\n{series['id']} · {series['title']} · {series['unit']}"
            for point in series['points']:
                yield f"  {point['date']} = {point['value']}  [{status(point['used'])}]"
            yield series['basis']
