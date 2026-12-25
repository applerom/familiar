# START_MODULE_CONTRACT: MOD-PAPER-WITHDRAWALS
# PURPOSE: Read a family's reversible withdrawal decisions and permanent erasure marks in its projections.
# PRD_REF: docs/PRD.md#FAMILY-DESK
# INVARIANTS:
# - paper identities are joined by declared references and exact bytes [review: fixture walk]
# - withdrawal severs paper references while leaving the family's claims [review: fixture walk]
# CHANGES_WITH:
# - MOD-DESK-BUILD (stale output rejection)
# - MOD-FAMILY-WRITER (input binding)
# :END_MODULE_CONTRACT
"""The family decisions used by every reader projection."""

import json
import re
from hashlib import sha256

PATH = 'family/paper-withdrawals.jsonl'
KIND = 'paper_withdrawal'
REASONS = {'working-note', 'private-document', 'not-ours'}


def paper_id(value):
    return (isinstance(value, str) and 0 < len(value) <= 200
            and bool(re.fullmatch(r'[\w.:-]+|/(?:[\w.-]+/)*[\w.-]+', value))
            and not {'.', '..'}.intersection(value.split('/')))


def path(instance):
    return getattr(instance, '_paper_withdrawals', None) or instance._inside(PATH)


def stamp(instance):
    file = path(instance)
    return sha256(file.read_bytes()).hexdigest() if file.is_file() else None


def rows(instance):
    file = path(instance)
    result = {}
    if file.is_file():
        for line in file.read_text(encoding='utf-8-sig').splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError(f'Expected a paper decision in {PATH}')
            paper = row.get('paper')
            if not paper_id(paper) or paper in result or row.get('reason') not in REASONS:
                raise ValueError(f'Invalid or repeated paper decision in {PATH}')
            result[paper] = row
    return result


class Withdrawals:
    def __init__(self, instance):
        self.decisions = rows(instance)
        self.refs = {(kind, paper): row for paper, row in self.decisions.items()
                     for kind in (('asset',) if paper.startswith('/') else ('record', 'source'))}
        self.digests = {digest for row in self.decisions.values() for digest in row.get('sha256', [])}
        self.erased_sizes = {size for row in self.decisions.values() for size in row.get('sizes', [])}
        for row in self.decisions.values():
            self.refs.update({('asset', asset): row for asset in row.get('assets', [])})
            self.refs.update({('source', sid): row for sid in row.get('aliases', [])})

    def __bool__(self):
        return bool(self.decisions)

    def linked(self, ref):
        if not isinstance(ref, str):
            return None
        return self.refs.get(('source', ref)) or self.refs.get(('record', ref)) or self.refs.get(('asset', ref))

    @property
    def assets(self):
        return {value for kind, value in self.refs if kind == 'asset'}

    def add_links(self, parents, root):
        """Use the document projector's equivalences, including shared scans."""
        grouped = {root(ref): row for ref, row in self.refs.items() if ref in parents}
        for ref in parents:
            if row := grouped.get(root(ref)):
                self.refs.setdefault(ref, row)

    def recognize_erased(self, parents):
        if not self.erased_sizes:
            return
        from .writer import input_digest

        by_digest = {digest: row for row in self.decisions.values() for digest in row.get('sha256', [])}
        for kind, file in parents:
            if kind == 'capture' and file.stat().st_size in self.erased_sizes:
                if row := by_digest.get(input_digest(file)):
                    self.refs[(kind, file)] = row

    def add_media(self, manifest):
        # A registered copy can be bound by provenance or digest, even without a graph use.
        assets = manifest.get('assets', [])
        for item in assets:
            origin = item.get('origin')
            record = origin.get('record') if isinstance(origin, dict) else None
            asset = '/' + item['export']
            if row := self.linked(record) or self.linked(item.get('source_id')) or self.refs.get(('asset', asset)):
                self.refs[('asset', asset)] = row
                self.digests.update(filter(None, (item.get('sha256'), item.get('source_sha256'))))
        if self.digests:
            row = next(iter(self.decisions.values()))
            for item in assets:
                if self.digests.intersection((item.get('sha256'), item.get('source_sha256'))):
                    self.refs.setdefault(('asset', '/' + item['export']), row)

    def blocks_document(self, node):
        return bool(self.refs) and any(self.linked(node[key]) for key in ('record', 'sid', 'sourceSid') if key in node)

    def fact(self, node):
        """Retain the claim and sever its document pointers. Add honest oral attribution."""
        cited = [*(node.get('sources') or []), *(node.get('provenance') or [])]
        if node.get('record'):
            cited.append(node['record'])
        affected = [row for ref in cited if (row := self.linked(ref))]
        if not affected:
            return node
        result = dict(node)
        for key in ('sources', 'provenance'):
            if key in node:
                result[key] = [ref for ref in node[key] if not self.linked(ref)]
        if self.linked(node.get('record')):
            result.pop('record')
        # These fields can carry the wording or name of a specific paper.
        for key in ('basis', 'source_text'):
            result.pop(key, None)
        if any(row['reason'] == 'working-note' for row in affected):
            result['toldBy'] = next((row['giver']['name'] for row in affected
                                    if row['reason'] == 'working-note' and row.get('giver')), '')
        return result
