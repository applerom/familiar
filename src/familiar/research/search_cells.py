# START_MODULE_CONTRACT: MOD-SEARCH-CELLS
# PURPOSE: Say for a line, a source and a spelling whether it was asked, which zeros no longer stand, and how the host asks a base.
# PRD_REF: docs/PRD.md#SOURCE-SEARCH
# INVARIANTS:
# - a spelling is asked when a query or the row's declared forms hold it as a word, a mask or a beginning the source completes [review: engine lead]
# - a base known to match a part of the surname was asked every spelling that begins with it [review: engine lead]
# - the word, mask and prefix indexes preserve journal order through replacements [review: engine lead]
# - a gap never counts as asked, and an answer nobody kept counts as asked with an unknown outcome [review: engine lead]
# - a zero older than a dated mend of its source, asked in the way that was mended, is neither a zero nor a hole: it is to be asked again [review: engine lead]
# - only a later or wider sound answer under the same spelling settles such a zero [review: engine lead]
# CHANGES_WITH:
# - MOD-SEARCH-MAP (the bases of a line)
# - MOD-JOINT-QUESTIONS (what to ask next)
# - MOD-SEARCH-LEDGER (the row it reads)
# - docs/research-coverage.md
# :END_MODULE_CONTRACT
"""Which spelling was asked where, and which zeros no longer stand."""
import json
import os
import re
from collections import Counter
from fnmatch import fnmatchcase

from familiar.desk.search_volume import domain, name_key
from familiar.instance.gate import file_text, is_file, shared
from familiar.tree.surnames import gender_form

from .coverage_context import script_of
from .search_ledger import row_tokens, tokens
from .search_variants import _expand, norm

AXES = (('given', re.compile(r'given|first.?name|patronym|middle|firstname|name2$|vorname|имя|отчеств', re.IGNORECASE)),
        ('place', re.compile(r'place|parish|village|town|region|district|province|uezd|volost|gubern|locality|residence|hospital|^rid$|^pl$', re.IGNORECASE)),
        ('years', re.compile(r'year|date|^from$|^to$|^bd$', re.IGNORECASE)))
SURNAME = re.compile(r'surname|last.?name|nachname|фамили|olsearch-name', re.IGNORECASE)
FREE = re.compile(r'^(q|q\.text|query|text|terms?|keywords?|s|search)$', re.IGNORECASE)
SOUND = {'found', 'zero-controlled', 'zero-uncontrolled'}


def recipes(instance):
    """Source id → how the host asks it: {recipe, param, ask, mends}. Empty without a host's recipe file."""
    def read():
        path = instance.path('source_recipes')
        try:
            rows = json.loads(file_text(path, 'utf-8-sig')) if is_file(path) else {}
        except (ValueError, OSError):
            return {}
        from .search_ledger import Resolver
        resolver, found = Resolver(instance), {}
        for key, row in rows.items() if isinstance(rows, dict) else ():
            if not isinstance(row, dict):
                continue
            url = str(row.get('url') or '')
            source = row.get('source') or resolver.row_source({'source': key, 'url': url})
            # `also`: ids under which older journal rows carry the same base, so what they asked is not asked again.
            also = {s for s in row.get('also') or [] if isinstance(s, str)}
            for sid in {source, '~' + (domain(url) or name_key(key))[:60], '~' + name_key(key)[:60], *also} - {None}:
                known = found.setdefault(sid, {'mends': []})
                known['prefix'] = known.get('prefix') or bool(row.get('prefix'))
                known['mends'] += [m for m in row.get('mends') or [] if isinstance(m, dict) and m not in known['mends']]
                if row.get('surname_param') and ('recipe' not in known or key == sid):
                    control = (row.get('control') or {}).get('params') or {}
                    known.update(recipe=key, source=source, param=row['surname_param'], ask=row.get('ask'), person=row.get('person'), covers=row.get('covers'), extra=''.join(
                        f" --param '{k}={control[k]}'" for k in row.get('required_params') or [] if k != row['surname_param'] and k in control))
        return found
    return shared(instance, 'source-recipes', read)


def limits(row):
    """What narrowed the question besides the surname: {axis: words}."""
    query, out = row.get('query'), {}
    if not isinstance(query, dict):
        return out
    for key, value in query.items():
        words = frozenset(tokens(' '.join(str(v) for v in (value if isinstance(value, list) else [value]) if v not in (None, ''))
                                 if not isinstance(value, dict) else ''))
        if value in (None, '', [], {}) or SURNAME.search(key):
            continue
        axis = next((name for name, pattern in AXES if pattern.search(key)), None)
        if FREE.match(key) and len(words) > 1:
            axis = 'text'
        if axis:
            out[axis] = out.get(axis, frozenset()) | (words or frozenset({str(value)}))
    return out


def stale(row, at, zero, mends):
    """The mend after which this zero no longer stands, or None."""
    if not zero:
        return None
    query = row.get('query') if isinstance(row.get('query'), dict) else {}
    used = [k for k, v in query.items() if v not in (None, '', [], {})]
    for mend in mends:
        if at and at < str(mend.get('before') or '') and (
                not mend.get('if') or any(re.search(mend['if'], key, re.IGNORECASE) for key in used)):
            return mend
    return None


def asked(data):
    """Every journal search once: its words, what narrowed it, its outcome and whether a mend voided its zero."""
    if 'asked' not in data:
        index_asks(data, list(journal_asks(data)))
    return data['asked']


def journal_asks(data):
    known, catalogue = recipes(data['instance']), data['resolver'].catalog.sources
    from .search_map import readings
    for obs in data['observations']:
        row, sid = obs['row'], obs['source']
        if not sid or readings(obs) or isinstance(row.get('query'), dict) and row['query'].get('mode') == 'frame':
            continue  # a reading of frames is not a question to a name base
        words = set(obs['words'] if 'words' in obs else row_tokens(row))
        coverage = row.get('coverage') if isinstance(row.get('coverage'), dict) else {}
        masks = [w for w in words if '*' in w or '?' in w]
        prefix = (coverage.get('match') == 'prefix' or catalogue.get(sid, {}).get('search_match') == 'prefix'
                  or known.get(sid, {}).get('prefix'))
        at = str(row.get('at') or '')[:10]
        used = {s for f in coverage.get('forms') or [] if isinstance(f, str) and (s := script_of(f))}
        yield {'obs': obs, 'source': sid, 'words': words, 'masks': masks, 'scripts': used,
               'starts': tuple(w for w in words if len(w) >= 5) if prefix else (), 'at': at,
               'kind': obs['kind'], 'stale': stale(row, at, obs['kind'].startswith('zero-'), known.get(sid, {}).get('mends', ()))}


def index_asks(data, rows):
    data['asked'] = rows
    scripts = data['asked_scripts'] = {}
    wins = data['asked_wins'] = {}
    exact, masks, starts = data['asked_index'] = {}, {}, {}
    for ask in rows:
        scripts.setdefault(ask['source'], set()).update(ask['scripts'])
        if ask['kind'] == 'found':
            wins.setdefault(ask['source'], Counter()).update(ask['scripts'])
        for table, keys in ((exact, ask['words']), (masks, ask['masks']), (starts, ask['starts'])):
            for word in keys:
                table.setdefault(word, []).append(ask)


def holds(ask, target):
    """Whether this search asked the spelling."""
    parts = target.split()
    return bool(parts) and all(p in ask['words'] or any(fnmatchcase(p, m) for m in ask['masks'])
                               or bool(ask['starts']) and p.startswith(ask['starts']) for p in parts)


def asking(data, targets):
    """The identities of every search that asked one of these spellings."""
    asked(data)
    exact, masks, starts = data['asked_index']
    found = set()
    for target in targets:
        if not (parts := target.split()):
            continue
        first = parts[0]
        near = [*exact.get(first, ()), *(a for mask, asks in masks.items()
                                          if (mask[0] == first[0] or mask[0] in '*?[') and fnmatchcase(first, mask) for a in asks),
                *(a for n in range(5, len(first) + 1) for a in starts.get(first[:n], ()))]
        found.update(id(a) for a in near if len(parts) == 1 or holds(a, target))
    return found


def line_forms(data, line):
    """Spellings of the line's own surname, the family's form first: never the married name of someone on the chain."""
    memo = data.setdefault('line_forms', {})
    key = (line.surname, line.chain[0])
    if key in memo:
        return memo[key]
    from .coverage import surname_keys
    language, words = data['language'], []

    def own(text):
        return bool(surname_keys(text, language) & line.forms)
    for clan in data['surname_forms']:
        if own(clan['form']) or any(own(v) for v in clan.get('variants', [])):
            words += [clan['form'], *clan.get('variants', [])]
    for pid in line.chain:
        for name in data['tree'].graph['people'][pid].get('names') or []:
            if isinstance(name.get('surname'), str) and own(name['surname']):
                words += [p for p in (part.strip() for part in re.split(r'[(),/]', name['surname'])) if p]
    if not words and line.surname:
        words = [p for p in (part.strip() for part in re.split(r'[(),/]', line.surname)) if p]
    if line.surname and len(words) == 1 or not any(gender_form(w, 'm', language) == w for w in words):
        words = [gender_form(w, 'm', language) for w in words[:1]] + words
    for word in list(dict.fromkeys(words)):
        words += _expand(data['instance'], word, 'surname')
    seen, forms = set(), []
    for word in words:
        # A mask or an uncertain reading is not a spelling a base can be asked for.
        if word and not re.search(r'[\[\](){}?*…]', word) and (folded := norm(word)) not in seen:
            seen.add(folded)
            forms.append(word[0].upper() + word[1:])
    head = forms[:1]
    memo[key] = head + sorted(forms[1:], key=lambda f: (bool(re.search(r"ъ$|['’]", f)), gender_form(f, 'm', language) != f))
    return memo[key]


def fitting_forms(data, sid, forms):
    """The spellings in a script the source is searched in: declared by the catalogue, else seen in our own questions."""
    asked(data)
    scripts = data['resolver'].catalog.sources.get(sid, {}).get('search_scripts') or data['asked_scripts'].get(sid)
    fit = [f for f in forms if not scripts or script_of(f) in scripts] or forms
    if wins := data['asked_wins'].get(sid):  # the base's own writing first: the one that has brought answers
        best = max(sorted(wins), key=wins.get)
        fit = sorted(fit, key=lambda f: script_of(f) != best)
    return fit


def covers(sound, old):
    """A sound answer settles an old zero when it asked no narrower a question."""
    before = narrowed(old)
    return all(axis in before and words <= before[axis] for axis, words in narrowed(sound).items())


def narrowed(ask):
    if 'limits' not in ask:
        ask['limits'] = limits(ask['obs']['row'])
    return ask['limits']


def limit_words(ask):
    row = ask['obs']['row'].get('query')
    values = [str(v) for k, v in row.items() if v not in (None, '', [], {}) and not SURNAME.search(k)
              and any(p.search(k) for _, p in AXES)] if isinstance(row, dict) else []
    return ', '.join(values)[:80]


def form_states(rows, forms):
    """Spelling → {state, only, again}: found, zero, asked (answer not kept), gap, or None when never asked."""
    out = {}
    for form in forms:
        mine = [a for a in rows if holds(a, norm(form))]
        sound = [a for a in mine if a['kind'] in SOUND and not a['stale']]
        void = [a for a in mine if a['stale'] and not any(covers(s, a) for s in sound)]
        kinds = {a['kind'] for a in sound}
        state = ('found' if 'found' in kinds else 'zero' if kinds else 'again' if void else
                 'asked' if any(a['kind'] == 'unrecorded' for a in mine) else
                 'dubious' if any(a['kind'] == 'query-dubious' for a in mine) else 'gap' if mine else None)
        wide = [a for a in sound if not narrowed(a).keys() & {'given', 'place', 'text'}]
        out[form] = {'state': state, 'only': limit_words(sound[0]) if sound and not wide else '',
                     'again': [{'form': form, 'with': limit_words(a), 'at': a['at'], 'why': a['stale'].get('why', ''),
                                'before': a['stale'].get('before'), 'search': a['obs']['row'].get('id')} for a in void]}
    return out


def again(data):
    """Every zero of the family a mend has voided, once per question, whatever the line."""
    out = {}
    asks = asked(data)
    for a in (a for a in asks if a['stale']):
        named = [w for w in a['words'] if any(w in v for k, v in surname_words(a['obs']['row']).items())]
        key = (a['source'], tuple(sorted(named)), limit_words(a))
        settled = any(s['source'] == a['source'] and s['kind'] in SOUND and not s['stale'] and covers(s, a)
                      and all(holds(s, w) for w in named) for s in asks) if named else False
        if not settled and key not in out:
            out[key] = {'source': a['source'], 'forms': shown_forms(a['obs']['row']), 'with': key[2], 'at': a['at'],
                        'before': a['stale'].get('before'), 'why': a['stale'].get('why', ''), 'search': a['obs']['row'].get('id')}
    return sorted(out.values(), key=lambda c: (c['source'], c['forms'], c['with']))


def surname_words(row):
    query = row.get('query') if isinstance(row.get('query'), dict) else {}
    found = {k: set(tokens(' '.join(map(str, v)) if isinstance(v, list) else str(v))) for k, v in query.items()
             if v and SURNAME.search(k)}
    return found or {k: set(tokens(str(v))) for k, v in query.items() if v and FREE.match(k)}


def shown_forms(row):
    query = row.get('query') if isinstance(row.get('query'), dict) else {}
    values = [v for k, v in query.items() if v and SURNAME.search(k)] or [v for k, v in query.items() if v and FREE.match(k)]
    return ', '.join(', '.join(map(str, v)) if isinstance(v, list) else str(v) for v in values)[:90]


COMMAND = '{recipe}: {param}={form}{extra}'


def command(instance, how, forms, params=()):
    """The host's command for these spellings; params are the further fields of a question about a person."""
    template = how.get('ask') or os.environ.get('FAMILIAR_ASK') or COMMAND
    form = forms[0].replace("'", '’')
    flag = (how.get('person') or {}).get('flag') or " --param '{key}={value}'"
    more = ''.join(flag.replace('{key}', key).replace('{value}', value.replace("'", '’')) for key, value in params)
    values = {'root': instance.root.as_posix(), 'family': instance.root.name, 'recipe': how['recipe'], 'param': how['param'],
              'form': form, 'forms': ','.join(f.replace("'", '’') for f in forms[:6]),
              'slug': re.sub(r'[^\w]+', '-', ' '.join([form, *(v for _, v in params)]).casefold()).strip('-'), 'extra': how.get('extra', '') + more}
    return re.sub(r'\{(\w+)\}', lambda m: values.get(m[1], m[0]), template)
