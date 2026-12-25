# START_MODULE_CONTRACT: MOD-INSTANCE-PACKS
# PURPOSE: Resolve shared pack identities independently of family storage and enforce composition boundaries.
# PRD_REF: docs/PRD.md#REGION-PACK
# INVARIANTS:
# - pack kinds and duplicate source ids fail at load time [review: engine lead]
# - a new registry question becomes an exact-id implicit gap [review: engine lead]
# - year selection keeps referenced sources of unknown coverage with an explicit label [review: engine lead]
# CHANGES_WITH:
# - pyproject.toml (bundled regions)
# - regions/CONTRACT.md (everyday-life sheets and lookup)
# :END_MODULE_CONTRACT
import json
import os
import pickle
import re
import tomllib
from functools import lru_cache
from pathlib import Path

from .model import require


def read(path):
    return pickle.loads(_parse(path.read_bytes()))


@lru_cache(maxsize=64)
def _parse(content):
    # Every new instance reads its packs; parse each distinct content once per process.
    return pickle.dumps(tomllib.loads(content.decode('utf-8')), pickle.HIGHEST_PROTOCOL)


def bundled_root():
    installed = Path(__file__).resolve().parents[1] / '_regions'
    return installed if installed.is_dir() else Path(__file__).resolve().parents[3] / 'regions'


def load_packs(instance, mapping=None):
    mapping = json.loads(os.environ.get('FAMILIAR_HOST_PACKS', '{}')) if mapping is None else mapping
    require(isinstance(mapping, dict), 'host packs must map ids to absolute paths')
    for key, value in mapping.items():
        require(isinstance(key, str) and isinstance(value, str) and Path(value).is_absolute(),
                'host pack mappings must be absolute paths')

    def load(ref, kind):
        if ref in mapping:
            path, origin = Path(mapping[ref]).resolve(), 'host'
        elif re.fullmatch(r'[A-Za-z0-9_-]+', ref) and (bundled_root() / ref).is_dir():
            path, origin = bundled_root() / ref, 'bundled'
        else:
            path, origin = instance._inside(ref), 'family'
        file = path / 'pack.toml' if path.is_dir() else path
        data = read(file)
        # Pre-passport local region layers retain their historical meaning.
        require(data.get('pack', {}).get('kind', 'region') == kind, f'wrong pack kind: {ref}')
        return {'id': ref, 'path': file, 'origin': origin, 'data': data}

    regions = [load(ref, 'region') for ref in instance.region_packs]
    languages = {tag: load(ref, 'language') for tag, ref in instance.language_packs.items()}
    seen = set()
    for pack in regions:
        file = pack['data'].get('pack', {}).get('files', {}).get('sources')
        if not file:
            continue
        path = pack_file(pack, file)
        for source in read(path).get('source', []):
            ident = source['id']
            require(ident not in seen, f'duplicate source id: {ident}')
            seen.add(ident)
    return regions, languages


def pack_file(pack, relative):
    root = pack['path'].parent.resolve()
    path = (root / relative).resolve()
    require(path.is_relative_to(root), 'pack file leaves pack root')
    return path


EVERYDAY_QUESTIONS = ('RP-22', *(f'RP-{n}' for n in range(31, 39)))


def reference_lands(packs, country=None):
    lands = {}
    for pack in packs:
        name = pack['data'].get('pack', {}).get('files', {}).get('reference')
        if name:
            for row in read(pack_file(pack, name)).get('land', []):
                if country is None or country in row['countries']:
                    lands[row['id']] = pack, row
    return lands


def reference_cards(lands, start=None, end=None, *, timeline=False):
    """Keep the original sheet and its fields together for both bank lookups."""
    for land_id, (pack, row) in sorted(lands.items()):
        seen = set()
        names = list(row['files'])
        if timeline:
            names.extend(row.get('timeline', []))
        for name in names:
            path = pack_file(pack, name)
            parts = re.split(r'^### (.+)$', path.read_text(encoding='utf-8-sig'), flags=re.MULTILINE)
            for title, body in zip(parts[1::2], parts[2::2]):
                fields = {key: value.strip() for key, value in
                          re.findall(r'^- ([a-z]+):[ \t]*(\S[^\n]*)', body, re.MULTILINE)}
                where = f'{name}: {title}'
                ident = fields.get('id', '')
                require(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', ident), f'{where}: expected a fact id')
                require(ident not in seen, f'{where}: duplicate fact id {land_id}/{ident}')
                seen.add(ident)
                years = re.fullmatch(r'([0-9]{4})(?:-([0-9]{4}))?', fields.get('years', ''))
                require(years is not None, f'{where}: expected years YYYY or YYYY-YYYY')
                first, last = int(years[1]), int(years[2] or years[1])
                require(first <= last, f'{where}: years must be in order')
                if not (timeline and ('activefrom' in fields or 'activeto' in fields)) and (
                        (end is not None and first > end) or (start is not None and last < start)):
                    continue
                required = {'fact', 'holds', 'today', 'theme', 'show', 'basis'}
                require(required <= fields.keys(), f'{where}: missing {", ".join(sorted(required - fields.keys()))}')
                yield land_id, title, body, fields, name


def everyday_life(packs, country, start, end, *, land=None, theme=None, question=None, view='full'):
    """Read Q8 cards for selected lands, whose coverage is independent of Q1–Q7."""
    require(start is None or end is None or start <= end, '--from must be on or before --to')
    lands = reference_lands(packs, country)
    if land:
        lands = {land: lands[land]} if land in lands else {}
    for land_id, title, body, fields, _ in reference_cards(lands, start, end):
        ident = f"{land_id}/{fields['id']}"
        if theme and theme.casefold() != fields['theme'].casefold():
            continue
        if question and question != 'RP-22' and question not in fields.get('questions', '').split():
            continue
        if view == 'ids':
            yield ident
        elif view == 'themes':
            yield fields['theme'].casefold()
        elif view == 'brief':
            yield f'{ident} — {fields["fact"]}\n  Today: {fields["today"]}\n  {fields["holds"]}'
        else:
            card = re.sub(r'^- id:.*$', lambda _: f'- id: {ident}', body.strip(), count=1, flags=re.MULTILINE)
            yield f'### {title}\n{card}'


def question_coverage(pack, questions=None):
    """Registry growth creates visible implicit gaps, never invalidates old packs."""
    questions = json.loads((bundled_root() / 'questions.json').read_text(encoding='utf-8')) if questions is None else questions
    name = pack['data'].get('pack', {}).get('files', {}).get('answers')
    text = pack_file(pack, name).read_text(encoding='utf-8') if name else ''
    sections = re.split(r'^## (RP-[0-9]+)\s*$', text, flags=re.MULTILINE)
    answers = {sections[i]: sections[i + 1].strip() for i in range(1, len(sections), 2)}
    declared = {}
    for gap in pack['data'].get('gap', []):
        for qid in re.findall(r'(?<![\w-])RP-[0-9]+(?![\w-])', gap['what']):
            declared[qid] = gap
    return {q['id']: ({'state': 'answered', 'text': answers[q['id']]} if q['id'] in answers else
                     {'state': 'gap', 'implicit': q['id'] not in declared,
                      **declared.get(q['id'], {'what': q['id'] + ': no answer in this pack',
                                               'next': 'Keeper: research the registered question.'})}) for q in questions}


def answer_sources(pack, text, country, year):
    """Source cards cited by an answer; unknown years are candidates, not exclusions."""
    name = pack['data'].get('pack', {}).get('files', {}).get('sources')
    if not name:
        return []
    ids = set(re.findall(r'\bsource: ([A-Za-z0-9_-]+)', text))
    result = []
    for source in read(pack_file(pack, name)).get('source', []):
        if source['id'] not in ids or country not in source.get('countries', []):
            continue
        years = source.get('years', [])
        if years and not years[0] <= year <= years[1]:
            continue
        result.append({**source, 'years_note': f'{years[0]}–{years[1]}' if years else 'годы неизвестны'})
    return result
