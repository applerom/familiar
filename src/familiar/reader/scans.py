# START_MODULE_CONTRACT: MOD-READER-SCANS
# PURPOSE: Resolve preserved captures named by adopted records and make web derivatives from their checked bytes.
# PRD_REF: docs/PRD.md#TRUST
# INVARIANTS:
# - selection and delivery resolve the same declared record references under the family or originals root [review: engine lead]
# - a missing mapped copy does not hide a confined family-relative capture [review: engine lead]
# - marked crops can use each explicitly named local sheet in a prose locator [review: engine lead]
# - browser images and PDF pages are re-encoded pixels; source metadata and paths never become media payloads [review: engine lead]
# - derivatives bind the exact source bytes and do not modify permanent media [review: engine lead]
# - source bytes, rendering parameters and decoder versions select a rendition under an explicit rendering revision [review: engine lead]
# - displayed portraits, image pairs and covers count as routes to the papers they show [review: engine lead]
# CHANGES_WITH:
# - MOD-DISPLAY-INPUTS
# - MOD-READER-DOCUMENTS
# :END_MODULE_CONTRACT
import hashlib
import io
import math
import re
from contextlib import closing
from pathlib import Path
from typing import NamedTuple

from familiar.instance.gate import observed, resolved, shared, within
from familiar.research.coverage_evidence import RESEARCH_TRACE, place_scope


class CaptureReference(NamedTuple):
    locator: str
    page: int | None = None


_FRAME_KEYS = ('locator', 'image', 'images', 'scan', 'scans', 'capture', 'captures',
               'saved_result', 'original', 'frame', 'full_frame', 'saved_frame',
               'file', 'path', 'crop', 'crops', 'saved_crop', 'rereadings')
_FRAME = re.compile(
    r'(?P<path>[^<>"|?*\r\n]+?\.(?:jpe?g|png|webp|tiff?|gif|bmp|pdf))'
    r'(?:#page=(?P<page>[1-9][0-9]{0,5}))?(?=$|[\s,#)\]])', re.IGNORECASE)
_LOCAL_START = re.compile(r'(?<![\w./:\\-])(?:archive:|captures[/\\]|originals[/\\])')
WEB_SIDE = 1800
# Raise when the encoded rendition changes. Reader layout and checks have their own keys.
RENDITION_VERSION = 1


def candidates(record, *, all_references=False):
    def extract(node):
        if isinstance(node, dict):
            for key in _FRAME_KEYS:
                yield from extract(node.get(key))
        elif isinstance(node, list):
            for item in node:
                yield from extract(item)
        elif isinstance(node, str):
            for part in re.split(r'[;\n]', node):
                value = part.strip(" \t`'\"")
                if '://' in value or value.startswith(('//', '\\\\')):
                    continue
                starts = [0]
                if all_references:
                    starts.extend(prefix.start() for prefix in _LOCAL_START.finditer(value) if prefix.start())
                for start in starts:
                    if match := _FRAME.match(value, start):
                        yield CaptureReference(match['path'], int(match['page']) if match['page'] else None)

    refs = dict.fromkeys(scan for section in (record.get('source'), record, record.get('collector_note'))
                         for scan in extract(section))
    # A saved page image is more precise and cheaper to serve than its whole book.
    return tuple(sorted(refs, key=lambda scan: scan.locator.lower().endswith('.pdf')))


def missing_images(instance, graph):
    """Records the tree cites whose named images are neither in the family nor in the source archive.

    Without the image the document page shows its reading alone; a hint, never a blocker.
    """
    import json
    from familiar.instance.gate import file_text, files_under
    cited = {source.get('record', sid) for sid, source in graph.get('sources', {}).items()}
    originals, result = instance.path('originals'), []
    for file in files_under(instance.path('records')):
        if file.suffix.lower() != '.json':
            continue
        try:
            record = json.loads(file_text(file, 'utf-8-sig'))
        except (OSError, ValueError):
            continue
        if not isinstance(record, dict) or record.get('id') not in cited or not (refs := candidates(record)):
            continue
        if not any((p := capture_path(instance, r)) and p.is_file() or observed(originals / r.locator).is_file() for r in refs):
            # An archive reference whose file sits in the family instead is a wrong prefix, not a lost image.
            moved = [r.locator[8:] for r in refs if r.locator.startswith('archive:')
                     and _present(instance, r.locator[8:])]
            result.append({'location': f"record:{record['id']}", 'images': [r.locator for r in refs][:3],
                           'message': (f'the image is in the family at {moved[0]}, not in originals; '
                                       'write that path without archive:') if moved else
                                      'names an image that is neither in the family nor in originals; '
                                      'the document page shows the reading without it'})
    return result


def paper_place(record):
    if record.get('record_role') != RESEARCH_TRACE and (scope := place_scope(record)):
        return scope['place']
    return None


def _asset_records(assets, source_records):
    for row in assets:
        origin, sid = row.get('origin'), row.get('source_id')
        rid = (origin.get('record') if isinstance(origin, dict) else None) or source_records.get(sid, sid)
        if rid:
            yield '/' + row['export'], rid


def registered_papers(assets, source_records):
    return _asset_records((row for row in assets if row.get('kind') in {'crop', 'document-scan'}), source_records)


def paper_findings(instance, feeds):
    """Find held images a family cannot open and chapter cuts with no card link."""
    from familiar.checks.engine import load, record_paths
    from familiar.instance.publication import restrict_graph
    from familiar.tree.builder import _build

    # Attribute the cards before adding the stories. A chapter's cast cannot
    # supply a person's link to a paper that the card never carried.
    graph = restrict_graph(instance, _build(instance, family_display=True), host_private=True)
    sources, people = graph.get('sources', {}), graph['people']
    assets = load(instance.path('media') / 'manifest.json', {}).get('assets', [])
    source_records = {sid: row.get('record') or sid for sid, row in sources.items()}
    asset_records = dict(_asset_records(assets, source_records))
    full_records = {source['record'] for source in sources.values() if source.get('record') and not source.get('excerpt')}

    def image_records(image):
        if isinstance(image, str):
            if rid := asset_records.get(image):
                yield rid
        elif image and (asset := image.get('asset')):
            sid = image.get('sourceSid') or image.get('sid')
            if rid := image.get('record') or source_records.get(sid) or asset_records.get(asset):
                yield rid
            for child in (image.get('ours'), image.get('orig'), image.get('originalAsset'), *image.get('portraits', [])):
                yield from image_records(child)

    def references(rows):
        return {sid for row in rows for field in ('sources', 'provenance') for sid in row.get(field, [])}

    card_records, weak_only = set(), {}
    for pid, person in people.items():
        if person.get('placeholder'):
            continue
        weak, strong = [], []
        for fact in person.get('facts', []):
            weight = fact.get('weight')
            (weak if isinstance(weight, (int, float)) and weight < .3 else strong).append(fact)
        cited = references([*strong, *person.get('names', []), *person.get('notes', []), *person.get('events', [])])
        weak_only[pid] = references(weak) - cited
        card_records.update(source_records[sid] for sid in cited if sid in source_records)
        for image in (person.get('portrait'), *person.get('media', []), *person.get('illustrations', [])):
            card_records.update(image_records(image))
    card_records.update(source_records[sid] for sid, source in sources.items()
                        if any(pid in weak_only and sid not in weak_only[pid] for pid in source.get('subjects', [])))

    cut_records, chapter_records = set(), set()

    def chapter_papers(chapter):
        for paper in chapter.get('records', []):
            visible_assets = [part.get('asset') for part in (paper, *paper.get('parts', [])) if part.get('asset')]
            if (rid := paper.get('record')) and visible_assets:
                cut_records.add(rid)
            if rid and (paper.get('full') or rid in full_records and not paper.get('excerpt')):
                chapter_records.add(rid)
            for asset in (*visible_assets, paper.get('full')):
                chapter_records.update(image_records(asset))
        for image in [chapter.get('picture'), *chapter.get('figures', [])]:
            chapter_records.update(image_records(image))
        for keepsake in chapter.get('keepsakes', []):
            records = set(image_records(keepsake))
            chapter_records.update(records)
            if any(owner in people for owner in keepsake['owners']):
                card_records.update(records)
        for extra in chapter.get('extras', []):
            chapter_papers(extra)

    for feed in feeds:
        if poster := feed.get('poster'):
            chapter_records.update(image_records(poster))
        elif cover := feed.get('cover'):
            chapter_records.update(image_records({'asset': cover, 'record': feed.get('_cover_record')}))
        for chapter in feed['chapters']:
            chapter_papers(chapter)
    unlinked = cut_records - card_records
    reachable = card_records | cut_records | chapter_records
    registered = {rid for asset, rid in registered_papers(assets, source_records)
                  if rid not in reachable and instance.media_file(asset)}
    unreachable, without_card = [], []
    for rid, file in sorted(record_paths(instance).items()):
        if rid in reachable and rid not in unlinked:
            continue
        try:
            record = load(file, {})
        except (OSError, ValueError):
            continue  # The instance report already names unreadable records.
        if not isinstance(record, dict) or record.get('id') != rid or record.get('record_role') == RESEARCH_TRACE:
            continue
        row = {'id': rid, 'title': record.get('title', '')}
        if rid not in reachable and not paper_place(record) and (rid in registered or selected_capture(instance, record)[1]):
            unreachable.append(row)
        if rid in unlinked:
            without_card.append(row)
    return {'unreachable': unreachable, 'feed_without_card': without_card}


def _present(instance, value):
    try:
        return instance.local(value).is_file()
    except ValueError:
        return False


def capture_path(instance, reference, *, resolve=resolved):
    """The file a reference names; a checked call looks each locator up on disk once."""
    return shared(instance, ('capture-path', reference.locator), lambda: _capture_path(instance, reference, resolve))


def _capture_path(instance, reference, resolve):
    locator = reference.locator
    originals = instance.path('originals')
    if locator.startswith('archive:'):
        from .documents import archive_member
        return archive_member(originals, locator[8:], resolve=resolve)
    requested = instance.root / locator
    source_root = getattr(instance, '_snapshot_source_root', instance.root)
    if Path(locator).is_absolute() and requested.is_relative_to(source_root):
        requested = instance.root / requested.relative_to(source_root)
    mapped = None
    if not Path(locator).is_absolute():
        try:
            mapped = instance.local(locator)  # captures/originals kept outside git resolve through the map
        except ValueError:
            mapped = None
        if mapped is not None and not within(mapped, instance.root) and mapped.is_file():
            return mapped
    path = resolve(requested)
    if within(path, instance.root) or within(path, originals):
        return path if path.is_file() or mapped is None else mapped
    return mapped


def selected_capture(instance, record):
    for reference in candidates(record):
        path = capture_path(instance, reference)
        if path and path.is_file():
            return reference, path
    return None, None


def _jpeg(image, max_side=WEB_SIDE):
    from PIL import Image, ImageOps

    image = ImageOps.exif_transpose(image)
    image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    pixels = image.convert('RGBA')
    clean = Image.new('RGB', pixels.size, 'white')
    clean.paste(pixels, mask=pixels.getchannel('A'))
    out = io.BytesIO()
    clean.save(out, 'JPEG', quality=89, optimize=True)
    return out.getvalue()


def first_page(raw):
    """A scan sent as PDF shows as its first page; None without the PDF reader."""
    try:
        import pypdfium2 as pdf
        with pdf.PdfDocument(raw) as source, closing(source[0]) as page:
            width, height = page.get_size()
            if not all(math.isfinite(side) and side > 0 for side in (width, height)):
                return None
            with closing(page.render(scale=min(2, WEB_SIDE / max(width, height)),
                                     may_draw_forms=False, draw_annots=False)) as bitmap:
                return _jpeg(bitmap.to_pil())
    except (ImportError, OSError, ValueError, IndexError):
        return None
    except Exception as error:  # pypdfium2 raises its own error type for a damaged file
        if type(error).__name__ == 'PdfiumError':
            return None
        raise


def _pdf(raw, number):
    import pypdfium2 as pdf

    stream = io.BytesIO()
    with pdf.PdfDocument(raw) as source, pdf.PdfDocument.new() as clean:
        if number is not None and number > len(source):
            return None
        for index in range(len(source)) if number is None else (number - 1,):
            with closing(source[index]) as page:
                width, height = page.get_size()
                with closing(page.render(scale=min(2, WEB_SIDE / max(width, height)),
                                         may_draw_forms=False, draw_annots=False)) as bitmap:
                    jpeg = _jpeg(bitmap.to_pil())
                with closing(clean.new_page(width, height)) as leaf:
                    image = pdf.PdfImage.new(clean)
                    image.load_jpeg(io.BytesIO(jpeg), inline=True)
                    image.set_matrix(pdf.PdfMatrix().scale(width, height))
                    leaf.insert_obj(image)
                    leaf.gen_content()
        clean.save(stream)
    body, trailer, tail = stream.getvalue().rpartition(b'\r\ntrailer\r\n')
    # PDFium assigns a random trailer ID to new PDFs. Keep the hex width so the
    # serialized offsets stay valid and identical pages produce identical bytes.
    identifier = hashlib.sha256(body).hexdigest()[:32].encode('ascii')
    tail = re.sub(rb'/ID\[<[0-9A-F]{32}><[0-9A-F]{32}>\]',
                  b'/ID[<' + identifier + b'><' + identifier + b'>]', tail, count=1)
    return body + trailer + tail


def derivative(raw, *, pdf=False, page=None, max_side=WEB_SIDE):
    """A missing decoder or unreadable image leaves the canonical reading available."""
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        from pillow_heif import register_heif_opener
        register_heif_opener()  # A phone photograph (HEIC, AVIF) opens like any other picture.
    except ImportError:
        pass
    try:
        if pdf:
            from pypdfium2 import PdfiumError
            try:
                return _pdf(raw, page)
            except PdfiumError:
                return None
        with Image.open(io.BytesIO(raw)) as image:
            return _jpeg(image, max_side)
    except (ImportError, OSError, ValueError, Image.DecompressionBombError):
        return None
