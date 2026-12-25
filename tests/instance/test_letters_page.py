import pytest; from familiar.instance.correspondence import apply_feedback, change, record; from familiar.research.delivery import document


def test_a_write_does_not_read_the_whole_family(family, monkeypatch):
    for sweep in ('instance.writer.snapshot', 'instance.writer.fingerprints', 'tree.life._assess'): monkeypatch.setattr('familiar.' + sweep, lambda *a, _sweep=sweep, **kw: pytest.fail('one write needs no ' + _sweep))
    document(family, {'record': {'id': 'paper', 'kind': 'home-paper', 'title': 'Paper', 'source': {}, 'language': ['en'], 'fields': {}, 'reading': 'Text'}, 'subjects': ['p-amaro']}, None, 'researcher')
    monkeypatch.setattr('familiar.tree.builder.merged_snapshot', lambda *a: pytest.fail('a letter needs no merged tree'))
    change(family, 'create', value=dict(id='letter', state='ready', title='Letter', recipient='Archive', language='en', text='Do you hold it?', channel='archive', people=['p-amaro'], aim={'people': ['p-amaro'], 'version': 'walter-birth'}, sender={'kind': 'host', 'name': 'Alex'}))
    for kind in ('sent', 'reply'): apply_feedback(family, {'kind': 'correspondence_' + kind, 'id': kind, 'subject': 'letter', 'sender': {}, 'received_at': '2026-12-24T10:00:00+00:00', 'text': 'We hold it.'}, local=True)
    assert family.local(record(family, 'letter')[1]['replies'][0]['original']).read_text(encoding='utf-8') == 'We hold it.' and (family.root / 'family/feedback/read/reply.json').is_file()
    with pytest.raises(ValueError, match='unknown reference'): change(family, 'update', identity='letter', value={'aim': {'version': 'no-such-version'}})
