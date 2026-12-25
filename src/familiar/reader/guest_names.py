"""Keep the names of hidden people out of a guest's prose."""

import html
import re
from collections import defaultdict
from datetime import date
from unicodedata import normalize

from familiar.checks.engine import strings


_WORDS = re.compile(r'[^\W\d_]+')
_ACT_GIVEN = re.compile(r'(?<!\w)([^\W\d_]+(?:[^\S\r\n]+[^\W\d_]+){0,2})[^\S\r\n]+$')
_SENTENCES = re.compile(r'(\r?\n+|(?<=[.!?…])(?<!\b[^\W\d_]\.)(?<!\bSt\.)[^\S\r\n]+)')
_YEAR = re.compile(r'(?<!\d)(?:1\d{3}|20\d\d)(?!\d)')
_DATED_NAME = re.compile(r'([^\W\d_]+)\s+\(?(?:≈|около\s+|about\s+)?((?:1\d{3}|20\d\d))(?!\d)', re.I)
_BIRTH_WORD = re.compile(r'\b(?:родил\w*|близнец\w*|born|birth|twins?|urodzi\w*)\b', re.I)
_PERSON_REFS = ('id', 'person', 'from', 'to', 'parent', 'child', 'husband', 'wife', 'people', 'subjects', 'owners')
_SURNAME_LINK = {'nee', 'née', 'урожденная', 'урожденный', 'урожд', 'из', 'z'}
_KIN_WORD = re.compile(r'\b(?:дочер\w*|дочк\w*|внуч\w*|вну[кч]\w*|сын\w*|сестр\w*|брат\w*|'
                       r'отец|отца|мать|матери|жен[аеу]|невест\w*|супруг\w*|муж\w*|родственни\w*|родител\w*|'
                       r'daughters?|(?<!and )(?<!& )sons?|grand\w+|brothers?|sisters?|father|mother|wife|husband|'
                       r'bride|spouse|in-laws?|relatives?|names)\b', re.I)
_ADDITIONAL = re.compile(r'(?<=[,;])\s+(?=(?:в (?:семейн\w+ |семейн\w+ родословн\w+ )?дереве также|also\b))', re.I)
# A civil paper's series, serial and date can be separated by a stamp,
# punctuation, whitespace or a line break.
_SEPARATOR = r'[\s/|,:;·—–-]'
_SERIES = r'\b[A-ZА-ЯІ]+[-‐‑–—][A-ZА-ЯЁІ]{1,4}'
_STAMP_DATE = r'(?:0?[1-9]|[12]\d|3[01])[./-](?:0?[1-9]|1[012])[./-](?:\d{4}|\d{2})(?!\d)'
_DATED_SERIAL = re.compile(
    rf'{_SERIES}{_SEPARATOR}*(?:№\s*)?\d+(?:\[\?\])?{_SEPARATOR}+(?P<date>{_STAMP_DATE})', re.I)
PAPER_NUMBER = re.compile(
    rf'(?:{_DATED_SERIAL.pattern}|{_SERIES}{_SEPARATOR}*№\s*\d+|'
    r'\b[\w-]*(?:certificate|удостоверени\w*|'
    r'свидетельств\w*|заявлени\w*|state file)\s+(?:no\.?\s*|№\s*)?\d{4,}|\b[A-Z]-\d{5,})(?:\[\?\])?', re.I)
_NUMBER_DATE = re.compile(r'(?<!\d)(?:\d{1,2}[./]\d{1,2}[./](\d{2})|(1\d{3}|20\d\d))(?!\d)')


def _words(text):
    return tuple(word.casefold().replace('ё', 'е') for word in _WORDS.findall(normalize('NFC', html.unescape(text))))


def _forms(person):
    presentation = person.get('namePresentation', {})
    names = [person.get('name'), person.get('treeName'),
             *(presentation.get(key) for key in ('full', 'display', 'sourceName', 'patronymic', 'maidenSurname',
                'byLanguage', 'givenByLanguage', 'birthNameByLanguage', 'birthSurnameByLanguage', 'marriedBySpouse'))]
    for row in person.get('names', []):
        parts = [row.get(key) for key in ('given', 'patronymic', 'surname')]
        names.extend(parts + [row.get('raw'), row.get('display'), row.get('married_name'),
                              ' '.join(part for part in parts if part)])
    # Display headings can append a record label and year after the name.
    return {form for text in strings(names) if (form := _words(text.split(' · ', 1)[0]))}


def _name_parts(person, parts, display):
    values = [person.get('namePresentation', {}).get(key) for key in display]
    values.extend(row.get(key) for row in person.get('names', []) for key in parts)
    return {word for text in strings(values) for word in _words(text)}


def _surname_forms(person):
    shown = person.get('namePresentation', {})
    names = [shown.get(key) for key in ('birthSurnameByLanguage', 'maidenSurname', 'marriedBySpouse')]
    for row in person.get('names', []):
        names.extend((row.get('surname'), row.get('married_name')))
    result = set()
    for text in strings(names):
        value = re.split(r' · |\s*[([]', text, maxsplit=1)[0]
        words = _WORDS.findall(value)
        if words and len(words[-1]) > 1 and words[-1][0].isupper():
            result.add(_words(value))
    # Older imports can store the whole name in the heading or given field.
    if not result and not shown.get('surnameUnknown'):
        heading = re.split(r' · |\s*[([]', person.get('name') or '', maxsplit=1)[0].split()
        if len(heading) > 1 and all(word.istitle() and word.isalpha() for word in heading):
            result.add(_words(heading[-1]))
    return result


def _later_number_matches(text, through):
    for match in PAPER_NUMBER.finditer(text):
        if stamp := match.group('date'):
            written = re.split(r'[./-]', stamp)[-1]
            year = int(written)
            if len(written) == 2:
                now = date.today().year
                year += now // 100 * 100
                if year > now:
                    year -= 100
            if year > through:
                yield match
            continue
        # A margin entry can carry its number and stamped date on separate lines.
        nearby = text[max(0, match.start() - 48):match.start()] + ' ' + text[match.end():match.end() + 48]
        if any(int(year) > through if year else through // 100 * 100 + int(short) > through
               for short, year in _NUMBER_DATE.findall(nearby)):
            yield match


class GuestNames:
    def __init__(self, people, hidden, named, ids, links, omitted, through, *, detailed):
        hidden_forms = {pid: _forms(people[pid]) for pid in hidden}
        private_forms = set().union(*hidden_forms.values())
        self.tokens = {word for form in private_forms for word in form}
        self.forms = {pid: _forms(people[pid]) for pid in named}
        self.allowed = {pid: {word for form in forms for word in form} for pid, forms in self.forms.items()}
        self.shared = set().union(*(self.allowed.values())) & self.tokens
        self.phrases = defaultdict(set)
        self.births = defaultdict(set)
        self.hidden_phrases = defaultdict(set)
        for form in private_forms - set().union(*self.forms.values()):
            if len(form) > 1:
                self.hidden_phrases[form[0]].add(form)
        for pid, forms in self.forms.items():
            bounds = people[pid]['life_assessment'].get('birth_bounds')
            if bounds and bounds[0] and bounds[1] <= through:
                for word in self.allowed[pid] & self.shared:
                    self.births[word].add(tuple(bounds))
            for form in forms:
                if len(form) > 1 and form not in private_forms and not self.tokens.isdisjoint(form):
                    self.phrases[form[0]].add(form)
        self.ids = {local: pid for pid, local in ids.items()}
        self.shown_words = set().union(*(self.allowed[pid] for pid in ids.keys() & detailed))
        self.through = through
        self.nearby = defaultdict(set)
        surnames = set()
        surname_bearers = defaultdict(set)
        for pid in ids:
            person = people[pid]
            surnames.update(_name_parts(person, ('surname', 'married_name'), ('birthSurnameByLanguage', 'maidenSurname')))
            # Some imported records carry a heading but no parsed surname.
            name = _words((person.get('name') or '').split(' · ', 1)[0])
            if len(name) > 1:
                surname_bearers[name[-1]].add(name[0])
        surnames.update(word for word, given_names in surname_bearers.items() if len(given_names) > 1)
        historic = set().union(*self.allowed.values())
        surnames_by_person = {pid: _surname_forms(person) for pid, person in people.items()}
        public_surnames = set().union(*(surnames_by_person[pid] for pid in named))
        private_surnames = set().union(*surnames_by_person.values()) - public_surnames
        patterns = [r"[\s'’\-]+".join(re.escape(word).replace('е', '[её]') for word in form)
                    for form in sorted(private_surnames, key=lambda form: (-len(form), form))
                    if len(form) > 1 or form[0] not in historic]
        self.private_surnames = re.compile(r'(?<!\w)(?:' + '|'.join(patterns) + r')(?!\w)', re.I) if patterns else None
        self.released_act_names = set()
        self.distinct = ({form[0] for forms in hidden_forms.values() for form in forms}
                         - historic - surnames)
        relatives, parents, children = defaultdict(set), defaultdict(set), defaultdict(set)
        for kind, a, b in links:
            if kind in ('parent', 'spouse', 'sibling'):
                relatives[a].add(b)
                relatives[b].add(a)
            if kind == 'parent':
                parents[b].add(a)
                children[a].add(b)
        for pid, forms in hidden_forms.items():
            siblings = set().union(*(children[parent] for parent in parents[pid])) - {pid}
            # A common family surname alone can describe the whole family.
            given = {word for row in people[pid].get('names', []) if row.get('surname')
                     for field in ('given', 'patronymic') for word in _words(row.get(field) or '')}
            tokens = {word for form in forms for word in form if word not in surnames or word in given}
            for other in relatives[pid] | siblings:
                self.nearby[other].update(tokens)
        self.omitted = omitted
        self.logged = set()

    def full(self, text):
        return self._full(_words(text))

    def private_token(self, text, *, rendered=False):
        surname = self.private_surnames.finditer(text) if self.private_surnames else ()
        return (any(not rendered or not self._act_name(text, match, self.released_act_names) for match in surname)
                or next(_later_number_matches(text, self.through), None))

    @staticmethod
    def _act_name(text, match, historical):
        if not historical:
            return ()
        surname = _words(match[0])
        before = _ACT_GIVEN.search(text[max(0, match.start() - 70):match.start()])
        prefix = _words(before[1]) if before else ()
        return next((name for size in (1, 2, 3) if len(prefix) >= size
                     and (name := prefix[-size:] + surname) in historical), ())

    def _redact_tokens(self, text, where, historical):
        for number in reversed(list(_later_number_matches(text, self.through))):
            self.omit(number[0], where, 'private number in a later paper')
            text = text[:number.start()] + '[…]' + text[number.end():]
        if self.private_surnames is None:
            return text

        def omit(match):
            if known := self._act_name(text, match, historical):
                self.released_act_names.add(known)
                return match[0]
            self.omit(match[0], where, 'surname carried only by hidden people', _words(match[0]))
            return '[…]'

        return self.private_surnames.sub(omit, text)

    def named_heading(self, text, context):
        return ' · ' in text and all(any(_words(part) in self.forms.get(pid, ()) for pid in context)
                                     for part in text.split(' · '))

    def _full(self, words):
        return any(words[i:i + len(form)] == form for i, word in enumerate(words)
                   for form in self.hidden_phrases.get(word, ()))

    def omit(self, sentence, where, reason, names=()):
        entry = where, sentence.strip()
        if entry[1] and entry not in self.logged:
            self.logged.add(entry)
            self.omitted.append(dict(kind='sentence', where=where, reason=reason, text=entry[1], names=sorted(names)))

    def _singles(self, sentence, words, nearby, owner):
        raw = _WORDS.findall(normalize('NFC', html.unescape(sentence)))
        # A first name on its own card normally refers to that card's subject.
        # A relationship statement can introduce a different person explicitly.
        if owner and not _KIN_WORD.search(sentence):
            nearby = nearby - self.allowed[owner]
        candidates = {i for i, word in enumerate(words)
                      if word in nearby and len(word) > 1 and raw[i][0].isupper() and not _KIN_WORD.fullmatch(raw[i])}
        if not candidates:
            return set()
        # A full permitted name identifies its own occurrence, not a second
        # mention of the same given name elsewhere in the sentence.
        identified = set()
        for i, word in enumerate(words):
            for form in self.phrases.get(word, ()):
                if words[i:i + len(form)] == form:
                    identified.update(range(i, i + len(form)))
                elif i + 1 < len(words) and words[i + 1] in _SURNAME_LINK and words[i + 2:i + 1 + len(form)] == form[1:]:
                    identified.update(range(i, i + 1 + len(form)))
        dated = set()
        for match in _DATED_NAME.finditer(sentence):
            word, year = match.groups()
            for token in _words(word):
                if any(lo <= int(year) <= hi for lo, hi in self.births.get(token, ())):
                    dated.add(len(_words(sentence[:match.start()])))
        years = set(_YEAR.findall(sentence))
        if len(years) == 1 and _BIRTH_WORD.search(sentence):
            year = int(years.pop())
            for i in candidates:
                word = words[i]
                if words.count(word) == 1 and (year, year) in self.births.get(word, ()):
                    dated.add(i)
        return {words[i] for i in candidates - identified - dated}

    def late_names(self, sentence, label):
        # A late paper can name relatives for whom the tree has no card.
        # Inspect the names in a kinship statement, not places and surnames
        # elsewhere in the paper. Dates and the notice itself can still be told.
        cue = _KIN_WORD.search(sentence)
        if not cue and not _KIN_WORD.search(label):
            return False
        tail = sentence[cue.end():] if cue else sentence
        for word in _WORDS.findall(tail):
            if len(word) > 1 and word[0].isupper() and _words(word)[0] not in self.shown_words:
                # Cyrillic sentence heads and Latin newspaper/form titles do
                # not by themselves identify a relative; a capitalized token
                # written as a name in a list or just after a role can do so.
                if word.isascii() or re.search(rf'\b{re.escape(word)}\s+[А-ЯЁ][а-яё]+', tail) or (
                        cue and tail.lstrip().startswith(word)):
                    return True
        return False

    def distinct_in_context(self, sentence, *, young=False):
        if not (young or _KIN_WORD.search(sentence)):
            return False
        return any(word[0].isupper() and _words(word)[0] in self.distinct and not _KIN_WORD.fullmatch(word)
                   for word in _WORDS.findall(sentence))

    def _reading(self, text, context, where, only_full, reason, historical):
        words = _words(text)
        nearby = set().union(*(self.nearby[pid] for pid in context)) if not only_full else set()
        if not reason and nearby.isdisjoint(words) and not self._full(words):
            return self._redact_tokens(text, where, historical)
        pieces = _SENTENCES.split(text)
        owner = self.ids.get(where[5:]) if where.startswith('card ') else None
        for index in range(0, len(pieces), 2):
            sentence = pieces[index]
            words = _words(sentence)
            why = reason(sentence.strip()) if reason and sentence.strip() else None
            if why:
                refused = ()
            elif self._full(words):
                refused, why = self.tokens.intersection(words), 'hidden full name'
            else:
                if self.named_heading(sentence, context):
                    continue
                context_text = sentence
                if historical and self.private_surnames:
                    context_text = self.private_surnames.sub(
                        lambda match: ' ' if self._act_name(sentence, match, historical) else match[0], sentence)
                context_words = _words(context_text)
                refused = self._singles(context_text, context_words, nearby, owner) if not nearby.isdisjoint(context_words) else set()
                if not refused:
                    continue
                why = 'hidden name in close kin'
            if why in {'hidden name in close kin', 'hidden given name in context', 'hidden full name'} and (
                    len(parts := _ADDITIONAL.split(sentence, maxsplit=1)) == 2):
                kept, withheld = parts
                prefix = _words(kept)
                if not (reason and reason(kept) or self._full(prefix) or self._singles(kept, prefix, nearby, owner)):
                    self.omit(withheld, where, why, refused)
                    pieces[index] = kept + ' […]'
                    continue
            self.omit(sentence, where, why, refused)
            pieces[index] = '[…]'
        return self._redact_tokens(''.join(pieces), where, historical)

    def reading(self, value, where, context=(), *, only_full=False, reason=None, historical=()):
        """Use a named card, cast or paper role as the context of its reading."""
        if isinstance(value, str):
            return self._reading(value, context, where, only_full, reason, historical)
        if isinstance(value, list):
            return [self.reading(item, where, context, only_full=only_full, reason=reason, historical=historical) for item in value]
        if isinstance(value, dict):
            people = {self.ids[pid] for field in _PERSON_REFS for pid in strings(value.get(field)) if pid in self.ids}
            return {key: self.reading(child, where, (self.ids[key],) if key in self.ids else people or context,
                                      only_full=only_full, reason=reason, historical=historical)
                    for key, child in value.items()}
        return value
