import json
from datetime import date
from pathlib import Path
from shutil import copytree

from familiar.cli import main
from familiar.instance.packs import bundled_root, read
from familiar.instance.timeline import _match_window, _regional_series, _tree_window


def test_a_register_transfer_can_apply_after_its_letter():
    card = dict(id='letter', years='1897', when='1897-12-29', activefrom='1898-01',
                activeto='1899-02', activebasis='last examined register')
    day = date(1898, 2, 1)
    assert _match_window(card, day, day)[3] == 'attested-period'
    assert _match_window(card, date(1900, 1, 1), date(1900, 1, 31)) is None
    assert _tree_window('@#DJULIAN@ 20 JAN 1898', None) == (day, day, 'tree-day')
    assert _tree_window('20 JAN 1898', None)[2] == 'tree-year-band'


def test_source_review_dates_survive_json_export():
    file = bundled_root() / 'belarus-podlasie' / 'pack.toml'
    pack = dict(id='region', path=file, data=read(file))
    result = _regional_series([pack], {'BY'}, date(1900, 1, 1), date(1900, 12, 31), {'records'})
    assert isinstance(result[0]['checked'], str)


def test_timeline_for_the_page_and_line(family, capsys):
    fixture = Path(__file__).with_name('timeline')
    copytree(fixture / 'family', family.root, dirs_exist_ok=True)
    for query in json.loads((fixture / 'queries.json').read_bytes()):
        assert main(['--root', str(family.root), 'pack', 'timeline', *query['args']]) == 0
        output = capsys.readouterr().out
        assert all(text in output for text in query['includes']) and not any(text in output for text in query['excludes'])
