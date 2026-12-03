import copy
import hashlib
import json
from datetime import date
from pathlib import Path

import pytest
from PIL import Image

from familiar.feeds.studio import activity, picture
from familiar.instance.gate import evaluate, publication
from familiar.instance.model import Instance
from familiar.instance.publication import private_graph, restrict_graph, scan
from familiar.instance.review import attest, review_ticket
from familiar.instance.validation import _forms, check
from familiar.instance.writer import checked_snapshot, generation, mutate, publish, read_generation
from familiar.tree.builder import _build, build


def edit(family, relative, change):
    path = family.root / relative
    value = json.loads(path.read_text(encoding='utf-8'))
    change(value)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')


@pytest.mark.full
def test_draft_frames_stay_home(family):
    with pytest.raises(ValueError, match='kind=drawing.*ratio=3:2'):
        picture('placeholder | kind=map | ratio=3:2 | says=The harbour', 'L:')
    edit(family, 'feeds/ferrolho/chapters.json', lambda chapters: chapters[0]['flow'].append({
        'after': 1, 'placeholder': {'kind': 'drawing', 'ratio': [4, 3], 'says': 'The island and its harbour'}}))
    for kind in ('feeds', 'reader'):
        with pytest.raises(ValueError, match='home-only.*ferrolho/ferrolho-name'):
            publication(family, kind, for_review=True)


def test_edited_paragraph_keeps_page_scope(family, tmp_path):
    import re
    from familiar.cli import main
    from familiar.instance.narrative import restrict_feed

    study = 'rec-santa-ludovina-1921-14'
    sample = json.loads((Path(__file__).with_name('fixtures') / 'chapter-disclosure.json').read_bytes())['rewrites']
    folder = family.path('feeds') / 'ferrolho/studio/chapters'
    first, second = sorted(folder.glob('*.md'))[:2]
    old = sample['original'] | {'sources': [study]}
    edit(family, 'feeds/ferrolho/chapters.json', lambda cs: cs[0]['prose']['text'][0].update(old))
    passages = sample['merged']
    first.write_text(re.sub(r'^T: .*\n', '', first.read_text(encoding='utf-8'), count=1, flags=re.M), encoding='utf-8')
    second.write_text(re.sub(r'^T: .*\n', 'T: ' + passages[0] + '\n', second.read_text(encoding='utf-8'),
                            count=1, flags=re.M), encoding='utf-8')
    out = tmp_path / 'imported'
    assert main(['--root', str(family.root), 'feed', 'chapters', 'ferrolho', '--out', str(out)]) == 0
    chapter = json.loads((out / 'chapters.json').read_bytes())[1]
    blocks = [block for block in chapter['prose']['text'] if block['text'] in passages]
    assert len(blocks) == len(passages) and all('p-daniel' in block['people'] and study in block['sources'] for block in blocks)
    original = old['text']
    chapter.update(people=['p-daniel'], sources=[study], _prose={'text': [{'text': {'en': original}, 'people': []}]})
    graph = {'id': 'ferrolho', 'chapters': [chapter]}
    assert original not in restrict_feed(family, graph)['chapters'][0]['text']['en']
    chapter['people'] = []
    assert original not in restrict_feed(family, graph, withheld={study}.__contains__)['chapters'][0]['text']['en']


def test_chapters_keeps_pictures_named_elsewhere(family, capsys):
    from familiar.cli import main

    folder = family.path('feeds') / 'ferrolho'
    path = folder / 'pictures.json'
    pictures = json.loads(path.read_bytes())
    sample = pictures['ferrolho-name-door-bolt']
    added = {key: sample | {'asset': f'/plates/{key}.png'}
             for key in ('film-only', 'keepsake-only', 'map-only', 'unused')}
    added['film-only'].pop('caption')
    path.write_text(json.dumps(pictures | added), encoding='utf-8')
    (folder / 'translations.json').write_text('{}', encoding='utf-8')
    (folder / 'film.json').write_text(json.dumps({'frames': [{'at': 0, 'picture': 'film-only'}]}),
                                     encoding='utf-8')
    (folder / 'keepsakes.json').write_text(json.dumps({'ferrolho-name': [{
        'asset': added['keepsake-only']['asset'], 'caption': 'Door bolt', 'description': 'A family keepsake',
        'disclosure': 'family', 'owners': ['p-amaro'],
        'orig': {'asset': sample['asset'], 'credit': 'Familiar', 'license': 'CC0'}}]}), encoding='utf-8')
    world = family.path('world_map')
    world.parent.mkdir(parents=True, exist_ok=True)
    world.write_text(json.dumps({'schema_version': 1, 'people': [], 'homes': [], 'paths': [],
                                 'places': [{'id': 'quarry', 'weight': 1, 'picture': 'map-only'}]}), encoding='utf-8')
    assert main(['--root', str(family.root), 'feed', 'chapters', 'ferrolho']) == 0
    result = json.loads(path.read_bytes())
    assert result.keys() >= {'film-only', 'keepsake-only', 'map-only'}
    assert all(result[key] == row for key, row in added.items() if key != 'unused')
    assert 'unused' not in result and 'Removed unreferenced pictures: unused' in capsys.readouterr().out


@pytest.mark.full
def test_play_in_flow(family):
    from familiar.instance.narrative import restrict_feed

    samples = json.loads((Path(__file__).with_name('fixtures') / 'chapter-disclosure.json').read_bytes())
    game = samples['game']
    mutate(family, {family.path('feeds') / 'ferrolho/play.json': {'games': {'riddle': game}, 'assemblies': {'bolt': samples['assembly']}}})
    edit(family, 'feeds/ferrolho/chapters.json', lambda cs: cs[0]['flow'].extend([
        {'after': 1, 'do': {'kind': 'game', 'key': 'riddle'}}, {'after': 1, 'do': activity('kind=assembly | key=bolt', 'strip')}]))
    home = json.loads(publication(family, 'reader-private').files()['graph.json'])
    game_beat, assembly_beat = home['feeds'][0]['chapters'][0]['flow'][-2:]
    assert 'route' not in game_beat['do']['game']
    cast = {'id': 'ferrolho',
            'chapters': [{'id': pid, 'people': [pid], 'flow': [copy.deepcopy(game_beat)]}
                         for pid in ('p-amaro', 'p-daniel')]}
    open_chapter, closed_chapter = restrict_feed(family, cast)['chapters']
    assert open_chapter['flow'][0]['do']['kind'] == 'game'
    assert 'do' not in closed_chapter['flow'][0]
    assembly = assembly_beat['do']['assembly']
    assert (assembly['ground']['asset'], assembly['parts'][0]['alternate']['asset']) == ('/plates/door-bolt.png', '/plates/ferrolho-name.png')
    masked = private_graph(family, home, withheld={('asset', '/plates/ferrolho-name.png')})
    assert all(beat.get('do', {}).get('kind') != 'assembly' for beat in masked['feeds'][0]['chapters'][0]['flow'])
    record = samples['record']['id']
    (family.path('records') / (record + '.json')).write_text(json.dumps(samples['record']), encoding='utf-8')
    edit(family, 'feeds/ferrolho/play.json', lambda play: play['games']['riddle']['truth'].update(sources=[record]))
    edit(family, 'feeds/ferrolho/chapters.json', lambda cs: cs[0]['prose'].update(ask=samples['ask']))
    edit(family, 'feeds/ferrolho/documents.json', lambda docs: docs.update(samples['documents']))
    edit(family, 'feeds/ferrolho/chapters.json', lambda cs: cs[2].update(samples['placed']))
    for kind, name in [('feeds', 'feeds.json'), ('reader', 'graph.json')]:
        public = publication(family, kind, for_review=True).files()[name]
        assert b'What else was in the village?' not in public and b'What else do you remember?' in public
        assert b'To the mainland' not in public
        data = json.loads(public)
        chapter = (data['feeds'] if kind == 'reader' else data)[0]['chapters'][2]
        assert [row['title']['en'] for row in chapter['records']] == ['First cut', 'Last cut', 'Supporting cut']
        assert chapter['records'][-1]['moreOnly'] is True
        assert chapter['flow'] == [{'after': 0, 'record': 0}, {'after': 2, 'record': 1}]


@pytest.mark.full
def test_f1_shown_reference_resolves(family):
    from familiar.research.delivery import contribute, document
    from familiar.tree.duplicates import audit
    card = {'name': 'Amaro Ferrolho', 'events': [{'type': 'birth', 'date': '1898', 'place': 'Quarry Bend'}]}
    result = contribute(family, {'id': 'new-person', 'schema': 1, 'author': 'researcher', 'people': {'p-new': card}})
    pair, = result['duplicate_candidates']
    assert pair in audit(family) and pair['status'] == 'candidate'
    assert {p['id'] for p in pair['cards']} == {'p-amaro', 'p-new'}
    record = json.loads(next(family.path('records').rglob('*.json')).read_bytes()) | {'id': 'new-paper', 'subjects': []}
    document(family, {'record': record, 'subjects': ['p-new']}, family.root / 'input.json', 'researcher')
    assert _forms(family)['valid']
    with pytest.raises(ValueError, match='unknown reference missing.*tree build'):
        mutate(family, {family.path('records') / 'new-paper.json': record | {'subjects': ['missing']}})


@pytest.mark.full
def test_waiting_contribution_is_quarantined_then_applied_and_never_quietly_lost(family):

    path = family.path('contributions') / 'researcher/claim.json'
    path.parent.mkdir(parents=True)
    union = {'id': 'new-union', 'husband': 'p-amaro', 'wife': 'p-new', 'status': 'hypothesis', 'text': 'Named as spouses.', 'basis': 'The document names the wife.', 'sources': ['paper'], 'weight': .4}
    path.write_text(json.dumps({'schema': 1, 'author': 'researcher', 'people': {'p-new': {'name': 'Invented Spouse'}}, 'families': [union], 'relations': []}), encoding='utf-8')
    report = check(family)  # another wave has not committed 'paper' yet: named, not applied, nothing blocks
    assert report['valid'] and report['quarantine'][0]['waits'] == ['paper'] and report['quarantine'][0]['author'] == 'researcher'
    assert any(a['location'] == str(path) and 'relations' in a['message'] and '`edges`' in a['message'] for a in report['advice'])
    assert 'p-new' not in json.loads(publication(family, 'reader-private').files()['graph.json'])['people']
    edit(family, str(path.relative_to(family.root)), lambda p: p.update(sources={'paper': {'kind': 'home-paper', 'record': 'doc-helena-baptism'}}))
    link = {'id': 'possible-origin', 'from': 'p-amaro', 'to': 'p-new', 'type': 'possible_ancestor', 'weight': .4, 'missing': 2}
    edit(family, 'tree/evidence.json', lambda e: e.setdefault('associations', []).append(link))
    family.path('associations').write_text(json.dumps([link, link | {'id': 'another-origin', 'from': 'p-rosa'}]), encoding='utf-8')
    graph = json.loads(publication(family, 'reader-private').files()['graph.json'])
    assert sorted(e['from'] for e in graph['associations'] if e.get('to') == 'p-new') == ['p-amaro', 'p-rosa']
    added = next(f for f in graph['families'] if f['id'] == union['id'])
    assert check(family)['valid'] and 'p-new' in graph['people'] and added['weight'] == .4 and added['basis'] == union['basis'] and added['provenance'] == ['paper'] and not any(e['parent'] == 'p-new' for e in graph['edges'])
    edit(family, str(path.relative_to(family.root)), lambda p: p.pop('sources'))  # shown kinship lost: an error
    for _ in range(2):
        report = check(family)
        assert not report['valid'] and any(str(path) == e['location'] and all(s in e['message'] for s in ('families[0]', 'paper', 'applied before')) for e in report['errors'])
    for publish in (lambda: build(family, view='working'), lambda: publication(family, 'reader-private')):
        with pytest.raises(ValueError, match='paper'):
            publish()


def test_f2_record_subject_cannot_be_omitted(family):
    from familiar.reader.documents import _local_sources
    def telling(graph):
        graph['sources']['voice'] = {'id': 'voice', 'kind': 'memory', 'text': 'A private telling'}
    assert 'A private telling' not in json.dumps(publication(family, 'tree', tree_enrich=telling, for_review=True).data())
    record = family.path('records') / 'clip.json'
    def sheet(private, *, subjects, complete, weight=None):
        case = json.loads(Path(__file__).with_name('fixtures').joinpath('document-context.json').read_bytes())
        record.write_text(json.dumps(case['record'] | {'type': 'census', 'subjects': subjects, 'subjects_complete': complete}), encoding='utf-8')
        graph = case['graph']
        if weight is not None:
            graph['edges'][0].update(sources=['clip'], weight=weight)
        shown = restrict_graph(family, graph, host_private=private)
        pages, _ = _local_sources(family, shown, {}, host_private=private)
        records = shown['feeds'][0]['chapters'][0]['records']
        assert records[-1]['read'] == case['record']['fields']['place'] and (len(records) == 2) == bool(pages)
        assert ('both witnesses' in str(shown['people']['p-amaro']['notes'])) == bool(pages)
        person = shown['people']['p-amaro']
        assert person['name'] == case['record']['fields']['fate']
        assert person['facts'][0]['text'] == ('missing in action; «both witnesses beside»' if pages else 'missing in action; «…»')
        assert {sid: 'text' in shown['sources'][sid] for sid in ('son', 'voice')} == {'son': private, 'voice': private}
        game = shown['feeds'][0]['chapters'][0].get('game', {})
        assert bool(game.get('truth', {}).get('record')) == (private and bool(pages))
        return bool(pages)
    assert sheet(False, subjects=['p-amaro'], complete=True, weight=.29)
    assert not sheet(False, subjects=['p-amaro'], complete=False)
    assert not sheet(False, subjects=['p-amaro'], complete=True, weight=.30)
    assert sheet(True, subjects=['p-amaro'], complete=False, weight=.30)
    with pytest.raises(ValueError, match='subjects disagree'):
        sheet(False, subjects=['p-daniel'], complete=True)


@pytest.mark.full
@pytest.mark.parametrize('scenario', ['historical', 'citation', 'same'])
def test_only_recorded_events_open_a_card(family, scenario):
    fixture = Path(__file__).with_name('fixtures').joinpath('parent-life.json').read_text(encoding='utf-8')
    case = json.loads(fixture.replace('RECENT', str(date.today().year - 60)).replace('OLDER', str(date.today().year - 90)))[scenario]
    edit(family, 'tree/snapshot/people.json', lambda g: g.update(people=[p for p in g['people'] if p['id'] not in case['expected']] + case['people']))
    edit(family, 'tree/evidence.json', lambda g: g['edges'].extend(case['edges']))
    if archive := case.get('archive_source'):
        edit(family, 'tree/evidence.json', lambda g: next(s for s in g['sources'] if s['id'] == archive).update(kind='archive-record'))
    edit(family, 'records/home/doc-helena-baptism.json', lambda r: r.update(case['record']))
    edit(family, 'family/amendments/walter-death.json', lambda p: p.update(weight=1, state='confirmed'))
    family.path('identity_decisions').write_text(json.dumps({'merges': case.get('merges', [])}), encoding='utf-8')
    for private in (False, True):
        people = _build(family, family_display=private)['people']
        assert {p: people[p]['life_assessment']['status'] for p in case['expected']} == {p: modes[int(private)] for p, modes in case['expected'].items()}
        if 'sealed_living' in case:
            graph = json.loads(publication(family, 'reader-private' if private else 'reader', for_review=True).files()['graph.json'])
            shown = next(p for p in graph['people'].values() if p['name'] == people['p-citer']['name'])
            expected = case.get('home_living', case['sealed_living']) if private else case['sealed_living']
            assert shown.get('living') is expected
            if not private:
                assert not shown.get('events') and not shown.get('identityHistory')
    if scenario == 'same':
        assert graph['identityAliases']['p-named'] == 'p-citer' and not graph.get('presentationAliases')
        assert [e['weight'] for e in graph['edges'] if 'p-citer' in (e['parent'], e['child'])] == [.5, .99]
        edit(family, 'tree/snapshot/people.json', lambda g: [
            p.update(events=[{'type': 'birth', 'date': '1880'}]) for p in g['people'] if p['id'] in {'p-citer', 'p-named'}])
        edit(family, 'tree/identity-decisions.json', lambda g: g['merges'][0].update(birth='unknown'))
        projected = publication(family, 'tree', for_review=True).data()['people']['p-citer']
        assert projected['living'] is False
        reader = json.loads(publication(family, 'reader', for_review=True).files()['graph.json'])
        assert reader['people']['p-citer']['cardPresentation']['birth'] == '1880'
        decision = case['merges'][0] | {'status': 'probable', 'weight': .45}
        family.path('identity_decisions').write_text(json.dumps({'merges': [decision]}), encoding='utf-8')
        paper = 'doc-candidate'
        edit(family, 'tree/evidence.json', lambda g: g['sources'].append({'id': paper, 'kind': 'home-paper', 'record': paper}))
        edit(family, 'tree/snapshot/people.json', lambda g: next(p for p in g['people'] if p['id'] == 'p-named').update(
            living=False, events=[{'type': 'birth', 'date': 'ABT 1890'}, {'type': 'baptism', 'date': '1891', 'provenance': [paper]}]))
        edit(family, 'tree/snapshot/people.json', lambda g: next(p for p in g['people'] if p['id'] == 'p-citer').update(living=False))
        for protected in (False, True):
            edit(family, 'family/privacy.json', lambda row: row.update(living=['p-named'] if protected else []))
            (family.path('records') / f'home/{paper}.json').write_text(json.dumps(case['candidate_paper'] | {'privacy': 'living-possible' if protected else 'dead'}), encoding='utf-8')
            graph = json.loads(publication(family, 'reader-private').files()['graph.json'])
            match, = graph['people']['p-citer']['probableIdentities']
            assert 'p-named' not in graph['people'] and graph['presentationAliases'] == {'p-named': 'p-citer'}
            assert match['weight'] == .45 and match['card']['birth'] == 'ABT 1890'
            assert paper in match['card']['papers'] and graph['sources'][paper].get('asset')



@pytest.mark.full
def test_only_visible_amendments_leave_the_inbox(family):
    path = 'family/amendments/walter-death.json'
    literal = json.loads((family.root / path).read_bytes())['basis']
    assert literal.encode() in publication(family, 'reader-private').files()['graph.json']
    edit(family, 'records/home/doc-helena-baptism.json', lambda row: row.update(privacy='living-possible'))
    for state in ('declined', 'proposed'):
        edit(family, path, lambda row: row.update(state=state, weight=1, sources=['doc-helena-baptism']))
        assert (literal.encode() in publication(family, 'reader-private').files()['graph.json']) == (state == 'proposed')


@pytest.mark.full
def test_photo_treatment_stays_local_for_living_subject(family, monkeypatch):
    media = family.path('media')
    samples = json.loads((Path(__file__).with_name('fixtures') / 'portraits.json').read_bytes())

    def photo(name, size):
        path = media / name
        Image.new('RGB', size).save(path)
        row = dict(samples['registration'], id=path.stem, file=name, export=name, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        edit(family, 'media/manifest.json', lambda manifest: manifest['assets'].append(row))

    for name in ('original.png', 'treated.png'):
        photo(name, (12, 16))
    original = samples['treatment']
    graph = {'people': {}, 'feeds': [{'id': 'story', 'chapters': [{'id': 'face', 'figures': [original]}]}]}
    for private in (False, True):
        shown = scan(family, restrict_graph(family, copy.deepcopy(graph), host_private=private), 'graph', host_private=private)
        assert bool(shown['feeds'][0]['chapters'][0]['figures']) == private
    from familiar.instance.subjects import attribute_documents, photo_pair
    period = dict(original, kind='period-picture', record='rec-santa-ludovina-1921-14', subjects=[])
    direct = dict(period.pop('ours'), orig=period)
    graph['feeds'][0]['chapters'][0].update(people=['p-daniel'], figures=[direct])
    with pytest.raises(ValueError, match='cannot change original subjects or record'):
        photo_pair(family, dict(direct, subjects=['p-daniel']))
    attribute_documents(family, graph)
    photo_pair(family, direct)
    assert 'p-amaro' in direct['subjects'] and 'p-daniel' not in direct['subjects'] and direct['record'] == period['record']
    graph['feeds'][0]['chapters'][0].pop('people')
    from familiar.instance.restorations import preserve
    original = json.loads((Path(__file__).parents[2] / 'forms/photo-restoration.json').read_bytes())
    original.update(asset='/original.png', subjects=['p-amaro'])
    for i, version in enumerate(original['ours']['versions']):
        photo(f'v{i}.png', (24, 32))
        version.update(asset=f'/v{i}.png'); version['recipe'].update(original_asset='/original.png', crop=[0, 0, 12, 16], original_sha256=hashlib.sha256((family.path('media') / 'original.png').read_bytes()).hexdigest(), sha256=hashlib.sha256((family.path('media') / f'v{i}.png').read_bytes()).hexdigest())
    graph['feeds'][0]['chapters'][0]['figures'] = [original]
    for private in (False, True):
        pair = scan(family, restrict_graph(family, copy.deepcopy(graph), host_private=private), 'graph', host_private=private)['feeds'][0]['chapters'][0]['figures'][0]
        assert pair['ours']['asset'] == '/v0.png' and pair['ours']['orig']['asset'] == '/original.png' and len(pair['ours']['versions']) == 2
        for broken in ({'kind': 'photo-restoration'}, dict(original, ours=dict(original['ours'], versions=[]))):
            with pytest.raises(ValueError, match='original|recipe'): scan(family, {'people': {'p-amaro': {'id': 'p-amaro', 'illustrations': [broken]}}}, 'graph', host_private=private)
    with pytest.raises(ValueError, match='append-only'): preserve(original, dict(original, ours=dict(original['ours'], versions=[])))
    portrait_graph = samples['placed']
    portrait_graph['people']['p-amaro']['portrait'] = original
    portrait_graph['feeds'][0]['chapters'][0]['picture'] = {k: v for k, v in original.items() if k != 'ours'}
    other = copy.deepcopy(original) | {'subjects': ['p-rosa']}
    other['ours']['primary'] = 'v1-side'
    portrait_graph['people']['p-rosa'] = {'id': 'p-rosa', 'portrait': other}
    for private in (False, True):
        projected = scan(family, restrict_graph(family, copy.deepcopy(portrait_graph), host_private=private),
                         'graph', host_private=private)
        card = projected['people']['p-amaro']['portrait']
        assert card['ours']['orig']['asset'] == '/original.png'
        chapter = projected['feeds'][0]['chapters'][0]
        assert chapter['picture']['ours']['asset'] == chapter['figures'][0]['ours']['asset'] == card['ours']['asset']
        assert chapter['figures'][0]['caption'] == 'Placement caption'
        assert chapter['figures'][0]['portraits'][0]['ours']['orig']['subjects'] == ['p-rosa']
    with pytest.raises(ValueError, match='person on the card'):
        restrict_graph(family, {'people': {'p-rosa': {'id': 'p-rosa', 'portrait': copy.deepcopy(original)}}},
                       host_private=True)
    frame = family.path('records') / 'invented-period-frame.json'
    period = dict(original, kind='period-picture', record=frame.stem, subjects=[], unidentified_people=True)
    graph['feeds'][0]['chapters'][0]['figures'] = [period]
    record = samples['period_source'] | {'id': frame.stem}
    frame.write_text(json.dumps(record), encoding='utf-8')
    shown = scan(family, restrict_graph(family, copy.deepcopy(graph)), 'graph')
    assert shown['feeds'][0]['chapters'][0]['figures'][0]['ours']['orig']['subjects'] == []
    for change, error in (({'date': str(date.today().year)}, 'capture date'),
                          ({'privacy': 'living-possible'}, 'protected original'),
                          ({'subjects': ['p-daniel']}, 'deceased')):
        frame.write_text(json.dumps(record | change), encoding='utf-8')
        for private in (False, True):
            with pytest.raises(ValueError, match=error):
                restrict_graph(family, copy.deepcopy(graph), host_private=private)
    graph['feeds'][0]['chapters'][0]['figures'] = [original]
    from familiar.checks.engine import _known_people
    known = _known_people(family)
    for subject, status in (('p-daniel', 'living'), ('p-amaro', 'unknown')):
        original['subjects'] = [subject]; known[subject]['life_assessment'] = {'status': status}
        monkeypatch.setattr('familiar.checks.engine._known_people', lambda _, **kwargs: known)
        for private in (False, True):
            with pytest.raises(ValueError, match='deceased'): restrict_graph(family, copy.deepcopy(graph), host_private=private)


@pytest.mark.full
def test_living_portrait_stays_in_family_view(tmp_path):
    from shutil import copytree

    demo = Instance(copytree(Path(__file__).parents[2] / 'demo', tmp_path / 'demo'))
    family = publication(demo, 'reader-private').files()
    pair = json.loads(family['graph.json'])['people']['p-daniel']['portrait']
    assets = {pair['asset'][1:], pair['ours']['asset'][1:]}
    assert assets <= family.keys() and not assets & publication(demo, 'reader', for_review=True).files().keys()


@pytest.mark.full
def test_f3_public_name_and_kinship_and_private_address_exclusion(family):
    family.path('edition').parent.mkdir(exist_ok=True)
    family.path('edition').write_text(json.dumps({'people': {p: {'story': {'en': 'A card story.'}} for p in ['p-amaro', 'p-daniel']}}), encoding='utf-8')
    edit(family, 'tree/snapshot/people.json', lambda p: p['people'][-1].update(living=None,
        events=[{'type': kind, 'date': str(date.today().year - 75), 'place': 'Private town', 'provenance': ['host']} for kind in ('birth', 'residence')]))
    source = {'people': {pid: {'id': pid, 'name': 'Example', 'events': [{'type': kind, 'date': '2011', 'place': 'Private town'} for kind in ('birth', 'residence')]} for pid in ('p-amaro', 'p-daniel')}}
    shown = restrict_graph(family, copy.deepcopy(source))['people']
    assert shown['p-amaro']['story']['en'] == 'A card story.' and 'story' not in shown['p-daniel'] and (not shown['p-daniel']['events'])
    edit(family, 'feeds/ferrolho/feed.json', lambda f: f['persons'].update(DANIEL='p-daniel'))
    edit(family, 'feeds/ferrolho/chapters.json', lambda cs: cs[0].update(people=['AMARO', 'DANIEL'], prose={'text': [{'people': ['p-amaro'], 'text': 'The public story.'}, {'people': ['p-daniel'], 'text': 'Private detail.', 'otherwise': {'people': ['p-amaro'], 'text': 'The public story continues.'}}, {'people': ['p-daniel'], 'text': 'Another private detail.', 'otherwise': {'people': ['p-daniel'], 'text': 'A private alternative.'}}]}, places=[{'name': 'Public village', 'people': ['p-amaro']}, {'name': 'Private place', 'people': ['p-daniel']}]))
    chapter = publication(family, 'feeds').data()[0]['chapters'][0]
    assert chapter['text']['en'] == 'The public story.\n\nThe public story continues.'
    assert [p['name']['en'] for p in chapter['places']] == ['Public village']
    capture = family.path('originals') / 'fictional-paper.png'
    capture.parent.mkdir(exist_ok=True)
    Image.new('RGB', (2200, 400)).save(capture)
    family = Instance(family.root, host_paths={str(family.root): {'originals': str(family.root.parent / 'host-archive')}})
    edit(family, 'records/home/doc-helena-baptism.json', lambda r: r.update(
        subjects=[{'person': 'p-daniel', 'role': 'child', 'written': 'Invented child'}], source={'kind': 'home', 'holder': 'host', 'locator': capture.relative_to(family.root).as_posix() + '; whole sheet'}))
    private = publication(family, 'reader-private')
    graph = json.loads(private.files()['graph.json'])
    assert [e['type'] for e in graph['people']['p-daniel']['events']] == ['birth']
    assert 'Private detail.' in graph['feeds'][0]['chapters'][0]['text']['en']
    assert graph['sources']['doc-helena-baptism']['asset'][1:] in private.files()
    with pytest.raises(ValueError, match='not for publication or clean release'):
        publish(family, family.root / 'rejected', private)
    edit(family, 'family/privacy.json', lambda p: p.update(living=[]))
    files = publication(family, 'reader-private').files()
    scan = json.loads(files['graph.json'])['sources']['doc-helena-baptism']['image'][1:]
    assert scan in files and json.loads(files['bundle.json'])['files'][scan]['source_sha256'] == hashlib.sha256(capture.read_bytes()).hexdigest()
    for target, alias, flag in [('p-modern', 'p-amaro', {}), ('p-amaro', 'p-modern', {}), ('p-modern', 'p-amaro', {'living': True}), ('p-amaro', 'p-modern', {'living': True})]:
        edit(family, 'tree/snapshot/people.json', lambda p: p.update(people=[r for r in p['people'] if r['id'] != 'p-modern'] + [dict(id='p-modern', name='Invented', events=[{'type': 'birth', 'date': '1810' if flag else '1990'}], **flag)]))
        family.path('identity_decisions').write_text(json.dumps({'merges': [dict(canonical=target, alias=alias, status='accepted_family_confirmation', sources=['doc-helena-baptism'], name='Invented', summary='Duplicate', birth='1990')]}), encoding='utf-8')
        shown = restrict_graph(family, {'identityAliases': {alias: target}, 'people': {target: {'id': target, 'name': 'Invented', 'facts': [{'text': 'PRIVATE MERGED FACT'}]}, 'p-daniel': {'id': 'p-daniel'}}})
        assert 'PRIVATE MERGED FACT' not in json.dumps(shown)


@pytest.mark.full
def test_life_decision_scope(family):
    ident = 'p-daniel'
    edit(family, 'tree/snapshot/people.json', lambda g: next(p for p in g['people'] if p['id'] == ident).update(
        living=None, events=[{'type': 'birth', 'date': str(date.today().year - 70)}]))
    decision = {'person': ident, 'status': 'dead', 'by': 'host', 'at': '2025-01-01'}
    for scope, basis in [('home', 'Family age judgement'), ('everywhere', 'Recorded death')]:
        family.path('privacy').write_text(json.dumps({'life_decisions': [decision | {'scope': scope, 'basis': basis}]}), encoding='utf-8')
        assert _build(family, family_display=True)['people'][ident]['life_assessment']['status'] == 'dead'
        graph = publication(family, 'reader', for_review=True).files()['graph.json']
        assert (ident.encode() in graph) is (scope == 'everywhere')


@pytest.mark.full
def test_f4_acceptance_requires_auditable_strong_grounds(family):
    fact = {'text': 'An invented conclusion', 'status': 'accepted', 'accepted': True,
            'weight': .9, 'sources': ['memory-name'], 'basis': 'A record', 'decision': 'Compared'}
    edit(family, 'feeds/ferrolho/chapters.json', lambda cs: cs[0].setdefault('facts', []).append(fact))
    assert not evaluate(family)['blocked']
    edit(family, 'feeds/ferrolho/chapters.json', lambda cs: cs[0]['facts'][-1].update(weight=.05, status='possible'))
    assert evaluate(family)['blocked']


@pytest.mark.full
def test_f5_undeclared_reader_fields_stay_private(family, monkeypatch, capsys):
    row = {'id': 'fictional-letter', 'text': 'PRIVATE LETTER'}
    shown = scan(family, {'correspondence': row, 'people': {'p-amaro': {'id': 'p-amaro', 'name': 'Example', 'author': 'SECRET'}}}, 'graph')
    assert shown['people']['p-amaro']['name'] == 'Example' and all(word not in json.dumps(shown) for word in ('SECRET', 'PRIVATE LETTER'))
    import contextlib, io, subprocess, sys, textwrap
    from types import SimpleNamespace as NS
    from familiar.desk import aws
    from familiar.desk.build import hosted_files
    files = {'desk/correspondence.html': b'PRIVATE LETTER', 'index.html': b'<a data-desk-label="nav_correspondence" href="/desk/correspondence.html">Letters</a>', 'desk/feedback.json': b'{"private":{"reply":"PRIVATE LETTER"}}'}
    shared = hosted_files(files, personal=False)
    assert 'desk/correspondence.html' not in shared and b'correspondence.html' not in shared['index.html'] and b'PRIVATE LETTER' not in b''.join(shared.values())
    private = {'schema_version': 1, 'kind': 'correspondence_reply', 'id': '11111111-1111-4111-8111-111111111111', 'subject': row['id'], 'text': 'PRIVATE LETTER', 'page': '/desk/correspondence.html'}
    s3 = NS(get_paginator=lambda _: NS(paginate=lambda **kw: [{'Contents': [{'Key': 'private'}, {'Key': 'ordinary'}]}]),
            get_object=lambda **kw: {'Body': io.BytesIO(json.dumps(private if kw['Key'] == 'private' else {'subject': row['id'], 'text': 'Ordinary'}).encode())})
    monkeypatch.setitem(sys.modules, 'boto3', NS(client=lambda _: s3))
    monkeypatch.setitem(sys.modules, 'botocore.exceptions', NS(ClientError=RuntimeError))
    monkeypatch.setenv('BUCKET', 'fictional')
    block = aws.shared_template().split('ZipFile: |', 1)[1].split('\n  FeedbackUrl:', 1)[0]
    runtime = {}; exec(textwrap.dedent(block), runtime)
    event = {'rawPath': '/api/feedback', 'requestContext': {'http': {'method': 'POST'}}, 'headers': {'content-type': 'application/json'}, 'body': json.dumps(private | {'sender': {'role': 'owner', 'sub': 'spoofed'}})}
    assert runtime['handler'](event, None)['statusCode'] == 403
    assert runtime['handler'](event | {'body': json.dumps(private | {'page': '/', 'kind': 'confirm', 'subject': 'amendment:example'})}, None)['statusCode'] == 403
    event.update(requestContext={'http': {'method': 'GET'}}, queryStringParameters={'subject': row['id']})
    assert json.loads(runtime['handler'](event, None)['body']) == {'items': [{'subject': row['id'], 'text': 'Ordinary'}]}
    state = {'login': 'test', 'password': 'fictional', 'login_mode': 'personal', 'stack_id': 'test', 'bucket': 'test', 'distribution': 'test', 'url': 'https://test.invalid'}
    stack = {'StackId': 'test', 'StackStatus': 'UPDATE_COMPLETE', 'Outputs': [{'OutputKey': k, 'OutputValue': 'https://test.invalid' if k in ('Url', 'FeedbackUrl') else 'test'} for k in ('Bucket', 'Distribution', 'Url', 'FeedbackUrl')]}
    family.config['publication'] = {'target': 'aws'}
    secret = family.root / '.secrets/desk.txt'; secret.parent.mkdir(exist_ok=True)
    (family.root / '.gitignore').write_text('.secrets/\n'); secret.write_text(json.dumps(state))
    for name, value in {'_target': lambda _: ('familiar-test', 'test'), '_stack': lambda _: stack, '_anonymous': lambda _: None}.items():
        monkeypatch.setattr(aws, name, value)
    monkeypatch.setattr('familiar.instance.writer.desk_upload', lambda *a, **kw: contextlib.nullcontext((family.root, 0)))
    calls = []; waiting = [True]; lost = [True]
    def cloud(instance, *args, **kw):
        calls.append(args[:2])
        if args[:2] == ('cloudfront', 'wait') and waiting[0]: raise RuntimeError('CDN pending')
        if args[:2] == ('cloudformation', 'update-stack') and lost[0]: lost[0] = False; raise RuntimeError('response lost')
        return {'Invalidation': {'Id': 'test'}}
    monkeypatch.setattr(aws, '_aws', cloud)
    with pytest.raises(RuntimeError, match='Shared login was not opened'): aws.provision(family)
    assert ('cloudformation', 'update-stack') not in calls and json.loads(secret.read_bytes())['login_mode'] == 'personal'
    calls.clear(); waiting[0] = False
    with pytest.raises(RuntimeError, match='response lost'): aws.provision(family)
    assert calls == [('s3', 'sync'), ('cloudfront', 'create-invalidation'), ('cloudfront', 'wait'), ('cloudformation', 'update-stack')]
    calls.clear(); aws.provision(family)
    assert calls == [('cloudformation', 'update-stack')] and not family._inside('.state/desk-transition.json').exists()
    with (family.root / 'familiar.toml').open('a', encoding='utf-8') as config: config.write('\n[publication]\ntarget="aws"\n')
    with pytest.raises(ValueError, match='stale'): aws._upload(family, state, personal=True)
    result = subprocess.run(['node', str(Path(__file__).with_name('fixtures') / 'desk-edge.cjs')], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.full
def test_f6_reconstruction_cannot_be_a_portrait(family):
    pictures = 'feeds/ferrolho/pictures.json'
    key = 'ferrolho-name-door-bolt'
    edit(family, pictures, lambda p: p[key].update(
        kind='generated-reconstruction', reconstruction=True, subjects=['p-amaro']))
    assert not evaluate(family)['blocked']
    edit(family, pictures, lambda p: p[key].update(role='portrait'))
    assert evaluate(family)['blocked']


def test_f7_not_found_requires_read_coverage(family):
    path = family.path('searches') / 'searches.jsonl'
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    rows[-1]['coverage']['read'] = 0
    path.write_text('\n'.join(json.dumps(row) for row in rows), encoding='utf-8')
    assert not check(family, paths=['searches/searches.jsonl'])['valid']
    rows[-1].update(result_state='access-gap', meaning='access-gap')
    path.write_text('\n'.join(json.dumps(row) for row in rows), encoding='utf-8')
    assert check(family, paths=['searches/searches.jsonl'])['valid']


def test_f8_review_binds_exact_bytes(family, tmp_path):
    birthday = '1980-04-17'
    location = 'feeds/ferrolho/chapters.json'
    edit(family, location, lambda cs: cs[1]['records'][0].update(title='Private paper of Cinderquill dated ' + birthday))
    material = publication(family, 'feeds', for_review=True)
    assert material.manifest['state'] == 'preview'
    ticket = review_ticket(material)
    with pytest.raises(ValueError, match='reviewer'):
        attest(family, 'feeds', reviewer='writer', author='writer', ticket=ticket)
    attest(family, 'feeds', reviewer='reader', author='writer', ticket=ticket)
    out = tmp_path / 'checked'
    publish(family, out, publication(family, 'feeds'))
    packet = read_generation(family, out)
    assert json.loads(packet['status.json'])['ferrolho']['output']['state'] == 'clean'
    assert all(birthday.encode() not in raw for raw in packet.values())
    (generation(family, out) / 'feeds.json').write_bytes(packet['feeds.json'] + b' ')
    with pytest.raises(ValueError, match='generation changed during read'):
        read_generation(family, out)
    edit(family, location, lambda cs: cs[0]['prose']['text'][0].update(text='Edited while reading'))
    with pytest.raises(ValueError, match='review material changed .*ferrolho-name'):
        attest(family, 'feeds', reviewer='reader', author='writer', ticket=ticket)
    edit(family, location, lambda cs: cs[0]['prose']['text'][0].update(
        text='Copied wording: seventeenth of April nineteen eighty.'))
    with pytest.raises(ValueError, match=r'feeds\.json contains wording from a withheld paper'):
        publication(family, 'feeds', for_review=True)


def test_f9_trust_mode_cannot_be_changed(family):
    assert not evaluate(family)['blocked']
    path = family.root / 'familiar.toml'
    path.write_text(path.read_text(encoding='utf-8') + '\n[modes]\n"TRUST-06"="off"\n', encoding='utf-8')
    verdict = evaluate(family)
    assert verdict['blocked']
    assert any('trust' in f['message'].lower() and 'cannot' in f['message'].lower() for f in verdict['findings'])


@pytest.mark.full
def test_private_display_is_independent_of_unreferenced_drafts(family, tmp_path, monkeypatch):
    from familiar.reader import graph
    from familiar.reader.export import export
    original = graph._assemble
    edit(family, 'tree/evidence.json', lambda e: e['sources'].append({
        'id': 'absent-scan', 'kind': 'archive-record', 'record': 'doc-helena-baptism',
        'local': 'new-scan.png', 'subjects': ['p-helena']}))
    draft = family.path('records') / 'unfinished.json'
    def changing(*args, **kwargs):
        family.path('captures').mkdir(exist_ok=True)
        (family.path('captures') / 'collecting.html').write_bytes(b'Unreferenced raw capture')
        draft.write_text('{"unfinished":', encoding='utf-8')
        (family.path('searches') / 'unfinished.jsonl').write_text('{', encoding='utf-8')
        return original(*args, **kwargs)
    monkeypatch.setattr(graph, '_assemble', changing)
    out = tmp_path / 'private'
    export(family, out, host_private=True)
    files, watch, before = checked_snapshot(family, out)
    assert 'unfinished' not in files['graph.json'].decode()
    draft.write_text('{"another unfinished":', encoding='utf-8')
    assert watch.stamp() == before
    assert read_generation(family, out) == files
    report = _forms(family)
    assert report['valid'] and report['research_in_progress']['count']
    assert not check(family, paths=['searches/unfinished.jsonl'])['valid']
    edit(family, 'versions/rosa-birthplace.json', lambda v: v['versions'][0]['for'][0].update(sources=['unfinished']))
    assert not _forms(family)['valid']
    (family.root / 'new-scan.png').write_bytes(b'A newly saved original')
    assert watch.stamp() != before
    with pytest.raises(ValueError, match='inputs changed'):
        read_generation(family, out)
