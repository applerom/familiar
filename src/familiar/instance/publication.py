# START_MODULE_CONTRACT: MOD-PUBLICATION
# PURPOSE: Declare reader fields and seal distinct public and non-publishable host-private projections.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - draft frames and photographs with unnamed faces have no public reader path [review: engine lead]
# - publication asset failures retain each unique URL across feeds [review: engine lead]
# - family display retains held documents and record-linked details regardless of life status [review: engine lead]
# - public packet bytes are checked for names, passages with optional terminal punctuation and other identifiable wording from withheld papers before sealing [test: tests/gate/test_data_guarantees.py::test_f8_review_binds_exact_bytes]
# - photo treatments inherit original privacy [review: engine lead]
# - living name parts inferred by researchers are omitted from canonical names; reported kin wording remains permissible kinship [review: engine lead]
# - chapter attachments keep their own flow positions after disclosure filters [test: tests/gate/test_data_guarantees.py::test_play_in_flow]
# - the delivered public graph has only bundle-local references for protected people and closed sources [test: tests/gate/test_data_guarantees.py::test_life_decision_scope]
# - the person's `coverage` (where it was looked for) and `amendments` (what was told beside what we propose) are declared for the host-private reader only and are dropped from every public projection [review: engine lead]
# - exact-frame portraits and their originals are projected together; a poster follows the same image exclusions as a chapter [review: engine lead]
# - clan signs use the image and paper closure and outside placement never anchors to a protected card [test: tests/gate/test_clan_sign.py::test_clan_sign_obeys_picture_and_card_disclosure]
# - marked sheets and place associations for family papers are private reader fields, and research traces are withheld as papers in both views [review: engine lead]
# - undeclared nested fields have no publication path [test: tests/gate/test_data_guarantees.py::test_f5_undeclared_reader_fields_stay_private]
# - declared strings remain literal NFC text; only restricted-list data shape is checked, not text style [review: engine lead]
# - spouse union weights reach the reader unchanged [review: engine lead]
# - card serialization runs in memory; its declared fields and complete privacy checks do not depend on cache entries [review: engine lead]
# - correspondence aims and migrated letters are storage-only; the ranked owner seal declares its rendered fields [review: engine lead]
# CHANGES_WITH:
# - MOD-HOST-LANGUAGE (declared host text and private subject references)
# - MOD-TREE-LIFE (effective reader life classification replaces imported flags)
# - MOD-FAMILY-GATE
# - MOD-FAMILY-WRITER
# - MOD-SUBJECT-CLOSURE
# - MOD-NARRATIVE-DISCLOSURE (public narrative projection)
# - MOD-PAPER-DATES
# - MOD-TREE-SURNAMES (clan display is applied after editorial name patches)
# - docs/PRD.md#FORMS (reader card surface dictionary and disclosure policies)
# - docs/gate.md
# :END_MODULE_CONTRACT
import copy
import hashlib
import html
import json
import re
import tomllib
import unicodedata
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Field:
    shape: object = 'text'
    policy: str = 'always'


def fields(names, shape='text', policy='always'):
    return {key: Field(shape, policy) for key in names.split()}


# text is a scalar or a language row; scalar has no reader prose; refs are IDs.
# Lists have one member declaration; ('map', schema) means a keyed collection.
SCHEMAS = {}
SCHEMAS['name'] = fields('given patronymic surname display type') | fields('provenance', ['reference']) | fields('source_text', ['text']) | fields('status lang', 'scalar')
SCHEMAS['name-part-inference'] = fields('basis') | fields('provenance', ['reference'])
SCHEMAS['inferred-name-parts'] = fields('given patronymic surname', 'name-part-inference')
SCHEMAS['name']['inferred_parts'] = Field('inferred-name-parts')
SCHEMAS['event'] = fields('type tag date place value note text place_text cause') | fields('provenance sources', ['reference']) | fields('source_text', ['text']) | fields('open_question status', 'scalar')
SCHEMAS['note'] = fields('text plain') | fields('provenance', ['reference'])
SCHEMAS['fact'] = fields('text label basis decision') | fields('record eventKey', 'reference') | fields('status accepted weight confidence derived testimony', 'scalar') | fields('sources', ['reference'])
SCHEMAS['fact'] |= fields('uncertainty eventType detailOnly', 'scalar')
SCHEMAS['fact'] |= fields('toldBy') | fields('audience', 'scalar', 'never')
SCHEMAS['snippet'] = fields('asset', 'reference') | fields('field read')
SCHEMAS['document'] = fields('kind caption source where read title field') | fields('asset full record', 'reference') | fields('fictional image_seen kids moreOnly', 'scalar') | fields('subjects excerpt', ['reference']) | fields('parts snippets', ['snippet'])
SCHEMAS['image'] = fields('caption alt title description source credit holder license url disclosure') | fields('asset full record', 'reference') | fields('generated kind role is_portrait reconstruction subject_living subject_child fictional', 'scalar') | fields('subjects', ['reference']) | fields('orig ours', 'image')
SCHEMAS['restoration-comparison'] = fields('attempts chosen_attempt reduced_width_px blur_radius_px mean_absolute_error', 'scalar')
SCHEMAS['restoration-recipe'] = fields('model date prompt original_sha256 sha256') | fields('framing colourisation', 'scalar') | fields('original_asset', 'reference') | fields('version', 'scalar') | fields('invented', ['text']) | fields('crop', ['scalar']) | fields('straighten_deg', 'scalar') | fields('comparison', 'restoration-comparison')
SCHEMAS['restoration-version'] = fields('id', 'scalar') | fields('asset', 'reference') | fields('caption disclosure label') | fields('recipe', 'restoration-recipe')
SCHEMAS['image'] |= fields('id primary unidentified_people', 'scalar') | fields('versions', ['restoration-version']) | fields('portraits', ['image'])
for image_shape in ('image', 'restoration-version', 'document', 'snippet'):
    SCHEMAS[image_shape] |= fields('width height', 'scalar')
SCHEMAS['image'] |= fields('small', 'scalar')
SCHEMAS['image'] |= fields('owners', ['reference']) | fields('family_only', 'scalar')
SCHEMAS['image']['sign'] = Field('image')
SCHEMAS['link'] = fields('label title text') | fields('url kind', 'scalar')
SCHEMAS['place'] = fields('name note') | fields('url', 'scalar')
SCHEMAS['variant'] = fields('title text more') | fields('version', 'scalar')
SCHEMAS['kids'] = fields('title text')
SCHEMAS['hardship'] = fields('kind description') | fields('people', ['reference'])
SCHEMAS['flow'] = fields('after record figure', 'scalar')
SCHEMAS['flow']['placeholder'] = Field('placeholder')
SCHEMAS['flow']['timeline'] = Field(['timeline-stop'])
SCHEMAS['timeline-stop'] = fields('year label') | fields('picture', 'image')
SCHEMAS['placeholder'] = fields('kind', 'scalar') | fields('ratio', ['scalar']) | fields('says')
SCHEMAS['node'] = fields('name year') | fields('id', 'reference')
SCHEMAS['small-tree'] = fields('parents children', ['node']) | fields('highlight', ['reference'])
SCHEMAS['clan-family'] = fields('head spouse', 'reference') | fields('kids', ['reference'])
SCHEMAS['clan'] = fields('parents', ['reference']) | fields('families', ['clan-family'])
SCHEMAS['gen-position'] = fields('at', ['reference']) | fields('who where')
SCHEMAS['gen'] = fields('name years kids') | fields('ids', ['reference'])
SCHEMAS['part'] = fields('title text name') | fields('id', 'reference') | fields('number', 'scalar')
SCHEMAS['extra'] = fields('title text more kids') | fields('picture', 'image') | fields('records', ['document'])
SCHEMAS['chapter'] = fields('title text more ask text_kids year') | fields('id', 'reference') | fields('kidsRecords kidsSelection', 'scalar') | fields('people', ['reference']) | fields('picture', 'image') | fields('figures', ['image']) | fields('records', ['document']) | fields('facts', ['fact']) | fields('variants', ['variant']) | fields('places', ['place']) | fields('extras', ['extra']) | fields('links', ['link']) | fields('kids', 'kids') | fields('part', 'part') | fields('flow', ['flow']) | fields('clan', 'clan') | fields('tree', 'small-tree') | fields('gen', 'gen-position')
SCHEMAS['spot'] = fields('label text kids find') | fields('x y w h', 'scalar')
SCHEMAS['pano'] = fields('asset', 'reference') | fields('title enter') | fields('yaw pitch', 'scalar') | fields('spots', ['spot'])
SCHEMAS['choice'] = fields('text outcome icon gain')
SCHEMAS['draw'] = fields('low high button stampLow stampHigh') | fields('from to cut', 'scalar')
SCHEMAS['game-step'] = fields('q') | fields('choices', ['choice']) | fields('draw', 'draw')
SCHEMAS['game-truth'] = fields('text') | fields('record', 'reference')
SCHEMAS['route-point'] = fields('x y', 'scalar') | fields('label')
SCHEMAS['game-route'] = fields('asset', 'reference') | fields('points', ['route-point'])
SCHEMAS['game'] = (fields('title intro kids reward') | fields('steps', ['game-step']) | fields('inspect', 'scalar')
                   | fields('truth', 'game-truth') | fields('route', 'game-route'))
SCHEMAS['episode-role'] = fields('name to street') | fields('row line', 'scalar')
SCHEMAS['episode'] = (fields('kind year depart land', 'scalar') | fields('hero paper', 'reference')
                      | fields('title intro end port arrival') | fields('roles', ['episode-role'])
                      | fields('lines', ('map', 'text')))
# A meadow counts the reader's own years beside other lives: the family's view only.
SCHEMAS['meadow-voice'] = fields('sound until summer', 'scalar')
SCHEMAS['meadow'] = fields('from through', 'scalar') | fields('voices', ['meadow-voice'])
SCHEMAS['episode']['meadow'] = Field('meadow', 'host-private')
SCHEMAS['game']['episode'] = Field('episode')
SCHEMAS['image'] |= fields('spots', ['spot']) | fields('pano', 'pano')
SCHEMAS['chapter']['game'] = Field('game')
SCHEMAS['flow']['do'] = Field('activity')
SCHEMAS['activity'] = fields('kind key', 'scalar') | fields('game', 'game') | fields('picture', 'image') | fields('assembly', 'assembly')
SCHEMAS['assembly'] = fields('title ask after compare difference') | fields('ground', 'image') | fields('parts', ['assembly-part'])
SCHEMAS['assembly-part'] = (fields('label place') | fields('rect at', ['scalar'])
                            | fields('group', 'scalar') | fields('picture alternate', 'image'))
SCHEMAS['world-person'] = fields('id person_id', 'reference') | fields('name kin') | fields('card_status', 'scalar')
SCHEMAS['world-home'] = fields('id', 'reference') | fields('place') | fields('lat lon group', 'scalar')
SCHEMAS['world-chapter'] = fields('feed id', 'reference')
SCHEMAS['world-story'] = fields('title text more evidence') | fields('paragraphs', ('map', ['text']))
SCHEMAS['world-place'] = SCHEMAS['world-home'] | fields('people', ['reference']) | fields('years interest evidence') | fields('km_from_home regional uncertain', 'scalar') | fields('chapter', 'world-chapter') | fields('story', 'world-story')
SCHEMAS['world-path'] = fields('id person', 'reference') | fields('stops', ['reference']) | fields('years') | fields('group uncertain', 'scalar')
SCHEMAS['world'] = fields('schema_version', 'scalar') | fields('homes', ['world-home']) | fields('people', ('map', 'world-person')) | fields('places', ['world-place']) | fields('paths', ['world-path']) | fields('unlocated', ['world-person'])
SCHEMAS['names'] = fields('short', 'text')
SCHEMAS['chapter']['hardships'] = Field(['hardship'])
SCHEMAS['chapter']['keepsakes'] = Field(['image'])
SCHEMAS['feed'] = fields('title lead period line') | fields('id cover', 'reference') | fields('poster', 'image') | fields('people', ['reference']) | fields('gens', ['gen']) | fields('chapters', ['chapter']) | fields('names', ('map', 'name-row'))
SCHEMAS['feed']['sign_at'] = Field('reference')
SCHEMAS['person'] = fields('id', 'reference') | fields('sex living origin', 'scalar') | fields('name placeholder') | fields('names', ['name']) | fields('events', ['event']) | fields('notes', ['note']) | fields('facts', ['fact']) | fields('summary', 'text') | fields('media', ['image']) | fields('cardPresentation', 'card')
SCHEMAS['reported-kinship'] = fields('viewer', 'reference') | fields('text') | fields('sources', ['reference'])
SCHEMAS['person']['reportedKinship'] = Field(['reported-kinship'])
SCHEMAS['person']['treeName'] = Field()
SCHEMAS['surname-display'] = fields('clan', 'reference') | fields('form origin') | fields('written variants', ['text']) | fields('children', ['reference'])
SCHEMAS['person']['surnameDisplay'] = Field('surname-display')
SCHEMAS['person'] |= fields('namePresentation', 'name-presentation') | fields('confirmation', 'confirmation') | fields('retiredFacts', ['retired-fact']) | fields('public_fact status') | fields('identityAliases', ['reference']) | fields('living_basis author imported_context', policy='never')
SCHEMAS['birth-guess-anchor'] = fields('id', 'reference') | fields('year guessed age offset', 'scalar')
SCHEMAS['birth-guess-told'] = fields('year kind latest before', 'scalar')
SCHEMAS['birth-guess'] = fields('year exact relation kind', 'scalar') | fields('anchors', ['birth-guess-anchor']) | fields('told', 'birth-guess-told')
SCHEMAS['person']['birthGuess'] = Field('birth-guess')
SCHEMAS['probable-identity'] = fields('alias', 'reference') | fields('weight', 'scalar') | fields('name basis') | fields('sources', ['reference'])
SCHEMAS['person']['probableIdentities'] = Field(['probable-identity'])
SCHEMAS['possible-card'] = (fields('birth death summary') | fields('names', ['text']) | fields('facts', ['fact']) | fields('events', ['event'])
                            | fields('papers', ['reference']) | fields('media', ['image']))
SCHEMAS['probable-identity']['card'] = Field('possible-card', 'host-private')
# Where the person was looked for: the host-private reader only, never a public field.
SCHEMAS['coverage-source'] = fields('title') | fields('id', 'reference') | fields('outcome last strength identified recordRead surnameSearch placeSearch planComplete missingMore', 'scalar') | fields('forms missingForms', ['text'])
SCHEMAS['coverage-never'] = fields('title') | fields('id', 'reference')
SCHEMAS['coverage'] = fields('searched found identified recheck neverMore', 'scalar') | fields('sources', ['coverage-source']) | fields('never', ['coverage-never'])
SCHEMAS['person']['coverage'] = Field('coverage', 'host-private')
# What was told or read and what we propose instead: the family's own card, never a public field.
SCHEMAS['amendment'] = fields('original value basis') | fields('id', 'reference') | fields('field origin state weight leading revision', 'scalar') | fields('sources', ['reference'])
SCHEMAS['person']['amendments'] = Field(['amendment'], 'host-private')
SCHEMAS['person'] |= fields('story storyMore') | fields('ownerNotes', ['text'], 'never') | fields('illustrations', ['image']) | fields('relationshipUncertain', 'scalar')
SCHEMAS['person'] |= fields('portrait', 'image')
SCHEMAS['person']['storyTranslationsStale'] = Field(['scalar'], 'host-private')
SCHEMAS['image'] |= fields('sid sourceSid originalAsset', 'reference') | fields('photo cardOnly', 'scalar') | fields('mentionRole basis') | fields('crop face', ['scalar'])
SCHEMAS['name-presentation'] = fields('display full sourceName homeName note patronymic maidenSurname byLanguage givenByLanguage birthNameByLanguage birthSurnameByLanguage') | fields('marriedBySpouse', ('map', 'text')) | fields('readerClan', 'reference') | fields('isWoman isWife surnameUnknown maidenStatus', 'scalar') | fields('maidenSources', ['reference'])
SCHEMAS['confirmation'] = fields('basis') | fields('level research identityAccepted', 'scalar') | fields('sources', ['reference'])
SCHEMAS['retired-fact'] = SCHEMAS['fact'] | fields('retiredBecause')
SCHEMAS['card'] = fields('birth death place placeRole birthKind deathKind connectionNote connectionShort dateBasis dateReference')
SCHEMAS['card-kin'] = fields('parents spouses children', ['reference'])
SCHEMAS['card']['leadingKin'] = Field('card-kin')
SCHEMAS['family'] = fields('id husband wife', 'reference') | fields('children provenance', ['reference']) | fields('events', ['event']) | fields('status derived weight', 'scalar') | fields('basis')
SCHEMAS['edge'] = fields('from to parent child family identity', 'reference') | fields('type status role confidence weight missing missing_max main_line', 'scalar') | fields('sources', ['reference']) | fields('text note basis') | fields('derived', 'scalar')
SCHEMAS['source'] = fields('excerpt subjects named', ['reference']) | fields('title description text') | fields('id record asset image photoAsset paper', 'reference') | fields('kind', 'scalar') | fields('assetIn', ('map', 'reference'))
SCHEMAS['source']['paperPlace'] = Field('text', 'host-private')
SCHEMAS['contribution-status'] = fields('applied errors warnings', ['text'])
SCHEMAS['research'] = fields('updates highlights', ['fact']) | fields('contributions', 'contribution-status')
SCHEMAS['badge'] = fields('text title') | fields('kind', 'scalar')
SCHEMAS['card-review'] = fields('text') | fields('kind likelihood', 'scalar') | fields('replaces', ['reference']) | fields('sources', ['reference'])
SCHEMAS['card-status'] = fields('origin in_original_tree in_current_ancestry family_memory', 'scalar') | fields('badges', ['badge']) | fields('review', 'card-review') | fields('confirmed', ['fact']) | fields('documented_relationships candidate_relationships', ['edge'])
SCHEMAS['graph'] = fields('people', ('map', 'person')) | fields('sources', ('map', 'source')) | fields('edges associations', ['edge']) | fields('families', ['family']) | fields('feeds', ['feed']) | fields('research', 'research') | fields('root narrator defaultViewer', 'reference') | fields('readerLabels', ('map', 'text')) | fields('identityAliases', ('map', 'reference')) | fields('cardStatuses', ('map', 'card-status'))
SCHEMAS['sheet'] = fields('asset', 'reference') | fields('box', ['scalar']) | fields('read')
SCHEMAS['marked-sheets'] = (
    fields('records', ('map', ('map', 'sheet'))) | fields('sources', ('map', 'sheet')))
SCHEMAS['graph']['markedSheets'] = Field('marked-sheets', 'host-private')
SCHEMAS['graph']['worldMap'] = Field('world')
SCHEMAS['graph']['placeNames'] = Field(('map', 'text'))
SCHEMAS['graph']['presentationAliases'] = Field(('map', 'reference'), 'host-private')
SCHEMAS['announcement'] = fields('person paper feed chapter', 'reference') | fields('expires', 'scalar')
SCHEMAS['graph']['announcements'] = Field(['announcement'])
SCHEMAS['graph']['hiddenAnnouncements'] = Field(['announcement'], 'host-private')
SCHEMAS['profile-family'] = fields('id', 'reference') | fields('source_language fictional', 'scalar') | fields('title') | fields('languages', ['reference'])
SCHEMAS['profile'] = fields('schema_version', 'scalar') | fields('data', 'reference') | fields('family', 'profile-family') | fields('reader_names', ('map', 'name-row'))
SCHEMAS['host-text'] = fields('text') | fields('people', ['reference'])
# A separate working seal: these fields are never added to graph/feed schemas.
SCHEMAS['correspondence-reply'] = fields('text by at meaning') | fields('feedback', 'reference')
SCHEMAS['correspondence-person'] = fields('name') | fields('id', 'reference')
SCHEMAS['correspondence-pack'] = fields('order step', 'scalar') | fields('title settles cost manual')
SCHEMAS['correspondence-item'] = (fields('title subject recipient text sender context sent_by sent_at how relevance cost_note destination')
    | fields('id state language destination_link follow_up cost kind place place_key', 'reference')
    | fields('line settles why_now place_label')
    | fields('people', ['correspondence-person'])
    | fields('has_aim score shelved free_first priority', 'scalar')
    | fields('pack', 'correspondence-pack')
    | fields('replies', ['correspondence-reply']))
SCHEMAS['correspondence-view'] = fields('text') | fields('items', ['correspondence-item'])
SCHEMAS['record'] = fields('interest acts', policy='never') | fields('id', 'reference') | fields('kind fictional privacy', 'scalar') | fields('title reading') | fields('fields', 'literal') | fields('events', ['event'])
# Storage-only forms have explicit never rules; diagnostics are not reader outputs.
STORAGE_ONLY = {
    'archive-rights': 'schema_version kind holder declared_by declared_at effective_from permissions',
    'memory': 'id told_by date narrator items visibility blanks', 'version': 'interest id title line people status unknown_weight versions tests updated summary advice',
    'case': 'id question state waiting_on story_level basis narrative outcome waiting budget second_looks',
    'search': 'interest id at by source question query hits coverage meaning strict control saved result result_state provenance candidate_forms',
    'correspondence': 'id title subject recipient channel destination follow_up language text people question request sender state sent replies closed_at priority cost cost_note kind how relevance aim pack',
    'answer': 'id request by at text', 'scenario': 'level basis through_object rows hardship_map not_taken',
    'privacy': 'closed_topics living living_rule people life_decisions',
    'attestation': 'page language reviewer author digest safety_digest inspection_digest rules verdict at stage',
    'intake': 'id told_by date items people families record living_rule',
}
for name, names in STORAGE_ONLY.items():
    SCHEMAS[name] = fields(names, policy='never')

EVENT_KINDS = {'BIRT': 'birth', 'DEAT': 'death', 'MARR': 'marriage',
               'RESI': 'address', 'ADDR': 'address', 'address': 'address', 'residence': 'address'}


def event_kind(event):
    kind, tag = event.get('type'), event.get('tag')
    if EVENT_KINDS.get(kind) == 'address' or EVENT_KINDS.get(tag) == 'address':
        return 'address'
    value = kind or tag
    return EVENT_KINDS.get(value, value)


def _address_rows(tree):
    """{field: keys or positions of its rows that hold an address}, for the tree's top-level fields."""
    found = {}
    for key, value in tree.items():
        rows = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
        if held := [k for k, row in rows if isinstance(row, (dict, list)) and _holds_address(row)]:
            found[key] = held
    return found


def _holds_address(value):
    waiting = [value]
    while waiting:
        node = waiting.pop()
        if isinstance(node, dict):
            if event_kind(node) == 'address':
                return True
            waiting.extend(child for child in node.values() if isinstance(child, (dict, list)))
        else:
            waiting.extend(child for child in node if isinstance(child, (dict, list)))
    return False


def plain_text(text):
    # Declared text stays literal. Consumers escape it; markup-like spellings and
    # typographic controls are not evidence of a data/privacy failure.
    return unicodedata.normalize('NFC', text)


def project(value, shape, languages, surfaces=None, path='root'):
    return _project(value, shape, languages, surfaces, path)


def _project(value, shape, languages, surfaces=None, path='root'):
    """Default deny at every depth, including data supplied as nested metadata."""
    if value is None:
        return None
    if shape == 'literal':
        # Literal fields are structured source readings, not language rows or
        # extensible reader metadata. Every key and leaf is displayed and scanned.
        if isinstance(value, dict):
            result = {}
            for key, child in value.items():
                key = plain_text(key)
                if surfaces is not None:
                    surfaces.append((f'{path}.label[{key}]', key))
                result[key] = project(child, 'literal', languages, surfaces, f'{path}.{key}')
            return result
        if isinstance(value, list):
            return [project(v, 'literal', languages, surfaces, f'{path}[{i}]') for i, v in enumerate(value)]
        return project(value, 'text', languages, surfaces, path)
    if isinstance(shape, list):
        if not isinstance(value, list):
            raise ValueError(f'{path}: expected list')  # noqa: TRY004
        return [project(v, shape[0], languages, surfaces, f'{path}[{i}]') for i, v in enumerate(value)]
    if shape == 'image' and isinstance(value, str):
        value = {'asset': value}
    if isinstance(shape, tuple):
        if not isinstance(value, dict):
            raise ValueError(f'{path}: expected map')  # noqa: TRY004
        if shape[1] == 'text':
            value = {plain_text(k): v for k, v in value.items()}
            if surfaces is not None:
                surfaces.extend((f'{path}.label[{k}]', k) for k in value)
        return {k: project(v, shape[1], languages, surfaces, f'{path}.{k}') for k, v in value.items()}
    if shape in {'scalar', 'reference'}:
        if isinstance(value, (dict, list)):
            raise ValueError(f'{path}: scalar cannot contain nested reader surfaces')
        if surfaces is not None and isinstance(value, str) and shape == 'scalar':
            surfaces.append((path, value))
        return (plain_text(value) if shape == 'scalar' else unicodedata.normalize('NFC', value)) if isinstance(value, str) else copy.deepcopy(value)
    if shape in {'text', 'name-row'}:
        if isinstance(value, dict):
            return {k: project(v, 'text' if k != 'short' else 'name-row', languages, surfaces, f'{path}.{k}')
                    for k, v in value.items() if k in languages or (shape == 'name-row' and k == 'short')}
        if not isinstance(value, (str, int, float, bool)):
            raise ValueError(f'{path}: expected declared text')
        if isinstance(value, str):
            value = plain_text(value)
        if surfaces is not None and isinstance(value, str):
            surfaces.append((path, value))
        return copy.deepcopy(value)
    if not isinstance(value, dict):
        raise ValueError(f'{path}: expected {shape} object')  # noqa: TRY004
    schema = SCHEMAS[shape]
    return {k: project(v, schema[k].shape, languages, surfaces, f'{path}.{k}')
            for k, v in value.items() if k in schema and schema[k].policy != 'never'}


def confirmed_name(person):
    """No inferred part of a protected person's canonical name becomes reader fact."""
    names = person.get('names', [])
    if not any(n.get('inferred_parts') for n in names):
        return person.get('name', '')
    name = next((n for n in names if n), {})
    return ' '.join(name[k] for k in ('given', 'patronymic', 'surname')
                    if name.get(k) and k not in name.get('inferred_parts', {}))


def restrict_graph(instance, graph, *, host_private=False, paper_words=None, withdrawals=None, guest=None):
    from familiar.checks.engine import _known_people, life_status, load

    from .edition import apply
    apply(instance, graph)
    from familiar.tree.builder import read_json
    from familiar.tree.reader_names import apply as reader_names
    from familiar.tree.surnames import apply as surname_display
    metadata = read_json(instance.path('tree_metadata'), {})
    surname_display(instance, graph, metadata)
    reader_names(instance, graph, metadata, fallbacks=guest.surname_fallbacks if guest else None)
    if guest is not None:
        guest.narrow(instance, graph)
    from .subjects import attribute_documents
    if withdrawals is None:
        from .paper_withdrawals import Withdrawals
        withdrawals = Withdrawals(instance)
    withheld = attribute_documents(instance, graph, family_display=host_private, withdrawals=withdrawals)
    if host_private:
        from .restorations import hide_refused
        graph, refused = hide_refused(instance, graph)
        withheld.update(refused)
    graph = private_graph(instance, graph, host_private=host_private, withheld=withheld, amendments=True,
                          disclosed=paper_words, withdrawals=withdrawals,
                          whole_feeds=guest.whole_feeds if guest else (), omissions=guest.blocked if guest else None)
    if host_private:
        return graph
    privacy = load(instance.path('privacy'), {})
    known = _known_people(instance)
    for pid, person in list(graph.get('people', {}).items()):
        person.pop('probableIdentities', None)
        if marriages := (person.get('namePresentation') or {}).get('marriedBySpouse'):
            person['namePresentation']['marriedBySpouse'] = {
                spouse: forms for spouse, forms in marriages.items()
                if not spouse or life_status(known.get(spouse, {'id': spouse}), privacy) == 'dead'
            }
        if life_status(known.get(pid, {'id': pid}), privacy) == 'dead':
            # The imported living flag is a source classification; a reader gets
            # the effective assessment, including the common age horizon.
            person['living'] = False
        if life_status(known.get(pid, {'id': pid}), privacy) != 'dead':
            # Preserve the reader's original empty containers without exposing fields.
            result = {'id': pid, 'name': confirmed_name(person), **({'placeholder': person['placeholder']} if person.get('placeholder') else {}), 'facts': [], 'events': [], 'media': []}
            first_name = next((n for n in person.get('names', []) if n), {})
            patronymic = first_name.get('patronymic', '')
            result['treeName'] = ' '.join(result['name'].replace(patronymic, '').split()) if patronymic else result['name']
            if person.get('reportedKinship'):
                result['reportedKinship'] = person['reportedKinship']
            # A living person's name in the reader's language is still only the name.
            if (local := (person.get('namePresentation') or {}).get('byLanguage')) and result['name'] == person.get('name'):
                result['namePresentation'] = {'byLanguage': local}
                if home := person['namePresentation'].get('homeName'):
                    result['namePresentation']['homeName'] = home
            graph['people'][pid] = result
    # Card explanations can contain dates, evidence and superseded claims.
    statuses = graph.get('cardStatuses', {})
    for pid in list(statuses):
        if life_status(known.get(pid, {'id': pid}), privacy) != 'dead':
            del statuses[pid]
            continue
        status = statuses[pid]
        for key in ('documented_relationships', 'candidate_relationships'):
            if key in status:
                status[key] = [edge for edge in status[key] if all(
                    life_status(known.get(member, {'id': member}), privacy) == 'dead'
                    for member in (edge.get(k) for k in ('from', 'to', 'parent', 'child')) if member)]
    for family in graph.get('families', []):
        members = [family.get('husband'), family.get('wife'), *family.get('children', [])]
        if any(pid and life_status(known.get(pid, {'id': pid}), privacy) != 'dead' for pid in members):
            family['events'] = []
            family.pop('basis', None)
    from .subjects import closure, protected_record
    for sid, source in list(graph.get('sources', {}).items()):
        resolved = closure(instance, source, shape='source', people=known)
        if (any(life_status(known[pid], privacy) != 'dead' for pid in resolved.people) or
                any(map(protected_record, resolved.records.values()))):
            if paper_words is not None:
                paper_words.withhold(instance, source.get('record') or sid, source)
                for rid, record in resolved.records.items():
                    paper_words.withhold_record(rid, corpus_paper_words(instance, rid, record))
            graph['sources'][sid] = {key: val for key, val in source.items() if key in {'id', 'kind'}}
    for collection in ('edges', 'associations'):
        for edge in graph.get(collection, []):
            members = [edge.get(k) for k in ('from', 'to', 'parent', 'child')]
            if any(pid and life_status(known.get(pid, {'id': pid}), privacy) != 'dead' for pid in members):
                for key in ('text', 'note', 'basis'):
                    edge.pop(key, None)
    return graph


def edition_tree(instance):
    from familiar.tree.builder import read_graph
    from familiar.tree.contributions import _clone
    from .edition import apply
    return apply(instance, _clone(read_graph(instance)))


def restrict_feed(instance, feed, *, paper_words=None):
    from .subjects import attribute_documents, attributed_tree
    from .paper_withdrawals import Withdrawals
    withdrawals = Withdrawals(instance)
    graph, state = attributed_tree(instance, lambda: edition_tree(instance), withdrawals)
    graph['feeds'] = [copy.deepcopy(feed)]
    withheld = attribute_documents(instance, graph, withdrawals=withdrawals, state=state)
    return private_graph(instance, graph, host_private=False, withheld=withheld, disclosed=paper_words,
                         feeds_only=paper_words is None, withdrawals=withdrawals)['feeds'][0]


def public_references(instance, value, *, graph=None):
    """Replace storage ids after checks have bound the canonical references."""
    from familiar.checks.engine import _known_people, life_status

    known = _known_people(instance)
    graph = graph or {}
    sources = graph.get('sources', {})
    aliases = graph.get('identityAliases', {}) | {
        pid: row['id'] for pid, row in known.items() if pid != row['id']}
    reserved = known.keys() | sources.keys() | aliases.keys()
    replacements = {}

    def assign(ids, kind):
        number = 0
        for ident in ids:
            if ident in replacements:
                continue
            number += 1
            while (opaque := f'public-{kind}-{number}') in reserved:
                number += 1
            replacements[ident] = opaque

    people = {row['id']: row for row in known.values() if life_status(row, {}) != 'dead'}
    assign(sorted(people, key=lambda pid: ((confirmed_name(people[pid]) or '').casefold(), pid)), 'person')
    assign((pid for pid in sorted(aliases) if aliases[pid] in people or aliases[pid] not in known), 'alias')
    assign((sid for sid, source in sources.items() if source.keys() <= {'id', 'kind'}), 'source')

    def rewrite(node):
        if isinstance(node, dict):
            return {replacements.get(k, k): rewrite(v) for k, v in node.items()}
        if isinstance(node, list):
            return [rewrite(v) for v in node]
        return replacements.get(node, node) if isinstance(node, str) else node

    return rewrite(value)


def scan(instance, value, shape, *, host_private=False, paper_words=None):
    from .memory_visibility import require_displayable
    require_displayable(instance, value)
    """Scan precisely what the declared projection can publish, in every language."""
    from familiar.checks.engine import load
    from familiar.rules.cascade import Registry
    from familiar.rules.roles import method_root
    if shape == 'feed':
        value = restrict_feed(instance, value, paper_words=paper_words)
    if shape == 'graph' and not host_private and 'markedSheets' in value:
        value = {key: child for key, child in value.items() if key != 'markedSheets'}
    surfaces = []
    projected = project(value, shape, instance.reader_languages if shape in ('graph', 'profile') else instance.languages, surfaces)
    # Recheck pairs on the exact declared bytes, including the local host projection.
    from .restorations import restorations
    if any(restorations(projected)):
        from .subjects import closure
        closure(instance, projected, shape=shape)
    if shape == 'graph' and not host_private:
        projected.pop('presentationAliases', None)
        projected.get('research', {}).pop('contributions', None)
        for source in projected.get('sources', {}).values():
            source.pop('paperPlace', None)
        from .subjects import protected_record
        for person in projected.get('people', {}).values():
            person.pop('probableIdentities', None)
            person.pop('coverage', None)  # the host-private display fields have no public path
            person.pop('amendments', None)
        from familiar.checks.engine import _known_people, generated, life_status

        from .subjects import closure
        known = _known_people(instance)
        privacy = load(instance.path('privacy'), {})
        resolved = closure(instance, projected, shape='graph', people=known)
        for image in resolved.images:
            image_subjects = closure(instance, image, shape='image', people=known)
            subjects = image_subjects.people
            if image.get('kind') == 'photo-treatment' and any(life_status(known[pid], privacy) != 'dead' for pid in subjects):
                raise ValueError('TRUST-06: living photo treatment is local to the host only')
            if image.get('kind') == 'document-scan' and not image.get('record'):
                raise ValueError('TRUST-10: tree document scan needs a canonical corpus record')
            if image_subjects.records and (any(life_status(known[pid], privacy) != 'dead' for pid in subjects) or
                    any(map(protected_record, image_subjects.records.values()))):
                raise ValueError('TRUST-06: living person document cannot be shown as a tree image')
            if generated(image) and (image.get('role') == 'document' or
                    (image.get('kind') != 'photo-restoration' and (image.get('role') == 'portrait' or image.get('is_portrait'))) or
                    image.get('subject_living') or image.get('subject_child') or
                    any(life_status(known[pid], privacy) != 'dead' for pid in subjects)):
                raise ValueError('TRUST-08: generated image has an excluded role or living/child subject')
            if generated(image) and image.get('reconstruction') is not True:
                raise ValueError('TRUST-08: generated tree image needs reconstruction disclosure')
            if image.get('kind') == 'family-photograph':
                from .archive import photograph_rights
                rights = photograph_rights(instance, image)
                if not rights or not rights.get('holder') or not rights.get('permissions', {}).get('family_app'):
                    raise ValueError('TRUST-10: tree family photograph lacks family-app rights')
    terms = list(load(instance.path('privacy'), {}).get('closed_topics', []))
    registry = Registry(method_root() / 'rules', instance)
    scope = 'feed:' + str(value.get('id')) if shape == 'feed' else None
    for key in ('privacy.closed_topics_file', 'privacy.present_day_politics_file'):
        if name := registry.resolve_setting(key, scope).value:
            path = instance.root / name
            data = tomllib.loads(path.read_text(encoding='utf-8')) if path.suffix == '.toml' else load(path, {})
            terms.extend(data.get('terms', data.get('closed_topics', [])))
    # Class-R term matches are reported by checks.engine's text worklist. The old
    # surface x term loop discarded every match; retain its form check once.
    for entry in terms:
        term = entry.get('term') if isinstance(entry, dict) else entry
        if not isinstance(term, str) or not term.strip():
            raise ValueError('TRUST-07: restricted terms must be nonempty text')
    return projected


def quotation_filter(instance, records):
    """Detect a telling literal span, including a cropped or translated reading."""
    from familiar.checks.engine import load, record_path, strings
    from familiar.reader.graph import card_memory
    from functools import lru_cache
    from .gate import shared

    def fragments(text, minimum):
        # Count whole words. Part of a district or province name can otherwise
        # turn an ordinary birthplace into a quotation from an unrelated sheet.
        words = [(m[0].casefold(), m.start(), m.end()) for m in re.finditer(r"[^\W_]+(?:[-’'][^\W_]+)*", text)]
        end, length = 0, 0
        for start, (_, begin, stop) in enumerate(words):
            while end < len(words) and length < minimum:
                _, a, b = words[end]
                length += b - a + (end > start)
                end += 1
            if length >= minimum:
                yield ' '.join(word for word, _, _ in words[start:end]), begin, words[end - 1][2]
            length -= stop - begin + (end > start + 1)

    spans = shared(instance, 'quotation-spans', lambda: lru_cache(maxsize=16384)(
        lambda text, minimum: tuple(fragments(text, minimum))))

    # A citation can also accompany an ordinary name or a researcher's own
    # argument. Only an explicitly quoted passage uses the shorter threshold.
    withheld, cited = set(), {}
    translations = shared(instance, 'quotation-translations', lambda: card_memory(instance)).values() if records else ()

    def terms(rid):
        record = load(record_path(instance, rid), {})
        lines = {line.strip() for text in strings([record.get('reading'), record.get('fields')])
                 for line in text.splitlines() if line.strip()}
        lines |= {texts[line] for texts in translations for line in lines if line in texts}
        return ({part for line in lines for part, _, _ in spans(line, 16)},
                {part for line in lines for part, _, _ in spans(line, 40)})

    for rid in records:
        cited[rid], long = shared(instance, ('quotation-terms', rid), lambda: terms(rid))
        withheld.update(long)

    def redact(text, sources=()):
        matches = []
        if withheld and len(text) >= 40:
            matches.extend((a, b) for part, a, b in spans(text, 40) if part in withheld)
        selected = [cited[sid] for sid in sources if sid in cited] if sources else ()
        if selected:
            for quote in re.finditer(r'«([^»]+)»|“([^”]+)”|„([^”]+)”|"([^"]+)"', text):
                start = quote.start(quote.lastindex)
                matches.extend((start + a, start + b) for part, a, b in spans(quote[quote.lastindex], 16)
                               if any(part in terms for terms in selected))
        if not matches:
            return text
        pieces, stop = [], 0
        for start, end in sorted(matches):
            if not pieces or start > stop + 1:
                pieces.extend((text[stop:start], '…'))
            stop = max(end, stop)
        return ''.join([*pieces, text[stop:]])
    return redact


_PAPER_TEXT = ('caption', 'title', 'alt', 'description', 'read', 'reading', 'text',
               'date', 'place', 'place_text', 'where', 'fields', 'parts', 'snippets', 'events')
_PAPER_LETTERS = re.compile(r'[^\W\d_]+')
_PAPER_TOKEN = re.compile(r'\w+')
_PAPER_NUMBER = re.compile(r'(?:\d{5,}|(?:№|no\.)\s*\d+(?:[/.-]\d+)*)', re.I)
_PAPER_DAY_AND_YEAR = re.compile(r'\b(?:\d{1,2}(?:st|nd|rd|th)?\b.*\b\d{4}|\d{4}\b.*\b\d{1,2})\b', re.I)
_PAPER_SENTENCE = re.compile(r'(?<=[.!?])\s+')
_PAPER_ANCHOR_WIDTH = 12
PUBLIC_SCAN_SCOPE = ('The scan catches literal wording, dates in digits and words, and names from '
                     'withheld papers. Independent reading is needed to catch an author’s free retelling.')
_COMMON_LABEL_WORDS = set('''
    a an the archive archives archival baptism baptisms certificate certificates census censuses confirmation
    description document documents entry entries fictional historical invented maiden marriage marriages
    participant passenger passengers register registers registration registry residence source sources visitor witness
    dokument dokumenty księga księgi małżeństwo małżeństwa metryka metryki protokół rejestr świadectwo urodzenia urodzenie
    брак ведомость выписка документ документы записка запись крещение метрическая приход протокол регистрация
    реабилитации реабилитация рождения рождение свидетельство справка список
    arkivet dokument födelse födelsen församling kyrkbok protokoll registret vigsel vittne
'''.split()) | {key.casefold() for schema in SCHEMAS.values() for key in schema}


@dataclass
class PaperWords:
    withheld: dict[str, set[str]] = field(default_factory=dict)
    published_literals: set[str] = field(default_factory=set)
    withheld_labels: dict[str, set[str]] = field(default_factory=dict)
    open_label_names: set[str] = field(default_factory=set)
    published_dates: set[str] = field(default_factory=set)
    withheld_assets: set[str] = field(default_factory=set)
    withheld_media_digests: set[str] = field(default_factory=set)

    def withhold(self, instance, ref, *nodes):
        _, places, _ = public_paper_context(instance)
        self.add(self.withheld, (term for term in paper_text(*nodes) if term.casefold() not in places), ref)
        self.add(self.withheld_labels, label_names(*nodes), ref)

    def withhold_record(self, rid, words):
        terms, labels, dates = words
        self.add(self.withheld, terms, rid)
        self.add(self.withheld_labels, labels, rid)
        self.published_dates.update(dates)
        return terms

    @staticmethod
    def add(target, terms, ref):
        for term in terms:
            target.setdefault(term, set()).add(ref)


def label_names(*nodes):
    from itertools import pairwise
    from familiar.checks.engine import strings

    for node in nodes:
        for label in strings([node.get('title'), node.get('caption')]):
            # A person's name can be part of a longer title. A single word
            # in an editorial label has no such attribution on its own.
            for first, last in pairwise(_PAPER_LETTERS.finditer(label)):
                if (first[0][0].isupper() and last[0][0].isupper()
                        and label[first.end():last.start()].isspace()
                        and not {first[0].casefold(), last[0].casefold()} & _COMMON_LABEL_WORDS):
                    yield plain_text(label[first.start():last.end()])


def paper_text(*nodes):
    """Keep literal phrases, full dates and document numbers from the paper."""
    from familiar.checks.engine import strings
    from .paper_dates import NUMERIC_DATE, SOURCE_READ_DATE

    for node in nodes:
        for key in _PAPER_TEXT:
            values = node.get(key)
            if key in {'parts', 'snippets', 'events'}:
                yield from paper_text(*(part for part in values or [] if isinstance(part, dict)))
                continue
            for value in strings([values]):
                if key == 'description' and node.get('kind') == 'import':
                    value = SOURCE_READ_DATE.sub('', value)
                yield from NUMERIC_DATE.findall(value)
                for line in value.splitlines():
                    line = plain_text(line.strip())
                    passages = _PAPER_SENTENCE.split(line) if key in {'read', 'reading', 'text'} else ()
                    for passage in (line, *passages):
                        letters = _PAPER_LETTERS.findall(passage)
                        short_phrase = len(letters) == 2 and (passage.endswith(('.', '!', '?')) or
                                                              all(word[0].isupper() for word in letters))
                        if len(letters) >= 3 or short_phrase or (letters and _PAPER_DAY_AND_YEAR.search(passage)):
                            yield passage.rstrip('.!?') if passages else passage
                    if key in {'place', 'place_text', 'where'} and _PAPER_LETTERS.fullmatch(line):
                        yield line
                    if key in {'read', 'reading', 'fields', 'text'} and _PAPER_NUMBER.fullmatch(line):
                        yield line


def paper_names(record):
    """Full names in participant fields may be written with any capitalization."""
    for row in [record.get('person'), *record.get('subjects', []), *record.get('relatives', [])]:
        if not isinstance(row, dict):
            continue
        parts = [row.get(k) for k in ('name', 'patronymic', 'surname')]
        for name in (row.get('written'), ' '.join(p for p in parts if isinstance(p, str))):
            if isinstance(name, str) and len(_PAPER_LETTERS.findall(name)) >= 2:
                yield plain_text(name.strip())


def public_paper_context(instance):
    """Shared names and independently shown historical facts are public in their own right."""
    from familiar.checks.engine import _known_people, life_status, load
    from .gate import shared

    def build():
        names, places, dated_sources = set(), set(), {}
        privacy = load(instance.path('privacy'), {})
        for person in _known_people(instance).values():
            if name := confirmed_name(person):
                names.add(name)
                names.update(name.split())
            if life_status(person, privacy) != 'dead':
                continue
            for event in person.get('events', []):
                if event_kind(event) in {'address', 'residence'}:
                    continue
                for key in ('place', 'place_text'):
                    if isinstance(place := event.get(key), str):
                        places.add(place.casefold())
                if isinstance(when := event.get('date'), str):
                    for source in event.get('provenance', []):
                        dated_sources.setdefault(source, set()).add(when)
        return names, places, dated_sources

    return shared(instance, 'public-paper-context', build)


def corpus_paper_words(instance, rid, record):
    from .subjects import protected_record

    # A deceased person's independently projected event can cite a full
    # sheet we withhold. Its date says nothing about the sheet's other people.
    _, places, dated_sources = public_paper_context(instance)
    independent_dates = set() if protected_record(record) else dated_sources.get(rid, set())
    strict = {k: record[k] for k in ('title', 'caption', 'reading') if k in record}
    terms = set(paper_text(strict)) | (set(paper_text({k: v for k, v in record.items() if k not in strict})) - independent_dates)
    terms = {term for term in terms if term.casefold() not in places}
    return terms | set(paper_names(record)), set(label_names(record)), independent_dates


def word_pattern(words):
    return re.compile(r'(?<!\w)(?:' + '|'.join(map(re.escape, sorted(words, key=len, reverse=True))) + r')(?!\w)', re.I)


def paper_matcher(terms):
    """Index literal variants by a whole token to avoid a giant alternation."""
    from itertools import chain

    prefixes, short = {}, {}
    for term in sorted(terms):
        for variant in {term, html.escape(term), json.dumps(term, ensure_ascii=False)[1:-1],
                        json.dumps(term, ensure_ascii=True)[1:-1]}:
            variant = variant.casefold()
            tokens = list(_PAPER_TOKEN.finditer(variant))
            wide = [token for token in tokens if token.start() + _PAPER_ANCHOR_WIDTH <= len(variant)]
            token = max(wide or tokens, key=lambda m: len(m[0]))
            offset = token.start()
            index, key = ((prefixes, variant[offset:offset + _PAPER_ANCHOR_WIDTH]) if wide else (short, token[0]))
            index.setdefault(key, []).append((variant, offset, term))

    def matches(text):
        text = plain_text(text).casefold()
        for token in _PAPER_TOKEN.finditer(text):
            position = token.start()
            prefix = text[position:position + _PAPER_ANCHOR_WIDTH]
            candidates = chain(short.get(token[0], ()), prefixes.get(prefix, ()))
            for variant, offset, term in candidates:
                start = position - offset
                end = start + len(variant)
                if (start >= 0 and text.startswith(variant, start)
                        and (not start or not _PAPER_TOKEN.match(text, start - 1))
                        and not _PAPER_TOKEN.match(text, end)):
                    yield term
    return matches


def withheld_words(instance, words):
    """Terms still private after independent readings have been accounted for."""
    if not (words.withheld or words.withheld_labels):
        return {}
    from .paper_dates import date_variants

    names, places, _ = public_paper_context(instance)
    allowed = {name.casefold() for name in names if not any(c.isdigit() for c in name)}
    allowed.update(term.casefold() for term in words.published_literals)
    hidden_words = {term: set(refs) for term, refs in words.withheld.items() if term.casefold() not in allowed}
    for variant, refs in date_variants(instance, hidden_words, allowed | words.published_dates):
        hidden_words.setdefault(variant, set()).update(refs)
    open_names = allowed | places | {name.casefold() for name in words.open_label_names}
    for term, refs in words.withheld_labels.items():
        if term.casefold() not in open_names:
            hidden_words.setdefault(term, set()).update(refs)
    return hidden_words


def check_public_files(instance, files, words):
    """Verify the final serialized payload, including filenames, markup and asset bytes."""
    from itertools import chain
    hidden_words = withheld_words(instance, words)
    if not hidden_words:
        return
    matches = paper_matcher(hidden_words)
    for name, raw in files.items():
        hits = chain(matches(name), matches(raw.decode('utf-8', errors='surrogateescape')))
        found = {}
        for term in hits:
            found.setdefault(term.casefold(), term)
            if len(found) == 10:
                break
        if found:
            details = []
            for term in found.values():
                first, *others = sorted(hidden_words[term])
                more = f' (+{len(others)} more)' if others else ''
                shown = term if len(term) <= 160 else term[:157] + '…'
                details.append(f'{shown!r} ({first}{more})')
            raise ValueError(f'TRUST-06: {name} contains wording from a withheld paper: ' + ', '.join(details))


def private_graph(instance, graph, *, host_private=True, withheld=(), amendments=False, disclosed=None,
                  feeds_only=False, withdrawals=None, whole_feeds=(), omissions=None):
    """Project documents for the audience and remove structured addresses."""
    from familiar.checks.engine import _known_people, life_status, load, record_path, strings

    from .restorations import period_pair
    from .subjects import closure, protected_record
    known = _known_people(instance, family_display=host_private)
    privacy = load(instance.path('privacy'), {})
    statuses = {pid: life_status(person, privacy) for pid, person in known.items()}
    addresses = set()

    def dead(pid):
        return statuses.get(pid) == 'dead'

    if host_private:
        for pid, person in graph.get('people', {}).items():
            status = statuses.get(pid) or life_status({'id': pid}, privacy)
            if status == 'unknown':
                person.pop('living', None)
            else:
                person['living'] = status == 'living'
    for person in graph.get('people', {}).values():
        person.pop('amendments', None)

    def blocked_id(ref):
        return ('source', ref) in withheld or ('record', ref) in withheld

    literal_readings = {}
    image_fields = {'media', 'illustrations', 'figures', 'picture', 'portrait', 'portraits', 'poster', 'keepsakes', 'sign'}

    def unsafe_document(node, shape, *, reviewed_citation=False):
        if node.get('_research_trace'):
            return True
        if withdrawals and withdrawals.blocks_document(node):
            return True
        if host_private:
            return False
        if node.get('_document_private') or (not node.get('excerpt') and ('record', node.get('record')) in withheld):
            return True
        resolved = closure(instance, node, shape=shape, people=known)
        attributed = resolved.people or shape == 'image' and period_pair(node, kinds=('photo-restoration',))
        if reviewed_citation and not attributed:
            # A reviewed story may cite a historical act whose people have no tree cards.
            # This does not open the act as a document.
            attributed = any(record.get('kind') == 'archive-record' and record.get('privacy') == 'dead'
                             and not record.get('family_only') for record in resolved.records.values())
        unsafe = (not attributed or any(not dead(p) for p in resolved.people)
                  or any(map(protected_record, resolved.records.values())))
        if not unsafe and shape == 'document' and node.get('excerpt'):
            # Closure checked these exact literal fields and their own people.
            # Only their read strings are independent of the withheld full sheet.
            fields = resolved.records[node['record']]['fields']
            for part in [node, *node.get('parts', []), *node.get('snippets', [])]:
                if part.get('field') in fields and part.get('read') == fields[part['field']]:
                    literal_readings[id(part)] = part['read']
        if not unsafe and shape == 'document' and disclosed is not None and not node.get('excerpt'):
            from familiar.checks.engine import strings
            if record := resolved.records.get(node.get('record')):
                readings = set(strings([record.get('reading'), record.get('fields')]))
                disclosed.open_label_names.update(label_names(record))
                disclosed.published_literals.update(paper_text({'read': [
                    part['read'] for part in [node, *node.get('parts', []), *node.get('snippets', [])]
                    if isinstance(part.get('read'), str) and part['read'] in readings]}))
        return unsafe

    sources = graph.get('sources', {})
    removed_sources = {sid for sid, source in sources.items() if withdrawals and (
        withdrawals.linked(sid) or withdrawals.blocks_document(source))}
    dropped_sources = {sid for sid, source in sources.items()
                       if blocked_id(sid) or unsafe_document(source, 'source')}
    blocked_papers = {sid for sid in dropped_sources if (
        sources[sid].get('record') or sources[sid].get('asset') or sources[sid].get('kind') in
        {'document', 'document-scan', 'archive-record', 'home-paper', 'index-entry'})}
    paper_ids = {sid: sources[sid].get('record') or sid for sid in dropped_sources}
    blocked_assets = {ref for kind, ref in withheld if kind == 'asset'}
    if withdrawals:
        blocked_assets.update(withdrawals.assets)
    if not host_private:
        from familiar.reader.assets import home_media, image_restrictions, private_keepsakes
        from .gallery import photographs
        home, home_digests = home_media(instance, graph)
        blocked_assets.update('/' + name for name in home)
        blocked_assets.update('/' + name for name in private_keepsakes(instance))
        blocked_assets.update('/' + name for name, photo in photographs(instance).items()
                              if photo.get('unnamed_faces') or photo.get('show') == 'private')
        if blocked_assets or home_digests:
            names, digests = image_restrictions(instance, {name.lstrip('/') for name in blocked_assets}, home_digests)
            blocked_assets = {'/' + name for name in names}
            if disclosed is not None:
                disclosed.withheld_assets.update(names)
                disclosed.withheld_media_digests.update(digests)
    # Literal copies carried to a different narrative field have the same
    # protection as a typed citation. Short common field values are handled
    # through the citation, where their meaning is known.
    records = {ref for kind, ref in withheld if kind == 'record'}
    paper_terms = {}
    if disclosed is not None:
        from .gate import shared

        for sid in blocked_papers:
            source = sources[sid]
            disclosed.withhold(instance, source.get('record') or sid, source)
        for rid in records:
            def terms():
                record = load(record_path(instance, rid), {})
                return corpus_paper_words(instance, rid, record)
            paper_terms[rid] = disclosed.withhold_record(rid, shared(instance, ('withheld-paper-words', rid), terms))
        for sid in sources.keys() - dropped_sources:
            source = sources[sid]
            disclosed.open_label_names.update(label_names(source))
            if rid := source.get('record'):
                if ('record', rid) not in withheld and (path := record_path(instance, rid)).is_file():
                    names = shared(instance, ('open-paper-label-names', rid), lambda: set(label_names(load(path, {}))))
                    disclosed.open_label_names.update(names)
    quotes_record = quotation_filter(instance, records)
    inline_assets = re.compile(r'''(?:src=["']|href=["']|\]\()(/[^"'\s)<>?#]+)''')

    def safe_text(text, cited=()):
        if text.partition('?')[0].partition('#')[0] in blocked_assets:
            return ''
        if blocked_assets and '/' in text:
            text = inline_assets.sub(lambda match: match[0].replace(match[1], '#') if match[1] in blocked_assets else match[0], text)
        if paper_terms and cited and (pattern := citation_pattern(tuple(sorted(set(cited))))):
            text = pattern.sub('…', text)
        return quotes_record(text, cited)

    from functools import cache

    @cache
    def citation_pattern(cited):
        terms = set().union(*(paper_terms.get(rid, set()) for rid in cited))
        # Exact names and their name parts are already permissible.
        terms.difference_update(public_paper_context(instance)[0])
        return word_pattern(terms) if terms else None

    def cites_withheld(node):
        return any(('record', s) in withheld or s in blocked_papers
                   for s in [*(node.get('sources') or []), *(node.get('provenance') or [])])

    def walk(node, key='', cited=(), *, rewrite=True):
        if isinstance(node, list):
            return [walk(v, key, cited, rewrite=rewrite) for v in node
                    if (not isinstance(v, dict) or not excluded(v, key))
                    and not (withdrawals and key in {'sources', 'provenance', 'papers'}
                             and isinstance(v, str) and withdrawals.linked(v))]
        if isinstance(node, dict):
            if key == 'chapters' and node.get('flow'):
                return walk_chapter(node, cited, rewrite=rewrite)
            if withdrawals and key in {'facts', 'retiredFacts', 'events', 'names', 'notes',
                                       'associations', 'edges', 'families'}:
                node = withdrawals.fact(node)
            withhold_basis = key in {'facts', 'retiredFacts', 'events', 'names'} and cites_withheld(node)
            if withhold_basis:
                cited = [paper_ids.get(sid, sid) for sid in
                         [*(node.get('sources') or []), *(node.get('provenance') or [])] if blocked_id(sid) or sid in blocked_papers]
            return {k: literal_readings[id(node)] if k == 'read' and id(node) in literal_readings else
                    walk(v, k, cited, rewrite=rewrite)
                    for k, v in node.items() if k.casefold() not in {'address', 'addr', 'адрес'}
                    and not (key == 'flow' and k == 'placeholder' and not host_private)
                    and not (withhold_basis and k in {'basis', 'source_text', 'note', 'cause'})
                    and not (isinstance(v, dict) and excluded(v, k))}
        if isinstance(node, str) and key in {'id', 'record', 'sources', 'provenance', 'sid', 'sourceSid'} and node in sources:
            return node
        return safe_text(node, cited) if rewrite and isinstance(node, str) else node

    def walk_chapter(chapter, cited, *, rewrite):
        selected, indexes = {}, {}
        for field, slot in (('records', 'record'), ('figures', 'figure')):
            if field not in chapter:
                continue
            selected[field], indexes[slot] = [], {}
            for old_index, item in enumerate(chapter[field]):
                if not excluded(item, field):
                    indexes[slot][old_index] = len(selected[field])
                    selected[field].append(walk(item, field, cited, rewrite=rewrite))
        flow = []
        for beat in walk(chapter['flow'], 'flow', cited, rewrite=rewrite):
            placed = {k: indexes[k][v] if k in indexes else v for k, v in beat.items()
                      if k not in {'record', 'figure'} or v in indexes.get(k, {})}
            if len(placed) == len(beat) or placed.keys() - {'after'}:
                flow.append(placed)
        selected['flow'] = flow
        return {k: selected[k] if k in selected else walk(v, k, cited, rewrite=rewrite)
                for k, v in chapter.items() if k.casefold() not in {'address', 'addr', 'адрес'}
                and not (isinstance(v, dict) and excluded(v, k))}

    # Where a dead person lived is family history, not an address: the locality stays.
    # Explicit address events, and every residence of a living or unknown person, remain excluded.
    localities = {id(e) for pid, person in (graph.get('people') or {}).items()
                  if isinstance(person, dict) and dead(pid)
                  for e in person.get('events') or []
                  if isinstance(e, dict) and {e.get('type'), e.get('tag')} & {'residence', 'RESI'}
                  and not {e.get('type'), e.get('tag')} & {'address', 'ADDR'}}

    def excluded(node, key):
        omit = exclude(node, key)
        if omit and disclosed is not None and (key == 'records' or node.get('record')
                or node.get('kind') == 'document-scan'):
            paper = node.get('_paper', {})
            ref = node.get('record') or paper.get('id') or node.get('id') or node.get('asset')
            if not ref:
                ref = next(strings([node.get('title'), node.get('caption')]), '<unlinked document>')[:120]
            disclosed.withhold(instance, ref, node, paper)
        return omit

    def exclude(node, key):
        if withdrawals and key not in {'facts', 'retiredFacts', 'events', 'names', 'notes'}:
            if withdrawals.blocks_document(node) or (key == 'truth' and withdrawals.linked(node.get('record'))):
                return True
        if node.get('kind') == 'keepsake':
            original = node.get('orig', {})
            if excluded(original, 'picture') or (not host_private and (
                    node.get('family_only') or original.get('record') and unsafe_document(node, 'image'))):
                return True
        if key == 'do' and (assembly := node.get('assembly')):
            from familiar.feeds.assembly import images

            return any(excluded(image, 'picture') for image in images(assembly))
        if key == 'truth' and ('asset', node.get('record')) in withheld:
            return True
        if any(node.get(k) in blocked_assets for k in ('asset', 'full', 'originalAsset', 'url')
               if isinstance(node.get(k), str)):
            return True
        pair = node.get('ours') or node
        if blocked_assets and isinstance(pair, dict) and pair.get('kind') == 'photo-restoration' and any(
                image.get('asset') in blocked_assets
                for image in [pair.get('orig') or {}, *pair.get('versions', [])]):
            return True
        if event_kind(node) == 'address':
            if id(node) in localities:
                return False
            addresses.update(str(node[k]) for k in ('place', 'value', 'text', 'note') if node.get(k))
            return True
        treatment = node if node.get('kind') == 'photo-treatment' else node.get('ours', {})
        if not host_private and treatment.get('kind') == 'photo-treatment':
            resolved = closure(instance, node, shape='image', people=known)
            if any(not dead(p) for p in resolved.people):
                return True
        if not host_private and key in image_fields:
            if node.get('family_only'):
                return True
            resolved = closure(instance, node, shape='image', people=known)
            if any(not dead(p) for p in resolved.people):
                return True
        if key == 'notes' and cites_withheld(node):
            return True
        if key in {'facts', 'retiredFacts'} and node.get('record'):
            if withdrawals and withdrawals.blocks_document(node):
                return False
            return unsafe_document(node, 'fact')
        if key == 'records' or node.get('kind') == 'document-scan' or (key in image_fields and (
                node.get('record') or node.get('_image_records') or node.get('photo') is False)):
            return unsafe_document(node, 'document' if key == 'records' else 'image')
        return False

    @cache
    def withheld_source(ref, *, reviewed_citation=False):
        if withdrawals and withdrawals.linked(ref):
            return True
        if blocked_id(ref) or ref in blocked_assets:
            return True
        if ref in dropped_sources:
            return not reviewed_citation or unsafe_document(sources[ref], 'source', reviewed_citation=True)
        return (ref not in sources and record_path(instance, ref).is_file()
                and unsafe_document({'record': ref}, 'source', reviewed_citation=reviewed_citation))

    if 'feeds' in graph:
        from functools import partial
        from .narrative import restrict_feed

        graph['feeds'] = [restrict_feed(instance, feed, host_private=host_private, omissions=omissions,
                                        withheld=partial(withheld_source, reviewed_citation=feed.get('id') in whole_feeds))
                          for feed in graph['feeds']]
    if atlas := graph.get('worldMap'):
        from familiar.reader.experiences import project_world
        graph['worldMap'] = project_world(atlas, graph['people'], host_private=host_private, dead=dead,
                                          withheld=withheld_source)
    if amendments and instance.path('amendments').is_dir():
        from familiar.tree.amendments import apply
        from .memory_visibility import require_displayable, select
        memory = select(instance)
        tellings = {row['id'] for _, telling in memory[0] for row in [telling, *telling.get('items', [])]}

        def safe_source(sid):
            if withdrawals and withdrawals.linked(sid):
                return False
            if blocked_id(sid) or sid in memory[1]:
                return False
            if record_path(instance, sid).is_file():
                return not unsafe_document({'record': sid}, 'source')
            return sid in tellings or sid in graph['sources'] and sid not in dropped_sources

        def visible(row):
            if (not host_private and not dead(row['person'])) or not all(safe_source(s) for s in (row['original']['source'], *row.get('sources', []))):
                return False
            try:
                require_displayable(instance, row, selection=memory)
            except ValueError:
                return False
            return all(safe_text(s) == s for s in strings([row['original']['text'], row['basis'], row['value']]))

        apply(instance, graph, visible=visible, shown=host_private)
    for sid in dropped_sources:
        graph['sources'][sid] = {k: v for k, v in graph['sources'][sid].items()
                                 if k in {'id', 'kind', '_research_trace'}}
    for sid in removed_sources:
        del graph['sources'][sid]
    if feeds_only:
        # The rest of the graph still contributes private address strings to
        # the feed scan. Its prose is discarded, so skip quotation rewriting.
        # One walk per fixed set of inputs meets every refusal; later feeds revisit only the rows with an address.
        from .gate import shared
        tree = {key: value for key, value in graph.items() if key != 'feeds'}
        seen = shared(instance, 'tree-walk', lambda: {'rows': _address_rows(tree), 'walked': False})
        if seen['walked']:
            tree = {key: {k: tree[key][k] for k in rows} if isinstance(tree[key], dict) else [tree[key][n] for n in rows]
                    for key, rows in seen['rows'].items()}
        seen['walked'] = True
        for key, value in tree.items():
            if (key.casefold() not in {'address', 'addr', 'адрес'}
                    and (not isinstance(value, dict) or not excluded(value, key))):
                walk(value, key, rewrite=False)
        graph = {'feeds': walk(graph['feeds'], 'feeds')}
    else:
        graph = walk(graph)
    if not host_private:
        for feed in graph.get('feeds', []):
            if 'sign_at' not in feed:
                continue
            placements = [feed.get('poster', {}), *(image for chapter in feed['chapters']
                          for image in chapter.get('keepsakes', []))]
            if not dead(feed['sign_at']):
                for image in placements:
                    image.pop('sign', None)
            if not any(image.get('sign') for image in placements):
                feed.pop('sign_at')
    if disclosed is not None:
        disclosed.published_literals.update(paper_text({'read': list(literal_readings.values())}))
    from familiar.reader.experiences import protect_game_media
    protect_game_media(graph, host_private=host_private)
    if not addresses:
        return graph
    longest_first = sorted(addresses, key=len, reverse=True)

    def redact(node):
        if isinstance(node, dict):
            return {k: redact(v) for k, v in node.items()}
        if isinstance(node, list):
            return [redact(v) for v in node]
        if isinstance(node, str):
            for address in longest_first:
                node = node.replace(address, '')
        return node
    return redact(graph)


def media_omissions(instance, feeds):
    """Report chapter media and games omitted from the outside projection."""
    from familiar.checks.engine import _known_people, life_status, load
    from familiar.tree.contributions import _clone
    from familiar.reader.experiences import play
    from .subjects import attribute_documents, attributed_tree, closure, historical_subjects
    graph, state = attributed_tree(instance, lambda: edition_tree(instance), None)
    graph['feeds'] = copy.deepcopy(feeds)
    play(instance, graph)
    withheld = attribute_documents(instance, graph, state=state)
    known, privacy = _known_people(instance), load(instance.path('privacy'), {})
    rows = []
    shown = private_graph(instance, _clone(graph), host_private=False, withheld=withheld, feeds_only=True)
    for feed, visible_feed in zip(graph['feeds'], shown['feeds']):
        def chapter_media(chapter, visible, cid):
            for field in ('records', 'picture', 'figures', 'keepsakes'):
                items = chapter.get(field, [])
                items = items if isinstance(items, list) else [items]
                kept = visible.get(field, [])
                kept = kept if isinstance(kept, list) else [kept]
                for index, item in enumerate(items):
                    if not item or any(all(item.get(k) == v.get(k) for k in ('asset', 'record', 'subjects', 'ours')) for v in kept):
                        continue
                    resolved = closure(instance, item, shape='document' if field == 'records' else 'image', people=known)
                    historical = historical_subjects(instance, resolved.records.values(), known)
                    subjects = [known[p].get('name', p) + ' (' + status + ')'
                                for p in sorted(resolved.people - historical)
                                if (status := life_status(known[p], privacy)) != 'dead']
                    rows.append({'feed': feed['id'], 'chapter': cid, 'view': 'outside',
                        'field': field, 'item': item.get('record') or item.get('asset') or str(index + 1),
                        'label': item.get('title') or item.get('caption') or str(index + 1),
                        'reason': ', '.join(subjects) or 'protected document or undeclared subjects',
                        'action': 'document' if field == 'records' or resolved.records else 'picture'})
            truth = chapter.get('game', {}).get('truth', {}).get('record')
            if truth and truth != visible.get('game', {}).get('truth', {}).get('record'):
                cause = next((r for r in reversed(rows)
                              if r['feed'] == feed['id'] and r['chapter'] == cid), {})
                rows.append(dict(cause, feed=feed['id'], chapter=cid, view='outside',
                                 field='game', item=truth, label=cause.get('label', truth), reason=cause.get('reason', 'withheld document'), action='document'))
            for index, extra in enumerate(chapter.get('extras', [])):
                chapter_media(extra, visible.get('extras', [])[index] if index < len(visible.get('extras', [])) else {}, cid)
        for chapter, visible in zip(feed.get('chapters', []), visible_feed.get('chapters', [])):
            chapter_media(chapter, visible, chapter['id'])
    return rows


def scan_assets(instance, value, *, errors=None, seen=None):
    """Check each reachable URL once; collect failures without granting publication."""
    from .writer import check_media
    collected = [] if errors is None else errors
    seen = set() if seen is None else seen
    def walk(node, field=None):
        if isinstance(node, dict):
            for key, child in node.items():
                if field == 'namePresentation' and key == 'full':
                    continue  # This field contains the person's full name.
                if key in {'asset', 'full', 'cover', 'orig', 'originalAsset'} and isinstance(child, str) and child and child not in seen:
                    seen.add(child)
                    try:
                        path = instance.media_file(child)
                        if path is None:
                            raise ValueError('missing projected media')
                        check_media(path, child)
                    except (ValueError, OSError) as exc:
                        collected.append({'location': child, 'message': str(exc)})
                else:
                    walk(child, key)
        elif isinstance(node, list):
            for child in node:
                walk(child, field)
    walk(value)
    if errors is None and collected:
        raise ValueError(f'{len(collected)} asset violations:\n' + '\n'.join(
            f'{row["location"]}: {row["message"]}' for row in collected))


_SEAL = object()


class Publication:
    """Opaque serialized capability. Only the gate constructs one; callers get copies."""
    def __init__(self, seal, inputs, files, data, verdict, manifest=None, guest_scans=None, guest_anchors=None):
        if seal is not _SEAL:
            raise TypeError('Publication is constructed by the family gate')
        self.inputs = copy.deepcopy(inputs)
        self.__guest_scans = guest_scans
        self.__guest_anchors = dict(guest_anchors or {})
        self.__files = dict(files)
        self.__data = copy.deepcopy(data)
        self.verdict = copy.deepcopy(verdict)
        self.__working = verdict.get('state') == 'working'
        self.__host_private = verdict.get('state') == 'host-private'
        self.__host_feedback = (manifest or {}).get('kind') == 'host'
        self.manifest = copy.deepcopy(manifest or {})
        self.__digest = hashlib.sha256(json.dumps(self.inputs, sort_keys=True).encode()).hexdigest()

    def data(self):
        return copy.deepcopy(self.__data)

    def files(self):
        return dict(self.__files)

    def guest_anchors(self):
        return dict(self.__guest_anchors)

    @property
    def working(self):
        return self.__working

    @property
    def host_private(self):
        return self.__host_private

    def check(self, instance):
        from .writer import display_instance, fingerprints, host_instance
        if self.__host_private:
            instance = display_instance(instance)
        elif self.__host_feedback:
            instance = host_instance(instance)
        if self.__digest != hashlib.sha256(json.dumps(self.inputs, sort_keys=True).encode()).hexdigest() or self.inputs != fingerprints(instance, guest_scans=self.__guest_scans):
            raise ValueError('family inputs changed before publication')


def _seal(inputs, files, data, verdict, manifest=None, **options):
    return Publication(_SEAL, inputs, files, data, verdict, manifest, **options)
