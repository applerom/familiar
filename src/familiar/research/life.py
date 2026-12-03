"""Private work lists for the people who carry a story."""

import re
import tomllib
from pathlib import Path

from familiar.checks.engine import _known_people
from familiar.feeds.builder import read
from familiar.feeds.media import DERIVED_PAPER
from familiar.feeds.service import folders
from familiar.instance.gate import boundary
from familiar.instance.packs import pack_file
from familiar.rules.roles import method_root

from .packet import _collect


def life_method(instance, kind=None):
    with (method_root() / 'life-dossiers.toml').open('rb') as stream:
        method = tomllib.load(stream)
    if kind is not None and kind not in method['kind']:
        raise ValueError(f'unknown kind of fate: {kind}')
    lands = {}
    for pack in instance.packs:
        file = pack['data'].get('pack', {}).get('files', {}).get('life_dossiers')
        if file:
            with pack_file(pack, file).open('rb') as stream:
                kinds = tomllib.load(stream)
            lands[pack['id']] = {kind: kinds[kind]} if kind in kinds else (kinds if kind is None else {})
    if kind:
        method['kind'] = {kind: method['kind'][kind]}
    return {**method, 'land': lands}


def has_text(value):
    if isinstance(value, dict):
        return any(has_text(text) for text in value.values())
    return isinstance(value, str) and value.strip() not in {'', '-', '—'}


def dossiers(instance, selected):
    for item in _collect(instance.path('dossiers')):
        row = item['data']
        if row.get('feed') in selected:
            yield Path(item['locator']).relative_to(instance.root).as_posix(), row


@boundary('research')
def fate_plays(instance, feed=None):
    method = life_method(instance)
    selected = {folder.name for folder in folders(instance, feed)}
    rows = {}
    for path, dossier in dossiers(instance, selected):
        for play, entry in method['play'].items():
            if dossier.get('kind') != entry['kind']:
                continue
            done = (dossier.get('plays') or {}).get(play, {})
            ran = has_text(done.get('report')) and has_text(done.get('result'))
            key = (dossier['feed'], dossier['person'], play)
            if key not in rows or ran:
                rows[key] = {'feed': dossier['feed'], 'person': dossier['person'], 'dossier': dossier['id'],
                             'path': path, 'play': play, 'state': 'run' if ran else 'open',
                             'yield': entry['yield'], **({'report': done['report']} if ran else {})}
    return {'plays': list(method['play']), 'applicable': len(rows),
            'open': [row for row in rows.values() if row['state'] == 'open'],
            'run': [row for row in rows.values() if row['state'] == 'run']}


def only_typed_sheet(chapter, documents, pictures):
    # Flow identifies the strip. A paper filed in More or an aside does not count.
    flow = chapter.get('flow')
    refs = chapter.get('records', [])
    figures = chapter.get('figures', [])
    if flow is not None:
        refs = [refs[b['record']] for b in flow if type(b.get('record')) is int
                and 0 <= b['record'] < len(refs)]
        figures = [figures[b['figure']] for b in flow if type(b.get('figure')) is int
                   and 0 <= b['figure'] < len(figures)]
    media = [documents.get(ref.get('doc'), {}) for ref in refs]
    media.extend(key if isinstance(key, dict) else pictures.get(key, {})
                 for key in [chapter.get('picture'), *figures] if key)
    kinds = [item.get('kind') for item in media if item.get('asset') or item.get('snippets')
             or item.get('kind') in {DERIVED_PAPER, 'index'}]
    # An index with no image is text, while a typed reproduction is a medium.
    kinds = [kind for kind in kinds if kind != 'index']
    return bool(kinds) and all(kind == DERIVED_PAPER for kind in kinds)


@boundary('research')
def frontier(instance, feed=None, *, known=None):
    from .paper_reading import papers, read_whole, sheet_images

    selected = folders(instance, feed)
    if not selected:
        return []
    known = _known_people(instance) if known is None else known

    def canonical(person):
        return known.get(person, {}).get('id', person)

    by_feed = {}
    for path, row in dossiers(instance, {folder.name for folder in selected}):
        by_feed.setdefault(row['feed'], {}).setdefault(canonical(row['person']), []).append((path, row))

    result, carried = [], {}
    for folder in selected:
        feed_data = read(folder / 'feed.json', {})
        aliases = feed_data.get('persons', {})
        chapters = read(folder / 'chapters.json', [])
        documents = read(folder / 'documents.json', {})
        pictures = read(folder / 'pictures.json', {})
        issues, empty, unattributed = [], {}, []
        people = carried[folder.name] = set()
        for chapter in chapters:
            cid = chapter['id']
            missing = []
            if not has_text(chapter.get('reason_to_tell')):
                missing.append('reason')
            if only_typed_sheet(chapter, documents, pictures):
                missing.append('typed-sheet')
            if missing:
                issues.append({'page': cid, 'missing': missing})
            ids = chapter.get('fates', chapter.get('people', []))
            if (not ids and 'fates' not in chapter and has_text(chapter.get('gen', {}).get('who'))
                    or any(aliases.get(pid, pid) not in known for pid in ids)):
                unattributed.append(cid)
            for person in ids:
                pid = canonical(aliases.get(person, person))
                people.add(pid)
                entries = by_feed.get(folder.name, {}).get(pid, [])
                if not any(has_text(note.get('tell')) and has_text(note.get('source'))
                           for _, row in entries for note in row.get('tells', [])):
                    item = empty.setdefault(pid, {'person': pid, 'pages': [],
                                                  'dossiers': [p for p, _ in entries]})
                    if cid not in item['pages']:
                        item['pages'].append(cid)
        result.append({'feed': folder.name, 'pages': len(chapters), 'page_gaps': issues,
                       'empty_dossiers': list(empty.values()), 'unattributed_pages': unattributed,
                       'paper_orders': []})

    subjects = set().union(*carried.values())
    if subjects:
        orders, whole_images = [], {}
        for path, row, people in papers(instance, known):
            scope = subjects & people
            if not scope:
                continue
            images = sheet_images(row)
            whole = {pid for pid in scope if read_whole(row, pid, canonical)}
            for pid in whole:
                whole_images.setdefault(pid, set()).update(images)
            if scope - whole:
                orders.append((path, row, images, scope - whole))
        for path, row, images, missing in orders:
            missing = {pid for pid in missing if not images or not images <= whole_images.get(pid, set())}
            for report in result:
                persons = sorted(missing & carried[report['feed']])
                if persons:
                    report['paper_orders'].append({'record': row['id'], 'path': path, 'people': persons,
                                                   'kind': row['kind']})
    return result


def frontier_text(reports, lang):
    ru = lang == 'ru'
    out = ['## Что осталось узнать для лент' if ru else '## What the feeds still need']
    for report in reports:
        gaps = report['page_gaps']
        reason = [p['page'] for p in gaps if 'reason' in p['missing']]
        typed = [p['page'] for p in gaps if 'typed-sheet' in p['missing']]
        out += ['', f"### {report['feed']} ({report['pages']})"]
        for label, rows in (
            ('Зачем рассказывать не записано' if ru else 'Reason to tell missing', reason),
            ('В полосе только набранный лист' if ru else 'Typed sheet alone', typed),
            ('Герой без ссылки на дерево' if ru else 'Lead subject without a tree reference',
             report['unattributed_pages']),
            ('Судьбы без материала для рассказа' if ru else 'Fates without a sourced turn',
             [f"{p['person']} ({', '.join(p['pages'])})" for p in report['empty_dossiers']]),
        ):
            out.append(f"- {label} ({len(rows)}) · {', '.join(rows) or '—'}")
        n = len(report['paper_orders'])
        out.append(f"- {'Бумаги к полному чтению' if ru else 'Papers to read in full'} ({n})")
    return '\n'.join(out)


TARGET = re.compile(r'^answers:[ \t]*(junction|order|dossier)[ \t]+([\w@.-]+)[ \t]*$', re.M)
ORDER = re.compile(r'^- \*\*([\w.-]+)(?=[ \t]+→|\*\*)', re.M)
ORDERS_SECTION = re.compile(r'^## (?:Search orders|Research orders|Заказы поиска)[ \t]*\n(.*?)(?=^#{1,2} |\Z)',
                            re.M | re.S)


@boundary('research')
def brief_advice(instance, path, feed=None):
    selected = folders(instance, feed)
    if not selected:
        return []
    text = path.read_text(encoding='utf-8-sig')
    ids = {folder.name for folder in selected}
    declared_feed = re.search(r'^feed:[ \t]*([\w.-]+)[ \t]*$', text, re.M)
    if declared_feed:
        if declared_feed[1] not in ids:
            return [f'Unknown feed in brief: {declared_feed[1]}']
        ids = {declared_feed[1]}
    targets = TARGET.findall(text)
    if not targets:
        return ['Name what this search answers (answers: junction ID, answers: order ID, or answers: dossier ID).']
    types = {kind for kind, _ in targets}
    orders = set()
    if 'order' in types:
        for folder in selected:
            plan = folder / 'studio/plan.md'
            if folder.name in ids and plan.is_file():
                for block in ORDERS_SECTION.findall(plan.read_text(encoding='utf-8-sig')):
                    orders.update(ORDER.findall(block))
    known = {'order': orders}
    if 'dossier' in types:
        known['dossier'] = {row['id'] for _, row in dossiers(instance, ids)}
    if 'junction' in types:
        known['junction'] = {x['data'].get('id') for key in ('cases', 'versions')
                             for x in _collect(instance.path(key))}
    return [f'Unknown {kind} in brief: {ident}' for kind, ident in targets if ident not in known[kind]]
