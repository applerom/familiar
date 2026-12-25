# START_MODULE_CONTRACT: MOD-PAPER-IDENTITY
# PURPOSE: One sheet is one paper: sources that are the same sheet share a paper identity for the reader.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - sources join only through structured keys: one record (corpus or declared); one document address or the very same picture file only for a person both belong to [review: engine lead]
# - a catalogue, search form, film or image address never joins papers: one frame holds several acts [review: engine lead]
# - every source keeps its own title and citations; the paper field only names the source that shows the sheet [review: engine lead]
# - probable repeats that no key joins are listed for the editor, never joined by title [review: engine lead]
# CHANGES_WITH:
# - MOD-READER-GRAPH (marks the assembled graph before publication)
# - MOD-SUBJECT-CLOSURE (a paper and its repeats share disclosure)
# - MOD-PUBLICATION (source paper and named fields)
# :END_MODULE_CONTRACT
"""Different producers declare the same sheet under their own source ids: a pilot import,
a card service, a corpus record made later for a feed. The reader shows one tile for it."""
import json
import re
from itertools import combinations

# Addresses of one document: an Arolsen document, a FamilySearch index record, an act or a page of the Polish journals.
DOCUMENT = (
    (re.compile(r'familysearch\.org/ark:/61903/(1:1:[0-9A-Z-]+)', re.I), lambda m: 'fs:' + m.group(1).upper()),
    (re.compile(r'arolsen-archives\.org/(?:[a-z]{2}/)?document/(\d+)', re.I), lambda m: 'arolsen:' + m.group(1)),
    (re.compile(r'eli\.gov\.pl/(?:api/)?acts/([A-Z]+)/(\d{4})/(\d+)', re.I),
     lambda m: f'eli:{m.group(1).upper()}/{m.group(2)}/{m.group(3)}'),
    # A page of an official journal issue: Monitor Polski or Dziennik Ustaw, M1938178000000.pdf#page=8.
    (re.compile(r'(monitorpolski|dziennikustaw)\.gov\.pl/[MD](\d{4})(\d{3})\d*\.pdf#page=(\d+)', re.I),
     lambda m: f'{m.group(1).lower()}:{m.group(2)}/{int(m.group(3))}/p{m.group(4)}'),
)
# The source that shows the sheet: a corpus record of the sheet before a reading or an index line.
RANK = {'archive-record': 0, 'document-scan': 1, 'home-paper': 1, 'document': 2, 'record': 2,
        'index-entry': 3, 'import': 4}
SKIP = {'memory', 'snapshot', 'photo', 'family-photograph', 'period-picture'}
PICTURES = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.tif', '.tiff'}
# More sources on one address or one file than repeats of a paper ever reach: a catalogue page, not a repeat.
CROWD = 12


def document(url):
    for pattern, key in DOCUMENT:
        if isinstance(url, str) and (m := pattern.search(url)):
            return key(m)
    return None


def _record(paths, rid, cache):
    from familiar.instance.gate import file_text
    if rid not in cache:
        try:
            cache[rid] = json.loads(file_text(paths[rid], 'utf-8-sig'))
        except (OSError, ValueError):
            cache[rid] = {}
    return cache[rid]


def _pictures(instance, source, paths, cache):
    """Picture files a source can show: its own file first, then its record's capture."""
    files = []
    if isinstance(asset := source.get('asset'), str):
        files.append(instance.media_file(asset))
    if isinstance(local := source.get('local'), str):
        try:
            files.append(instance.path('originals') / local[8:] if local.startswith('archive:') else instance.local(local))
        except ValueError:
            files.append(instance.root / local)
    if (rid := source.get('record')) in paths:
        from familiar.reader.scans import selected_capture
        files.append(selected_capture(instance, _record(paths, rid, cache))[1])
    return [f for f in files if f is not None and f.suffix.lower() in PICTURES and f.is_file()]


def _people(graph, paths, records):
    """Who each source belongs to: the people citing it and the people its record names."""
    from familiar.instance.subjects import explicit_subjects
    aliases = graph.get('identityAliases', {})
    out = {}

    def add(sid, pid):
        if isinstance(sid, str) and isinstance(pid, str) and pid:
            out.setdefault(sid, set()).add(aliases.get(pid, pid))

    for pid, person in graph.get('people', {}).items():
        for field in ('names', 'events', 'facts', 'notes'):
            for row in person.get(field) or []:
                for sid in [*(row.get('sources') or []), *(row.get('provenance') or [])]:
                    add(sid, pid)
        for field in ('media', 'illustrations'):
            for item in person.get(field) or []:
                add(item.get('sourceSid') or item.get('sid'), pid)
    for sid, source in graph.get('sources', {}).items():
        if not isinstance(source, dict):
            continue
        for row in source.get('subjects') or []:
            add(sid, row.get('person') if isinstance(row, dict) else row)
        if source.get('record') in paths:
            for pid in explicit_subjects(_record(paths, source['record'], records)):
                add(sid, pid)
    return out


def groups(instance, graph):
    """Sets of source ids that are one paper, each with its showing source first.

    One record is one paper: a source's own corpus record, or the record it declares in `sheet` (an import
    keeps its import id in `record`, so it names the paper it repeats there). One document
    address or one picture file is one paper for the people both sources belong to: a page of a memory book
    or a census sheet names several people, each through a source of their own, and stays theirs. An image
    address alone joins nothing: one frame holds several acts, each cut for its own person. Nothing here reads
    a file's bytes: a build snapshot keeps present-only inputs empty, and identical empty files are no paper.
    """
    from familiar.checks.engine import record_paths
    sources = graph.get('sources', {})
    paths, records, parent = record_paths(instance), {}, {}
    people = _people(graph, paths, records)

    def root(key):
        parent.setdefault(key, key)
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    def join(sid, key):
        parent[root(('source', sid))] = root(key)

    def shared(sids):
        """Join sources of one address or picture unless each belongs to other people than the other."""
        for n, a in enumerate(sids):
            for b in sids[n + 1:]:
                theirs, ours = people.get(a, set()), people.get(b, set())
                if not theirs or not ours or theirs & ours:
                    join(a, ('source', b))

    addresses, files = {}, {}
    for sid, source in sources.items():
        if not isinstance(source, dict) or source.get('kind') in SKIP or source.get('excerpt'):
            continue
        rid = source.get('record') or (sid if sid in paths else None)  # as attribution reads it
        for key in (rid, source.get('sheet')):  # `sheet`: the record whose sheet this source repeats
            if isinstance(key, str) and key:
                join(sid, ('record', key))
        recorded = isinstance(rid, str) and rid in paths
        address = source.get('url') or ((_record(paths, rid, records).get('source') or {}).get('url') if recorded else None)
        if key := document(address):
            addresses.setdefault(key, []).append(sid)
        for file in _pictures(instance, source, paths, records)[:1]:
            files.setdefault(str(file.resolve()), []).append(sid)
    for sids in [*addresses.values(), *files.values()]:
        if 1 < len(sids) <= CROWD:
            shared(sids)
    members = {}
    for key in list(parent):
        if key[0] == 'source':
            members.setdefault(root(key), []).append(key[1])

    def showing(sid):
        # The corpus record of the sheet before a reading of it, an index line or an earlier import.
        source = sources[sid]
        rid = source.get('record') or (sid if sid in paths else None)
        return RANK.get(source.get('kind'), 5), rid not in paths, rid != sid, sid
    return [sorted(ids, key=showing) for ids in members.values() if len(ids) > 1]


def mark(instance, graph):
    """Name the showing source on every repeat of one paper; titles and citations stay where they are."""
    sources = graph.get('sources', {})
    for ids in groups(instance, graph):
        for sid in ids:
            sources[sid]['paper'] = ids[0]
    return graph


YEAR = re.compile(r'(?<!\d)(1[5-9]\d\d|20[0-2]\d)(?!\d)')
NUMBER = re.compile(r'(?<![\d.,])(\d{2,6})(?![\d.,])')


def repeats(instance, graph=None):
    """Pairs of papers one person cites that look like one sheet but share no key. The editor joins a repeat
    by writing the sheet's record (its corpus record, or the other source's id) into the repeat's record,
    or leaves them as two papers."""
    from .builder import _build
    graph = graph or _build(instance)
    sources = graph.get('sources', {})
    joined = {}
    for ids in groups(instance, graph):
        for sid in ids:
            joined[sid] = ids[0]
    from familiar.checks.engine import record_paths
    paths, records = record_paths(instance), {}
    # A paper is a source with a picture of its sheet; a report, a query capture or a note is not.
    papers = {sid for sid, s in sources.items() if isinstance(s, dict) and s.get('kind') not in SKIP
              and not s.get('excerpt') and _pictures(instance, s, paths, records)}
    cited = {}
    for pid, person in graph.get('people', {}).items():
        for field in ('names', 'events', 'facts'):
            for row in person.get(field, []) or []:
                for sid in [*(row.get('sources') or []), *(row.get('provenance') or [])]:
                    if sid in papers:
                        cited.setdefault(pid, set()).add(sid)
        for item in person.get('media', []) or []:
            if (sid := item.get('sourceSid') or item.get('sid')) in papers:
                cited.setdefault(pid, set()).add(sid)
    for sid in papers:
        for pid in sources[sid].get('subjects', []) or []:
            cited.setdefault(pid, set()).add(sid)
    found = {}
    for pid, sids in cited.items():
        for a, b in combinations(sorted(sids), 2):
            if joined.get(a, a) == joined.get(b, b) or (a, b) in found:
                continue
            ta, tb = sources[a].get('title') or '', sources[b].get('title') or ''
            years = set(YEAR.findall(ta)) & set(YEAR.findall(tb))
            numbers = (set(NUMBER.findall(ta)) & set(NUMBER.findall(tb))) - years
            if years and numbers:
                found[a, b] = {'papers': [{'id': sid, 'kind': sources[sid].get('kind'), 'title': sources[sid].get('title')}
                                          for sid in (a, b)],
                               'person': pid, 'shared': sorted(years | numbers)}
    return list(found.values())
