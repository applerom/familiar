import json
from pathlib import Path

import pytest

from familiar.instance.gate import publication


@pytest.mark.full
def test_clan_sign_obeys_picture_and_card_disclosure(family):
    fixtures = Path(__file__).with_name('fixtures')
    cases = json.loads((fixtures / 'clan-sign.json').read_bytes())
    media = family.path('media') / 'manifest.json'
    manifest = json.loads(media.read_bytes())
    note = json.loads((fixtures / 'chapter-disclosure.json').read_bytes())['record']
    (family.path('records') / 'closed-note.json').write_text(json.dumps(note), encoding='utf-8')
    sample = next(row for row in manifest['assets'] if row['export'] == 'plates/quarry-parish.png')
    manifest['assets'].append(sample | cases['registered'])
    media.write_text(json.dumps(manifest), encoding='utf-8')
    path = family.path('feeds') / 'ferrolho/feed.json'
    feed = json.loads(path.read_bytes()) | {'poster': cases['poster']}
    for sign, visible in cases['signs']:
        path.write_text(json.dumps(feed | {'sign': sign}), encoding='utf-8')
        home, public = [publication(family, kind, for_review=True).files() for kind in ('reader-private', 'reader')]
        name = sign['asset'][1:]
        assert name in home and (name in public) == visible[0]
        assert ('sign_at' in json.loads(public['graph.json'])['feeds'][0]) == visible[1]
