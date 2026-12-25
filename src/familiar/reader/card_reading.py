# START_MODULE_CONTRACT: MOD-READER-CARD-READING
# PURPOSE: Split card writing from owner notes, and apply the family's reader place forms.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - raw card notes are absent from the reader graph and shared desk delivery
# - reader place forms never change the reading of a paper
# - changing the story's source leaves the saved translations marked stale
# CHANGES_WITH:
# - MOD-READER-GRAPH
# - MOD-PUBLICATION
# :END_MODULE_CONTRACT
import re
import unicodedata

from familiar.instance.edition import _editions
from familiar.instance.gate import shared
from familiar.instance.memory_visibility import select
from familiar.tree.builder import read_json

OWNER_NOTES = 'desk/card-notes.json'


def _note(rows, text, label=''):
    if isinstance(text, dict):
        text = next((v for v in text.values() if isinstance(v, str) and v.strip()), '')
    if isinstance(text, str) and text.strip():
        row = {'text': text, **({'label': label} if label else {})}
        if not any(previous['text'] == text for previous in rows):
            rows.append(row)


def separate_notes(instance, graph, owner):
    """Keep verbatim tellings and working notes in the separate owner delivery."""
    people = graph['people']
    migration = {label for _, edition in _editions(instance) for label in edition.get('owner_fact_labels', [])}
    aliases = graph.get('identityAliases', {})
    raw = {}
    for source in graph['sources'].values():
        if source.get('kind') != 'memory':
            continue
        texts = [source.pop(field, None) for field in ('text', 'description')]
        if owner is not None:
            for pid in source.get('subjects', []):
                if (pid := aliases.get(pid, pid)) in people:
                    rows = raw.setdefault(pid, [])
                    for text in texts:
                        _note(rows, text)
    if owner is not None:
        for _, telling in select(instance)[0]:
            for item in telling.get('items', []):
                pid = item.get('person')
                if (pid := aliases.get(pid, pid)) in people and not item.get('derived'):
                    _note(raw.setdefault(pid, []), item.get('text'))
    for pid, person in people.items():
        rows = raw.get(pid, [])
        for note in person.pop('ownerNotes', []):
            _note(rows, note)
        for note in person.pop('notes', []):
            _note(rows, note.get('text') or note.get('plain'))
        for key in ('facts', 'retiredFacts'):
            if key not in person:
                continue
            kept = []
            for fact in person[key]:
                label = fact.get('label', '')
                private = (fact.get('audience') == 'owner' or fact.get('scope') == 'search'
                           or isinstance(label, str) and (label == 'notes' or label in migration)
                           or fact.get('testimony') and not fact.get('eventType'))
                if private:
                    _note(rows, fact.get('text'), label if isinstance(label, str) else '')
                else:
                    kept.append(fact)
            person[key] = kept
        for amendment in person.get('amendments', []):
            if amendment.get('origin') != 'record' and (original := amendment.pop('original', None)):
                _note(rows, original)
        if rows and owner is not None:
            owner[pid] = rows


def story_translations(instance, graph):
    """Compare the source snapshot stored with the translations, as on a feed."""
    from familiar.instance.edition import stale_story_languages

    for person in graph['people'].values():
        story = person.get('story')
        if not isinstance(story, dict):
            continue
        if stale := stale_story_languages(instance, story):
            person['storyTranslationsStale'] = stale
        story.pop('_source', None)


def _key(text):
    return unicodedata.normalize('NFC', text.strip()).casefold()


def place_forms(instance):
    path = instance.path('reader_places')
    return shared(instance, 'reader-places', lambda: read_json(path, {}))


def apply_places(instance, graph, *, papers=None, keep_story_language=False):
    """Use a shared spelling for each display of a place; keep the paper's place key."""
    source = instance.source_language
    from familiar.tree.reader_names import family_table
    lookup = {_key(alias): forms for alias, forms in family_table(instance)[2].items()}
    for place, row in place_forms(instance).items():
        keys = [place, *row.get('aliases', []), *row['forms'].values()]
        found = next((lookup[_key(k)] for k in keys if _key(k) in lookup), {})
        for alias in keys:
            lookup[_key(alias)] = found | row['forms']
    if not lookup:
        return

    def local(value):
        text = value.get(source) if isinstance(value, dict) else value
        if isinstance(text, str) and (' · ' in text or ' → ' in text):
            # A route is a sequence of places, not one alias for a village.
            parts = re.split(r'( · | → )', text)
            rows = [lookup.get(_key(part), {}) for part in parts[::2]]
            result = dict(value) if isinstance(value, dict) else {source: text}
            for lang in instance.reader_languages:
                if lang not in result and all(row.get(lang) for row in rows):
                    translated = parts[:]
                    translated[::2] = [row[lang] for row in rows]
                    result[lang] = ''.join(translated)
            return result
        if isinstance(value, dict):
            candidates = [value.get(source), *value.values()]
        else:
            candidates = [value]
        forms = next((lookup[_key(text)] for text in candidates
                      if isinstance(text, str) and _key(text) in lookup), None)
        if not forms:
            return value
        old = value if isinstance(value, dict) else {source: value}
        return old | forms

    def field(row, key):
        if row.get(key):
            row[key] = local(row[key])

    def events(row):
        for event in row.get('events', []):
            field(event, 'place')

    for person in graph['people'].values():
        field(person.get('cardPresentation') or {}, 'place')
        events(person)
        for match in person.get('probableIdentities', []):
            events(match.get('card') or {})
    for family in graph.get('families', []):
        events(family)
    for group in ('places', 'homes'):
        for row in (graph.get('worldMap') or {}).get(group, []):
            field(row, 'place')
    for feed in graph.get('feeds', []):
        for chapter in feed['chapters']:
            for row in chapter.get('places', []):
                field(row, 'name')
            if not keep_story_language:
                field(chapter.get('gen') or {}, 'where')
            for beat in chapter.get('flow', []):
                for part in ((beat.get('do') or {}).get('assembly') or {}).get('parts', []):
                    field(part, 'place')
    paper_places = {}
    for paper in (graph['sources'] if papers is None else papers).values():
        place = paper.get('paperPlace')
        if isinstance(place, str) and isinstance(forms := local(place), dict):
            paper_places[place] = forms
    if paper_places:
        graph['placeNames'] = paper_places


def set_place(instance, place, language, text):
    """Update a place once, including all of its known spellings in the display."""
    import json
    from familiar.instance.writer import mutate

    if language not in instance.reader_languages or not text.strip():
        raise ValueError('Choose a configured language and a nonempty place name')
    path = instance.path('reader_places')
    expected = path.read_bytes()
    places = json.loads(expected)
    needle = _key(place)
    keys = [key for key, row in places.items()
            if any(_key(alias) == needle for alias in (key, *row.get('aliases', []), *row['forms'].values()))]
    if place in places:
        key = place
    elif len(keys) == 1:
        key = keys[0]
    else:
        raise ValueError('Use one exact place key from the reader places file')
    row = places[key]
    # The former display word can still arrive from a previously translated card.
    previous = row['forms'].get(language)
    if previous and previous != key and previous not in row.get('aliases', []):
        row.setdefault('aliases', []).append(previous)
    row['forms'][language] = text.strip()
    mutate(instance, {path: places}, expect={path: expected})
    return {'place': key, 'language': language, 'text': row['forms'][language]}
