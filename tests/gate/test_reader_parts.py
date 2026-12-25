import json
import re
from pathlib import Path

import pytest

from familiar.reader.parts import FOLDER, TREE, with_parts


def join(first, later):
    if isinstance(first, list):
        return [join(a, b) for a, b in zip(first, later, strict=True)]
    return first | {k: join(first[k], v) if k in first else v for k, v in later.items()}


def test_parts_hold_the_delivered_graph_and_nothing_else():
    """A word withheld from the graph is in no part, also where an older division lies beside it."""
    graph = json.loads((Path(__file__).with_name('fixtures') / 'reader-graph.json').read_bytes())
    files = {'graph.json': json.dumps(graph).encode(), 'reader-profile.json': b'{"data": "graph.json"}',
             FOLDER + 'feed-9.json': b'"an earlier feed"'}
    made = with_parts(files)
    parts = {name: json.loads(raw) for name, raw in made.items() if name.startswith(FOLDER)}
    assert json.loads(made['reader-profile.json'])['data'] == TREE and made['graph.json'] == files['graph.json']
    start, tree, cards, sources, feed = (parts.pop(f'graph/{n}.json') for n in ('start', 'tree', 'cards', 'sources', 'feed-0'))
    assert not parts and [row[0] for row in start['tiles']] == list(graph['people'])
    assert len({row.pop('graph') for row in (start, cards, sources, feed, tree.pop('parts'))}) == 1
    assert tree['people']['p-amaro'].pop('storied') and 'other' not in tree['sources']
    assert [fact.get('text') for fact in tree['people']['p-amaro']['facts']] == ['Born 1850', None]
    feeds = [row | {'chapters': join(row['chapters'], feed['chapters'])} for row in cards.pop('feeds')]
    assert join(tree, cards) | {'feeds': feeds} | sources == graph
    del graph['people']['p-amaro']['story'], graph['sources']['s']['description'], graph['feeds'][0]['chapters'][0]['text']
    again = with_parts(made | {'graph.json': json.dumps(graph).encode()})
    later = b''.join(raw for name, raw in again.items() if name.startswith(FOLDER))
    assert not any(word in later for word in (b'He kept the ferry', b'Closed words', b'A long night', b'storied'))


def test_guest_stops_at_the_cut(family):
    from datetime import date

    from familiar.instance.gate import publication
    from familiar.reader.guest import PrivateProse, verify_piece
    from familiar.tree.cut import Cut
    graph = {'people': {k: {} for k in 'abcdefgh'}, 'edges': [dict(parent=a, child=b, role='father' if a == 'c' else '')
              for a, b in ('ab', 'ac', 'cd', 'de', 'bf', 'cf', 'gh')]}
    graph['people']['g'] = dict(name='Ada Vale', events=[dict(place='Bay')])
    cut = Cut.read('from=["b","c"]\nrepresentative="f"\n[[nest]]\nroot="b"\nsurnames=["Vale"]\nvillages=["Bay"]')
    chosen, _, clans, loose = cut.audience(graph, set('abcdgh'))
    assert chosen == set('bcdefgh') and loose == set('gh') and clans['f'] == ['c']
    private = PrivateProse({'g': {'notes': ['Born at home on 9.4.1881']}})
    assert private.reason('The day was 1881-04-09') and private.reason('Their shared great-grandchildren')
    snapshot = family.path('tree_snapshot') / 'people.json'
    tree = json.loads(snapshot.read_bytes())
    people = {p['id']: p for p in tree['people']}
    people['p-walter']['events'] = []  # Assessed dead without a birth date or an estimate required.
    case = json.loads((Path(__file__).with_name('fixtures') / 'closed-obituary.json').read_bytes())
    people['p-amaro'].update(summary=case['summary'], facts=case['facts'])
    for record in case['records']:
        (family.path('records') / (record['id'] + '.json')).write_text(json.dumps(record), encoding='utf-8')
    (family.root / 'family/paper-withdrawals.jsonl').write_bytes(json.dumps(case['withdrawal']).encode() + b'\n')
    register = family.path('records') / 'home/doc-helena-baptism.json'
    paper = json.loads(register.read_bytes())
    paper['acts'] = [case['historical_act']]
    paper['reading'] = 'Repeat certificate I-АБ / 421357[?] / 17.01.72. Elias Wintermarch stood sponsor in 1925. ' + paper.get('reading', '')
    register.write_text(json.dumps(paper), encoding='utf-8')
    tree['people'].extend(case['undated_people'])
    snapshot.write_text(json.dumps(tree), encoding='utf-8')
    evidence = family.path('evidence')
    rows = json.loads(evidence.read_bytes())
    rows['sources'].extend(case['sources'])
    rows['edges'].append(case['parent_link'])
    rows['edges'].extend({'type': 'parent', 'from': 'p-amaro', 'to': child, 'sources': ['doc-helena-baptism']}
                         for child in ('p-ada', 'p-daniel'))
    evidence.write_text(json.dumps(rows), encoding='utf-8')
    feed = family.root / 'feeds/ferrolho/chapters.json'
    chapters = json.loads(feed.read_bytes())
    chapters[1]['prose']['text'].append({'text': 'Joaquina and Ada raised six children. The surnames were Wintermarch and Ferrolho.', 'people': ['JOAQUINA']})
    chapters[1]['prose']['more'] = case['chapter_more'] + case['whole_more']
    feed.write_text(json.dumps(chapters), encoding='utf-8')
    text = (family.root / 'family/cuts/down.toml').read_text(encoding='utf-8')
    table = family.path('name_table')
    table.parent.mkdir(exist_ok=True)
    table.write_text('kind\ten\tbe\tuk\nclan\tFerrolho\tФералю\tФеролью\n', encoding='utf-8')
    preview = publication(family, 'guest', for_review=True, selection=text)
    data, files = preview.data(), preview.files()
    assert len(data['people']) == 7 and len(data['hidden']) == 2 and len(data['papers']) == data['chapters'] == 1
    cards = json.loads(files['piece/graph.json'])['people']
    assert json.loads(files['piece/reader-profile.json'])['family']['languages'] == ['en', 'be', 'uk']
    amaro = next(card for card in cards.values() if card.get('name') == 'Amaro Ferrolho')
    assert amaro['namePresentation']['byLanguage']['be'].endswith(' Фералю')
    hidden = [cards[key] for key in data['hidden']]
    assert any(cards[key].get('name') == 'Alma Ferrolho' for key in data['protected'])
    assert all(card.keys() <= {'id', 'estimatedYear'} for card in hidden)
    assert any(card.get('estimatedYear', 9999) <= date.today().year - 75 for card in hidden)
    raw = b''.join(files.values())
    assert b'p-amaro' not in raw and not re.search(rb'\b(?:Daniel|Ada Wintermarch|Wiltrune|yard ought|421357|17\.01\.72)\b', raw, re.I)
    for reading in case['readings']:
        assert reading.encode() in raw
    with pytest.raises(ValueError, match='ticket'):
        verify_piece(files | {'piece/other': b''}, data, preview.manifest['review_units'])
    with pytest.raises(ValueError, match='later year'):
        publication(family, 'guest', for_review=True, selection=text.replace('six surviving leaves', 'leaves of 2020'))

    shown = publication(family, 'guest', for_review=True, selection='whole_feeds=["ferrolho"]\n' + text).files()['piece/graph.json']
    assert case['whole_more'][0]['text'].encode() in shown
    assert case['whole_more'][1]['text'].encode() not in shown and b'Ada Wintermarch' not in shown
