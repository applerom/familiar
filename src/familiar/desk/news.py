# PURPOSE: Compare successful desk editions and carry recent, still-readable additions into Stories.
import json
from datetime import UTC, datetime, time, timedelta

from familiar.instance.edition import announcement_targets

from .model import sha


def _key(row):
    if 'feed' in row:
        return ('chapter', row['feed'], row['chapter']) if 'chapter' in row else ('feed', row['feed'])
    if 'person' in row:
        return ('person', row['person'])
    return ('paper', row['paper'])


def _portrait(person):
    """A first face or a first curated portrait; replacement crops are edits."""
    if not person or person.get('living') is not False:
        return 0
    pair = person.get('portrait') or {}
    if pair.get('asset') and (pair.get('ours') or {}).get('asset'):
        return 2
    media = person.get('media', [])
    if any(m.get('asset') and m.get('photo') and m.get('kind') == 'family-photograph' for m in media):
        return 1
    return int(any(ours.get('kind') == 'photo-restoration' and ours.get('versions')
                   for m in [*media, *person.get('illustrations', [])] if (ours := m.get('ours'))))


def _visible(graph):
    people, papers, feeds = announcement_targets(graph)
    photos = {m.get('sourceSid') or m.get('sid')
              for person in graph['people'].values() for m in person.get('media', []) if m.get('photo')}
    papers -= photos
    papers = {sid for sid in papers if graph['sources'][sid].get('kind') != 'memory'}
    return ({('chapter', fid, cid): {'feed': fid, 'chapter': cid}
             for fid, chapters in feeds.items() for cid in chapters}
            | {('person', pid): {'person': pid} for pid in graph['people'] if pid in people}
            | {('paper', sid): {'paper': sid} for sid in graph['sources'] if sid in papers})


def _aliases(graph, pid):
    pid = graph.get('identityAliases', {}).get(pid, pid)
    return graph.get('presentationAliases', {}).get(pid, pid)


def recent(graph, previous, now):
    """Return only current destinations, retaining their first-delivery deadline."""
    current = _visible(graph)
    before = _visible(previous)
    hidden = {_key(row) for row in graph.get('hiddenAnnouncements', [])}
    carried = {}
    for row in previous.get('announcements', []):
        expires = row.get('expires')
        if type(expires) is int and expires > now.timestamp() * 1000:
            key = _key(row)
            if key[0] == 'person':
                key = ('person', _aliases(graph, key[1]))
            carried[key] = max(expires, carried.get(key, 0))

    people = {}
    for pid, person in previous['people'].items():
        if ('person', pid) in before:
            shown = _aliases(graph, pid)
            people[shown] = max(people.get(shown, 0), _portrait(person))

    deadline = datetime.combine(now.date() + timedelta(days=7), time(), tzinfo=UTC)
    expires = int(deadline.timestamp()) * 1000
    for key, row in current.items():
        kind, target, *_ = key
        if key in hidden or kind == 'chapter' and ('feed', target) in hidden:
            continue
        if kind == 'person':
            face = _portrait(graph['people'][target])
            old_face = people.get(target, 0)
            if face < old_face:
                continue  # A withdrawn portrait must not stay in the news.
            added = target not in people or face > old_face
        else:
            added = key not in before
        if added or key in carried:
            yield row | {'expires': expires if added else carried[key]}


def for_delivery(graph, out, manifest, family_id):
    """The last committed desk is the baseline, including when a reader cache is reused."""
    if manifest.get('schema_version') == 1 and manifest.get('family_id') == family_id:
        try:
            raw = (out / 'graph.json').read_bytes()
            previous = json.loads(raw) if sha(raw) == manifest['files']['graph.json'] else None
        except (OSError, ValueError, KeyError):
            previous = None  # An absent or incomplete previous desk cannot establish arrivals.
        if previous and (rows := list(recent(graph, previous, datetime.now(UTC)))):
            graph['announcements'] = [*graph.get('announcements', []), *rows]
    graph.pop('hiddenAnnouncements', None)
