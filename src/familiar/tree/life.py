# START_MODULE_CONTRACT: MOD-TREE-LIFE
# PURPOSE: Assess life status consistently from attributed events and reversible family decisions.
# PRD_REF: docs/PRD.md#TRUST
# INVARIANTS:
# - tentative relatives cannot use the shorter home age horizon [review: engine lead]
# - each original card in a public merge must independently qualify as deceased; a retained alias id can use the active card's dated age bound [test: tests/gate/test_data_guarantees.py::test_only_recorded_events_open_a_card]
# - a chronological conflict in a public merge can retain the deceased status when both dated versions are beyond the horizon [test: tests/gate/test_data_guarantees.py::test_only_recorded_events_open_a_card]
# - protective declarations follow the successor; a public death decision applies only to its original person [review: engine lead]
# - unknown status remains protected and revoking a death decision restores protection [review: engine lead]
# - card estimates, proposed events and identity guesses cannot establish death [review: engine lead]
# - only adopted canonical records bound birth; collector drafts and hypothetical attributions never do [review: engine lead]
# - a paper's date applies only to its written participants; a citation does not establish participation [test: tests/gate/test_data_guarantees.py::test_only_recorded_events_open_a_card]
# - structured dates on verified personal facts, recorded events and named acts can bound birth [test: tests/gate/test_data_guarantees.py::test_only_recorded_events_open_a_card]
# - the family age horizon applies to inferred status; explicit living or unknown decisions and life conflicts stay protected [review: engine lead]
# - a stored living flag yields to one's own recorded death or birth more than 110 years ago [review: engine lead]
# - outside the family a person's own recorded birth, stated age, or witnessed dated participation can bound birth [test: tests/gate/test_data_guarantees.py::test_only_recorded_events_open_a_card]
# - a child's recorded birth can date a parent across a verified link; a baptism can do so when the act supports both roles [test: tests/gate/test_data_guarantees.py::test_only_recorded_events_open_a_card]
# - a recorded parent's death or mother's birth can bound an undated child across an adopted parent link [test: tests/gate/test_data_guarantees.py::test_only_recorded_events_open_a_card]
# - a direct death attestation or an explicit death decision in scope can establish death independently of age [review: engine lead]
# - an unscoped death decision keeps its family view and cannot itself open a public card [test: tests/gate/test_data_guarantees.py::test_life_decision_scope]
# CHANGES_WITH:
# - MOD-RULES-SETTINGS-DATA (privacy.living_years and privacy.family_years)
# - MOD-INSTANCE-VALIDATION (privacy.life_decisions)
# - MOD-CHECKS-ENGINE (life_status)
# - MOD-PUBLICATION (reader flags reflect the effective assessment)
# :END_MODULE_CONTRACT
"""Assess life for the audience that will use it. At home and on the signed-in
family desk, adopted readings, family memory, imported relationships and combined
cards can establish an age bound. Outside, an in-scope death attestation, a
person's own dated evidence or a child's birth with a verified link can establish
death. Separate original cards in a merge retain their independent assessments.
At home a decision on the combined card can account for undated aliases. The public
reader, tree and feeds use the outside assessment and strip its metadata before delivery.
"""
import copy
import re
from datetime import date


def _years(value):
    return [int(y) for y in re.findall(r'\b(?:1\d{3}|20\d{2})\b', str(value))]


def _birth_bounds(value):
    years = _years(value)
    if not years:
        return None
    text = str(value).casefold()
    lower, upper = min(years), max(years)
    if re.search(r'\b(aft|after|после)\b|>', text):
        upper = date.today().year
    elif re.search(r'\b(bef|before|до)\b|<', text):
        lower = 0
    elif re.search(r'\b(abt|about|circa|около|ок)\b|[~≈?]', text):
        lower, upper = lower - 5, upper + 5
    return lower, upper


def explicit_alive(person):
    return (person.get('living') is True and person.get('life_origin') != 'gedcom'
            and not str(person.get('living_basis', '')).casefold().startswith('precaution:'))


def decision_scope(decision):
    # Legacy death decisions can be age judgements. Only the author knows the
    # intended scope of their written basis. Protective declarations travel.
    if decision['status'] != 'dead':
        return 'everywhere'
    return 'everywhere' if decision.get('scope') == 'everywhere' else 'home'


def attributed_link(row):
    """Whether a relationship can own a citation."""
    status = row.get('status', 'export')
    if status not in {'export', 'verified', 'hypothesis', 'possible', 'probable', 'accepted', 'confirmed'} or row.get('identity'):
        return False
    weight = row.get('weight')
    if weight is None:
        return status in {'export', 'verified', 'accepted', 'confirmed'} and not row.get('derived')
    return type(weight) in (float, int) and .30 <= weight <= 1


UNCERTAIN = {'hypothesis', 'possible', 'probable', 'unknown', 'rejected', 'candidate', 'hearsay',
             'unverified', 'conflict', 'disproved', 'declined', 'proposed', 'draft', 'inferred', 'estimated'}


def recorded(row):
    if re.match(r'\s*(?:EST|CAL|estimated|calculated)\b', str(row.get('date', '')), re.I):
        return False
    weight = row.get('weight')
    if weight is not None and not (type(weight) in (float, int) and .5 <= weight <= 1):
        return False
    return (not any(row.get(k) in UNCERTAIN for k in ('status', 'confidence', 'testimony'))
            and not any(row.get(key) for key in ('derived', 'identity', 'amendment', 'inferred', 'estimated', 'guess'))
            and not (row.get('approximate') and row.get('status') not in {'verified', 'export', 'reported'}))


def _own_death(event):
    # A bare imported DEAT tag can be empty or explicitly negative.
    return (event.get('type') == 'death' and event.get('role', 'deceased') == 'deceased'
            and str(event.get('value', '')).strip().casefold() not in {'n', 'no', 'false'}
            and recorded(event))


def living_flag_conflict(person, *, today=None, births=None, death=False):
    if person.get('living') is not True:
        return None
    events = person.get('events', [])
    if death or any(_own_death(e) and (e.get('date') or e.get('provenance')
                    or str(e.get('value', '')).strip().casefold() == 'y') for e in events):
        return 'recorded death'
    if births is None:
        births = [e.get('date') for e in events if e.get('type') == 'birth' and recorded(e)]
    dates = [value for value in births if _birth_bounds(value)]
    if dates and all(_birth_reaches_horizon(value, today or date.today(), 110, strict=True) for value in dates):
        return 'recorded birth more than 110 years ago'
    return None


def relation_people(row):
    members = {row[k] for k in ('parent', 'child', 'from', 'to', 'husband', 'wife') if row.get(k)}
    if not (row.get('history') and row.get('husband') and row.get('wife')):
        members.update(row.get('children', ()))
    return members


def _family_record_bounds(instance, graph):
    """Date the family’s own reading, including adopted memory and older record forms."""
    from familiar.instance.subjects import recorded_match

    bounds, deaths, births, child_dates, family_only = {}, {}, {}, {}, {}
    aliases = graph.get('identityAliases', {})
    adult = {'father', 'mother', 'parent', 'godfather', 'godmother', 'godparent', 'adult-witness',
             'spouse', 'husband', 'wife', 'bride', 'groom'}
    child = {'child', 'son', 'daughter', 'baptized', 'baptised', 'infant'}
    present = {'subject', 'named', 'signer', 'witness', 'participant', 'household-member'}

    def add(pid, role, when, *, event_type=None, direct_event=False, home_only=False):
        pid = aliases.get(pid, pid)
        interval = _birth_bounds(when)
        if pid not in graph['people'] or not interval:
            return
        if role == 'deceased':
            deaths.setdefault(pid, []).append(when)
        elif role not in adult | child | present:
            return
        upper = interval[1] - (12 if role in adult else 0)
        (family_only if home_only else bounds).setdefault(pid, []).append(upper)
        if event_type == 'birth' and role in child:
            births.setdefault(pid, []).append(when)
        if direct_event or (event_type == 'baptism' and role in child):
            child_dates[pid] = min(child_dates.get(pid, upper), upper)

    for pid, person in graph['people'].items():
        for event in person.get('events', []):
            kind = event.get('type')
            if kind == 'birth' or not recorded(event):
                continue
            role = event.get('role', {'baptism': 'baptized', 'marriage': 'spouse', 'residence': 'subject',
                                      'occupation': 'subject', 'service': 'participant', 'death': 'named'}.get(kind, ''))
            add(pid, role, event.get('date', ''), direct_event=True)
    for record in _adopted_records(instance):
        # A subject on an event is dated by that event. Record-level subjects may
        # use a record date, or its single event date, never a fetching/book date.
        events = record.get('events', [])
        when = record.get('date', '')
        match = record.get('match') or {}
        single = events[0] if len(events) == 1 and recorded(events[0]) else {}
        roles = {'birth': child | {'father', 'mother', 'parent'},
                 'baptism': child | {'father', 'mother', 'parent', 'godfather', 'godmother', 'godparent'},
                 'marriage': {'spouse', 'husband', 'wife', 'bride', 'groom'}, 'death': {'deceased'}}
        single_kind = single.get('type')
        if single_kind == 'other' and any(a.get('event') == 'marriage' and a.get('date') == single.get('date')
                                           for a in record.get('acts', [])):
            single_kind = 'marriage'
        for node, dated in [(record, when), *((e, e.get('date', '')) for e in events if recorded(e))]:
            for subject in node.get('subjects', []):
                if isinstance(subject, str):
                    add(subject, 'named', record.get('date') if node is record else dated)
                elif isinstance(subject, dict) and recorded(subject):
                    role = subject.get('role', 'named')
                    if role == 'witness' and subject.get('adult') is True:
                        role = 'adult-witness'
                    own_event = node is record and not dated and (
                        role in roles.get(single_kind, ()) or role == 'adult-witness')
                    add(subject.get('person'), role, dated or (single.get('date') if own_event else None),
                        event_type=single.get('type') if own_event else node.get('type'))
        for relative in record.get('relatives', []):
            if isinstance(relative, dict) and recorded(relative):
                role = relative.get('role', 'named')
                add(relative.get('id'), role if role in adult | child | present else 'named', when)
        for subjects in record.get('field_subjects', {}).values():
            for pid in subjects:
                add(pid, 'named', when)
        listed = record.get('people', {})
        for pid in listed.values() if isinstance(listed, dict) else listed or []:
            if isinstance(pid, str):
                add(pid, 'named', record.get('date'))
        primary = record.get('person', {})
        pid = primary.get('id') if isinstance(primary, dict) else primary
        if not pid:
            pid = recorded_match(record)
        if not recorded(match) or isinstance(primary, dict) and not recorded(primary):
            pid = None
        add(pid, 'named', record.get('date', ''))
        named_roles = {s.get('role') for s in record.get('subjects', []) if isinstance(s, dict) and s.get('person') == pid}
        for event in events:
            if not event.get('subjects') and recorded(event):
                role = {'birth': 'child', 'baptism': 'baptized', 'marriage': 'spouse', 'death': 'deceased'}.get(event.get('type'))
                if not named_roles or role in named_roles or role == 'child' and named_roles & child:
                    add(pid, role, event.get('date', ''), event_type=event.get('type'))
    for family in graph.get('families', []):
        if attributed_link(family):
            for event in family.get('events', []):
                if event.get('type') == 'marriage' and recorded(event):
                    for partner in ('husband', 'wife'):
                        add(family.get(partner), 'spouse', event.get('date', ''), direct_event=True,
                            home_only=not recorded(family))
    # Each independently dated appearance bounds this person's birth.
    return ({pid: (0, min(values), 'record') for pid, values in bounds.items()}, deaths, births, child_dates,
            {pid: min(values) for pid, values in family_only.items()})


def _family_life_link(row):
    return attributed_link(row) and (recorded(row) or row.get('weight') is None)


def _family_bounds(instance, graph):
    record_bounds, deaths, birth_readings, child_dates, home_bounds = _family_record_bounds(instance, graph)
    people = graph['people']
    bounds = {}
    for pid, person in people.items():
        dates = birth_readings.setdefault(pid, [])
        dates.extend(e.get('date', '') for e in person.get('events', []) if e.get('type') == 'birth' and recorded(e))
        intervals = [interval for value in dates if (interval := _birth_bounds(value))]
        if intervals:
            bounds[pid] = (min(b[0] for b in intervals), max(b[1] for b in intervals), 'birth')
    birth_years = {pid: value[1] for pid, value in bounds.items()}
    # A recorded birth wins over another event or a baptism. General paper
    # dates belong only to the paper's participants.
    child_dates.update(birth_years)

    def parent_bound(parent, child, link):
        if parent in people and child in child_dates:
            upper = child_dates[child] - 12
            # A later recorded birth of the parent contradicts the link.
            if birth_years.get(parent, 0) > upper:
                return
            if not recorded(link):
                home_bounds[parent] = min(home_bounds.get(parent, upper), upper)
            elif parent not in record_bounds or upper < record_bounds[parent][1]:
                record_bounds[parent] = (0, upper, 'child')

    for edge in graph.get('edges', []):
        if _family_life_link(edge):
            parent_bound(edge.get('parent'), edge.get('child'), edge)
    for family in graph.get('families', []):
        if _family_life_link(family):
            for child in relation_people(family).intersection(family.get('children', [])):
                parent_bound(family.get('husband'), child, family)
                parent_bound(family.get('wife'), child, family)
    for pid, interval in record_bounds.items():
        if pid not in bounds:
            bounds[pid] = interval
    return bounds, deaths, birth_readings, home_bounds


def _parent_act_bounds(graph, act_subjects, births):
    """Recover a witnessed parent role from the older split evidence form."""
    sources = graph.get('sources', {})
    roles = {'birth': {'child', 'son', 'daughter', 'infant'},
             'baptism': {'baptized', 'baptised', 'child', 'infant'}}
    for edge in graph.get('edges', []):
        if edge.get('type') != 'parent' or edge.get('status') not in {'verified', 'accepted', 'confirmed'} or not recorded(edge):
            continue
        parent, child = edge.get('parent'), edge.get('child')
        if parent == child or parent not in graph['people'] or child not in graph['people']:
            continue
        acts = {sid for sid in edge.get('sources', [])
                if (source := sources.get(sid, {})).get('kind') == 'archive-record'
                and {parent, child} <= act_subjects.get(source.get('record'), set())}
        if not acts:
            continue
        youngest = max((_birth_bounds(value)[1] for value in births.get(child, ())), default=0)
        for event in graph['people'][child].get('events', []):
            kind = event.get('type')
            if (kind not in roles or 'role' in event and event['role'] not in roles[kind]
                    or not recorded(event) or not acts.intersection(event.get('provenance') or ())):
                continue
            if (interval := _birth_bounds(event.get('date', ''))) and youngest <= interval[1]:
                yield parent, interval[1]


def _adopted_records(instance, *, accepts=recorded):
    # Life assessment uses recorded evidence. A display can also admit an attributed candidate.
    from familiar.checks.engine import load
    from familiar.instance.display import research_inputs
    from familiar.instance.gate import shared, within
    from familiar.instance.subjects import feedback_record
    from familiar.research.coverage_evidence import RESEARCH_TRACE

    def adopted():
        root = instance.path('records')
        records = (load(path, {}) for path in sorted(research_inputs(instance), key=str) if within(path, root))
        return [record for record in records
                if not feedback_record(record) and record.get('record_role') not in {'analysis', 'catalogue', RESEARCH_TRACE}]

    yield from filter(accepts, shared(instance, 'life-records', adopted))


def _record_bounds(instance, graph):
    """Use attributed roles only; prose, name matches and document metadata are not identity."""
    from familiar.instance.subjects import protected_record, recorded_match
    from .birth_evidence import from_age

    bounds, deaths, births, act_subjects, ages = {}, {}, {}, {}, {}
    people = graph['people']
    aliases = graph.get('identityAliases', {})
    wedding = {'bride', 'groom', 'bride-father', 'bride-mother', 'groom-father', 'groom-mother'}
    marriage = wedding | {'spouse', 'husband', 'wife'}
    adult = marriage | {'father', 'mother', 'parent', 'godfather', 'godmother', 'godparent',
                        'adult-witness'}
    child = {'child', 'son', 'daughter', 'baptized', 'baptised', 'infant'}
    witnesses = {'witness', 'adult-witness', 'signer'}
    present = {'subject', 'participant', 'householder', 'household-member'} | witnesses
    participation = adult | child | present
    event_roles = {
        'birth': 'child', 'baptism': 'baptized', 'marriage': 'spouse', 'residence': 'subject',
        'occupation': 'subject', 'service': 'participant', 'death': 'deceased', 'burial': 'deceased',
    }
    act_roles = {
        'birth': child | {'father', 'mother', 'parent'},
        'baptism': child | {'father', 'mother', 'parent', 'godfather', 'godmother', 'godparent'},
        'marriage': marriage,
        'death': {'deceased'}, 'burial': {'deceased'},
        'census': {'householder', 'household-member', 'participant'},
        'emigration': {'participant'}, 'immigration': {'participant'}, 'military': {'participant'},
    }

    def bound(pid, upper, basis):
        if pid not in bounds or upper < bounds[pid][1]:
            bounds[pid] = (0, upper, basis)

    def age_at(pid, when, age):
        if age is not None and (reading := from_age(when, age)):
            ages[pid] = max(ages.get(pid, 0), reading.bounds[1])

    def add(pid, role, when, *, kind=None, age=None):
        pid = aliases.get(pid, pid)
        interval = _birth_bounds(when)
        if pid not in people or not interval:
            return
        if role == 'deceased' and kind in {'death', 'burial'}:
            deaths.setdefault(pid, []).append(when)
            bound(pid, interval[1], 'dated death')
            age_at(pid, when, age)
        if role in participation:
            bound(pid, interval[1], 'record')
            age_at(pid, when, age)
            if kind == 'birth' and role in child:
                births.setdefault(pid, []).append(when)

    for pid, person in people.items():
        for event in person.get('events', []):
            kind = event.get('type')
            if not (_own_death(event) if kind == 'death' else recorded(event)):
                continue
            add(pid, event.get('role', event_roles.get(kind)), event.get('date', ''), kind=kind, age=event.get('age'))
        for fact in person.get('facts', []):
            if (fact.get('status') in {'verified', 'export'} and fact.get('scope', 'person') == 'person'
                    and fact.get('sources') and recorded(fact)
                    and isinstance(detail := (fact.get('card_details') or {}).get('birth_age'), dict)):
                age_at(pid, detail.get('date'), detail.get('age'))
    for record in _adopted_records(instance):
        if record.get('kind') == 'archive-record' and not protected_record(record):
            subjects = {sid for sid in record.get('subjects', []) if isinstance(sid, str)}
            if len(subjects) >= 2:
                act_subjects[record.get('id')] = subjects
        # A subject on an event is dated by that event. A record-level role
        # belongs to the dated act itself, or to a single compatible event.
        events = record.get('events', [])
        single = events[0] if len(events) == 1 and recorded(events[0]) else {}
        single_roles = act_roles.get(single.get('type'), set())
        if record.get('kind') == 'archive-record' and single.get('type') == 'other':
            # The marriage roles can identify a single archival act with a generic event type.
            single_roles = wedding
        primary = record.get('person')
        named = primary if isinstance(primary, dict) else {}
        pid = primary if isinstance(primary, str) else named.get('id')
        if not recorded(named) or not recorded(record.get('match') or {}):
            pid = None
        pid = pid or recorded_match(record)
        pid = aliases.get(pid, pid)
        if pid in people:
            birth = named.get('birth')
            if isinstance(birth, dict) and recorded(birth):
                add(pid, 'child', birth.get('date'), kind='birth')
            if isinstance(fields := record.get('fields'), dict):
                add(pid, 'child', fields.get('birth'), kind='birth')
                age_at(pid, record.get('date') or fields.get('death') or fields.get('marriage'), fields.get('age'))
        for node in [record, *(e for e in events if recorded(e))]:
            for subject in node.get('subjects', []):
                if not isinstance(subject, dict) or not recorded(subject):
                    continue
                role = subject.get('role')
                act = node
                if node is record and events:
                    if not single or single.get('subjects') or role not in single_roles | witnesses:
                        continue
                    act = single
                add(subject.get('person'), role, act.get('date', ''),
                    kind=act.get('type') or act.get('kind'), age=subject.get('age'))
    for pid, upper in ages.items():
        bound(pid, upper, 'stated age')
    for family in graph.get('families', []):
        if attributed_link(family) and recorded(family):
            for event in family.get('events', []):
                if event.get('type') == 'marriage' and recorded(event):
                    for partner in ('husband', 'wife'):
                        add(family.get(partner), 'spouse', event.get('date', ''), kind='marriage')
    for parent, upper in _parent_act_bounds(graph, act_subjects, births):
        bound(parent, upper, "child's act")
    birth_years = {pid: max(_birth_bounds(value)[1] for value in values) for pid, values in births.items()}
    for row in [*graph.get('edges', []), *graph.get('families', [])]:
        if row.get('status') not in {'verified', 'accepted', 'confirmed'} or not recorded(row):
            continue
        children = [row.get('child')] if row.get('type') == 'parent' else relation_people(row).intersection(row.get('children', []))
        parents = [row.get('parent')] if row.get('type') == 'parent' else [row.get('husband'), row.get('wife')]
        for child_id in children:
            for parent in parents:
                if parent in people and parent != child_id and child_id in birth_years:
                    bound(parent, birth_years[child_id], "child's birth")
    return bounds, deaths, births


def _named_acts(record):
    """Dated, adopted act readings with written roles."""
    for act in record.get('acts', []):
        when = act.get('date')
        if recorded(act) and _birth_bounds(when):
            for actor in act.get('named', []):
                if (recorded(actor) and actor.get('role')
                        and (actor.get('written') or actor.get('given'))):
                    yield when, act.get('event'), actor


def _dated_personal_grounds(instance, graph, bounds, deaths, births):
    """Apply structured dates to their own people, leaving research prose as evidence to enter."""
    from familiar.instance.subjects import protected_record

    from .birth_evidence import from_age
    from .name_spelling import given_form

    people, sources = graph['people'], graph.get('sources', {})
    aliases = graph.get('identityAliases', {})
    births_added, evidence = set(), {}
    refs_by_person = {}
    adult = {'father', 'mother', 'parent', 'groom', 'bride', 'spouse', 'husband', 'wife', 'godfather',
             'godmother', 'godparent', 'witness', 'adult-witness', 'bride-father', 'bride-mother',
             'groom-father', 'groom-mother'}

    def add(pid, when, origin, *, kind=None, age=None, floor=0):
        if pid not in people or not (interval := _birth_bounds(when)):
            return
        ground = f'{origin}, {when}'
        if kind == 'birth':
            dates = births.setdefault(pid, [])
            if when not in dates:
                dates.append(when)
                births_added.add(pid)
                evidence.setdefault(pid, set()).add(ground)
            return
        if kind in {'death', 'burial'} and when not in deaths.setdefault(pid, []):
            deaths[pid].append(when)
            evidence.setdefault(pid, set()).add(ground)
        stated = from_age(when, age) if age is not None else None
        upper = stated.bounds[1] if stated else interval[1] - floor
        current = bounds.get(pid)
        if current and (current[2] == 'birth' or not current[0] <= upper < current[1]):
            return
        bounds[pid] = (current[0] if current else 0, upper, ground)
        evidence.setdefault(pid, set()).add(ground)

    for pid, person in people.items():
        cited = set()
        for event in person.get('events', []):
            if (event.get('status') in {'verified', 'accepted', 'confirmed'} and recorded(event)
                    and (event.get('type') != 'death' or _own_death(event))):
                kind = event.get('type')
                add(pid, event.get('date'), f'event {kind}', kind=kind, age=event.get('age'),
                    floor=12 if event.get('role') in adult else 0)
        for fact in person.get('facts', []):
            refs = fact.get('sources') or ()
            if (fact.get('scope', 'person') != 'person' or not recorded(fact)
                    or fact.get('status') not in {'verified', 'accepted', 'confirmed', 'accepted_evidence'}):
                continue
            cited.update(sources.get(ref, {}).get('record') or ref for ref in refs)
            origin = f"fact {fact.get('label') or fact.get('eventType') or 'personal reading'}"
            if refs:
                origin += f" ({', '.join(refs)})"
            add(pid, fact.get('date'), origin, kind=fact.get('eventType') or fact.get('type'), age=fact.get('age'))
            details = fact.get('card_details') or {}
            for field in ('birth', 'death'):
                if details.get(field + '_kind') not in {'inferred', 'candidate', 'estimated', 'guess'}:
                    add(pid, details.get(field), origin, kind=field)
            if isinstance(age := details.get('birth_age'), dict):
                add(pid, age.get('date'), origin, age=age.get('age'))
        refs_by_person[pid] = cited

    def given_names(person):
        forms = [person.get('name'), *(n.get('given') or n.get('display') for n in person.get('names', []))]
        return {given_form(words[0], 'pl', polish=True).casefold() for name in forms if name
                and (words := re.findall(r'[^\W\d_]+', name))}

    for record in _adopted_records(instance):
        if protected_record(record) or record.get('family_only'):
            continue
        rid = record['id']
        subjects = []
        for subject in record.get('subjects', []):
            if isinstance(subject, str):
                subjects.append((aliases.get(subject, subject), None))
            elif recorded(subject) and subject.get('person'):
                subject_id = subject['person']
                subjects.append((aliases.get(subject_id, subject_id), subject.get('role')))
        actors = list(_named_acts(record))
        for when, event, actor in actors:
            role = actor['role']
            pid = actor.get('person')
            if not pid and actor.get('given'):
                # A verified citation alone is not identity. The same record
                # must already declare the person an attributable subject.
                given = given_form(actor['given'], 'pl', polish=True).casefold()
                competing = [a for _, _, a in actors if a['role'] == role and a.get('given')
                             and given_form(a['given'], 'pl', polish=True).casefold() == given]
                matching = {p for p, r in subjects if p in people and rid in refs_by_person.get(p, ())
                            and (r == role or r is None and len(subjects) == 1 and role in {'child', 'deceased'})
                            and given in given_names(people[p])}
                if len(competing) == len(matching) == 1:
                    pid = next(iter(matching))
            pid = aliases.get(pid, pid)
            own = 'birth' if event == 'birth' and role == 'child' else event if role == 'deceased' else None
            add(pid, when, f'act {rid}, {role}', kind=own, age=actor.get('age'), floor=12 if role in adult else 0)

    for pid in births_added:
        intervals = [_birth_bounds(value) for value in births[pid] if _birth_bounds(value)]
        bounds[pid] = (min(value[0] for value in intervals), max(value[1] for value in intervals), 'birth')
    return evidence


def _after_death(when):
    interval = _birth_bounds(when)
    if not interval:
        return None
    # A year alone can end on December 31. With a recorded month, adding nine
    # months crosses the year boundary only for a death in April or later.
    text = str(when).strip().upper()
    if iso := re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])(?:-\d{2})?', text):
        return interval[1] + (int(iso[1]) >= 4)
    if re.fullmatch(r'(?:\d{1,2} )?(?:JAN|FEB|MAR) \d{4}', text):
        return interval[1]
    return interval[1] + 1


def _adopted_birth_readings(graph, bounds):
    """Use explicit birth details and stated ages in adopted personal readings."""
    from .birth_evidence import from_age

    sources = graph.get('sources', {})
    for pid, person in graph['people'].items():
        older = bounds.get(pid, (0, date.today().year + 1, ''))
        if older[2] == 'birth':
            continue
        for fact in person.get('facts', []):
            refs = fact.get('sources', [])
            if (not refs or fact.get('status') not in ('verified', 'export')
                    or fact.get('scope', 'person') != 'person' or not recorded(fact)):
                continue
            detail = fact.get('card_details') or {}
            birth = detail.get('birth')
            if birth == detail.get('death') and (interval := _birth_bounds(birth)) and interval[0] == interval[1]:
                bounds[pid] = (*interval, 'birth')
                break
            # Some adopted certificates retain the age in their literal reading.
            # The source heading must identify this card's own certificate.
            text = fact.get('text') or ''
            if not isinstance(text, str) or not (when := re.match(r'\d{4}-\d{2}-\d{2}\b', text)):
                continue
            stated = re.findall(r'\b(?:жених|невеста|groom|bride)\s+(\d{1,2})\s+(?:лет|год[а]?|years?)\b', text, re.I)
            name = person.get('name', '').casefold().strip()
            if len(stated) != 1 or not name or not any(
                    str(sources.get(ref, {}).get('title', '')).casefold().startswith(name + ' · certified abstract of marriage')
                    for ref in refs):
                continue
            if (birth_age := from_age(when[0], stated[0])) and birth_age.bounds[1] < older[1]:
                older = bounds[pid] = (*birth_age.bounds, 'stated age')


def _bounds_from_parents(graph, bounds, deaths):
    people = graph['people']
    dated = dict(bounds)
    basis = {}
    accepted = {}
    disputed = set()
    for row in graph.get('edges', []):
        pair = row.get('parent'), row.get('child')
        if row.get('status') in UNCERTAIN:
            disputed.add(pair)
        elif attributed_link(row) and recorded(row):
            accepted[pair] = row.get('role') in {'mother', 'мать', 'matka'}
    for row in graph.get('families', []):
        if attributed_link(row) and recorded(row):
            for child in row.get('children', []):
                for role in ('wife', 'husband'):
                    pair = row.get(role), child
                    if pair not in disputed:
                        accepted.setdefault(pair, role == 'wife')
    for (parent, child), mother in accepted.items():
        if parent == child or parent not in people or child not in people:
            continue
        lo, hi, kind = bounds.get(child, (0, date.today().year + 1, ''))
        if kind == 'birth':
            continue
        events = [e.get('date') for e in people[parent].get('events', []) if _own_death(e)]
        last = max((value for when in [*deaths.get(parent, []), *events] if (value := _after_death(when))), default=0)
        if last and lo <= last < hi:
            hi, kind = last, "parent's recorded death plus nine months"
            basis[child] = f'{kind} ({parent}): no later than {last}'
        if (mother or str(people[parent].get('sex', '')).upper() == 'F') and parent in dated:
            last = dated[parent][1] + 50
            if lo <= last < hi:
                hi, kind = last, "mother's latest birth year plus fifty"
                basis[child] = f'{kind} ({parent}, born by {dated[parent][1]}): no later than {last}'
        if child in basis:
            bounds[child] = (lo, hi, kind)
    return basis


def _participants(person):
    """Original participants, including aliases that already had their own merges."""
    history = person.get('identityHistory', [])
    if not history:
        return [person]
    return _participants(history[0]['priorCanonical']) + [
        p for step in history for p in _participants(step['priorAlias'])]


def family_cards(instance, graph):
    """The people with the dates their cards show."""
    from familiar.instance.edition import apply
    from familiar.reader.graph import card_dates
    cards = copy.deepcopy(graph)
    card_dates(cards['people'], graph['people'])
    return apply(instance, cards)


def _birth_reaches_horizon(raw, today, horizon, *, strict=False):
    bounds = _birth_bounds(raw)
    if not bounds:
        return None
    year = bounds[1]
    if year != today.year - horizon:
        return year < today.year - horizon
    text = str(raw)
    try:
        born = date.fromisoformat(text)
    except ValueError:
        parts = text.upper().split()
        months = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
        if len(parts) != 3 or parts[1] not in months:
            return not strict  # The best available precision is the year.
        try:
            born = date(int(parts[2]), months.index(parts[1]) + 1, int(parts[0]))
        except ValueError:
            return not strict
    birthday, now = (born.month, born.day), (today.month, today.day)
    return birthday < now if strict else birthday <= now


def _assess(instance, graph, *, family_display=False):
    from familiar.checks.engine import load
    from familiar.rules.cascade import Registry
    from familiar.rules.roles import method_root

    privacy = load(instance.path('privacy'), {})
    registry = Registry(method_root() / 'rules', instance)
    if not hasattr(instance, '_life_horizon'):
        instance._life_horizon = registry.resolve_setting('privacy.living_years').value
    horizon = instance._life_horizon
    today = date.today()
    cutoff = today.year - horizon
    family_horizon = registry.resolve_setting('privacy.family_years').value if family_display else None
    people = graph['people']
    if family_display:
        bounds, deaths, birth_readings, home_bounds = _family_bounds(instance, graph)
    else:
        bounds, deaths, birth_readings = _record_bounds(instance, graph)
        for pid, dates in birth_readings.items():
            intervals = [interval for value in dates if (interval := _birth_bounds(value))]
            if intervals:
                bounds[pid] = (min(b[0] for b in intervals), max(b[1] for b in intervals), 'birth')
    _adopted_birth_readings(graph, bounds)
    dated_evidence = _dated_personal_grounds(instance, graph, bounds, deaths, birth_readings)
    parental_basis = _bounds_from_parents(graph, bounds, deaths)
    aliases = graph.get('identityAliases', {})
    declared_living = {aliases.get(p if isinstance(p, str) else p['id'], p if isinstance(p, str) else p['id'])
                       for p in privacy.get('living', [])}
    active_decisions = {}
    for d in privacy.get('life_decisions', []):
        if not d.get('revoked') and (family_display or decision_scope(d) == 'everywhere'):
            active_decisions[d['person']] = d
    decisions_by_person = {}
    for key, decision in active_decisions.items():
        decisions_by_person.setdefault(aliases.get(key, key), []).append(decision)
    aliases_by_person = {}
    for alias, target in aliases.items():
        aliases_by_person.setdefault(target, []).append(alias)
    for pid, person in people.items():
        birth_only = False
        applicable = decisions_by_person.get(pid, ())
        decision = next((d for d in applicable if d['status'] == 'living'), None)
        decision = decision or next((d for d in applicable if d['status'] == 'unknown'), None) or active_decisions.get(pid)
        participants = _participants(person)
        history = person.get('identityHistory', [])
        stale = (living_flag_conflict(person, today=today, births=birth_readings.get(pid, ()), death=pid in deaths)
                 if not history else None)
        stale_participants = {p['id']: p['life_assessment']['stale_living_flag'] for p in participants
                              if history and p.get('life_assessment', {}).get('stale_living_flag')}
        explicit_living = (pid in declared_living or (decision and decision['status'] == 'living') or not stale and
                           any(explicit_alive(p) for p in participants if p['id'] not in stale_participants))
        scope = 'home' if family_display else 'everywhere'
        if explicit_living:
            status, basis = 'living', 'explicit living privacy declaration'
        elif decision:
            status, basis = decision['status'], decision['basis']
            scope = decision_scope(decision)
        elif stale:
            status, basis = 'dead', stale
        elif pid in deaths:
            status, basis = 'dead', 'attributed dated deceased record role'
        elif person.get('living') is False and person.get('life_origin') != 'gedcom':
            status, basis = 'dead', 'recorded death classification'
        elif family_display and any(e.get('type') == 'death' and recorded(e) for e in person.get('events', [])):
            status, basis = 'dead', 'attributed death event'
        elif any(_own_death(e) and str(e.get('value', '')).strip().casefold() == 'y' for e in person.get('events', [])):
            status, basis = 'dead', 'affirmative death declaration'
        elif any(e.get('type') == 'death' for e in person.get('events', [])):
            status, basis = 'unknown', 'unverified imported death; no established death decision'
        elif pid in bounds and bounds[pid][2] == 'birth':
            status, basis = 'living', 'birth within living horizon; no established death'
            birth_only = True
        else:
            status, basis = 'unknown', 'no attributed event establishes age beyond horizon'
        conflicts = []
        death_dates = deaths.get(pid, [])
        if family_display:
            death_dates = death_dates + [e.get('date', '') for e in person.get('events', [])
                                        if e.get('type') == 'death' and recorded(e)]
        birth_dates = birth_readings.get(pid, [])
        birth_intervals = [_birth_bounds(value) for value in birth_dates]
        upper = bounds.get(pid, (0, today.year, ''))[1]
        past_horizon = upper < cutoff or (upper == cutoff and bool(birth_dates) and all(
            _birth_reaches_horizon(value, today, horizon, strict=True) for value in birth_dates))
        early_death = any(d and b and d[1] < b[0] for d in map(_birth_bounds, death_dates) for b in birth_intervals)
        merged_aliases = aliases_by_person.get(pid, [])
        merged = bool(merged_aliases)
        protected = [p['id'] for p in participants if p.get('life_assessment', {}).get('status') != 'dead'] if merged else []
        if stale_participants and any(_birth_reaches_horizon(step['decision'].get('birth'), today, 110, strict=True)
                                      is False for step in history):
            protected.extend(sorted(pid for pid, reason in stale_participants.items() if reason.startswith('recorded birth')))
        if family_display and merged and not person.get('identityHistory'):
            protected = [pid, *merged_aliases]
        imported = set()
        if merged and not family_display:
            originals = {p['id'] for p in participants}
            imported = set(merged_aliases) - originals
            if not person.get('identityHistory') and past_horizon:
                protected = []  # Only the active card exists for these imported ids.
            if not past_horizon:
                protected.extend(sorted(imported))
        resolved = (family_display and decision and decision['person'] == pid
                    and decision['status'] == 'dead')
        historical_conflict = (early_death and merged and not family_display and not protected and past_horizon
                               and (not person.get('identityHistory') or all(
                                   p.get('life_assessment', {}).get('beyond_horizon')
                                   for p in participants)))
        if early_death or protected and not resolved:
            if not resolved and not historical_conflict:
                status, basis = 'living' if explicit_living else 'unknown', 'conflicting life evidence; protection retained'
            owners = []
            for participant in participants:
                evidence = [str(e.get('date', 'undated')) + ' ' + str(e.get('provenance', []))
                            for e in participant.get('events', []) if e.get('type') == 'death']
                assessment = participant.get('life_assessment', {})
                owners.append(participant['id'] + ': ' + assessment.get('basis', 'unassessed') +
                              '; own death events: ' + (', '.join(evidence) or 'none'))
            # Even an explicit resolution must not silently hide contradictory dates.
            conflicts.append(f"Life conflict for {pid} (merged with {', '.join(merged_aliases) or 'none'}): "
                f"{'; '.join(owners)}; protected participants: {', '.join(protected) or 'none'}; "
                f"death before own birth: {early_death}. "
                "Correct conflicting dates. To resolve a merge, document each participant or undo the merge.")
        can_infer_age = not (early_death and not historical_conflict or explicit_living or decision
                             or protected and not family_display) and (
                                 status == 'unknown' or birth_only or imported or historical_conflict)
        if can_infer_age and past_horizon:
            status, basis = 'dead', f'{bounds[pid][2]} upper bound {upper} beyond {horizon}-year horizon'
        if family_display and can_infer_age and status != 'dead':
            dated = [reached for value in birth_dates
                     if (reached := _birth_reaches_horizon(value, today, family_horizon)) is not None]
            allowed = bounds.get(pid, (0, today.year, None))[1]
            if bounds.get(pid, (0, 0, None))[2] != 'birth' and (home := home_bounds.get(pid, today.year)) <= cutoff:
                allowed = min(allowed, home)
            if all(dated) and allowed <= today.year - family_horizon:
                status, basis = 'dead', f'beyond family display horizon ({family_horizon} years)'
        if (not family_display and status != 'dead' and merged and not protected
                and not early_death and not explicit_living and not decision):
            status, basis = 'dead', 'all merged participants independently deceased'
        if family_display and status == 'dead' and not early_death:
            conflicts = []
        person['life_assessment'] = {'status': status, 'basis': basis, 'scope': scope,
                                     **({'protected': True} if family_display and decision and decision['status'] == 'unknown' else {}),
                                     **({'stale_living_flag': stale} if stale else {}),
                                     **({'beyond_horizon': True} if past_horizon else {}),
                                     **({'conflicts': conflicts} if conflicts else {}),
                                     **({'birth_bound_basis': parental_basis[pid]} if pid in parental_basis else {}),
                                     **({'dated_evidence': sorted(dated_evidence[pid])} if pid in dated_evidence else {}),
                                     **({'birth_bounds': list(bounds[pid][:2])} if pid in bounds else {})}
    return graph
