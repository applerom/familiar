# START_MODULE_CONTRACT: MOD-RESEARCH-DELIVERY
# PURPOSE: Save a research decision or a literal document and its captioned cut-outs through the family writer.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - document intake preserves literal reading and registers checksummed media with every named subject [review: engine lead]
# - a batch saves all its papers and the shared media manifest in one transaction [test: tests/gate/test_data_guarantees.py::test_f1_shown_reference_resolves]
# - document ID refusal names the field and the length limit [test: tests/gate/test_data_guarantees.py::test_f1_shown_reference_resolves]
# - registered cuts name their corpus record and bind any matched sheet to its exact bytes [review: engine lead]
# - an existing contribution or record is never silently replaced [review: engine lead]
# - incoming people receive private duplicate advice without affecting acceptance [review: engine lead]
# - document subjects resolve against working people, including merged research ids [review: engine lead]
# - workshop filing and restoration preserve the original input and record the actor and reason [review: engine lead]
# - a read import yields a citable record and documentary source through the same writer without adding card claims [review: engine lead]
# CHANGES_WITH:
# - MOD-TREE-REVISIONS (contribution revision fields)
# - MOD-READER-ASSETS (permanent manifest)
# :END_MODULE_CONTRACT
import copy
import hashlib
import json
import re
from uuid import uuid4

from familiar.instance.writer import encode, mutate

from .coverage_evidence import place_scope


ID_MAX_LENGTH = 64


def token(value, *, field='id'):
    if isinstance(value, str) and len(value) > ID_MAX_LENGTH:
        raise ValueError(f'{field} is {len(value)} characters long. Maximum: {ID_MAX_LENGTH} characters.')
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*', value):
        raise ValueError(f'{field} must start with an ASCII letter and use only ASCII letters, digits, hyphens or underscores.')
    return value


def contribute(instance, data):
    data = copy.deepcopy(data)
    target = instance.path('contributions') / token(data['author']) / (token(data.pop('id')) + '.json')
    candidates = mutate(instance, {target: data}, exclusive=[target])
    return {'contribution': str(target.relative_to(instance.root)), 'duplicate_candidates': candidates}


def archive_workshop_note(instance, person, label, text, author, reason):
    target, = archive_workshop_notes(instance, [{'person': person, 'label': label, 'text': text}], author, reason)
    return {'contribution': target, 'duplicate_candidates': []}


def archive_workshop_notes(instance, rows, author, reason):
    from familiar.tree.builder import _build_pre_identity
    from familiar.tree.revisions import apply_workshop_note, workshop_reason, workshop_target

    author = token(author)
    workshop_reason(reason)
    if not isinstance(rows, list) or not rows:
        raise ValueError('Workshop batch must be a nonempty array of person, label and optional exact text')
    people = _build_pre_identity(instance)['people']
    changes = {}
    for row in rows:
        person, label, text = row['person'], row['label'], row.get('text')
        card = people.get(person, {})
        matches = [f for f in card.get('facts', []) if f.get('label') == label and
                   (text is None or f.get('text') == text)]
        if len(matches) != 1:
            raise ValueError(f'{person}: select one fact on the original card by exact label and, if needed, exact text')
        note = {'person': person, 'prior': workshop_target(matches[0]), 'reason': reason}
        apply_workshop_note(note, people)  # Reject a mixed batch before copying inputs. The writer checks it again.
        target = instance.path('contributions') / author / f'workshop-{uuid4().hex}.json'
        changes[target] = {'schema': 1, 'author': author, 'workshop_note': note}
    mutate(instance, changes, exclusive=changes)
    return [str(path.relative_to(instance.root)) for path in changes]


def restore_workshop_note(instance, file, author, reason):
    from familiar.tree.revisions import workshop_reason

    author = token(author)
    workshop_reason(reason)
    target = (instance.root / file).resolve()
    directory = instance.path('contributions')
    if (target.parent.parent != directory or target.suffix != '.json'):
        raise ValueError('Give the contribution path returned by research workshop-note')
    before = target.read_bytes()
    pack = json.loads(before)
    row = pack.get('workshop_note')
    if not isinstance(row, dict) or 'restored' in row:
        raise ValueError('Select an archived workshop note')
    row['restored'] = {'author': author, 'reason': reason}
    mutate(instance, {target: pack}, expect={target: before})
    return {'contribution': str(target.relative_to(instance.root)), 'restored': True}


def record_from_source(instance, sid, rid, author, subjects, locator, reading, language, *, acts=()):
    from familiar.checks.engine import record_path
    from familiar.instance.paper_withdrawals import Withdrawals
    from familiar.tree.builder import _build_pre_identity, read_json

    rid, author = token(rid, field='--id'), token(author, field='--author')
    if not locator.strip() or not reading.strip():
        raise ValueError('Enter the original act locator and its literal reading')
    sources = _build_pre_identity(instance)['sources']
    if sid not in sources or sources[sid].get('kind') != 'import':
        raise ValueError('Select an existing imported source for an original act already read')
    if rid in sources:
        raise ValueError('Documentary source ID is already in use: ' + rid)
    source = sources[sid]
    if not source.get('title') or not any(source.get(k) for k in ('url', 'local', 'image', 'holder')):
        raise ValueError('Imported source needs a title and an address for the original')
    origin = {key: source[key] for key in ('holder', 'url', 'image') if source.get(key)}
    if source.get('local'):
        origin['file'] = source['local']
    record = {'id': rid, 'kind': 'archive-record', 'title': source['title'],
              'source': dict(origin, locator=locator, imported_source=sid),
              'language': language, 'fields': {}, 'reading': reading, 'read': {'by': author}}
    if acts != ():
        record['acts'] = acts

    def verify_import():
        if _build_pre_identity(instance)['sources'].get(sid) != source:
            raise ValueError('Imported source changed; inspect it again')
        withdrawals = Withdrawals(instance)
        if withdrawals.linked(sid) or withdrawals.linked(source.get('record')):
            raise ValueError('This source was withdrawn from the family')
        previous = read_json(record_path(instance, source.get('record')), {})
        if previous.get('kind') == 'index-entry':
            raise ValueError('Use the source for the read original; this import points to an index entry')

    return document(instance, {'record': record, 'subjects': subjects}, None, author,
                    import_sid=sid, verify_inputs=verify_import)


def document(instance, data, input_path, author, *, import_sid=None, verify_inputs=None):
    from familiar.instance.gate import file_bytes
    from familiar.instance.paper_withdrawals import Withdrawals
    from familiar.instance.research_forms import numeric_errors
    from familiar.instance.validation import InvalidChanges, known_people
    from .act_names import require_acts

    author = token(author, field='--author')
    batch = isinstance(data, list)
    if batch and not data:
        raise ValueError('Document batch must be a nonempty array of forms')
    entries, records = [], {}
    for index, form in enumerate(data if batch else [data], 1):
        label = f'document {index}'
        try:
            if isinstance(form, dict) and 'record' not in form and {'id', 'kind', 'title'} <= form.keys():
                form = {'record': {k: v for k, v in form.items() if k != 'subjects'}, 'subjects': form.get('subjects') or []}
            if not isinstance(form, dict) or not isinstance(form.get('record'), dict):
                raise ValueError('record: expected {"record": {...}, "subjects": []}; see research form document')
            record = copy.deepcopy(form['record'])
            rid = token(record.get('id'), field='record.id')
            label += f' ({rid})'
            require_acts(record)
            path = instance.path('records') / (rid + '.json')
            if path in records:
                raise ValueError('record.id is repeated in this batch')
            if path.exists():
                _check_erasure(instance, record, Withdrawals(instance))
                raise ValueError('record.id: refusing to replace existing family data')
            subjects = form.get('subjects', [])
            if not isinstance(subjects, list):
                raise ValueError('Document subjects must be an array of working person IDs')
            scope = place_scope(record)
            if ('place_scope' in record or not subjects) and scope is None:
                raise ValueError('Give record.place_scope with place and surname for a record without tree subjects')
            snippets = form.get('snippets', [])
            if not isinstance(snippets, list):
                raise ValueError('snippets: expected an array of cut-outs')
            try:
                records[path] = encode(record)
            except ValueError as exc:
                raise ValueError('record: ' + ('; '.join(numeric_errors(record)) or str(exc))) from exc
            entries.append((label, path, record, subjects, scope, snippets))
        except (ValueError, KeyError, TypeError, OSError) as exc:
            if not batch:
                raise
            raise ValueError(f'{label}: {exc}') from exc

    results = []
    manifest_path = instance.path('media') / 'manifest.json'

    def prepare():
        withdrawals, people = Withdrawals(instance), known_people(instance)
        manifest = None
        changes, exclusive = {}, []
        for label, path, record, subjects, scope, snippets in entries:
            try:
                _check_erasure(instance, record, withdrawals)
                if subjects and snippets and manifest is None:
                    try:
                        manifest = (json.loads(file_bytes(manifest_path)) if manifest_path.is_file()
                                    else {'schema_version': 1, 'assets': []})
                        if not isinstance(manifest['assets'], list) or not all(
                                isinstance(asset, dict) for asset in manifest['assets']):
                            raise ValueError('assets: expected an array of objects')
                    except (ValueError, KeyError, TypeError, OSError) as exc:
                        raise ValueError(f'media/manifest.json: {exc}') from exc
                result, additions, new_paths = _prepare_document(
                    instance, path, record, subjects, scope, snippets, input_path, author,
                    people, manifest, withdrawals, import_sid)
                changes.update(additions)
                exclusive.extend(new_paths)
                results.append(result)
            except (ValueError, KeyError, TypeError, OSError) as exc:
                if not batch:
                    raise
                raise ValueError(f'{label}: {exc}') from exc
        if manifest is not None:
            changes[manifest_path] = manifest
        return changes, exclusive

    try:
        mutate(instance, records, exclusive=records, prepare=prepare, verify_inputs=verify_inputs)
    except InvalidChanges as exc:
        if not batch:
            raise
        raise ValueError(exc.details) from exc
    return results if batch else results[0]


def _check_erasure(instance, record, withdrawals):
    rid = record['id']
    if (removed := withdrawals.linked(rid)) and removed.get('erased'):
        raise ValueError('record.id: This paper has been erased from the family')
    if withdrawals.digests:
        from familiar.reader.assets import sha256
        from familiar.reader.scans import candidates, capture_path
        for ref in candidates(record, all_references=True):
            file = capture_path(instance, ref)
            if (file and file.is_file() and file.stat().st_size in withdrawals.erased_sizes
                    and sha256(file) in withdrawals.digests):
                raise ValueError('record.source: This paper has been erased from the family')


def _prepare_document(instance, record_path, record, subjects, scope, snippets, input_path,
                      author, people, manifest, withdrawals, import_sid):
    rid = record['id']
    target = instance.path('contributions') / author / (rid + '.json')
    if subjects:
        if any(not isinstance(p, str) or p not in people for p in subjects):
            raise ValueError('Document subjects must name working people; inspect ids with tree build --view working or tree person')
        subjects = list(dict.fromkeys(people[p]['id'] for p in subjects))
    record['subjects'] = list(record.get('subjects', [])) + list(subjects)
    # Keep the new reading attributed to the same working id used on intake.
    for field in ('sheet_readings', 'observations'):
        for item in record.get(field, []) if isinstance(record.get(field), list) else []:
            if subjects and isinstance(item, dict) and isinstance(item.get('person'), str) and item['person'] in people:
                item['person'] = people[item['person']]['id']
    if 'sheet_readings' in record or 'observations' in record:
        from .paper_reading import sheet_errors
        if errors := list(sheet_errors(record)):
            raise ValueError('\n'.join(errors))
    if scope:
        record['place_scope'] = scope
    if not subjects:
        from familiar.instance.subjects import explicit_subjects
        if explicit_subjects(record):
            raise ValueError('List the record’s tree subjects in the form’s subjects array')
        if not record.get('read'):
            record['read'] = {'by': author}
    source = {'kind': record['kind'], 'record': rid, 'title': record['title'], 'subjects': subjects}
    if import_sid is not None:
        source['paper'] = import_sid  # The copy inherits the existing source's disclosure and withdrawal.
    package = {'schema': 1, 'author': author, 'sources': {rid: source}, 'media': {}, 'facts': {}}
    changes = {record_path: record}
    from familiar.reader.crop_match import CropMatcher
    matcher = CropMatcher(instance) if snippets else None
    exclusive = []
    for index, snippet in enumerate(snippets, 1):
        if not isinstance(snippet, dict) or not snippet.get('caption') or not snippet.get('read'):
            raise ValueError(f'snippets[{index}]: caption and literal read are required')
        path, raw, digest = _read_cut(input_path, snippet.get('file'), index, withdrawals)
        name = f'documents/{rid}/{index}{path.suffix.lower()}'
        asset_id = f'{rid}-{index}'
        if subjects and any(r.get('id') == asset_id or r.get('export') == name for r in manifest['assets']):
            raise ValueError(f'snippets[{index}].file: Document media already registered: {asset_id}')
        media_path = instance.path('media') / name if subjects else instance.path('records') / 'crops' / rid / (str(index) + path.suffix.lower())
        if media_path.exists():
            raise ValueError(f'snippets[{index}].file: Document media already exists: {name}')
        placement, _ = matcher.locate(record, raw)
        changes[media_path] = raw
        exclusive.append(media_path)
        if not subjects:
            record.setdefault('crops', []).append({'image': media_path.relative_to(instance.root).as_posix(),
                'caption': snippet['caption'], 'reading': snippet['read'], 'sha256': digest,
                **({'cut_placement': placement} if placement else {})})
            continue
        manifest['assets'].append({'id': asset_id, 'file': name, 'export': name,
            'sha256': digest, 'kind': 'document-scan',
            'origin': {'record': rid}, 'subjects': subjects,
            **({'cut_placements': {rid: placement}} if placement else {})})
        for pid in subjects:
            package['media'].setdefault(pid, []).append({'sid': asset_id, 'sourceSid': rid, 'record': rid,
                'asset': '/' + name, 'title': snippet['caption'], 'caption': snippet['caption'],
                'description': snippet['read'], 'kind': 'document-scan', 'photo': False, 'subjects': subjects})
            package['facts'].setdefault(pid, []).append({'label': 'document',
                'text': snippet['read'], 'status': 'export', 'sources': [rid]})
    if not record.get('reading') and not record.get('fields'):
        record['reading'] = '\n\n'.join(s['read'] for s in snippets)
    if import_sid is None and not package['facts']:
        for pid in subjects:
            package['facts'][pid] = [{'label': 'document', 'text': record.get('reading') or
                '\n'.join(f'{key}: {value}' for key, value in record['fields'].items()),
                'status': 'export', 'sources': [rid]}]
    if subjects:
        if target.exists():
            raise ValueError('record.id: refusing to replace existing family data (contribution exists)')
        changes[target] = package
        exclusive.append(target)
    return ({'record': str(record_path.relative_to(instance.root)),
             'contribution': str(target.relative_to(instance.root)) if subjects else None, 'subjects': subjects},
            changes, exclusive)


def _read_cut(input_path, name, index, withdrawals):
    from familiar.reader.assets import publication_bytes

    try:
        if input_path is None or not isinstance(name, str) or not name:
            raise ValueError('Give a cut-out path relative to the form')
        path = (input_path.parent / name).resolve()
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest in withdrawals.digests:
            raise ValueError('This paper has been erased from the family')
        if path.suffix.lower() not in {'.png', '.jpg', '.jpeg', '.webp'}:
            raise ValueError('A cut-out must be PNG, JPEG or WebP')
        publication_bytes(raw, path.name.lower())
        return path, raw, digest
    except (ValueError, OSError) as exc:
        raise ValueError(f'snippets[{index}].file: {exc}') from exc
