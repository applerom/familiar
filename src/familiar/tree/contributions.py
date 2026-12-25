# START_MODULE_CONTRACT: MOD-TREE-CONTRIBUTIONS
# PURPOSE: Accept researcher findings and explicit revisions atomically with provenance and resolved evidence.
# PRD_REF: docs/PRD.md#TRUST
# INVARIANTS:
# - invalid packages leave the graph unchanged [test: tests/gate/test_data_guarantees.py::test_rejected_contribution_leaves_the_tree_as_it_was]
# - contributed spouse unions retain weight, basis and sources with existing or newly contributed people [review: engine lead]
# - sources-only packages publish no reader update [review: engine lead]
# - duplicate source declarations name both owners and keep intake ownership explicit [review: engine lead]
# - replayed claims cannot reactivate a fact retained in retiredFacts [review: engine lead]
# - source references resolve across family packages, including mutual dependencies, without publishing rejected packages [review: engine lead]
# - revision precedence follows package paths, independent of dependency passes [test: tests/gate/test_data_guarantees.py::test_contribution_decisions_follow_path_order_after_a_retry]
# - displayed update order follows recorded dates and sources, never checkout file times [review: engine lead]
# - people may fill an unnamed existing card with sourced name parts while retaining its earlier name [review: engine lead]
# - workshop notes are checked after all sourced packages and leave their private filing decision intact [review: engine lead]
# - a contribution accepts the fact statuses declared by the method, including rejected [review: engine lead]
# CHANGES_WITH:
# - MOD-FAMILY-GATE (the shared family boundary contract)
# - docs/PRD.md#INSTANCE
# - MOD-TREE-BUILDER (configured evidence path)
# :END_MODULE_CONTRACT
"""Merge independent researchers' additive findings without shared-file writes."""

import pickle
import hashlib
import json
import re
from collections import ChainMap
from datetime import UTC, datetime
from functools import partial

from familiar.instance.research_forms import FACT_STATUSES


def _read_package(path, project, locate=None):
    from familiar.instance.gate import file_text, is_file, require_assertions

    pack = json.loads(file_text(path, "utf-8-sig"))
    require_assertions(pack)
    author = pack["author"]
    if (not isinstance(author, str) or author != path.parent.name
            or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", author)):
        raise ValueError("Автор не совпадает с собственной папкой")
    if pack.get("schema") != 1:
        raise ValueError("Ожидается schema: 1")
    for sid, source in pack.get("sources", {}).items():
        if not isinstance(source, dict):
            raise ValueError("Ожидается объект источника: " + sid)
        if source.get("local"):
            # A folder kept outside git is found through the family's own map, as everywhere else.
            target = (locate(source["local"]) if locate else (project / source["local"])).resolve()
            if (not locate and not target.is_relative_to(project.resolve())) or not is_file(target):
                raise ValueError("Источник недоступен: " + sid)
    return pack


# Every top-level key the merge reads, and the ones a contribution may carry for people. A key outside this set is
# never read: its claims silently stay out of the tree, so the check names it (a wave once wrote links as `relations`).
READ_KEYS = {'_about', 'id', 'schema', 'author', 'title', 'status', 'notes', 'sources', 'people', 'facts',
             'confirmations', 'edges', 'families', 'relationship_decisions', 'fact_replacements', 'events', 'media',
             'update', 'workshop_note'}
_LINKS = {'relations', 'relationships', 'links', 'parents', 'children', 'kinship'}
_UNIONS = {'unions', 'marriages', 'couples', 'spouses'}


def unread_keys(pack):
    """The top-level keys of a contribution the engine does not read, each with the hint the check prints."""
    hint = lambda key: ('этот ключ не читается; связи — в `edges`' if key in _LINKS else
                        'этот ключ не читается; браки — в `families`' if key in _UNIONS else
                        'этот ключ не читается; его содержимое не попадает в дерево (форма: forms/contribution.json)')
    return [(key, hint(key)) for key in pack if key not in READ_KEYS] if isinstance(pack, dict) else []


def _clone(value):
    """deepcopy of JSON-shaped data at C speed."""
    return pickle.loads(pickle.dumps(value, pickle.HIGHEST_PROTOCOL))


class _Draft(ChainMap):
    """The people one package may change: a card it reaches is its own copy, the accepted tree stays as it was."""

    def __init__(self, people):
        super().__init__({}, people)

    def __getitem__(self, pid):
        own, accepted = self.maps
        if pid not in own:
            own[pid] = _clone(accepted[pid])
        return own[pid]


class Waiting(ValueError):
    """A reference to what another wave has not committed yet: the package waits and applies once it appears."""

    def __init__(self, message, waits):
        super().__init__(message)
        self.waits = sorted({str(w) for w in waits})


def _author(pack, path):
    author = pack.get("author") if isinstance(pack, dict) else None
    return author if isinstance(author, str) and author else path.parent.name


_FAILURES = (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError)


def _failure(path, pack, claim, exc, project):
    row = {'file': str(path.relative_to(project)), 'error': claim + ': ' + str(exc)}
    if isinstance(exc, Waiting):
        row.update(waits=exc.waits, author=_author(pack, path))
    return row


def _check_fact(resolved, fact):
    status = fact.get('status')
    if not isinstance(status, str) or status not in FACT_STATUSES:
        raise ValueError(f'Неизвестный статус утверждения {status!r}; допустимы: {", ".join(sorted(FACT_STATUSES))}')
    if not fact.get('text'):
        raise ValueError('Утверждение без текста')
    refs = fact.get('sources')
    if not isinstance(refs, list) or not refs:
        raise ValueError("Утверждение без списка источников: " + str(fact.get('text')))
    missing = [s for s in refs if not isinstance(s, str) or s not in resolved]
    if missing:
        message = (f"Утверждение {fact.get('text')!r}: неизвестные источники {missing}; "
                   "объявите их в sources вклада этой семьи или в evidence")
        if all(isinstance(s, str) for s in missing):
            raise Waiting(message, missing)
        raise ValueError(message)


def _add_packages(packages, people, edges, sources, families, declared, project, evidence_path, labels, languages):
    """Resolve the additive graph. A package commits only its own validated draft."""
    from familiar.instance.gate import modified
    applied, errors = {}, {}
    pending = list(packages)
    owners = {sid: evidence_path for sid in sources}
    while pending:
        before = len(applied)
        errors = {}
        for path in pending:
            claim = 'package'
            pack = packages[path]
            try:
                author = pack["author"]
                pp, ee, ff = _Draft(people), list(edges), list(families)
                ss = ChainMap({}, sources)
                for sid, source in pack.get("sources", {}).items():
                    claim = 'sources[' + sid + ']'
                    if sid in ss and (ss[sid] != source or owners.get(sid) == evidence_path):
                        other = str(owners[sid].relative_to(project)) if owners.get(sid) else 'ранее объявленный источник'
                        hint = ('Объявлением владеет приём; в evidence нужна только ссылка на ID источника, '
                                'без повторной записи в sources.' if source.get('intake') or ss[sid].get('intake') else
                                'Оставьте одно объявление; в evidence используйте ссылку на ID источника.')
                        raise ValueError(f'Источник {sid} объявлен дважды: {other} и {path.relative_to(project)}. {hint}')
                    ss[sid] = source

                resolved = ChainMap(*ss.maps, declared)
                check_fact = partial(_check_fact, resolved)

                for pid, person in pack.get("people", {}).items():
                    claim = 'people[' + pid + ']'
                    if pid in pp:
                        prior = pp[pid]
                        if prior.get('name') or any(any(n.get(k) for k in ('display', 'given', 'patronymic', 'surname')) for n in prior.get('names', [])):
                            raise ValueError("Карточка уже имеет имя; используйте facts: " + pid)
                        if set(person) - {'name', 'names'} or not person.get('names'):
                            raise ValueError('Naming an unnamed card needs only name and sourced names: ' + pid)
                        names = _clone(person['names'])
                        for name in names:
                            display = ' '.join(filter(None, (name.get(k) for k in ('given', 'patronymic', 'surname'))))
                            check_fact({'text': display, 'status': 'export', 'sources': name.get('provenance')})
                            name['display'] = display
                        display = names[0]['display']
                        if person.get('name', display) != display:
                            raise ValueError('Name must match the recorded name parts: ' + pid)
                        prior.setdefault('nameHistory', []).append({'name': prior.get('name', ''),
                            'names': _clone(prior.get('names', [])), 'author': author,
                            **({'placeholder': prior['placeholder']} if 'placeholder' in prior else {}),
                            'contribution': str(path.relative_to(project))})
                        prior.update(name=display, names=names)
                        prior.pop('placeholder', None)
                        continue
                    if not person.get("name"):
                        raise ValueError("Нет имени: " + pid)
                    pp[pid] = dict(
                        _clone(person),
                        id=pid,
                        author=author,
                        origin=labels.get("contribution_origin", "Research record · ") + author,
                    )
                    pp[pid].setdefault('facts', [])
                    for n, fact in enumerate(pp[pid].get("facts", [])):
                        claim = f'people[{pid}].facts[{n}]'
                        check_fact(fact)
                        fact["author"] = author
                        fact["_contribution_file"] = str(path.relative_to(project))
                for pid, facts in pack.get("facts", {}).items():
                    claim = 'facts[' + pid + ']'
                    if pid not in pp:
                        raise Waiting("Неизвестный человек: " + pid, [pid])
                    for n, fact in enumerate(facts):
                        claim = f'facts[{pid}][{n}]'
                        check_fact(fact)
                        fact = dict(
                            fact, author=author, _contribution_file=str(path.relative_to(project))
                        )
                        # Provenance identifies the first accepted copy; it must not create duplicate facts.
                        comparable = {k: v for k, v in fact.items() if k != "_contribution_file"}
                        if not any(
                            {k: v for k, v in old.items() if k != "_contribution_file"}
                            == comparable
                            for old in pp[pid]["facts"]
                        ):
                            pp[pid]["facts"].append(fact)
                for pid, confirmation in pack.get("confirmations", {}).items():
                    claim = 'confirmations[' + pid + ']'
                    if pid not in pp:
                        raise Waiting("Подтверждение неизвестного человека: " + pid, [pid])
                    level = confirmation.get("level")
                    if level not in ("document", "family", "mention"):
                        raise ValueError("Неизвестное основание подтверждения: " + pid)
                    if not confirmation.get("sources"):
                        raise ValueError("Подтверждение без разрешимых источников: " + pid)
                    if missing := [s for s in confirmation["sources"] if s not in resolved]:
                        raise Waiting("Подтверждение без разрешимых источников: " + pid, missing)
                    if not all(confirmation.get("basis", {}).get(lang) for lang in languages):
                        raise ValueError(
                            "Confirmation missing basis for configured languages: " + pid
                        )
                    settled = level in ("document", "family")
                    if settled and confirmation.get("identityAccepted") is not True:
                        raise ValueError(
                            "Собственный документ ещё не отождествлён с человеком: " + pid
                        )
                    if confirmation.get("research") != ("settled" if settled else "open"):
                        raise ValueError("Неверное решение о дальнейшем поиске: " + pid)
                    prior = pp[pid].get("confirmation")
                    if prior and prior != confirmation:
                        raise ValueError("Конфликт подтверждения: " + pid)
                    pp[pid]["confirmation"] = _clone(confirmation)
                pairs = {(e["child"], e["parent"]) for e in ee} if pack.get("edges") else set()
                for n, edge in enumerate(pack.get("edges", [])):
                    claim = f'edges[{n}] ({edge.get("child")} → {edge.get("parent")})'
                    check_fact(edge)
                    pair = (edge["child"], edge["parent"])
                    if pair[0] not in pp or pair[1] not in pp:
                        raise Waiting("Связь с неизвестным человеком", [p for p in pair if p not in pp])
                    if pair in pairs:
                        raise ValueError("Связь уже существует; исправление обсудить на доске")
                    ee.append(dict(edge, author=author))
                    pairs.add(pair)
                union_ids = {f.get('id') for f in ff} if pack.get('families') else set()
                union_pairs = ({frozenset((f.get('husband'), f.get('wife'))) for f in ff}
                               if pack.get('families') else set())
                for n, union in enumerate(pack.get('families', [])):
                    claim = f'families[{n}]'
                    check_fact(union)
                    pair = (union['husband'], union['wife'])
                    if pair[0] != pair[1] and (pair[0] not in pp or pair[1] not in pp):
                        raise Waiting('Union needs two distinct known people', [p for p in pair if p not in pp])
                    if pair[0] == pair[1]:
                        raise ValueError('Union needs two distinct known people')
                    if not isinstance(union.get('id'), str) or not union['id'].strip():
                        raise ValueError('Union needs an id')
                    if union['id'] in union_ids or frozenset(pair) in union_pairs:
                        raise ValueError('Union already exists; use relationship_decisions')
                    if not isinstance(union.get('basis'), str) or not union['basis'].strip():
                        raise ValueError('Union needs a basis')
                    weight = union.get('weight')
                    if type(weight) not in (int, float) or not 0 <= weight <= 1:
                        raise ValueError('Union needs a weight between 0 and 1')
                    added = dict(_clone(union), author=author, provenance=union['sources'])
                    added.setdefault('children', [])
                    added.setdefault('events', [])
                    ff.append(added)
                    union_ids.add(union['id'])
                    union_pairs.add(frozenset(pair))
                parents = {}
                claim = 'ancestry'
                # An accepted tree has no cycle, so a new one passes through a new link.
                suspects = [edge["child"] for edge in ee[len(edges):]] if applied else list(pp)
                for edge in ee if suspects else ():
                    parents.setdefault(edge["child"], []).append(edge["parent"])
                done, active = set(), set()

                def visit(pid, active=active, done=done, parents=parents):
                    if pid in active:
                        raise ValueError("Цикл предковых связей")
                    if pid in done:
                        return
                    active.add(pid)
                    for parent in parents.get(pid, []):
                        visit(parent)
                    active.remove(pid)
                    done.add(pid)

                for pid in suspects:
                    visit(pid)
                update = None
                if "update" in pack:
                    claim = 'update'
                    update = dict(pack["update"], author=author)
                    update["published_at"] = datetime.fromtimestamp(modified(path), UTC).isoformat()
                    check_fact(update)
                    if (
                        update.get("person") not in pp
                        or not update.get("title")
                        or not update.get("date")
                    ):
                        raise ValueError("Обновление без человека / заголовка / даты")
                people.update(pp.maps[0])
                edges[:] = ee
                families[:] = ff
                sources.update(ss.maps[0])
                owners.update({sid: path for sid in pack.get('sources', {})})
                applied[path] = {"file": str(path.relative_to(project)), "author": author, "update": update}
            except _FAILURES as exc:
                errors[path] = _failure(path, pack, claim, exc, project)
        # Later packages may introduce referenced people or sources. Failed
        # packages remain atomic and are retried only while a pass adds data.
        if len(applied) == before:
            break
        pending = list(errors)
    return applied, errors


def _replay_decisions(packages, people, edges, families, sources, project, record_ids):
    from .revisions import apply

    check_fact = partial(_check_fact, sources)
    later_files = {str(path.relative_to(project)) for path in packages}
    for path, pack in packages.items():
        later_files.remove(str(path.relative_to(project)))
        claim = 'package'
        edited_people = set()
        try:
            for section in ('relationship_decisions', 'fact_replacements', 'events', 'media'):
                claim = section
                rows = pack.get(section, {}) if section in ('events', 'media') else pack.get(section, [])
                for key, row in (rows.items() if isinstance(rows, dict) else enumerate(rows)):
                    claim = f'{section}[{key}]'
                    selected = {key: row} if isinstance(rows, dict) else [row]
                    apply({section: selected}, people, edges, families, sources, check_fact,
                          pack['author'], record_ids, later_files)
                    if section == 'fact_replacements':
                        edited_people.add(row['person'])
                    elif section == 'events':
                        edited_people.add(key)
            _discard_retired_facts(people[pid] for pid in edited_people)
        except _FAILURES as exc:
            return path, _failure(path, pack, claim, exc, project)
    return None


def _discard_retired_facts(people):
    # Retirement belongs to literal text and evidence, including copies from other packages.
    for person in people:
        if retired := person.get('retiredFacts'):
            keys = [(f.get('text'), set(f.get('sources', []))) for f in retired]
            person['facts'] = [f for f in person.get('facts', [])
                               if (f.get('text'), set(f.get('sources', []))) not in keys]


def _merge_contributions(
    directory,
    people,
    edges,
    sources,
    research,
    project,
    associations=None,
    decisions=None,
    root_person=None,
    languages=("en",),
    labels=None,
    families=None,
    record_ids=(),
    evidence_path=None,
    locate=None,
):
    families = families if families is not None else []
    from familiar.instance.gate import files_under
    paths = sorted((path for path in files_under(directory) if path.suffix == '.json'
                    and path.parent.parent == directory), key=lambda path: (path.as_posix().casefold(), path.as_posix()))
    packages, workshop, refused = {}, {}, {}
    for path in paths:
        try:
            pack = _read_package(path, project, locate)
            (workshop if 'workshop_note' in pack else packages)[path] = pack
        except _FAILURES as exc:
            refused[path] = _failure(path, None, 'package', exc, project)
    applied, unused_warnings = [], []
    if packages:
        while True:
            # Forward references are resolved by the additive passes. Decisions
            # then see that graph in path order, with each prior claim intact.
            pp, ee, ss, ff = _clone((people, edges, sources, families))
            candidates = {path: pack for path, pack in packages.items() if path not in refused}
            declared = {}
            for pack in candidates.values():
                for sid, source in pack.get('sources', {}).items():
                    declared.setdefault(sid, source)
            accepted, rejected = _add_packages(
                candidates, pp, ee, ss, ff, declared, project, evidence_path, labels or {}, languages)
            ordered = {path: pack for path, pack in candidates.items() if path in accepted}
            if ordered:
                _discard_retired_facts(pp.values())
            failure = _replay_decisions(ordered, pp, ee, ff, ChainMap(ss, declared), project, record_ids)
            if failure is None:
                people.update(pp)
                edges[:], families[:] = ee, ff
                sources.update(ss)
                applied = [accepted[path] for path in ordered]
                unused_warnings = [(accepted[path]['file'], list(pack.get('sources', {})))
                                   for path, pack in ordered.items()]
                refused.update(rejected)
                break
            # Discard the private graph, including the failed package's additions.
            # Its dependants will resolve again against the remaining packages.
            path, error = failure
            refused[path] = error
    errors = [refused[path] for path in paths if path in refused]
    revisions = list(packages.values())
    if workshop:
        from .revisions import apply_workshop_note
        for path, pack in workshop.items():
            file = str(path.relative_to(project))
            revisions.append(pack)
            try:
                if pack.keys() - {'schema', 'id', 'author', 'workshop_note'}:
                    raise ValueError('File a workshop note separately from sourced changes')
                row = pack['workshop_note']
                if 'restored' in row and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", row['restored']['author']):
                    raise ValueError('Restoring a workshop note needs an author ID')
                apply_workshop_note(row, people)
                applied.append({'file': file, 'author': pack['author'], 'update': None})
            except _FAILURES as exc:
                errors.append({'file': file, 'error': f'workshop_note: {exc}'})
    updates = sorted((x["update"] for x in applied if x["update"] is not None),
                     key=lambda x: ('' if x['date'] == 'unknown' else x['date'],
                                    tuple(x.get('sources', []))), reverse=True)
    research["updates"] = updates + research.get("updates", [])
    research["highlights"] = updates[:6] if updates else research.get("highlights", [])
    if updates:
        latest = max(datetime.fromisoformat(update["published_at"]) for update in updates)
        try:
            previous = datetime.fromisoformat(research.get("published_at", ""))
            if previous.tzinfo is None:
                previous = previous.replace(tzinfo=UTC)
            latest = max(latest, previous)
        except ValueError:
            pass
        research["published_at"] = latest.astimezone(UTC).isoformat()
    decisions = decisions or {}
    used = {
        sid
        for person in people.values()
        for fact in person.get("facts", [])
        for sid in fact.get("sources", [])
    }
    used.update(sid for edge in edges for sid in edge.get('sources', []))
    used.update(sid for union in families for sid in union.get('provenance', []))
    source_warnings = [
        {
            "file": filename,
            "sources": missing,
            "warning": "Источники объявлены, но ни один факт на них не ссылается",
        }
        for filename, source_ids in unused_warnings
        if (missing := sorted(set(source_ids) - used))
    ]
    warnings = source_warnings
    # A package waiting for a reference is quarantined, named and not applied; the check decides
    # whether it was applied before (an error) or waits for another wave's commit.
    quarantine = [e for e in errors if e.get("waits")]
    errors = [e for e in errors if not e.get("waits")]
    unread = [{"file": str(path.relative_to(project)), "key": key, "message": message}
              for path, pack in (packages | workshop).items() for key, message in unread_keys(pack)]
    research["contributions"] = {"applied": applied, "errors": errors, "warnings": warnings,
                                 "quarantine": quarantine, "unread": unread}
    # The browser refreshes when this changes, including edits by any author.
    if revisions or errors or quarantine:
        research["revision"] = (
            research.get("revision", "")
            + ":"
            + hashlib.sha256(
                json.dumps([revisions, errors, quarantine], ensure_ascii=False, sort_keys=True).encode()
            ).hexdigest()[:12]
        )
    for error in errors:
        research["updates"].insert(
            0,
            {
                "title": "Дополнение требует исправления",
                "text": error["file"] + " · " + error["error"],
                "date": "",
                "status": "conflict",
                "person": root_person,
                "sources": [],
            },
        )
