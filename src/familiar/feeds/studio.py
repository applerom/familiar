"""Compile plain chapter strips into authored feed catalogs."""
from __future__ import annotations

import csv
import io
import json
import re
from hashlib import sha256
from pathlib import Path, PurePosixPath
from subprocess import CalledProcessError, check_output
from urllib.parse import quote

from familiar.instance.gate import boundary, fixed_inputs

from .media import DERIVED_PAPER
from .service import folders

ID = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
PICTURE_ID = re.compile(r'[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*')
FRAMES = {'drawing': 'drawing', 'real-image': 'period-picture',
          'family-photo': 'family-photograph'}
PICTURE_KINDS = {DERIVED_PAPER, 'period-picture', 'family-photograph', 'document-scan', 'photo-treatment',
                 'generated-reconstruction', 'ours-drawing', 'reconstruction', 'generated', '-'}
PICTURE_WORDS = {'kind', 'credit', 'holder', 'license', 'url', 'record', 'card'}
PICTURE_FLAGS = {'photo', 'reconstruction', 'small', 'film_distribution'}
PICTURE_METADATA = PICTURE_WORDS | PICTURE_FLAGS | {'subjects', 'year', 'disclosure', 'full'}
LABELS = {
    'en': {'guess': 'Guess', 'choice': 'Choose', 'count': 'Count', 'find': 'Find it',
           'trace': 'Trace the route', 'reveal': 'Show the answer'},
    'ru': {'guess': 'Угадай', 'choice': 'Сыграй и выбери', 'count': 'Посчитай',
           'find': 'Найди на картинке', 'trace': 'Проведи путь', 'reveal': 'Показать ответ'},
}


def relative(value):
    if not isinstance(value, str) or any(c in value for c in '\\:') or any(
            bit in ('', '.', '..') for bit in value.split('/')):
        raise ValueError(f'Expected a family-relative path: {value!r}')
    return value


class Sources:
    """Read the writer's files, optionally as published in one family commit."""

    def __init__(self, instance, ref):
        self.root = instance.root
        self.reads = {}
        self.listings = {}
        self.commit = self.git('rev-parse', '--verify', '--end-of-options', ref + '^{commit}').strip() if ref else None

    def git(self, *args):
        try:
            return check_output(('git', '-C', str(self.root), '-c', 'core.quotePath=false', *args)).decode('utf-8')
        except CalledProcessError as error:
            raise ValueError('Could not read the studio from Git: ' + ' '.join(args)) from error

    def files(self, folder, pattern):
        folder = folder.resolve()
        if not folder.is_relative_to(self.root):
            raise ValueError(f'Studio input leaves the family: {folder}')
        if not self.commit:
            listing = sorted(folder.glob(pattern))
            self.listings[folder, pattern] = listing
            return listing
        names = self.git('ls-tree', '-r', '--name-only', '-z', self.commit, '--',
                         folder.relative_to(self.root).as_posix())
        return sorted(self.root / n for n in names.split('\0')
                      if n and (self.root / n).parent == folder and Path(n).match(pattern))

    def text(self, path):
        resolved = path.resolve()
        if not resolved.is_relative_to(self.root):
            raise ValueError(f'Studio input leaves the family: {path}')
        if not self.commit:
            raw = self.data(path)
            if raw is None:
                raise ValueError(f'Missing studio input: {path}')
            return raw.decode('utf-8-sig')
        return self.git('show', f'{self.commit}:{resolved.relative_to(self.root).as_posix()}').removeprefix('\ufeff')

    def data(self, path):
        raw = path.read_bytes() if path.is_file() else None
        digest = sha256(raw).digest() if raw is not None else None
        if self.reads.setdefault(path, digest) != digest:
            raise ValueError(f'Studio input changed during import: {path}')
        return raw

    def json(self, path, default=None):
        raw = self.data(path)
        return default if raw is None else json.loads(raw)

    def verify(self):
        for path in self.reads:
            self.data(path)
        for (folder, pattern), listing in self.listings.items():
            if sorted(folder.glob(pattern)) != listing:
                raise ValueError(f'Studio input list changed during import: {folder / pattern}')


def fields(text, forms, where, *, extra=()):
    values = {}
    for field in text.split(' | '):
        key, equals, value = field.strip().partition('=')
        if key in values or (not equals and key != 'placeholder') or (equals and not value.strip()):
            raise ValueError(f'{where}: invalid field {field!r}')
        values[key] = value.strip() if equals else True
    if not any(set(form) <= values.keys() <= set(form) | set(extra) for form in forms):
        expected = ' or '.join(', '.join(form) for form in forms)
        raise ValueError(f'{where}: expected {expected}, got {", ".join(values)}')
    if 'file' in values:
        values['file'] = relative(values['file'])
    return values


def picture(value, where, *, part=None):
    item = fields(value, [('placeholder', 'kind', 'ratio', 'says'), ('file', 'caption')], where,
                  extra=PICTURE_METADATA | {'id', 'orig', 'timeline'})
    if 'file' in item:
        timeline = item.pop('timeline', None)
        parsed = {key: item.pop(key) for key in ('file', 'caption')}
        if timeline:
            if part is not None:
                raise ValueError(f'{where}: put the timeline on the main drawing')
            parsed['timeline'] = timeline
        if not item and part is None:
            return parsed
        kind = item.get('kind')
        if kind not in PICTURE_KINDS:
            raise ValueError(f'{where}: picture metadata needs kind=, for example kind=period-picture')
        if kind == 'photo-treatment' and part != 'ours':
            raise ValueError(f'{where}: put the original on the picture line and its coloured copy on ours:')
        if part is not None and item.keys() & {'id', 'orig'}:
            raise ValueError(f'{where}: only the main picture line can name id= or orig=')
        if 'id' in item:
            parsed['id'] = item.pop('id')
            if not PICTURE_ID.fullmatch(parsed['id']):
                raise ValueError(f'{where}: invalid picture id {parsed["id"]!r}')
        if 'orig' in item:
            parsed['orig'] = relative(item.pop('orig'))
        if 'full' in item:
            item['full'] = relative(item['full'])
        for key in PICTURE_FLAGS & item.keys():
            if item[key] not in {'true', 'false'}:
                raise ValueError(f'{where}: {key}= takes true or false')
            item[key] = item[key] == 'true'
        if 'subjects' in item:
            item['subjects'] = [] if item['subjects'] == '-' else item['subjects'].split()
        if 'year' in item:
            item['year'] = int(item['year'])
        if kind == '-':
            del item['kind']
        return {**parsed, 'metadata': item}
    timeline = item.pop('timeline', None)
    if item['kind'] == 'map':
        raise ValueError(f'{where}: replace the map frame with file=<drawing> | caption=<caption>, or write '
                         'placeholder | kind=drawing | ratio=3:2 | says=<what the drawing will show>')
    if (part is not None or item.keys() != {'placeholder', 'kind', 'ratio', 'says'}
            or item['placeholder'] is not True or item['kind'] not in FRAMES
            or (timeline and item['kind'] != 'drawing')
            or not re.fullmatch(r'[1-9]\d*:[1-9]\d*', item['ratio'])):
        raise ValueError(f'{where}: frame needs a kind from {", ".join(FRAMES)} and a ratio such as 3:2')
    return {'kind': FRAMES[item['kind']], 'ratio': list(map(int, item['ratio'].split(':'))),
            'says': item['says'], **({'timeline': timeline} if timeline else {})}


def activity(value, where):
    common = ('kind', 'ask', 'options', 'after')
    item = fields(value, [common + ('answer',), common + ('answers',), ('kind', 'key')], where, extra={'inspect'})
    if 'inspect' in item and (item['kind'] != 'choice' or ' / ' not in item.get('options', '')):
        raise ValueError(f'{where}: inspect requires kind=choice and at least two options')
    if item['kind'] == 'assembly' and 'key' in item:
        return item
    if 'key' in item:
        raise ValueError(f'{where}: a keyed activity needs kind=assembly')
    if item['kind'] not in LABELS['en'] or item['kind'] == 'reveal':
        raise ValueError(f'{where}: unknown activity {item["kind"]!r}')
    if 'answers' in item:
        options = item['options'].split(' / ')
        answers = item['answers'].split(' / ')
        if (item['kind'] != 'choice' or len(options) < 2 or len(answers) != len(options)
                or any(not part.strip() for part in options + answers)):
            raise ValueError(f'{where}: answers requires one answer per choice option')
    return item


ROMAN = ('I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII', 'XIII', 'XIV', 'XV', 'XVI')


def generation(value, where):
    """`gen: at=II-III | who=... | where=...`: the generations a chapter tells; `at=-` stands outside any one."""
    item = fields(value, [('at',), ('at', 'who'), ('at', 'where'), ('at', 'who', 'where')], where)
    at = set()
    for part in ([] if item['at'] == '-' else item['at'].replace(' ', '').split(',')):
        first, _, last = part.partition('-')
        if first not in ROMAN or (last and (last not in ROMAN or ROMAN.index(last) < ROMAN.index(first))):
            raise ValueError(f'{where}: gen at= takes generations such as III, II-III or I, IV, or - for none')
        at.update(range(ROMAN.index(first), ROMAN.index(last or first) + 1))
    return {'at': sorted(at), **{key: item[key] for key in ('who', 'where') if key in item}}


def plan_generations(text, where):
    """The clan's line under `## Generations` of studio/plan.md, oldest first: tree people, or a name no card holds."""
    lines = text.splitlines()
    start = next((n for n, line in enumerate(lines) if re.fullmatch(r'## (Generations|Поколения|Pokolenia)\s*', line)), None)
    if start is None:
        return None
    gens = []
    for n, line in enumerate(lines[start + 1:], start + 2):
        if line.startswith('#'):
            break
        if not line.startswith('- '):
            continue
        item = fields(line[2:], [('years', 'people'), ('years', 'name'), ('years', 'people', 'name'),
                                 ('years', 'people', 'kids'), ('years', 'name', 'kids'),
                                 ('years', 'people', 'name', 'kids')], f'{where}:{n}')
        gens.append({key: item[key] for key in ('name', 'years', 'kids') if key in item}
                    | ({'ids': item['people'].split()} if 'people' in item else {}))
    if not gens or len(gens) > len(ROMAN):
        raise ValueError(f'{where}:{start + 1}: Generations needs one to {len(ROMAN)} lines "- years=... | people=<tree ids>"')
    return gens


def optional(text, required, allowed, where):
    """`key=value | ...` with the required keys and any of the allowed ones."""
    values = {}
    for field in text.split(' | '):
        key, equals, value = field.strip().partition('=')
        if key in values or not equals or not value.strip() or key not in (*required, *allowed):
            raise ValueError(f'{where}: invalid field {field!r}')
        values[key] = value.strip()
    if missing := [key for key in required if key not in values]:
        raise ValueError(f'{where}: expected {", ".join(missing)}')
    return values


def paper(rest, where):
    if rest.startswith('doc='):
        # A paper whose cuts and readings `feed doc` keeps in documents.json; the strip gives its title.
        item = optional(rest, ('doc', 'caption'), ('pick', 'kind', 'placement'), where)
        if 'pick' in item:
            if not re.fullmatch(r'[1-9]\d*( [1-9]\d*)*', item['pick']):
                raise ValueError(f'{where}: pick= takes crop numbers such as 1 or 1 2')
            item['pick'] = [int(n) for n in item['pick'].split()]
    else:
        item = fields(rest, [('record', 'cut', 'reading', 'caption'), ('record', 'cut', 'reading'),
                         ('record', 'caption', 'reading'),
                         ('file', 'caption', 'reading'), ('file', 'record', 'caption', 'reading')], where,
                      extra={'kind', 'placement'})
    if 'kind' in item and item['kind'] != DERIVED_PAPER:
        raise ValueError(f'{where}: the only explicit paper kind is {DERIVED_PAPER}')
    if 'placement' in item and item['placement'] != 'more':
        raise ValueError(f'{where}: paper placement takes more')
    if 'record' in item and not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9._-]*', item['record']):
        raise ValueError(f'{where}: invalid record id')
    return item


# Header lines a chapter may repeat, and the side boxes that follow its "More".
REPEATED = {'fact', 'link', 'place', 'parent', 'child', 'family', 'play'}
BOXES = {'BOX': 'extras', 'VERSION': 'variants'}


def header(chapter, tag, rest, where):
    """The chapter's page furniture above the telling: facts, links, places, the small tree, the clan."""
    if tag == 'kind' and ID.fullmatch(rest):
        chapter['kind'] = rest
    elif tag == 'people':
        chapter['people'] = rest.split()
    elif tag == 'fact':
        text, _, people = rest.partition(' | people=')
        chapter.setdefault('facts', []).append({'text': text.strip(), 'people': people.split()} if people else text)
    elif tag == 'link' and ' ' not in rest:
        chapter.setdefault('links', []).append(rest)
    elif tag == 'place':
        item = optional(rest, ('name',), ('note', 'map', 'url', 'people'), where)
        if 'map' in item:
            item['map'] = [float(x) if '.' in x else int(x) for x in item['map'].split()]
        if 'people' in item:
            item['people'] = item['people'].split()
        chapter.setdefault('places', []).append(item)
    elif tag in ('parent', 'child'):
        node = optional(rest, (), ('id', 'name', 'year'), where)
        if not node:
            raise ValueError(f'{where}: a tree node needs id=, name= or year=')
        chapter.setdefault('tree', {}).setdefault('parents' if tag == 'parent' else 'children', []).append(node)
    elif tag == 'highlight':
        chapter.setdefault('tree', {})['highlight'] = rest.split()
    elif tag == 'clan':
        chapter['clan'] = {'parents': rest.split(), 'families': []}
    elif tag == 'family' and 'clan' in chapter:
        item = optional(rest, ('head',), ('spouse', 'kids'), where)
        chapter['clan']['families'].append({**item, 'kids': item.get('kids', '').split()})
    elif tag == 'play':
        chapter.setdefault('play', []).append(rest)
    elif tag == 'kids-records' and rest == 'off':
        chapter['kidsRecords'] = False
    else:
        raise ValueError(f'{where}: unexpected chapter line: {tag}: {rest}')


def verbatim(lines):
    """A "More" body: a list of "- " lines, or prose kept line for line where it is not a list."""
    while lines and not lines[-1]:
        lines.pop()
    while lines and not lines[0]:
        lines.pop(0)
    if all(line.startswith('- ') and line[2:].strip() for line in lines if line):
        return '\n'.join('- ' + line[2:].strip() for line in lines if line)
    return '\n'.join(lines)


def parse(path, source):
    lines = source.splitlines()
    name = re.fullmatch(r'(\d{2})-([a-z0-9-]+)\.md', path.name)
    header_line = re.fullmatch(r'# (\d{2}) · (.+?) · (.+)', lines[0] if lines else '')
    if not name or not header_line or name[1] != header_line[1] or not ID.fullmatch(name[2]):
        raise ValueError(f'{path.name}:1: expected matching NN-slug.md and # NN · Title · years')
    chapter = {'n': int(header_line[1]), 'id': name[2], 'title': header_line[2], 'year': header_line[3],
               'flow': [], 'more': ''}
    section, explicit_id = 0, False
    footer = ['KIDS', 'ASK', 'MORE']
    more, box, pictured = None, None, None

    def close():
        nonlocal more
        if more is not None:
            (box if box is not None else chapter)['more'] = verbatim(more)
            more = None

    for index, line in enumerate(lines[1:], 2):
        where = f'{path.name}:{index}'
        tag, sep, rest = line.partition(':')
        rest = rest.strip()
        if pictured is not None and tag in {'orig', 'ours'} and sep:
            if tag in pictured:
                raise ValueError(f'{where}: duplicate {tag} for the preceding picture')
            if 'metadata' not in pictured:
                raise ValueError(f'{where}: declare the preceding picture kind before {tag}:')
            pictured[tag] = picture(rest, where, part=tag)
            continue
        pictured = None
        if section == 2 and not footer and sep and tag in BOXES and rest:
            close()
            box = {'title': rest, 'text': [], 'records': []}
            chapter.setdefault(BOXES[tag], []).append(box)
            continue
        if more is not None:
            more.append(line.rstrip())
            continue
        if not line.strip():
            continue
        if line == '---' and section < 2:
            section += 1
            continue
        if section == 0 and tag == 'id' and not explicit_id and ID.fullmatch(rest):
            chapter['id'], explicit_id = rest, True
        elif section == 0 and tag == 'picture' and sep and 'picture' not in chapter:
            # "picture: -" says the page has no opening picture yet; the pictures advice lists it.
            chapter['picture'] = (None if rest == '-' else picture(rest, where), where)
            pictured = chapter['picture'][0]
        elif section == 0 and tag == 'gen' and sep and 'gen' not in chapter:
            chapter['gen'] = generation(rest, where)
        elif section == 0 and tag == 'reason-to-tell' and sep and rest and 'reason_to_tell' not in chapter:
            chapter['reason_to_tell'] = rest
        elif section == 0 and tag == 'fates' and sep and rest and 'fates' not in chapter:
            chapter['fates'] = [] if rest == '-' else rest.split()
        elif section == 0 and sep and rest and (tag in REPEATED or tag not in chapter):
            header(chapter, tag, rest, where)
        elif section == 1 and sep and rest and tag in {'T', 'L', 'R', 'D'}:
            if tag == 'L':
                rest = pictured = picture(rest, where)
            elif tag == 'R':
                rest = paper(rest, where)
            elif tag == 'D':
                rest = activity(rest, where)
            chapter['flow'].append((tag, rest, where))
        elif box is not None and sep and rest and tag in {'T', 'R', 'L', 'KIDS'}:
            if tag == 'T':
                box['text'].append(rest)
            elif tag == 'R':
                box['records'].append((paper(rest, where), where))
            elif tag == 'L' and 'picture' not in box:
                pictured = picture(rest, where)
                box['picture'] = (pictured, where)
            elif tag == 'KIDS' and 'kids' not in box:
                box['kids'] = rest
            else:
                raise ValueError(f'{where}: unexpected box line: {line!r}')
        elif box is not None and tag == 'MORE' and sep and not rest and 'more' not in box:
            more = []
        elif section == 2 and footer and tag == footer[0] and sep and (bool(rest) or tag == 'MORE'):
            footer.pop(0)
            # "KIDS: -" marks a page whose children's text is not written yet.
            if rest and rest != '-':
                chapter[tag.lower()] = rest
            if tag == 'MORE' and not rest:
                more = []
        else:
            raise ValueError(f'{where}: unexpected chapter line: {line!r}')
    close()
    if 'picture' not in chapter or not any(tag == 'T' for tag, _, _ in chapter['flow']) or footer:
        raise ValueError(f'{path.name}: picture, T, KIDS, ASK and MORE are required')
    for item in chapter.get('extras', []) + chapter.get('variants', []):
        if not item['text']:
            raise ValueError(f'{path.name}: box "{item["title"]}" needs a T: line')
    if explicit_id:
        chapter['explicit_id'] = True
    return chapter


def plan_head(text):
    lines = text.splitlines()
    head = {}
    for n, line in enumerate(lines):
        if line.startswith('# ') and 'title' not in head:
            head['title'] = line[2:].split(' · ', 1)[0].strip().strip('«»')
        if re.match(r'^## (Lead|Лента в пяти фразах|Как перескажет ребёнок)\b', line, re.I):
            prose = []
            for paragraph in lines[n + 1:]:
                if paragraph.startswith('#'):
                    break
                prose.append(paragraph)
            head['lead'] = '\n'.join(prose).strip()
            break
    return head


def load(instance, feed, studio=None, config=None, source_ref=None, *, draft=False):
    if not ID.fullmatch(feed):
        raise ValueError('Invalid feed id: ' + feed)
    if draft:
        folder = (instance.path('feeds') / feed).resolve()
        if not folder.is_relative_to(instance.path('feeds')):
            raise ValueError('Feed folder leaves the family catalog')
    else:
        folder, = folders(instance, feed)
    sources = Sources(instance, source_ref)
    from familiar.instance.model import load_config
    sources.data(instance.root / 'familiar.toml')
    if load_config(instance.root) != instance.config:
        raise ValueError('Family configuration changed before studio import')
    studio = instance._inside(studio) if studio else folder / 'studio'
    default = studio / 'import.json'
    if config is not None:
        config = sources.json(config.resolve())
        if config is None:
            raise ValueError('Studio import configuration is missing')
    elif sources.commit:
        config = json.loads(sources.text(default)) if default in sources.files(studio, 'import.json') else {}
    else:
        config = sources.json(default, {})
    chapters = chapter_strips(sources, studio, config)
    if not chapters and draft:
        raise ValueError(f'{studio / "chapters"}: no numbered chapter files')
    meta = sources.json(folder / 'feed.json')
    if meta is None and draft:
        readme = folder / 'README.md'
        heading = next((line[2:].strip() for line in sources.text(readme).splitlines()
                        if line.startswith('# ')), feed) if readme.is_file() and not sources.commit else feed
        meta = {'id': feed, 'title': config.get('title', heading)}
    if meta['id'] != feed:
        raise ValueError(f'{folder / "feed.json"}: expected feed id {feed}')
    plans = sources.files(studio, 'plan.md')
    plan = sources.text(plans[0]) if plans else ''
    if draft and plans:
        meta = {**meta, 'lead': '', **plan_head(plan)}
    # The line of generations has one home in a studio feed: the plan, with each chapter's `gen:`.
    said = meta.get('gens', [])
    meta = {key: value for key, value in meta.items() if key != 'gens'}
    if gens := plan_generations(plan, 'plan.md'):
        language = instance.source_language
        meta['gens'] = [{**gen, **{key: retain_text(said[n].get(key), gen[key], language)
                                   for key in ('name', 'kids') if key in gen and n < len(said)}}
                        for n, gen in enumerate(gens)]
    for chapter in chapters:
        if any(k >= len(gens or []) for k in chapter.get('gen', {}).get('at', [])):
            raise ValueError(f'{chapter["n"]:02d}-{chapter["id"]}: gen names a generation the plan does not list')
    return folder, sources, config, chapters, meta


def chapter_strips(sources, studio, config):
    chapters = [parse(path, sources.text(path)) for path in sources.files(studio / 'chapters', '[0-9]*.md')]
    chapters.sort(key=lambda chapter: chapter['n'])
    for ch in chapters:
        if not ch.pop('explicit_id', False):
            ch['id'] = config.get('chapter_ids', {}).get(ch['id'], ch['id'])
    if any(not ID.fullmatch(ch['id']) for ch in chapters):
        raise ValueError('Invalid chapter id in studio settings')
    if len({ch['id'] for ch in chapters}) != len(chapters) or len({ch['n'] for ch in chapters}) != len(chapters):
        raise ValueError('Duplicate chapter id or number')
    return chapters


def chapter_set_issues(config, chapters, installed):
    issues = []
    omitted = omitted_chapters(chapters, installed)
    if omitted:
        issues.append('installed chapter IDs omitted: ' + ', '.join(omitted))
    expected = config.get('chapter_count')
    if expected is not None:
        if type(expected) is not int or expected < 1:
            raise ValueError('chapter_count must be a positive integer')
        numbers = {chapter['n'] for chapter in chapters}
        missing = [n for n in range(expected) if n not in numbers]
        extra = sorted(n for n in numbers if n >= expected)
        for label, values in (('missing chapter numbers', missing), ('unexpected chapter numbers', extra)):
            if values:
                issues.append(label + ': ' + ', '.join(f'{n:02d}' for n in values))
    return issues


def omitted_chapters(chapters, installed):
    return sorted(set(installed) - {chapter['id'] for chapter in chapters})


def credits(sources, owners, supplements):
    rows = {}
    aliases = {credit: source for source, credit in supplements.items() if isinstance(credit, str)}
    for owner in owners:
        for path in sources.files(sources.root / 'captures' / relative(owner), 'images.tsv'):
            for row in csv.DictReader(sources.text(path).splitlines(), delimiter='\t'):
                source = next(iter(row.values()))
                if source == '—':
                    source = aliases.get(row['Что на изображении'])
                if source:
                    rows[source] = row
    for source, credit in supplements.items():
        if isinstance(credit, dict):
            rows[source] = credit
        elif source not in rows:
            raise ValueError(f'No credit in the image lists for {source}: {credit}')
    return rows


def frame(kind, ratio, says):
    return {'placeholder': {'kind': kind, 'ratio': ratio, 'says': says}}


def retain_text(previous, original, language):
    if isinstance(previous, dict) and previous.get(language) == original:
        return previous
    return original


def part_starts(config, meta, raw, old, language):
    starts = config.get('parts')
    if starts is not None:
        starts = {int(n): title for n, title in starts.items()}
        numbers = {ch['n'] for ch in raw}
        if set(starts) - numbers or starts and min(starts) != raw[0]['n']:
            raise ValueError('Parts must start at existing chapters, including the first chapter')
        labels = meta.get('parts', [])
        meta['parts'] = [
            (retain_text(labels[i], title, language) if i < len(labels) else title)
            if isinstance(title, str) else title
            for i, title in enumerate(title for _, title in sorted(starts.items()))
        ]
        meta['parts'] = [{language: x} if isinstance(x, str) else x for x in meta['parts']]
        return starts
    starts = {}
    last = None
    for ch in raw:
        part = old.get(ch['id'], {}).get('part')
        if part is not None and part != last:
            starts[ch['n']] = part
            last = part
    return starts


def clean_image(raw, path):
    from familiar.reader.assets import publication_bytes

    try:
        return publication_bytes(raw, path.name.lower())
    except ValueError:
        kind = {'.jpeg': 'JPEG', '.jpg': 'JPEG', '.png': 'PNG', '.webp': 'WEBP'}.get(path.suffix.lower())
        if kind is None:
            raise
    from PIL import Image, ImageOps

    stream = io.BytesIO()
    try:
        with Image.open(io.BytesIO(raw), formats=[kind]) as image:
            if getattr(image, 'n_frames', 1) != 1:
                raise ValueError(f'{path}: supply a clean still image for the studio')
            pixels = ImageOps.exif_transpose(image).convert('RGB' if kind == 'JPEG' else 'RGBA')
            pixels.info.clear()
            options = {'JPEG': {'quality': 95, 'subsampling': 0}, 'WEBP': {'lossless': True}}
            pixels.save(stream, kind, **options.get(kind, {}))
    except Image.DecompressionBombError as exc:
        raise ValueError(f'{path}: supply a smaller clean image for the studio') from exc
    return publication_bytes(stream.getvalue(), path.name.lower())


class Importer:
    def __init__(self, instance, sources, feed, config):
        self.instance, self.sources, self.config = instance, sources, config
        self.line = feed.name
        self.lang = instance.source_language
        self.labels = LABELS.get(self.lang, LABELS['en'])
        self.media = instance.path('media')
        self.manifest_path = self.media / 'manifest.json'
        self.manifest = sources.json(self.manifest_path, {'assets': []})
        self.assets = {row['export']: row for row in self.manifest['assets']}
        self.gallery = sources.json(instance.path('gallery'), {}).get('family_photographs', {})
        self.credits = credits(sources, config.get('credits', []), config.get('supplemental_credits', {}))
        self.old_pictures = sources.json(feed / 'pictures.json', {})
        self.old_documents = sources.json(feed / 'documents.json', {})
        self.old_play = sources.json(feed / 'play.json', {})
        self.play = {'spots': {}, 'games': {}, 'panos': self.old_play.get('panos', {})}
        self.pictures, self.documents, self.notes = {}, {}, []
        self.new_media = {}
        self.checked_cut_widths = set()
        self.crop_matcher = None

    def people(self, raw, passage):
        matches = []
        for pid, rule in self.config.get('mentions', {}).items():
            # Existing studios use one [chapters, pattern] pair; a subject may also have several.
            rules = [rule] if len(rule) == 2 and isinstance(rule[1], str) else rule
            for chapters, pattern, *condition in rules:
                if (raw['id'] in chapters or raw['n'] in chapters) and re.search(
                        rf'(?<!\w)(?:{pattern})(?!\w)', passage, re.I):
                    if not condition or re.search(condition[0], passage, re.I):
                        matches.append(pid)
                        break
        return sorted(set(matches))

    def export(self, source):
        if source in self.config.get('exports', {}):
            return relative(self.config['exports'][source])
        if source.startswith('family-photos/'):
            return source
        if source.startswith('media/'):
            return source.removeprefix('media/')
        if source.startswith(('captures/', 'feeds/')):
            return f'records/{self.line}/strip/{PurePosixPath(source).name}'
        return source

    def media_file(self, rel):
        row = self.assets.get(rel)
        if row is None:
            return None
        path = (self.media / relative(row['file'])).resolve()
        return path if path.is_relative_to(self.media.resolve()) and path.is_file() else None

    def studio_picture_file(self, item, *, catalog=False):
        rel = self.export(item['file'])
        if catalog and 'metadata' not in item:
            row = next((p for p in self.old_pictures.values() if p.get('asset') == '/' + rel), {})
            if asset := (row.get('ours') or {}).get('asset'):
                return self.instance.media_file(asset)
        if shown := item.get('ours'):
            item = shown
            rel = self.export(shown['file'])
        path = (self.instance.media_file('/' + rel) if rel.startswith('family-photos/')
                else self.media_file(rel))
        if path:
            return path
        local = self.instance._inside(item['file'])
        return local if local.is_file() and not rel.startswith('family-photos/') else None

    def stage_media(self, target, data, where):
        if target.is_symlink() or not target.resolve().is_relative_to(self.media.resolve()):
            raise ValueError(f'{where}: media derivative leaves the media directory: {target}')
        existing = self.new_media.get(target)
        if existing is None:
            existing = self.sources.data(target)
        if existing is None:
            self.new_media[target] = data
        elif existing != data:
            raise ValueError(f'{where}: media derivative has different bytes: {target}')

    def period_asset(self, rel, source, credit, where):
        target = (self.media / rel).resolve()
        if not target.is_relative_to(self.media.resolve()):
            raise ValueError(f'{where}: picture export leaves the media directory')
        ident = f'{self.line}-strip-{target.stem}'
        row = self.assets.get(rel)
        if row is not None and (row['id'] != ident or row['kind'] != 'period-picture'):
            return  # Other importers own their registered bytes and provenance.
        local = target if target.is_file() else self.instance._inside(source)
        raw = self.sources.data(local)
        if raw is None:
            return
        source_digest = sha256(raw).hexdigest()
        if row and row.get('source_sha256') == source_digest:
            previous = self.media_file(rel)
            derived = self.sources.data(previous) if previous else self.new_media.get(self.media / row['file'])
            if derived is not None and sha256(derived).hexdigest() == row['sha256']:
                return
        data = clean_image(raw, target)
        digest = sha256(data).hexdigest()
        if data != raw or local != target:
            target = target.with_name(f'{target.stem}-studio-{digest[:16]}{target.suffix}')
        self.stage_media(target, data, where)
        if row is None:
            row = {'id': ident, 'kind': 'period-picture', 'export': rel,
                   'origin': {'description': credit['Что на изображении'],
                              'holder': credit['Хранитель'], 'source': credit['Страница']}}
            self.manifest.setdefault('schema_version', 1)
            self.manifest['assets'].append(row)
            self.assets[rel] = row
        row.update(file=target.relative_to(self.media).as_posix(), sha256=digest)
        if data != raw or local != target:
            row['source_sha256'] = source_digest
        else:
            row.pop('source_sha256', None)

    def typed_picture(self, item, original, asset):
        previous = original if isinstance(original, dict) and original.get('asset') == asset else {}

        def localized(key, value):
            saved = retain_text(previous.get(key), value, self.lang)
            return {self.lang: saved} if isinstance(saved, str) else saved

        result = {**item['metadata'], 'asset': asset, 'caption': localized('caption', item['caption'])}
        if 'disclosure' in result:
            result['disclosure'] = localized('disclosure', result['disclosure'])
        if 'full' in result:
            result['full'] = '/' + self.export(result['full'])
        for part in ('orig', 'ours'):
            if isinstance(child := item.get(part), dict):
                result[part] = self.typed_picture(child, previous.get(part) or {},
                                                  '/' + self.export(child['file']))
        if isinstance(item.get('orig'), str):
            result['orig'] = '/' + self.export(item['orig'])
        return result

    def absent(self, source, rel, row):
        """Why a picture cannot be shown yet, and the one step that lets it in."""
        if row:
            return f'media/manifest.json names {row["file"]} for {source}, and the file is not there. Restore it'
        if not (self.media / rel).is_file() and not self.instance._inside(source).is_file():
            return f'no such picture: {source}'
        return (f'{source} is on disk but not in media/manifest.json, so the page shows a frame. '
                'A cut of a paper: make it with feed doc, or name its file on an R: line. '
                'A period picture: give kind=period-picture, credit=, holder=, license= and url= on this line. '
                'A drawing or a treated photograph: add {"id", "kind", "file", "export", "sha256", "origin"} to the manifest')

    def figure(self, item, where, raw, previous_key=None, *, chapter_cut=None):
        from familiar.checks.engine import record_path

        rel, rid = chapter_cut or (self.export(item['file']), None)
        asset = '/' + rel
        credit = self.credits.get(item['file'])
        said = item.get('metadata', {})
        if not credit and rel not in self.assets and said.get('kind') == 'period-picture' and all(
                said.get(key) for key in ('credit', 'license', 'url')):
            # The strip itself carries what an image list would say.
            credit = {'Что на изображении': item['caption'], 'Хранитель': said.get('holder') or said['credit'],
                      'Страница': said['url']}
        photo = self.gallery.get(rel)
        if rel.startswith('family-photos/'):
            if not photo or photo.get('show') == 'private':
                self.notes.append(f'{where}: photograph unavailable in the gallery')
                return frame('family-photograph', [3, 2], item['caption'])
        elif credit:
            self.period_asset(rel, item['file'], credit, where)
        row = self.assets.get(rel, {})
        if not photo and not self.media_file(rel) and self.media / row.get('file', rel) not in self.new_media:
            self.notes.append(f'{where}: ' + self.absent(item['file'], rel, row))
            return frame('period-picture', [3, 2], item['caption'])

        aliases = self.config.get('picture_ids', {})
        existing = f'{raw["n"]:02d}-{PurePosixPath(rel).stem}'
        if self.old_pictures.get(previous_key, {}).get('asset') != asset:
            # The catalogue entry already made for this image keeps its key, credit and translated caption.
            same = [key for key, item in self.old_pictures.items() if item.get('asset') == asset]
            previous_key = existing if existing in same else same[0] if same else None
        key = (item.get('id') or previous_key or aliases.get(asset) or f'{raw["id"]}-{PurePosixPath(rel).stem}')
        original = self.pictures.get(key) or self.old_pictures.get(key, {})
        if ((key in self.pictures or 'id' not in item) and original
                and original.get('asset') != asset):
            raise ValueError(f'{where}: picture key {key} is already used for another asset')
        authored = 'metadata' in item
        if authored:
            result = self.typed_picture(item, original, asset)
        else:
            result = {**original, 'asset': asset, 'caption': retain_text(
                original.get('caption'), item['caption'], self.lang)}
            if isinstance(result['caption'], str):
                result['caption'] = {self.lang: result['caption']}
        origin = row.get('origin')
        rid = rid or (origin.get('record') if isinstance(origin, dict) else None)
        paper = (row.get('kind') in {'crop', 'document-scan'} and rid
                 and self.sources.json(record_path(self.instance, rid), {}).get('id') == rid)
        if photo:
            result.update(kind='family-photograph', photo=True, subjects=photo['subjects'],
                          credit=photo['received_from'])
            if 'crop' in photo:
                result['crop'] = photo['crop']
        elif paper and result.get('kind') not in {DERIVED_PAPER, 'family-photograph'}:
            result.update(kind='document-scan', record=rid, photo=False)
        elif credit and not authored:
            result.update(kind='period-picture', credit=credit['Автор'], holder=credit['Хранитель'],
                          license=credit['Лицензия или основание'])
        elif not authored and row.get('kind') == 'diagram':
            result.pop('kind', None)
        elif not authored and not original:
            result['kind'] = 'period-picture'
        if not (photo or paper or result.get('credit')):
            self.notes.append(f'{where}: picture has no credit in the catalog or image lists')
        if key in self.pictures and self.pictures[key] != result:
            if 'id' in item:
                raise ValueError(f'{where}: conflicting declarations for picture {key}')
            key = f'{key}-{sha256(item["caption"].encode()).hexdigest()[:8]}'
        self.pictures[key] = result
        return {'picture': key}

    def cut_asset(self, source, where):
        rel = self.export(source)
        if local := self.media_file(rel):
            self.sources.data(local)
            return rel
        if self.media / rel in self.new_media:
            return rel
        if rel in self.assets:
            raise ValueError(f'{where}: registered cut file is missing: {source}')
        path = self.instance._inside(source)
        suffix = path.suffix.lower()
        if not path.is_file() or suffix not in {'.png', '.jpg', '.jpeg', '.webp'}:
            raise ValueError(f'{where}: cut must name a PNG, JPEG or WebP file: {source}')
        data = self.sources.data(self.instance.root / source)
        digest = sha256(data).hexdigest()
        # A registered derivative may have stripped metadata from the studio original.
        matches = [key for key, row in self.assets.items() if row.get('kind') in {'crop', 'document-scan'}
                   and digest in (row.get('sha256'), row.get('source_sha256'))]
        if len(matches) > 1:
            named = [key for key in matches if PurePosixPath(key).name == path.name]
            if len(named) != 1:
                raise ValueError(f'{where}: set exports in studio/import.json for this cut: {source}')
            matches = named
        if matches:
            rel, = matches
            if self.media / rel in self.new_media:
                return rel
            if local := self.media_file(rel):
                self.sources.data(local)
                return rel
            raise ValueError(f'{where}: registered cut file is missing: {source}')

        rel = f'documents/{self.line}/cuts/{digest}{suffix}'
        if rel in self.assets:
            raise ValueError(f'{where}: registered cut has a different source checksum: {rel}')
        clean = clean_image(data, path)
        target = self.media / rel
        self.stage_media(target, clean, where)
        row = {'id': f'{self.line}-cut-{digest}{suffix}', 'kind': 'crop', 'file': rel,
               'export': rel, 'sha256': sha256(clean).hexdigest(), 'origin': 'chapter strip'}
        if clean != data:
            row['source_sha256'] = digest
        self.manifest.setdefault('schema_version', 1)
        self.manifest['assets'].append(row)
        self.assets[rel] = row
        return rel

    def cut_width(self, rel, where):
        if rel in self.checked_cut_widths:
            return
        self.checked_cut_widths.add(rel)
        try:
            from PIL import Image
        except ImportError:
            return  # The image extra is optional unless a derivative must be made.
        data = self.new_media.get(self.media / rel)
        if data is None:
            if not (path := self.media_file(rel)):
                return
            data = self.sources.data(path)
        try:
            with Image.open(io.BytesIO(data)) as image:
                width, height = image.size
        except (OSError, Image.DecompressionBombError):
            return  # The existing media validation handles unreadable assets.
        # Roughly 336 CSS pixels of usable width on a 390 px phone.
        if height * 336 < width * 24:
            self.notes.append(f'ADVICE: {where}: cut {rel} shrinks below 24 px high on a '
                              '390 px phone; crop to the words being read')

    def place_cut(self, asset, record):
        from familiar.reader.crop_match import CropMatcher, bound_reference
        from familiar.reader.scans import capture_path

        rel = relative(asset.lstrip('/'))
        row = self.assets.get(rel)
        if not row or row.get('kind') not in {'crop', 'document-scan'}:
            return
        rid = record['id']
        positions = row.get('cut_placements', {})
        current = positions.get(rid)
        if reference := bound_reference(record, current, row['sha256']):
            path = capture_path(self.instance, reference)
            if path and (data := self.sources.data(path)) is not None:
                if sha256(data).hexdigest() == current['sheet_sha256']:
                    return
        raw = self.new_media.get(self.media / rel)
        if raw is None and (path := self.media_file(rel)):
            raw = self.sources.data(path)
        if not raw:
            return
        if self.crop_matcher is None:
            self.crop_matcher = CropMatcher(self.instance, read=self.sources.data)
        placement, _ = self.crop_matcher.locate(record, raw)
        if placement:
            row.setdefault('cut_placements', {})[rid] = placement
        elif current:
            positions.pop(rid)
            if not positions:
                row.pop('cut_placements')

    def paper(self, item, where):
        """A paper `feed doc` holds in documents.json: its cuts and readings are copied, its title is the strip's."""
        key = item['doc']
        if key not in self.old_documents:
            raise ValueError(f'{where}: documents.json holds no paper {key}')
        self.documents[key] = self.old_documents[key]
        if item.get('kind') == DERIVED_PAPER:
            self.documents[key] = {**self.documents[key], 'kind': DERIVED_PAPER}
        return {'doc': key, 'title': item['caption'], **({'pick': item['pick']} if 'pick' in item else {})}

    def record(self, item, where, raw):
        from familiar.checks.engine import record_path
        if 'doc' in item:
            return self.paper(item, where)
        rid = item.get('record')
        caption = item.get('caption', '')
        asset = None
        if 'file' in item:
            rel = self.cut_asset(item['file'], where)
            asset = '/' + rel
            row = self.assets[rel]
            origin = row.get('origin')
            registered_record = origin.get('record') if isinstance(origin, dict) else None
            if registered_record and rid and registered_record != rid:
                raise ValueError(f'{where}: cut is registered to {registered_record}, not {rid}')
            rid = rid or registered_record
        elif rid:
            previous = self.old_documents.get(rid, {})
            registered = self.config.get('cuts', {}).get(rid)
            asset = '/' + relative(registered) if registered else (previous.get('snippets') or [{}])[0].get('asset')
        if not caption:
            self.notes.append(f'{where}: MISSING CAPTION for {rid}; add caption= to the R: line')
        record = self.sources.json(record_path(self.instance, rid), {}) if rid else {}
        if record and record.get('id') != rid:
            raise ValueError(f'{where}: record ID differs from {rid}')
        index_only = 'file' not in item and record.get('kind') == 'index-entry'
        if 'file' not in item and 'cut' not in item and not index_only:
            raise ValueError(f'{where}: give a cut or image for {rid}; a reading alone requires an index entry')
        if index_only:
            asset = None
        fictional = self.instance.config['family'].get('fictional') is True and record.get('fictional') is True
        if not index_only and ((rid and not record) or not (asset or fictional) or ('file' not in item and asset
                and not self.media_file(relative(asset.lstrip('/'))) and not fictional)):
            if 'file' in item:
                raise ValueError(f'{where}: unknown corpus record: {rid}')
            self.notes.append(f'{where}: record or registered crop is missing: {rid}')
            return frame('period-picture', [4, 3], f'{item["cut"]} — {item["reading"]}')
        if 'file' not in item and asset and (local := self.media_file(relative(asset.lstrip('/')))):
            self.sources.data(local)
        derived = item.get('kind') == DERIVED_PAPER
        if asset and not derived:
            self.cut_width(relative(asset.lstrip('/')), where)
            if record and record.get('kind') != 'index-entry':
                self.place_cut(asset, record)
        reading = '\n\n'.join(item[field] for field in ('cut', 'reading') if field in item)
        source = record.get('source', {})
        defaults = {'source': source.get('holder') or source.get('description', ''),
                    'where': source.get('locator', '').split('; archive:', 1)[0]}
        details = defaults | self.config.get('cut_details', {}).get(rid, {})
        doc = {'caption': caption, 'source': details['source'], 'where': details['where']}
        if index_only:
            doc.update(kind='index', read=reading)
        else:
            doc['snippets'] = [{'asset': asset, 'read': reading}]
        if rid:
            doc['record'] = rid
        else:
            doc['kind'] = 'studio-cut'
        if derived and not index_only:
            doc['kind'] = DERIVED_PAPER
        if fictional:
            doc.update(fictional=True, source=source.get('invented') or details['source'])
        key = rid or raw['id'] + '-cut'
        if 'file' in item or key in self.documents and self.documents[key] != doc:
            digest = sha256(json.dumps([asset, caption, reading]).encode()).hexdigest()[:16]
            key = f'{key}-{digest}'
        self.documents[key] = doc
        return {'doc': key, 'title': caption, **({} if index_only else {'pick': [1]})}

    def inspection(self, rid, cuts, flow, position, where):
        """Bind the question to the very cut selected by an earlier R: on this page."""
        docs = {n: self.documents.get(beat.get('doc'), {}) for n, beat in cuts.items()}
        matches = [n for n, doc in docs.items() if n < position and
                   (doc.get('record') or flow[n][1].get('record')) == rid]
        if len(matches) != 1:
            raise ValueError(f'{where}: inspect={rid} needs exactly one preceding R: for this record '
                             f'in the same chapter, found {len(matches)}')

        def selected(n):
            doc = docs[n]
            snippets = doc.get('snippets', [])
            pick = cuts[n].get('pick')
            if pick is None:
                return snippets
            base = doc.get('index_base', 1)
            if base not in (0, 1) or any(not 0 <= i - base < len(snippets) for i in pick):
                return []
            return [snippets[i - base] for i in pick]

        index, = matches
        error = f'{where}: inspect={rid} needs one local scan with a reading on an inline R:'
        snippets = selected(index)
        if (len(snippets) != 1 or flow[index][1].get('placement') == 'more'
                or docs[index].get('kind') in {DERIVED_PAPER, 'index', 'family-photograph', 'period-picture'}):
            raise ValueError(error)
        asset = snippets[0].get('asset')
        if not isinstance(asset, str) or not snippets[0].get('read') or not asset.startswith('/') or asset.startswith('//'):
            raise ValueError(error)
        rel = relative(asset[1:])
        if (PurePosixPath(rel).suffix.lower() not in {'.png', '.jpg', '.jpeg', '.webp'}
                or self.media / rel not in self.new_media and not self.media_file(rel)):
            raise ValueError(error)
        if any(s.get('asset') == asset for n in docs if n != index for s in selected(n)):
            raise ValueError(f'{where}: inspect={rid} is ambiguous, another R: uses the same scan')
        return asset

    def game(self, item, key, preceding_picture, inspection=None):
        if item['kind'] == 'assembly':
            from .assembly import picture_keys

            spec = self.old_play.get('assemblies', {}).get(key)
            if not spec:
                raise ValueError(f'assembly {key!r} is missing from play.json')
            self.play.setdefault('assemblies', {})[key] = spec
            for picture in picture_keys(spec):
                if picture in self.old_pictures:
                    self.pictures.setdefault(picture, self.old_pictures[picture])
            return {'do': {'kind': 'assembly', 'key': key}}
        kind, question = item['kind'], item['ask']
        options = item['options'].split(' / ')
        answer = item.get('answer')
        asset = self.pictures.get(preceding_picture, {}).get('asset')
        targets = self.config.get('spots', {}).get(asset, [])
        if kind == 'find' and options == [label for label, _ in targets] and asset not in self.play['spots']:
            prefix = 'Найди: ' if self.lang == 'ru' else 'Find: '
            self.play['spots'][asset] = [
                {**dict(zip(('x', 'y', 'w', 'h'), rectangle)), 'label': {self.lang: label},
                 'find': {self.lang: question if i == 0 else prefix + label + '.'},
                 'text': {self.lang: answer + '\n\n' + item['after'] if i == len(targets) - 1 else label}}
                for i, (label, rectangle) in enumerate(targets)
            ]
            return {'do': {'kind': 'spots', 'key': asset}}
        if kind == 'trace':
            answer = item['options'] + '\n\n' + answer
        if kind == 'find' and item['options'] not in ('-', '—'):
            question += '\n' + ', '.join(options)
        if kind not in ('guess', 'choice') or item['options'] in ('-', '—'):
            options = [self.labels['reveal']]
        answers = item['answers'].split(' / ') if 'answers' in item else [answer] * len(options)
        title = self.config.get('game_titles', {}).get(key, self.labels[kind])
        self.play['games'][key] = {'title': {self.lang: title}, 'intro': {self.lang: item['ask']},
                                  'steps': [{'q': {self.lang: question}, 'choices': [
                                      {'text': {self.lang: opt}, 'outcome': {self.lang: reply}}
                                      for opt, reply in zip(options, answers)]}],
                                  'truth': {'text': {self.lang: item['after']}}}
        # A separately authored playable scene follows the same stable activity key.
        if episode := self.old_play.get('games', {}).get(key, {}).get('episode'):
            self.play['games'][key]['episode'] = episode
        if inspection:
            game = self.play['games'][key]
            game['inspect'] = True
            game['truth']['record'] = inspection
        return {'do': {'kind': 'game', 'key': key}}

    def furniture(self, raw, chapter, previous, figure):
        """What a page shows around the telling: facts, places, links, the small tree, the clan, side boxes."""
        for key in ('kind', 'facts', 'links', 'places', 'clan', 'kidsRecords'):
            if key in raw:
                chapter[key] = raw[key]
        if 'tree' in raw:
            tree, old = {}, previous.get('tree', {})
            for side in ('parents', 'children'):
                if side in raw['tree']:
                    said = old.get(side, [])
                    tree[side] = [{**node, **({'name': retain_text(said[n].get('name'), node['name'], self.lang)}
                                             if 'name' in node and n < len(said) else {})}
                                  for n, node in enumerate(raw['tree'][side])]
            if 'highlight' in raw['tree']:
                tree['highlight'] = raw['tree']['highlight']
            chapter['tree'] = tree
        for group in ('extras', 'variants'):
            for box in raw.get(group, []):
                item = {'title': box['title'], 'text': '\n\n'.join(box['text'])}
                for key in ('more', 'kids'):
                    if box.get(key):
                        item[key] = box[key]
                if 'picture' in box:
                    beat = figure(*box['picture'])
                    if 'picture' in beat:
                        item['picture'] = beat['picture']
                if box['records']:
                    item['records'] = [self.record(paper, where, raw) for paper, where in box['records']]
                chapter.setdefault(group, []).append(item)
        for key in raw.get('play', []):
            kept = [(kind, key) for kind in ('games', 'spots', 'panos') if key in self.old_play.get(kind, {})]
            if not kept:
                raise ValueError(f'{raw["id"]}: play: {key} is not in play.json')
            for kind, key in kept:
                self.play[kind][key] = self.old_play[kind][key]

    def chapter(self, raw, part, previous):
        from .strip_attribution import _literal, refine_passages

        chapter = {'id': raw['id'], 'year': retain_text(previous.get('year'), raw['year'], self.lang),
                   'part': part, 'title': retain_text(previous.get('title'), raw['title'], self.lang),
                   'people': list(raw.get('people', [])), 'prose': {}, 'flow': [], 'figures': [], 'records': []}
        for field in ('reason_to_tell', 'fates'):
            if field in raw:
                chapter[field] = raw[field]
        if 'gen' in raw:
            chapter['gen'] = {**raw['gen'], **{key: retain_text(previous.get('gen', {}).get(key), raw['gen'][key], self.lang)
                                               for key in ('who', 'where') if key in raw['gen']}}
        previous_blocks = previous.get('prose', {})
        previous_figures = iter(previous.get('figures', []))
        text = []

        def figure(item, where, old_key=None, *, chapter_cut=None):
            if 'file' in item:
                beat = self.figure(item, where, raw, old_key, chapter_cut=chapter_cut)
            else:
                beat = {'placeholder': {k: v for k, v in item.items() if k != 'timeline'}}
            if key := item.get('timeline'):
                if key in self.old_play.get('timelines', {}):
                    self.play.setdefault('timelines', {})[key] = self.old_play['timelines'][key]
                beat['timeline'] = key
            return beat

        def block(passage, old=None):
            if not isinstance(old, dict):
                old = {}
            said = old.get('text')
            unchanged = (said.get(self.lang) if isinstance(said, dict) else said) == passage
            subjects = self.people(raw, passage)
            if unchanged and not subjects:
                subjects = old.get('people', [])
            return {**(old if unchanged else {}), 'text': said if unchanged else passage, 'people': subjects}

        def old_block(key, index):
            old = previous_blocks.get(key, [])
            return old[index] if index < len(old) else None

        def place(beat):
            chapter['flow'].append({'after': len(text) - 1, **beat})

        lead_item, location = raw['picture']
        cuts = {n: self.record(item, where, raw) for n, (tag, item, where) in enumerate(raw['flow']) if tag == 'R'}
        lead_cut = None
        if lead_item is None:
            lead = {}
        elif lead_file := lead_item.get('file'):
            lead_asset = '/' + self.export(lead_file)
            for n, beat in cuts.items():
                doc = self.documents.get(beat.get('doc'), {})
                for snippet in doc.get('snippets', []):
                    asset = snippet.get('asset')
                    if asset and doc.get('record') and (asset == lead_asset or raw['flow'][n][1].get('file') == lead_file):
                        choice = (asset.lstrip('/'), doc['record'])
                        if lead_cut and choice != lead_cut:
                            raise ValueError(f'{location}: header cut points to more than one record')
                        lead_cut = choice
        if lead_item is not None:
            lead = figure(lead_item, location, previous.get('picture'), chapter_cut=lead_cut)
        preceding_picture = lead.get('picture')
        if preceding_picture:
            chapter.update(lead)
        elif lead:
            place(lead)

        games = 0
        for n, (tag, item, where) in enumerate(raw['flow']):
            if tag == 'T':
                text.append(block(item, old_block('text', len(text))))
            elif tag == 'L':
                beat = figure(item, where, next(previous_figures, None) if 'file' in item else None)
                preceding_picture = beat.get('picture')
                if preceding_picture:
                    chapter['figures'].append(preceding_picture)
                    beat = {**beat, 'figure': len(chapter['figures']) - 1}
                    del beat['picture']
                place(beat)
            elif tag == 'R':
                beat = cuts[n]
                if 'doc' in beat:
                    if item.get('placement') == 'more':
                        chapter['records'].append({**beat, 'moreOnly': True})
                    else:
                        chapter['records'].append(beat)
                        place({'record': len(chapter['records']) - 1})
                else:
                    place(beat)
            else:
                key = item.get('key')
                if key is None:
                    games += 1
                    prefix = f'{self.line}/{raw["id"]}'
                    key = prefix if games == 1 else f'{prefix}-{games}'
                    if key in self.play['games']:
                        raise ValueError(f'{where}: activity id collision: {key}')
                inspection = self.inspection(item['inspect'], cuts, raw['flow'], n, where) if 'inspect' in item else None
                place(self.game(item, key, preceding_picture, inspection))
            if not raw.get('people') and isinstance(item, dict):
                for field in ('caption', 'says', 'cut', 'reading', 'ask', 'options', 'answer', 'answers', 'after'):
                    chapter['people'].extend(self.people(raw, item.get(field, '')))
        if lead_item is not None and not raw.get('people'):
            chapter['people'].extend(self.people(raw, lead_item.get('caption') or lead_item.get('says', '')))
        if 'kids' in raw:
            kids = previous.get('kids', {})
            chapter['kids'] = block(raw['kids'], kids)
            chapter['kids'].update({k: v for k, v in kids.items() if k not in {'text', 'people', 'sources'}})
        written = {'title': [block(raw['title'], old_block('title', 0))], 'text': text,
                   'ask': [block(raw['ask'], old_block('ask', 0))]}
        if raw['more']:
            written['more'] = [block(raw['more'], old_block('more', 0))]
        for key, blocks in written.items():
            passage = '\n\n'.join(_literal(p['text'], self.lang) for p in blocks)
            old = previous.get(key)
            chapter[key] = old if old and _literal(old, self.lang).split() == passage.split() else passage
            written[key], after = refine_passages(blocks, previous_blocks.get(key, []), self.lang, block)
            if key == 'text':
                for beat in chapter['flow']:
                    if beat['after'] >= 0:
                        beat['after'] = after[beat['after']]
        old_kids = _literal(previous.get('kids', {}).get('text'), self.lang)
        new_kids = raw.get('kids', '')
        if old_kids.split() == new_kids.split():
            if layers := previous_blocks.get('text_kids'):
                written['text_kids'] = [dict(layer) for layer in layers]
            if 'text_kids' in previous:
                chapter['text_kids'] = previous['text_kids']
        elif new_kids and (layers := previous_blocks.get('text_kids')):
            written['text_kids'], _ = refine_passages([block(new_kids)], layers, self.lang, block)
            if 'text_kids' in previous:
                chapter['text_kids'] = new_kids
        chapter['prose'] = written
        self.furniture(raw, chapter, previous, figure)
        if 'mentions' not in self.config and not raw.get('people') and previous.get('people'):
            # An undeclared page keeps its previous cast when there are no mention rules.
            chapter['people'] = list(previous['people'])
        else:
            chapter['people'] = sorted(set(chapter['people']))
        if 'sources' in previous:
            chapter['sources'] = previous['sources']
        return chapter


def translations(old, meta, chapters, pictures, play, instance):
    from familiar.checks.engine import _known_people

    from .builder import generation_name
    from .translations import snapshots, source_of

    language, languages = instance.source_language, instance.languages
    sources = {f'feed:{key}': meta[key] for key in ('title', 'lead')}
    people = None
    has_generation_translations = any(key.startswith('feed:gens.') and key.endswith('.name') for key in old)
    for n, gen in enumerate(meta.get('gens', [])):
        sources.update({f'feed:gens.{n}.{key}': gen[key] for key in ('name', 'kids') if key in gen})
        if not gen.get('name') and has_generation_translations:
            if people is None:
                people = _known_people(instance)
            sources[f'feed:gens.{n}.name'] = generation_name(people, meta.get('persons', {}), gen.get('ids', []))
    for chapter in chapters:
        cid = chapter['id']
        for key in ('title', 'text', 'more', 'ask', 'year'):
            if key in chapter:
                sources[f'{cid}:{key}'] = chapter[key]
        for key in ('title', 'text'):
            if key in chapter.get('kids', {}):
                sources[f'{cid}:kids.{key}'] = chapter['kids'][key]
        for index, spec in enumerate(chapter['records']):
            sources[f'{cid}:records.{index}'] = spec['title']
        for key in ('who', 'where'):
            if key in chapter.get('gen', {}):
                sources[f'{cid}:gen.{key}'] = chapter['gen'][key]
        for index, box in enumerate(chapter.get('extras', [])):
            for m, spec in enumerate(box.get('records', [])):
                sources[f'{cid}:extras.{index}.records.{m}'] = spec['title']
        for group in ('facts', 'places', 'extras', 'variants'):
            for index, node in enumerate(chapter.get(group, [])):
                prefix = f'{cid}:{group}.{index}'
                if isinstance(node, str) or group == 'facts':
                    # A fact is translated as one sentence, whether or not it names its people.
                    sources[prefix] = node if isinstance(node, str) else node['text']
                elif isinstance(node, dict):
                    sources.update({f'{prefix}.{key}': value for key, value in node.items()
                                    if isinstance(value, (str, dict))})

    def catalog(node, path):
        if isinstance(node, dict):
            if language in node and isinstance(node[language], str):
                key = 'catalog:' + '/'.join(quote(str(x), safe='') for x in path)
                sources[key] = node[language]
                saved = old.get(key, {})
                node.update({lang: saved[lang] for lang in languages if lang != language
                             and saved.get(lang) and source_of(saved, lang) == node[language]})
            else:
                for key, value in node.items():
                    catalog(value, [*path, key])
        elif isinstance(node, list):
            for index, value in enumerate(node):
                catalog(value, [*path, index])

    for key, item in pictures.items():
        catalog(item.get('caption'), ['pictures', key, 'caption'])
        if isinstance((item.get('ours') or {}).get('caption'), dict):
            catalog(item['ours']['caption'], ['pictures', key, 'ours', 'caption'])
    catalog(play, ['play'])
    # A translation follows its sentence when the page reorders its papers or facts; one whose sentence
    # changed stays, marked stale, until the next batch replaces it.
    said = {}
    for key, row in old.items():
        if not key.startswith('_') and isinstance(row, dict):
            for source in snapshots(row):
                said.setdefault((key.split(':', 1)[0], source), row)
    result = {key: row for key, row in old.items() if key.startswith('_')}
    for key, value in sources.items():
        source = value.get(language) if isinstance(value, dict) else value
        row = old.get(key)
        if not row or source not in snapshots(row):
            row = said.get((key.split(':', 1)[0], source), row)
        if row:
            result[key] = row
    return result


def retain_pictures(instance, folder, importer, meta, chapters):
    """Keep catalogue rows named by the replacement and by independently authored records."""
    keys, assets = set(), set()

    def references(value, field=None, *, local=True):
        if isinstance(value, dict):
            local = local and value.get('feed', folder.name) == folder.name
            for name, child in value.items():
                references(child, name, local=local)
        elif isinstance(value, list):
            for child in value:
                references(child, field, local=local)
        elif isinstance(value, str):
            if local and field in {'picture', 'pictures', 'figures', 'cover', 'ground', 'alternate'}:
                keys.add(value)
            if field in {'asset', 'image', 'full', 'originalAsset', 'cover', 'media', 'file'}:
                path = value.lstrip('/')
                assets.add(path)
                assets.add(path.removeprefix('media/'))

    for data in (meta, chapters, importer.documents, importer.play):
        references(data)
    for name in ('film.json', 'keepsakes.json', 'scenario.json'):
        references(importer.sources.json(folder / name))
    for key in ('world_map', 'edition', 'gallery'):
        references(importer.sources.json(instance.path(key)))
    feeds = instance.path('feeds')
    listing = sorted(feeds.glob('*/feed.json'))
    importer.sources.listings[feeds, '*/feed.json'] = listing
    for other in listing:
        if other.parent != folder:
            for name in ('feed.json', 'chapters.json', 'documents.json', 'play.json',
                         'film.json', 'keepsakes.json', 'scenario.json'):
                references(importer.sources.json(other.parent / name), local=False)

    def names_asset(node):
        if isinstance(node, dict):
            return any((key in {'asset', 'full'} and isinstance(value, str) and value.lstrip('/') in assets)
                       or names_asset(value) for key, value in node.items())
        return isinstance(node, list) and any(map(names_asset, node))

    for key, picture in importer.old_pictures.items():
        if key in keys or names_asset(picture):
            importer.pictures.setdefault(key, picture)
    return sorted(importer.old_pictures.keys() - importer.pictures.keys())


def chapter_words(chapter, language):
    """The paragraphs a chapter file owns, each under the digest state.json keeps of the last import."""
    values = {key: chapter.get(key) for key in ('title', 'year', 'text', 'ask', 'more')}
    values['kids'] = (chapter.get('kids') or {}).get('text')
    for key, value in values.items():
        said = value.get(language) if isinstance(value, dict) else value
        for line in str(said or '').splitlines():
            if words := ' '.join(line.split()):
                yield sha256(f'{key}:{words}'.encode()).hexdigest()[:12], key, words


def edited_past_studio(old, chapters, imported, language):
    """Installed words no import wrote and the chapter files do not hold: this import would erase them."""
    new = {chapter['id']: {digest for digest, _, _ in chapter_words(chapter, language)} for chapter in chapters}
    return [f'{cid} {key}: {words}' for cid, chapter in old.items()
            if cid in imported and cid in new for digest, key, words in chapter_words(chapter, language)
            if digest not in imported[cid] and digest not in new[cid]]


def compile_chapters(instance, folder, sources, config, raw, meta, *, allow_removal=False, discard_edits=False):
    from familiar.checks.engine import _known_people, record_path, record_paths

    from .strip_attribution import _page_scope, _passages, carry_attribution, refuse_prose_ids

    catalogue = folder / 'chapters.json'
    old = {ch['id']: ch for ch in sources.json(catalogue, [])}
    if not allow_removal and (omitted := omitted_chapters(raw, old)):
        raise ValueError(f'{catalogue}: installed chapter IDs omitted: {", ".join(omitted)}. Restore the studio strips or use '
                         '--out DIR to compare and --allow-remove-chapters to confirm the replacement')
    if not raw:
        raise ValueError(f'{catalogue}: no numbered studio chapters to import')
    documents = sources.json(folder / 'documents.json', {})
    record_ids = set(record_paths(instance)) | {item.get('record') for item in documents.values() if isinstance(item, dict)}
    for chapter in raw:
        for tag, item, _ in chapter['flow']:
            if tag == 'R':
                record_ids.add(item.get('record'))
        for box in chapter.get('extras', []) + chapter.get('variants', []):
            record_ids.update(item.get('record') for item, _ in box.get('records', []))
    for page in old.values():
        _, cited = _page_scope(page, _passages(page, instance.source_language, installed=True), documents)
        record_ids.update(cited)
    refuse_prose_ids(folder.name, raw, record_ids)
    importer = Importer(instance, sources, folder, config)
    starts = part_starts(config, meta, raw, old, instance.source_language)
    part = 0
    chapters = []
    every = config.get('part_marks', 'every') == 'every'  # "first": only a part's opening page carries its name
    for ch in raw:
        if ch['n'] in starts:
            part = part + 1 if 'parts' in config else starts[ch['n']]
        chapters.append(importer.chapter(ch, part if every or ch['n'] in starts else 0, old.get(ch['id'], {})))
        if not every and not chapters[-1]['part']:
            del chapters[-1]['part']

    def people_with_symbols():
        known = _known_people(instance)
        return known | {symbol: known[pid] for symbol, pid in meta.get('persons', {}).items() if pid in known}

    carry_attribution(old, chapters, importer.old_documents, importer.documents, importer.lang, importer.notes,
                      declared={chapter['id']: chapter['people'] for chapter in raw if chapter.get('people')},
                      read_record=lambda rid: sources.json(record_path(instance, rid), {}),
                      known_people=people_with_symbols)
    state = sources.json(folder / 'state.json', {})
    if edits := edited_past_studio(old, chapters, state.get('imported', {}), importer.lang):
        report = (f'{catalogue}: these words were written here after the last import and are in no chapter file:\n'
                  + '\n'.join(edits) + '\nPut them into studio/chapters and import again, or drop them with --discard-edits')
        if not discard_edits:
            raise ValueError(report)
        print(report)
    if config.get('cover_from_first', True) and 'picture' in chapters[0]:
        meta['cover'] = chapters[0]['picture']
    removed = retain_pictures(instance, folder, importer, meta, chapters)
    persons = meta.setdefault('persons', {})
    for pid in sorted({pid for chapter in chapters for pid in chapter['people']}):
        persons.setdefault(pid, pid)
    result = {folder / 'feed.json': meta, folder / 'chapters.json': chapters,
              folder / 'pictures.json': importer.pictures, folder / 'documents.json': importer.documents,
              folder / 'play.json': importer.play,
              folder / 'state.json': {**state, 'imported': {
                  chapter['id']: [digest for digest, _, _ in chapter_words(chapter, importer.lang)]
                  for chapter in chapters}}}
    if importer.manifest_path.is_file() or importer.manifest['assets']:
        result[importer.manifest_path] = importer.manifest
    localized = folder / 'translations.json'
    if (old_translations := sources.json(localized)) is not None:
        result[localized] = translations(old_translations, meta, chapters, importer.pictures, importer.play, instance)
    for note in importer.notes:
        print(note)
    return result | importer.new_media, removed


@boundary('diagnostic')
def blind_files(instance, feed, *, all_pictures=False):
    """Return local paths in reading order without exposing the strips to the reviewer."""
    try:
        folder, sources, config, chapters, _ = load(instance, feed)
        importer = Importer(instance, sources, folder, config)
        files = []
        with fixed_inputs():
            for chapter in chapters:
                slots = [chapter['picture'][0]]
                if all_pictures:
                    slots += [item for tag, item, _ in chapter['flow'] if tag == 'L']
                    slots += [box['picture'][0] for box in chapter.get('extras', []) + chapter.get('variants', [])
                              if 'picture' in box]
                for item in slots:
                    if item and 'file' in item and (path := importer.studio_picture_file(item, catalog=True)):
                        files.append(path)
        return files
    except (ValueError, KeyError, OSError):
        raise ValueError('cannot list pictures; ask the editor to check the studio inputs') from None


def run(instance, args):
    from familiar.instance.writer import studio_lock

    if args.feed_command == 'chapters' and args.out is None:
        with studio_lock(instance):
            return _run(instance, args)
    return _run(instance, args)


def _run(instance, args):
    from familiar.instance.writer import write_studio
    loaded = load(instance, args.feed, args.studio, args.config, args.source_ref,
                  draft=args.feed_command == 'storyboard')
    folder, sources, config, chapters, meta = loaded
    if args.feed_command == 'storyboard':
        from .storyboard import render
        out = args.out or instance.path('build') / 'storyboards' / (args.feed + '.html')
        page, notes = render(instance, loaded, out.resolve())
        write_studio(instance, {out: page.encode('utf-8')}, out=out.parent)
        print(notes)
        print(out)
        return
    changes, removed = compile_chapters(instance, *loaded, allow_removal=bool(args.out or args.allow_remove_chapters),
                                        discard_edits=bool(args.out or args.discard_edits))
    changes = {path: data if isinstance(data, bytes) else (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
               for path, data in changes.items()}
    if args.out:
        media = instance.path('media')
        changes = {args.out / ('media' / path.relative_to(media) if path.is_relative_to(media)
                               and path.name != 'manifest.json' else path.name): content
                   for path, content in changes.items()}
    written = write_studio(instance, changes, out=args.out, verify_inputs=sources.verify)
    print(f'{folder.name}: {len(chapters)} chapters')
    if removed:
        action = 'Would remove' if args.out else 'Removed'
        print(f'{action} unreferenced pictures: {", ".join(removed)}')
    here = {chapter['id'] for chapter in chapters}
    lost = [(place['id'], place['chapter']['id'])
            for key in ('places', 'homes') for place in (sources.json(instance.path('world_map'), {}).get(key) or [])
            if (place.get('chapter') or {}).get('feed') == folder.name and place['chapter']['id'] not in here]
    if lost:
        print('The world map leads to chapters that are gone, and the site will not build until they lead to new ones:')
        print('\n'.join(f'  {place} -> {chapter}' for place, chapter in lost))
    if not args.out:
        print(f'Commit the whole folder feeds/{folder.name}, state.json with it: it knows what this import wrote.')
        outside_feed = sorted(path.relative_to(instance.root).as_posix() for path in written
                              if not path.is_relative_to(folder))
        if outside_feed:
            print('Also written outside the feed. Include these files in the commit:')
            print('\n'.join(outside_feed))
