"""Read-only picture advice for the scenarist and picture editor."""
import re
from collections import Counter
from functools import cache
from pathlib import PurePosixPath

from familiar.checks.engine import generated
from familiar.instance.gate import boundary, fixed_inputs

from .builder import read
from .media import DERIVED_PAPER, image_size
from .rhythm import text
from .service import folders


LATER_YEARS = 25
YEAR = r'(?<!\d)(?:1[0-9]{3}|20[0-9]{2})(?!\d)'
YEARS = re.compile(rf'({YEAR})(s\b|[-‑–](?:[ех]|tal)\b)?', re.IGNORECASE)
PRESENT = re.compile(r'\b(?:сегодня|ныне|present|today|dzisiaj|dziś|i ?dag|nutid)\b', re.IGNORECASE)
BEFORE = re.compile(rf'\b(?:до|before|przed|före)\s+(?:the\s+)?{YEAR}', re.IGNORECASE)
PHOTO = r'(?:сним(?:ок|ка|ке)|фото\w*|снят\w*|photograph\w*|photo|zdjęci\w*|fotograf\w*|foto)'
CAPTURE_YEAR = re.compile(rf'\b{PHOTO}\b[^.;]{{0,40}}?({YEAR})', re.IGNORECASE)
PHOTO_WORD = re.compile(rf'\b{PHOTO}\b', re.IGNORECASE)
NON_PHOTO = re.compile(
    r'\b(?:facsimile|engraving|painting|drawing|картина|гравюра|рисунок|факсимиле|'
    r'malowidło|rycina|rysunek|målning|gravyr|teckning)\b', re.IGNORECASE,
)
PORTRAIT = re.compile(
    r'\b(?:portrait\w*|портрет\w*|portret\w*|porträtt\w*|делегаци\w*|delegation\w*|'
    r'delegacj\w*|группов(?:ой|ая|ое) (?:снимок|фотографи\w*|фото)|group photo\w*)\b', re.IGNORECASE,
)
STAMP = re.compile(
    r'\b(?:почтов\w* марк\w*|марк(?:а|е|и|у|ой) (?:СССР|Почты)|postage[- ]stamp\w*|'
    r'znaczek pocztowy|frimärk\w*)\b', re.IGNORECASE,
)
GRAVE = re.compile(
    r'\b(?:grave|gravestone|headstone|tombstone|могил\w*|надгроб\w*|могильн\w*|'
    r'памятник\w*|nagrob\w*|gravsten\w*|stone-\w+)\b', re.IGNORECASE,
)
PAPER = re.compile(
    r'\b(?:facsimile|факсимиле|faksymile|faksimil|document[- ]scan|'
    r'revision[- ]list|parish[- ](?:register|book)|gazette[- ]reprint|newspaper[- ]clipping|'
    r'ревизск\w+ сказк\w+|метрическ\w+ книг\w+|газетн\w+ вырезк\w+|'
    r'первая страница|запись о (?:рождении|крещении|венчании)|first page of|pierwsza strona)\b',
    re.IGNORECASE,
)
PAPER_KINDS = {'crop', 'document-scan', 'studio-cut'}
PAIRS = {'photo-restoration', 'photo-treatment'}
KINDS = ('paper-top', 'portrait-top', 'stamp-top', 'vertical-top', 'empty-top',
         'later-photo-top', 'family-portrait', 'grey-period', 'derived-paper',
         'undersized-top', 'undersized-inline', 'tinted-period')


def chapter_end(period):
    if PRESENT.search(period) or not (years := YEARS.findall(period)):
        return None
    return max(int(year) + (9 if decade else 0) for year, decade in years)


def photo_year(picture, caption):
    for field in ('date', 'year'):
        if year := YEARS.search(str(picture.get(field, ''))):
            return int(year[1])
    if year := CAPTURE_YEAR.search(caption):
        return int(year[1])
    if NON_PHOTO.search(caption) or BEFORE.search(caption):
        return None
    # Use an unambiguous year only if the caption or credit identifies a photo,
    # or if a modern year in the filename suggests a recent photograph.
    years = {int(year) for year, _ in YEARS.findall(PurePosixPath(picture.get('asset') or '').stem)}
    modern_file = len(years) == 1 and min(years) >= 1990
    if not years:
        years = {int(year) for year, _ in YEARS.findall(caption)}
    photo = (picture.get('photo') is True or picture.get('kind') == 'family-photograph'
             or PHOTO_WORD.search(f"{caption} {picture.get('credit', '')}"))
    return years.pop() if len(years) == 1 and (photo or modern_file) else None


def image_traits(path, image):
    try:
        with image.open(path) as frame:
            width, height = frame.size
            if frame.getexif().get(274) in (5, 6, 7, 8):
                width, height = height, width
            frame.thumbnail((128, 128))
            pixels = frame.convert('RGBA').getdata()
            opaque = [pixel[:3] for pixel in pixels if pixel[3] >= 128]
            monochrome = None
            if opaque:
                # Sepia has chroma but almost all of it lies in the same warm hue range.
                coloured = [rgb for rgb in opaque if max(rgb) - min(rgb) > 12]
                warm = sum(r > g > b and .1 * (r - b) <= r - g <= .8 * (r - b) for r, g, b in coloured)
                monochrome = len(coloured) <= len(opaque) * .02 or warm >= len(coloured) * .98
            return width < height, monochrome
    except (OSError, ValueError, image.DecompressionBombError):
        pass
    return False, None


def body_records(chapter, documents):
    def records(block, prefix=''):
        for index, reference in enumerate(block.get('records', [])):
            doc = documents.get(reference['doc'], {})
            snippets = doc.get('snippets', [])
            pick = reference.get('pick')
            base = reference.get('index_base', doc.get('index_base', 1))
            indices = range(len(snippets)) if pick is None else (n - base for n in pick)
            for n in indices:
                if 0 <= n < len(snippets) and snippets[n].get('asset'):
                    yield f'{prefix}records[{index}].snippets[{n}]', reference['doc'], {
                        **doc, 'asset': snippets[n].get('asset'),
                    }

    yield from records(chapter)
    for index, extra in enumerate(chapter.get('extras', [])):
        yield from records(extra, f'extras[{index}].')


def displayed_asset(picture):
    if picture.get('kind') == 'photo-restoration':
        for version in picture.get('versions', []):
            if version.get('id') == picture.get('primary'):
                return version.get('asset')
    return picture.get('asset')


def tint_difference(current, original, image):
    """Compare luminance on the same grid: a colour layer preserves the underlying shapes."""
    from PIL import ImageChops, ImageFilter, ImageOps, ImageStat

    def reduced(path):
        with image.open(path) as frame:
            frame = ImageOps.exif_transpose(frame)
            size = frame.size
            grey = frame.convert('L').resize((96, 96)).filter(ImageFilter.GaussianBlur(.5))
            return size, ImageOps.autocontrast(grey, cutoff=1)

    try:
        (w, h), display = reduced(current)
        (ow, oh), source = reduced(original)
        if abs(w * oh / (h * ow) - 1) <= .03:
            return round(ImageStat.Stat(ImageChops.difference(display, source)).mean[0], 1)
    except (OSError, ValueError, image.DecompressionBombError):
        pass
    return None


def credited_period_source(picture):
    # Older untyped feed catalogues describe their originals through the credit
    # and source link. The media index may group these with reconstructions.
    return (not picture.get('kind') and bool(picture.get('credit') and picture.get('url'))
            and not picture.get('reconstruction'))


@boundary('diagnostic')
def inventory(instance, feed=None):
    from PIL import Image

    language = instance.source_language
    manifest = read(instance.path('media') / 'manifest.json', {})
    media = {row['export'].lstrip('/'): row for row in manifest.get('assets', []) if row.get('export')}

    @cache
    def file(asset):
        return instance.media_file(asset)

    @cache
    def frame_traits(asset):
        path = file(asset)
        return image_traits(path, Image) if path else (False, None)

    @cache
    def dimensions(asset):
        return image_size(file(asset))

    @cache
    def difference(asset, original):
        current, source = file(asset), file(original)
        return tint_difference(current, source, Image) if current and source else None

    def select(key, pictures):
        # Same preference as the reader: the first catalogue picture with media wins.
        for candidate in key if isinstance(key, list) else [key]:
            picture = pictures.get(candidate, {})
            asset = displayed_asset(picture)
            if asset and file(asset):
                return candidate, picture
        return None, {}

    def traits(picture):
        asset = picture.get('asset') or ''
        row = media.get(asset.lstrip('/'), {})
        kinds = {picture.get('kind'), row.get('kind')}
        caption = text(picture.get('caption'), language)
        origin = row.get('origin')
        description = origin.get('description', '') if isinstance(origin, dict) else ''
        name = PurePosixPath(asset).stem
        words = f'{caption} {description} {name.replace("_", " ")}'
        portrait = bool(picture.get('is_portrait') or picture.get('face') or PORTRAIT.search(words)
                        or '/portraits/' in asset)
        family = 'family-photograph' in kinds or (portrait and '/portraits/' in asset and 'crop' in kinds)
        if family and GRAVE.search(words):
            portrait = False
        elif family:
            portrait = True
        paper = bool(kinds & PAPER_KINDS or PAPER.search(words))
        period = 'period-picture' in kinds or credited_period_source(picture)
        return paper, portrait, family, period, bool(STAMP.search(words))

    with fixed_inputs():
        for folder in folders(instance, feed):
            pictures = read(folder / 'pictures.json', {})
            documents = read(folder / 'documents.json', {})
            play = read(folder / 'play.json', {})
            chapters = read(folder / 'chapters.json', [])
            findings, colour_unreadable = [], []
            colour_checked = 0

            for chapter in chapters:
                end = chapter_end(text(chapter.get('year'), language))
                top = chapter.get('picture')
                key, picture = select(top, pictures)
                if not picture:
                    findings.append({'chapter': chapter['id'], 'slot': 'picture', 'kind': 'empty-top',
                                     **({'reference': top} if top else {})})
                slots = [('picture', key, picture)] if picture else []
                slots.extend((f'figures[{n}]', *select(key, pictures))
                             for n, key in enumerate(chapter.get('figures', [])))
                slots.extend((f'extras[{n}].picture', *select(extra.get('picture'), pictures))
                             for n, extra in enumerate(chapter.get('extras', [])))
                slots.extend(body_records(chapter, documents))
                for n, beat in enumerate(chapter.get('flow', [])):
                    key = beat.get('timeline')
                    stops = play.get('timelines', {}).get(key, []) if isinstance(key, str) else []
                    if not isinstance(stops, list):
                        continue
                    slots.extend((f'flow[{n}].timeline[{i}]', *select(stop.get('picture'), pictures))
                                 for i, stop in enumerate(stops) if isinstance(stop, dict))
                for slot, key, picture in slots:
                    if not picture:
                        continue
                    header = slot == 'picture'
                    display = picture.get('ours') or picture
                    original = picture.get('orig') if picture.get('kind') in PAIRS else picture
                    reference_asset = (original if isinstance(original, str) else (original or {}).get('asset'))
                    original = original if isinstance(original, dict) else picture
                    asset = displayed_asset(display)
                    media_row = media.get((asset or '').lstrip('/'), {})
                    location = {'chapter': chapter['id'], 'slot': slot, 'reference': key,
                                'asset': asset or original.get('asset')}
                    if original.get('kind') == DERIVED_PAPER:
                        if not slot.startswith('extras['):
                            findings.append(dict(location, kind=DERIVED_PAPER))
                        continue
                    if not display.get('small') and (size := dimensions(asset)):
                        width, height = size
                        if width < (1440 if header else 1360) or (header and height < 480):
                            findings.append(dict(location, kind='undersized-top' if header else 'undersized-inline',
                                                 width=width, height=height))
                    pair = display.get('kind') in PAIRS
                    if not pair and (generated(display)
                                     or generated(media_row) and not credited_period_source(display)):
                        continue
                    paper, portrait, family, period, stamp = traits(original)
                    caption = text(original.get('caption'), language)
                    origin = media_row.get('origin')
                    source = (origin.get('original') if isinstance(origin, dict) else None) or reference_asset
                    if (period or display.get('kind') == 'photo-treatment') and not family and source and source != asset:
                        delta = difference(asset, source)
                        if delta is not None and delta <= 12:
                            findings.append(dict(location, kind='tinted-period', original=source, luminance_difference=delta))
                    year = photo_year(original, caption) if header and not paper and (family or period) else None
                    later = end is not None and year is not None and year - end >= LATER_YEARS
                    if header and portrait:
                        findings.append(dict(location, kind='portrait-top'))
                    elif header and paper:
                        findings.append(dict(location, kind='paper-top'))
                    if header and stamp:
                        findings.append(dict(location, kind='stamp-top'))
                    if header and period and frame_traits(asset)[0]:
                        findings.append(dict(location, kind='vertical-top'))
                    if later:
                        findings.append(dict(location, kind='later-photo-top', image_year=year, chapter_end=end))
                    if not header and portrait and family:
                        findings.append(dict(location, kind='family-portrait'))
                    if period and not (family or paper or later):
                        result = frame_traits(asset)[1]
                        if result is None:
                            colour_unreadable.append(location)
                        else:
                            colour_checked += 1
                            if result and not any(frame_traits(v.get('asset'))[1] is False
                                                  for v in display.get('versions', [])
                                                  if v.get('asset') != asset):
                                findings.append(dict(location, kind='grey-period'))

            counts = Counter(item['kind'] for item in findings)
            yield {'feed': folder.name, 'chapters': len(chapters), 'count': len(findings),
                   'counts': {kind: counts[kind] for kind in KINDS}, 'findings': findings,
                   'colour_checked': colour_checked, 'colour_unreadable': colour_unreadable}
