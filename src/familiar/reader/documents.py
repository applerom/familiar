# START_MODULE_CONTRACT: MOD-READER-DOCUMENTS
# PURPOSE: Pair locally preserved records with their checked capture and literal reading.
# PRD_REF: docs/PRD.md#TRUST
# INVARIANTS:
# - document pages render only corpus references approved by the reader projection [test: tests/gate/test_data_guarantees.py::test_f2_record_subject_cannot_be_omitted]
# - document pages escape literal fields and link only citations approved by the reader projection [review: engine lead]
# - a preserved document derivative cannot outlive its source checksum [review: engine lead]
# - a held image cannot become an approved capture just by entering the renderer under another source id [test: scripts/check_demo_visibility.py::check_sign_renditions]
# - arbitrary local JSON cannot substitute for a canonical record [review: engine lead]
# - feed document provenance and local page links follow the canonical record; excerpts never gain full links [review: engine lead]
# - document pages retain the record title, a local return link and the fictional-family notice [review: engine lead]
# - local source delivery retains inferred subjects and cannot restore an excluded document [review: engine lead]
# - delivering a local asset preserves its evidentiary source kind; only an exact approved photograph gets a portrait display reference [review: engine lead]
# - private memory captions identify the telling without acquiring a document delivery route [review: engine lead]
# - declared place papers use the same checked document delivery as card papers, in the family reader only [review: engine lead]
# - a marked sheet is family-only and must still match the record, crop and sheet bytes [review: engine lead]
# CHANGES_WITH:
# - MOD-PUBLICATION (declared reader surfaces and outside document exclusion)
# - MOD-FAMILY-WRITER (the sole filesystem and generation boundary)
# - docs/reader-export.md
# :END_MODULE_CONTRACT
import hashlib
import html
import json
import re
import stat
from collections import defaultdict
from pathlib import Path

from .assets import publication_bytes, sha256
from .crop_match import bound_reference
from .scans import WEB_SIDE, CaptureReference, capture_path, derivative, first_page, paper_place, registered_papers, selected_capture

def _is_link(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0)
    )


def archive_member(root, relative, *, resolve=None):
    """Resolve an `archive:` relative path under `originals`, allowing mounted subfolder junctions.

    Refuses absolute paths, `..` traversal, symlinked files, and anything escaping either the
    resolved `root` or the target of an intermediate directory junction inside `root`.
    """
    raw = str(relative).replace('\\', '/')
    if not raw or raw.startswith('/') or Path(relative).is_absolute():
        return None
    parts = [p for p in raw.split('/') if p not in ('', '.')]
    if not parts or any(p == '..' for p in parts):
        return None
    root_real = root.resolve()
    candidate = root_real.joinpath(*parts)
    file = (resolve or Path.resolve)(candidate)
    if file.is_relative_to(root_real):
        return file
    # Allow a regular (non-link) path inside a directory junction mounted under root_real.
    cur = root_real
    mount = None
    for part in parts[:-1]:
        cur = cur / part
        try:
            info = cur.lstat()
        except OSError:
            return None
        if _is_link(info):
            target = cur.resolve()
            if not target.is_dir():
                return None
            mount = target
            cur = target
    if mount is None:
        return None
    try:
        if _is_link((cur / parts[-1]).lstat()):
            return None
    except FileNotFoundError:
        pass
    except OSError:
        return None
    return file if file.is_relative_to(mount) else None


BACK_SCRIPT = 'sources/document-back.js'
_BACK = b"""document.getElementById('document-back').addEventListener('click', (event) => {
  if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  if (window.navigation?.canGoBack || (document.referrer && history.length > 1)) {
    event.preventDefault();
    history.back();
  } else if (window.opener || history.length <= 1) {
    // Opened in its own tab from a story or a card: going back means returning to that tab.
    event.preventDefault();
    window.close();
    setTimeout(() => { location.href = event.target.href; }, 150);
  }
});
"""


PROSE_URL = re.compile(r'https://[^\s<>()\[\]«»“”…"\']+')
_VGD_VENUE = re.compile(r'((?:форум )?ВГД),\s*$', re.I)


def paper_preview(text, limit=200):
    """Keep complete words, including a citation whose address crosses the limit."""
    for token in re.finditer(r'\S+', text):
        if token.end() > limit:
            end = token.end() if token.start() == 0 or (
                token.start() < limit and PROSE_URL.search(token[0])) else token.start()
            return text[:end].rstrip() + ('…' if end < len(text) else '')
    return text


def record_page(record, title='', language='en', fictional_family=False, *, scan=None, others=(), paper=None,
                citations=()):
    from .export import omit_external_references

    esc = lambda value: html.escape(str(value))
    clean = lambda value: omit_external_references(str(value))

    def prose(value):
        text = str(value)
        parts, end = [], 0
        if citations:
            for match in PROSE_URL.finditer(text):
                href = match[0].rstrip('.,;!?')
                if href not in citations:
                    continue
                before = text[end:match.start()]
                vgd = href.startswith('https://forum.vgd.ru/')
                venue = _VGD_VENUE.search(before) if vgd else None
                label = venue[1] if venue else 'forum.vgd.ru' if vgd else 'Telegram'
                parts.append(esc(clean(before[:venue.start()] if venue else before)))
                parts.append(f'<a href="{esc(href)}" target="_blank" rel="noopener noreferrer">{esc(label)}</a>')
                end = match.start() + len(href)
        parts.append(esc(clean(text[end:])))
        return ''.join(parts)

    def literal(value):
        if isinstance(value, dict):
            return '<table>' + ''.join(f'<tr><th>{esc(k)}</th><td>{literal(v)}</td></tr>'
                                      for k, v in value.items()) + '</table>'
        if isinstance(value, list):
            return '<ol>' + ''.join(f'<li>{literal(v)}</li>' for v in value) + '</ol>'
        return '' if value is None else prose(value)
    rows = ''.join(f'<tr><th>{esc(k)}</th><td>{literal(v)}</td></tr>'
                   for k, v in record.get('fields', {}).items() if v not in (None, '', {}, []))
    events = ''.join(f'<li>{prose(e.get("date", ""))} {prose(e.get("place_text", ""))} {prose(e.get("text", ""))}</li>'
                     for e in record.get('events', []))
    labels = {
        'ru': ('Назад', 'Вымышленная семья · демонстрация', 'Открыть снимок в полном размере', 'Открыть PDF'),
        'pl': ('Wróć', 'Fikcyjna rodzina · demonstracja', 'Otwórz skan w pełnym rozmiarze', 'Otwórz PDF'),
        'sv': ('Tillbaka', 'Påhittad familj · demonstration', 'Öppna bilden i full storlek', 'Öppna PDF'),
        'en': ('Back', 'Fictional family · demonstration', 'Open scan at full size', 'Open PDF'),
    }
    back, demo, enlarge, pdf = labels.get(language, labels['en'])
    fictional = f'<p role="note">{demo}</p>' if record.get('fictional') or fictional_family else ''
    if isinstance(title, dict):
        title = title.get(language) or next(iter(title.values()), '')
    # The same document in the family's other languages: the reader opens its own, the page offers the rest.
    switch = ''.join(f' · <a href="{esc(href)}" hreflang="{esc(tag)}" lang="{esc(tag)}">{esc(tag.upper())}</a>'
                     for tag, href in others)
    visual = ''
    if scan:
        url = esc(scan)
        visual = (f'<p><a href="{url}">{pdf}</a></p>' if scan.endswith('.pdf') else
                  f'<a class="document-scan" href="{url}" aria-label="{enlarge}"><img src="{url}" alt="{esc(title)}"></a>')
    reading = record.get('reading')
    content = (f'<p>{literal(reading)}</p>' if reading else '')
    content += f'<table>{rows}</table>' if rows else ''
    content += f'<ul>{events}</ul>' if events else ''
    content = f'<div class="document-reading">{content}</div>' if content else ''
    action = f'<div class="paper-remark" data-paper-removal="{esc(paper)}"></div>' if paper else ''
    return (f'<!doctype html><html lang="{esc(language)}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{esc(title)}</title>'
            '<style>body{margin:0;background:var(--paper,#f6f1e7);color:var(--ink,#1f2a26);'
            'font:var(--t-ui,15px)/1.5 var(--font-ui,system-ui)}'
            '.document-page{box-sizing:content-box;max-width:var(--measure,680px);margin:auto;'
            'padding:var(--s5,24px) var(--gutter,20px) var(--s8,64px);overflow-wrap:anywhere}'
            '.document-page a{color:var(--act,#2f5b48)}'
            '.document-page h1{margin:var(--s4,16px) 0;'
            'font:500 var(--t-xl,30px)/var(--lh-tight,1.18) var(--font-story,Georgia)}'
            '.document-scan{display:block;margin-bottom:var(--s5,24px);background:var(--paper-deep,#ece4d4)}'
            '.document-scan img{width:100%;height:auto;display:block;border-radius:var(--r-xs,4px)}'
            '.document-reading{background:var(--doc-paper,#fbf5e4);color:var(--doc-ink,#4a3a26);'
            'padding:var(--s4,16px);border-radius:var(--r-xs,4px)}'
            '.document-reading p{white-space:pre-wrap;margin-top:0}'
            '.document-page table{width:100%;table-layout:fixed;border-collapse:collapse}'
            '.document-page th,.document-page td{padding:.4rem;text-align:start;vertical-align:top;'
            'border-bottom:1px solid var(--rule,#ddd3c1)}'
            '.document-page th{width:32%}.document-page td table{font-size:inherit}</style>'
            f'<script defer src="/{BACK_SCRIPT}"></script></head><body><main class="document-page">'
            f'<a id="document-back" href="/">← {back}</a>{switch}{fictional}<h1>{esc(title)}</h1>{visual}'
            f'{content}{action}</main></body></html>').encode()


def _translated_record(record, texts):
    """A record's retelling in another language from the card translations; its reading stays as written."""
    def one(value):
        # Nested tables and lists of a retelling translate cell by cell.
        if isinstance(value, dict):
            return {one(k): one(v) for k, v in value.items()}
        if isinstance(value, list):
            return [one(v) for v in value]
        return texts.get(value.strip(), value) if isinstance(value, str) else value
    record = dict(record)
    if isinstance(record.get('fields'), dict):
        record['fields'] = {one(key): one(value) for key, value in record['fields'].items()}
    if isinstance(record.get('events'), list):
        record['events'] = [dict(e, text=one(e.get('text'))) if isinstance(e, dict) else e for e in record['events']]
    return record


def _rendition(file, reference, record, name, generated, bindings, rendered, *, expected=None,
               max_side=WEB_SIDE, withheld=()):
    from familiar.instance.writer import cached_rendition, content_digest

    suffix = Path(name).suffix.lower()
    if suffix not in {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.tif', '.tiff', '.bmp', '.pdf'}:
        return None
    selector = reference.page if reference else None
    extension = 'pdf' if suffix == '.pdf' else 'jpg'
    # Several graph entries can use the same checked scan in one projection.
    key = file, selector, extension, max_side
    if key not in rendered:
        digest = sha256(file)
        # A registered entry and a capture locator can point at the same bytes.
        if digest in withheld or expected and digest != expected:
            return None
        def render():
            raw = file.read_bytes()
            if content_digest(raw) != digest:
                raise ValueError('record capture changed during read')
            return derivative(raw, pdf=extension == 'pdf', page=selector, max_side=max_side)
        validate = (lambda raw: publication_bytes(raw, 'scan.jpg')) if extension == 'jpg' else None
        parameters = [digest, selector, WEB_SIDE] if extension == 'pdf' else [digest, max_side]
        rendered[key] = digest, cached_rendition(extension, parameters, render, validate=validate)
    digest, content = rendered[key]
    if expected and digest != expected:
        return None
    if reference:
        note = record.get('collector_note')
        checks = note.get('frame_sha256') if isinstance(note, dict) else None
        expected = checks.get(reference.locator) if isinstance(checks, dict) else None
        if expected and expected != digest:
            return None
    if content is None:
        return None
    derivative_digest = content_digest(content)
    if derivative_digest in withheld or digest in withheld:
        return None
    name = f'sources/scans/{digest[:20]}-{derivative_digest}.{extension}'
    generated[name] = content
    bindings[name] = digest
    return '/' + name


def _marked_sheets(instance, graph, records, media, generated, bindings, rendered):
    """Use attributed, already restricted cuts to select an exact family-only rendition."""
    from familiar.instance.publication import event_kind
    from familiar.instance.subjects import protected_record
    from familiar.research.coverage_evidence import RESEARCH_TRACE

    positions, readings, attached = defaultdict(dict), {}, defaultdict(list)
    for name, (row, _) in media.items():
        if isinstance(placements := row.get('cut_placements'), dict):
            for rid, placement in placements.items():
                positions[rid]['/' + name] = (placement, row['sha256'])

    def show(rid, spec):
        record = records.get(rid)
        if not record or protected_record(record) or record.get('excerpt') or record.get('record_role') == RESEARCH_TRACE:
            return None
        if any(event_kind(event) == 'address' for event in record.get('events', [])):
            return None
        placement, digest = spec
        ref = bound_reference(record, placement, digest)
        path = capture_path(instance, ref) if ref else None
        if path and path.is_file():
            image = _rendition(path, ref, record, ref.locator, generated, bindings, rendered,
                               expected=placement['sheet_sha256'], max_side=3000)
            if image:
                return {'asset': image, 'box': placement['box']}
        return None

    chapter_sheets = defaultdict(dict)

    def chapters(node):
        if isinstance(node, list):
            for child in node:
                chapters(child)
        elif isinstance(node, dict):
            rid = node.get('record')
            if rid in positions and not node.get('excerpt') and ('read' in node or 'parts' in node):
                for part in [node, *node.get('parts', [])]:
                    asset = part.get('asset')
                    if spec := positions[rid].get(asset):
                        sheet = chapter_sheets.get(rid, {}).get(asset) or show(rid, spec)
                        if sheet:
                            chapter_sheets[rid][asset] = sheet
                            readings.setdefault((rid, asset), part.get('read'))
            for child in node.values():
                chapters(child)

    chapters(graph.get('feeds', []))
    sources = graph['sources']
    for person in graph.get('people', {}).values():
        for image in person.get('media', []):
            sid = image.get('sourceSid') or image.get('sid')
            rid = image.get('record') or sources.get(sid, {}).get('record')
            asset = image.get('asset')
            if not image.get('photo') and asset in positions.get(rid, {}):
                attached[sid].append(asset)
                if isinstance(image.get('description'), str):
                    readings[(rid, asset)] = image['description']

    card_sheets = {}
    for sid, source in sources.items():
        rid = source.get('record')
        record = records.get(rid)
        if not record or not source.get('asset') or source.get('excerpt'):
            continue
        for asset in dict.fromkeys([*attached[sid], *chapter_sheets.get(rid, ()), *positions.get(rid, ())]):
            spec = positions.get(rid, {}).get(asset)
            sheet = chapter_sheets.get(rid, {}).get(asset) or (show(rid, spec) if spec else None)
            if sheet:
                read = readings.get((rid, asset))
                card_sheets[sid] = dict(sheet, read=read) if read else sheet
                break
        if sid not in card_sheets and isinstance(crops := record.get('crops'), list):
            for crop in crops:
                if not isinstance(crop, dict) or not crop.get('cut_placement') or not isinstance(crop.get('image'), str):
                    continue
                cut = capture_path(instance, CaptureReference(crop['image']))
                if cut and cut.is_file() and sha256(cut) == crop.get('sha256'):
                    if sheet := show(rid, (crop['cut_placement'], crop['sha256'])):
                        card_sheets[sid] = sheet
                        break
    if chapter_sheets or card_sheets:
        graph['markedSheets'] = {
            'records': {rid: {asset.lstrip('/'): sheet for asset, sheet in cuts.items()}
                        for rid, cuts in chapter_sheets.items()},
            'sources': card_sheets,
        }


def _local_sources(instance, graph, media, *, host_private=False, withheld=(), withdrawn_records=()):
    """Return document pages, their web derivatives, and original-byte digests."""
    generated, bindings, rendered = {}, {}, {}
    records = {}
    from familiar.checks.engine import _known_people, life_status
    from familiar.instance.subjects import _excerpt, closure, fileless_memory, protected_record
    from familiar.instance.writer import cached, cached_rendition, content_digest, payload_bytes, semantic_digest
    from familiar.tree.builder import read_json
    privacy = read_json(instance.path('privacy'), {})
    privacy_digest = semantic_digest(privacy)
    known = _known_people(instance) if not host_private else {}
    from .graph import card_memory
    memory = card_memory(instance)
    memory_digests = {lang: semantic_digest(texts) for lang, texts in memory.items()}
    registered = {}
    for name, (row, _) in media.items():
        if row.get('source_id'):
            registered.setdefault(row['source_id'], name)
    attached, photographed = {}, {}
    for person in graph.get('people', {}).values():
        portrait = person.get('portrait', {})
        original = portrait.get('asset', '').lstrip('/')
        if original in media and (portrait.get('ours') or {}).get('kind') == 'photo-restoration':
            photographed.setdefault(media[original][1], set()).add((original, portrait.get('record')))
        for image in person.get('media', []) + person.get('illustrations', []):
            asset = image.get('asset', '').lstrip('/')
            if asset in media:
                for key in ('sid', 'sourceSid'):
                    if image.get(key):
                        attached[image[key]] = asset
    from familiar.instance.gate import file_text
    for file in sorted(instance.path('records').rglob('*.json')):
        value = json.loads(file_text(file, 'utf-8-sig'))
        if value.get('id') and value['id'] not in withdrawn_records:
            records[value['id']] = value
    sources = graph.get('sources', {})
    graph.pop('markedSheets', None)
    if host_private:
        for source in sources.values():
            source.pop('paperPlace', None)
        full_sources = {source['record']: source for source in sources.values()
                        if source.get('record') and 'excerpt' not in source}
        cut_by_record = {}
        for asset, rid in registered_papers((row for row, _ in media.values()),
                                            {sid: source.get('record') or sid for sid, source in sources.items()}):
            cut_by_record.setdefault(rid, asset)
        for rid, record in records.items():
            if place := paper_place(record):
                source = full_sources.get(rid)
                if source is None:
                    sid = rid
                    while sid in sources:
                        sid = 'record:' + sid
                    source = sources[sid] = {'id': sid, 'record': rid, 'kind': record['kind']}
                source['paperPlace'] = place
                if rid in cut_by_record:
                    source.setdefault('asset', cut_by_record[rid])
    for sid, source in sources.items():
        if source.pop('_research_trace', False):
            continue
        telling = host_private and fileless_memory(source)
        source.pop('url', None)
        source.pop('image', None)  # Output-only reference, never an authored delivery path.
        source.pop('photoAsset', None)
        local = source.pop('local', None)
        # A withheld source is an id/kind stub. Resolving its id again would
        # reopen the corpus record without its contextual subjects.
        record = records.get(source.get('record'))
        source_file = None
        if local:
            if local.startswith('archive:'):
                root = instance.path('originals').resolve()
                file = archive_member(root, local[8:])
                if file is None:
                    raise ValueError('source local path escapes its declared root')
            else:
                try:
                    file = instance.local(local)  # data kept outside git resolves through the host map
                except ValueError:
                    file = (instance.root / local).resolve()
                    if not file.is_relative_to(instance.path('originals')):
                        raise ValueError('source local path escapes its declared root') from None
            if file.is_file():
                source_file = file
        entry = registered.get(sid)
        if telling and not record and not source_file and not entry and sid not in attached:
            continue  # A telling without a file has no document page.
        if not host_private:
            subjects = closure(instance, source, shape='source', people=known).people
            living_document = any(life_status(known.get(pid, {'id': pid}), privacy) != 'dead' for pid in subjects if pid)
            if living_document or (record and protected_record(record)) or not subjects:
                for key in list(source):
                    if key not in {'id', 'kind'}:
                        source.pop(key)
                continue
        if host_private and record and 'excerpt' in source:
            record = _excerpt(record, source['excerpt'])
            # The page contains the selected fields and has its own source identity.
            source.pop('record')
        capture_ref, capture = selected_capture(instance, record) if record and 'excerpt' not in source else (None, None)
        if entry and (original := source_file or capture) and media[entry][0].get('source_sha256') != sha256(original):
            raise ValueError('preserved document derivative is stale; regenerate and register it')
        entry = entry or attached.get(sid)
        if not entry and source.get('asset', '').lstrip('/') in media:
            entry = source['asset'].lstrip('/')
        image = None
        # The source's own registered picture (a cut-out) comes before the whole sheet its record names.
        if entry and 'excerpt' not in source:
            image = _rendition(media[entry][1], None, None, entry, generated, bindings, rendered, withheld=withheld)
        elif capture:
            image = _rendition(capture, capture_ref, record, capture_ref.locator, generated, bindings, rendered,
                               withheld=withheld)
        if image and 'excerpt' not in source and source.get('kind') not in {'home-paper', 'document-scan'}:
            file = media[entry][1] if entry else capture
            matches = {asset for asset, rid in photographed.get(file, ())
                       if source.get('record') in (None, rid) and (not entry or asset == entry)}
            if len(matches) == 1:
                source['photoAsset'] = '/' + matches.pop()
        if record or image:
            name = 'sources/' + hashlib.sha256(sid.encode()).hexdigest()[:20] + '.html'
            from familiar.instance.publication import scan
            title = source.get('title') or (record or {}).get('title') or sid
            fictional = instance.config['family'].get('fictional', False)
            pages = {instance.source_language: name} | {lang: name[:-5] + f'.{lang}.html' for lang in memory}
            for lang, page in pages.items():
                others = [(tag, '/' + other) for tag, other in pages.items() if tag != lang]
                def render(record=record, title=title, fictional=fictional, image=image, lang=lang, others=others):
                    sealed = scan(instance, record or {}, 'record')
                    if lang != instance.source_language:
                        sealed = _translated_record(sealed, memory[lang])
                    return record_page(sealed, title, lang, fictional, scan=image, others=others,
                                       paper=sid if host_private else None).decode('utf-8')
                generated[page] = cached('documents', sid if lang == instance.source_language else f'{sid}:{lang}',
                    [record, title, instance.source_language, instance.languages, fictional, privacy_digest, host_private,
                     instance.config.get('settings'), image, lang, others,
                     memory_digests.get(lang) if lang != instance.source_language else None], render).encode('utf-8')
            if len(pages) > 1:
                source['assetIn'] = {lang: '/' + page for lang, page in pages.items() if lang != instance.source_language}
            generated[BACK_SCRIPT] = _BACK
            source['asset'] = '/' + name
            if image:
                thumbnail = image
                if image.endswith('.pdf'):
                    preview = image[1:].removesuffix('.pdf') + '-thumb.jpg'
                    if preview not in generated:
                        pdf = generated[image[1:]]
                        pixels = cached_rendition('thumbnail', [content_digest(pdf), WEB_SIDE],
                                                  lambda: first_page(payload_bytes(pdf)),
                                                  validate=lambda raw: publication_bytes(raw, preview))
                        if pixels and content_digest(pixels) not in withheld:
                            generated[preview] = pixels
                            bindings[preview] = bindings[image[1:]]
                    thumbnail = '/' + preview if preview in generated else None
                if thumbnail:
                    source['image'] = thumbnail
            source.setdefault('kind', 'record' if record else 'document' if image.endswith('.pdf') else 'image')
        elif entry and not record:
            source['asset'] = '/' + entry
            source.setdefault('kind', 'document' if media[entry][0]['kind'] == 'pdf' else 'image')
    def link_documents(node):
        if isinstance(node, list):
            for child in node:
                link_documents(child)
        elif isinstance(node, dict):
            rid = node.get('record')
            if rid in records and ('read' in node or 'parts' in node):
                record = records[rid]
                if node.get('kind') not in {'derived-paper', 'document-scan', 'family-photograph', 'period-picture'}:
                    if record.get('kind') == 'home-paper':
                        node['kind'] = 'home-paper'
                    elif record.get('kind') == 'index-entry':
                        node['kind'] = 'index'
                    elif node.get('asset'):
                        node['kind'] = 'archive-scan'
                source = next((s for sid, s in graph.get('sources', {}).items()
                               if s.get('record', sid) == rid and s.get('asset')
                               and (not host_private or 'excerpt' not in s)), {})
                if 'excerpt' not in node and source.get('asset'):
                    node.setdefault('full', source['asset'])
            for child in node.values():
                link_documents(child)
    link_documents(graph.get('feeds', []))
    if host_private:
        _marked_sheets(instance, graph, records, media, generated, bindings, rendered)
    return generated, bindings
