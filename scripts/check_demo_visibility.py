"""Check the fictional reader and its public desk from the release archive."""
import json
import re
import shutil
import tempfile
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from familiar.desk.build import export_demo
from familiar.instance.gate import GateBlocked, publication
from familiar.instance.model import Instance
from familiar.instance.packs import bundled_root
from familiar.instance.review import attest, review_ticket
from familiar.reader.export import encode
from familiar.reader.graph import _assemble
from familiar.reader.parts import START, TREE

# Deceased cards, unique full papers. Declare intentional changes in CHANGELOG.
EXPECTED = {'public': (6, 1), 'home': (6, 3)}


def papers(node):
    if isinstance(node, dict):
        if isinstance(node.get('record'), str) and 'excerpt' not in node:
            yield node['record']
        for value in node.values():
            yield from papers(value)
    elif isinstance(node, list):
        for value in node:
            yield from papers(value)


def privacy_fixture(instance):
    def save(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding='utf-8')

    paper = 'closed-teaching-note'
    save(instance.path('records') / f'{paper}.json', {
        'id': paper, 'kind': 'home-paper', 'title': 'Fictional fragment', 'fictional': True,
        'source': {'kind': 'home', 'holder': 'Invented archive'}, 'privacy': 'living',
        'language': ['en'], 'subjects': [{'person': 'p-daniel', 'role': 'named'}],
        'fields': {'Note': 'An invented observation.'},
    })
    media = instance.path('media') / 'manifest.json'
    manifest = json.loads(media.read_bytes())
    sign, artwork = 'plates/closed-sign.png', 'plates/door-bolt.png'
    diagram = next(row for row in manifest['assets'] if row['export'] == 'plates/quarry-parish.png')
    manifest['assets'].append(diagram | {'id': 'closed-sign', 'export': sign, 'origin': {'record': paper}})
    save(media, manifest)
    folder = instance.path('feeds') / 'ferrolho'
    path = folder / 'feed.json'
    save(path, json.loads(path.read_bytes()) | {'cover': '/' + artwork, 'sign': {'asset': '/' + sign, 'at': 'AMARO'},
        'poster': {'asset': '/plates/two-households.png', 'kind': 'ours-drawing', 'reconstruction': True,
                   'disclosure': 'Fictional diagram', 'subjects': []}})
    save(folder / 'keepsakes.json', {'ferrolho-name': [{'asset': '/' + artwork, 'owners': ['AMARO'],
        'caption': 'The bolt', 'description': 'The sliding bar', 'disclosure': 'Drawing', 'family_only': True,
        'orig': {'asset': '/plates/ferrolho-name.png', 'credit': 'Familiar', 'license': 'CC0'}}]})
    save(instance.path('world_map'), {'schema_version': 1, 'people': [
        {'id': 'namesake', 'name': 'Fictional namesake', 'card_status': 'namesake', 'birth': '1800'},
        {'id': 'ancestor', 'name': 'Amaro', 'person_id': 'p-amaro'},
        {'id': 'living', 'name': 'Daniel', 'person_id': 'p-daniel'}],
        'places': [{'id': key, 'place': key, 'lat': 10, 'lon': 10, 'people': people, 'weight': .9, 'sources': sources}
                   for key, people, sources in [('namesake-stop', ['namesake'], []), ('safe-stop', ['ancestor'], []),
                       ('second-stop', ['ancestor'], []), ('mixed-stop', ['ancestor', 'living'], []),
                       ('closed-stop', ['ancestor'], [paper])]],
        'homes': [{'id': 'bare-home', 'place': 'A family home', 'lat': 11, 'lon': 11, 'group': 'family'}],
        'paths': [{'id': 'safe-route', 'person': 'ancestor', 'stops': ['safe-stop', 'second-stop'], 'weight': .9},
                  {'id': 'namesake-route', 'person': 'namesake', 'stops': ['namesake-stop', 'safe-stop'], 'weight': .9},
                  {'id': 'closed-route', 'person': 'ancestor', 'stops': ['safe-stop', 'closed-stop', 'second-stop'], 'weight': .9},
                  {'id': 'cited-route', 'person': 'ancestor', 'stops': ['safe-stop', 'second-stop'], 'weight': .9, 'sources': [paper]}]})
    return {sign, artwork}


def check_demo_projection(instance, out, *, teaching_copy, prohibited):
    export_demo(instance, out, teaching_copy=teaching_copy)
    files = {path.relative_to(out).as_posix(): path.read_bytes() for path in out.rglob('*') if path.is_file()}
    graph = files['graph.json']
    parts = [raw for name, raw in files.items() if name.startswith('graph/')]
    if any(name in files or name.encode() in graph or any(name.encode() in part for part in parts)
           for name in prohibited):
        raise ValueError('Outside demo carries a closed sign or a family-only keepsake')
    manifest = json.loads(files['reader-manifest.json'])
    if bool(manifest.get('teaching_copy')) != teaching_copy or (b'teaching copy' in files['index.html']) != teaching_copy:
        raise ValueError('Demo teaching mode must be clearly marked')
    if not teaching_copy and manifest['state'] != 'clean':
        raise ValueError('Only independently read packets can become ordinary demos')
    atlas = json.loads(graph)['worldMap']
    if (set(atlas['people']) != {'ancestor'} or {row['id'] for row in atlas['places']} != {'safe-stop', 'second-stop'}
            or [row['id'] for row in atlas['paths']] != ['safe-route'] or atlas['homes']):
        raise ValueError('Outside map carries a protected person, place or route')
    return files


def check_sign_renditions(instance):
    media = instance.path('media') / 'manifest.json'
    manifest = json.loads(media.read_bytes())
    sign = next(row for row in manifest['assets'] if row['export'] == 'plates/closed-sign.png')
    alias, frame = 'plates/reprinted-sign.png', 'plates/context-of-sign.svg'
    derived, copy = 'plates/redrawn-sign.svg', 'plates/other-drawing.svg'
    wrapper = b'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20">%s</svg>'
    svg = wrapper % (b'<image href="reprinted-sign.png" width="20" height="20"/>'
                     b'<image href="other-drawing.svg" width="20" height="20"/>')
    drawing = wrapper % b'<path d="M0 0 L20 20"/>'
    (media.parent / frame).write_bytes(svg)
    (media.parent / derived).write_bytes(drawing)
    def plate(name, data):
        return {'id': name, 'kind': 'diagram', 'file': name, 'export': name,
                'sha256': sha256(data).hexdigest(), 'origin': {'holder': 'Familiar'}}

    manifest['assets'] += [sign | {'id': 'reprinted-sign', 'export': alias, 'origin': {'holder': 'Fictional archive'},
                                    'source_id': 'another-engraving'},
        plate(frame, svg), plate(derived, drawing) | {'source_sha256': sign['sha256']},
        plate(derived, drawing) | {'id': copy, 'export': copy}]
    evidence = instance.path('evidence')
    tree = json.loads(evidence.read_bytes())
    tree['sources'].append({'id': 'another-engraving', 'kind': 'archive-record', 'record': 'another-engraving'})
    feed = instance.path('feeds') / 'ferrolho/feed.json'
    head = json.loads(feed.read_bytes())
    # Keep the SVG as an independent route to the second name. Its reference
    # alone must never reintroduce the file into a packet.
    originals = {path: path.read_bytes() for path in (media, evidence, feed)}
    record = instance.path('records') / 'another-engraving.json'
    try:
        record.write_text(json.dumps({'id': 'another-engraving', 'kind': 'archive-record', 'fictional': True,
            'title': 'Fictional engraving', 'source': {'holder': 'Invented archive', 'locator': 'Test page'},
            'language': ['en'], 'fields': {'Mark': 'A drawn object'}, 'subjects': [{'person': 'p-amaro', 'role': 'named'}]}), encoding='utf-8')
        for path, data in ((media, manifest), (evidence, tree), (feed, head | {'cover': '/' + frame})):
            path.write_text(json.dumps(data), encoding='utf-8')
        def copies(files):
            rows = json.loads(files['bundle.json'])['files']
            held = {sign['sha256'], sha256(drawing).hexdigest()}
            return {name for name, row in rows.items() if held.intersection((row['sha256'], row.get('source_sha256')))}

        checked = publication(instance, 'reader', for_review=True).files()
        if frame not in checked or copies(checked):
            raise ValueError('Public reader either lost the context or carries bytes of the closed sign')
        # In the control keep the direct exclusions and turn off only propagation.
        with patch('familiar.reader.assets.image_restrictions', autospec=True,
                   side_effect=lambda instance, names, digests=(): (names, set(digests))):
            vulnerable = copies(publication(instance, 'reader', for_review=True).files())
        if not {alias, copy} <= vulnerable or not any(name.startswith('sources/scans/') for name in vulnerable):
            raise ValueError('Negative control must recover alternate names for the sign and its derivatives')
    finally:
        for path, raw in originals.items():
            path.write_bytes(raw)
        record.unlink()
        (media.parent / frame).unlink()
        (media.parent / derived).unlink()


def check_siblings_and_card(root):
    from familiar.instance.validation import check

    instance = Instance(root)
    def save(path, value):
        path.write_text(json.dumps(value), encoding='utf-8')

    pid, paper = 'p-young-ferrolho', 'invented-service-paper'
    (instance.path('records') / (paper + '.json')).write_text(json.dumps({
        'id': paper, 'kind': 'archive-record', 'fictional': True, 'title': 'Invented service paper', 'date': '1916',
        'source': {'holder': 'Invented archive', 'locator': 'Test page'}, 'language': ['en'], 'fields': {'Age': '20'},
        'subjects': [{'person': pid, 'role': 'soldier', 'age': 20, 'status': 'candidate'}]}), encoding='utf-8')
    snapshot = instance.path('tree_snapshot')
    people = json.loads((snapshot / 'people.json').read_bytes())
    people['people'] += [
        {'id': 'p-older-ferrolho', 'name': 'Fictional oldest brother', 'events': [{'type': 'birth', 'date': '1889'}]},
        {'id': 'p-middle-ferrolho', 'name': 'Fictional middle brother', 'events': [{'type': 'birth', 'date': '1892'}]},
        {'id': pid, 'name': 'Fictional youngest brother', 'events': [{'type': 'military', 'date': '1916', 'age': 20,
           'status': 'candidate', 'provenance': [paper]}, {'type': 'death', 'date': '1970', 'status': 'verified'}],
         'cardPresentation': {'birth': ''}, 'birthGuess': {'year': 1885}},
    ]
    save(snapshot / 'people.json', people)
    families = json.loads((snapshot / 'families.json').read_bytes())
    next(f for f in families['families'] if f['id'] == 'f-amaro-rosa')['children'] += ['p-older-ferrolho', 'p-middle-ferrolho']
    save(snapshot / 'families.json', families)
    path = instance.path('evidence')
    evidence = json.loads(path.read_bytes())
    parent_edge = {'type': 'parent', 'from': 'p-amaro', 'to': pid, 'sources': [paper], 'confidence': 'same'}
    evidence['edges'].append(parent_edge)
    evidence['sources'].append({'id': paper, 'kind': 'archive-record', 'record': paper})
    save(path, evidence)

    def advice():
        findings = check(instance)
        if not findings['valid']:
            raise ValueError(f'Advisory case blocked the instance: {findings["errors"]}')
        return {row['location']: row['message'] for row in findings['advice'] if row.get('check') == 'single-parent-known-union'}

    if 'p-rosa' not in advice().get(pid, ''):
        raise ValueError('An unplaced youngest brother should get one-parent advice naming the other parent')
    data = json.loads(publication(instance, 'reader-private').files()['graph.json'])['people']
    if data[pid]['cardPresentation'].get('birth') != 'ABT 1896' or data[pid].get('birthGuess'):
        raise ValueError('A paper saying age twenty in 1916 should beat the kin estimate')
    own_paper = instance.path('records') / (paper + '.json')
    record = json.loads(own_paper.read_bytes())
    save(own_paper, record | {'privacy': 'living-possible'})
    outside = json.loads(publication(instance, 'reader', for_review=True).files()['graph.json'])['people']
    if outside[pid].get('cardPresentation', {}).get('birth') == 'ABT 1896':
        raise ValueError('The source-linked birth must not restore a withheld paper')
    save(own_paper, record)
    parent_edge['other_parent_reason'] = 'The record names only the father; the household link is still open.'
    save(path, evidence)
    if pid in advice():
        raise ValueError('The recorded explanation should settle the one-parent advice')
    parent_edge.pop('other_parent_reason')
    evidence['edges'].append(parent_edge | {'from': 'p-rosa', 'confidence': 'probable', 'weight': .65})
    save(path, evidence)
    if pid in advice():
        raise ValueError('The weighted link to the other parent should settle the one-parent advice')


def check_public_desk(root, out):
    config = root / 'familiar.toml'
    original = config.read_text(encoding='utf-8')
    marker = 'PrivateFireclover'
    decision_file = root / 'family/desk-access.json'
    decision = json.loads(decision_file.read_bytes())
    for key in ('host', 'recipient', 'reason'):
        decision[key] = f'{marker} {key}'
    decision_file.write_text(json.dumps(decision), encoding='utf-8')
    story = root / 'desk/stories/private.md'
    story.parent.mkdir(parents=True)
    story.write_text(f'# {marker} story', encoding='utf-8')

    # These are fixture marks for an isolated invented family.
    instance = Instance(root)
    prohibited = privacy_fixture(instance)
    home = publication(instance, 'reader-private').files()
    if not prohibited <= home.keys() or 'namesake' not in json.loads(home['graph.json'])['worldMap']['people']:
        raise ValueError('The private control should carry both assets and the namesake')
    check_demo_projection(instance, out.with_name('teaching'), teaching_copy=True, prohibited=prohibited)
    material = publication(instance, 'reader', for_review=True)
    check_sign_renditions(instance)
    attest(instance, 'reader', reviewer='Fixture reader', author='Fixture author',
           ticket=review_ticket(material))
    checked = material.files()
    config.write_text(original.replace('en = "demo-english"', 'en = "local-pack"'), encoding='utf-8')
    pack = root / 'local-pack'
    shutil.copytree(bundled_root() / 'demo-english', pack)
    pack_file = pack / 'pack.toml'
    sections = re.split(r'(?m)(?=^\[)', pack_file.read_text(encoding='utf-8'))
    pack_file.write_text(''.join(
        re.sub(r'(?m)^(\w+\s*=\s*")', r'\1' + marker + ' ', section)
        if section.startswith(('[desk]', '[desk.')) else section for section in sections
    ), encoding='utf-8')

    files = check_demo_projection(Instance(root), out, teaching_copy=False, prohibited=prohibited)
    if hits := [name for name, raw in files.items() if marker.encode() in raw]:
        raise ValueError('Unchecked desk wording in ' + ', '.join(hits))
    papers = {name for name in checked if name.endswith('.html')}
    # A desk names the two staged entry points. All other fields must
    # still match the exact reviewed profile, including the family title.
    profile = encode(json.loads(checked['reader-profile.json']) | {'data': TREE, 'opening': START})
    if (not papers or {name for name in files if name.endswith('.html')} != papers | {'index.html'}
            or b'>Tree</span>' not in files['index.html']
            or files['reader-profile.json'] != profile or not {TREE, START} <= files.keys()):
        raise ValueError('Public desk must carry bundled labels and the checked profile and papers')

    config.write_text(config.read_text(encoding='utf-8').replace(
        'The Ferrolho family (invented for the demo)', marker + ' family title'), encoding='utf-8')
    try:
        export_demo(Instance(root), out.with_name('changed-title'))
    except GateBlocked as exc:
        if 'reader:file:reader-profile.json' not in str(exc):
            raise
    else:
        raise ValueError('A changed family title passed without a new reader attestation')
    config.write_text(config.read_text(encoding='utf-8').replace('fictional = true', 'fictional = false'), encoding='utf-8')
    try:
        export_demo(Instance(root), out.with_name('real-family'), teaching_copy=True)
    except ValueError as exc:
        if 'requires family.fictional = true' not in str(exc):
            raise
    else:
        raise ValueError('A real family cannot use teaching export')
    print('Public demo desk: bundled labels and checked profile and papers verified')


def main():
    demo = Path(__file__).resolve().parents[1] / 'demo'
    with tempfile.TemporaryDirectory(prefix='familiar-demo-visibility-') as directory:
        root = Path(directory) / 'family'
        shutil.copytree(demo, root, ignore=shutil.ignore_patterns('.state', '.build', 'export'))
        path = root / 'feeds/ferrolho/chapters.json'
        chapters = json.loads(path.read_bytes())
        for chapter in chapters:
            chapter['flow'] = [beat for beat in chapter['flow'] if 'placeholder' not in beat]
        path.write_text(json.dumps(chapters, ensure_ascii=False), encoding='utf-8')
        instance = Instance(root)
        for audience, expected in EXPECTED.items():
            graph = _assemble(instance, for_review=True, host_private=audience == 'home')
            dead = sum(person.get('living') is False for person in graph['people'].values())
            actual = dead, len(set(papers([graph['sources'], graph['feeds']])))
            if actual != expected:
                raise ValueError(f'Demo {audience}: expected {expected}, found {actual} '
                                 '(deceased cards, open papers). Declare the change in CHANGELOG '
                                 'and update EXPECTED if intentional.')
            print(f'Demo {audience}: {actual[0]} deceased cards, {actual[1]} open papers')
        check_public_desk(root, root.parent / 'outside')
        check_siblings_and_card(root)


if __name__ == '__main__':
    main()
