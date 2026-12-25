# START_MODULE_CONTRACT: MOD-NEXT-INDEX
# PURPOSE: Keep the people of the open joints and the searches relevant to their questions between terminal calls.
# PRD_REF: docs/PRD.md#SOURCE-SEARCH
# INVARIANTS:
# - journal edits replace their searches in order, record edits replace their dated events [review: engine lead]
# - the same selection, outcome, spelling and privacy rules apply on first use and after edits [review: engine lead]
# CHANGES_WITH:
# - MOD-CLI-DIAGNOSTICS (input inventory and adoption)
# - MOD-RESEARCH-COVERAGE (journal interpretation and selected lines)
# - MOD-JOINT-QUESTIONS (people and search fields)
# :END_MODULE_CONTRACT
"""A small, private projection for next questions. Never used to build or validate a tree."""
import json
from pathlib import Path
from types import SimpleNamespace

from familiar.instance.gate import corpus_records, file_text, reading_path, within
from familiar.instance.writer import semantic_digest

from .coverage import (assessed, line_basis, outcome, outside_source, planning_tree, selected_lines,
                       settings, surname_keys)
from .coverage_context import principal_dates, record_basis
from .coverage_evidence import analytical
from .coverage_quality import surname_tokens
from .search_cells import index_asks, journal_asks
from .search_ledger import Resolver, in_ledger_form, is_review, read_rows, read_versions, search_files
from .search_plays import PlaySettings, links_to_living


def batches(data):
    """Keep the original order within a file. No need for result bodies or the person-by-source matrix."""
    files = {}
    for ask in journal_asks(data):
        obs = ask['obs']
        row = obs['row']
        slim = {k: row[k] for k in ('id', 'query', 'hits') if k in row}
        files.setdefault(str(obs['journal']), []).append(ask | {'obs': {'row': slim}})
    return files


def project(instance, memory):
    """The joint can name a chain member or a person of an open question, including through an alias."""
    tree = planning_tree(instance, memory)
    prefs = PlaySettings(instance.config.get('research', {}))
    main = [keys for name in settings(instance)[3] if (keys := surname_keys(name, instance.source_language))]
    focus = [surname_keys(name, instance.source_language) for name in prefs.focus]
    data, *_ = line_basis(instance, tree, read_versions(instance), main, focus)
    data['living'] = links_to_living(tree.graph)[0]
    lines = selected_lines(data)
    ids = {pid for line in lines for pid in line.chain}
    ids.update(tree.aliases.get(p, p) for q in data['versions'].values() for p in q['people'])
    people = {pid: tree.graph['people'][pid] for pid in ids if pid in tree.graph['people']}
    return {
        'tree': {'graph': {'people': people}, 'people': {p: {'name': tree.people[p]['name']} for p in people},
                 'aliases': tree.aliases, 'surname_groups': tree.surname_groups, 'surname_tokens': surname_tokens(tree)},
        'selected': lines, 'files': {}, 'dates': {},
        **{k: data[k] for k in ('language', 'living', 'versions', 'ancestor_siblings', 'surname_forms')}}


def changed_rows(paths, tree, resolver):
    for path in sorted(paths):
        for row in read_rows(path)[0] or ():
            if not isinstance(row, dict) or is_review(row):
                continue
            sid = resolver.row_source(row)
            if in_ledger_form(row):
                sid = sid or outside_source(row)
                kind = assessed(row, tree)[0]
            else:
                kind = outcome(row)
            yield {'journal': path, 'source': sid, 'kind': kind, 'row': row}


class JointTree(SimpleNamespace):
    def person(self, ident):
        pid = self.aliases.get(ident, ident)
        return {'id': pid} if pid in self.people else None


def dates(instance, data, paths):
    """Only principal dates affect this decision. Keep duplicate files until the last copy disappears."""
    kept = data['dates']
    for path in paths:
        kept.pop(str(path), None)
        if path.suffix != '.json' or not within(reading_path(path), instance.root):
            continue
        try:
            record = json.loads(file_text(path, 'utf-8-sig'))
        except (ValueError, OSError):
            continue
        if not isinstance(record, dict) or analytical(record):
            continue
        _, planning = principal_dates(record, data['tree'])
        if any(planning.values()) and (basis := record_basis(record, data['resolver'])) and basis[0]:
            kept[str(path)] = semantic_digest(record), planning
    events, seen = {}, set()
    for path in sorted(kept):
        digest, planning = kept[path]
        if digest not in seen:
            seen.add(digest)
            for pid, extra in planning.items():
                events.setdefault(pid, []).extend(extra)
    data['planning_events'] = events


def prepare(instance, memory):
    """Build only the inputs of a question. Reclassify changed files, then rank from the current set."""
    if 'next_index' in memory:
        root = instance.path('searches')
        paths = [Path(p) for p in memory['changes']]
        journals = [p for p in paths if p.is_relative_to(root)]
        papers = [p for p in paths if not p.is_relative_to(root)]
    else:
        memory['next_index'] = project(instance, memory)
        journals = search_files(instance)
        papers = {*instance.path('records').rglob('*.json'), *corpus_records(instance)}
    projection = memory['next_index']
    tree = JointTree(**projection['tree'])
    data = projection | {'instance': instance, 'tree': tree, 'resolver': Resolver(instance), 'contexts': {}}
    dates(instance, data, papers)
    files = data['files']
    if journals:
        root = instance.path('searches')
        for path in journals:
            files.pop(str(path), None)
        added = [p for p in journals if p.suffix in ('.json', '.jsonl')
                 and not any(part.startswith('.') for part in p.relative_to(root).parts)]
        files.update(batches(data | {'observations': changed_rows(added, tree, data['resolver'])}))
    index_asks(data, [ask for name in sorted(files, key=Path) for ask in files[name]])
    return data
