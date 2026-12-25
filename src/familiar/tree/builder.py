# START_MODULE_CONTRACT: MOD-TREE-BUILDER
# PURPOSE: Build the evidence graph exclusively from the declared family instance inputs.
# PRD_REF: docs/PRD.md#TRUST
# INVARIANTS:
# - package languages and presentation come from instance metadata [review: engine lead]
# - an isolated snapshot and an empty family need no research files [review: engine lead]
# - consumers may enrich cards before one identity pass [review: engine lead]
# - the private working view retains living data beside unfinished publications [review: engine lead]
# - cheap normalization is recomputed before global identity and relationship checks; it requires no per-person cache files [review: engine lead]
# - snapshot and contribution person notes normalize to objects before checks and publication [review: engine lead]
# - no working or reader graph is returned when a contribution was rejected [review: engine lead]
# - one reference index includes active people and resolves every merged id to its successor [review: engine lead]
# - a checked transaction can project the working view from its pinned snapshot [review: engine lead]
# - research name lookups resolve identities without computing reader presentation or life assessments [review: engine lead]
# - evidence and the separate associations file both contribute links to the graph [review: engine lead]
# CHANGES_WITH:
# - MOD-PUBLICATION (declared reader surfaces and default-deny policy)
# - MOD-FAMILY-WRITER (the sole filesystem and generation boundary)
# - docs/PRD.md#INSTANCE
# - MOD-TREE-LIFE (independent participant and post-identity assessment)
# - MOD-INSTANCE-RESEARCH-FORMS (evidence container)
# - MOD-TREE-CONTRIBUTIONS (declaration owner paths)
# - MOD-TREE-SURNAMES (reversible clan display after identity resolution)
# - MOD-TREE-READER-NAMES (persisted reader forms after identity and clan resolution)
# - MOD-TREE-AMENDMENTS (working readings after the life assessment)
# :END_MODULE_CONTRACT
import copy
import json

from .identities import _apply_identities


def read_json(path, default=None):
    from familiar.instance.gate import file_text
    from familiar.instance.subjects import normalized_json
    try:
        return normalized_json(file_text(path, 'utf-8-sig'))
    except FileNotFoundError:
        return default


def people_index(graph):
    """Working people, including immutable references to explicitly merged cards."""
    people = graph['people']
    return people | {alias: people[target] for alias, target in graph.get('identityAliases', {}).items()}


def _associations(path, declared):
    separate = read_json(path, [])
    if not isinstance(separate, list) or not all(isinstance(row, dict) for row in separate):
        raise ValueError(f'{path}: expected a list of association objects')
    merged = list(declared)
    if not separate:
        return merged
    by_id = {row['id']: row for row in declared if row.get('id')}
    for index, row in enumerate(separate):
        if not all(isinstance(row.get(key), str) and row[key].strip() for key in ('from', 'to', 'type')):
            raise ValueError(f'{path}: association {index + 1} needs from, to and type')
        key = row.get('id')
        if key is not None and (not isinstance(key, str) or not key.strip()):
            raise ValueError(f'{path}: association {index + 1} needs a nonempty string id')
        if key and key in by_id and row != by_id[key]:
            raise ValueError(f'{path}: association {key!r} has two different declarations; keep one form')
        if row not in merged:
            merged.append(row)
            if key:
                by_id[key] = row
    return merged


def _snapshot_graph(instance, raw, *, apply_identity=True):
    """Canonical attributed snapshots retain names/events while adapting UI keys."""
    if not isinstance(raw, dict):
        raise TypeError('snapshot must use the people[] object form')
    from .contributions import _clone
    people = {}
    for p in _clone(raw.get('people', [])):
        p['name'] = p.get('name') or next((n.get('display') or ' '.join(filter(None, [n.get('given'), n.get('patronymic'), n.get('surname')]))
                          for n in p.get('names', []) if n), '')
        p.setdefault('facts', [])
        for event in p.get('events', []):
            event.setdefault('tag', {'birth': 'BIRT', 'death': 'DEAT', 'marriage': 'MARR'}.get(event.get('type'), event.get('type', '')))
        people[p['id']] = p
    from familiar.instance.research_forms import require_container
    evidence = require_container(instance.path('evidence'), read_json(instance.path('evidence'), {}), form='evidence')
    sources = {s['id']: s for s in evidence.get('sources', [])}
    edges, associations = [], []
    for e in _clone(evidence.get('edges', [])):
        if e.get('type') == 'parent':
            e.update(parent=e['from'], child=e['to'])
            e.setdefault('status', {'same': 'verified', 'probable': 'hypothesis', 'possible': 'hypothesis'}.get(e.get('confidence'), 'hypothesis'))
            edges.append(e)
        elif 'child' in e and 'parent' in e:
            edges.append(e)
        else:
            associations.append(e)
    associations = _associations(instance.path('associations'), evidence.get('associations', associations))
    graph = {'people': people, 'sources': sources, 'edges': edges, 'associations': associations, 'research': {}}
    for key in ('root', 'cardStatuses'):
        if key in evidence: graph[key] = copy.deepcopy(evidence[key])
    if raw.get('identityAliases'): graph['identityAliases'] = copy.deepcopy(raw['identityAliases'])
    graph['families'] = read_json(instance.path('tree_snapshot') / 'families.json', {'families': []})['families']
    graph['_snapshotPeople'] = set(people)
    if not evidence.get('edges'):
        for family in graph['families']:
            for child in family.get('children', []):
                for role in ('husband', 'wife'):
                    parent = family.get(role)
                    if child in people and parent in people:
                        edges.append({'child': child, 'parent': parent, 'type': 'parent',
                                      'from': parent, 'to': child, 'status': family.get('status', 'export'),
                                      'sources': family.get('provenance', []),
                                      **{k: family[k] for k in ('weight', 'identity', 'derived', 'basis') if k in family}})
    # Existing snapshot relationships must exist before a contribution can decide them.
    from familiar.instance.gate import files_under
    from familiar.tree.contributions import _merge_contributions
    _merge_contributions(instance.path('contributions'), people, edges, sources, graph['research'], instance.root,
                        languages=instance.languages, families=graph['families'],
                        record_ids={p.stem for p in files_under(instance.path('records')) if p.suffix.lower() == '.json'},
                        evidence_path=instance.path('evidence'), locate=instance.local)
    for person in people.values():
        if isinstance(person.get('notes'), list):
            person['notes'] = [{'text': note} if isinstance(note, str) else note for note in person['notes']]
    return _apply_identities(graph, read_json(instance.path('identity_decisions'), {})) if apply_identity else graph


def merged_snapshot(instance, raw):
    """The snapshot with its contributions, merged once per fixed set of inputs; clone it before changing it."""
    return shared(instance, 'merged-snapshot', lambda: _snapshot_graph(instance, raw, apply_identity=False))


def _build_pre_identity(instance):
    """Canonical attributed forms, before one explicit identity pass."""
    raw = read_json(instance.path("tree_snapshot") / "people.json", {"people": []})
    if not isinstance(raw, dict) or not isinstance(raw.get('people'), list):
        raise TypeError('snapshot must use the people[] object form')
    graph = merged_snapshot(instance, raw)
    errors = graph['research']['contributions']['errors']
    if waiting := graph['research']['contributions'].get('quarantine'):
        # Waiting for another wave's commit is quarantine; a package the tree showed before is never quietly lost.
        from familiar.instance.validation import applied_before
        shown = applied_before(instance)
        errors = errors + [e for e in waiting if e['file'] in shown]
    if errors:
        raise ValueError('Contributions were not applied: ' + '; '.join(
            error['file'] + ': ' + error['error'] for error in errors))
    return graph


def _working_data(instance):
    from .contributions import _clone
    return _clone(shared(instance, 'pre-identity-graph', lambda: _build_pre_identity(instance)))


def _build(instance, *, enrich=None, family_display=False):
    data = _working_data(instance)
    life = copy.deepcopy(data) if enrich is not None else data
    if enrich is not None:
        # In-place presentation enrichment is inside the publication snapshot;
        # it never returns an unprojected graph to the external consumer.
        enrich(data)
        from familiar.instance.gate import require_assertions
        require_assertions(data)
    metadata = read_json(instance.path("tree_metadata"), {})
    if metadata.get('root') in data['people']:
        data['root'] = metadata['root']
    from .life import _assess
    decisions = read_json(instance.path("identity_decisions"), {})
    labels = metadata.get("labels", {})
    if decisions.get('merges'):
        _assess(instance, life, family_display=family_display)
    assessed = _assess(instance, _apply_identities(life, decisions, labels=labels), family_display=family_display)
    result = assessed if enrich is None else _apply_identities(data, decisions, labels=labels)
    if enrich is not None:
        for pid, person in result['people'].items():
            person['life_assessment'] = assessed['people'].get(pid, {}).get('life_assessment', {'status': 'unknown'})
    if metadata.get('narrator'):
        narrator = result.get('identityAliases', {}).get(metadata['narrator'], metadata['narrator'])
        if narrator in result['people']:
            result['narrator'] = narrator
            result['defaultViewer'] = narrator
    from .surnames import apply
    apply(instance, result, metadata)
    if enrich is None:
        from .reader_names import apply as reader_names
        reader_names(instance, result, metadata)
    return result


from familiar.instance.gate import boundary, shared


@boundary('research')
def research_graph(instance):
    """Working people, names and relations for private research lookup."""
    def resolve():
        metadata = read_json(instance.path('tree_metadata'), {})
        data = _working_data(instance)
        if metadata.get('root') in data['people']:
            data['root'] = metadata['root']
        return _apply_identities(data, read_json(instance.path('identity_decisions'), {}), labels=metadata.get('labels'))

    return shared(instance, 'research-identity-graph', resolve)


def read_graph(instance, *, family_display=False):
    """A read-only graph shared by consumers of one fixed set of family inputs."""
    return shared(instance, ('read-graph', family_display), lambda: _build(instance, family_display=family_display))


@boundary('tree-view')
def build(instance, *, enrich=None, view='reader'):
    """Build a reader projection, or the private full graph with view='working'.

    The callback mutates presentation in place, without writing family files.
    Reader fields remain subject to the declared projection and trust checks.
    A working graph never carries a clean/reviewed publication state.
    """
    if view == 'working':
        from familiar.instance.writer import snapshot
        with snapshot(instance) as (active, inputs):
            graph = _working_view(active, enrich=enrich)
        from familiar.instance.writer import fingerprints
        if inputs != fingerprints(instance):
            raise ValueError('family inputs changed during working tree build')
        return graph
    if view != 'reader':
        raise ValueError('tree view must be working or reader')
    from familiar.instance.gate import publication
    return publication(instance, 'tree', tree_enrich=enrich).data()


def _working_view(instance, *, enrich=None):
    """Project the working tree from an already pinned family snapshot."""
    from familiar.instance.gate import require_assertions
    from .amendments import apply

    graph = _build(instance, enrich=enrich)
    apply(instance, graph)
    require_assertions(graph)
    return graph


@boundary('tree-view')
def save(instance, out, *, view='reader'):
    from familiar.instance.gate import publication
    from familiar.instance.writer import fingerprints, publish, save_working
    if view == 'working':
        before = fingerprints(instance)
        return save_working(instance, out, build(instance, view='working'), before)
    if view != 'reader':
        raise ValueError('tree view must be working or reader')
    publish(instance, out, publication(instance, 'tree'))
