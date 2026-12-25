# START_MODULE_CONTRACT: MOD-FEED-BUILDER
# PURPOSE: Materialize authored feed catalogs without executing family programs or writing family inputs.
# PRD_REF: docs/PRD.md#PIPELINE
# INVARIANTS:
# - placed play resolves the same game catalogue as the default chapter layout [test: tests/gate/test_data_guarantees.py::test_play_in_flow]
# - feed references resolve from working people rather than a delivered graph [review: engine lead]
# - unresolved people and documents stop output [test: tests/gate/test_data_guarantees.py::test_f1_shown_reference_resolves]
# - an index reading keeps its record reference for the reader's privacy projection [review: engine lead]
# - document subjects reach reader export as canonical people rather than feed symbols [test: tests/journeys/test_installed_engine.py::test_installed_engine]
# - photo pairs bind canonical subjects and a real original before materialization [review: engine lead]
# - the feed poster keeps its own drawing and disclosure through materialization [review: engine lead]
# - a cover chosen from the picture catalogue retains its record for reachability advice [review: engine lead]
# CHANGES_WITH:
# - docs/PRD.md#FORMS
# - MOD-INSTANCE-MODEL (the same registered asset path as the trust gate)
# - MOD-NARRATIVE-DISCLOSURE (subject-linked alternatives and nested passages)
# - MOD-INSTANCE-RESEARCH-FORMS (same file containers as the gate)
# :END_MODULE_CONTRACT
import copy
import re
import json
from contextvars import ContextVar
from pathlib import Path

from . import translations
from .flow import frame, placed_play, timeline
from .media import DERIVED_PAPER, size_fields

context = ContextVar('feed_instance')

def _feed_tr():
    return translations

def read(p, default=None):
    from familiar.instance.research_forms import require_container
    from familiar.instance.subjects import normalized
    return require_container(p, normalized(json.loads(p.read_text(encoding='utf-8')))) if p.exists() else default


def row(s):
    return {context.get().source_language: s.strip()} if isinstance(s, str) else dict(s)


def asset_exists(asset):
    return context.get().media_file(asset) is not None


def osm(lat, lon, z=17):
    return f'https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map={z}/{lat}/{lon}'


_LOCAL_LOCATOR = re.compile(
    r'(?:\b(?:archive|file):|\b[A-Za-z]:[\\/]|(?<!\w)\\\\|(?<!\w)\.{0,2}[\\/](?=\S)'
    r'|\b(?:captures|media|originals|inputs)[\\/]|\b[^\s/\\]+\.(?:jpe?g|png|webp|tiff?|pdf|djvu)\b)',
    re.IGNORECASE,
)


def reader_locator(value):
    """Keep archival references and descriptions, without machine filenames."""
    if isinstance(value, dict):
        return reader_locator(value.get(context.get().source_language))
    if not isinstance(value, str):
        return ''
    return '; '.join(part.strip() for part in value.split(';')
                     if part.strip() and not _LOCAL_LOCATOR.search(part))


class _Feed:
    def __init__(self, folder):
        self.dir = Path(folder)
        self.meta = read(self.dir / 'feed.json')
        if self.meta is None:
            raise SystemExit(f'{self.dir}: no feed.json')
        if not isinstance(self.meta.get('profile', {}), dict):
            self.meta['profile'] = {}
        self.chapters = read(self.dir / 'chapters.json', [])
        self.pictures = read(self.dir / 'pictures.json', {})
        self.keepsakes = read(self.dir / 'keepsakes.json', {})
        self.documents = read(self.dir / 'documents.json', {})
        from familiar.instance.paper_withdrawals import Withdrawals
        self.withdrawals = Withdrawals(context.get())
        self.tr = read(self.dir / 'translations.json', {})
        self.links = read(self.dir / 'links.json', {})
        self.names = read(self.dir / 'names.json', {})
        self.play = read(self.dir / 'play.json', {})
        self.holes = []
        self.notes = []
        from familiar.checks.engine import _known_people
        self.people = _known_people(context.get())
        self.tree = set(self.people)

    def hole(self, where, what, check=None):
        from familiar.check_policy import decision
        target = self.holes if decision(check) == 'block' else self.notes
        target.append(f'{where}: {what}')

    # references -----------------------------------------------------------------------------------------------
    def person(self, sym, where):
        pid = self.meta.get('persons', {}).get(sym, sym)  # a symbol from feed.json "persons", or a tree id as is
        if sym not in self.meta.get('persons', {}) and sym not in self.tree:
            self.hole(where, f'person "{sym}" is not in feed.json persons', 'feed.person-reference')
        elif pid not in self.tree:
            self.hole(where, f'person {sym} = {pid} is not in the tree (public/graph.json)', 'feed.person-reference')
        return self.people[pid]['id'] if pid in self.people else pid

    def picture(self, key, where):
        """A picture key, or a list of candidate keys (the first that exists wins)."""
        keys = key if isinstance(key, list) else [key]
        for k in keys:
            p = self.pictures.get(k)
            if p and p.get('kind') == 'photo-restoration':
                from familiar.instance.subjects import photo_pair
                p = copy.deepcopy(p)
                photo_pair(context.get(), p)
            if p and asset_exists(p['asset']):
                p = copy.deepcopy(p)
                p.pop('card', None)
                if p.get('ours'): p['ours'].pop('card', None)
                def subjects(image):
                    image.update(size_fields(context.get(), image.get('asset')))
                    for version in image.get('versions', []):
                        version.update(size_fields(context.get(), version.get('asset')))
                    if 'subjects' in image:
                        image['subjects'] = [self.person(pid, where) for pid in image['subjects']]
                    for child in ('ours', 'orig'):
                        if isinstance(image.get(child), dict):
                            subjects(image[child])
                subjects(p)
                from familiar.instance.subjects import photo_pair
                photo_pair(context.get(), p)
                return p
        for k in keys:
            if k not in self.pictures:
                self.hole(where, f'picture "{k}" is not in pictures.json', 'feed.local-asset')
            else:
                self.hole(where, f'picture "{k}": file {self.pictures[k]["asset"]} is missing', 'feed.local-asset')
        return None

    def keepsake(self, item, chapter):
        source = item.get('orig', {})
        if not (isinstance(item.get('owners'), list)
                and all(item.get(k) for k in ('asset', 'caption', 'description', 'disclosure'))
                and all(source.get(k) for k in ('asset', 'credit', 'license'))):
            raise ValueError(f'{chapter}: a keepsake needs an owner list, picture, reading, disclosure and credited source')
        return {
            'kind': 'keepsake', 'asset': item['asset'], 'caption': row(item['caption']),
            'description': row(item['description']), 'disclosure': row(item['disclosure']),
            'owners': [self.person(pid, chapter) for pid in item['owners']],
            'family_only': item.get('family_only', False),
            'orig': {k: source[k] for k in ('asset', 'credit', 'license', 'record') if k in source},
            **size_fields(context.get(), item['asset']),
        }

    def record(self, spec, where):
        d = self.documents.get(spec['doc'])
        if d and d.get('kind') == 'index':  # an index entry without an image (DOC-6): the reading only, marked "image not seen"
            if not (d.get('read') or '').strip():
                self.hole(where, f'index document "{spec["doc"]}" has no reading', 'feed.source-reading')
                return None
            r = {'kind': 'index', 'read': d['read'], 'title': row(spec['title'])}
            if spec.get('kids') is True:
                r['kids'] = True
            if d.get('source'):
                r['source'] = d['source']
            if d.get('record'):
                r['record'] = d['record']
            if locator := reader_locator(d.get('where')):
                r['where'] = locator
            return r
        if not d or not d.get('snippets'):
            self.hole(where, f'document "{spec["doc"]}" has no crops in documents.json', 'feed.source-selection')
            return None
        sn = d['snippets']
        pick = spec.get('pick')
        base = spec.get('index_base', d.get('index_base', 1))
        if type(base) is not int or base not in (0, 1) or (pick is not None and (
                not isinstance(pick, list) or not pick or any(type(n) is not int for n in pick))):
            self.hole(where, f'document "{spec["doc"]}": invalid crop selection/index_base', 'feed.source-selection')
            return None
        pick = [n + 1 - base for n in pick] if pick is not None else list(range(1, len(sn) + 1))
        if any(n < 1 or n > len(sn) for n in pick):
            self.hole(where, f'document "{spec["doc"]}": crop numbers {pick} outside 1..{len(sn)}', 'feed.source-selection')
            return None
        s = [sn[n - 1] for n in pick]
        erased = (self.withdrawals.linked(d.get('record')) or {}).get('erased')
        for x in s:
            if x.get('asset') and not erased and not asset_exists(x['asset']):
                self.hole(where, f'crop file {x["asset"]} is missing', 'feed.source-selection')
        if d.get('full') and not erased and not asset_exists(d['full']):
            self.hole(where, f'full page {d["full"]} is missing', 'feed.local-asset')
        s = [{**x, **size_fields(context.get(), x.get('asset'))} for x in s]
        r = {'asset': s[0]['asset'], 'read': s[0]['read'], **{k: s[0][k] for k in ('width', 'height') if k in s[0]}}
        if 'field' in s[0]:
            r['field'] = s[0]['field']
        if len(s) > 1:
            r['parts'] = s[1:]
        r['title'] = row(spec['title'])
        if spec.get('kids') is True:
            r['kids'] = True
        if d.get('kind') in {DERIVED_PAPER, 'studio-cut', 'document-scan', 'family-photograph', 'period-picture'}:
            r['kind'] = d['kind']
        # The final packet scan also covers wording from unselected catalogue crops.
        r['_paper'] = {k: d[k] for k in ('caption', 'reading', 'snippets') if k in d}
        for k in ('full', 'source', 'record', 'fictional', 'subjects', 'excerpt'):
            if d.get(k):
                r[k] = d[k]
        if locator := reader_locator(d.get('where')):
            r['where'] = locator
        if 'subjects' in r:
            r['subjects'] = [self.person(pid, where) for pid in r['subjects']]
        return r

    def records(self, specs, where):
        result = []
        for spec in specs:
            if record := self.record(spec, where):
                if spec.get('moreOnly') is True:
                    record['moreOnly'] = True
                result.append(record)
        return result

    def link(self, key, where):
        """A link from the feed's catalog links.json: label (four languages, like a picture caption), url, kind."""
        if isinstance(key, dict):
            source = key
        elif key in self.links:
            source = self.links[key]
        else:
            return None
        result = copy.deepcopy(source)
        result.pop('people', None)
        return self.attributed(source, result, where)

    def node(self, n, where):
        """A node of a chapter's small tree: a person (symbol or tree id) and/or a name without a card, with a year."""
        o = {}
        if n.get('id'):
            o['id'] = self.person(n['id'], where)
        for k in ('name', 'year'):
            if k in n:
                o[k] = row(n[k]) if isinstance(n[k], dict) else n[k]
        return o

    def gen_label(self, v):
        """`who` / `where` of the generation strip: a source-language string localized by the profile table, or a ready row."""
        return dict(v) if isinstance(v, dict) else row(self.localize(v)) if v else v

    def gen_name(self, ids, where):
        """A generation the plan names only by its tree people is called by their first names, oldest card first."""
        name = generation_name(self.people, self.meta.get('persons', {}), ids)
        if not name:
            self.hole(f'gens[{where}]', 'a generation needs name= or people= whose tree cards carry a first name')
        return row(name)

    def localize(self, s):
        """Names in the generation strip: Source forms get configured target forms from the profile."""
        table = self.meta.get('profile', {}).get('localize', {})
        out = {context.get().source_language: s}
        for lang in tuple(x for x in context.get().languages if x != context.get().source_language):
            v = s
            for k in sorted(table, key=len, reverse=True):
                v = v.replace(k, table[k][lang])
            out[lang] = v
        return out if any(out[lang] != s for lang in tuple(x for x in context.get().languages if x != context.get().source_language)) else s

    # chapters ---------------------------------------------------------------------------------------------------
    def attributed(self, source, output, where, *, block=False):
        if 'people' in source:
            output['people' if block else '_people'] = [self.person(p, where) for p in source['people']]
        return output

    def prose(self, source, output, fields, where):
        for field, blocks in source.get('prose', {}).items():
            if field not in fields:
                raise ValueError('unsupported subject-linked prose field: ' + field)
            target = output.setdefault('_prose', {})
            target[field] = []
            for block in blocks:
                built = self.attributed(block, {'text': row(block['text'])}, where, block=True)
                if 'sources' in block:
                    built['sources'] = block['sources']
                if 'people' not in built:
                    raise ValueError('prose block needs explicit people')
                if 'otherwise' in block:
                    alternative = block['otherwise']
                    if 'people' not in alternative:
                        raise ValueError('otherwise passage needs explicit people')
                    built['otherwise'] = self.attributed(alternative, {'text': row(alternative['text'])}, where, block=True)
                    if 'sources' in alternative:
                        built['otherwise']['sources'] = alternative['sources']
                target[field].append(built)
            # A language no passage carries is left to the translation table, not filled with blank paragraphs.
            output[field] = {lang: '\n\n'.join(b['text'].get(lang, '') for b in target[field])
                             for lang in context.get().languages if any(lang in b['text'] for b in target[field])}

    def chapter(self, c):
        i = c['id']
        year = c.get('year', '')
        # A year in words ("before 1914") is a translation unit; a bare number stays as written.
        year = row(year) if isinstance(year, str) and re.search(r'[^\W\d_]', year) else year
        o = {'id': i, 'year': year, 'title': row(c.get('title', '')), 'text': row(c.get('text', ''))}
        if 'sources' in c:
            o['sources'] = c['sources']
        if 'hardships' in c:
            o['hardships'] = copy.deepcopy(c['hardships'])
        if c.get('text_kids'):
            o['text_kids'] = row(c['text_kids'])
        if c.get('kind'):
            o['kind'] = c['kind']
        if c.get('more'):
            o['more'] = row(c['more'])
        if c.get('variants'):
            o['variants'] = [self.attributed(v, {**{k: row(v[k]) for k in ('title', 'text', 'more') if v.get(k)},
                              **({'version': v['version']} if 'version' in v else {})}, i) for v in c['variants']]
        if c.get('places'):
            o['places'] = [self.attributed(p, {'name': row(p['name']), **({'note': row(p['note'])} if p.get('note') else {}),
                            **({'url': osm(*p['map'])} if p.get('map') else {'url': p['url']} if p.get('url') else {})}, i) for p in c['places']]
        if c.get('picture'):
            p = self.picture(c['picture'], i)
            if p:
                o['picture'] = p
        if c.get('people'):
            o['people'] = [self.person(s, i) for s in c['people']]
        if c.get('facts'):
            o['facts'] = [{'text': row(f)} if isinstance(f, str) else self.attributed(f, {
                'text': row(f['text']), **{k: f[k] for k in ('record', 'status', 'accepted', 'basis', 'sources', 'decision', 'weight') if k in f}}, i) for f in c['facts']]
        if c.get('figures'):
            o['figures'] = [p for p in (self.picture(k, i) for k in c['figures']) if p]
        if items := self.keepsakes.get(i):
            o['keepsakes'] = [self.keepsake(item, i) for item in items]
        if c.get('clan'):
            cl = c['clan']
            o['clan'] = {'parents': [self.person(s, i) for s in cl['parents']],
                         'families': [{'head': self.person(f['head'], i), **({'spouse': self.person(f['spouse'], i)} if f.get('spouse') else {}),
                                       'kids': [self.person(k, i) for k in f.get('kids', [])]} for f in cl['families']]}
        if c.get('part'):
            parts = self.meta.get('parts', [])
            if 1 <= c['part'] <= len(parts):
                o['part'] = dict(parts[c['part'] - 1])
        if any(r.get('kids') is True for r in c.get('records', [])):
            o['kidsSelection'] = True
        recs = self.records(c.get('records', []), i)
        if recs:
            o['records'] = recs
        if 'kidsRecords' in c:
            o['kidsRecords'] = c['kidsRecords']
        if c.get('flow'):
            nr, nf = len(recs), len(o.get('figures', []))
            o['flow'] = []
            for index, f in enumerate(c['flow']):
                where = f'{i}.flow[{index}]'
                beat = {k: f[k] for k in ('after', 'figure', 'record') if k in f}
                if 'placeholder' in f:
                    draft = frame(f['placeholder'])
                    if draft is None:
                        self.hole(where, 'placeholder needs kind period-picture, drawing or family-photograph, '
                                        'a positive [width, height] ratio and one line of text')
                    beat['placeholder'] = draft or {}
                if isinstance(key := f.get('timeline'), str):
                    stops = self.play.get('timelines', {}).get(key)
                    if line := timeline(stops, lambda key: self.picture(key, where), row):
                        beat['timeline'] = line
                        beat.pop('placeholder', None)
                if 'do' in f:
                    if activity := placed_play(f['do'], o, self.play, lambda key: self.picture(key, where)):
                        beat['do'] = activity
                    else:
                        self.hole(where, 'do needs a complete play.json entry for its kind and key')
                if 'placeholder' in beat or ('figure' not in beat or beat['figure'] < nf) and (
                        'record' not in beat or beat['record'] < nr):
                    o['flow'].append(beat)
        if c.get('extras'):
            xs = []
            for x in c['extras']:
                e = {'title': row(x['title']), 'text': row(x['text'])}
                if x.get('more'):
                    e['more'] = row(x['more'])
                if x.get('picture'):
                    p = self.picture(x['picture'], i)
                    if p:
                        e['picture'] = p
                if x.get('records'):
                    xr = self.records(x['records'], i)
                    if xr:
                        e['records'] = xr
                if x.get('kids'):
                    e['kids'] = row(x['kids'])
                xs.append(self.attributed(x, e, i))
            o['extras'] = xs
        if c.get('links'):
            o['links'] = [x for k in c['links'] if (x := self.link(k, i))]
        if c.get('tree'):
            t = c['tree']
            o['tree'] = {'parents': [self.node(n, i) for n in t.get('parents', [])], 'children': [self.node(n, i) for n in t.get('children', [])]}
            if t.get('highlight'):
                o['tree']['highlight'] = [self.person(s, i) for s in t['highlight']]
        if c.get('ask'):
            o['ask'] = row(c['ask'])
        if c.get('kids'):
            o['kids'] = self.attributed(c['kids'], {**({'title': row(c['kids']['title'])} if c['kids'].get('title') else {}), 'text': row(c['kids']['text'])}, i)
            if 'sources' in c['kids']:
                o['kids']['sources'] = c['kids']['sources']
        if c.get('gen'):
            g = c['gen']
            o['gen'] = {'at': g['at'], **{k: self.gen_label(g[k]) for k in ('who', 'where') if k in g}}
        self.prose(c, o, {'title', 'text', 'more', 'ask', 'text_kids'}, i)
        return o

    def _build(self):
        m = self.meta
        profile = m.get('profile', {})
        if not isinstance(profile, dict):
            profile = {}
        ft = _feed_tr()
        catalog = ft.catalog_units(self.pictures, self.play)
        catalog_stale = ft.apply(catalog, self.tr)
        chapters = [self.chapter(c) for c in self.chapters]
        gens = []
        for n, g in enumerate(m.get('gens', [])):
            o = {'name': row(g['name']) if g.get('name') else self.gen_name(g.get('ids', []), n), 'years': g['years']}
            if g.get('kids'):
                o['kids'] = row(g['kids'])
            if g.get('ids'):
                o['ids'] = [self.person(s, 'gens') for s in g['ids']]
            gens.append(o)
        cover_picture = self.pictures.get(m.get('cover'), {})
        cover = cover_picture.get('asset') or m.get('cover')
        if cover and not asset_exists(cover):
            self.hole('feed', f'cover {m.get("cover")} is missing', 'feed.local-asset')
        cover = cover or ''
        feed = {'id': m['id'], 'title': row(m.get('title', '')), 'lead': row(m.get('lead', '')), 'cover': cover, 'period': m.get('period', ''), 'line': m.get('line', ''),
                'people': [self.person(s, 'feed') for s in m.get('people', [])], 'gens': gens, 'chapters': chapters}
        if cover and (record := cover_picture.get('record')):
            feed['_cover_record'] = record
        if 'poster' in m:
            poster = copy.deepcopy(m['poster'])
            if (not isinstance(poster, dict) or poster.get('kind') != 'ours-drawing'
                    or poster.get('reconstruction') is not True or not poster.get('disclosure')
                    or poster.get('ours') or poster.get('orig') or not asset_exists(poster.get('asset'))):
                raise ValueError(f'{self.dir.name}: poster needs a registered drawing and its disclosure')
            poster['subjects'] = [self.person(pid, 'poster') for pid in poster.get('subjects', [])]
            feed['poster'] = poster
        if sign := m.get('sign'):
            from familiar.reader.assets import bind_image_origin

            if not isinstance(sign, dict) or not asset_exists(sign.get('asset')) or 'poster' not in feed:
                raise ValueError(f'{self.dir.name}: a sign needs a local image and a clan poster')
            head = self.person(sign['at'], 'sign')
            if head not in self.tree:
                raise ValueError(f'{self.dir.name}: the sign needs a person already in the tree')
            feed['sign_at'] = head
            variants = [self.picture(key, 'sign') for key, picture in self.pictures.items() if picture.get('asset') == sign['asset']]
            image = next(iter(variants), {'asset': sign['asset']})
            image['subjects'] = sorted({pid for variant in variants for pid in variant.get('subjects', [])}
                                       | {self.person(pid, 'sign') for pid in sign.get('subjects', [])})
            image['_image_records'] = [variant['record'] for variant in variants if variant.get('record')]
            if sign.get('record'):
                image['_image_records'].append(sign['record'])
            if sign.get('family_only') or any(variant.get('family_only') for variant in variants):
                image['family_only'] = True
            bind_image_origin(context.get(), image)
            if arms := sign.get('keepsake'):
                matches = [item for chapter in chapters for item in chapter.get('keepsakes', [])
                           if item['asset'] == arms]
                if len(matches) != 1:
                    raise ValueError(f'{self.dir.name}: the sign must name one arms keepsake in its chapters')
                matches[0]['sign'] = image
            else:
                feed['poster']['sign'] = image
        self.prose(m, feed, {'title', 'lead', 'period', 'line'}, 'feed')
        if not gens:
            del feed['gens']
        if self.names:
            feed['names'] = self.name_table()
        self.units = units(feed)
        self.stale = ft.apply(self.units, self.tr) | catalog_stale
        self.units.extend(catalog)
        self.ft = ft
        return feed

    def name_table(self):
        """names.json: person (symbol or tree id) -> how to sign the person in the reader's language, for the chapter's small
        tree and the clan diagram (LANG-2: the tree keeps the original spelling, the feed signs in the reader's language).
        Each entry uses the configured languages (missing languages fall back to the source) and an optional `short` with the same languages."""
        out = {}
        registry = None
        for sym, v in self.names.items():
            if sym.startswith('_'):
                continue
            pid = self.person(sym, 'names')
            out[pid] = {lang: v.get(lang) or v.get(context.get().source_language) for lang in context.get().languages}
            for lang, spec in v.get('_surname_forms', {}).items():
                if lang in out[pid]:
                    if registry is None:
                        from familiar.rules.cascade import Registry
                        from familiar.rules.roles import method_root
                        registry = Registry(method_root() / 'rules', context.get())
                    surname = spec['surname']
                    rendered = registry.surname_form(surname, spec['gender'], spec['paradigm'],
                                                     spec.get('case', 'nom'), f'language:{lang}')
                    out[pid][lang] = out[pid][lang].removesuffix(surname) + rendered if out[pid][lang].endswith(surname) else out[pid][lang]
            if v.get('short'):  # the label of the chapter's small tree, where the story goes by the first name
                out[pid]['short'] = {lang: v['short'].get(lang) or v['short'].get(context.get().source_language) for lang in context.get().languages}
        return out

def generation_name(people, aliases, ids):
    given = []
    for sym in ids:
        person = people.get(aliases.get(sym, sym), {})
        given.append((person.get('name') or '').split(' ')[0]
                     or next((n['given'] for n in person.get('names', []) if n and n.get('given')), ''))
    return ' · '.join(filter(None, given))


def units(feed):
    """Translation units "<chapter>:<path>" (the same keys as the old builders' units())."""
    out = []

    def g(key, r):
        if isinstance(r, dict) and r.get(context.get().source_language):
            out.append((key, r))
    g('feed:title', feed['title'])
    g('feed:lead', feed['lead'])
    for n, gen in enumerate(feed.get('gens', [])):
        g(f'feed:gens.{n}.name', gen['name'])
        g(f'feed:gens.{n}.kids', gen.get('kids'))
    for c in feed['chapters']:
        i = c['id']
        for k in ('who', 'where'):
            g(f'{i}:gen.{k}', (c.get('gen') or {}).get(k))
        for k in ('title', 'text', 'more', 'text_kids', 'year'):  # text_kids: the chapter's separate text for children
            g(f'{i}:{k}', c.get(k))
        for k in ('title', 'text'):
            g(f'{i}:kids.{k}', (c.get('kids') or {}).get(k))
        g(f'{i}:ask', c.get('ask'))
        for n, r in enumerate(c.get('records', [])):
            g(f'{i}:records.{n}', r.get('title'))
        for n, x in enumerate(c.get('facts', [])):
            g(f'{i}:facts.{n}', x.get('text'))
        for n, v in enumerate(c.get('variants', [])):
            for k in ('title', 'text', 'more'):
                g(f'{i}:variants.{n}.{k}', v.get(k))
        for n, x in enumerate(c.get('extras', [])):
            for k in ('title', 'text', 'more', 'kids'):
                g(f'{i}:extras.{n}.{k}', x.get(k))
            for m, r in enumerate(x.get('records', [])):
                g(f'{i}:extras.{n}.records.{m}', r.get('title'))
        for n, p in enumerate(c.get('places', [])):
            for k in ('name', 'note'):
                g(f'{i}:places.{n}.{k}', p.get(k))
    return out

