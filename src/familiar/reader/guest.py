# START_MODULE_CONTRACT: MOD-READER-GUEST
# PURPOSE: Make an isolated guest reading from the reader graph and a host's cut.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - the selected lines and local households obey the guest age rule [test: tests/gate/test_reader_parts.py::test_guest_stops_at_the_cut]
# - the birth boundary controls guest names, with assessed death only as a fallback without a birth bound [test: tests/gate/test_reader_parts.py::test_guest_stops_at_the_cut]
# - a hidden person's name components are withheld from delivered prose unless the reading identifies a shown namesake [test: tests/gate/test_reader_parts.py::test_guest_stops_at_the_cut]
# - source subjects are additive and source restrictions override the family image switch [review: engine lead]
# - reader fields travel under local keys after the branch age and permission checks [review: engine lead]
# - a guest's designated feeds keep their historical reading without the date line, subject to privacy and paper permissions [review: engine lead]
# - the embedded edition binds guest remarks and upload grants to the displayed page and sheets [review: engine lead]
# - chapter and game refusals are returned to the local builder, outside the serialized edition [review: engine lead]
# CHANGES_WITH:
# - MOD-TREE-CUT
# - MOD-FAMILY-GATE
# - MOD-DESK-BUILD (the shared reader and guest navigation)
# :END_MODULE_CONTRACT
import html
import json
import re
import tomllib
from datetime import date

from familiar.checks.engine import load, record_path, strings
from familiar.instance.paper_dates import NUMERIC_DATE, SOURCE_READ_DATE
from familiar.instance.publication import plain_text, project
from familiar.instance.subjects import closure, NamesInText, _protected_patterns, protected_record
from familiar.tree.cut import Cut, anonymous_kin, household_count, kinship
from familiar.tree.life import _birth_bounds, _named_acts

from .export import encode
from .documents import PROSE_URL
from .guest_names import GuestNames, PAPER_NUMBER, _words as _name_words


def _year(row):
    year = row.get('year')
    if type(year) is not int or not 1 <= year <= 9999:
        raise ValueError('A guest entry needs a year')
    return year


def _subjects(row):
    people = row.get('people')
    if not isinstance(people, list) or not people or not all(isinstance(p, str) and p for p in people):
        raise ValueError('Name the people of each guest reading')
    return set(people)


def _words(row, key, through):
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Missing guest ' + key)
    text = plain_text(value.strip())
    if (re.search(r'//|\\|@|www\.|\b(?:mailto|tel|file|archive):|(?:^|\s)/[^\s]|'
                  r'\b[\w-]+\.[a-z]{2,}\b|\b(?:p|src|rec|act|person|record|source|memory)[-:][\w-]+|'
                  r'\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b|\+\d(?:[\s()-]*\d){8,}', text, re.I)
            or _later_year(text, through)):
        raise ValueError('Guest text contains a link, address, internal reference or later year')
    return text


def _dated_values(value):
    """Include structured dates, without interpreting pixel sizes as years."""
    if isinstance(value, dict):
        for key, child in value.items():
            if key in {'date', 'year', 'years', 'before', 'latest', 'birth', 'death'} and type(child) is int:
                yield str(child)
            else:
                yield from _dated_values(child)
    elif isinstance(value, list):
        for child in value:
            yield from _dated_values(child)
    elif isinstance(value, str):
        yield value


# Cross-check prose against personal notes before the notes disappear from
# the public projection. The index lives only for this build.
_SHARED_DESCENT = re.compile(
    r'\b(?:общ\w+ (?:пра)*вну\w+|(?:пра)*вну\w+[^.!?\n]{0,80}(?:одн\w+ и те же|одн\w+ и теми же)|'
    r'(?:shared|same|common) (?:great[- ])*grandchild\w*|wspóln\w+ (?:pra)*wnu\w+|gemensamma barnbarn)\b', re.I)
_NOTE_SOURCE = re.compile(
    r'\b(?:в (?:личн\w+ |семейн\w+ )?(?:заметк\w+|примечани\w+) (?:семейн\w+ )?(?:дерева|карточк\w+)|'
    r'(?:private|personal) notes?|prywatn\w+ notatk\w+|privata anteckningar)\b', re.I)
_FAMILY_INPUT = re.compile(r'^(?:комментари\w+|ответы семьи|семейн\w+ заметк\w+|family (?:comments|notes))\b', re.I)
_VITAL_PAPER = re.compile(r'\b(?:некролог\w*|obituar\w*|death notice|stillbirth\w*|мертворожд\w*)\b', re.I)
_SCAN_COPY = re.compile(r'\.(?:pdf|jpe?g|png|tiff?|webp)$', re.I)
_STILLBIRTH = re.compile(r'\b(?:мертворожд\w*|родил\w* м[её]ртв\w*|stillborn|stillbirth\w*|born dead)\b', re.I)
_LOOKUP_DATE = re.compile(r'\b(?:запись найдена нами|record (?:we found|was found by us) on)\s+'
                          + NUMERIC_DATE.pattern, re.I)
# A parenthesized pointer is editorial navigation, independent of the surrounding evidence.
_MORE_POINTER = re.compile(
    r'\s*\((?:см\.\s+|see\s+)?(?:глава|главе|главу|раздзел|розділ|chapter|rozdział|kapitel)\s+'
    r'[«“"](?P<title>[^»”"\n]+)[»”"]\)|\s*\(страница о [^()\n]+\)', re.I)

_CARD_PROSE = {'person': ('facts', 'summary', 'story'), 'fact': ('text', 'label', 'basis', 'decision'),
               'event': ('date', 'text', 'note'), 'card': ('birth', 'death')}


def _note_keys(text):
    words = re.findall(r'\w+', text.casefold())
    for i in range(len(words) - 4):
        yield tuple(words[i:i+5])
    for year, month, day in re.findall(r'\b(\d{4})[./-](\d{1,2})[./-](\d{1,2})\b', text):
        yield day.lstrip('0'), month.lstrip('0'), year
    for day, month, year in re.findall(r'\b(\d{1,2})[ ./-]+([^\W_]+)[ ./-]+(\d{4})\b', text.casefold()):
        if not month.isdecimal():
            months = 'января февраля марта апреля мая июня июля августа сентября октября ноября декабря'.split()
            if month in months:
                month = str(months.index(month) + 1)
        yield day.lstrip('0'), month.lstrip('0'), year


class PrivateProse:
    def __init__(self, people):
        self.keys = {key for p in people.values() for note in p.get('notes', [])
                     for text in strings([note.get('plain'), note.get('text')] if isinstance(note, dict) else note)
                     for key in _note_keys(text)}

    def reason(self, text):
        if _SHARED_DESCENT.search(text):
            return 'shared descendants outside the declared historical cast'
        if _NOTE_SOURCE.search(text) or (self.keys and not self.keys.isdisjoint(_note_keys(text))):
            return 'personal notes or a date from them'


def _later_year(text, through):
    years = [int(y) for y in re.findall(r'(?<!\d)(?:1\d{3}|20\d\d)(?!\d)', text)]
    for first, last in re.findall(r'(?<!\d)([12]\d{3})\s*[-–—/]\s*(\d{2})(?!\d|[-/\.]\d)', text):
        first = int(first)
        end = first // 100 * 100 + int(last)
        years.append(end + 100 if end < first else end)
    return any(year > through for year in years)


def _without_lookup_dates(text):
    # On a reviewed page these dates refer to the search, even if an unrelated
    # withheld paper happens to contain the same date.
    return SOURCE_READ_DATE.sub('', _LOOKUP_DATE.sub('', text))


SHOWCASE = {'version': ('versions', ('question', 'hypothesis', 'weight', 'status', 'note')),
            'coverage': ('coverage', ('source', 'years', 'outcome', 'note')),
            'fact': ('facts', ('title', 'text'))}


def _citation(url):
    """Only a numbered public post, without a query string or a profile link."""
    if isinstance(url, str):
        match = re.fullmatch(r'https://forum\.vgd\.ru/post/\d+/\d+/p(\d+)\.htm#pp\1', url)
        if not match:
            match = re.fullmatch(r'https://t\.me/[A-Za-z][A-Za-z0-9_]{4,31}/\d+/(\d+)', url)
        if match:
            return match[1]
    raise ValueError('Expected a direct numbered public citation')


def _showcase(spec, numbers, through):
    """Only the author's guest wording, never the family's research logs."""
    for kind, (section, fields) in SHOWCASE.items():
        rows = spec.get(kind, [])
        if not isinstance(rows, list):
            raise ValueError('Use [[%s]] for a guest entry' % kind)
        if not rows:
            continue
        entries = []
        for row in rows:
            if not isinstance(row, dict) or set(row) - {*fields, 'people', 'year', 'citations'}:
                raise ValueError('Unexpected guest fields in ' + kind)
            entry = {}
            if 'people' in row:
                subjects = _subjects(row)
                if numbers is not None and not subjects <= numbers.keys():
                    raise ValueError('Guest entry names a person outside the cut')
                if numbers is not None:
                    entry['people'] = [numbers[pid] for pid in row['people']]
            if kind == 'fact' or 'year' in row:
                if _year(row) > through:
                    raise ValueError('Guest entry is later than the cut')
                entry['year'] = row['year']
            if kind == 'coverage':
                years = row.get('years')
                if type(years) is int:
                    years = str(years)
                if not isinstance(years, str) or not re.fullmatch(r'\d{1,4}(?:\s*[-–—,]\s*\d{1,4})*', years):
                    raise ValueError('Give the years checked in the book')
                if any(not 1 <= int(y) <= through for y in re.findall(r'\d+', years)):
                    raise ValueError('Book years outside the cut')
                row = row | {'years': years}
            if kind == 'version' and type(row.get('weight')) in (int, float):
                if not 0 <= row['weight'] <= 1:
                    raise ValueError('Use a probability from 0 to 1 or a written weight')
                row = row | {'weight': f"{100 * row['weight']:g}%"}
            entry.update({key: _words(row, key, through) for key in fields})
            for url in row.get('citations', []):
                number = _citation(url)
                if not any(re.search(r'\b' + number + r'\b', entry[k]) for k in fields):
                    raise ValueError('Citation number missing from the reading')
                entry.setdefault('citations', {})[number] = url
            entries.append(entry)
        yield section, entries


def _archive_link(url):
    # A sheet in the public catalogue, never a profile, forum post or signed download.
    if not isinstance(url, str):
        return None
    if re.fullmatch(r'https://(?:www\.)?familysearch\.org/ark:/61903/[13]:1:[A-Za-z0-9-]+'
                    r'(?:\?(?:i|cat|cc)=\d+(?:&(?:i|cat|cc)=\d+)*)?', url):
        return url
    if re.fullmatch(r'https://pamyat-naroda\.ru/heroes/[a-z_\-]+\d+/', url):
        return url
    if re.fullmatch(r'https://monitorpolski\.gov\.pl/M\d+\.pdf(?:#page=\d+)?', url):
        return url
    if re.fullmatch(r'https://collections\.arolsen-archives\.org/(?:[a-z]{2}/)?document/\d+', url):
        return url


def _named_by_age(person, through):
    life = person['life_assessment']
    bounds = life.get('birth_bounds')
    card = person.get('cardPresentation', {})
    reported = _birth_bounds(card.get('birth')) if card.get('birthKind') == 'source' else None
    if reported and reported[0] > through:
        return False
    return bounds[1] <= through if bounds else life['status'] == 'dead'


def _names_from_parent_age(people, links, through):
    from familiar.tree.birth_guess import birth_date

    parents = {}
    for (kind, parent, child), tentative in links.items():
        if kind == 'parent' and not tentative:
            parents.setdefault(child, []).append(parent)
    latest = {pid: (person['life_assessment'].get('birth_bounds') or _birth_bounds(birth_date(person)) or (0, through + 1))[1]
              for pid, person in people.items()}
    return {pid for pid, subject in people.items() if pid in parents
            and max(latest[parent] for parent in parents[pid]) <= date.today().year - 100
            and not birth_date(subject)
            and (subject['life_assessment'].get('birth_bounds') or (0, 0))[0] <= through
            and (subject.get('birthGuess', {}).get('year') or 0) <= through}


def _numbered_post(url):
    try:
        return _citation(url)
    except ValueError:
        return None


def _publication_credit(source):
    provenance = source.get('provenance')
    if not isinstance(provenance, str):
        return ''
    verb = r'(?i:выложил[аи]?|опубликовал[аи]?)'
    signature = r'([^\W\d_][\w.-]*)'
    sharer = re.search(rf'\b{verb}\s+{signature}\s+(?=[0-9]|(?:в|на)\s)', provenance)
    if not sharer:
        sharer = re.match(rf'{signature}\s+{verb}\b', provenance)
    venue = re.search(r'(?:в чате|из чата|на форуме)\s+(«[^»]+»|[^,.;]+)', provenance, re.I)
    if sharer and venue:
        return f'{sharer[1]} · {venue[0]}'
    return ''


def _branch_title(title, source, languages, people):
    """Localize a pair of named lines only if the delivered cards attest both surnames."""
    joins = {'ru': ' и ', 'be': ' і ', 'uk': ' і ', 'pl': ' i ', 'en': ' and ', 'sv': ' och '}
    if source not in joins or len(parts := title.split(joins[source])) != 2:
        return title
    rows = [p.get('namePresentation', {}).get('birthSurnameByLanguage', {}) for p in people.values()]
    result = {source: title}
    for lang in languages:
        if lang not in joins or lang == source:
            continue
        forms = [{row[lang] for row in rows if row.get(source) == part and row.get(lang)} for part in parts]
        if all(len(group) == 1 for group in forms):
            result[lang] = joins[lang].join(next(iter(group)) for group in forms)
    return result if len(result) > 1 else title


def _delivery(data, files, uses, graph, research, anchors, *, fictional):
    from familiar.desk.build import guest_shell
    from familiar.instance.writer import content_digest, semantic_digest
    from .parts import with_parts

    title, lang = data['title'], data['language']
    static, config = guest_shell(lang, title, graph, research, data['languages'])
    files.update(static)
    files['graph.json'] = encode(graph)
    guest = {'research': research, 'graph': content_digest(files['graph.json'])}
    # Divide before marking, so even a change in the opening tree or a chapter
    # part gets a new edition. Review also binds the final marked bytes.
    titles = _branch_title(title, lang, data['languages'], graph['people'])
    family = dict(title=titles, source_language=lang, languages=data['languages'], fictional=fictional)
    files['reader-profile.json'] = encode(dict(schema_version=1, family=family, guest=guest))
    files = with_parts(files)
    edition = data['edition'] = semantic_digest([config, {name: content_digest(raw) for name, raw in files.items()},
                                                [u['scan_dependency'] for u in uses if 'scan_dependency' in u], anchors])
    profile = json.loads(files['reader-profile.json'])
    profile['family']['id'] = 'guest-' + edition
    profile['guest']['edition'] = edition
    files['reader-profile.json'] = encode(profile)
    files['desk/words.json'] = encode(config | dict(build=edition, family_id=profile['family']['id']))
    files['reader-manifest.json'] = encode(dict(schema_version=1, profile='reader-profile.json',
        files={name: content_digest(raw) for name, raw in files.items()}))
    return {'piece/' + name: raw for name, raw in files.items()}


def prepare(text):
    spec = tomllib.loads(text)
    whole_feeds = spec.pop('whole_feeds', [])
    if not isinstance(whole_feeds, list) or not all(isinstance(feed, str) and feed for feed in whole_feeds):
        raise ValueError('whole_feeds needs a list of feed ids')
    cut = Cut.parse(spec)
    spec['whole_feeds'] = frozenset(whole_feeds)
    through = date.today().year - 75
    if 'title' in spec:
        _words(spec, 'title', through)
    list(_showcase(spec, None, through))
    return (spec, cut, through), frozenset()


def _reading(value, lang):
    return value.get(lang, '') if isinstance(value, dict) else value


def _cast(value):
    if isinstance(value, dict):
        for key in ('people', '_people', 'subjects', 'owners'):
            yield from value.get(key, [])
        for key in ('hero', 'head', 'spouse'):
            if isinstance(value.get(key), str):
                yield value[key]
        for key in ('parents', 'children', 'kids'):
            if isinstance(value.get(key), list):
                for member in value[key]:
                    if isinstance(member, str):
                        yield member
                    elif isinstance(member, dict) and 'id' in member:
                        yield member['id']
        for child in value.values():
            yield from _cast(child)
    elif isinstance(value, list):
        for child in value:
            yield from _cast(child)


def _plays(chapter):
    actions = [b['do'] for b in chapter.get('flow', []) if b.get('do')]
    game = chapter.get('game')
    return len(actions) + int(bool(game) and all(a.get('game') != game for a in actions))


class Branch:
    """One audience for the ordinary graph, its prose, paper attribution and media."""

    def __init__(self, instance, selection, withdrawals):
        from familiar.instance.memory_visibility import select
        self.instance = instance
        self.private_memory = select(instance, include_family=False)
        self.withdrawals = withdrawals
        self.spec, self.cut, self.through = selection
        self.whole_feeds = self.spec['whole_feeds']
        self.lang = instance.source_language
        self.omitted = []
        self.originals = {}
        self.surname_fallbacks = {}
        self.blocked = {}
        self.files = {}
        self.hidden = None
        self.uses = []
        self.approved_posts = {url: _citation(url) for kind in SHOWCASE for row in self.spec.get(kind, [])
                               for url in row.get('citations', [])}
        self.citations = {}

    def includes(self, folder):
        meta = load(folder / 'feed.json', {})
        if meta.get('id', folder.name) in self.whole_feeds:
            return True
        people = meta.get('persons', {})
        if set(self.cut.roots).intersection(people.get(pid, pid) for pid in meta.get('people', [])):
            return True
        games = load(folder / 'play.json', {}).get('games', {})
        for row in load(folder / 'chapters.json', []):
            game = games.get(folder.name + '/' + row['id'])
            self.omit(folder.name, row | {'game': game}, 'another clan')
        return False

    def omit(self, feed, chapter, reason, field=None):
        row = dict(kind='chapter', feed=feed, chapter=chapter['id'], reason=reason)
        if field:
            row['field'] = field
            refs = self.blocked.get((feed, chapter['id'], field), set())
            if not refs:
                # The narrative survived, but an independent literal from a closed paper may still block it.
                refs = {ref for text in strings(chapter.get(field)) for term in self.hidden(text)
                        for ref in self.literal_terms[term]}
            if refs:
                row['records'] = sorted(refs)
        self.omitted.append(row)
        for _ in range(_plays(chapter)):
            self.omitted.append(dict(kind='game', feed=feed, chapter=chapter['id'], reason='chapter omitted'))

    def narrow(self, instance, graph):
        from copy import deepcopy
        from familiar.tree.birth_guess import apply, birth_date, _year
        from familiar.tree.builder import people_index

        # Use the same evidence and kin estimates as the signed-in tree, before
        # removing any anchors. Never export a protected anchor's name or year.
        estimated = graph | {'people': deepcopy(graph['people'])}
        apply(instance, estimated, host_private=True, projected=True)
        people = people_index(estimated)
        self.prose = PrivateProse(people)
        self.open = {pid for pid, person in estimated['people'].items() if _named_by_age(person, self.through)}
        links = kinship(graph, graph['people'])
        names_only = _names_from_parent_age(estimated['people'], links, self.through) - self.open
        late_stillbirths = {pid for pid, person in estimated['people'].items() if (born := birth_date(person))
                            and born == person.get('cardPresentation', {}).get('death') and _later_year(born, self.through)}
        late_parents = {parent for kind, parent, child in links if kind == 'parent' and child in late_stillbirths}
        self.late_birth_kin = late_parents | {parent for kind, parent, child in links
                                              if kind == 'parent' and child in late_parents}
        for pid, person in estimated['people'].items():
            person['life_assessment']['status'] = 'dead' if pid in self.open else 'unknown'
        self.open.update(pid for pid, person in people.items() if person['id'] in self.open)
        chosen, self.root, clans, unjoined = self.cut.audience(graph, self.open)
        # Only named people are referenceable by a paper, chapter or other reader field.
        shown = chosen & (self.open | names_only | {self.cut.representative})
        isolated = unjoined - shown
        for _, left, right in kinship(graph, chosen):
            isolated.difference_update((left, right))
        chosen -= isolated
        self.ids = {pid: f'g-{n}' for n, pid in enumerate(sorted(shown), 1)}
        self.masked, self.ties = anonymous_kin(graph, chosen, self.ids)
        # One year only, with the distinction between record and estimate intact.
        self.years = {}
        for pid, key in self.masked.items():
            person = people[pid]
            if year := _year(birth_date(person)):
                self.years[key] = {'birthYear': year}
            elif year := person.get('birthGuess', {}).get('year'):
                self.years[key] = {'estimatedYear': year}
        self.clans = {self.ids[p]: [self.ids[r] for r in roots if r in self.ids]
                      for p, roots in sorted(clans.items()) if p in self.ids}
        self.unjoined = [self.ids[p] for p in sorted(unjoined & shown)]
        # Keep the effective display status local to this immutable audience.
        instance._guest_people = people
        instance._shared_view = (*getattr(instance, '_shared_view', ()), 'guest', self.through)
        named_people = {pid: person | {'life_assessment': {'status': 'dead'}} if person['id'] in shown else person
                        for pid, person in people.items()}
        names_on_cards = {v for pid in shown for field in ('byLanguage', 'birthNameByLanguage')
                          for v in people[pid].get('namePresentation', {}).get(field, {}).values() if v}
        self.protected = NamesInText(_protected_patterns(instance, people=named_people), named=names_on_cards)
        # Include the private branch's display and maiden forms in each language.
        forms = {}
        for pid in chosen | isolated:
            person = people[pid]
            names = person.get('namePresentation', {})
            variants = [person.get('treeName'), names.get('display'), *names.get('birthNameByLanguage', {}).values()]
            forms[pid] = person | {'names': [*person.get('names', []), *({'display': v} for v in variants)],
                                   'life_assessment': {'status': 'dead' if pid in shown else 'unknown'}}
        self.private_names = NamesInText(_protected_patterns(instance, people=forms, include_short=True), named=names_on_cards)
        self.names = GuestNames(people, (chosen | isolated) - shown, self.open | shown, self.ids,
                                links, self.omitted, self.through, detailed=self.open)
        self.paper_catalogue = {sid: dict(node) for sid, node in graph['sources'].items()}
        self.reading_sources = {}
        self.historical_sources = {}
        self.uses.extend(dict(item='person:' + pid, person=pid, field='guest' if pid in self.open else 'name')
                         for pid in self.ids)
        if self.approved_posts:
            self.find_citations(instance, graph)
        self.internal = {p.casefold() for p in people.keys() | graph['sources'].keys() if len(p) >= 5 and not p.isalpha()}
        if missing := self.whole_feeds - {feed['id'] for feed in graph['feeds']}:
            raise ValueError('Unknown whole feed: ' + ', '.join(sorted(missing)))
        for feed in graph['feeds']:
            keep = []
            for chapter in feed['chapters']:
                year = _reading(chapter.get('year'), self.lang)
                bounds = _birth_bounds(year)
                if feed['id'] not in self.whole_feeds and (
                        not bounds or bounds[1] > self.through or _later_year(str(year), self.through)):
                    reason = 'no bounded period' if not bounds else 'period ends after the age line'
                elif 'people' not in chapter:
                    reason = 'no declared cast'
                elif set(_cast(chapter)) - self.open:
                    reason = 'living, younger or undated participant'
                elif any('placeholder' in b for b in chapter.get('flow', [])):
                    reason = 'unfinished illustration'
                else:
                    self.originals[feed['id'], chapter['id']] = deepcopy(chapter)
                    keep.append(chapter)
                    continue
                self.omit(feed['id'], chapter, reason)
            feed['chapters'] = keep

    def find_citations(self, instance, graph):
        # A fact can point to an approved public post independently of the
        # permission to print the post's complete reading or attach a scan.
        from familiar.instance.paper_withdrawals import Withdrawals

        withdrawals = Withdrawals(instance)
        numbers = set(self.approved_posts.values())
        cited = {sid for pid in self.ids.keys() & self.open for fact in graph['people'][pid].get('facts', [])
                 if any(numbers.intersection(re.findall(r'\b\d+\b', text)) for text in strings(fact.get('text')))
                 for sid in fact.get('sources', [])}
        for sid in cited:
            source = graph['sources'].get(sid, {})
            rid = source.get('record')
            if not rid or 'excerpt' in source or withdrawals.linked(sid) or withdrawals.linked(rid):
                continue
            record = load(record_path(instance, rid), {})
            if not record or protected_record(record) or record.get('family_only'):
                continue
            url = (record.get('source') or {}).get('url')
            if isinstance(url, str) and url in self.approved_posts:
                self.citations[sid] = (self.approved_posts[url], url)

    def safe(self, value, *, life=False, whole=False):
        from familiar.instance.memory_visibility import require_displayable
        try:
            require_displayable(self.instance, value, selection=self.private_memory)
        except ValueError:
            return False
        for text in _dated_values(value):
            refs_checked = (PROSE_URL.sub(lambda m: '' if m[0].rstrip('.,;!?') in self.approved_posts else m[0], text)
                            if self.approved_posts and 'https://' in text else text)
            checked = _without_lookup_dates(text) if whole else text
            copied = self.hidden and not life and (
                any(self.hidden(checked)) or checked != text and any(
                    not NUMERIC_DATE.fullmatch(term) for term in self.hidden(text)))
            if (life and any(self.withdrawn_words(text))
                    or copied or not (life or whole) and _later_year(text, self.through)
                    or self.protected(text) or self.private_names(text) or self.prose.reason(text)
                    or re.search(r'//|\\|@|www\.|\b(?:mailto|tel|file|archive):|\+\d(?:[\s()-]*\d){8,}', refs_checked)
                    or re.search(r'\b(?:R|REC|SRC|ACT)-[A-Z0-9]+-[A-Z0-9-]+', text)
                    or self.internal.intersection(re.findall(r'[\w:-]+', text.casefold()))):
                return False
        return True

    def papers(self, instance, graph):
        from .documents import BACK_SCRIPT, paper_preview, record_page
        from .guest_feeds import entry_crops_only, may_pass
        from .scans import paper_place

        self.documents, self.story_documents, self.references, self.scans = {}, {}, {}, {}
        self.whole_papers = []
        sources = {}
        attached = {m['sid']: m['asset'].lstrip('/') for p in graph['people'].values() for m in p.get('media', [])
                    if m.get('sid') and m.get('asset') and m.get('photo') is False}
        story_papers = {}
        for feed in graph['feeds']:
            if feed['id'] not in self.whole_feeds:
                continue
            for chapter in feed['chapters']:
                for section in (chapter, *chapter.get('extras', [])):
                    for doc in section.get('records', []):
                        if doc.get('record') and not doc.get('excerpt'):
                            story_papers.setdefault(doc['record'], doc)
        candidates = [(sid, source, False) for sid, source in graph['sources'].items()]
        candidates.extend((rid, doc, True) for rid, doc in story_papers.items())
        restricted_scans = {source['record'] for source in self.paper_catalogue.values()
                            if source.get('record') in story_papers and not may_pass(source)}
        records = {rid: load(record_path(instance, rid), {})
                   for rid in {source['record'] for _, source, _ in candidates if source.get('record')}}
        for sid, source, whole in candidates:
            rid = source.get('record')
            if entry_crops_only(records.get(rid, {})):
                asset = (self.media.registered_paper(source['full'], rid, sid) if whole and source.get('full')
                         else source.get('asset', '').lstrip('/') or attached.get(sid, ''))
                self.media.restrict_sheet(rid, records[rid], asset)
        for sid, source, whole in candidates:
            rid = source.get('record')
            roles = set(source.get('named', source.get('subjects', [])))
            subjects = roles | set(source.get('subjects', []))
            in_branch = roles & self.ids.keys()
            if whole and (rid in self.media.sheets or self.withdrawals.linked(rid)):
                continue
            # A contextual source can still support a passage without belonging to its cast.
            if (not (subjects if whole else (roles or subjects) & self.ids.keys()) or not subjects <= self.open
                    or source.get('_research_trace') or 'excerpt' in source):
                continue
            record = records.get(rid, {})
            origin = record.get('source') or {}
            # Older readings may only have contextual attribution. An editor can
            # explicitly restrict card links to identified participants in a reading.
            rights = origin.get('rights')
            literal_only = isinstance(rights, dict) and rights.get('guest_card_context') is False
            if not roles and not literal_only:
                in_branch = subjects & self.ids.keys()
            named = [self.ids[p] for p in sorted(in_branch)]
            asset = '' if whole else source.get('asset', '').lstrip('/') or attached.get(sid, '')
            if whole and source.get('full'):
                asset = self.media.registered_paper(source['full'], rid, sid)
            imported = not record and source.get('kind') == 'import' and bool(asset)
            if imported:
                record = {'title': source.get('title'), 'kind': 'import', 'reading': source.get('description')}
            elif not record or record.get('kind') not in {'archive-record', 'index-entry', 'home-paper'}:
                continue
            if (protected_record(record) or source.get('_document_private') or record.get('family_only')
                    or record.get('record_role') in {'analysis', 'research-trace', 'catalogue'}
                    or not closure(instance, source, shape='source').people <= self.open):
                continue
            url = origin.get('url') or source.get('url')
            post = _numbered_post(url)
            credit = _publication_credit(origin) if post else ''
            if credit and not self.safe(credit, whole=whole):
                credit = ''
            title = _reading(source.get('title') or record.get('title'), self.lang)
            shown = record if imported else project(record, 'record', [self.lang])
            body = {k: shown[k] for k in ('fields', 'reading', 'events') if shown.get(k)}
            for event in body.get('events', []):
                for key in list(event):
                    if key not in ('date', 'place_text', 'text'):
                        del event[key]
            # An index can combine a historical entry with a later award or
            # annotation. Retain its complete heading only for a dated excerpt.
            shortened = False
            if (not whole and record.get('kind') == 'index-entry' and title and _later_year(title, self.through)
                    and ' — ' in title):
                heading = title.partition(' — ')[0]
                if re.search(r'\b(?:1\d{3}|20\d\d)\b', heading):
                    title, shortened = heading, True
            if (not whole and title and _later_year(title, self.through) and record.get('kind') == 'index-entry'
                    and url in self.approved_posts and origin.get('holder')):
                # The date in a forum heading is the date of publication, not of the evidence.
                title, shortened = f"{origin['holder']} · № {post}", True
            if not whole and title and _later_year(title, self.through):
                self.omitted.append(dict(kind='paper', source=sid, reason='unsafe title or later record date'))
                continue
            where = 'paper ' + sid
            historical = self.historical_names([sid])
            clean_title = self.names.reading(title, where, subjects, historical=historical)
            clean_body = self.names.reading(body, where, subjects, historical=historical)
            if 'fields' in clean_body:
                clean_body['fields'] = {self.names.reading(k, where, subjects, historical=historical): v
                                        for k, v in clean_body['fields'].items()}
            shortened = shortened or clean_title != title or clean_body != body
            title, body = clean_title, clean_body
            credit = self.names.reading(credit, where, subjects)
            if not title or not self.safe([title, record.get('date')], whole=whole):
                self.omitted.append(dict(kind='paper', source=sid, reason='unsafe title or later record date'))
                continue
            # A register may contain several independent entries. Keep whole
            # fields, never a sentence cut in the middle or a changed reading.
            before = len(body.get('fields', {})) + len(body.get('events', [])) + int('reading' in body)
            fields = {k: v for k, v in body.get('fields', {}).items()
                      if not k.endswith('_id') and self.safe([k, v], whole=whole)}
            events = [event for event in body.get('events', []) if self.safe(event, whole=whole)]
            reading = body.get('reading') if self.safe(body.get('reading'), whole=whole) else None
            body = {k: v for k, v in dict(fields=fields, events=events, reading=reading).items() if v}
            if not body and not (whole or imported):
                self.omitted.append(dict(kind='paper', source=sid, reason='no safe historical reading'))
                continue
            partial = shortened or len(fields) + len(events) + int(bool(reading)) < before
            if partial:
                title += ' · ' + {'ru': 'выдержки', 'pl': 'fragmenty', 'sv': 'utdrag'}.get(self.lang, 'excerpts')
            key = f'd-{len(sources) + 1}'
            name = f'sources/{key}.html'
            row = dict(id=key, title=title, named=named, subjects=named, kind='archive-record', asset=name)
            if (place := paper_place(record)) and self.safe(place):
                row['paperPlace'] = self.names.reading(place, where, subjects)
            row['description'] = paper_preview(' · '.join(strings([body.get('reading'), body.get('fields')])))
            image = None if whole and rid in restricted_scans else self.media.sheet(
                asset, sid, rid, record, source, partial)
            if image:
                row['image'] = image
                if asset and not whole:
                    self.scans['/' + asset] = image
            elif not body:
                continue
            if partial:
                self.omitted.append(dict(kind='excerpt', source=sid, reason='withheld field, reading or event'))
            page = record_page(
                body, title, self.lang,
                fictional_family=bool(instance.config['family'].get('fictional') or record.get('fictional')),
                scan='../' + row['image'] if 'image' in row else None,
                citations=() if entry_crops_only(record) else self.approved_posts)
            page = page.decode().replace(f'<script defer src="/{BACK_SCRIPT}"></script>', '').replace('href="/"', 'href="../"')
            href = '' if entry_crops_only(record) else _archive_link(url)
            if post and not entry_crops_only(record) and (credit or url in self.approved_posts):
                href = url
            credit = html.escape(credit)
            if href and not self.names.private_token(href):
                # The parsed number identifies a public post, even if it looks like a year.
                label = f'№ {post}' if post else href.split('/')[2]
                link = f'<a href="{html.escape(href)}" target="_blank" rel="noopener noreferrer">{label} ↗</a>'
                credit = f'{credit} · {link}' if credit else link
            elif post and credit and entry_crops_only(record):
                # Credit the post while keeping the route to the restricted scan closed.
                credit += f' · № {post}'
            if credit:
                page = page.replace('</main>', f'<p class="document-credit">{credit}</p></main>')
            self.files[name] = page.encode()
            sources[key] = row
            if whole:
                self.story_documents[rid] = name
                self.whole_papers.append(key)
            else:
                self.references[sid] = key
                self.documents[rid] = name
            self.uses.append(dict(item='source:' + sid, field='document', person=None, record=rid))
        for sid, key in self.references.items():
            parent = self.references.get(graph['sources'][sid].get('paper'))
            if parent and parent != key:
                sources[key]['paper'] = parent
        return sources

    def reading_source(self, ref):
        if ref in self.reading_sources:
            return self.reading_sources[ref]
        source = self.paper_catalogue.get(ref, {})
        record = load(record_path(self.instance, source.get('record') or ref), {})
        title = ' '.join(strings([source.get('title'), record.get('title')]))
        family = (source.get('kind') == 'memory' or record.get('kind') == 'memory'
                  or source.get('type') == 'family-testimony' or _FAMILY_INPUT.match(title))
        paper = (source.get('kind') in {'archive-record', 'index-entry', 'home-paper'}
                 or record.get('kind') in {'archive-record', 'index-entry', 'home-paper'}
                 or _VITAL_PAPER.search(title)
                 or any(map(_SCAN_COPY.search, strings([source.get('local'), source.get('asset')]))))
        dates = [record.get('date'), *(e.get('date') for e in record.get('events', []))]
        years = [interval[0] for date in strings(dates) if (interval := _birth_bounds(date))]
        if not years:
            years = [interval[0] for field in (record.get('fields') or {}) if (interval := _birth_bounds(field))]
        if not years:
            years = [int(year) for year in re.findall(r'(?<!\d)(?:1\d{3}|20\d\d)(?!\d)', title)]
        result = bool(family), min(years) if paper and years else None
        self.reading_sources[ref] = result
        return result

    def historical_names(self, refs):
        from familiar.tree.life import recorded
        from familiar.tree.name_spelling import given_form, transliterate

        if not refs:
            return ()
        result = set()
        for ref in refs:
            source = self.paper_catalogue.get(ref, {})
            rid = source.get('record') or ref
            if self.withdrawals.linked(ref) or self.withdrawals.linked(rid):
                continue
            if rid not in self.historical_sources:
                record = load(record_path(self.instance, rid), {})
                names = set()
                if (recorded(record) and not protected_record(record) and not record.get('family_only')
                        and record.get('record_role') not in {'analysis', 'research-trace', 'catalogue'}):
                    for when, _, actor in _named_acts(record):
                        if _birth_bounds(when)[1] > self.through or not actor.get('given'):
                            continue
                        for surname in (actor.get('surname'), actor.get('maiden')):
                            if surname:
                                given = actor['given']
                                names.add(_name_words(f'{given} {surname}'))
                                for language in ('ru', 'pl', 'en'):
                                    written_given = given_form(given, language, polish=True)
                                    names.add(_name_words(f'{written_given} {transliterate(surname, language)}'))
                self.historical_sources[rid] = names
            result.update(self.historical_sources[rid])
        return result

    def privacy_reason(self, sentence, *, family=False, young=False, label=''):
        if family:
            return 'family comments or notes only'
        if reason := self.prose.reason(sentence):
            return reason
        if self.private_names(sentence) or self.protected(sentence):
            return 'hidden full name'
        if any(self.withdrawn_words(sentence)):
            return 'withdrawn paper wording'
        late = _later_year(sentence, self.through)
        if (young or late) and PAPER_NUMBER.search(sentence):
            return 'private number in a later paper'
        if (young or late) and (_STILLBIRTH.search(sentence)
                               or (young or _VITAL_PAPER.search(sentence)) and self.names.late_names(sentence, label)):
            return 'later paper names someone outside the branch'
        if self.names.distinct_in_context(sentence, young=young or late):
            return 'hidden given name in context'

    def card_text(self, text, where, cast, reason, *, reference_number=False, historical=()):
        if isinstance(text, dict):
            return {k: self.card_text(v, where, cast, reason, reference_number=reference_number, historical=historical)
                    for k, v in text.items()}
        if isinstance(text, str) and reference_number:
            # A removable number in a source parenthesis need not erase the
            # surviving statement about the card's owner.
            def detach(parenthesis):
                def omit(number):
                    self.names.omit(number[0], where, 'private number in a later paper')
                    return '[…]'
                return PAPER_NUMBER.sub(omit, parenthesis[0])
            text = re.sub(r'\([^()\n]*\)', detach, text)
        return self.names.reading(text, where, cast, reason=reason, historical=historical)

    def view(self, value, shape, *, life=False, where='reading', screened=False, whole=False, paper=None):
        """Walk the reader schema. Storage references have no implicit guest meaning."""
        from familiar.instance.publication import SCHEMAS
        if value is None:
            return None
        if isinstance(shape, list):
            rows = [out for child in value if (out := self.view(
                child, shape[0], life=life, where=where, whole=whole, paper=paper)) is not None]
            if shape[0] in ('game-step', 'choice', 'assembly-part', 'episode-role') and len(rows) != len(value):
                return None
            return rows
        if isinstance(shape, tuple):
            return {self.ids[p]: self.view(v, shape[1], where=where, whole=whole)
                    for p, v in value.items() if p in self.ids and p in self.open}
        if shape == 'reference':
            return self.ids.get(value) or self.references.get(value) or self.scans.get(value)
        if shape == 'text' and isinstance(value, dict) and len(value) > 1:
            # One withheld spelling must not discard the other languages of a name or place.
            return {k: v for k, item in value.items()
                    if (v := self.view(item, shape, where=where, life=life, screened=screened)) is not None} or None
        if shape in ('text', 'scalar', 'name-row'):
            if not screened:
                value = self.names.reading(value, where, only_full=True)
            return value if self.safe(value, life=life, whole=whole) else None
        if shape == 'image':
            return self.media.picture(value, where=where, whole=whole)
        if shape == 'document' and (whole or value.get('record') in self.media.cuts):
            paper = value.get('record')
        out = {}
        for key, child in value.items():
            if SCHEMAS[shape][key].policy == 'host-private':
                continue
            if key in {'notes', 'url', 'retiredFacts', 'origin', 'identityAliases', 'reportedKinship', 'version', 'eventKey', 'replaces',
                       'readerClan', 'toldBy', 'source_text', 'author', 'excerpt', 'full', 'asset'}:
                continue
            if key == 'record' and shape not in ('game-truth', 'flow'):
                continue
            if not whole and key in ('year', 'before', 'latest') and type(child) is int and child > self.through:
                continue
            if shape == 'activity' and key == 'key':
                continue
            if shape == 'birth-guess-anchor' and (key == 'id' and (child not in self.ids or child not in self.open)):
                return None
            if shape == 'flow' and key in ('figure', 'record'):
                out[key] = child
                continue
            dated = life and key in _CARD_PROSE.get(shape, ())
            screened_text = shape == 'chapter' and key in ('title', 'text', 'ask', 'more', 'text_kids') or shape == 'kids' and key == 'text'
            shown = self.view(child, SCHEMAS[shape][key].shape, where=where, screened=screened_text,
                              life=dated or shape == 'person' and key in ('events', 'cardPresentation'), whole=whole,
                              paper=paper)
            if shown is not None:
                out[key] = shown
            elif shape in ('game', 'game-step', 'choice', 'episode', 'activity', 'assembly', 'assembly-part', 'episode-role', 'spot', 'timeline-stop'):
                return None
        if shape == 'birth-guess' and len(out.get('anchors', [])) < len(value.get('anchors', [])):
            out.pop('told', None)
        if shape == 'game-route':
            asset = self.media.assets.get(value.get('asset', '').lstrip('/'))
            if not asset:
                return None
            out['asset'] = asset[0]
        if shape == 'link':
            return None
        if shape == 'node':
            if 'id' in out:
                out.pop('year', None)
            elif 'name' not in out:
                return None
        if shape in ('document', 'snippet'):
            if image := self.scans.get(value.get('asset')) or (paper and self.media.paper_asset(value.get('asset'), paper)):
                out['asset'] = image
            if path := ((whole and paper and ((paper not in self.media.cuts and self.media.paper_asset(value.get('full'), paper))
                                               or self.story_documents.get(paper)))
                        or self.documents.get(value.get('record'))):
                out['full'] = path
            if paper and shape == 'document' and image and not out.get('kind'):
                kind = load(record_path(self.instance, paper), {}).get('kind')
                if label := {'archive-record': 'archive-scan', 'home-paper': 'home-paper', 'index-entry': 'index'}.get(kind):
                    out['kind'] = label
        if shape in ('fact', 'retired-fact', 'note', 'snippet') and not (out.get('text') or out.get('read')):
            return None
        if shape == 'fact':
            citations = {number: url for sid in value.get('sources', []) if sid in self.citations
                         for number, url in [self.citations[sid]]
                         if any(re.search(rf'\b{number}\b', text) for text in strings(out.get('text')))}
            if citations:
                out['citations'] = citations
        if shape == 'activity' and out.get('kind') not in out and 'picture' not in out:
            return None
        return out

    def feeds(self, graph):
        from .experiences import protect_game_media

        feeds = []
        delivered = []
        self.chapters = {}
        self.whole_delivered = []
        for feed in graph['feeds']:
            whole = feed['id'] in self.whole_feeds
            chapters = []
            for chapter in feed['chapters']:
                raw = self.originals[feed['id'], chapter['id']]
                # The narrative projector may supply an author's outside
                # alternative. A missing reading, however, cannot be recovered.
                if not _reading(chapter.get('text'), self.lang):
                    self.omit(feed['id'], raw, 'a withheld source changes the story', 'text')
                    continue
                prose = [_reading(chapter.get(k), self.lang) for k in ('title', 'text', 'ask', 'more', 'text_kids')]
                prose.extend([chapter.get('kids'), chapter.get('figures'), chapter.get('picture')])
                reason = next((r for s in _dated_values(prose) if (r := self.prose.reason(s))), None)
                if reason:
                    self.omit(feed['id'], raw, reason)
                    continue
                # Notes on the evidence are independent paragraphs. A later
                # bibliography entry must not erase the other qualifications.
                where = feed['id'] + '/' + chapter['id']
                chapter = self.chapter_reading(chapter, raw, where)
                more = _reading(chapter.get('more'), self.lang)
                if more and not self.safe(more, whole=whole):
                    kept = []
                    for line in more.splitlines():
                        # Modern editions of older sources are often cited in
                        # parentheses. Mark an omission, never re-date a source.
                        if not whole:
                            line = re.sub(r'\([^()\n]*\)', lambda m: '[…]' if _later_year(m[0], self.through)
                                          else m[0], line)
                        if line.strip(' -[…]') and self.safe(line, whole=whole):
                            kept.append(line)
                        elif line.strip() and (not kept or kept[-1] != '[…]'):
                            kept.append('[…]')
                    if any(line != '[…]' for line in kept):
                        chapter = chapter | {'more': {self.lang: '\n'.join(kept)}}
                out = self.view(chapter, 'chapter', where=where, whole=whole)
                if raw.get('more') and not _reading(out.get('more'), self.lang):
                    self.omit(feed['id'], raw, 'no permitted reading of the chapter notes', 'more')
                    continue
                if not out.get('text') or not out.get('title') or (
                        raw.get('kids') and not out.get('kids', {}).get('text')):
                    self.omit(feed['id'], raw, 'a reading names a protected person, private reference or later year')
                    continue
                if isinstance(out.get('part'), dict):
                    part = out.pop('part')
                    if heading := part.get('title') or part.get('name'):
                        out['part'] = heading
                out['id'] = f'chapter-{len(chapters) + 1}'
                # The flow indexes the original figure array. A withheld scan must
                # not silently turn into the next picture in the book.
                figures = {pic['asset']: n for n, pic in enumerate(out.get('figures', []))}
                placements = chapter if whole else raw
                flow = []
                for n, beat in enumerate(out.get('flow', [])):
                    if 'figure' in beat:
                        index = beat.pop('figure')
                        original = placements['figures'][index]['asset'].lstrip('/')
                        target = self.media.assets.get(original)
                        if target and target[0] in figures:
                            beat['figure'] = figures[target[0]]
                    if 'do' in beat:
                        beat['do']['key'] = f'play-{len(feeds)+1}-{len(chapters)+1}-{n+1}'
                    if len(beat) > 1:
                        flow.append(beat)
                out['flow'] = flow
                if out.get('game') and any(b.get('do', {}).get('game') == out['game'] for b in flow):
                    del out['game']
                self.chapters[feed['id'], chapter['id']] = dict(feed=f'feed-{len(feeds)+1}', id=out['id'])
                chapters.append(out)
                delivered.append((feed['id'], raw, out))
            if chapters:
                output = dict(id=f'feed-{len(feeds)+1}', chapters=chapters,
                              title=feed['title'] if self.safe(feed['title'], whole=whole) else self.spec.get('title', ''))
                people = {pid for chapter in chapters for pid in chapter.get('people', [])}
                output['people'] = sorted(people)
                if feed.get('line') and self.safe(feed['line'], whole=whole):
                    output['line'] = feed['line']
                if whole:
                    for key in ('lead', 'period'):
                        if feed.get(key) and self.safe(feed[key], whole=True):
                            output[key] = feed[key]
                if feed.get('poster') and (poster := self.media.picture(feed['poster'], whole=whole)):
                    output['poster'] = poster
                    if feed.get('sign_at') in self.ids and feed['sign_at'] in self.open and poster.get('sign'):
                        output['sign_at'] = self.ids[feed['sign_at']]
                output['names'] = {self.ids[pid]: name for pid, name in feed.get('names', {}).items()
                                   if self.ids.get(pid) in people and self.safe(name)}
                output['cover'] = next((pic['asset'] for c in chapters for pic in
                                        [c.get('picture'), *c.get('figures', [])] if pic), '')
                if output.get('poster'):
                    output['cover'] = output['poster']['asset']
                self.media.film(feed['id'], output)
                if whole:
                    self.whole_delivered.append(output['id'])
                feeds.append(output)
        protect_game_media({'feeds': feeds})
        titles = {title.casefold() for item in feeds for chapter in item['chapters']
                  if (title := _reading(chapter.get('title'), self.lang))}
        for feed, raw, chapter in delivered:
            if more := _reading(chapter.get('more'), self.lang):
                def available(match, feed=feed, raw=raw):
                    title = match.group('title')
                    if title and title.casefold() in titles:
                        return match[0]
                    self.omitted.append(dict(kind='chapter-pointer', feed=feed, chapter=raw['id'],
                                             reason='target not in guest reading', text=match[0].strip()))
                    return ''
                edited = _MORE_POINTER.sub(available, more)
                if edited != more:
                    chapter['more'] = {self.lang: edited} if isinstance(chapter['more'], dict) else edited
            for _ in range(_plays(raw) - _plays(chapter)):
                self.omitted.append(dict(kind='game', feed=feed, chapter=raw['id'],
                                         reason='game needs withheld material'))
        return feeds

    def chapter_reading(self, chapter, raw, where):
        # The narrative projector joins the permitted paragraphs. Reuse an
        # exact match to the attributed block, including its outside reading.
        from familiar.instance.narrative import text_sources

        chapter = dict(chapter)
        kids = chapter.get('kids')
        shared_kids_text = kids and kids.get('text') == chapter.get('text_kids')
        for field in ('title', 'text', 'ask', 'more', 'text_kids'):
            text = _reading(chapter.get(field), self.lang)
            if not isinstance(text, str):
                continue
            scopes = {}
            sources = {}
            for block in raw.get('_prose', {}).get(field, []):
                alternate = block.get('otherwise') or {}
                for reading, default in ((block, raw.get('people', [])), (alternate, [])):
                    authored = _reading(reading.get('text'), self.lang) or ''
                    for paragraph in authored.split('\n\n'):
                        if paragraph:
                            scopes.setdefault(paragraph, set()).update(reading.get('people') or default)
                            sources.setdefault(paragraph, set()).update(text_sources(reading))
            def revise(paragraph, sources=sources, scopes=scopes):
                refs = sources.get(paragraph, text_sources(raw))
                family = bool(refs) and all(self.reading_source(ref)[0] for ref in refs)
                reason = (lambda sentence: self.privacy_reason(sentence, family=True)) if family else None
                return self.names.reading(paragraph, where, scopes.get(paragraph, raw.get('people', [])),
                                          reason=reason, historical=self.historical_names(refs))
            revised = '\n\n'.join(map(revise, text.split('\n\n')))
            if revised != text:
                chapter[field] = {self.lang: revised} if isinstance(chapter[field], dict) else revised
        if kids and 'text' in kids:
            if shared_kids_text:
                chapter['kids'] = kids | {'text': chapter['text_kids']}
            else:
                cast = raw.get('kids', {}).get('_people', raw.get('people', []))
                chapter['kids'] = kids | {'text': self.names.reading(kids['text'], where, cast)}
        return chapter

    def atlas(self, atlas):
        # The reader has already checked each stop's sources. An entire route
        # must survive: joining stops across a missing one would invent a trip.
        ids = {key: self.ids[p] for key, row in atlas.get('people', {}).items()
               if (p := row.get('person_id')) in self.ids and p in self.open}
        places, paths, stops, people = [], [], {}, {}
        for place in atlas.get('places', []):
            cast = place['people']
            if not cast or not set(cast) <= ids.keys():
                continue
            row = {k: v for k, v in place.items() if k not in ('people', 'chapter', 'id', 'story')}
            if not self.safe(row) or not _birth_bounds(row.get('years')):
                continue
            if (story := place.get('story')) and self.safe(story):
                row['story'] = story
            if chapter := place.get('chapter'):
                if link := self.chapters.get((chapter['feed'], chapter['id'])):
                    row['chapter'] = link
            for key in cast:
                pid = ids[key]
                people[pid] = dict(id=pid, person_id=pid, kin={}, name='')
            stops[place['id']] = row['id'] = f'place-{len(places)+1}'
            places.append(row | dict(people=[ids[key] for key in cast]))
        for route in atlas.get('paths', []):
            if ids.get(route['person']) not in people or not set(route['stops']) <= stops.keys():
                continue
            row = {k: v for k, v in route.items() if k not in ('id', 'person', 'stops')}
            if self.safe(row):
                paths.append(row | dict(id=f'route-{len(paths)+1}', person=ids[route['person']],
                                        stops=[stops[s] for s in route['stops']]))
        if places:
            return dict(schema_version=1, places=places, people=people, homes=[], paths=paths, unlocated=[])

    def cards(self, graph):
        result = dict(people={}, families=[], edges=[], associations=[], cardStatuses={}, root=(self.ids | self.masked)[self.root],
                      clans=self.clans, unjoined=self.unjoined,
                      lineOnly=[key for pid, key in self.ids.items() if pid not in self.open])
        if self.cut.ancestor in self.ids:
            result['guestAncestor'] = result['root']
        for pid, key in self.ids.items():
            person = graph['people'][pid]
            if pid in self.open:
                person = self.card_grounds(person, key)
                card = self.view(person, 'person', where='card ' + key, life=True)
                if (summary := card.get('summary')) and all(
                        not re.sub(r'\[(?:…|\.\.\.)\]', '', text).strip() for text in strings(summary)):
                    card.pop('summary')
                # A surviving reading outranks the fallback estimate, even when
                # the index lost a reference to the original document.
                basis = self.instance._guest_people[pid].get('cardPresentation', {})
                born = basis.get('birth')
                event = any(e.get('date') == born and (e.get('type') == 'birth' or e.get('tag') == 'BIRT')
                            for e in card.get('events', []))
                age = basis.get('birthKind') == 'age' and any(
                    year in text for year in re.findall(r'\b\d{4}\b', str(born))
                    for text in strings(card.get('facts', [])))
                if born and (event or age) and self.safe(born, life=True):
                    card.setdefault('cardPresentation', {}).update(birth=born, birthKind=basis.get('birthKind', 'source'))
                    card.pop('birthGuess', None)
                presentation = card.get('namePresentation', {})
                if local := presentation.get('byLanguage', {}).get(self.lang):
                    card['name'] = card['treeName'] = presentation['display'] = local
                elif 'name' not in card:
                    if not (name := card.get('treeName')):
                        raise ValueError('No displayable name for a guest card')
                    card['name'] = name
                if pid in graph.get('cardStatuses', {}):
                    status = graph['cardStatuses'][pid]
                    result['cardStatuses'][key] = {k: status[k] for k in ('family_memory', 'in_original_tree') if k in status}
            else:
                card = dict(id=key, name=person['name'], treeName=person.get('treeName', person['name']),
                            facts=[], events=[], media=[])
                if local := person.get('namePresentation', {}).get('byLanguage'):
                    card['namePresentation'] = {'byLanguage': local}
                    if (home := person['namePresentation'].get('homeName')) and self.safe(home):
                        card['namePresentation']['homeName'] = home
                    if name := local.get(self.lang):
                        card['name'] = card['treeName'] = name
            result['people'][key] = card | self.years.get(key, {})
        for collection in ('edges', 'associations', 'families'):
            for row in graph.get(collection, []):
                if row.get('identity') or row.get('status') in ('rejected', 'disproved', 'declined'):
                    continue
                members = {row[k] for k in ('from', 'to', 'parent', 'child', 'husband', 'wife') if row.get(k)}
                if len(members) != 2 or not members <= self.ids.keys():
                    continue
                if collection == 'associations' and row.get('type') not in ('spouse', 'sibling', 'parent'):
                    continue
                item = self.view(row, 'family' if collection == 'families' else 'edge')
                if not members <= self.open or set(row.get('children', [])) - self.open:
                    item = {k: v for k, v in item.items() if k in
                            {'from', 'to', 'parent', 'child', 'husband', 'wife', 'children', 'type', 'role', 'status', 'weight'}}
                result[collection].append(item)
        for key in self.masked.values():
            result['people'][key] = {'id': key, **self.years.get(key, {})}
        for kind, a, b, unsure in self.ties:
            status = 'hypothesis' if unsure else 'export'
            if kind == 'parent':
                result['edges'].append(dict(parent=a, child=b, status=status))
            else:
                result['associations'].append({'type': kind, 'from': a, 'to': b, 'status': status})
        result['householdCount'] = household_count(result, self.masked.values())
        if self.cut.ancestor and self.cut.representative in self.ids:
            representative = self.cut.representative
            form = self.instance._guest_people[representative].get('sex')
            result['connection'] = dict(representative=self.ids[representative],
                                        generations=self.cut.guest_generations,
                                        form={'M': 'm', 'F': 'f'}.get(form, ''))
        return result

    def card_grounds(self, person, key):
        where = 'card ' + key
        cast = (self.names.ids[key],)
        def narrative_reason(sentence):
            if person['id'] in self.late_birth_kin and _STILLBIRTH.search(sentence) and (
                    _later_year(sentence, self.through) or not re.search(r'\b(?:1\d{3}|20\d\d)\b', sentence)):
                return 'later paper names someone outside the branch'
            return self.privacy_reason(sentence)

        out = {k: self.names.reading(v, where, cast, reason=narrative_reason)
               if k in ('summary', 'story') else v for k, v in person.items()}
        for field in ('facts', 'events'):
            if field not in person:
                continue
            out[field] = []
            for row in person[field]:
                refs = set(row.get('sources') or ()) | set(row.get('provenance') or ())
                if row.get('record'):
                    refs.add(row['record'])
                support = [self.reading_source(ref) for ref in refs]
                family = bool(support) and all(private for private, _ in support)
                young = any(year and year > self.through for _, year in support)
                early = any(year and year <= self.through for _, year in support)
                label = ' '.join(strings(row.get('label')))
                historical = self.historical_names(refs) if not young and not family else ()
                concerns_stillbirth = _STILLBIRTH.search(label) and (young or any(
                    _later_year(text, self.through) for text in strings([label, row.get('text'), row.get('date')])))
                def reason(sentence, young=young, early=early, family=family,
                           concerns_stillbirth=concerns_stillbirth, label=label):
                    retells_late = young and (not early or _later_year(sentence, self.through) or _VITAL_PAPER.search(sentence))
                    if concerns_stillbirth:
                        return 'later paper names someone outside the branch'
                    return self.privacy_reason(sentence, family=family, young=retells_late, label=label)
                revised = dict(row)
                for name in ('text', 'note', 'basis', 'decision', 'cause'):
                    if name in revised:
                        revised[name] = self.card_text(revised[name], where, cast, reason,
                                                       reference_number=young and not early and not family, historical=historical)
                if 'label' in revised:
                    revised['label'] = self.names.reading(revised['label'], where, cast)
                if any(text.strip(' […].') for text in strings(revised.get('text') or revised.get('note'))) or (
                        field == 'events' and not family and not reason(' '.join(strings([row.get('type'), row.get('date')])))):
                    out[field].append(revised)
        return out


def piece(instance, selection, words):
    from familiar.instance.memory_visibility import require_displayable
    from familiar.instance.paper_withdrawals import Withdrawals
    from .graph import _assemble, paper_attribution
    from .guest_feeds import Media

    withdrawals = Withdrawals(instance)
    branch = Branch(instance, selection, withdrawals)
    source = _assemble(instance, guest=branch, paper_words=words, withdrawals=withdrawals)
    branch.media = Media(instance, branch, words)
    from familiar.instance.publication import paper_matcher, withheld_words
    from .card_reading import apply_places
    literal_terms = withheld_words(instance, words)
    branch.literal_terms = literal_terms
    branch.hidden = paper_matcher(literal_terms)
    branch.withdrawn_words = paper_matcher(term for term, refs in literal_terms.items() if any(map(withdrawals.linked, refs)))
    papers = branch.papers(instance, source)
    paper_attribution(source)
    # Only the source narrative has had the guest paragraph reading. Keep the
    # other languages strictly to structured names and places of the same cut.
    graph = project(source, 'graph', [branch.lang])
    for pid in branch.ids:
        if presentation := source['people'][pid].get('namePresentation'):
            graph['people'][pid]['namePresentation'] = project(presentation, 'name-presentation', instance.reader_languages)
    # Papers have already been selected and re-keyed. Read only their surviving place keys.
    apply_places(instance, graph, papers=papers, keep_story_language=True)
    out = branch.cards(graph)
    out.update(sources=papers, feeds=branch.feeds(graph))
    if atlas := branch.atlas(graph.get('worldMap', {})):
        out['worldMap'] = atlas
    used_places = {s.get('paperPlace') for s in papers.values()}
    out['placeNames'] = {k: safe for k, v in graph.get('placeNames', {}).items()
                         if k in used_places and (safe := branch.view(v, 'text', where='paper place'))}
    research = dict(_showcase(branch.spec, branch.ids, branch.through))
    for rows in research.values():
        for row in rows:
            row.setdefault('people', [])
            if not set(row.get('people', [])) <= {branch.ids[p] for p in branch.ids.keys() & branch.open}:
                raise ValueError('Guest research concerns a protected person')
            if not branch.safe({k: v for k, v in row.items() if k != 'citations'}):
                raise ValueError('Guest research contains a protected name or internal reference')
    title = branch.spec.get('title') or out['people'][out['root']].get('name') or 'Familiar'
    if not branch.safe(title):
        raise ValueError('Unsafe guest title')
    # The paper path cleans its reading before deciding whether a scan can travel.
    # The other surfaces share one pass over the already projected guest text.
    identity = {'name', 'treeName', 'namePresentation', 'names', 'surnameDisplay', 'facts', 'events', 'summary', 'story'}
    for pid, card in out['people'].items():
        context = (branch.names.ids[pid],) if pid in branch.names.ids else ()
        for key in card:
            if key not in identity:
                card[key] = branch.names.reading(card[key], 'card ' + pid, context)
    for feed in out['feeds']:
        feed_cast = [branch.names.ids[pid] for pid in feed.get('people', []) if pid in branch.names.ids]
        for chapter in feed['chapters']:
            cast = [branch.names.ids[pid] for pid in chapter.get('people', []) if pid in branch.names.ids]
            for key in chapter.keys() - {'title', 'text', 'ask', 'more', 'text_kids', 'kids'}:
                item = chapter[key]
                heading = _reading(item.get('who'), branch.lang) if key == 'gen' else None
                chapter[key] = branch.names.reading(item, feed['id'] + '/' + chapter['id'], cast,
                                                     only_full=bool(heading and branch.names.named_heading(heading, feed_cast)))
        for key in feed.keys() - {'chapters'}:
            feed[key] = branch.names.reading(feed[key], feed['id'], only_full=True)
    for key in ('edges', 'associations', 'families', 'worldMap', 'placeNames'):
        if key in out:
            out[key] = branch.names.reading(out[key], key, only_full=True)
    research = branch.names.reading(research, 'research', only_full=True)
    title = branch.names.reading(title, 'branch title', only_full=True)
    require_displayable(instance, [out, research], selection=branch.private_memory)
    branch.media.finish(out)
    for text in _dated_values([out, research]):
        if reason := branch.prose.reason(text):
            raise ValueError('Private guest text: ' + reason)
    chapters = [c for f in out['feeds'] for c in f['chapters']]
    data = dict(title=title, language=branch.lang, languages=list(instance.reader_languages), through=branch.through, people=list(out['people']),
                hidden=list(branch.masked.values()), years=branch.years, households=out['householdCount'],
                protected=[key for pid, key in branch.ids.items() if pid not in branch.open],
                papers=list(papers), chapters=len(chapters), games=sum(map(_plays, chapters)),
                whole_feeds=branch.whole_delivered, whole_papers=branch.whole_papers)
    anchors = {key: pid for pid, key in branch.ids.items() if out['people'][key].get('name')}
    fallbacks = set()
    for key, pid in anchors.items():
        names = out['people'][key].get('namePresentation', {})
        for lang, surname in branch.surname_fallbacks.get(pid, ()):
            if (names.get('birthSurnameByLanguage', {}).get(lang) == surname
                    or any(row.get(lang) == surname for row in names.get('marriedBySpouse', {}).values())
                    or names.get('byLanguage', {}).get(lang, '').endswith(' ' + surname)):
                fallbacks.add((lang, surname))
    branch.omitted.extend(dict(kind='surname-fallback', language=lang, surname=surname,
                               reason='no surname form in that language') for lang, surname in sorted(fallbacks))
    files = _delivery(data, branch.files, branch.uses, out, research, anchors,
                      fictional=bool(instance.config['family'].get('fictional')))
    # Check rendered family material while private name forms are still in memory.
    # Neither the matcher nor the original ids go into the ticket or the reader.
    checked = set()
    for path, raw in files.items():
        if path.endswith(('.html', '.json')) and not path.startswith('piece/desk/'):
            # Consecutive entries of the opening translation array belong to different people.
            # Check each string (including keys) without inventing a surname-first name across rows.
            if path.endswith('.json'):
                keys = set()

                def collect(row, keys=keys):
                    keys.update(row)
                    return row

                prose = set(strings(json.loads(raw, object_hook=collect)))
                readings = (html.unescape(v) for v in (keys | prose) - checked)
                checked.update(keys, prose)
            else:
                decoded = html.unescape(raw.decode())
                prose = [re.sub('<[^>]*>', ' ', decoded)]
                readings = [decoded, *prose]
            if any(branch.private_names(v) or branch.names.full(v) for v in readings):
                raise ValueError('Private name in guest material: ' + path)
            if any(branch.names.private_token(value, rendered=True) for value in prose):
                raise ValueError('Private surname or paper number in guest material: ' + path)
            if path.endswith('.html') and branch.prose.reason(html.unescape(re.sub('<[^>]*>', ' ', raw.decode()))):
                raise ValueError('Private prose in guest reading')
    return data, files, branch.uses, branch.omitted, anchors


def _verify_private(graph, files, data):
    """Remove only the permitted occurrences of each private key, then look everywhere else."""
    hidden, named = set(data['hidden']), set(data['protected'])
    if (hidden & named or not (hidden | named) <= graph['people'].keys()
            or any(not re.fullmatch(r'g-[1-9]\d{0,5}', key) for key in hidden)):
        raise ValueError('Invalid private guest membership')
    for key in hidden | named:
        card = graph['people'][key]
        years = {k: card[k] for k in ('birthYear', 'estimatedYear') if k in card}
        if (len(years) > 1 or any(type(y) is not int or not 1 <= y <= date.today().year for y in years.values())
                or years != data['years'].get(key, {})):
            raise ValueError('Invalid private guest year')
        if key in hidden and card != {'id': key, **years}:
            raise ValueError('Hidden guest card contains details')
    if not hidden:
        return
    rest = graph | {'people': {k: v for k, v in graph['people'].items() if k not in hidden}}
    if rest['root'] in hidden:
        del rest['root']
    for collection in ('edges', 'associations'):
        rest[collection] = []
        for row in graph[collection]:
            ends = ('parent', 'child') if collection == 'edges' else ('from', 'to')
            if not any(row.get(k) in hidden for k in ends):
                rest[collection].append(row)
                continue
            keys = {*ends, 'status'}
            if collection == 'associations':
                if row.get('type') not in ('spouse', 'sibling'):
                    raise ValueError('Hidden guest relationship is not neutral')
                keys.add('type')
            if row.keys() != keys or row['status'] not in ('export', 'hypothesis'):
                raise ValueError('Hidden guest relationship contains details')
    # The split graph is checked separately by re-deriving every byte from graph.json.
    private_key = re.compile(r'(?<!\w)(?:' + '|'.join(map(re.escape, hidden)) + r')(?!\w)')
    if private_key.search(json.dumps(rest, ensure_ascii=False)):
        raise ValueError('Hidden guest reference outside kinship')
    for path, raw in files.items():
        if path == 'piece/graph.json' or path.startswith('piece/graph/'):
            continue
        if private_key.search(path) or path.endswith(('.html', '.json')) and private_key.search(html.unescape(raw.decode())):
            raise ValueError('Hidden guest reference outside the tree')


def paper_surfaces(files, data):
    """The literal paper check still covers every surface outside independent card readings."""
    whole = set(data.get('whole_feeds', ()))

    def scan_reading(value):
        if isinstance(value, dict):
            return {k: scan_reading(v) for k, v in value.items()}
        if isinstance(value, list):
            return [scan_reading(v) for v in value]
        return _without_lookup_dates(value) if isinstance(value, str) else value

    for path, raw in files.items():
        # verify_piece derives every split part from this exact graph and profile.
        if path.startswith('piece/graph/'):
            continue
        if path == 'piece/graph.json':
            graph = json.loads(raw)
            graph['feeds'] = [scan_reading(feed) if feed['id'] in whole else feed for feed in graph['feeds']]
            for person in graph['people'].values():
                if 'name' not in person:
                    continue
                for key in ('summary', 'story'):
                    person.pop(key, None)
                for key in _CARD_PROSE['card']:
                    person.get('cardPresentation', {}).pop(key, None)
                for rows, shape in (('facts', 'fact'), ('events', 'event')):
                    for row in person.get(rows, []):
                        for key in _CARD_PROSE[shape]:
                            row.pop(key, None)
            raw = encode(graph)
        yield path, raw


def verify_piece(files, data, units):
    """Check the actual deployment, including all split files, against the reviewed edition."""
    from hashlib import sha256
    from .parts import with_parts

    bound = {key.removeprefix('guest:file:'): digest for key, digest in units.items() if key.startswith('guest:file:')}
    if {name: sha256(raw).hexdigest() for name, raw in files.items()} != bound:
        raise ValueError('Guest file missing, changed or outside the reading ticket')
    graph = json.loads(files['piece/graph.json'])
    if (set(graph['people']) != set(data['people']) or graph['root'] not in graph['people']
            or any(pid != card['id'] for pid, card in graph['people'].items())):
        raise ValueError('Guest card outside the cut')
    _verify_private(graph, files, data)
    protected = set(data['protected']) | set(data['hidden'])
    if graph.get('householdCount') != data['households'] or household_count(graph, data['hidden']) != data['households']:
        raise ValueError('Guest households differ from the permitted relationships')
    if set(graph['lineOnly']) != set(data['protected']) or not set(graph['unjoined']) <= graph['people'].keys() - protected:
        raise ValueError('Guest household outside the permitted line')
    for row in [*graph['edges'], *graph['associations'], *graph['families']]:
        kin = {'from', 'to', 'parent', 'child', 'husband', 'wife', 'children', 'type', 'role', 'status'}
        endpoints = {row[k] for k in kin - {'children', 'type', 'role', 'status'} if row.get(k)}
        endpoints.update(row.get('children', []))
        if not endpoints <= graph['people'].keys() or protected & endpoints and row.keys() - kin - {'weight'}:
            raise ValueError('Guest relationship outside the permitted kinship')
        if protected & endpoints and 'weight' in row:
            weight = row['weight']
            if type(weight) not in (int, float) or not 0 <= weight <= 1:
                raise ValueError('Invalid guest relationship weight')
    if set(graph['sources']) != set(data['papers']):
        raise ValueError('Guest paper outside the cut')
    displayed = graph['people'].keys() - protected
    if not graph.get('worldMap', {}).get('people', {}).keys() <= displayed:
        raise ValueError('Protected person on guest map')
    for node in [*graph['feeds'], *graph['sources'].values(), *graph.get('worldMap', {}).get('places', [])]:
        if not set(_cast(node)) <= displayed:
            raise ValueError('Protected person in guest material')
    for key in data['protected']:
        card = graph['people'][key]
        if (card.keys() - {'name', 'id', 'treeName', 'namePresentation', 'events', 'facts', 'media'}
                or card.get('namePresentation', {}).keys() - {'byLanguage', 'homeName'}
                or any(card.get(k) for k in ('events', 'facts', 'media'))
                or any(re.search(r'\d', text) for text in strings([card.get('name'), card.get('treeName'),
                                                                card.get('namePresentation')]))):
            raise ValueError('Protected guest card contains details')
    parts = with_parts({'graph.json': files['piece/graph.json'], 'reader-profile.json': files['piece/reader-profile.json']})
    if {k: v for k, v in parts.items() if k.startswith('graph/')} != {
            k.removeprefix('piece/'): v for k, v in files.items() if k.startswith('piece/graph/')}:
        raise ValueError('Guest reader parts differ from the checked tree')
    for person in graph['people'].values():
        # Card statements were checked with their source context before the
        # bundle was sealed. The date line still applies to shelves and stories.
        for fact in person.pop('facts', []):
            for number, url in fact.pop('citations', {}).items():
                if _citation(url) != number:
                    raise ValueError('Unexpected guest citation')
        for key in ('summary', 'story'):
            person.pop(key, None)
        card = person.get('cardPresentation', {})
        for key in _CARD_PROSE['card']:
            card.pop(key, None)
        for event in person.get('events', []):
            for key in _CARD_PROSE['event']:
                event.pop(key, None)
    readings = [graph, json.loads(files['piece/reader-profile.json'])['guest']['research']]
    whole = set(data.get('whole_feeds', ()))
    if not whole <= {feed['id'] for feed in graph['feeds']}:
        raise ValueError('Unknown whole feed in guest material')
    whole_readings = [feed for feed in graph['feeds'] if feed['id'] in whole]
    graph['feeds'] = [feed for feed in graph['feeds'] if feed['id'] not in whole]
    whole_papers = set(data.get('whole_papers', ()))
    if not whole_papers <= graph['sources'].keys():
        raise ValueError('Unknown whole feed paper in guest material')
    whole_pages = {f'piece/sources/{key}.html' for key in whole_papers}
    whole_readings.extend(graph['sources'].pop(key) for key in sorted(whole_papers))
    for name, raw in files.items():
        if name.startswith('piece/sources/'):
            target = whole_readings if name in whole_pages else readings
            target.append(html.unescape(re.sub('<[^>]*>', ' ', raw.decode().split('<body>')[-1])))
    for rows in readings[1].values():
        if isinstance(rows, list):
            for row in rows:
                if set(row.get('people', [])) - displayed:
                    raise ValueError('Protected person in guest research')
                for number, url in row.pop('citations', {}).items():
                    if _citation(url) != number:
                        raise ValueError('Unexpected guest citation')
    for values, check_year in ((readings, True), (whole_readings, False)):
        for text in _dated_values(values):
            if re.fullmatch(r'media/image-([0-9a-f]{24})\.(?:jpe?g|png|webp|pdf)', text):
                if 'piece/' + text not in files or sha256(files['piece/' + text]).hexdigest()[:24] != text[12:36]:
                    raise ValueError('Guest picture differs from its permitted bytes')
            elif check_year and _later_year(text, data['through']):
                raise ValueError('Later year in guest reading: ' + text[:80])
