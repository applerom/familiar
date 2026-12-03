"""The single installed journey: memory and a paper, independent reading, a checked reader page."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


@pytest.mark.installed
def test_installed_engine(tmp_path):
    uv = shutil.which('uv')
    assert uv, 'installed test requires uv'
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(('AWS_', 'FAMILIAR_')) and k not in ('PYTHONPATH', 'PYTHONHOME', 'VIRTUAL_ENV')}
    for key in ('AWS_CONFIG_FILE', 'AWS_SHARED_CREDENTIALS_FILE'):
        env[key] = str(tmp_path / key); Path(env[key]).touch()
    env['AWS_EC2_METADATA_DISABLED'] = 'true'

    def run(*args, check=True):
        result = subprocess.run(args, cwd=tmp_path, env=env, check=False,
                                capture_output=True, text=True, encoding='utf-8')
        assert not check or result.returncode == 0, result.stdout + result.stderr

    run(uv, 'build', '--wheel', '--out-dir', str(tmp_path / 'dist'), str(REPO))
    venv = tmp_path / 'venv'
    run(uv, 'venv', str(venv))
    python = str(venv / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python'))
    run(uv, 'pip', 'install', '--python', python, str(next((tmp_path / 'dist').glob('*.whl'))))
    shutil.copyfile(REPO / 'demo-russian/inputs/relatives.xlsx', tmp_path / 'relatives.xlsx')
    run(python, '-X', 'utf8', '-c', INSTALLED_PATH, str(tmp_path))


INSTALLED_PATH = r"""
import contextlib, io, json, subprocess, sys
import threading, tomllib, urllib.request, uuid
from pathlib import Path
from familiar.cli import main
from unittest.mock import patch
tmp_path = Path(sys.argv[1])
family = tmp_path / 'family'

def cli(*args, check=True):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(['--root', str(family), *args])
    result = subprocess.CompletedProcess(args, code, out.getvalue(), err.getvalue())
    assert not check or code == 0, result.stdout + result.stderr
    return result

assert main(['instance', 'init', str(family), '--title', 'Invented example', '--language', 'en']) == 0
assert json.loads(cli('rules', 'explain', 'VERSION-BRIDGE').stdout)['value'] == 'advise'
config = family / 'familiar.toml'
form = lambda name: cli('research', 'form', name).stdout
for name in ('memory.toml', 'paper.toml'):
    (tmp_path / name).write_text(form(name), encoding='utf-8')
original = tmp_path / 'home-paper.txt'; original.write_text('Name: Bea Example\n', encoding='utf-8')
cli('intake', 'memory', str(tmp_path / 'memory.toml'))
cli('intake', 'paper', str(tmp_path / 'paper.toml'), '--original', str(original))
cli('tree', 'build')
cli('feed', 'new', 'bea-city')
for name in ('feed', 'chapters', 'documents'):
    (family / 'feeds/bea-city' / (name + '.json')).write_text(form(name + '.json'), encoding='utf-8')
cli('intake', 'table', str(tmp_path / 'relatives.xlsx'), '--id', 'table', '--told-by', 'Invented narrator', '--date', '2026-11-13')
draft = family / '.state/intake/table-table'
from familiar.intake.table import toml
memory = tomllib.loads((draft / 'memory.toml').read_text(encoding='utf-8'))
memory['people'][0]['names'][0]['inferred_parts'] = {'patronymic': {'basis': 'An invented inference from the father row'}}
(draft / 'memory.toml').write_bytes(toml(memory))
cli('intake', 'memory', str(draft / 'memory.toml'), '--original', str(draft / 'original.xlsx'))
unions = family / 'tree/snapshot/families.json'; rows = json.loads(unions.read_text(encoding='utf-8'))
rows['families'].append({'id': 'invented-union', 'husband': 'table-p4', 'wife': 'table-p3', 'children': ['table-p2'], 'events': [], 'provenance': ['table-c7'], 'status': 'hypothesis', 'derived': True, 'basis': 'Shared child in the family account.'})
unions.write_text(json.dumps(rows), encoding='utf-8')
doc = json.loads(form('card-document.json')); doc.update(subjects=['table-p3', 'table-p4'], snippets=[])
doc['record'].update(id='bea-marriage', fields={'Name': 'Bea Example', 'Birth': '1880'}, reading='Name: Bea Example')
for key in ('sheet_readings', 'observations'):
    doc['record'][key][0]['person'] = 'table-p3'
(tmp_path / 'doc.json').write_text(json.dumps(doc), encoding='utf-8'); cli('research', 'document', str(tmp_path / 'doc.json'), '--author', 'reader')
from familiar.instance.model import Instance
from familiar.tree.builder import build
before = build(Instance(family), view='working'); union = next(f for f in before['families'] if f['id'] == 'invented-union')
old = next(f for f in before['people']['table-p3']['facts'] if any(s.startswith('table-') for s in f['sources']))
decision = {'id': 'settled', 'author': 'reader', 'schema': 1, 'relationship_decisions': [{'family': union['id'], 'previous_status': union['status'], 'status': 'verified', 'text': 'The entry establishes the union.', 'basis': 'Both people are named.', 'sources': ['bea-marriage']}], 'fact_replacements': [{'person': 'table-p3', 'prior': {'text': old['text'], 'sources': old['sources']}, 'reason': 'Read the certificate.', 'fact': {'label': 'document', 'text': 'Born in 1880.', 'status': 'verified', 'sources': ['bea-marriage']}}], 'events': {'table-p3': [{'type': 'birth', 'date': '1880', 'provenance': ['bea-marriage']}], 'table-p4': [{'type': 'birth', 'date': '1878', 'provenance': ['bea-marriage']}]}}
(tmp_path / 'decision.json').write_text(json.dumps(decision), encoding='utf-8'); cli('research', 'contribute', str(tmp_path / 'decision.json'))
review, outside = tmp_path / 'review', tmp_path / 'outside'
refused = cli('reader', 'export', '--output', str(outside), check=False)
assert refused.returncode and 'Unreviewed reader pages' in refused.stdout
cli('feed', 'review', 'bea-city', '--kind', 'reader', '--out', str(review))
assert not (review / 'CURRENT.json').exists()
cli('feed', 'accept', 'bea-city', '--stage', 'reading', '--kind', 'reader',
    '--reviewer', 'reader', '--author', 'writer', '--ticket', str(review / 'review-ticket.json'))
cli('reader', 'export', '--output', str(outside))
assert json.loads(cli('reader', 'verify', '--output', str(outside)).stdout)['state'] == 'clean'
with patch('http.server.ThreadingHTTPServer.serve_forever'):
    assert 'Family reader:' in cli('reader', 'serve', '--output', str(outside), '--port', '0').stdout
from familiar.desk.build import build as build_desk
config.write_text(config.read_text() + '\n[desk]\nsource="."\n', encoding='utf-8')
fingerprint = lambda: {p.relative_to(family): p.read_bytes() for p in family.rglob('*') if p.is_file()}
before_cloud = fingerprint()
with patch('subprocess.run', side_effect=AssertionError('cloud subprocess')), patch('urllib.request.urlopen', side_effect=AssertionError('cloud HTTP')), patch('familiar.instance.writer.reap_snapshots', side_effect=AssertionError('cloud maintained family')):
    assert 'Publication is not configured' in cli('desk', 'publish', '--build', check=False).stderr
assert fingerprint() == before_cloud
access = family / 'family/desk-access.json'
access.write_text(json.dumps({'schema_version': 1, 'family_id': Instance(family).id, 'projection': 'reader-private', 'host': 'Invented host', 'recipient': 'Invented narrator', 'decided_at': '2026-11-14', 'reason': 'Fictional check', 'dataset': 'accepted-family-reader', 'pages': ['reader', 'journal', 'stories', 'cases', 'plan', 'questions']}))
build_desk(Instance(family))
cache = family / '.state/build-cache'
stale = cache / 'objects/stale.json'; stale.write_bytes(b'{}')
interrupted = cache / 'desk-cache-abcdefgh'; interrupted.mkdir()
(interrupted / 'old').write_bytes(b'{}')
with patch('familiar.instance.writer.store_desk', side_effect=ValueError('Interrupted delivery')):
    assert 'Interrupted delivery' in cli('desk', 'build', check=False).stderr
assert stale.is_file() and interrupted.is_dir()
build_desk(Instance(family))
assert not stale.exists() and not interrupted.exists()
assert json.loads((cache / 'metrics.json').read_bytes())['reader_reused'] == 1
from familiar.desk.server import server
with server(Instance(family), 0) as http:
    worker = threading.Thread(target=lambda: http.serve_forever(poll_interval=.01)); worker.start()
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{http.server_port}/', timeout=5) as response:
            assert response.status == 200 and response.read()
        headers = {'Host': f'invented.localhost:{http.server_port}', 'Origin': f'http://invented.localhost:{http.server_port}'}
        identity = str(uuid.uuid4())
        body = json.dumps({'id': identity, 'text': 'An invented correction', 'kind': 'correction', 'page': '/#person=table-p3', 'where': 'Invented person', 'selection': 'A line', 'future_context': {'kept': True}}).encode()
        request = urllib.request.Request(f'http://127.0.0.1:{http.server_port}/api/feedback', data=body, headers=headers | {'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=5) as response:
            assert response.status == 201
        marks = family / 'family/feedback/read'; marks.mkdir(parents=True, exist_ok=True)
        (marks / (identity + '.json')).write_text(json.dumps({'status': 'addressed', 'reply': 'Thank you; corrected.', 'internal': 'not for delivery'}))
        with urllib.request.urlopen(f'http://127.0.0.1:{http.server_port}/api/feedback?ids={identity}', timeout=5) as response:
            item = json.load(response)['items'][0]
            assert item['status'] == 'addressed' and item['reply'] == 'Thank you; corrected.' and 'internal' not in item and item['future_context']['kept']
    finally:
        http.shutdown()
        worker.join(timeout=6)
from familiar.reader.server import CheckedReader
private_graph = json.loads(CheckedReader(Instance(family), family / '.secrets/desk-reader-cache').resource('graph.json')[0]); private = private_graph['people']
assert next(f for f in private_graph['families'] if f['id'] == union['id'])['status'] == 'verified' and all(e['status'] != 'verified' for e in private_graph['edges'] if (e['parent'], e['child']) == ('table-p4', 'table-p2'))
assert any(f['text'] == old['text'] for f in private['table-p3']['retiredFacts']) and private['table-p3']['events'][0]['date'] == '1880'

"""
