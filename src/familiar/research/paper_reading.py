"""Compare literal claims for one person, with the provenance of each value."""

import re
import unicodedata
from pathlib import Path

from familiar.checks.engine import _known_people
from familiar.instance.gate import boundary
from familiar.instance.subjects import explicit_subjects

from .coverage_evidence import analytical, place_scope
from .packet import _collect


FACTS = {
    'name': ('name', 'full name', 'name as written', 'full_name', 'name_as_written', 'имя', 'фио', 'ф.и.о.'),
    'age': ('age', 'age at last birthday', 'возраст', 'лет'),
    'birth_year': ('birth_year', 'birth year', 'estimated birth year', 'год рождения'),
    'birth_date': ('birth_date', 'date of birth', 'birth date', 'дата рождения'),
    'birthplace': ('birthplace', 'birth_place', 'birth place', 'place of birth', 'место рождения'),
    'residence': ('residence', 'address', 'place of residence', 'место жительства', 'адрес'),
    'arrival_year': ('arrival_year', 'arrival year', 'year of arrival', 'year of immigration',
                     'immigration year', 'год прибытия', 'год въезда', 'год иммиграции'),
    'spouse': ('spouse', 'wife', 'husband', 'супруг', 'супруга', 'жена', 'муж'),
    'marriage_date': ('marriage_date', 'date of marriage', 'marriage date', 'дата брака'),
}
LABELS = {label: key for key, labels in FACTS.items() for label in (key, *labels)}
UNDATED = {'name', 'birth_year', 'birth_date', 'birthplace', 'arrival_year'}


def primary(row):
    person = row.get('person')
    return person.get('id') if isinstance(person, dict) else person


def papers(instance, known):
    for item in _collect(instance.path('records')):
        row = item['data']
        if row.get('kind') not in {'archive-record', 'home-paper', 'index-entry'} or not row.get('id') or analytical(row):
            continue
        path = Path(item['locator'])
        subjects = {known.get(p, {}).get('id', p) for p in explicit_subjects(row)}
        if subjects:
            yield (path.relative_to(instance.root).as_posix()
                   if path.is_relative_to(instance.root) else str(path)), row, subjects


def sheet_errors(row):
    """Keep the per-person reading usable as a private source for the next pass."""
    for key in ('sheet_readings', 'observations'):
        values = row.get(key, [])
        if not isinstance(values, list):
            yield f'{key}: expected a list of readings by person'
            continue
        for item in values:
            unlinked = (isinstance(item, dict) and key == 'sheet_readings' and
                        'person' not in item and place_scope(row) and
                        isinstance(item.get('name_as_written'), str) and item['name_as_written'].strip())
            if not unlinked and (not isinstance(item, dict) or item.get('person') not in explicit_subjects(row)):
                yield f'{key}: each entry needs one declared subject as person'
                continue
            if key == 'sheet_readings':
                if not isinstance(item.get('locator'), str) or not item['locator'].strip():
                    yield f'{key}: give the sheet and line locator'
                columns = item.get('columns')
                if not isinstance(columns, dict) or not columns:
                    yield f'{key}: give every column for the subject, including blanks'
                neighbours = item.get('neighbours')
                if not isinstance(neighbours, list) or not all(
                    isinstance(n, dict) and isinstance(n.get('locator'), str) and n['locator'].strip()
                    and isinstance(n.get('reading'), (str, dict)) and n['reading'] for n in neighbours
                ):
                    yield f'{key}: give neighbouring lines with locators and literal readings, or []'
                if neighbours == [] and not (isinstance(item.get('neighbours_note'), str) and item['neighbours_note'].strip()):
                    yield f'{key}: explain the empty list of neighbouring lines'
            else:
                facts = item.get('facts')
                if not isinstance(facts, dict) or not facts or any(
                    k not in FACTS or type(v) not in (str, int) or v == '' for k, v in facts.items()
                ):
                    yield f'{key}: give the comparable facts as literal text or integers'


def read_whole(row, person, canonical):
    return row.get('kind') != 'index-entry' and not any(sheet_errors(row)) and any(
        canonical(item.get('person')) == person for item in row.get('sheet_readings', []))


def sheet_images(row):
    source = row.get('source')
    if not isinstance(source, dict):
        return set()
    images = source.get('images', [])
    entries = [source.get('image'), *(images if isinstance(images, list) else [images])]
    files = [entry.get('file') if isinstance(entry, dict) else entry for entry in entries]
    return {image for image in files if isinstance(image, str) and image.strip()}


def year(value):
    match = re.search(r'(?<!\d)([12]\d{3})(?!\d)', str(value))
    return int(match[1]) if match else None


def claims(record, person, people, canonical):
    scoped = [item['facts'] for item in record.get('observations', [])
              if isinstance(item, dict) and 'facts' in item and canonical(item.get('person')) == person]
    scoped.extend(item['columns'] for item in record.get('sheet_readings', [])
                  if isinstance(item, dict) and 'columns' in item and canonical(item.get('person')) == person)
    for subject in record.get('subjects', []):
        if isinstance(subject, dict) and canonical(subject.get('person')) == person and subject.get('written'):
            scoped.append({'name': subject['written']})
    if people == {person} or canonical(primary(record)) == person:
        scoped.extend((record, record.get('fields')))
        source = record.get('person')
        if isinstance(source, dict):
            name = ' '.join(source[key] for key in ('name', 'patronymic', 'surname')
                            if isinstance(source.get(key), str) and source[key].strip())
            birth = source.get('birth') or {}
            scoped.append({'name': name, 'birth_date': birth.get('date'),
                           'birthplace': birth.get('place_text')})
    seen = set()
    for fields in scoped:
        if not isinstance(fields, dict):
            continue
        for label, value in fields.items():
            key = LABELS.get(label.strip().casefold())
            if key and type(value) in (str, int) and str(value).strip() not in {'', '-', '—'}:
                value = str(value).strip()
                if (key, value) not in seen:
                    seen.add((key, value))
                    yield key, value


def normal(value):
    return ' '.join(unicodedata.normalize('NFC', value).casefold().split())


@boundary('research')
def fact_joins(instance, person):
    known = _known_people(instance)
    if person not in known:
        raise ValueError(f'unknown tree person: {person}')

    def canonical(pid):
        return known.get(pid, {}).get('id', pid)

    person = canonical(person)
    rows, values, movement = [], {}, {}
    for path, record, people in papers(instance, known):
        if person not in people:
            continue
        date = record.get('date') or record.get('year')
        events = record.get('events', [])
        if date is None and isinstance(events, list) and len(events) == 1 and isinstance(events[0], dict):
            date = events[0].get('date')
        facts, inferred = {}, []
        for key, value in claims(record, person, people, canonical):
            facts.setdefault(key, []).append(value)
            if key == 'birth_date' and (born := year(value)):
                inferred.append({'from': value, 'years': [born]})
            if key == 'age' and (at := year(date)):
                age = re.fullmatch(r'(\d{1,3})(?:\s+(?:years?|лет|года?|л\.?))?', value, re.I)
                if age and (years := int(age[1])) <= 130:
                    inferred.append({'from': value, 'years': [at - years - 1, at - years]})
        possible_years = [{int(v)} for v in facts.get('birth_year', []) if v.isdigit()]
        possible_years.extend(set(item['years']) for item in inferred)
        if possible_years:
            values.setdefault('birth_year', []).extend(possible_years)
        for key, variants in facts.items():
            if key == 'birth_year':
                continue
            # A different age, address or spouse at another date can be an
            # ordinary change. Keep those readings side by side regardless.
            if key in UNDATED or date is not None:
                scope = key if key in UNDATED else f'{key}@{date}'
                values.setdefault(scope, []).append({normal(v) for v in variants})
            if key not in UNDATED:
                movement.setdefault(key, set()).update(normal(v) for v in variants)
        rows.append({'record': record['id'], 'path': path, 'date': date, 'kind': record['kind'],
                     'locator': (record.get('source') or {}).get('locator'),
                     'facts': facts, 'birth_year_from': inferred})
    differences = [key for key, options in values.items() if not set.intersection(*options)]
    return {'person': person, 'records': rows, 'differences': sorted(differences),
            'dated_variation': sorted(key for key, options in movement.items() if len(options) > 1)}
