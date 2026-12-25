# START_MODULE_CONTRACT: MOD-FAMILY-EDITION
# PURPOSE: Carry authored cards, galleries and announcements into privacy-governed reader projections.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - editorial input cannot override document, address or public-display exclusions [review: engine lead]
# - every selected gallery file must resolve even when its owner is private [review: engine lead]
# - a birth adopted from a paper replaces the card's own inferred year [review: engine lead]
# - canonical card decisions win over an alias without losing distinct alias facts [review: engine lead]
# - imported photographs append to curated cards and follow active person identities [review: engine lead]
# - editorial rows follow a recorded snapshot withdrawal and come back on undo [review: engine lead]
# - an editorial portrait follows its canonical card as one image pair [review: engine lead]
# - a story edit preserves other cards and the source on which each translation was based [review: engine lead]
# - announcements carry only references to destinations present in the restricted reader graph [review: engine lead]
# CHANGES_WITH:
# - MOD-PUBLICATION (card schema and disclosure policies)
# - MOD-INSTANCE-VALIDATION (editorial references are checked at intake)
# - docs/reader-export.md
# :END_MODULE_CONTRACT
import copy
import json

CARD_FIELDS = {'name', 'namePresentation', 'cardPresentation', 'story', 'storyMore',
               'summary', 'facts', 'media', 'illustrations', 'portrait', 'relationshipUncertain', 'ownerNotes'}


def stale_story_languages(instance, story):
    current = story.get(instance.source_language)
    source = story.get('_source')
    return [lang for lang in instance.languages if lang != instance.source_language and story.get(lang)
            and current and current != (source.get(lang) if isinstance(source, dict) else source)]


def set_story(instance, person, language, text):
    from familiar.checks.engine import _known_people
    from .writer import write_edition

    if language not in instance.languages or not text.strip():
        raise ValueError('Choose a configured language and a nonempty card story')
    card = _known_people(instance).get(person)
    if card is None:
        raise ValueError('Select a person ID from the working tree')
    person = card['id']
    base = instance.path('edition')
    path = (next((path for path, data in _editions(instance) if person in data['people']), base / 'cards.json')
            if base.is_dir() else base)
    before = path.read_bytes() if path.is_file() else None
    data = json.loads(before) if before is not None else {'schema_version': 1, 'people': {}}
    patch = data['people'].setdefault(person, {})
    source_language = instance.source_language
    previous = patch.get('story')
    story = dict(previous) if isinstance(previous, dict) else {source_language: previous} if previous else {}
    story[language] = text
    if language != source_language and story.get(source_language):
        source = story.get('_source')
        if not isinstance(source, dict):
            source = {lang: source for lang in instance.languages if lang != source_language and story.get(lang) and source}
        story['_source'] = {**source, language: story[source_language]}
    if story != previous:
        patch['story'] = story
        write_edition(instance, path, data, before)
    return {'person': person, 'language': language, 'stale': stale_story_languages(instance, story)}


def cards(instance):
    """Optional file or directory; legacy people/feeds/updates envelopes select only people."""
    from .gate import shared
    return shared(instance, 'edition-cards', lambda: _cards(instance))


def _cards(instance):
    from .publication import project
    result = {}
    for path, data in _editions(instance):
        for pid, patch in data['people'].items():
            if not isinstance(patch, dict):
                raise ValueError(f'{path}: editorial card must be an object: {pid}')
            patch = {key: value for key, value in patch.items() if key in CARD_FIELDS}
            if pid in result:
                raise ValueError(f'{path}: duplicate editorial card: {pid}')
            notes = patch.get('ownerNotes', [])
            if not isinstance(notes, list) or not all(isinstance(note, str) for note in notes):
                raise ValueError(f'{path}: ownerNotes must be a list of texts: {pid}')
            project(patch, 'person', instance.languages)  # validate declared shapes/text
            result[pid] = patch
    return result


def _editions(instance):
    from .gate import shared
    return shared(instance, 'edition-inputs', lambda: list(_read_editions(instance)))


def _read_editions(instance):
    from .gate import file_text, files_under, is_file
    from .subjects import normalized_json
    base = instance.path('edition')
    if not base.exists() and not is_file(base) and ('edition' in instance.overrides or 'edition' in instance.host_paths):
        raise ValueError(f'edition: declared input is missing: {base}')
    paths = [base] if is_file(base) else [path for path in files_under(base) if path.suffix == '.json']
    for path in paths:
        data = normalized_json(file_text(path))
        if not isinstance(data, dict) or not isinstance(data.get('people'), dict):
            raise TypeError(f'{path}: edition requires a people map')
        if 'schema_version' in data and (type(data['schema_version']) is not int or data['schema_version'] != 1):
            raise ValueError(f'{path}: unsupported edition schema_version')
        yield path, data


def announcement_targets(graph):
    people = {pid for pid, person in graph['people'].items()
              if not (person.get('placeholder') or person.get('connector') or person.get('knot'))}
    papers = {sid for sid, source in graph['sources'].items() if source.get('asset') or source.get('image')}
    feeds = {feed['id']: dict.fromkeys(chapter['id'] for chapter in feed['chapters'])
             for feed in graph['feeds'] if feed.get('chapters')}
    return people, papers, feeds


def announcements(instance, graph, field='announcements'):
    """Select only destinations the restricted reader graph can show."""
    people, papers, feeds = announcement_targets(graph)
    aliases = graph.get('identityAliases', {})
    shown_as = graph.get('presentationAliases', {})
    for _, data in _editions(instance):
        rows = data.get(field)
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict) or any(not isinstance(value, str) for value in row.values()):
                continue
            if row.keys() == {'person'}:
                pid = aliases.get(row['person'], row['person'])
                pid = shown_as.get(pid, pid)
                if pid in people:
                    yield {'person': pid}
            elif row.keys() == {'paper'}:
                if row['paper'] in papers:
                    yield row
            elif row.keys() in ({'feed'}, {'feed', 'chapter'}):
                chapters = feeds.get(row['feed'])
                if chapters and ('chapter' not in row or row['chapter'] in chapters):
                    yield row


def errors(instance, *, withdrawn=()):
    """Check the entire authored selection, not just today's public subset."""
    from familiar.checks.engine import _known_people

    patches = cards(instance)
    if not patches:
        return
    known = _known_people(instance)

    def assets(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key in {'asset', 'full', 'originalAsset'} and child:
                    if not instance.media_file(child):
                        yield f'edition: missing local gallery file: {child}'
                else:
                    yield from assets(child)
        elif isinstance(value, list):
            for child in value:
                yield from assets(child)

    for pid, patch in patches.items():
        if pid in withdrawn:
            continue
        if pid not in known:
            yield f'edition: unknown person: {pid}; inspect ids with tree build --view working'
        images = patch.get('media', []) + patch.get('illustrations', [])
        if 'portrait' in patch:
            images = [*images, patch['portrait']]
        for image in images:
            if not isinstance(image, dict) or not image.get('asset'):
                yield f'edition: gallery requires declared image fields and a local asset: {pid}'
            yield from assets(image)


def _born_on_paper(person):
    """An entry adopted a birth from a paper: a year somebody once worked out for the card steps back.
    An imported date is no such entry, the editor may have weighed it and chosen another year."""
    from familiar.tree.birth_evidence import BIRTH, BIRTH_ROLES, from_birth
    from familiar.tree.life import recorded
    return any((e.get('type') or e.get('tag')) in BIRTH and (e.get('role') or 'child') in BIRTH_ROLES and e.get('status') == 'verified'
               and (e.get('provenance') or e.get('sources')) and recorded(e) and from_birth(e.get('date'))
               for e in person.get('events') or [])


def apply(instance, graph):
    """Overlay only card fields; restrict_graph subsequently enforces display exclusions."""
    aliases = graph.get('identityAliases', {})
    patches = copy.deepcopy(cards(instance))
    for pid in graph.get('_withdrawnSnapshotCards', []):
        patches.pop(pid, None)
    for alias, target in aliases.items():
        patch = patches.pop(alias, None)
        if patch is None:
            continue
        kept = patches.setdefault(target, {})
        for key, value in patch.items():
            if key not in kept:
                kept[key] = value
            elif key in {'facts', 'ownerNotes'}:
                kept[key] += [f for f in value if f not in kept[key]]
            elif isinstance(value, dict) and key not in {'story', 'portrait'}:
                kept[key] = value | kept[key]
    for pid, patch in patches.items():
        if pid not in graph.get('people', {}):
            raise ValueError(f'edition: unknown projected person: {pid}')
        person = graph['people'][pid]
        for key, value in patch.items():
            if key in {'namePresentation', 'cardPresentation'}:
                if key == 'cardPresentation' and value.get('birthKind') == 'inferred' and _born_on_paper(person):
                    value = {k: v for k, v in value.items() if k not in {'birth', 'birthKind', 'dateBasis', 'dateReference'}}
                person.setdefault(key, {}).update(value)
            elif key == 'facts':
                labels = {f.get('label') for f in value}
                person[key] = value + [f for f in person.get(key, []) if f.get('card') and f.get('label') not in labels]
            else:
                person[key] = value
    from .gallery import attach
    attach(instance, graph)
    return graph
