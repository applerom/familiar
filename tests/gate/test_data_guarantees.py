import copy
import hashlib
import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from PIL import Image

from familiar.cli import main
from familiar.feeds import translations
from familiar.feeds.builder import context
from familiar.feeds.strip_attribution import carry_attribution
from familiar.feeds.studio import activity, picture
from familiar.instance.gate import evaluate, publication
from familiar.instance.model import Instance
from familiar.instance.narrative import restrict_feed
from familiar.instance.publication import private_graph, restrict_graph, scan
from familiar.instance.review import attest, review_ticket
from familiar.instance.validation import _forms, check
from familiar.instance.writer import checked_snapshot, generation, mutate, publish, read_generation, write_edition
from familiar.research.delivery import archive_workshop_note, contribute, document, restore_workshop_note
from familiar.research.packet import _packet
from familiar.tree.birth_guess import guesses
from familiar.tree.builder import _build, build
from familiar.tree.contributions import _merge_contributions


def test_adopted_locator_chain_is_checked_on_write_and_on_cached_verdict(family, monkeypatch):
    from familiar.instance import validation
    from familiar.instance.writer import encode

    rows = json.loads(Path(__file__).with_name('fixtures').joinpath('adopted-locators.json').read_bytes())
    evidence = family.path('evidence')
    before = evidence.read_bytes()
    adopted = json.loads(before)
    adopted['sources'].append({'id': 'index-first', 'kind': 'index-entry', 'record': 'index-first'})
    captures = (family.root / 'captures/index.txt', family.path('originals') / 'second.txt')
    for path in captures:
        path.parent.mkdir(parents=True, exist_ok=True)
    captures[0].touch()
    for row in rows:
        (family.path('records') / (row['id'] + '.json')).write_bytes(encode(row))
    with pytest.raises(validation.InvalidChanges, match='archive:second.txt'):
        mutate(family, {evidence: encode(adopted)})
    assert evidence.read_bytes() == before
    captures[1].touch()
    mutate(family, {evidence: encode(adopted)})

    monkeypatch.setattr(validation, 'snapshot_key', lambda _: 'unchanged-tree')
    assert validation.check(family)['valid']
    assert validation.check(family).get('verdict_cache') == 'reused'
    for path, row in zip(captures, rows, strict=True):
        path.unlink()
        verdict = validation.check(family)
        assert not verdict['valid'] and any(row['saved_result'] in item['message'] for item in verdict['errors'])
        path.touch()
        assert validation.check(family)['valid']


def edit(family, relative, change):
    path = family.root / relative; value = json.loads(path.read_text(encoding='utf-8')); change(value); path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')


def test_story_save_refuses_a_competing_edit(family):
    path, args = family.path('edition'), ['--root', str(family.root), 'tree', 'story', 'set']
    assert main(args + ['p-amaro', 'en', '--text', 'Amaro went to sea.']) == 0
    stale = path.read_bytes()
    assert main(args + ['p-walter', 'en', '--text', 'Walter tended the garden.']) == 0
    with pytest.raises(ValueError, match='changed before mutation'): write_edition(family, path, json.loads(stale), stale)
    assert json.loads(path.read_bytes())['people'].keys() == {'p-amaro', 'p-walter'}


@pytest.mark.full
def test_draft_frames_stay_home(family):
    with pytest.raises(ValueError, match='kind=drawing.*ratio=3:2'): picture('placeholder | kind=map | ratio=3:2 | says=The harbour', 'L:')
    edit(family, 'feeds/ferrolho/chapters.json', lambda chapters: chapters[0]['flow'].append({'after': 1, 'placeholder': {'kind': 'drawing', 'ratio': [4, 3], 'says': 'The island and its harbour'}}))
    for kind in ('feeds', 'reader'):
        with pytest.raises(ValueError, match='home-only.*ferrolho/ferrolho-name'): publication(family, kind, for_review=True)


def import_strips(family, out, case):
    folder = family.path('feeds') / 'ferrolho/studio/chapters'
    for name, lines in case['strips'].items(): (folder / name).write_text('\n'.join(lines) + '\n', encoding='utf-8')
    assert main(['--root', str(family.root), 'feed', 'chapters', 'ferrolho', '--out', str(out)]) == 0
    return json.loads((out / 'chapters.json').read_bytes())


def test_new_studio_pages_use_their_own_scope(family, tmp_path):
    case = json.loads((Path(__file__).with_name('fixtures') / 'chapter-disclosure.json').read_bytes())['new']
    for chapter in import_strips(family, tmp_path / 'imported', case)[3:]:
        scope = case['scope'][chapter['id']]
        assert chapter['people'] == scope['people']
        for blocks in chapter['prose'].values():
            assert all(b['people'] == scope['people'] and b.get('sources', []) == scope['sources'] for b in blocks)


def test_edited_paragraph_keeps_page_scope(family, tmp_path):
    case = json.loads((Path(__file__).with_name('fixtures') / 'chapter-disclosure.json').read_bytes())['rewrites']
    edit(family, 'feeds/ferrolho/chapters.json', lambda cs: cs[0]['prose']['text'][0].update(case['installed']))
    edit(family, 'feeds/ferrolho/chapters.json', lambda cs: cs[0]['prose'].update(more=case['refined']))
    first, _, _, chapter = import_strips(family, tmp_path / 'imported', case)
    assert first['prose']['more'] == case['refined']
    local, moved, named, collective = chapter['prose']['text']
    assert all(b['people'] == ['p-walter'] and not b.get('sources') for b in (local, collective))
    assert moved['people'] == ['p-daniel', 'p-walter'] and moved['sources'] == case['installed']['sources']
    assert named['people'] == ['p-daniel', 'p-walter'] and not named.get('sources')
    chapter['_prose'] = {'text': [{**block, 'text': {'en': block['text']}} for block in (local, moved, named)]}
    assert restrict_feed(family, {'id': 'ferrolho', 'chapters': [chapter]})['chapters'][0]['text']['en'] == local['text']


def test_each_language_keeps_its_own_source():
    token = context.set(NS(source_language='en', languages=['en', 'pl', 'sv']))
    try:
        row = {'a:text': {'pl': 'nowy', 'sv': 'gammal', '_source': 'old', '_from': {'pl': 'new'}}}
        assert translations.apply([('a:text', {'en': 'new'})], row) == {('a:text', 'sv')}
    finally:
        context.reset(token)


def test_corrected_word_brings_no_strangers():
    def page(pid, text, *, cast=(), **scope):
        return {'id': pid, 'people': list(cast), 'prose': {'more': [{'text': text, **scope}]}}
    before = 'The Pikes led the guests through several rooms to the old kitchen.'
    old = {'north': page('north', before, people=['north']), 'south': page('south', 'Daniel Pike kept the books.', cast=['south'], people=['south'])}
    new = [page('north', before.replace('guests', 'Danish guests')), page('south', 'Daniel Pike kept the books.')]
    carry_attribution(old, new, {}, {}, 'en', [], declared={}, read_record=None, known_people=lambda: {'south': {'name': 'Daniel Pike'}})
    assert [p['people'] for p in new] == [['north'], ['south']]


def test_studio_reports_all_record_ids_left_in_more(family, capsys, tmp_path):
    refs = ('rec-santa-ludovina-1921-14', 'a-second-fictional-record')
    (family.path('records') / (refs[1] + '.json')).write_text('{}', encoding='utf-8')
    studio = family.path('feeds') / 'ferrolho/studio/chapters'
    for path, ref in zip(sorted(studio.glob('*.md')), refs):
        before = path.read_text(encoding='utf-8').partition('\nMORE:')[0]
        path.write_text(f'{before}\nMORE:\nSee {ref}.\n', encoding='utf-8')
    out = tmp_path / 'compiled'
    assert main(['--root', str(family.root), 'feed', 'chapters', 'ferrolho', '--out', str(out)]) == 2
    error = capsys.readouterr().err
    assert all(ref in error for ref in refs) and error.count('internal record IDs') == 1, error
    assert not out.exists()


def test_chapters_keeps_pictures_named_elsewhere(family, capsys):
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
    assert all(result[key] == row for key, row in added.items() if key != 'unused')
    assert 'unused' not in result and 'Removed unreferenced pictures: unused' in capsys.readouterr().out


@pytest.mark.full
def test_play_in_flow(family):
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
    card = {'name': 'Amaro Ferrolho', 'events': [{'type': 'birth', 'date': '1898', 'place': 'Quarry Bend'}]}
    pair, = contribute(family, {'id': 'new-person', 'schema': 1, 'author': 'researcher', 'people': {'p-new': card}})['duplicate_candidates']
    assert (pair['status'], {p['id'] for p in pair['cards']}) == ('candidate', {'p-amaro', 'p-new'})
    # Directory order used to choose different-sized exhibits on Linux and Windows.
    original = family.path('records') / 'home/doc-helena-baptism.json'
    record = json.loads(original.read_bytes()) | {'id': 'new-paper', 'subjects': []}
    with pytest.raises(ValueError, match=r'record\.id is 65 characters long\. Maximum: 64'):
        document(family, {'record': record | {'id': 'a' * 65}, 'subjects': ['p-new']}, None, 'researcher')
    Image.new('RGB', (12, 12), 'white').save(family.root / 'cut.png')
    cuts = [{'file': 'cut.png', 'caption': 'Detail', 'read': 'Literal text'}]
    first = {'record': record, 'subjects': ['p-new'], 'snippets': cuts}
    second = {'record': record | {'id': 'batch-two'}, 'subjects': ['p-amaro'], 'snippets': cuts}
    manifest = family.path('media') / 'manifest.json'
    before = manifest.read_bytes()
    with pytest.raises(ValueError, match=r'document 2 \(new-paper\): record\.id'):
        document(family, [first, first], family.root / 'input.json', 'researcher')
    with pytest.raises(ValueError, match=r'batch-two\.json: language:'):
        document(family, [first, second | {'record': second['record'] | {'language': 'en'}}], family.root / 'input.json', 'researcher')
    assert manifest.read_bytes() == before and not (family.path('records') / 'new-paper.json').exists()
    document(family, [first, second], family.root / 'input.json', 'researcher')
    assert [row['id'] for row in json.loads(manifest.read_bytes())['assets'][-2:]] == ['new-paper-1', 'batch-two-1']
    assert _forms(family)['valid']
    with pytest.raises(ValueError, match='unknown reference missing.*tree build'):
        mutate(family, {family.path('records') / 'new-paper.json': record | {'subjects': ['missing']}})
    (family.path('records') / 'unrelated.json').write_text(json.dumps([{'reading': 'x' * 2000}] * 30), encoding='utf-8')
    packet = _packet(family, people=['p-new'], max_chars=2500)
    assert [r['data']['id'] for r in packet['primary_evidence']['records']] == ['new-paper']
    assert packet['omitted']['primary_evidence']['records_superset'] >= 30
    small = _packet(family, people=['p-new'], max_chars=1400)
    assert small['linked_record_ids'] == ['new-paper'] and small['omitted']['primary_evidence']['records'] == 1
    assert not small['primary_evidence'].get('records') and len(json.dumps(small, ensure_ascii=False)) <= 1400
    edit(family, 'tree/snapshot/people.json', lambda d: d.update(identityAliases={'earlier': 'p-new'}))
    edit(family, 'tree/evidence.json', lambda d: d['edges'].extend([
        {'type': 'parent', 'from': 'p-joaquina', 'to': 'p-new', 'status': 'hypothesis', 'weight': .54},
        {'type': 'parent', 'from': 'p-manuel', 'to': 'p-new', 'status': 'conflict', 'weight': .21}]))
    rival = {'id': 'rival', 'label': 'Another household', 'weight': .21, 'against': [{'text': 'Different trade'}]}
    question = {'id': 'origins', 'people': ['earlier'], 'versions': [rival], 'history': ['x' * 30000]}
    (family.path('versions') / 'origins.json').write_text(json.dumps(question), encoding='utf-8')
    edit(family, 'records/new-paper.json', lambda d: d.update(match={'rank': 'owner-only'}, story='owner-only'))
    for mode in ('owner', 'second-look'):
        opened = _packet(family, people=['earlier'], mode=mode, stage='argument', max_chars=8000)
        kin = ' '.join(opened['kin'])
        assert 'p-amaro' in kin and 'p-new' in kin and 'hypothesis 0.54' in kin and 'conflict 0.21' in kin
        assert 'spouse' not in kin and 'Another household' in str(opened['version_index'])
        assert len(json.dumps(opened, ensure_ascii=False)) <= 8000 and opened['omitted']['owner_argument_open_after_own_evidence_table']['versions']
    blind = _packet(family, people=['earlier'], mode='second-look', max_chars=100000)
    assert 'new-paper' in str(blind) and all(k not in str(blind) for k in ('owner-only', 'Another household', 'weight', 'kin_lines'))
    with pytest.raises(ValueError, match='independent evidence'):
        _packet(family, people=['earlier'], mode='second-look', kin_only=True)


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


def test_rejected_contribution_leaves_the_tree_as_it_was(tmp_path):
    def merge(packages):
        base = copy.deepcopy(sample['base'])
        root = tmp_path / str(len(packages))
        for author, pack in packages.items():
            (root / 'in' / author).mkdir(parents=True)
            (root / 'in' / author / 'claim.json').write_text(json.dumps({'schema': 1, 'author': author, **pack}), encoding='utf-8')
        research = {}
        _merge_contributions(root / 'in', base['people'], base['edges'], base['sources'], research, root,
                             families=base['families'], record_ids={'r'})
        return base, research['contributions']

    sample = json.loads((Path(__file__).with_name('fixtures') / 'refused-family.json').read_bytes())
    expected, _ = merge(sample['accepted'])
    tree, report = merge(sample['accepted'] | sample['refused'])
    assert len(report['applied']) == 1 and report['errors'][0]['error'].startswith('ancestry')
    assert tree == expected


def test_contribution_decisions_follow_path_order_after_a_retry(tmp_path):
    claim = lambda text, **f: {'text': text, 'sources': ['paper'], 'status': 'hypothesis', **f}
    edge = claim('Imported parent', parent='p-amaro', child='p-rosa', weight=.4)
    decision = lambda text, w: {'relationship_decisions': [claim(text, parent='p-amaro', child='p-rosa', weight=w, basis=text, previous_status='hypothesis')], 'events': {'p-rosa': [{'type': kind, 'date': text, 'provenance': ['paper']} for kind in ('birth', 'death', 'baptism')]}}
    older, dependency, latest = ({'facts': {'p-new': [claim('Names the new person')]}, **decision('1880', .54)}, {'people': {'p-new': {'name': 'Helena'}}}, decision('1881', .5))
    def merge():
        for author, package in [('a', older), ('b', dependency), ('c', latest)]:
            path = tmp_path / author / 'claim.json'; path.parent.mkdir(exist_ok=True); path.write_text(json.dumps({'schema': 1, 'author': author, **package}), encoding='utf-8')
        people, edges, research = ({pid: {'facts': [claim('Imported year')]} for pid in ('p-amaro', 'p-rosa')}, [edge], {})
        _merge_contributions(tmp_path, people, edges, {'paper': {'kind': 'record', 'record': 'r'}}, research, tmp_path, record_ids={'r'})
        return people, edges[0], research['contributions']
    people, parent, report = merge()
    assert not report['errors'] and not report['quarantine'] and len(report['applied']) == 3 and (parent['author'], parent['weight']) == ('c', .5) and [r['weight'] for r in parent['history']] == [.4, .54]
    assert [(e['type'], e['date']) for e in people['p-rosa']['events']] == [('baptism', '1881'), ('death', '1881'), ('birth', '1881'), ('baptism', '1880')]
    dependency['facts'] = {'p-amaro': [claim('Imported year')]}
    for pkg, text, prior in [(older, 'Read year', 'Imported year'), (latest, 'Corrected year', 'Read year')]:
        pkg['fact_replacements'] = [{'person': 'p-amaro', 'prior': claim(prior), 'reason': text, 'fact': claim(text)}]
    older['relationship_decisions'][0]['status'] = latest['relationship_decisions'][0]['previous_status'] = 'verified'
    people, parent, report = merge()
    assert not report['errors'] and len(report['applied']) == 3 and parent['author'] == 'c' and [f['text'] for f in people['p-amaro']['facts']] == ['Corrected year'] and [f['text'] for f in people['p-amaro']['retiredFacts']] == ['Imported year', 'Read year']
    latest['people'] = {'p-refused': {'name': 'Alice'}}; latest['fact_replacements'][0]['reason'] = ''
    people, parent, report = merge()
    assert len(report['applied']) == 2 and 'fact_replacements[0]' in report['errors'][0]['error'] and 'p-refused' not in people and parent['author'] == 'a'


@pytest.mark.full
def test_workshop_note_leaves_reader_views_and_can_return(family):
    note = {'label': 'Accepted working version', 'text': 'Add the ship arrival to the card.',
            'sources': ['rec-santa-ludovina-1921-14'], 'status': 'hypothesis'}
    edit(family, 'tree/snapshot/people.json', lambda tree: tree['people'][0].update(facts=[note]))
    saved = archive_workshop_note(family, 'p-amaro', note['label'], None, 'editor', 'The event cites the list.')
    path = family.root / saved['contribution']
    for kind in ('tree', 'reader', 'reader-private', 'host'):
        files = publication(family, kind, for_review=True).files()
        assert all(note['text'].encode() not in raw for raw in files.values())
    assert json.loads(path.read_bytes())['workshop_note']['prior']['text'] == note['text']
    restore_workshop_note(family, path, 'editor', 'Reopen the edit.')
    assert note['text'] in json.dumps(publication(family, 'tree', for_review=True).data())


def test_workshop_note_cannot_archive_a_personal_claim(family):
    note = {'label': 'Register columns', 'scope': 'context', 'text': 'The register has columns for birth and baptism.'}
    claim = {**note, 'text': 'Amaro spoke Portuguese at home.'}
    edit(family, 'tree/snapshot/people.json', lambda tree: tree['people'][0].update(facts=[note, claim]))
    with pytest.raises(ValueError, match='revise a personal claim with a documentary record'):
        archive_workshop_note(family, 'p-amaro', claim['label'], claim['text'], 'editor', 'Remove this line.')
    archive_workshop_note(family, 'p-amaro', note['label'], note['text'], 'editor', 'Keep the register note in research.')
    assert build(family, view='working')['people']['p-amaro']['facts'] == [claim]


def test_f2_record_subject_cannot_be_omitted(family):
    from familiar.reader.documents import _local_sources
    from familiar.tree.papers import mark
    def telling(graph):
        graph['sources']['voice'] = {'id': 'voice', 'kind': 'memory', 'text': 'A private telling'}
    assert 'A private telling' not in json.dumps(publication(family, 'tree', tree_enrich=telling, for_review=True).data())
    record = family.path('records') / 'clip.json'
    def sheet(private, *, subjects, complete, weight=None, participant=None):
        case = json.loads(Path(__file__).with_name('fixtures').joinpath('document-context.json').read_bytes())
        if participant:
            case['record']['acts'] = [{'event': 'marriage', 'named': [
                {'role': 'witness', 'written': 'D. F.', 'person': participant}]}]
            assert 'acts' not in scan(family, case['record'], 'record', host_private=private)
        record.write_text(json.dumps(case['record'] | {'type': 'census', 'subjects': subjects, 'subjects_complete': complete}), encoding='utf-8')
        graph = case['graph']
        if weight is not None:
            graph['edges'][0].update(sources=['clip'], weight=weight)
        shown = restrict_graph(family, mark(family, graph), host_private=private)
        pages, _ = _local_sources(family, shown, {}, host_private=private)
        chapter = shown['feeds'][0]['chapters'][0]
        assert chapter['records'][-1]['read'] == case['record']['fields']['place'] and (len(chapter['records']) == 2) == bool(pages)
        assert ('both witnesses' in str(shown['people']['p-amaro']['notes'])) == bool(pages)
        person = shown['people']['p-amaro']
        assert person['name'] == case['record']['fields']['fate']
        assert person['facts'][0]['text'] == ('missing in action; «both witnesses beside»' if pages else 'missing in action; «…»')
        assert {sid: 'text' in shown['sources'][sid] for sid in ('son', 'voice')} == {'son': private, 'voice': private}
        assert bool(chapter.get('game', {}).get('truth', {}).get('record')) == (private and bool(pages))
        assert any('do' in beat for beat in chapter['flow']) == (private and bool(pages))
        clip, copy_ = shown['sources']['clip'], shown['sources']['clip-copy']  # one sheet, two producers; named is not the disclosure circle
        if private:
            assert clip['named'] == ['p-amaro'] and clip['paper'] == copy_['paper'] == 'clip'
            assert ('p-daniel' in clip['subjects']) == (not complete)
        return bool(pages)
    assert sheet(False, subjects=['p-amaro'], complete=True, weight=.29)
    assert not sheet(False, subjects=['p-amaro'], complete=False)
    assert not sheet(False, subjects=['p-amaro'], complete=True, weight=.30)
    assert sheet(True, subjects=['p-amaro'], complete=False, weight=.30)
    assert not sheet(False, subjects=['p-amaro'], complete=True, weight=.29, participant='p-daniel')
    assert sheet(True, subjects=['p-amaro'], complete=True, weight=.29, participant='p-daniel')
    with pytest.raises(ValueError, match='subjects disagree'):
        sheet(False, subjects=['p-daniel'], complete=True)


@pytest.mark.full
@pytest.mark.parametrize('scenario', ['historical', 'citation', 'same'])
def test_only_recorded_events_open_a_card(family, scenario):
    fixture = Path(__file__).with_name('fixtures').joinpath('parent-life.json').read_text(encoding='utf-8')
    case = json.loads(fixture.replace('RECENT', str(date.today().year - 60)).replace('OLDER', str(date.today().year - 90)))[scenario]
    edit(family, 'tree/snapshot/people.json', lambda g: g.update(
        people=[p for p in g['people'] if p['id'] not in case['expected']] + case['people'],
        identityAliases=case.get('imported_aliases', {})))
    edit(family, 'tree/evidence.json', lambda g: g['edges'].extend(case['edges']))
    if archive := case.get('archive_source'):
        edit(family, 'tree/evidence.json', lambda g: next(s for s in g['sources'] if s['id'] == archive).update(kind='archive-record'))
    edit(family, 'records/home/doc-helena-baptism.json', lambda r: r.update(case['record']))
    edit(family, 'family/amendments/walter-death.json', lambda p: p.update(weight=1, state='confirmed'))
    family.path('identity_decisions').write_text(json.dumps({'merges': case.get('merges', [])}), encoding='utf-8')
    for private in (False, True):
        people = _build(family, family_display=private)['people']
        assert {p: people[p]['life_assessment']['status'] for p in case['expected']} == {p: modes[int(private)] for p, modes in case['expected'].items()}
        for p, upper in case.get('bounds', {}).items():
            assert people[p]['life_assessment']['birth_bounds'] == [0, upper]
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
            p.update(events=case['historical_events'][p['id']]) for p in g['people'] if p['id'] in case['historical_events']])
        edit(family, 'tree/identity-decisions.json', lambda g: g['merges'][0].update(birth='unknown'))
        assert publication(family, 'tree', for_review=True).data()['people']['p-citer']['living'] is False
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



def test_hypothetical_child_cannot_override_a_birth_anchor():
    for label, graph, expected in json.loads(Path(__file__).with_name('fixtures').joinpath('birth-guess.json').read_bytes()):
        guess = guesses(graph, {'1700': {'father': 27, 'mother': 22}})['parent']
        assert [guess['anchors'][0]['id'], guess['exact']] == expected, label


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
    monkeypatch.setattr('familiar.checks.engine._known_people', lambda _, **kwargs: known)
    for status in ('living', 'unknown'):
        known['p-amaro']['life_assessment'] = {'status': status}
        for private in (False, True):
            with pytest.raises(ValueError, match='deceased'):
                restrict_graph(family, copy.deepcopy(graph), host_private=private)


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
    import contextlib, io, sys, textwrap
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
    monkeypatch.setattr('familiar.instance.writer.desk_upload', lambda *a, **kw: contextlib.nullcontext((family.root, 0, 0, [], {})))
    calls = []; waiting = lost = True; reserved = 0
    def cloud(instance, *args, **kw):
        nonlocal lost
        if args[1] == 'describe-stack-resource': return {'StackResourceDetail': {'PhysicalResourceId': 'fictional'}}
        if args[1] == 'get-function-concurrency': return {'ReservedConcurrentExecutions': reserved}
        if args[1] == 'get-account-settings': return {'AccountLimit': {'UnreservedConcurrentExecutions': 100}}
        calls.append(args[:2])
        if args[:2] == ('cloudfront', 'wait') and waiting: raise RuntimeError('CDN pending')
        if args[:2] == ('cloudformation', 'update-stack') and lost: lost = False; raise RuntimeError('response lost')
        return {'Invalidation': {'Id': 'test'}}
    monkeypatch.setattr(aws, '_aws', cloud)
    with pytest.raises(ValueError, match='unreserved'): aws.provision(family)
    assert not calls
    reserved = 5
    with pytest.raises(RuntimeError, match='Shared login was not opened'): aws.provision(family)
    assert ('cloudformation', 'update-stack') not in calls and json.loads(secret.read_bytes())['login_mode'] == 'personal'
    calls.clear(); waiting = False
    with pytest.raises(RuntimeError, match='response lost'): aws.provision(family)
    assert calls == [('s3api', 'list-objects-v2'), ('s3api', 'put-object'), ('s3', 'sync'), ('cloudfront', 'create-invalidation'), ('cloudfront', 'wait'), ('s3api', 'put-object'), ('cloudformation', 'update-stack')]
    calls.clear(); aws.provision(family)
    assert calls == [('cloudformation', 'update-stack')] and not family._inside('.state/desk-transition.json').exists()
    with (family.root / 'familiar.toml').open('a', encoding='utf-8') as config: config.write('\n[publication]\ntarget="aws"\n')
    with pytest.raises(ValueError, match='stale'): aws._upload(family, state, personal=True)
    from familiar.instance.writer import _s3_etag_matches
    assert _s3_etag_matches(b'abc', (3, hashlib.md5(b'abc').hexdigest())) and not _s3_etag_matches(b'abd', (3, hashlib.md5(b'abc').hexdigest()))
    assert _s3_etag_matches(b'x' * (9 << 20), (9 << 20, hashlib.md5(hashlib.md5(b'x' * (8 << 20)).digest() + hashlib.md5(b'x' * (1 << 20)).digest()).hexdigest() + '-2'))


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
    paper, location = 'doc-helena-baptism', 'feeds/ferrolho/chapters.json'
    name = 'Dániel Cinderquill'
    ordinary = 'An ordinary story from 1850, reference W9000.'
    edit(family, f'records/home/{paper}.json', lambda r: r.update(
        title=f'Marriage certificate of {name}', privacy='living-possible', reading='Filed in the parish. Keys vanished.',
        fields={'Year': '1850', 'Wave': 'W9000', 'Number': '872134', 'Issued': '19 April 1980'},
        subjects=['p-daniel'], events=[{'type': 'birth', 'date': birthday}]))
    edit(family, location, lambda cs: cs[0]['prose']['text'][0].update(text=ordinary))
    material = publication(family, 'feeds', for_review=True)
    ticket = review_ticket(material)
    with pytest.raises(ValueError, match='reviewer'):
        attest(family, 'feeds', reviewer='writer', author='writer', ticket=ticket)
    attest(family, 'feeds', reviewer='reader', author='writer', ticket=ticket)
    out = tmp_path / 'checked'
    publish(family, out, publication(family, 'feeds'))
    packet = read_generation(family, out)
    assert ordinary.encode() in packet['feeds.json'] and all(birthday.encode() not in raw for raw in packet.values())
    (generation(family, out) / 'feeds.json').write_bytes(packet['feeds.json'] + b' ')
    with pytest.raises(ValueError, match='generation changed during read'):
        read_generation(family, out)
    edit(family, location, lambda cs: cs[0]['prose']['text'][0].update(text='Edited while reading'))
    with pytest.raises(ValueError, match='review material changed .*ferrolho-name'):
        attest(family, 'feeds', reviewer='reader', author='writer', ticket=ticket)
    withheld = ('Keys vanished', name, 'seventeenth of April nineteen eighty', '19.04.80', '872134')
    edit(family, location, lambda cs: cs[0]['prose']['text'][0].update(text='. '.join(withheld)))
    with pytest.raises(ValueError, match=rf'feeds\.json contains wording from a withheld paper: .*{paper}') as blocked:
        publication(family, 'feeds', for_review=True)
    assert all(text.casefold() in str(blocked.value).casefold() for text in withheld)


def test_f9_trust_mode_cannot_be_changed(family, tmp_path):
    assert not evaluate(family)['blocked']
    path = family.root / 'familiar.toml'; path.write_text(path.read_text(encoding='utf-8') + '\n[modes]\n"TRUST-06"="off"\n', encoding='utf-8'); assert evaluate(family)['blocked']
    from familiar.reader.documents import archive_member; import os, subprocess
    orig, cloud = tmp_path / 'archive', tmp_path / 'cloud' / 'sub'; orig.mkdir(); (cloud / 'p').mkdir(parents=True); scan = cloud / 'p' / 's.png'; scan.write_bytes(b'PNG')
    subprocess.run(['cmd', '/d', '/c', 'mklink', '/j', str(orig / 'sub'), str(cloud)], check=True, capture_output=True) if os.name == 'nt' else (orig / 'sub').symlink_to(cloud, target_is_directory=True)
    assert archive_member(orig, 'sub/p/s.png') == scan.resolve() and archive_member(orig, '../cloud/sub/p/s.png') is None and archive_member(orig, 'sub/../../cloud/sub/p/s.png') is None and archive_member(orig, str(scan)) is None


@pytest.mark.full
def test_private_display_is_independent_of_unreferenced_drafts(family, tmp_path):
    from familiar.reader.export import export
    edit(family, 'tree/evidence.json', lambda e: e['sources'].append({'id': 'absent-scan', 'kind': 'archive-record', 'record': 'doc-helena-baptism', 'local': 'new-scan.png', 'subjects': ['p-helena']}))
    out = tmp_path / 'private'; export(family, out, host_private=True); files, watch, before = checked_snapshot(family, out)
    (family.path('records') / 'unfinished.json').write_text('{', encoding='utf-8'); (family.path('searches') / 'unfinished.jsonl').write_text('{', encoding='utf-8')
    assert watch.stamp() == before and read_generation(family, out) == files and _forms(family)['valid'] and not check(family, paths=['searches/unfinished.jsonl'])['valid']
    edit(family, 'versions/rosa-birthplace.json', lambda v: v['versions'][0]['for'][0].update(sources=['unfinished'])); assert not _forms(family)['valid']
    (family.root / 'new-scan.png').write_bytes(b'A newly saved original')
    with pytest.raises(ValueError, match='inputs changed'): read_generation(family, out)
