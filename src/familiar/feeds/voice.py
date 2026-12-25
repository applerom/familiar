"""List wording cues for a human reading of the story. Never called by a gate."""
import re
from urllib.parse import unquote

from familiar.instance.edition import cards
from familiar.instance.gate import boundary
from familiar.tree.builder import read_graph

from .builder import read
from .measures import SENTENCES
from .service import folders
from .studio import Sources, chapter_strips, plan_head


WORDS = {'title', 'lead', 'line', 'text', 'text_kids', 'kids', 'ask', 'caption', 'description',
         'story', 'summary', 'note', 'interest', 'kin', 'place', 'paragraphs', 'intro', 'q',
         'label', 'outcome', 'low', 'high', 'enter', 'find', 'after', 'difference',
         'says', 'answers', 'answer', 'options'}
SUPPORT = {'more', 'storyMore', 'basis', 'evidence', 'read', 'reading', 'literal', 'snippets',
           'source', 'sources', 'source_text', 'recipe', 'credit', 'where'}


def passages(value, location, language, languages, *, told=False):
    """Keep authored language rows and display text. A document's transcription is separate."""
    if isinstance(value, str) and told:
        yield language, location, value
    elif isinstance(value, (list, tuple)):
        for n, item in enumerate(value, 1):
            slot = item.get('id', n) if isinstance(item, dict) else n
            yield from passages(item, f'{location}[{slot}]', language, languages, told=told)
    elif isinstance(value, dict):
        for field, child in value.items():
            if field in languages and told:
                yield from passages(child, location, field, languages, told=True)
            elif field not in SUPPORT:
                if field == 'story':
                    def plain(text):
                        return re.split(r'\n-{3,}\n', text, maxsplit=1)[0] if isinstance(text, str) else text
                    child = {key: plain(text) for key, text in child.items()} if isinstance(child, dict) else plain(child)
                yield from passages(child, f'{location}.{field}', language, languages, told=field in WORDS)


def feed_passages(instance, folder):
    language, languages = instance.source_language, instance.languages
    studio = folder / 'studio'
    sources = Sources(instance, None)
    config = sources.json(studio / 'import.json', {})
    if (plan := studio / 'plan.md').is_file():
        yield from passages(plan_head(sources.text(plan)), f'{folder.name}/studio/plan.md', language, languages)
    for chapter in chapter_strips(sources, studio, config):
        place = f'{folder.name}/studio/{chapter["n"]:02d}:{chapter["id"]}'
        yield from passages({k: v for k, v in chapter.items() if k != 'flow'}, place, language, languages)
        for tag, item, where in chapter['flow']:
            if tag != 'R' or isinstance(item, dict) and item.get('caption'):
                content = item if tag != 'R' else {'caption': item['caption']}
                yield from passages(content, f'{folder.name}/studio/{where}', language, languages, told=tag == 'T')
    for name in ('feed', 'chapters', 'pictures', 'documents', 'keepsakes', 'play'):
        # Feed-level configuration is outside the actual story fields.
        data = read(folder / f'{name}.json', {})
        if name == 'feed':
            data = {field: value for field, value in data.items() if field in WORDS}
        yield from passages(data, f'{folder.name}/{name}.json', language, languages)
    for unit, localized in read(folder / 'translations.json', {}).items():
        path = re.split(r'[:/.]', unquote(unit))
        if set(path) & SUPPORT or not set(path) & (WORDS | {'kidstitle'}):
            continue
        yield from passages(localized, f'{folder.name}/translations.json:{unit}', language, languages, told=True)


def surfaces(instance, feed):
    for folder in folders(instance, feed):
        yield from feed_passages(instance, folder)
    if feed:
        return
    graph = read_graph(instance, family_display=True)
    editorial = cards(instance)
    for pid, row in (graph['people'] | editorial).items():
        person = graph['people'].get(pid, {}) | row
        told = {key: person[key] for key in ('story', 'summary', 'portrait', 'media', 'illustrations')
                if key in person}
        yield from passages(told, f'card:{pid}', instance.source_language, instance.languages)
    from familiar.instance.gallery import photographs
    yield from passages(photographs(instance), 'gallery', instance.source_language, instance.languages)
    yield from passages(read(instance.path('world_map'), {}), 'world-map',
                        instance.source_language, instance.languages)


@boundary('diagnostic')
def inventory(instance, feed=None):
    patterns = {}
    for language, pack in instance.language_pack_data.items():
        cues = pack['data'].get('language', {}).get('lexicon', {})
        patterns[language] = [re.compile(pattern, re.IGNORECASE if 'IGNORECASE' in group.get('flags', []) else 0)
                              for group in cues.values() if group.get('check') == 'narrator-voice'
                              for pattern in group.get('patterns', [])]
    seen = set()
    for language, location, text in surfaces(instance, feed):
        for sentence in SENTENCES.split(text):
            sentence = sentence.strip()
            key = language, location, sentence
            if key not in seen and any(pattern.search(sentence) for pattern in patterns.get(language, [])):
                seen.add(key)
                yield f'[{language}] {location} · {sentence}'
