# START_MODULE_CONTRACT: MOD-RESEARCH-TOUCHES
# PURPOSE: Show the reader who saves a record what it touches at home: earlier records of the yard, open questions, namesakes in the place.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - it only shows: no person is merged, no weight moved, no file written [review: engine lead]
# - a failure here never turns a saved record into a refusal [review: engine lead]
# - a join by the father's name alone, without a shared place, is told as a hint [review: engine lead]
# - a person who may be living is shown by name alone [review: engine lead]
# CHANGES_WITH:
# - MOD-RESEARCH-CLI (the answer of research document, research touches)
# - MOD-MATCH-SCORE (name and place classes)
# - docs/research-coverage.md
# :END_MODULE_CONTRACT
"""What one record touches at home. Several readers see one yard in several books; each has to see the others."""
import json
import re
from collections import Counter

from familiar.instance.gate import boundary, file_bytes, files_under, fixed_inputs, shared
from familiar.tree.name_spelling import EQUIVALENTS, given_row, modern

from .act_names import VISITORS, act_entries, participants
from .coverage_evidence import RESEARCH_TRACE, place_scope
from .holdings import text as flat
from .match_score import Context
from .name_key import Key

WORD = re.compile(r'[^\W\d_]+|\d+')
YEAR = re.compile(r'(?<!\d)(1[5-9]\d\d|20[0-2]\d)(?!\d)')
BORN = re.compile(r'рожд|born|birth|urodz|^год$|^year$|^rok$', re.IGNORECASE)
NAME_FIELD = re.compile(r'^(?:имя|фио|ф\. ?и\.|name|imię|person)', re.IGNORECASE)
PARENTS = re.compile(r'\bот(?:ец|ц)|\bмат(?:ь|ер)|родител|father|mother|parent|ojc|ojciec|matk|rodzic', re.IGNORECASE)
PLACE_FIELD = re.compile(r'мест|жил|прожив|дерев|place|village|resid|miejsc|wieś', re.IGNORECASE)
CHILD = r'(?:сынъ?|дочь|доч\.|д[ѣе]ти|syn|córka|dzieci|son|daughter|child(?:ren)?)'
# Words of a reading that change a kinship question, literal, in the languages the acts are written in.
SIGNS = (
    ('mother', rf'{CHILD}\s+(?:ея|её|ее|jej|of hers)\b|\b(?:её|ея|her|jej)\s+(?:сынъ?|дочь|son|daughter|child|syn|córka)\b|(?:\bд[ѣе]в(?:\.|иц\w+|ка\b)|\bpann[aąy]\b|\bvirgo\b|\bspinster\b|\bunmarried\b)'
               rf'[\s\d.,·;:]{{0,14}}(?:(?:и|i|and|ея|её|jej|her)\s+){{0,2}}{CHILD}|незаконн\w*|вн[ѣе]брачн\w*|nieślubn\w*|nieprawego|illegit\w*|байстр\w*'),
    ('second', r'\bвтор(?:ая|ой|ою|ымъ?|ое)\s+(?:жена|жены|женой|брак\w*|мужъ?)|\b2[- ]?(?:я|й|ая)\s+(?:жена|мужъ?)|\bdrug(?:a|iej|i|iego)\s+(?:żon\w*|mąż|męż\w*|małż\w*)|'
               r'\bsecond\s+(?:wife|husband|marriage)|secundo\s+vot\w*'),
    ('step', r'\bпасын\w*|\bпадчериц\w*|\b[ов]?отчим\w*|\bмачех\w*|\bприемн\w+|\bприёмн\w+|\bвоспитанн\w+|\bpasierb\w*|\bojczym\w*|\bmacoch\w*|\bprzybran\w+|'
             r'\bstep(?:son|daughter|child|mother|father)\b|\badopted\b'),
    ('widow', r'\bвдов\w*|\bwdow\w*|\bvidu[aus]+\b|\bwidow(?:er|ed)?\b'),
    ('died', r'\bумер\w*|\bпомер\w*|\bскончал\w*|\bzmar\w*|\bumar\w*|\bmortu\w*|\bdied\b|\bdeceased\b'),
    ('left', r'\bвыбыл\w*|\bуш[её]лъ?\b|\bушла\b|\bпере(?:ш[её]л|шла|вед[её]н|ехал|селил)\w*|\bвъ? (?:солдат|рекрут)\w*|\bрекрут\w*|\bб[ѣе]жал\w*|\bprzeni\w+|\bwyszed\w*|\bwyszł\w*|'
             r'\bmoved\b|\bemigrated\b|\bleft\b'))
SIGNS = tuple((kind, re.compile(pattern, re.IGNORECASE)) for kind, pattern in SIGNS)
# A district's adjective and the "Old", "Great" of a double name fit too many places to tell one.
NOT_A_VILLAGE = re.compile(r'(?:ск|цк)(?:ий|ая|ое|ого|ом|ій|і)$|(?:ski|ska|skie|skiego)$|'
                           r'^(?:стар|нов|больш|мал|верхн|нижн|star|now|wielk|mał|great|little|old|new|upper|lower)(?:ые|ое|ая|ий|ый|ие|ых|e|a|y|i|o|)$', re.IGNORECASE)
CLERKS = {'Marianna': 'Maria', 'Maryanna': 'Maria', 'Marjanna': 'Maria', 'Helena': 'Helena'}  # one woman, two books
PAIRS = (('father', 'mother'), ('groom', 'bride'), ('father', 'spouse'), ('deceased', 'spouse'), ('groom-father', 'groom-mother'),
         ('bride-father', 'bride-mother'))
AGE_SLIP = 4  # years an age in a yard book wanders
LIFE = 85  # years between a baptism and the last paper that can still name the same man by his father
BAPTISED = re.compile(r'bapt|birth|крещ|рожд|chrz|chrzest|urodz', re.IGNORECASE)
# "Pyotr Antonov", "Piotr Antonowicz", "Anna Antonovna": the father's name inside the child's own.
PATRONYMIC = re.compile(r'^([^\W\d_]{2,}?)(?:[оеё]вич|[оеё]вн[аы]|[оеё]в[аы]?|ич|ичн[аы]|иничн[аы]|ин|[oe]wicz(?:a|ow[ay])?|[óo]wn[ay]|[oe]vi?ch|[oe]vna)$', re.IGNORECASE)
FATHERS = {'groom': 'groom-father', 'bride': 'bride-father', 'deceased': 'father'}


@boundary('research')
def touches(instance, records, *, limit=5):
    """[(record id, text)] for saved records, by id or as read. Nothing found is an empty text."""
    with fixed_inputs():
        home = Home(instance)
        return [(rid, home.show(rid, limit)) for rid in records]


def primary(record):
    """What was read, not what the reader concluded; the fields only when no reading was kept."""
    if isinstance(record.get('reading'), str) and record['reading'].strip():
        return record['reading']
    return flat(record.get('fields'))


def year_of(record):
    for act in record.get('acts') or []:
        if isinstance(act, dict) and (found := YEAR.search(str(act.get('date') or ''))):
            return int(found[1])
    fields = record.get('fields') if isinstance(record.get('fields'), dict) else {}
    for value in (record.get('date'), record.get('title'), *(v for k, v in fields.items() if BORN.search(k)), record.get('reading')):
        if isinstance(value, (str, int)) and (found := YEAR.search(str(value))):
            return int(found[1])
    return None


def segments(reading):
    return [part.strip(' «»"') for part in re.split(r'\s·\s|[;\n]|»\s*«', reading)]


def signs(record):
    """(kind, literal excerpt) for each word that changes a kinship question."""
    reading, out, taken = primary(record), [], set()
    for kind, pattern in SIGNS:
        for hit in pattern.finditer(reading):
            start = hit.start()
            parts = segments(reading[:start])
            tail = segments(reading[start:hit.end() + 40])
            size = len(segments(hit[0]))
            # The words before a child or a wife say whose: keep the nearest piece that has a name in it.
            head = parts[-1:] if re.search(r'[^\W\d_]{3}', parts[-1] if parts else '') else [p for p in parts if re.search(r'[^\W\d_]{3}', p)][-1:]
            excerpt = re.sub(r'\s+', ' ', ' · '.join(p[-60:] for p in head) + (' ' if reading[start - 1:start] == ' ' and head == parts[-1:] else ' · ')
                             + ' · '.join(tail[:size])).strip(' ·')
            if excerpt not in taken and not any(abs(start - s) < 25 for s in taken if isinstance(s, int)):
                taken |= {excerpt, start}
                out.append((kind, excerpt[:110]))
    return out


class Home:
    """The family's records, questions and people, read once for any number of saved records."""

    def __init__(self, instance):
        self.instance, self.ctx = instance, Context(instance)
        self.letters, self.classes, self.surnames = {}, {}, {}
        self.lang = 'ru' if instance.source_language == 'ru' else 'en'

    def raw(self):
        def read():
            out = {}
            for path in files_under(self.instance.path('records')):
                if path.suffix == '.json':
                    text = file_bytes(path).decode('utf-8-sig', 'replace')
                    out[path.stem] = text, text.lower()
            return out
        return shared(self.instance, 'touch-raw-records', read)

    def record(self, rid):
        raw = self.raw().get(rid)
        if raw is None:
            raise ValueError(f'{rid}: no such record; give the id of a file in records/')
        return json.loads(raw[0])

    def given(self, word):
        """Name classes shared by the languages of the acts, or an empty set for a word that is no given name."""
        if word not in self.classes:
            plain = modern(word).replace('ё', 'е')
            pair = EQUIVALENTS.get(plain.casefold())
            row = given_row(plain)
            known = self.ctx.given.get(self.ctx.word(plain)) or set()
            name = pair[0] if pair else row and row.get('pl')
            self.classes[word] = frozenset(known) | ({CLERKS.get(name, name)} if name else set()) if word[:1].isupper() and len(word) > 2 else frozenset()
        return self.classes[word]

    def skeleton(self, word):
        """A village as the ear keeps it: consonants, the clerk's vowels and the script left out."""
        if word not in self.letters:
            text = Key.fold(self.ctx.key.translit(word) if self.ctx.key else word)
            for a, b in (('kh', 'h'), ('ch', 'h'), ('sh', 's'), ('sz', 's'), ('v', 'w'), ('j', '')):
                text = text.replace(a, b)
            text = re.sub(r'(.)\1+', r'\1', text)
            self.letters[word] = text[:1] + re.sub(r'[aeiouy]', '', text[1:])
        return self.letters[word]

    def places(self, value):
        """Villages written in a place: its head first; the parish only when nothing else is named."""
        for part in re.split(r'[,;(]', str(value or '')):
            if words := [w for w in re.findall(r'[^\W\d_]+', part) if w[:1].isupper() and len(w) >= 4 and not NOT_A_VILLAGE.search(w)]:
                return words
        return []

    def surname_pattern(self, surnames):
        from .search_variants import _expand
        stems = set()
        for surname in surnames:
            forms = [surname, *_expand(self.instance, surname, 'surname')]
            for clan in self.clans():
                if self.ctx.surname_class(surname) in {self.ctx.surname_class(f) for f in clan}:
                    forms += clan
            for form in forms:
                word = max(re.findall(r'[^\W\d_]+', modern(form)), key=len, default='')
                if len(word) >= 4:
                    stems.add(re.sub(r'(?:[aeiouyąęаеёиоуыэюяьй]|sk[ia]|ск(?:ий|ая))+$', '', word) if len(word) > 5 else word)
        stems = self.stems = {s for s in stems if len(s) >= 4}
        return re.compile(r'(?<![^\W\d_])(?:' + '|'.join(f'[{s[0].upper()}](?i:{re.escape(s[1:])})' for s in sorted(stems, key=len, reverse=True))
                          + r')[^\W\d_]{0,6}') if stems else None

    def clans(self):
        def read():
            from familiar.tree.builder import read_json
            return [[f for f in (row.get('form'), *row.get('variants', [])) if f]
                    for row in read_json(self.instance.path('tree_metadata'), {}).get('surname_forms', [])]
        return shared(self.instance, 'touch-clans', read)

    def focus(self, record):
        """(surnames, villages) the record is about."""
        scope, named = place_scope(record) or {}, list(participants(record))
        surnames = [s.strip() for s in re.split(r'[,;/()]', scope.get('surname', '')) if len(s.strip()) >= 4]
        if not surnames:
            surnames = [s for s, _ in Counter(row[k] for row in named for k in ('surname', 'maiden') if row.get(k)).most_common(2)]
        if not surnames:
            surnames = [n['surname'] for pid in record.get('subjects') or [] if isinstance(pid, str)
                        for n in (self.people().get(pid) or {}).get('names') or [] if n.get('surname')][:2]
        fields = record.get('fields') if isinstance(record.get('fields'), dict) else {}
        written = [scope.get('place'), *(a.get('place') for a in record.get('acts') or [] if isinstance(a, dict)),
                   *(v for k, v in fields.items() if PLACE_FIELD.search(k) and isinstance(v, str))]
        villages = list(dict.fromkeys(w for value in written for w in self.places(value)[:2]))
        return surnames, villages[:4]

    def named(self, record):
        """People as read: (name classes, the name as written, about what year born or None)."""
        text, year = primary(record), year_of(record)
        if not record.get('acts'):  # an index entry names its person in the title or a field, its reading may only comment
            fields = record.get('fields') if isinstance(record.get('fields'), dict) else {}
            text = flat([record.get('title'), [v for k, v in fields.items() if NAME_FIELD.search(k)], record.get('reading') or fields])
        out, tokens = [], [(m[0], m.start()) for m in WORD.finditer(text)]
        for n, (word, _) in enumerate(tokens):
            if word[0].isdigit() or not (classes := self.given(word)):
                continue
            born = None
            for later, _ in tokens[n + 1:n + 6]:
                if later.isdecimal():  # a footnote mark is a digit too, and no number
                    number = int(later)
                    if number <= 105 and year:
                        born = year - number
                    elif 1700 <= number <= 2010:
                        born = number
                    break
                if self.given(later) and not re.search(r'(?:ич|вна|wicz|wna)ъ?$', later):
                    break
            out.append((classes, word, born))
        seen = set().union(*(c for c, _, _ in out)) if out else set()
        own, guests = set(), set()
        for row in participants(record):
            classes = self.role_name(row)
            (guests if row.get('role') in VISITORS else own).update(classes)
            if classes and not classes & seen:
                out.append((classes, row.get('written') or row['given'], None))
        return [p for p in out if not p[0] & (guests - own)]  # a godparent or a witness is no one of the house

    def role_name(self, row):
        words = str(row.get('given') or '').split()
        return self.given(words[0]) if words and not row.get('doubt') else frozenset()

    def couples(self, record):
        """Husband and wife named together: in a parish book they tell a house better than any age."""
        out = []
        for _, act in act_entries(record):
            rows = {}
            for row in act.get('named') or []:
                if isinstance(row, dict):
                    rows.setdefault(row.get('role'), []).append(row)
            for man, woman in PAIRS:
                if len(rows.get(man, ())) == len(rows.get(woman, ())) == 1:
                    a, b = self.role_name(rows[man][0]), self.role_name(rows[woman][0])
                    if a and b:
                        out.append((a, b, f"{rows[man][0]['given']} + {rows[woman][0]['given']}"))
        return out

    def father_named(self, word):
        """Name classes of the father a patronymic holds: Матвеев → Матвей, Игнатьевич → Игнатий, Павлов → Павел."""
        if not (hit := PATRONYMIC.match(modern(word))):
            return frozenset()
        root = hit[1]
        bare = root.removesuffix('ь')
        tries = (root, root + 'й', bare + 'ий', root + 'а', bare + 'я', root[:-1] + 'е' + root[-1], root.replace('йл', 'ил'), root + 'y', root + 'j', root + 'a')
        return next((classes for form in tries if (classes := self.given(form[:1].upper() + form[1:]))), frozenset())

    def children(self, record, pattern):
        """People of the surname whose father is known: (name classes, father's classes, as written, born, year).
        A baptism names the father himself, a later paper only leaves him in the patronymic."""
        out, year = [], year_of(record)
        ages = [(classes, born) for classes, _, born in self.named(record) if born]

        def add(row, father, when, born):
            name = self.role_name(row)
            if name and father:
                known = {b for c, b in ages if c & name}
                out.append((name, father, row.get('written') or row['given'], born or (known.pop() if len(known) == 1 else None), when))

        for _, act in act_entries(record):
            rows = [row for row in act.get('named') or [] if isinstance(row, dict)]
            when = int(found[1]) if (found := YEAR.search(str(act.get('date') or ''))) else year
            fathers = [row for row in rows if row.get('role') == 'father']
            baptism = bool(BAPTISED.search(str(act.get('event') or '')))
            head, seen = fathers[0] if baptism and len(fathers) == 1 else None, False
            for row in rows:
                role, own = row.get('role'), None
                if not baptism and role in {'father', 'mother'}:  # a yard lists one family after another
                    head, seen = (row, False) if role == 'father' else (None if seen else head, False)
                elif role == 'child':
                    own, seen = head, True
                elif role in FATHERS:
                    own = next((r for r in rows if r.get('role') == FATHERS[role]), None)
                clan = flat([row.get('surname'), row.get('written'), own and [own.get('surname'), own.get('written')]])
                if role in VISITORS - {'signer'} or not pattern.search(clan):
                    continue
                father = self.role_name(own) if own else self.father_named(str(row.get('patronymic') or ''))
                add(row, father, when, when if baptism and role == 'child' else None)
        words = [m[0] for m in re.finditer(r'[^\W\d_]+', flat([record.get('title'), primary(record)]))]
        for n, word in enumerate(words[:-1]):
            if not pattern.fullmatch(words[n + 2] if n + 2 < len(words) else '') and not (n and pattern.fullmatch(words[n - 1])):
                continue
            if (name := self.given(word)) and (father := self.father_named(words[n + 1])):
                add({'given': word, 'written': f'{word} {words[n + 1]}'}, father, year, None)
        return out

    def same_father(self, mine, theirs):
        """The one pair of two papers that can be one child of one father, or None: (written here, written there, years apart)."""
        best = None
        for name, father, here, born, when in mine:
            for other, sire, there, born2, when2 in theirs:
                if not name & other or not father & sire:
                    continue
                if born and born2:
                    fits, gap = abs(born - born2) <= AGE_SLIP, abs(born - born2)
                elif born or born2:
                    later = (when2 if born else when) or 0
                    fits, gap = 0 <= later - (born or born2) <= LIFE, LIFE
                else:
                    fits, gap = bool(when and when2) and abs(when - when2) <= LIFE, 2 * LIFE
                if fits and (best is None or gap < best[2]):
                    best = here, there, gap
        return best

    def main(self, record):
        """Whom the act is about: the couple, the deceased, the one child baptised."""
        found = set()
        for _, act in act_entries(record):
            rows = [row for row in act.get('named') or [] if isinstance(row, dict)]
            children = [row for row in rows if row.get('role') == 'child']
            for row in rows:
                if row.get('role') in {'groom', 'bride', 'deceased'} or len(children) == 1 and row is children[0]:
                    found |= self.role_name(row)
        return found

    def titled(self, record):
        """The one person an index entry is about: a given name beside the surname in its title or name field."""
        fields = record.get('fields') if isinstance(record.get('fields'), dict) else {}
        words = re.findall(r'[^\W\d_]+', flat([[v for k, v in fields.items() if NAME_FIELD.search(k)], record.get('title')]))[:6]
        return next((c for w in words if (c := self.given(w))), frozenset())

    def people(self):
        from familiar.tree.builder import research_graph
        return research_graph(self.instance)['people']

    def records(self, record, pattern, villages):
        """The other records of the surname in the place, those sharing the same people first."""
        mine, year, found, pairs, hints = self.named(record), year_of(record), [], self.couples(record), []
        children = self.children(record, pattern)
        stems = [s.lower() for s in self.stems]
        for rid, (text, low) in self.raw().items():
            if rid == record['id'] or not any(s in low for s in stems):
                continue
            try:
                other = json.loads(text)
            except ValueError:
                continue
            if not isinstance(other, dict) or other.get('record_role') in {'analysis', 'catalogue', RESEARCH_TRACE}:
                continue
            scope = place_scope(other) or {}
            literal = flat([primary(other), scope.get('surname'), other.get('title'), other.get('fields'), other.get('acts')])
            if not pattern.search(literal):
                continue
            where = flat([scope.get('place'), other.get('title'), other.get('fields'), [a.get('place') for a in other.get('acts') or [] if isinstance(a, dict)]])
            same_place = bool(villages & {self.skeleton(w) for w in re.findall(r'[^\W\d_]+', where) if w[:1].isupper() and len(w) >= 4})
            theirs, shared_people, used = self.named(other), [], set()
            for classes, word, born in mine:
                best = min(((abs(born - b), n) for n, (c, _, b) in enumerate(theirs) if n not in used and born and b and c & classes),
                           default=(99, None))
                if best[0] <= AGE_SLIP:
                    used.add(best[1])
                    shared_people.append((classes, word, born, theirs[best[1]][2]))
            if not same_place and len(shared_people) < 3:
                if children and (pair := self.same_father(children, self.children(other, pattern))):
                    hints.append({'id': rid, 'record': other, 'year': year_of(other), 'pair': pair})
                continue
            couple = next((name for a, b, name in pairs for c, d, _ in self.couples(other) if a & c and b & d), '')
            found.append({'id': rid, 'record': other, 'year': year_of(other), 'couple': couple, 'shared': shared_people,
                          'score': len(shared_people) + 3 * bool(couple)})
        found.sort(key=lambda r: (-r['score'], abs((r['year'] or 0) - (year or 0))))
        hints.sort(key=lambda r: (r['pair'][2], abs((r['year'] or 0) - (year or 0))))
        return mine, found, hints

    def questions(self, record, pattern, villages, mine, first):
        """Open questions about these people, this surname or this place; the ones the record's words touch come first."""
        from .coverage import CLOSED_OPTIONS, OPEN_EXCLUSIONS
        from .search_ledger import read_versions
        people, subjects, out = self.people(), set(record.get('subjects') or []), []
        here = set().union(*(c for c, _, _ in mine)) if mine else set()
        for question in shared(self.instance, 'touch-versions', lambda: read_versions(self.instance)).values():
            if question.get('status', question.get('state')) in OPEN_EXCLUSIONS:
                continue
            options = [o for o in question.get('versions') or [] if isinstance(o, dict) and o.get('status', o.get('state')) not in CLOSED_OPTIONS]
            named = {p for o in options for p in o.get('people') or [] if isinstance(p, str)}
            about = [people[p] for p in question['people'] if p in people]
            head = flat([question.get(k) for k in ('title', 'headline', 'line')])
            clan = bool(pattern.search(head)) or any(pattern.search(str(p.get('name') or '')) for p in about)
            direct = subjects & (set(question['people']) | named)
            if not direct and not clan:
                continue
            body = {self.skeleton(w) for w in re.findall(r'[^\W\d_]+', flat([head, question.get('summary'), options])) if w[:1].isupper() and len(w) >= 4}
            classes = set().union(*(self.given(w) for p in about for w in str(p.get('name') or '').split()[:1])) if about else set()
            score = 4 * bool(direct) + 3 * bool(classes & first) + 2 * bool(classes & here) + bool(body & villages)
            score += 2 * bool(classes & first and PARENTS.search(head))
            if not score:
                continue
            lead = max(options, key=lambda o: o['weight'] if type(o.get('weight')) in (int, float) else 0, default={})
            out.append((-score, question['id'], flat(question.get('title') or question.get('headline') or question['id']).split('\n')[0],
                        flat(lead.get('label') or lead.get('title') or '').split('\n')[0], lead.get('weight')))
        out.sort(key=lambda q: (q[0], q[4] if type(q[4]) in (int, float) else 0, q[1]))
        return [q for q in out if q[0] < -1] or out  # the surname and the village alone only when nothing nearer is open

    def namesakes(self, record, pattern, villages, mine, first):
        """People of the tree with the surname and a given name of the record; those of the same village first."""
        out, known = [], set(record.get('subjects') or [])
        for pid, person in self.people().items():
            name = str(person.get('name') or '')
            if pid in known or not pattern.search(name) or not (classes := set().union(*(self.given(w) for w in name.split()[:1]))):
                continue
            near = [(word, born) for c, word, born in mine if c & classes]
            if not near or first and not classes & first:
                continue
            events = flat([[e.get('place') for e in person.get('events') or [] if isinstance(e, dict)], person.get('place')])
            there = bool(villages & {self.skeleton(w) for w in re.findall(r'[^\W\d_]+', events) if w[:1].isupper() and len(w) >= 4})
            own = YEAR.search(flat([person.get('birth'), [e.get('date') for e in person.get('events') or [] if isinstance(e, dict)
                                                          and re.search('birth|bapt', str(e.get('type') or e.get('kind') or ''))]]))
            gap = min((abs(int(own[1]) - born) for _, born in near if born), default=None) if own else None
            if gap is not None and gap > (AGE_SLIP if not first else 15) or gap is None and not first:
                continue
            out.append((not there, 50 if gap is None else gap, pid, name,
                        '' if person.get('living') or not own else own[1]))
        return sorted(out)

    def show(self, rid, limit):
        record, w = self.record(rid), WORDS[self.lang]
        surnames, places = self.focus(record)
        pattern = self.surname_pattern(surnames)
        told = signs(record)
        lines = [f"{w['kin']}:"] + [f"- {w[kind]}: «{excerpt}»" for kind, excerpt in told[:6]] if told else []
        if pattern is None:
            return '\n'.join(lines)
        villages = {self.skeleton(f) for word in places for f in (word, *self.spelled(word))} - {''}
        villages = {v for v in villages if len(v) >= 3}
        mine, found, hints = self.records(record, pattern, villages)
        # The child of a woman without a husband is whom the older and the later papers have to explain.
        first = set().union(*(classes for kind, excerpt in told if kind == 'mother'
                              for classes in [self.given(x) for x in WORD.findall(self.after(record, excerpt))][:3]), set())
        first = first or self.main(record)
        about = {r['id']: self.titled(r['record']) for r in found if r['record'].get('kind') == 'index-entry' and not r['score']}
        single = [r for r in found if r['id'] in about]
        yards = [r for r in found if r not in single]
        here = set().union(*(c for c, _, _ in mine)) if mine else set()
        if yards:
            lines.append(w['yard'].format(place=places[0] if places else '', surname=surnames[0], n=len(yards)) + ':')
            for r in sorted(yards[:limit], key=lambda r: r['year'] or 0):
                same = ', '.join(f"{word} {born}/{b}" if born != b else f'{word} {born}' for _, word, born, b in
                                 sorted(r['shared'], key=lambda s: not s[0] & first)[:5])
                other = next((e for kind, e in signs(r['record']) if kind == 'mother'), '')
                lines.append(f"- {r['year'] or '?'} · {r['record'].get('title') or r['id']}" + (f" · {w['couple']}: {r['couple']}" if r['couple'] else '')
                             + (f" · {w['same']}: {same}" if same else '')
                             + (f' · «{other}»' if other else '') + f" · {r['id']}")
        singles = [r for r in single if about[r['id']] & (first or here)]
        kin = self.namesakes(record, pattern, villages, mine, first)
        if singles or kin:
            lines.append(w['names'] + ':')
            lines += [f"- {r['year'] or '?'} · {r['record'].get('title') or r['id']} · {r['id']}" for r in singles[:limit]]
            lines += [f"- {w['tree']}: {name}{', ' + born if born else ''} · {pid}" for *_, pid, name, born in kin[:3]]
            if (more := max(0, len(singles) - limit) + max(0, len(kin) - 3)):
                lines.append(w['more'].format(n=more))
        if hints:
            lines.append(w['father'] + ':')
            lines += [f"- {r['year'] or '?'} · {r['record'].get('title') or r['id']} · {r['pair'][0]} = {r['pair'][1]}? · {r['id']}" for r in hints[:limit]]
            if len(hints) > limit:
                lines.append(w['more'].format(n=len(hints) - limit))
        if asked := self.questions(record, pattern, villages, mine, first):
            lines.append(w['open'].format(n=len(asked)) + ':')
            lines += [f'- {title}' + (f' · {lead}' + (f' {weight:g}' if type(weight) in (int, float) else '') if lead else '') + f' · {ident}'
                      for _, ident, title, lead, weight in asked[:limit]]
        return '\n'.join(lines)

    def after(self, record, excerpt):
        """The reading from the last piece of an excerpt on: the child's own name follows it."""
        reading = primary(record)
        tail = excerpt.split(' · ')[-1]
        at = reading.find(tail)
        return reading[at:at + len(tail) + 30] if at >= 0 else tail

    def spelled(self, word):
        from .search_variants import _expand
        return _expand(self.instance, word, 'place')


def told(instance, saved, limit=5):
    """The answer added to a save. The record is already at home, so nothing here may raise."""
    ids = [row['record'].replace('\\', '/').rsplit('/', 1)[-1].removesuffix('.json') for row in saved]
    try:
        rows = touches(instance, ids, limit=limit if len(ids) <= 3 else 3)
    except Exception as exc:  # noqa: BLE001 - the save itself has succeeded
        return f'research touches: {type(exc).__name__}: {exc}'
    w = WORDS['ru' if instance.source_language == 'ru' else 'en']
    return '\n'.join(f"\n{w['title']} {rid}\n{text or w['nothing']}" for rid, text in rows)


WORDS = {
    'en': {'title': 'WHAT IT TOUCHES AT HOME ·', 'nothing': 'Nothing at home shares its surname and place.', 'kin': 'Words that change a kinship question',
           'mother': 'a child of a mother alone', 'second': 'a second marriage', 'step': 'a step or foster child', 'widow': 'widowed', 'died': 'died', 'left': 'left',
           'yard': '{surname}, {place}: earlier records ({n}), nearest', 'same': 'the same people, born', 'couple': 'the same couple', 'father': "Elsewhere, the same surname, name and father's name: a hint to compare, not a match", 'names': 'The same names there', 'tree': 'in the tree',
           'more': '- and {n} more', 'open': 'Open questions it may answer ({n})'},
    'ru': {'title': 'ЧТО ДОМА ЗАДЕВАЕТ ЭТА ЗАПИСЬ ·', 'nothing': 'Дома нет записей той же фамилии и места.', 'kin': 'Слова, меняющие вопрос о родстве',
           'mother': 'ребёнок при матери без мужа', 'second': 'второй брак', 'step': 'пасынок или приёмный', 'widow': 'вдовство', 'died': 'умер', 'left': 'ушёл со двора',
           'yard': '{surname}, {place}: записи дома ({n}), ближайшие', 'same': 'те же люди, г. р.', 'couple': 'та же пара', 'father': 'В другом месте та же фамилия, имя и имя отца: подсказка для сравнения, не тождество', 'names': 'Те же имена в этом месте', 'tree': 'в дереве',
           'more': '- и ещё {n}', 'open': 'Открытые вопросы, которых это касается ({n})'}}
