"""Bind a desk film to its approved export and assess each catalogued frame."""

from hashlib import sha256
import json
import sys
from urllib.parse import urlsplit

from familiar.reader.assets import bind_image_origin, contained


MAX_BYTES = 24_000_000
MAX_SECONDS = 90
OPEN_LICENSES = {'cc0', 'cc0-1.0', 'public domain', 'cc by 4.0', 'cc-by-4.0', 'cc by 3.0', 'cc-by-3.0'}


def _credits(rows):
    result = []
    for row in rows:
        credit = {key: row[key] for key in ('title', 'holder', 'license')}
        if 'note' in row:
            credit['note'] = row['note']
        if not all(isinstance(value, str) and value.strip() for value in credit.values()):
            raise ValueError('A film credit needs a name, holder and rights statement')
        if url := row.get('url'):
            address = urlsplit(url)
            if address.scheme not in {'http', 'https'} or not address.hostname:
                raise ValueError('Film credits link to an http or https source page')
            credit['url'] = url
        result.append(credit)
    return result


def _distribution(row):
    return bool(row.get('license') and (row['license'].strip().casefold() in OPEN_LICENSES
                                       or row.get('film_distribution') is True))


def _mp4(data):
    # Accept a bounded ISO base media file with a movie and media data. A film
    # is intentionally supplied as a finished export, never as an uploaded source.
    if not 16 <= len(data) <= MAX_BYTES or data[4:8] != b'ftyp':
        raise ValueError(f'Supply a finished MP4 film no larger than {MAX_BYTES // 1_000_000} MB')
    boxes = set()
    at = 0
    while at + 8 <= len(data):
        size = int.from_bytes(data[at:at + 4], 'big')
        kind = data[at + 4:at + 8]
        if size < 8 or kind not in {b'ftyp', b'moov', b'mdat', b'free'}:
            break
        boxes.add(kind)
        at += size
    if at != len(data) or not {b'ftyp', b'moov', b'mdat'} <= boxes:
        raise ValueError('Film is not a complete MP4 export')
    return data


def _sound_track(data):
    """Read the handler of each track in the same bytes whose digest was approved."""
    def boxes(start, end):
        while start < end:
            if end - start < 8:
                raise ValueError('incomplete MP4 box header')
            size = int.from_bytes(data[start:start + 4], 'big')
            header = 8
            if size == 1:
                header = 16
                size = int.from_bytes(data[start + 8:start + 16], 'big')
            if size == 0 and header == 8:
                size = end - start
            if size < header or start + size > end:
                raise ValueError('invalid MP4 track box size')
            yield data[start + 4:start + 8], start + header, start + size
            start += size

    def children(parent, kind):
        return [box for box in boxes(*parent) if box[0] == kind]

    audio = False
    for _, start, end in children((0, len(data)), b'moov'):
        for _, left, right in children((start, end), b'trak'):
            media = children((left, right), b'mdia')
            handlers = children(media[0][1:], b'hdlr') if len(media) == 1 else []
            if len(handlers) != 1 or handlers[0][2] - handlers[0][1] < 12:
                raise ValueError('MP4 track has no readable media handler')
            at = handlers[0][1]
            audio |= data[at + 8:at + 12] == b'soun'
    return audio


def _frames(instance, manifest, rows):
    from familiar.feeds.builder import _Feed, context

    token = context.set(instance)
    try:
        catalogue = _Feed(manifest.parent)
        if not isinstance(rows, list) or not rows:
            raise ValueError('List every frame with at and a picture key from pictures.json')
        frames = []
        for row in rows:
            if not isinstance(row, dict) or set(row) != {'at', 'picture'} or not isinstance(row['picture'], str):
                raise ValueError('List every frame with at and a picture key from pictures.json')
            at, key = row['at'], row['picture']
            if type(at) not in (int, float) or not 0 <= at <= MAX_SECONDS or frames and at < frames[-1][0]['at']:
                raise ValueError(f'Frame times must be in order and between 0 and {MAX_SECONDS} seconds')
            image = catalogue.picture(key, manifest.name)
            if image is None:
                raise ValueError(f'Frame {at:g}s: register picture {key!r} in pictures.json with its image file')
            bind_image_origin(instance, image)
            title = image.get('title') or image.get('caption')
            if isinstance(title, dict):
                title = title.get(instance.source_language)
            holder = image.get('holder') or image.get('credit')
            credit = {'at': at, 'title': title or key, 'holder': holder or '', 'license': image.get('license') or ''}
            if holder and credit['license']:
                credit.update(_credits([credit | {'url': image.get('url')}])[0])
            frames.append((credit, key, image))
        return frames
    finally:
        context.reset(token)


def _outside_frames(instance, films):
    from familiar.feeds.service import _materialize, folders
    from familiar.instance.gallery import photographs, outside_originals
    from familiar.instance.publication import PaperWords, restrict_graph
    from familiar.tree.builder import _build

    photos = photographs(instance)
    hidden = outside_originals(photos)
    graph = _build(instance)
    graph['feeds'] = [_materialize(instance, folder)[0] for folder in folders(instance)]
    # Project catalog entries with the normal tree, papers and every feed so a
    # shared image cannot lose protection by moving to another placement.
    chapters = [{'id': str(n), 'figures': [image]} for n, (_, _, image) in enumerate(films)]
    graph['feeds'].append({'id': 'film-frames', 'chapters': chapters})
    paper_words = PaperWords()
    outside = restrict_graph(instance, graph, paper_words=paper_words)['feeds']
    shown = outside[-1]['chapters']

    decisions = [frame_denial(image, next(iter(chapter.get('figures', [])), {}), photos, hidden)
                 for (_, _, image), chapter in zip(films, shown, strict=True)]
    titles = {feed['id']: feed.get('title', {}) for feed in outside[:-1]}
    return iter(decisions), titles, paper_words


def frame_denial(image, projected, photos, hidden):
    asset = image.get('asset')
    if (not asset or projected.get('asset') != asset or asset.lstrip('/') in hidden
            or image.get('family_only') or image.get('unidentified_people')):
        return 'the picture or its paper is withheld outside the family'
    if 'subjects' not in image and not (image.get('record') or image.get('_image_records')) and asset.lstrip('/') not in photos:
        return 'its subjects are undeclared'
    if not (image.get('holder') or image.get('credit')) or not _distribution(image):
        return 'its rights do not allow distributing the cut'
    for part in ('orig', 'ours'):
        if part in image:
            child, visible = image[part], projected.get(part, {})
            if reason := frame_denial(child if isinstance(child, dict) else {'asset': child},
                                      visible if isinstance(visible, dict) else {'asset': visible}, photos, hidden):
                return reason
    return None


def read_film(instance, feed_id, manifest, film, inputs):
    name = f'films/{feed_id}.mp4'
    if film['asset'] != '/' + name:
        raise ValueError('Film asset must be /' + name)
    caption = film['caption']
    lines = list(caption.values()) if isinstance(caption, dict) else [caption]
    if not lines or not all(isinstance(line, str) and line.strip() for line in lines):
        raise ValueError('A film needs a line under its poster')
    media = contained(instance.path('media'), name)
    with media.open('rb') as handle:
        mp4 = _mp4(handle.read(MAX_BYTES + 1))
    if film.get('sha256') != sha256(mp4).hexdigest():
        raise ValueError('sha256 must match the approved MP4; review the finished file and record its SHA-256')
    inputs[media] = mp4
    frames = _frames(instance, manifest, film.get('frames'))
    music = film.get('music', [])
    output = {'asset': film['asset'], 'caption': caption, 'frames': [credit for credit, _, _ in frames],
              'music': _credits(music)}
    findings = [f"music ({row['title']}): its rights do not allow distributing the cut"
                for row in music if not _distribution(row)]
    try:
        if _sound_track(mp4) and not music:
            findings.append('the MP4 contains a sound track with no music credits')
    except ValueError as error:
        findings.append(f'the MP4 sound tracks could not be checked: {error}')
    return output, frames, findings, mp4


def desk_films(instance, graph, inputs, *, warnings=None):
    """Add only named films of the feeds in the checked desk generation."""
    files = {}
    pending = []
    for feed in graph.get('feeds', []):
        feed_id = feed['id']
        manifest = contained(instance.path('feeds'), f'{feed_id}/film.json')
        raw = inputs[manifest] = manifest.read_bytes() if manifest.is_file() else None
        if raw is None:
            continue
        try:
            film = json.loads(raw)
            film_view, frames, audio_findings, mp4 = read_film(instance, feed_id, manifest, film, inputs)
            feed['film'] = film_view
            files[film_view['asset'][1:]] = mp4
            pending.append((feed, frames, audio_findings))
            if share_text := film.get('shareText'):
                lines = list(share_text.values()) if isinstance(share_text, dict) else [share_text]
                if not all(isinstance(line, str) and line.strip() for line in lines):
                    raise ValueError('Film share text must be plain text')
                feed['film']['shareText'] = share_text
        except (KeyError, OSError, TypeError, ValueError) as error:
            raise ValueError(f'{feed_id}/film.json: {error}') from error
    if pending:
        from familiar.instance.publication import check_public_files, scan
        decisions, titles, paper_words = _outside_frames(instance, [frame for _, frames, _ in pending for frame in frames])
        for feed, frames, audio_findings in pending:
            blocked = [f"frame {credit['at']:g}s ({key}): {reason}" for credit, key, _ in frames
                       if (reason := next(decisions))]
            blocked.extend(audio_findings)
            feed['film']['shareable'] = not blocked
            if blocked:
                feed['film'].pop('shareText', None)
            elif title := titles.get(feed['id']):
                try:
                    title = scan(instance, {'id': feed['id'], 'title': title}, 'feed',
                                 paper_words=paper_words).get('title', {})
                    check_public_files(instance, {'title.json': json.dumps(title).encode()}, paper_words)
                except ValueError:
                    pass  # The approved cut can travel without a title.
                else:
                    if any(title.values()):
                        feed['film']['shareTitle'] = title
            elif title := {lang: text for lang, text in titles.get(feed['id'], {}).items() if text.strip()}:
                feed['film']['shareTitle'] = title
            for reason in blocked:
                message = f"{feed['id']}/film.json: family playback only, {reason}"
                if warnings is None:
                    print(message, file=sys.stderr)
                else:
                    warnings.append(message)
    return files
