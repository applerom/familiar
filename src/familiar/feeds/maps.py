"""Find map candidates in feed visuals and picture catalogues."""
import re

from familiar.instance.gate import boundary

from .builder import read
from .service import folders


MAP_WORD = re.compile(
    r'(?<![^\W_])(?:maps?|map[ayęą]|kart(?:a|an|or)|cartographic|'
    r'карт(?:а|ы|е|у|ой|ах)|план(?:а|ы|ом|ов)?|схем(?:а|ы|е|у|ой|ах)|'
    r'plans?|plany|planritning(?:ar)?|schemat(?:y|u)?|schem(?:e|es|a|an)|blueprints?)(?![^\W_])',
    re.IGNORECASE,
)
CAMERA_PLAN = re.compile(
    r'\b(?:общий|крупный|средний|передний|задний|дальний|переднем|заднем|первом) план(?:е)?\b', re.IGNORECASE,
)


@boundary('diagnostic')
def inventory(instance, feed=None):
    for folder in folders(instance, feed):
        pictures = read(folder / 'pictures.json', {})
        meta = read(folder / 'feed.json', {})
        chapters = read(folder / 'chapters.json', [])
        placed = set()

        def visual(chapter, slot, name, image):
            caption = image.get('caption') or image.get('says') or ''
            if isinstance(caption, dict):
                caption = ' '.join(str(value) for value in caption.values())
            words = ' '.join(str(field or '') for field in (name, image.get('asset'), CAMERA_PLAN.sub('', caption)))
            marked = image.get('kind') in {'map', 'plan', 'scheme'}
            if marked or MAP_WORD.search(words):
                return {'feed': folder.name, 'chapter': chapter, 'slot': slot,
                        'reference': image.get('asset') or name or caption,
                        'match': 'marked' if marked else 'candidate'}
            return None

        def picture(chapter, slot, value):
            keys = value if isinstance(value, list) else [value]
            for key in keys:
                if not key:
                    continue
                placed.add(key)
                if finding := visual(chapter, slot, key, pictures.get(key, {})):
                    yield finding

        yield from picture(None, 'cover', meta.get('cover'))
        if finding := visual(None, 'poster', None, meta.get('poster') or {}):
            yield finding
        for chapter in chapters:
            cid = chapter['id']
            yield from picture(cid, 'picture', chapter.get('picture'))
            for index, key in enumerate(chapter.get('figures', [])):
                yield from picture(cid, f'figures[{index}]', key)
            for index, extra in enumerate(chapter.get('extras', [])):
                yield from picture(cid, f'extras[{index}].picture', extra.get('picture'))
            for index, beat in enumerate(chapter.get('flow', [])):
                if finding := visual(cid, f'flow[{index}].placeholder', None, beat.get('placeholder') or {}):
                    yield finding
        for key, image in pictures.items():
            if key not in placed and (finding := visual(None, 'unplaced', key, image)):
                yield finding
