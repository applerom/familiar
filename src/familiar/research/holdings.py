# START_MODULE_CONTRACT: MOD-HOLDINGS
# PURPOSE: Find local papers and earlier readings in a rebuildable, host-private SQLite index.
# PRD_REF: docs/PRD.md#SOURCE-SEARCH
# INVARIANTS:
# - the caller supplies bytes and a private cache connection, never a path for the engine to write [review: engine lead]
# - one row retains its family, source and literal reading; a name hit never asserts identity [review: engine lead]
# CHANGES_WITH:
# - MOD-NAME-KEY
# - MOD-ACT-NAMES
# :END_MODULE_CONTRACT
"""Offline research only. Never include these rows in a reader or publication."""
import csv
import io
import json
import re
import unicodedata
from collections import defaultdict
from functools import lru_cache

from .act_names import act_entries

# Keep postings separate from the original rows. A host may supply negative rowids
# for a second, append-only corpus and keep its messages entirely in that corpus.
SCHEMA = """
CREATE TABLE IF NOT EXISTS item(
 id INTEGER PRIMARY KEY, family TEXT, path TEXT, part TEXT, kind TEXT, data TEXT, scope TEXT);
CREATE INDEX IF NOT EXISTS origin ON item(family,path);
CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(
 terms, content='', contentless_delete=1, detail=none);
CREATE TABLE IF NOT EXISTS spelling(family TEXT,path TEXT,kind TEXT,label TEXT,forms TEXT);
CREATE TABLE IF NOT EXISTS pair(item INTEGER REFERENCES item ON DELETE CASCADE,
 surname TEXT, place TEXT, parish TEXT);
CREATE INDEX IF NOT EXISTS by_item ON pair(item);
"""
WORD = re.compile(r'[^\W_]+')
# Only adjacent components, never three numbers scattered across the page.
CALL = re.compile(r'(?<!\d)(\d{1,6})\s*(?:[/_.–-]|,?\s*(?:оп(?:ись)?|op)\.?)\s*'
                  r'(\d{1,5})\s*(?:[/_.–-]|,?\s*(?:д(?:ело)?|dz)\.?)\s*(\d{1,7})(?!\d)', re.I)
YEAR = re.compile(r'(?<!\d)(1[5-9]\d\d|20\d\d)(?:\s*[-–—]\s*(1[5-9]\d\d|20\d\d))?(?!\d)')
NAME_ENDINGS = ('a', 'u', 'om', 'em', 'e', 'i', 'ej', 'ow', 'ew', 'ym', 'ych', 'am', 'ami', 'ach', 'y', 'ymi', 'ogo', 'oj')
PLACE_ENDINGS = ('a', 'u', 'e', 'i', 'y', 'oj', 'om', 'ach', 'ow', 'am', 'ami', 'ie')


def strings(value):
    """Values, including literal field captions, without JSON syntax."""
    if isinstance(value, dict):
        for key, part in value.items():
            if ' ' in key or not key.isascii():
                yield key
            yield from strings(part)
    elif isinstance(value, list):
        for part in value:
            yield from strings(part)
    elif value is not None and not isinstance(value, bool):
        yield str(value)


def text(value):
    return '\n'.join(strings(value))


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def reference(m):
    return 'ref' + 'x'.join(str(int(x)) for x in m.groups())


def close_word(a, b):
    """At most one insertion, deletion, substitution or adjacent transposition."""
    if len(a) > len(b):
        a, b = b, a
    if len(b) - len(a) > 1:
        return False
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            if len(a) < len(b):
                return a[i:] == b[i + 1:]
            return a[i + 1:] == b[i + 1:] or (a[i:i + 2] == b[i:i + 2][::-1] and a[i + 2:] == b[i + 2:])
    return True


def rows(path, raw):
    """Keep row boundaries, including quoted newlines, and physical line numbers."""
    if path.endswith('.jsonl'):
        for i, line in enumerate(raw.splitlines(), 1):
            if line.strip():
                yield str(i), 'search' if path.startswith('searches/') else 'journal', json.loads(line)
    elif path.endswith(('.tsv', '.csv')):
        reader = csv.reader(io.StringIO(raw), delimiter='\t' if path.endswith('.tsv') else ',')
        header = None
        for row in reader:
            if not row or row[0].startswith('# '):
                continue
            if header is None:
                if not row[0].isdigit():
                    header = row
                    continue
                header = []
            cells = {header[i] if i < len(header) and header[i] not in header[:i] else f'#{i+1}': v
                     for i, v in enumerate(row) if v}
            if cells:
                yield str(reader.line_num), 'table', cells
    elif path == 'research/access.json':
        for place in json.loads(raw)['places']:
            for book in place['books']:
                yield book['id'], 'access', {'place': place['place'], 'lines': place.get('lines'), **book}
    elif path == 'sources/series.json':
        for series in json.loads(raw)['series']:
            yield series['id'], 'series', series
    else:
        record = json.loads(raw)
        role = record.get('record_role')
        yield '', role if role in ('analysis', 'catalogue', 'research-trace') else 'record', record


def primary(record):
    """The search target, the collector's comparison and their file names are not readings."""
    return {k: record[k] for k in ('fields', 'reading', 'acts', 'person', 'people', 'relatives',
                                  'events', 'fate', 'observations', 'people_index') if k in record}


def dated(data, kind, start, end):
    """Overlap with stated years. Do not use the collector's timestamp."""
    if kind == 'record':
        data = [primary(data), data.get('date'), data.get('title'), data.get('source', {}).get('book')]
    elif kind == 'table':
        data = list(data.values())
    elif kind in ('search', 'journal') and isinstance(data, dict):
        data = [data.get('coverage'), data.get('query')]
    elif isinstance(data, dict):
        data = {k: v for k, v in data.items() if k not in ('date', 'at', 'by', 'report', 'url', 'id')}
    return any(int(a) <= end and int(b or a) >= start for a, b in YEAR.findall(text(data)))


class Holdings:
    """One local index. The host owns the transaction, freshness and all filesystem I/O."""

    def __init__(self, db, rules=None):
        self.db = db
        self.rules = rules
        self.token = lru_cache(maxsize=80000)(self._token)
        self.aliases = defaultdict(dict)
        for kind, label, forms in db.execute('SELECT kind,label,forms FROM spelling'):
            self._group(kind, label, json.loads(forms))

    def _token(self, word):
        if word.isdigit():
            return (word.lstrip('0') or '0') if len(word) >= 6 else word
        if self.rules:
            word = self.rules.translit(word)
        word = word.replace('ł', 'l').replace('ż', 'zh').replace('č', 'cz').replace('š', 'sz')
        word = ''.join(c for c in unicodedata.normalize('NFKD', word) if not unicodedata.combining(c))
        if self.rules:
            word = (word.replace('sh', 'sz').replace('ch', 'cz').replace('v', 'w')
                    .replace('ya', 'ia').replace('yu', 'iu'))
            if word.endswith(('ai', 'ay')):
                word = word[:-1] + 'j'
        return word

    def tokens(self, value):
        for m in CALL.finditer(value):
            yield reference(m)
        for word in WORD.findall(value.casefold()):
            if term := self.token(word):
                yield term

    def post(self, rowid, value):
        self.db.execute('INSERT INTO words(rowid,terms) VALUES(?,?)',
                        (rowid, ' '.join(set(self.tokens(value)))))

    def _group(self, kind, label, forms):
        # A phrase is never split into independent aliases (e.g. "New" and "Town").
        keys = {self.token(w.casefold()) for w in [label, *forms] if w and WORD.fullmatch(w)}
        groups = self.aliases[kind]
        for word in list(keys):
            if word in groups:
                keys.update(groups[word][1])
        for word in keys:
            groups[word] = (label, keys)

    def dictionary(self, family, path, raw):
        data = json.loads(raw)
        for entry in data.get('variant', []):
            if entry['kind'] in ('surname', 'place'):
                forms = [f['text'] for f in entry['forms']]
                self.db.execute('INSERT INTO spelling VALUES(?,?,?,?,?)',
                                (family, path, entry['kind'], entry['canonical'], dump(forms)))
        for clan in data.get('surname_forms', []):
            self.db.execute('INSERT INTO spelling VALUES(?,?,?,?,?)',
                            (family, path, 'surname', clan['form'], dump(clan.get('variants', []))))

    def forms(self, word, kind):
        term = self.token(word.casefold())
        group = self.aliases[kind]
        bases = {term}
        if kind == 'surname' and self.rules:
            stem = self.token(self.rules.stem(word))
            if stem and len(stem) >= 4:
                bases.add(stem)
        endings = PLACE_ENDINGS if kind == 'place' else NAME_ENDINGS
        for suffix in endings:
            if term.endswith(suffix) and term[:-len(suffix)] in group:
                bases.add(term[:-len(suffix)])
        if kind == 'place' and len(term) > 4:
            for ending in PLACE_ENDINGS:
                if term.endswith(ending):
                    root = term[:-len(ending)]
                    bases.update(candidate for ext in ('a', 'o', 'y', 'i') if (candidate := root + ext) in group)
        for base in list(bases):
            if base in group:
                bases.update(group[base][1])
        forms = set(bases)
        for base in bases:
            if len(base) < 4:
                continue
            if kind == 'place' and base.endswith(('a', 'y', 'i', 'o')):
                base = base[:-1]
            if kind == 'surname' and base.endswith(('ski', 'cki')):
                forms.update(base[:-1] + s for s in ('a', 'oj', 'ij', 'aja', 'iego', 'ich', 'ogo', 'iej'))
            forms.update(base + suffix for suffix in endings)
        return forms

    def suggest(self, word):
        """One edit, from known surnames only. The caller must label a suggestion."""
        term = self.token(word.casefold())
        if len(term) >= 5 and term not in self.aliases['surname']:
            return sorted({label for key, (label, _) in self.aliases['surname'].items()
                           if key != term and close_word(key, term)})
        return []

    def forget(self, family, path):
        args = family, path
        self.db.execute('DELETE FROM words WHERE rowid IN (SELECT id FROM item WHERE family=? AND path=?)', args)
        self.db.execute('DELETE FROM item WHERE family=? AND path=?', args)
        self.db.execute('DELETE FROM spelling WHERE family=? AND path=?', args)

    def pairs(self, record):
        """A pairing for discovery needs a literal surname and a specific location.
        A target surname, an entire book, a parish or a candidate identity is insufficient.
        """
        for _, act in act_entries(record):
            for name in act.get('named', []):
                if name.get('doubt'):
                    continue
                place = name.get('place') or act.get('place')
                for field in ('surname', 'maiden'):
                    if name.get(field) and place:
                        yield name[field], place, act.get('parish') or ''
        scope = record.get('place_scope') or {}
        place, surname = scope.get('place'), scope.get('surname')
        if isinstance(place, str) and isinstance(surname, str) and WORD.fullmatch(surname):
            # In a book of many villages, the scope can name a different place from this act.
            villages = {a.get('place') for _, a in act_entries(record) if a.get('place')}
            if villages and place.split(',')[0].strip() not in villages:
                return
            literal = text([record.get('reading'), record.get('person'), record.get('fields')])
            if surname[0].isupper() and self.token(surname.casefold()) in set(self.tokens(literal)):
                yield surname, place.split(',')[0].strip(), ''

    def add(self, family, path, raw, context=''):
        for part, kind, data in rows(path, raw):
            scope = context if kind == 'table' else ''
            self.insert(family, path, part, kind, data, scope)

    def insert(self, family, path, part, kind, data, scope=''):
        rowid = self.db.execute('INSERT INTO item(family,path,part,kind,data,scope) VALUES(?,?,?,?,?,?)',
                                (family, path, part, kind, dump(data), scope)).lastrowid
        if kind == 'record':
            # Do not let a query, a version, or a proposed link put someone in the paper.
            value = [primary(data), data.get('title'), data.get('source'),
                     (data.get('place_scope') or {}).get('place'), data.get('date')]
            for surname, place, parish in set(self.pairs(data)):
                if surname.isalpha() and place.isalpha() and min(len(surname), len(place)) >= 4:
                    self.db.execute('INSERT INTO pair VALUES(?,?,?,?)', (rowid, surname, place, parish))
        elif kind == 'table':
            value = list(data.values())
        else:
            value = data
        self.post(rowid, text(value) + '\n' + scope)

    def basis(self, record, groups):
        """Keep hits in paths, in commentary and in the actual reading distinguishable."""
        caption = [record.get('title'), (record.get('place_scope') or {}).get('place'),
                   record.get('source', {}).get('book')]
        direct = [record.get(k) for k in ('person', 'reading', 'acts', 'people', 'relatives', 'events')]
        fields = record.get('fields') or {}
        literal = set(self.tokens(text(direct)))
        location = set(self.tokens(text(caption)))
        available = literal | location | set(self.tokens(text(fields)))
        if not all(g & available for g in groups):
            return 'locator'
        for _, act in act_entries(record):
            words = set(self.tokens(text(act)))
            if all(g & words for g in groups):
                return 'act'
        if groups[0] & literal:
            return 'reading'
        if groups[0] & set(self.tokens(text(record.get('title')))):
            return 'title'
        return 'fields'

    def book_years(self, start, end):
        """A dated ledger entry can locate an undated sheet. Keep this attribution distinct."""
        books = defaultdict(list)
        for family, part, raw in self.db.execute("SELECT family,part,data FROM item WHERE kind='access'"):
            data = json.loads(raw)
            years = str(data.get('years', ''))
            if not years.isdecimal() or not start <= int(years) <= end:
                continue
            holder = set(WORD.findall(text(data.get('holder'))))
            codes = {code for code in holder if len(code) >= 3 and code.isupper()}
            for ref in CALL.finditer(text(data.get('reference'))):
                books[family, reference(ref)].append((codes, part, years))
        return books

    @staticmethod
    def from_ledger(books, row):
        source = row['data'].get('source', {})
        holder = text([source.get('holder'), source.get('archive')])
        for ref in CALL.finditer(holder):
            for codes, part, year in books.get((row['family'], reference(ref)), []):
                if codes.intersection(WORD.findall(holder)):
                    return f'research/access.json:{part} ({year})'
        return ''

    def neighbours(self, place):
        forms = self.forms(place, 'place')
        rows = list(self.db.execute("SELECT DISTINCT place,parish FROM pair WHERE parish != ''"))
        parishes = {p for v, p in rows if self.token(v.casefold()) in forms}
        return sorted({v for v, p in rows if p in parishes and self.token(v.casefold()) not in forms})

    def matches(self, groups, *, messages=False):
        """Each group is required, any form in the group. No raw FTS syntax from the user."""
        if not groups or not all(any(g) for g in groups):
            return
        expression = ' AND '.join('(' + ' OR '.join('"' + term.replace('"', '""') + '"'
                                                    for term in sorted(g) if term) + ')' for g in groups)
        if messages:
            for (rowid,) in self.db.execute('SELECT rowid FROM words WHERE words MATCH ? AND rowid<0', (expression,)):
                yield -rowid
        else:
            sql = ('SELECT family,path,part,kind,data,scope FROM words JOIN item ON id=words.rowid '
                   'WHERE words MATCH ? AND words.rowid>0')
            for family, path, part, kind, data, scope in self.db.execute(sql, (expression,)):
                yield dict(family=family, path=path, part=part, kind=kind, data=json.loads(data), scope=scope)
