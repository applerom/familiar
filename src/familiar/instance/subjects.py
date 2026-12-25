# START_MODULE_CONTRACT: MOD-SUBJECT-CLOSURE
# PURPOSE: Resolve exact structured participants and corpus dependencies through every publication route.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - document, scan, cover and nested variants share record subject resolution [test: tests/gate/test_data_guarantees.py::test_f2_record_subject_cannot_be_omitted]
# - explicit record roles resolve across every document and picture path [review: engine lead]
# - retired facts retain the same corpus subject closure as current facts [review: engine lead]
# - typed literal excerpts cannot expose full records or substitute their text [review: engine lead]
# - linked document subjects accumulate across galleries, chapters and facts before any reader filtering [review: engine lead]
# - a narrator reference on reported kinship resolves to a canonical family person [review: engine lead]
# - declared cut-out subjects cannot replace corpus subjects; chapter context is only a fallback [review: engine lead]
# - generated photo restorations bind real originals and identified subjects before any privacy omission [review: engine lead]
# - coloured pairs bind their original's subjects and record before chapter attribution [test: tests/gate/test_data_guarantees.py::test_photo_treatment_stays_local_for_living_subject]
# - a card portrait names its canonical subject; photographs reuse only the restoration of their exact frame [review: engine lead]
# - a portrait's depicted subjects stay frame-specific while its whole record and capture still govern disclosure [review: engine lead]
# - attaching an archival photograph elsewhere cannot subtract its identified subjects [review: engine lead]
# - a protected person's citation closes the whole document unless its corpus record declares complete subjects and the citation is only an inference [test: tests/gate/test_data_guarantees.py::test_f2_record_subject_cannot_be_omitted]
# - family chapter papers with identified participants keep their own subject attribution [review: engine lead]
# - a public census or family annex needs a complete participant list, including children [test: tests/gate/test_data_guarantees.py::test_f2_record_subject_cannot_be_omitted]
# - a source's named people are those its record and declaration name; chapter and citation contexts only widen its disclosure subjects [test: tests/gate/test_data_guarantees.py::test_f2_record_subject_cannot_be_omitted]
# CHANGES_WITH:
# - MOD-PUBLICATION
# - MOD-CHECKS-PRIVACY
# :END_MODULE_CONTRACT
import copy
import json
import pickle
import re
import unicodedata
from dataclasses import dataclass, field

from familiar.research.coverage_evidence import RESEARCH_TRACE


def normalized(value):
    if isinstance(value, str):
        return unicodedata.normalize('NFC', value)
    if isinstance(value, list):
        return [normalized(v) for v in value]
    if isinstance(value, dict):
        result = {normalized(k): normalized(v) for k, v in value.items()}
        if len(result) != len(value):
            raise ValueError('duplicate canonical NFC id or field')
        return result
    return value


def normalized_json(text, **options):
    """json.loads with canonical NFC text. Parts of NFC text are NFC too, so most files need no second walk."""
    value = json.loads(text, **options)
    return value if '\\u' not in text and unicodedata.is_normalized('NFC', text) else normalized(value)


def recorded_match(record):
    """A recorded identification can name a participant; a search candidate cannot."""
    from familiar.tree.life import recorded
    match = record.get('match') or {}
    if match.get('confidence') == 'same' and recorded(record) and recorded(match):
        return match.get('tree_id')
    return None


def feedback_record(record):
    """A home paper copied from a family member's feedback is their document."""
    locator = (record.get('source') or {}).get('locator')
    return (record.get('kind') == 'home-paper' and isinstance(locator, str)
            and locator.replace('\\', '/').removeprefix('./').startswith('family/feedback/inbox/'))


def protected_record(record):
    return feedback_record(record) or record.get('privacy') in {'living', 'living-possible'}


def explicit_subjects(record):
    """Declared record references: people values, subjects.person, person.id, relatives.id."""
    subjects = []
    mapping = record.get('people', {})
    subjects.extend(mapping.values() if isinstance(mapping, dict) else mapping)
    subjects.extend(s.get('person') if isinstance(s, dict) else s for s in record.get('subjects', []))
    person = record.get('person')
    if isinstance(person, str):
        subjects.append(person)
    elif isinstance(person, dict) and person.get('id'):
        subjects.append(person['id'])
    elif pid := recorded_match(record):
        subjects.append(pid)
    unsupported = {'person', 'person_id', 'personId', 'canonical', 'canonical_id', 'subjects', 'people'}
    if isinstance(person, dict) and unsupported.intersection(person):
        raise ValueError('unsupported primary person reference; use person.id')
    for relative in record.get('relatives', []):
        if not isinstance(relative, dict):
            raise ValueError('record relatives must be objects; canonical reference is relatives[].id')  # noqa: TRY004
        if relative.get('id'):
            subjects.append(relative['id'])
        if unsupported.intersection(relative):
            raise ValueError('unsupported relative reference; use relatives[].id')
    for event in record.get('events', []):
        subjects.extend(s.get('person') if isinstance(s, dict) else s for s in event.get('subjects', []))
    for field_people in record.get('field_subjects', {}).values():
        subjects.extend(field_people)
    return list(dict.fromkeys(normalized(s) for s in subjects if s))


@dataclass
class Closure:
    people: set = field(default_factory=set)
    records: dict = field(default_factory=dict)
    images: list = field(default_factory=list)


def _excerpt(data, fields):
    """A typed text excerpt selects literal fields, never a whole scan or reading."""
    if not isinstance(fields, list) or not fields or any(not isinstance(f, str) for f in fields):
        raise ValueError('TRUST-01: excerpt must name literal record fields')
    mapping = data.get('field_subjects', {})
    if any(f not in data.get('fields', {}) or f not in mapping or not isinstance(mapping[f], list) or not mapping[f] for f in fields):
        raise ValueError('TRUST-06: excerpt fields need recorded subjects; classify or separate the document first')
    privacy = 'living' if protected_record(data) else data.get('privacy')
    return {'id': data['id'], 'kind': data.get('kind'), 'fictional': data.get('fictional', False),
            'record_role': data.get('record_role'),
            **({'privacy': privacy} if privacy else {}),
            'fields': {f: data['fields'][f] for f in fields}, 'excerpt': fields,
            'subjects': list(dict.fromkeys(p for f in fields for p in mapping[f]))}


def photo_pair(instance, image):
    """Bind a treatment to its real frame; dimensions cannot establish facial fidelity."""
    if image.get('kind') == 'photo-restoration':
        original = image.get('orig')
        if not isinstance(original, dict):
            raise ValueError('TRUST-08: photo restoration needs its real original frame')
        from .restorations import bind
        bind(instance, original, image)
        return
    if image.get('ours', {}).get('kind') == 'photo-restoration':
        from .restorations import bind
        bind(instance, image, image['ours'])
        return
    if image.get('kind') == 'photo-treatment':
        original = image.get('orig')
        if not isinstance(original, dict) or original.get('kind') == 'photo-treatment':
            raise ValueError('TRUST-08: photo treatment needs its real original frame')
        photo_pair(instance, dict(original, ours=image))
        return
    treatment = image.get('ours', {})
    if treatment.get('kind') != 'photo-treatment':
        return
    from familiar.checks.engine import generated, record_path
    from .archive import photograph_rights
    if image.get('kind') == 'family-photograph':
        rights = photograph_rights(instance, image)
        genuine = 'subjects' in image and rights and rights.get('holder') and rights.get('permissions', {}).get('family_app')
    else:
        genuine = image.get('kind') in {'period-picture', 'document-scan'} and record_path(instance, image.get('record')).is_file()
    if not genuine or generated(image) or image.get('reconstruction') or treatment.get('generated') or treatment.get('reconstruction'):
        raise ValueError('TRUST-10: photo treatment needs a real original with a corpus record or family-photo rights')
    if not treatment.get('disclosure') or not image.get('caption') or not treatment.get('caption'):
        raise ValueError('TRUST-08: photo treatment needs original and treatment captions and disclosure')
    original = {k: copy.deepcopy(v) for k, v in image.items() if k != 'ours'}
    reference = treatment.get('orig')
    if reference is not None and reference != image.get('asset') and not (isinstance(reference, dict) and reference.get('asset') == image.get('asset')):
        raise ValueError('TRUST-08: photo treatment must name the same original frame')
    if ('record' in treatment and treatment['record'] != image.get('record') or
            'subjects' in treatment and treatment['subjects'] != image.get('subjects')
            and not (image.get('_document_attributed') or treatment.get('_document_attributed'))):
        raise ValueError('TRUST-06: photo treatment cannot change original subjects or record')
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError('Photo treatments require Pillow; install familiar[images]') from exc
    paths = [instance.media_file(item.get('asset', '')) for item in (image, treatment)]
    if not all(paths):
        raise ValueError('TRUST-10: photo treatment or original file is missing')
    with Image.open(paths[0]) as original_frame, Image.open(paths[1]) as edited:
        if original_frame.size != edited.size:
            raise ValueError('TRUST-08: photo treatment and original dimensions differ')
    treatment['orig'] = original
    if not treatment.get('_document_attributed'):
        treatment['subjects'] = list(image.get('subjects', []))
    if image.get('record'):
        treatment['record'] = image['record']


def closure(instance, value, *, shape='chapter', documents=None, pictures=None, people=None):
    """Author lists add subjects; no route can subtract a linked record's subjects."""
    from familiar.checks.engine import _known_people, load, record_path

    from .gate import shared
    from .publication import SCHEMAS
    from .gallery import photograph
    known = _known_people(instance) if people is None else people
    documents, pictures = documents or {}, pictures or {}
    result = Closure()

    from .restorations import restorations
    restored_assets = {v.get('asset') for r in restorations(value)
                       for v in (r['versions'] if isinstance(r.get('versions'), list) else [])
                       if isinstance(v, dict)}

    def person(pid):
        pid = normalized(pid)
        row = known.get(pid)
        if row is None:
            raise ValueError('TRUST-01: unknown canonical person id: ' + str(pid) + '; inspect ids with tree build --view working')
        result.people.add(row.get('id', pid))

    def record(rid, excerpt=None):
        rid = normalized(rid)
        if rid in documents and documents[rid].get('record') != rid:
            walk(documents[rid], 'document')
            return
        path = record_path(instance, rid)
        def read():
            if not path.is_file():
                raise ValueError('TRUST-01: unknown canonical record id: ' + str(rid))
            return load(path, {})

        # Closure consumers read the normalized record. Each excerpt is still
        # derived separately with its own literal fields and subjects.
        full = shared(instance, ('closure-record', path), read)
        data = full if excerpt is None else _excerpt(full, excerpt)
        if rid not in result.records or excerpt is None:
            result.records[rid] = data
        elif result.records[rid].get('excerpt'):
            result.records[rid] = _excerpt(full, list(dict.fromkeys(result.records[rid]['excerpt'] + excerpt)))
        for pid in explicit_subjects(data):
            person(pid)

    person_fields = {
        'chapter': {'people'}, 'feed': {'people'}, 'image': {'subjects', 'owners'},
        'document': {'subjects'}, 'source': {'subjects'}, 'node': {'id'}, 'small-tree': {'highlight'},
        'clan': {'parents'}, 'clan-family': {'head', 'spouse', 'kids'}, 'gen': {'ids'},
        'family': {'husband', 'wife', 'children'}, 'edge': {'from', 'to', 'parent', 'child'},
        'reported-kinship': {'viewer'},
        'hardship': {'people'}, 'graph': {'root'},
        'fact': {'people'}, 'variant': {'people'}, 'place': {'people'},
        'extra': {'people'}, 'link': {'people'}, 'kids': {'people'},
    }

    def walk(node, kind):
        if kind == 'retired-fact':
            kind = 'fact'
        if node is None:
            return
        if isinstance(kind, list):
            for child in node:
                walk(child, kind[0])
            return
        if isinstance(kind, tuple):
            for child in node.values():
                walk(child, kind[1])
            return
        if kind not in SCHEMAS or not isinstance(node, dict):
            return
        if kind in {'document', 'source', 'snippet'} and (node.get('kind') == 'photo-restoration' or
                any(node.get(k) in restored_assets for k in ('asset', 'full') if node.get(k)) or
                any(restorations(node))):
            raise ValueError('TRUST-08: photo restoration is never a document or source')
        if kind == 'person':
            person(node['id'])
        if kind == 'image':
            photo_pair(instance, node)
            for rid in node.get('_image_records', []):
                record(rid)
            if photo := photograph(instance, node.get('asset')):
                for pid in photo['subjects']:
                    person(pid)
            if node.get('kind') == 'photo-treatment' and not node.get('orig'):
                raise ValueError('TRUST-08: photo treatment needs its original frame')
            result.images.append(node)
        if (kind in {'document', 'image', 'source', 'fact'} and node.get('record') and
                (kind != 'source' or node.get('kind') not in {'memory', 'import', 'gedcom'})):
            selection = node.get('excerpt')
            if selection is not None:
                if kind not in {'document', 'source'} or node.get('full') or node.get('asset') or any(p.get('asset') for p in node.get('parts', node.get('snippets', []))):
                    raise ValueError('TRUST-06: text excerpt cannot include a scan or full document')
                source = _excerpt(load(record_path(instance, node['record']), {}), selection)
                for part in ([node] + node.get('parts', []) if node.get('read') else node.get('snippets', [])):
                    if part.get('field') not in source['fields'] or part.get('read') != source['fields'][part['field']]:
                        raise ValueError('TRUST-02: excerpt reading must equal its selected literal field')
            record(node['record'], selection)
            if kind in {'document', 'image'} and node.get('subjects') and not node.get('_document_attributed'):
                declared = {known[p].get('id', p) for p in node['subjects'] if p in known}
                actual = {known[p].get('id', p) for p in explicit_subjects(result.records[node['record']]) if p in known}
                if actual - declared:
                    raise ValueError('TRUST-06: declared subjects disagree with corpus record: ' + node['record'])
        if kind in {'chapter', 'feed'}:
            for blocks in node.get('prose', node.get('_prose', {})).values():
                for block in blocks:
                    for pid in block['people']:
                        person(pid)
                    for pid in block.get('otherwise', {}).get('people', []):
                        person(pid)
        if kind == 'chapter':
            for ref in node.get('records', []):
                if 'doc' in ref:
                    if ref['doc'] not in documents:
                        raise ValueError('TRUST-01: unknown document id: ' + str(ref['doc']))
                    walk(documents[ref['doc']], 'document')
        for key, child in node.items():
            if key in person_fields.get(kind, set()):
                for pid in child if isinstance(child, list) else [child]:
                    if pid:
                        person(pid)
            elif kind == 'feed' and key == 'cover' and child in pictures:
                walk(pictures[child], 'image')
            elif key in SCHEMAS[kind]:
                target = SCHEMAS[kind][key].shape
                if kind == 'image' and key == 'orig' and isinstance(child, str):
                    child = {'asset': child}
                if target == 'image' and isinstance(child, str):
                    if child not in pictures:
                        raise ValueError('TRUST-01: unknown picture id: ' + child)
                    child = pictures[child]
                if target == ['image']:
                    child = [pictures.get(v, v) if isinstance(v, str) else v for v in child]
                walk(child, target)
        if kind == 'extra':
            for ref in node.get('records', []):
                if ref.get('doc') in documents:
                    walk(documents[ref['doc']], 'document')
    walk(normalized(value), shape)
    return result


def historical_subjects(instance, records, people):
    """Recognize dated participants for diagnostic wording, without opening the paper."""
    from datetime import date
    from familiar.rules.cascade import Registry
    from familiar.rules.roles import method_root
    from familiar.tree.life import recorded
    from .gate import shared

    horizon = shared(instance, 'paper-family-horizon', lambda: Registry(
        method_root() / 'rules', instance).resolve_setting('privacy.family_years').value)
    today = date.today()
    cutoff = today.year - horizon, today.month, today.day

    def older(when):
        when = str(when)
        if re.fullmatch(r'[0-9]{4}', when):
            return int(when) < cutoff[0]
        try:
            dated = date.fromisoformat(when)
        except ValueError:
            return False
        return (dated.year, dated.month, dated.day) < cutoff

    subjects = set()
    for record in records:
        if (record.get('kind') not in {'archive-record', 'home-paper'} or not recorded(record)
                or record.get('record_role') in {'analysis', 'catalogue', RESEARCH_TRACE}):
            continue
        events = record.get('events', [])
        when = record.get('date')
        # Older records with a single dated event store the act's date there.
        if not when and len(events) == 1 and recorded(events[0]):
            when = events[0].get('date')
        if older(when):
            subjects.update(explicit_subjects(record))
        else:
            for event in events:
                if recorded(event) and older(event.get('date')):
                    subjects.update(explicit_subjects(event))
    return {people.get(pid, {'id': pid})['id'] for pid in subjects}


def fileless_memory(source):
    return source.get('kind') in {'memory', 'family-memory'} and not any(
        source.get(k) for k in ('record', 'asset', 'assetIn', 'local', 'url', 'image', 'capture', 'full'))


def complete_subjects(record):
    """Only the corpus record can attest that its list covers the whole document."""
    rows = record.get('subjects') or []
    return (record.get('subjects_complete') is True and bool(rows)
            and all(s if isinstance(s, str) else isinstance(s, dict) and s.get('person') for s in rows))


GROUP_RECORD = re.compile(r'\b(?:census|household|family[- ]annex|перепис\w*|семейн\w+ приложен\w*|'
                          r'spis ludności|folkräkning)\b', re.I)


def unreviewed_group(record):
    """A group sheet may name children or unnamed-in-the-tree relatives."""
    if record.get('excerpt') or complete_subjects(record):
        return False
    labels = [record.get(k, '') for k in ('id', 'kind', 'title', 'type')]
    labels.extend(event.get('type', '') for event in record.get('events', []))
    return (any(GROUP_RECORD.search(str(label)) for label in labels)
            or any(not relative.get('id') for relative in record.get('relatives', [])))


def own_papers(person):
    """Sources of the person's own names and events: a paper that records them is about this person."""
    return {sid for key in ('names', 'events') for row in person.get(key) or [] if isinstance(row, dict)
            for field in ('provenance', 'sources') for sid in row.get(field) or [] if isinstance(sid, str)}


def infers(fact):
    """A told conclusion, not the person's own name or event read from the paper."""
    return not any(fact.get(k) for k in ('eventType', 'event_correction', 'card_details', 'record'))         and fact.get('label') not in ('names', 'events', 'document')


def check(instance, graph, records, fail):
    """Advice only: a paper is off a dead relative's card only because a living person's fact infers from it."""
    from familiar.checks.engine import life_status, load
    from familiar.tree.life import _assess
    people = graph['people']
    inferring, owners, own = {}, {}, {}
    for pid, person in people.items():
        papers = own_papers(person)
        for fact in person.get('facts', []):
            for sid in fact.get('sources') or []:
                owners.setdefault(sid, set()).add(pid)
                (inferring if infers(fact) and sid not in papers else own).setdefault(sid, set()).add(pid)
    def waiting(sid, dead):
        source = graph['sources'].get(sid, {})
        record = records.get(source.get('record', sid))
        living = inferring[sid] - dead
        return (record and living and owners[sid] & dead and not (own.get(sid, set()) - dead)
                and not protected_record(record) and not {p for p in explicit_subjects(record) if p in people} - dead
                and (not complete_subjects(record) or any(names(written(source, record), people[p]) for p in living)))
    privacy = load(instance.path('privacy'), {})
    gone = lambda view: {pid for pid, p in view.items() if life_status(p, privacy) == 'dead'}
    dead = gone(people)
    if not any(waiting(sid, dead) for sid in inferring):
        return
    # Reuse the recorded evidence for the family's display horizon.
    seen = _assess(instance, graph | {'people': {pid: dict(p) for pid, p in people.items()}}, family_display=True)['people']
    dead = gone(seen)
    for sid in sorted(inferring):
        if waiting(sid, dead):
            name = lambda ids: ', '.join(sorted(people[p].get('name') or p for p in ids))
            source = graph['sources'].get(sid, {})
            theirs, kept = sorted(owners[sid] & dead), inferring[sid] - dead
            named = [p for p in kept if names(written(source, records[source.get('record', sid)]), people[p])]
            fail(instance.path('contributions'), f"{source.get('title') or records[source.get('record', sid)].get('title') or sid}: "
                 f"not shown on the card of {name(theirs)} only because a fact on the card of {name(kept)} "
                 '(living) cites it. ' + (f"Its own words name {name(named)}: if that is our note, move it to collector_note"
                                          if named else f'If the paper is about the dead alone, review all participants in the '
                                          f'corpus record and write "subjects": {json.dumps(theirs)}, "subjects_complete": true'))


def written(source, record):
    """The paper's own words: its title, reading and literal fields, never a researcher's note beside them."""
    from familiar.checks.engine import strings
    from familiar.research.act_names import participants
    record = record or {}

    def literal(value):
        if isinstance(value, dict):
            for key, child in value.items():
                yield key
                yield from literal(child)
        elif isinstance(value, list):
            for child in value:
                yield from literal(child)
        elif isinstance(value, str):
            yield value

    subject_names = [s.get('written') for s in record.get('subjects', []) if isinstance(s, dict)]
    act_names = [row.get('written') for row in participants(record)]
    return ' '.join([*strings([source.get('title'), *subject_names,
                               *act_names, *(record.get(k) for k in ('title', 'reading', 'events', 'relatives'))]),
                     *literal(record.get('fields'))]).casefold()


def names(text, person):
    """Whether these words name the person: a given name and a surname of one of their written names, by their roots."""
    rows = [f"{n.get('given') or ''} {n.get('surname') or ''}".split() for n in person.get('names') or [] if n]
    return any(all(re.search(r'\b' + re.escape(word.casefold()[:max(3, len(word) - 2)]), text) for word in (row[0], row[-1]))
               for row in [*rows, str(person.get('name') or '').split()] if len(row) > 1)


def _same_letters(word):
    """Words that re.IGNORECASE takes for one word come out equal."""
    return word.replace('İ', 'i').casefold().replace('ı', 'i')


class NamesInText:
    """protected_names for one question, "is anyone named here": only names whose first word occurs are tried."""

    def __init__(self, patterns, *, named=()):
        # A guessed case ending can also spell an entirely different given name.
        # An exact, independently shown name wins only against an inflection guess.
        self.named = {_same_letters(name) for name in named}
        self.words, self.stems, self.compiled = {}, {}, {}
        for pattern, first, inflected in patterns:
            (self.stems if inflected else self.words).setdefault(_same_letters(first), []).append(pattern)

    def __call__(self, text):
        tried = set()
        for word in {_same_letters(word) for word in re.findall(r'[^\W\d_]+', text)}:
            if word in self.words:
                tried.add(('words', word))
            tried.update(('stems', word[:-n]) for n in range(1, 5) if word[:-n] in self.stems)
        for key in tried:
            for hit in self.pattern(*key).finditer(text):
                if key[0] == 'words' or not self.named or _same_letters(hit[0]) not in self.named:
                    return True
        return False

    def pattern(self, table, first):
        if (table, first) not in self.compiled:
            self.compiled[table, first] = _any_name(getattr(self, table)[first])
        return self.compiled[table, first]


def _any_name(patterns):
    return re.compile(r'(?<!\w)(?:' + '|'.join(sorted(patterns)) + r')(?!\w)' if patterns else r'(?!)', re.I)


def names_in_text(instance):
    from .gate import shared
    return shared(instance, 'public-protected-names', lambda: NamesInText(_protected_patterns(instance, include_short=True)))


def protected_names(instance, *, include_short=False, people=None):
    """Match names of people still protected, including alternate written forms and name order."""
    return _any_name({pattern for pattern, _, _ in _protected_patterns(instance, include_short=include_short, people=people)})


def _protected_patterns(instance, *, include_short=False, people=None):
    """Each pattern with its first word and whether that word may carry an ending."""
    from familiar.checks.engine import _known_people, life_status
    living, historical = set(), set()
    for person in (_known_people(instance) if people is None else people).values():
        forms = historical if life_status(person, {}) == 'dead' else living
        shown = person.get('namePresentation') or {}
        values = [person.get('name'), shown.get('full'), *(shown.get('byLanguage') or {}).values()]
        for row in person.get('names') or []:
            given, patronymic, surname = row.get('given'), row.get('patronymic'), row.get('surname')
            values.append(row.get('display'))
            if given and surname:
                values.extend((f'{given} {surname}', f'{surname} {given}',
                               ' '.join(filter(None, (surname, given, patronymic)))))
            if include_short and given and patronymic:
                values.extend((f'{given} {patronymic}', f'{patronymic} {given}'))
        for value in values:
            if not isinstance(value, str) or not value.strip():
                continue
            bits = tuple(re.findall(r'[^\W\d_]+', value.casefold()))
            if len(bits) >= 2:
                forms.add(bits)
                if len(bits) > 2:
                    forms.add((bits[0], bits[-1]))
                    if include_short:
                        forms.add(bits[:2])
    patterns, historical_stems = set(), {tuple(w[:-2] for w in bits) for bits in historical}
    for bits in living - historical:
        patterns.add((r'[\W_]+'.join(map(re.escape, bits)), bits[0], False))
        stems = tuple(w[:-2] for w in bits)
        if stems not in historical_stems and all(re.fullmatch(r'[а-яё]{4,}', w) for w in bits):
            patterns.add((r'[\W_]+'.join(re.escape(w) + r'[а-яё]{1,4}' for w in stems), stems[0], True))
    return patterns


def attributed_tree(instance, graph, withdrawals):
    """The outside attribution of the tree alone, kept once per fixed set of inputs; each caller gets its own copy.

    `graph` produces the tree without feeds. attribute_documents continues from here with the feeds of one reading.
    """
    from .gate import shared

    def produce():
        tree, state = graph(), ({}, {}, [], set(), {}, {})
        attribute_documents(instance, tree, withdrawals=withdrawals, state=state, tree_only=True)
        return pickle.dumps((tree, state), pickle.HIGHEST_PROTOCOL)
    return pickle.loads(shared(instance, ('attributed-tree', bool(withdrawals)), produce))


def attribute_documents(instance, graph, *, family_display=False, withdrawals=None, state=None, tree_only=False):
    """Add contextual subjects to every shared document route, without changing inputs.

    Resource identities join only structured references, never titles or prose.
    A shared scan inherits all its uses, including protected gallery owners.
    Literal excerpts remain separate from the full record's identity.
    """
    from familiar.checks.engine import _known_people, life_status, load, record_paths
    from functools import cache
    from .gate import shared
    known, privacy = _known_people(instance, family_display=family_display), load(instance.path('privacy'), {})
    paths = record_paths(instance)
    parents, subjects, uses, protected, portraits, stated = state or ({}, {}, [], set(), {}, {})
    mentioned = None if family_display else names_in_text(instance)

    @cache
    def dead(pid):
        return life_status(known.get(pid, {'id': pid}), privacy) == 'dead'

    def blocked_record(rid, record):
        if protected_record(record):
            return True
        if record.get('excerpt'):
            return False
        from familiar.research.act_names import participants
        return shared(instance, ('public-paper-safety', rid), lambda: unreviewed_group(record) or any(
            isinstance(pid := row.get('person'), str) and pid in known and not dead(pid)
            for row in participants(record)) or mentioned(written({}, record)))

    def root(key):
        parents.setdefault(key, key)
        if parents[key] != key:
            parents[key] = root(parents[key])
        return parents[key]

    def bind(keys, people):
        if not keys:
            return None
        first = root(keys[0])
        for key in keys[1:]:
            other = root(key)
            if other != first:
                parents[other] = first
                subjects.setdefault(first, set()).update(subjects.pop(other, set()))
        subjects.setdefault(first, set()).update(people)
        return first

    def document(node, shape, context=(), sid=None, *, chapter=False):
        from .gallery import photograph
        from .restorations import period_pair, restorations

        keys = [('source', sid)] if sid else []
        if sid and node.get('paper'):
            keys.append(('source', node['paper']))  # repeats of one sheet share its disclosure
        if node.get('record') and 'excerpt' not in node:
            keys.append(('record', node['record']))
        keys += [('source', node[k]) for k in ('sid', 'sourceSid') if node.get(k)]
        keys += [('asset', node[k]) for k in ('asset', 'full', 'originalAsset') if isinstance(node.get(k), str) and node[k]]
        keys += [('asset', part['asset']) for part in node.get('parts', node.get('snippets', [])) if part.get('asset')]
        for child in ('orig', 'ours'):
            value = node.get(child)
            if isinstance(value, str):
                keys.append(('asset', value))
            elif isinstance(value, dict) and value.get('asset'):
                keys.append(('asset', value['asset']))
        value = dict(node, kind='archive-record') if shape == 'source' and node.get('record') in paths else node
        resolved = closure(instance, value, shape=shape, people=known)
        if any(record.get('record_role') == RESEARCH_TRACE for record in resolved.records.values()):
            node['_research_trace'] = True
        if 'excerpt' not in node and (record := resolved.records.get(node.get('record'))):
            from familiar.reader.scans import selected_capture
            _, capture = shared(instance, ('attribution-capture', node['record']),
                                lambda: selected_capture(instance, record))
            if capture:
                keys.append(('capture', capture))
        if withdrawals and node.get('local') and (
                withdrawals.erased_sizes or withdrawals.linked(sid) or withdrawals.linked(node.get('record'))):
            from familiar.reader.scans import CaptureReference, capture_path

            def held():
                path = capture_path(instance, CaptureReference(node['local']))
                return path if path and path.is_file() else None
            if capture := shared(instance, ('attribution-local', node['local']), held):
                keys.append(('capture', capture))
        if shape in {'document', 'image'} and node.get('subjects') and not node.get('_document_attributed') and node.get('record') in resolved.records:
            actual = closure(instance, {'record': node['record'], **({'excerpt': node['excerpt']} if 'excerpt' in node else {})}, shape=shape, people=known).people
            declared = {known[p].get('id', p) for p in node['subjects']}
            if actual and declared != actual:
                raise ValueError('TRUST-06: declared subjects disagree with corpus record: ' + node['record'])
        if shape == 'source' and sid and 'excerpt' not in node and complete_subjects(resolved.records.get(node.get('record'), {})):
            stated[sid] = written(node, resolved.records[node['record']])
        if shape == 'source' and sid:
            # Whom the paper itself names. Subjects below also gather every chapter and citation context
            # for disclosure; a reader that shows "whose paper" must not read that wider circle as names.
            node['named'] = sorted(resolved.people)
        # The checked period frame already identifies who is pictured independently of the story.
        use_context = not chapter or not (node.get('subjects') or shape == 'image' and period_pair(node)
                                          or family_display and resolved.records and resolved.people)
        people = resolved.people | (set(context) if use_context else set())
        family_only = False
        if not family_display and shape == 'image':
            for restored in restorations(node):
                original = restored.get('orig') or node
                keys.extend(('asset', version['asset']) for version in restored['versions'])
                photo = photograph(instance, original.get('asset')) or {}
                family_only |= bool(original.get('subject_living') or original.get('subject_child')
                                    or restored.get('subject_living') or restored.get('subject_child')
                                    or photo.get('unnamed_faces'))
        key = bind(keys, people)
        if not family_display and (family_only or node.get('family_only') or node.get('kind') == 'studio-cut'
                or any(blocked_record(rid, data) for rid, data in resolved.records.items())):
            node['_document_private'] = True
            if key is not None:
                protected.add(key)
        frame = node.get('ours') or node
        pair = shape == 'image' and frame.get('kind') == 'photo-restoration'
        framed = (pair or shape == 'image' and period_pair(node)
                  or shape == 'document' and node.get('kind') in {'family-photograph', 'period-picture'})
        depicted = set(frame.get('subjects', resolved.people)) if pair else resolved.people
        uses.append((node, key, depicted if framed else people, framed))

    sources = graph.get('sources', {})
    manifest = shared(instance, 'attribution-manifest', lambda: load(instance.path('media') / 'manifest.json', {}))
    attached = {row['source_id'] for row in manifest.get('assets', []) if row.get('source_id') and row.get('export')}
    attached.update(image[key] for person in graph.get('people', {}).values() for field in ('media', 'illustrations')
                    for image in person.get(field, []) if image.get('asset') for key in ('sid', 'sourceSid') if image.get(key))
    tellings = {sid for sid, source in sources.items()
                if family_display and fileless_memory(source) and sid not in paths and sid not in attached}

    def cite(sid, people, *, inference=False):
        if sid in tellings:
            return
        alias = sources.get(sid, {}).get('record', sid)
        if inference and sid not in stated and alias in paths:
            record = shared(instance, ('attribution-record', alias), lambda: load(paths[alias], {}))
            if complete_subjects(record):
                stated[sid] = written(sources.get(sid, {}), record)
        if inference and sid in stated:
            people = {p for p in people if dead(p) or names(stated[sid], known.get(p, {}))}
        if sources.get(sid, {}).get('excerpt'):
            bind([('source', sid)], people)
        else:
            bind([('source', sid)] + ([('record', alias)] if alias in paths else []), people)

    def fact(row, context, own=()):
        people = set(context) | set(row.get('_people', row.get('people', [])))
        if row.get('record'):
            document(row, 'fact', people)
        for sid in row.get('sources', []):
            cite(sid, people, inference=sid not in own and infers(row))

    def portraits_for(image, people):
        candidates = [(pid, portrait) for pid, portrait in portraits.get(image.get('asset'), [])
                      if image.get('record') in (None, portrait.get('record'))
                      and set(image.get('subjects', [])) <= set(portrait['ours']['subjects'])]
        named = [portrait for pid, portrait in candidates if pid in people]
        eligible = named or [portrait for _, portrait in candidates]
        return list({portrait['ours']['asset']: portrait for portrait in eligible}.values())

    def pictured(image, people):
        if (not image.get('ours') and image.get('photo') is not False
                and image.get('kind') in {None, 'family-photograph', 'period-picture'}
                and not (image.get('generated') or image.get('reconstruction'))
                and (eligible := portraits_for(image, people))):
            first, *others = copy.deepcopy(eligible)
            first = first | image | {'subjects': first['ours']['subjects']}
            if others:
                first['portraits'] = others
            return first
        return image

    def attributed_image(image, people, *, chapter=False):
        photo_pair(instance, image)
        if (image.get('record') or image.get('_image_records') or image.get('family_only')
                or image.get('kind') in {'document-scan', 'photo-restoration'}
                or image.get('photo') is False or (image.get('ours') or {}).get('kind') == 'photo-restoration'):
            document(image, 'image', people, chapter=chapter)

    def cited_papers(refs):
        for ref in (refs & paths.keys()) - sources.keys():
            document({'record': ref}, 'source')

    def story(node, context=()):
        people = node.get('_people', node.get('people', context))
        for row in node.get('records', []):
            if (row.get('kind') is None and not any(row.get(k) for k in ('read', 'parts', 'full', 'excerpt'))
                    and (eligible := portraits_for(row, people))):
                row['kind'] = eligible[0]['kind']
            document(row, 'document', people, chapter=True)
        if isinstance(poster := node.get('poster'), dict):
            document(poster, 'image')
            if sign := poster.get('sign'):
                document(sign, 'image')
        if isinstance(image := node.get('picture'), dict):
            node['picture'] = image = pictured(image, people)
            attributed_image(image, people, chapter=True)
        if 'figures' in node:
            node['figures'] = [pictured(image, people) for image in node['figures']]
            for image in node['figures']:
                attributed_image(image, people, chapter=True)
        for image in node.get('keepsakes', []):
            document(image, 'image', image['owners'], chapter=True)
            if sign := image.get('sign'):
                document(sign, 'image')
        for beat in node.get('flow', []):
            for stop in beat.get('timeline', []):
                if isinstance(image := stop.get('picture'), dict):
                    attributed_image(image, people, chapter=True)
            if assembly := beat.get('do', {}).get('assembly'):
                from familiar.feeds.assembly import images

                for image in images(assembly):
                    attributed_image(image, people, chapter=True)
        for row in node.get('facts', []):
            fact(row, people)
        if not family_display:
            from .narrative import text_sources
            from familiar.reader.experiences import game_sources
            refs = {*text_sources(node), *text_sources(node.get('kids', {}))}
            refs.update(ref for blocks in node.get('_prose', {}).values() for block in blocks
                        for passage in (block, block.get('otherwise', {})) for ref in text_sources(passage))
            for placement in [node, *(beat.get('do', {}) for beat in node.get('flow', []))]:
                if game := placement.get('game') or placement.get('assembly'):
                    refs.update(game_sources(game))
            cited_papers(refs)
        for child in node.get('extras', []):
            story(child, people)
        for child in node.get('chapters', []):
            story(child, people)

    def tree():
        for sid, source in sources.items():
            if not source.get('record') and sid in paths:
                source['record'] = sid
            if sid not in tellings:
                document(source, 'source', sid=sid)
        for row in manifest.get('assets', []):
            if row.get('source_id') and row.get('export'):
                sid = row['source_id']
                bind([('source', sid), ('asset', '/' + row['export'].lstrip('/'))]
                     + ([('record', sid)] if sid in paths else []), ())
        for pid, person in graph.get('people', {}).items():
            if portrait := person.get('portrait'):
                if (portrait.get('kind') not in {'family-photograph', 'period-picture'}
                        or (portrait.get('ours') or {}).get('kind') != 'photo-restoration'):
                    raise ValueError('TRUST-08: a card portrait needs a photograph paired with a restoration')
                if portrait['kind'] == 'period-picture' and not str(portrait.get('credit') or '').strip():
                    raise ValueError('TRUST-08: a published portrait needs its credit')
                photo_pair(instance, portrait)
                if pid not in portrait['ours']['subjects']:
                    raise ValueError('TRUST-08: a card portrait must picture the person on the card')
                portraits.setdefault(portrait['asset'], []).append((pid, portrait))
                document(portrait, 'image', [pid])
        for pid, person in graph.get('people', {}).items():
            for collection in ('media', 'illustrations'):
                if collection in person:
                    person[collection] = [pictured(image, [pid]) for image in person[collection]]
                    for image in person[collection]:
                        attributed_image(image, [pid])
            own = own_papers(person)
            if not dead(pid):
                for sid in own:
                    cite(sid, {pid})
                for row in person.get('notes', []):
                    for sid in [*(row.get('sources') or []), *(row.get('provenance') or [])]:
                        cite(sid, {pid})
            for row in person.get('facts', []):
                fact(row, [pid], own)
            # A retired fact stays on record, but its papers are no longer papers about this person:
            # a namesake's sheet must not sit among the documents of the card it was once tried on.
            for row in person.get('retiredFacts', []):
                fact(row, [])
        from familiar.tree.life import attributed_link, relation_people
        for relation in [*graph.get('edges', []), *graph.get('associations', []), *graph.get('families', [])]:
            if not attributed_link(relation):
                continue
            members = {p for p in relation_people(relation) if not dead(p)}
            if not members:
                continue  # A citation can protect a sheet, but cannot establish all its subjects.
            for sid in [*relation.get('sources', []), *relation.get('provenance', [])]:
                cite(sid, members, inference=relation.get('derived') is True or relation.get('status') in {'hypothesis', 'possible', 'probable'})
            for event in relation.get('events', []):
                for sid in [*event.get('sources', []), *event.get('provenance', [])]:
                    cite(sid, members)

    if state is None or tree_only:
        tree()
    if tree_only:
        return None
    for feed in graph.get('feeds', []):
        story(feed)
    if not family_display and (atlas := graph.get('worldMap')):
        from .narrative import text_sources

        rows = [*atlas['people'].values(), *atlas['places'], *atlas['homes'], *atlas['paths']]
        cited_papers({ref for row in rows for node in (row, row.get('story', {})) for ref in text_sources(node)})
    private = {root(key) for key in protected}
    for node, key, people, framed in uses:
        # A shared sheet governs disclosure without adding faces to any of its cuts.
        if key is not None:
            group = root(key)
            if not framed:
                people |= subjects[group]
            if group in private:
                node['_document_private'] = True
        node['subjects'] = sorted(people)
        node['_document_attributed'] = True
    from .restorations import restorations
    if any(restorations(graph)):
        closure(instance, graph, shape='graph', people=known)
    if not family_display:
        private.update(group for group, people in subjects.items() if any(not dead(p) for p in people))
    if withdrawals:
        from .writer import input_digest

        withdrawals.recognize_erased(parents)
        withdrawals.add_links(parents, root)
        withdrawals.digests.update(input_digest(path) for kind, path in withdrawals.refs if kind == 'capture')
        withdrawals.add_media(manifest)
        withdrawals.add_links(parents, root)
    return {key for key in parents if root(key) in private}
