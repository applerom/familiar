# START_MODULE_CONTRACT: MOD-DESK-BUILD
# PURPOSE: Wrap a checked personal reader in a static narrator desk without copying family inputs.
# PRD_REF: docs/PRD.md#FAMILY-DESK
# INVARIANTS:
# - only the checked reader delivery and explicitly projected desk pages leave the instance [review: engine lead]
# - changing the decision or any selected input invalidates the in-memory desk before storage or upload [review: engine lead]
# - shell or desk wording updates consume the existing private reader without exporting family data again [review: engine lead]
# - local page reuse checks the reader seal, research inputs, selected pages, listings, time and film bytes [review: engine lead]
# - desk assembly depends on host authorization and family inputs, never a publication target [review: engine lead]
# - shared hosted projection omits correspondence pages, navigation and receipts [review: engine lead]
# - only the bound person's photo choice index reaches a shared desk with a declared binding [review: engine lead]
# - both signed-in desk modes preserve described frames from the local display [review: engine lead]
# - both hosted login modes withhold home-only pictures and their renditions before staging [test: tests/gate/test_desk_guarantees.py::test_family_asks_carry_over_and_private_memory]
# - a feed film and its credits belong to the family desk and stay out of public demos [test: tests/gate/test_desk_guarantees.py::test_family_asks_carry_over_and_private_memory]
# - the desk verifies the approved MP4 digest and offers sharing only when both the frames and music can travel outside [test: tests/gate/test_desk_guarantees.py::test_family_asks_carry_over_and_private_memory]
# - personal staging also removes correspondence receipts from the common feedback file [review: engine lead]
# - every delivery divides its own final graph, after the projection that decides what its readers see [test: tests/gate/test_reader_parts.py::test_parts_hold_the_delivered_graph_and_nothing_else]
# - local serving pins verified bytes and permits a lone link change time drift only after rehashing against the seal [review: engine lead]
# - reader receipts use only explicit status and reply fields bound to the assembled mark bytes [review: engine lead]
# - one static lower row of at most four places, none of them empty, is the same on every desk HTML; a fifth place stops the build [review: engine lead]
# - every quieter place, the private notice and the engine version are static in one list the page top opens [review: browser walk]
# - reader and supplemental pages use one packaged page-top component with reserved control slots [review: browser walk]
# - fictional demo exports use portable links and omit server-backed editing controls [review: engine lead]
# - every demo uses the public reader projection; only the marked fictional teaching copy may precede independent reading [test: scripts/check_demo_visibility.py::check_public_desk]
# - the desk line front uses checked reader names and watches the research inputs from which its counts are derived [review: browser walk]
# - the search map is the host's page: the shared hosted projection omits it with its link [review: engine lead]
# CHANGES_WITH:
# - MOD-READER-SERVER (packaged shell manifest)
# - src/familiar/reader/parts.py (the graph divided for the page)
# - MOD-FAMILY-WRITER (checked reader consumption and desk output)
# - MOD-RESEARCH-COVERAGE (line front)
# - MOD-DESK-SEARCH-MAP (host page)
# :END_MODULE_CONTRACT
import html
import json
import os
import re
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, replace
from importlib.resources import files as package_files
from pathlib import Path
from threading import RLock

from familiar import __version__
from familiar.instance.gate import boundary, fixed_inputs
from familiar.reader.export import encode  # compact: the site's data files are read by machines
from familiar.reader.parts import FOLDER, START, with_parts

from .attachments import ATTACH_LIMITS
from .model import bundled_words, decision, listing, relative, settings, sha, source, words


PAPERS = {'archive-record', 'home-paper', 'record', 'document', 'document-scan'}


def icon(path):
    return ('<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true" fill="none" stroke="currentColor" '
            'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + path + '</svg>')


ICONS = {
    'tree_short': icon('<circle cx="12" cy="5" r="2.5"/><circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="19" r="2.5"/>'
                       '<path d="M12 7.5V12M12 12 6.8 16.6M12 12l5.2 4.6"/>'),
    'nav_asks': icon('<path d="M4 5h16v11H11l-5 4v-4H4z"/><path d="M8.5 9h7M8.5 12h4.5"/>'),
    'nav_stories': icon('<path d="M3 5.5A2.5 2.5 0 0 1 5.5 3H11v16H5.5A2.5 2.5 0 0 0 3 21z"/>'
                        '<path d="M21 5.5A2.5 2.5 0 0 0 18.5 3H13v16h5.5A2.5 2.5 0 0 1 21 21z"/>'),
    'nav_papers': icon('<path d="M6 3h8l5 5v13H6z"/><path d="M14 3v5h5M9 13h7M9 17h5"/>'),
}


def hosted_files(files, *, personal, shared_person=None, feedback_ids=(), photos=None, allow_draft_frames=False,
                 home_omissions=()):
    from familiar.feeds.flow import require_finished

    from .feed_strip import PAGE as STRIP_PAGE
    from familiar.reader.card_reading import OWNER_NOTES

    from familiar.instance.gallery import external_faces
    from familiar.instance.restorations import restorations
    hidden_urls = {('/' + name).encode() for name in home_omissions}
    files = {name: raw for name, raw in files.items() if not name.startswith(FOLDER)}  # divided again below
    graph = json.loads(files['graph.json']) if 'graph.json' in files else {}
    if not allow_draft_frames:
        require_finished(graph.get('feeds', []))
    photos = photos or {}
    # Behind the family's login, personal or shared, a restored print travels with its versions.
    paired = {restored['orig']['asset'][1:] for restored in restorations(graph)}
    photos = {asset: photo for asset, photo in photos.items()
              if asset not in paired or photo.get('unnamed_faces') or photo.get('show') == 'private'}
    projected, cuts, originals = external_faces(graph, photos, files.__getitem__, hidden=home_omissions)
    result = {name: raw for name, raw in files.items()
              if name not in originals and name != STRIP_PAGE
              and (personal or name != OWNER_NOTES
                   and not name.startswith(('desk/correspondence.', 'desk/search-map.', 'desk/photo-people.')))}
    if not personal and shared_person is not None:
        index = json.loads(files.get('desk/photo-people.json', b'{}'))
        if 'people' not in index:
            raise ValueError('Run desk build before publishing a shared photo choice binding')
        person = index['people'].get(shared_person) if isinstance(shared_person, str) else None
        if not person or len(person) > 200:
            raise ValueError('publication.shared_person must name a living or unknown person on the desk')
        result['desk/photo-people.json'] = encode({'shared_person': person, 'default': index['default'],
            'people': {pid: person for pid, canonical in index['people'].items() if canonical == person}})
        result['desk/words.json'] = encode(json.loads(files['desk/words.json']) | {'shared_photo_person': person})
        if 'reader-profile.json' in result:
            result['reader-profile.json'] = encode(json.loads(result['reader-profile.json']) | {'shared_viewer': person})
    elif personal:
        if 'reader-profile.json' in result:
            profile = json.loads(result['reader-profile.json'])
            if 'shared_viewer' in profile:
                profile.pop('shared_viewer')
                result['reader-profile.json'] = encode(profile)
        if 'desk/words.json' in result:
            w = json.loads(result['desk/words.json'])
            if 'shared_photo_person' in w:
                w.pop('shared_photo_person')
                result['desk/words.json'] = encode(w)
    if projected != graph:
        from .asks import faces
        previous = faces(graph, graph['people'])
        current = faces(projected, projected['people'])
        avatar_changes = {css.encode(): current.get(pid, '').encode()
                          for pid, css in previous.items() if css != current.get(pid)}
        result['graph.json'] = encode(projected)
        if cuts.keys() & result.keys():
            raise ValueError('A face rendition takes a hosted desk asset name')
        result.update(cuts)
        for name, raw in result.items():
            if name.startswith('desk/asks') and name.endswith('.html'):
                for old, new in avatar_changes.items():
                    raw = raw.replace(old, new)
                result[name] = raw
    for name, raw in result.items():
        if name.endswith('.html'):
            if not personal:
                raw = re.sub(rb'<a data-desk-label="nav_(?:correspondence|search_map)"[^>]*>.*?</a>', b'', raw)
            if hidden_urls:
                # Generated paper pages can still refer to a withheld scan.
                for tag in re.findall(rb'<(?:img|source|video|a)\b[^>]*>', raw, re.IGNORECASE):
                    if any(ref.split(b'#', 1)[0].split(b'?', 1)[0] in hidden_urls
                           for ref in re.findall(rb'(?:src|href|poster)=["\'](/[^"\']+)["\']', tag)):
                        raw = raw.replace(tag, b'<a>' if tag.lower().startswith(b'<a ') else b'')
            result[name] = re.sub(rb'<p data-local-feed-strip>.*?</p>', b'', raw)
        if not personal and re.fullmatch(r'desk/asks-links(?:\.[a-z-]+)?\.json', name):
            links = json.loads(raw)
            from .feedback_offer import amendment_reply
            if 'blanks' in links:
                links['blanks'] = {pid: kept for pid, slots in links['blanks'].items()
                                   if (kept := [slot for slot in slots if not amendment_reply(slot)])}
            result[name] = encode(links)
        if not personal and re.fullmatch(r'desk/show(?:\.[a-z-]+)?\.json', name):
            show = json.loads(raw)
            show.pop('guest_pending', None)
            result[name] = encode(show)
    if 'desk/feedback.json' in result:
        result['desk/feedback.json'] = encode({k: v for k, v in json.loads(result['desk/feedback.json']).items()
                                               if k in feedback_ids})
    if not personal and 'desk/asks-reminders.json' in result:
        result['desk/asks-reminders.json'] = encode([r for r in json.loads(result['desk/asks-reminders.json']) if not r['birthday']])
    if 'reader-manifest.json' in result:
        manifest = json.loads(result['reader-manifest.json'])
        paths = [name for name in manifest['files'] if name not in originals and not name.startswith(FOLDER)]
        manifest['files'] = {name: sha(result[name]) for name in [*paths, *sorted(cuts)]}
        result['reader-manifest.json'] = encode(manifest)
    return with_parts(result)


def shell():
    from familiar.reader.server import license_bytes, shell_files
    try:
        return shell_files()
    except FileNotFoundError:
        # Editable/source execution has no wheel resources. Validate the same
        # checked-in shell manifest, rather than rebuilding or changing it.
        root = Path(__file__).resolve().parents[3] / 'reader-shell'
        manifest = json.loads((root / 'shell-manifest.json').read_bytes())
        result = {}
        for name, expected in manifest['files'].items():
            data = (root / relative(name)).read_bytes()
            if sha(data) != expected['sha256'] or len(data) != expected['size']:
                raise ValueError('Reader shell damaged')
            result[name] = data
        result['LICENSE'] = license_bytes(manifest)
        return result


def guest_shell(language, title, graph, research, languages):
    """Only bundled words and the reader's four places, never family service pages."""
    from .attachments import GUEST_LIMITS, MB

    files = shell()
    assets = package_files('familiar.desk').joinpath('assets')
    for name in ('desk.js', 'desk.css', 'session.js', 'tree-add.js', 'tree-add.css'):
        files['desk/' + name] = assets.joinpath(name).read_bytes()
    headings = {
        'ru': ['Ход работы', 'Версии', 'Где искали', 'Хроника', 'Вышла новая редакция. Обновите страницу.'],
        'pl': ['Badania', 'Hipotezy', 'Kwerendy', 'Kronika', 'Nowe wydanie. Odśwież stronę.'],
        'sv': ['Forskning', 'Hypoteser', 'Sökningar', 'Krönika', 'Ny utgåva. Ladda om sidan.'],
        'en': ['Research', 'Versions', 'Coverage', 'Chronicle', 'A new edition is available. Reload the page.'],
    }
    from .model import reader_words
    keys = ('add_heading add_person beside_caption add_relation add_rel_father add_rel_mother add_rel_sibling '
            'add_rel_child add_rel_spouse add_surname add_given add_maiden_surname add_maiden_short '
            'add_born add_birth add_birth_place add_died add_note').split()
    variants, labels = {}, {}
    for lang in languages:
        extra = reader_words(lang)
        local = headings.get(lang) or [extra.get(f'guest_shell.headings[{n}]', text)
                                      for n, text in enumerate(headings['ru'], 1)]
        label, versions, coverage, facts, changed = local
        labels[lang] = dict(title=label, versions=versions, coverage=coverage, facts=facts)
        words = bundled_words(lang)
        row = {k: v for k, v in words.items() if isinstance(v, str)}
        row['show'] = {k: v for k, v in words['show'].items() if k in keys or k.startswith('guest_')}
        messages = {'ru': 'Ещё сообщения', 'pl': 'Więcej wiadomości', 'sv': 'Fler meddelanden'}
        tomorrow = {'ru': 'Следующее замечание можно отправить завтра.', 'sv': 'Du kan skicka fler meddelanden i morgon.'}
        row.update(nav_research=label, edition_changed=changed,
                   more_messages=extra.get('guest_shell.more_messages', messages.get(lang, 'More messages')),
                   remarks_day=extra.get('guest_shell.remarks_day', tomorrow.get(lang, 'You can send more notes tomorrow.')),
                   file_batch_large=row['file_batch_large'].replace('100', str(GUEST_LIMITS['message_bytes'] // MB)))
        variants[lang] = row
    config = dict(variants[language], guest=True, source_language=language, attach_limits=GUEST_LIMITS, languages=variants)
    nav = [('tree', 'tree_short')]
    if graph['feeds']:
        nav.append(('stories', 'nav_stories'))
    if graph['sources']:
        nav.append(('papers', 'nav_papers'))
    if research:
        nav.append(('research', 'nav_research'))
        research['labels'] = labels
    icons = ICONS | {'nav_research': icon('<path d="M4 20V4m0 1q4-3 8 0t8 0v9q-4 3-8 0t-8 0"/>')}
    links = ''.join(f'<a href="#view={view}" data-desk-label="{key}">{icons[key]}'
                    f'<span>{html.escape(config[key])}</span></a>' for view, key in nav)
    atlas = ('<a href="#view=world" data-desk-label="nav_world"><span>' + html.escape(config['nav_world']) + '</span></a>'
             if graph.get('worldMap') else '')
    banner = (f'<footer id="desk-footer"><aside id="desk-notice">Familiar</aside>'
              f'<nav id="desk-nav" aria-label="Familiar">{links}</nav><span id="desk-feedback-entry"></span></footer>'
              f'<nav id="desk-more" hidden>{links}{atlas}<p class="desk-colophon">{html.escape(title)}</p></nav>'
              '<link rel="stylesheet" href="./desk/desk.css"><script src="./desk/session.js"></script>'
              '<link rel="stylesheet" href="./desk/tree-add.css">'
              '<script defer src="./desk/desk.js"></script><script defer src="./desk/tree-add.js"></script>')
    files['index.html'] = files['index.html'].replace(b'<body>', ('<body>' + banner).encode(), 1)
    return files, config


@dataclass
class DeskBundle:
    files: dict
    instance: object
    watch: object
    stamp: object
    inputs: dict
    listings: dict
    coverage_stamp: dict | None

    def check(self, instance):
        from familiar.instance.writer import coverage_inputs
        if instance.root != self.instance.root or self.watch.stamp() != self.stamp:
            raise ValueError('desk source changed; rebuild')
        if self.coverage_stamp is not None and coverage_inputs(source(instance)) != self.coverage_stamp:
            raise ValueError('desk coverage inputs changed; rebuild')
        if any((p.read_bytes() if p.is_file() else None) != raw
               for p, raw in self.inputs.items()):
            raise ValueError('desk decision or selected page changed; rebuild')
        if any(listing(root, pattern)[1] != names
               for (root, pattern), names in self.listings.items()):
            raise ValueError('desk page selection changed; rebuild')


@contextmanager
def _assembled(instance, *, save=False, local=False):
    decision(instance)
    config = settings(instance)
    active = source(instance)
    if active.id != instance.id:
        raise ValueError('desk source belongs to another family')
    from familiar.instance.writer import desk_reader
    with desk_reader(instance, active, save=save, local=local) as snapshot:
        delivered, watch, stamp = snapshot
        yield _assemble_checked(instance, active, config, delivered, watch, stamp, local=local)


@boundary('consume')
def assemble(instance):
    with _assembled(instance) as bundle:
        from familiar.instance.writer import payload_bytes
        bundle.files = {name: payload_bytes(value) for name, value in bundle.files.items()}
        return bundle


def _assemble_checked(instance, active, config, delivered, watch, stamp, *, public_reader=False, teaching_copy=False,
                      local=False):
    coverage_stamp = None if public_reader else watch.coverage
    bundle = json.loads(delivered['bundle.json'])
    expected = {'clean'} if public_reader else {'host-private'}
    if public_reader and teaching_copy:
        expected.add('preview')
    if bundle.get('state') not in expected:
        raise ValueError('desk requires a checked reader generation with state ' + ' or '.join(sorted(expected)))
    from familiar.reader.card_reading import OWNER_NOTES
    delivery = {name: delivered[name] for name in bundle['files'] if name != OWNER_NOTES}
    path, raw = decision(instance)
    if public_reader:
        language = json.loads(delivery['reader-profile.json'])['family']['source_language']
        w = bundled_words(language)
    else:
        w = words(instance)
    build_id = str(uuid.uuid4())
    files = shell()
    if clash := sorted(set(files) & set(bundle['files'])):
        raise ValueError(f'{len(clash)} reader files take names of the reader shell ({", ".join(clash[:3])}); '
                         'rename their export in media/manifest.json')
    files.update(delivery)
    if not public_reader and OWNER_NOTES in bundle['files']:
        files[OWNER_NOTES] = delivered[OWNER_NOTES]
    files['reader-manifest.json'] = encode({k: bundle[k] for k in
        ('schema_version', 'family_id', 'state')} | {'profile': 'reader-profile.json',
        'files': {name: sha(data) for name, data in delivery.items()}})
    graph = json.loads(delivery['graph.json'])
    with fixed_inputs():
        pages, inputs, listings = {}, {}, {}
        if not public_reader:
            pages, inputs, listings, films = _desk_pages(
                instance, active, config, w, delivery, graph, coverage_stamp,
                sha(delivered['bundle.json']) if local else None)
            if films:
                if films.keys() & files.keys():
                    raise ValueError('A film takes an existing desk asset name')
                delivery.update(films, **{'graph.json': encode(graph)})
                files.update(delivery)
    if clash := sorted(set(files) & (set(pages) | {'desk/desk.js', 'desk/desk.css', 'desk/words.json', 'desk/photo-people.json', 'robots.txt'})):
        raise ValueError(f'{len(clash)} reader files take names of desk pages ({", ".join(clash[:3])}); '
                         'rename their export in media/manifest.json')
    files.update(pages)
    assets = package_files('familiar.desk').joinpath('assets')
    if public_reader:
        files['desk/desk.css'] = assets.joinpath('desk.css').read_bytes()
    else:
        from familiar.instance.archive import photograph_rights
        rights = photograph_rights(active, {'kind': 'family-photograph'})
        permissions = rights['permissions'] if rights else {}
        living = {pid: pid for pid, person in graph['people'].items() if person.get('living') is not False}
        living.update({alias: pid for alias, pid in graph.get('identityAliases', {}).items() if pid in living})
        files['desk/photo-people.json'] = encode({'people': living,
            'default': permissions.get('family_app', False) and permissions.get('processing', False)})
        pub = instance.config.get('publication') or {}
        shared = (living.get(pub['shared_person'])
                  if pub.get('login', 'shared') != 'personal' and isinstance(pub.get('shared_person'), str) else None)
        if shared and 'reader-profile.json' in files:
            files['reader-profile.json'] = encode(json.loads(files['reader-profile.json']) | {'shared_viewer': shared})
        files.update({'desk/' + name: assets.joinpath(name).read_bytes()
                      for name in ('desk.js', 'desk.css', 'session.js', 'show.js', 'show.css', 'tree-add.js', 'tree-add.css', 'access.js', 'access.css', 'correspondence.js', 'correspondence.css', 'search-map.css')})
        for name in ('asks.js', 'asks.css'):
            files['desk/' + name] = assets.joinpath(name).read_bytes()
        files['desk/access.html'] = assets.joinpath('access.html').read_bytes()
        files['desk/words.json'] = encode(w | {'languages': {lang: words(instance, lang)
            for lang in instance.reader_languages}, 'source_language': instance.source_language,
            'asks_languages': sorted(lang for lang in instance.languages if f'desk/asks.{lang}.html' in files),
            'page_languages': {page: sorted(lang for lang in instance.languages if f'desk/{page}.{lang}.html' in files)
                               for page in ('asks', 'correspondence', 'progress', 'search-map')},
            'engine_version': __version__, 'build': build_id,
            'family_id': instance.id, 'attach_limits': ATTACH_LIMITS}
            | ({'shared_photo_person': shared} if shared else {}))
    files['robots.txt'] = b'User-agent: *\nDisallow: /\n'
    styles = ''.join('<link rel="stylesheet" href="/' + name + '">'
                     for name in files if name.startswith('assets/tokens-') and name.endswith('.css'))
    people = list(graph.get('people', {}).values())
    from .search_map import PAGE as SEARCH_MAP
    # The lower row: what a reader comes for, at most four places, and only those this family has.
    navigation = [('tree_short', '/#view=tree')]
    if b'class="ask-card"' in pages.get('desk/asks.html', b''):
        navigation.append(('nav_asks', '/desk/asks.html'))
    if any(f.get('chapters') for f in graph.get('feeds', [])) or any(p.get('story') for p in people):
        navigation.append(('nav_stories', '/#view=stories'))
    if any(m.get('asset') for p in people for m in p.get('media', []) + p.get('illustrations', [])) or any(
            s.get('image') or s.get('asset') and s.get('kind') in PAPERS for s in graph.get('sources', {}).values()):
        navigation.append(('nav_papers', '/#view=papers'))
    if len(navigation) > 4:
        raise ValueError('The lower row holds at most four places; CRAFT-PLAIN-PAGES')
    # Everything else is one tap away behind the page top: never in a reader's way, never lost to the narrator.
    quiet = [('nav_settings', '/desk/settings.html')] if not public_reader else []
    if people:
        quiet.append(('nav_families', '/#view=families'))
    if graph.get('worldMap'):
        quiet.append(('nav_world', '/#view=world'))
    if 'desk/progress.html' in pages:
        quiet.append(('nav_progress', '/desk/progress.html'))
    if SEARCH_MAP in pages:
        quiet.append(('nav_search_map', '/' + SEARCH_MAP))
    if 'desk/correspondence.html' in pages:
        quiet.append(('nav_correspondence', '/desk/correspondence.html'))
    def link(label, href, icon=''):
        return ('<a data-desk-label="' + label + '" href="' + href + '">' + icon + '<span>'
                + html.escape(w[label]) + '</span></a>')
    notice = ('<span class="desk-private-label">' + html.escape(w['private_notice']) + '</span>'
              '<small class="desk-version">Familiar ' + html.escape(__version__) + '</small>')
    banner = (styles + '<footer id="desk-footer"><aside id="desk-notice" role="note">' + notice + '</aside><nav id="desk-nav" aria-label="Familiar">'
              + ''.join(link(label, href, ICONS[label]) for label, href in navigation)
              + '</nav><span id="desk-feedback-entry"></span></footer>'
              '<nav id="desk-more" hidden>' + ''.join(link(label, href) for label, href in quiet)
              + '<p class="desk-colophon">' + notice + '</p></nav>'
              '<link rel="stylesheet" href="/desk/desk.css">')
    if not public_reader:
        banner += '<script src="/desk/session.js"></script><script defer src="/desk/desk.js"></script>'
    top_script = next(name for name in files if name.startswith('assets/pageTop-') and name.endswith('.js'))
    top_styles = ''.join('<link rel="stylesheet" href="/' + name + '">'
                         for name in files if name.startswith('assets/page-top-') and name.endswith('.css'))
    for name, data in list(files.items()):
        relative(name)
        if name.endswith('.html'):
            top = (top_styles + '<div id="page-top"></div><script type="module" src="/'
                   + top_script + '"></script>') if name != 'index.html' else ''
            # The quiet lower notice exists before JavaScript, on document pages too.
            files[name] = re.sub(rb'<body\b[^>]*>', lambda m: m[0] + (banner + top).encode(),
                                 data, count=1, flags=re.IGNORECASE)
            if b'id="desk-notice"' not in files[name]:
                files[name] = data + banner.encode()
            if name == 'index.html':
                # The tree's own part is asked for together with the script that draws it, not after it.
                files[name] = files[name].replace(b'</head>', b''.join(
                    b'<link rel="preload" as="fetch" crossorigin href="/' + part.encode() + b'">'
                    for part in ('reader-profile.json', START)) + b'</head>', 1)
            if name == 'index.html' and not public_reader:
                files[name] += (b'<link rel="stylesheet" href="/desk/tree-add.css">'
                                b'<script defer src="/desk/tree-add.js"></script>')
            if not public_reader and (name == 'index.html' or re.fullmatch(r'desk/asks(\.[a-z-]+)?\.html', name)):
                files[name] += (b'<link rel="stylesheet" href="/desk/asks.css">'
                                b'<script defer src="/desk/asks.js"></script>')
            if name == 'index.html':
                # Leave identity and navigation on the critical path. The reader starts the desk extras after paint.
                files[name] = re.sub(rb'<script defer src="(/desk/[^"]+)"', rb'<script data-reader-later="\1"', files[name])
                files[name] = re.sub(rb'<link rel="stylesheet" href="(/desk/(?:tree-add|asks).css)"',
                                     rb'<link data-reader-later="\1"', files[name])
    # HTML delivery includes the private notice; manifest digests describe those
    # delivered bytes, not the unwrapped source document.
    files['reader-manifest.json'] = encode({k: bundle[k] for k in ('schema_version', 'family_id', 'state')}
        | {'profile': 'reader-profile.json', 'files': {name: sha(files[name]) for name in delivery}})
    inputs[path] = raw
    inputs[instance.root / 'familiar.toml'] = (instance.root / 'familiar.toml').read_bytes()
    result = DeskBundle(files, instance, watch, stamp, inputs, listings, coverage_stamp)
    if not local:  # The local writer checks before staging and again before committing.
        result.check(instance)
    return result


def _desk_pages(instance, active, config, w, delivery, graph, coverage, seal):
    from datetime import UTC, date, datetime, timedelta
    from familiar.instance.asks import latest_feedback
    from familiar.instance.gate import QUARANTINE, shared
    from familiar.instance.memory_visibility import check_delivery
    from familiar.instance.writer import local_pages
    from .film import desk_films
    from .pages import project

    # Journal and story markdown can change independently of the investigation.
    pages, inputs, listings = project(active, config, w)
    inbox = active._inside('family/feedback/inbox')
    inbox_paths, listings[inbox, '*.json'] = listing(inbox, '*.json')
    inbox_rows = {p: json.loads(inputs.setdefault(p, p.read_bytes())) for p in inbox_paths}
    supplemental = 'desk/journal.html' in pages
    films = {}
    warnings = []

    def render():
        extra, selected, groups = _family_pages(instance, active, w, delivery, graph, inbox_rows, supplemental)
        films.update(desk_films(active, graph, selected, warnings=warnings))
        inputs.update(selected)
        listings.update(groups)
        pages.update(extra)
        return extra, selected, groups

    if seal is None:
        render()
    else:
        from .show import history_key
        refs = {}
        history = history_key(active, refs)
        inputs.update(refs)

        def produce():
            extra, selected, groups = render()
            if any(selected.get(p) != value for p, value in refs.items()):
                raise ValueError('desk history inputs changed; rebuild')
            return {'pages': {k: v.decode() for k, v in extra.items()},
                    'complete': not shared(active, 'incomplete-history', list),
                    'inputs': {str(p): sha(raw) if raw is not None else None for p, raw in selected.items()
                               if p not in refs},
                    'listings': [[str(root), pattern, names] for (root, pattern), names in groups.items()],
                    'films': {f['id']: f['film'] for f in graph.get('feeds', []) if 'film' in f},
                    'warnings': warnings, 'quarantine': QUARANTINE}

        def restore(row):
            if not row['complete'] or shared(active, 'incomplete-history', list):
                return False
            selected, groups, movies = {}, {}, {}
            for root, pattern, names in row['listings']:
                current = listing(Path(root), pattern)[1]
                if current != tuple(names):
                    return False
                groups[Path(root), pattern] = current
            for name, digest in row['inputs'].items():
                path = Path(name)
                raw = path.read_bytes() if path.is_file() else None
                if (sha(raw) if raw is not None else None) != digest:
                    return False
                selected[path] = raw
            from familiar.reader.assets import contained
            for film in row['films'].values():
                name = film['asset'][1:]
                movies[name] = selected[contained(active.path('media'), name)]
            for feed in graph.get('feeds', []):
                if feed['id'] in row['films']:
                    feed['film'] = row['films'][feed['id']]
            pages.update({k: v.encode() for k, v in row['pages'].items()})
            films.update(movies)
            inputs.update(selected)
            listings.update(groups)
            warnings.extend(row['warnings'])
            QUARANTINE.update(row['quarantine'])
            return True

        cutoff = datetime.now(UTC) - timedelta(days=7)
        eligibility = {k: at <= cutoff for k, (at, _, _) in latest_feedback(inbox_rows.values()).items()}
        local_pages(active, str(instance.root), [
            seal, coverage, supplemental, date.today(), eligibility, config, history,
            {str(p): sha(raw) for p, raw in inputs.items() if p in inbox_rows},
            {lang: words(instance, lang) for lang in instance.reader_languages},
        ], produce, restore)
    if warnings:
        import sys
        for warning in warnings:
            print(warning, file=sys.stderr)
    check_delivery(active, pages)
    return pages, inputs, listings, films


def _family_pages(instance, active, w, delivery, graph, inbox_rows, supplemental):
    from .pages import desk_settings
    from .show import line_section, page as show_page, project as project_show, research_front
    pages = {'desk/settings.html': desk_settings(w['nav_settings'], active.source_language)}
    inputs, listings = {}, {}
    from .asks import project as project_asks
    asks, links, reminders, summaries, ask_inputs, ask_listings = project_asks(
        active, graph, delivery, w, feedback=inbox_rows.values())
    pages['desk/asks.html'] = asks
    pages['desk/asks-links.json'] = encode(links)
    pages['desk/asks-reminders.json'] = encode(reminders)
    from familiar.reader.graph import card_memory
    memory = card_memory(active)
    for lang, texts in memory.items():
        asks_in, links_in, reminders_in, *_ = project_asks(
            active, graph, delivery, words(instance, lang), feedback=inbox_rows.values(), language=lang, texts=texts)
        pages[f'desk/asks.{lang}.html'] = asks_in
        pages[f'desk/asks-links.{lang}.json'] = encode(links_in)
        pages[f'desk/asks-reminders.{lang}.json'] = encode(reminders_in)
    inputs.update(ask_inputs)
    listings.update(ask_listings)
    show, show_inputs, show_listings = project_show(active, graph, w['show'] | {'tree': w['tree']}, asks=summaries)
    show_inputs.update(inputs)
    inputs = show_inputs
    listings.update(show_listings)
    pages['desk/show.json'] = encode(show)
    front = research_front(active)
    lines = line_section(active, graph, w['show'], front)
    from .feed_strip import PAGE as STRIP_PAGE, page as feed_strip
    strips = any(feed['chapters'] for feed in graph.get('feeds', []))
    if strips:
        pages[STRIP_PAGE] = feed_strip(graph['feeds'], active.source_language).encode('utf-8')
    pages['desk/progress.html'] = show_page(active, w, supplemental, lines=lines, strips=strips)
    def translated(value, texts):
        if isinstance(value, dict):
            return {k: translated(v, texts) for k, v in value.items()}
        if isinstance(value, list):
            return [translated(v, texts) for v in value]
        return texts.get(value.strip(), value) if isinstance(value, str) else value
    # The investigation in another reader language: its captions, the family's translated texts, local names.
    for lang, texts in memory.items():
        lw = words(instance, lang)
        shown_in = project_show(active, graph, lw['show'] | {'tree': lw['tree']}, asks=summaries)[0]
        guest_pending = shown_in.pop('guest_pending', [])
        pages[f'desk/show.{lang}.json'] = encode(translated(shown_in, texts) | {'guest_pending': guest_pending})
        lines_in = line_section(active, graph, lw['show'], front, language=lang, texts=texts)
        pages[f'desk/progress.{lang}.html'] = show_page(active, lw, supplemental, lines=lines_in,
                                                        language=lang, data=f'desk/show.{lang}.json', strips=strips)
    # All desk languages render one checked correspondence projection.
    from .correspondence import checked_letters, project as project_correspondence
    letters, correspondence_inputs, correspondence_listings = checked_letters(active)
    pages.update(project_correspondence(active, w, letters))
    inputs.update(correspondence_inputs)
    listings.update(correspondence_listings)
    for lang, texts in memory.items():
        names = {pid: form for pid, person in graph.get('people', {}).items()
                 if isinstance(form := ((person.get('namePresentation') or {}).get('byLanguage') or {}).get(lang), str)
                 and form.strip()}
        pages.update(project_correspondence(active, words(instance, lang), letters, language=lang, texts=texts, local_names=names))
    from .search_map import PAGE as SEARCH_MAP, project as project_map
    pages.update(project_map(active, w, [(lang, words(instance, lang), texts) for lang, texts in memory.items()]))
    from .feedback import owner_only, receipt, research_feedback
    def read_mark(path):
        raw = path.read_bytes() if path.is_file() else None
        inputs[path] = raw
        return raw
    pages['desk/feedback.json'] = encode({p.stem: receipt(active, p.stem, read_mark)
        for p, row in inbox_rows.items() if not owner_only(row) and not research_feedback(row)})
    return pages, inputs, listings


@boundary('consume')
def _build_manifest(instance):
    from familiar.instance.paper_withdrawals import stamp

    path = instance._inside('.secrets/desk-build.json')
    if not path.is_file():
        raise ValueError('Desk is not built; run desk build or desk serve --build')
    manifest = json.loads(path.read_bytes())
    _, raw = decision(instance)
    if (manifest.get('family_id') != instance.id or manifest.get('decision_sha256') != sha(raw)
            or manifest.get('schema_version') != 1):
        raise ValueError('Desk decision changed; rebuild before publishing')
    if manifest.get('paper_withdrawals') != stamp(instance):
        raise ValueError('Paper withdrawals changed; rebuild before serving or publishing')
    return manifest


def _build_paths(instance, manifest):
    from .model import output
    root = output(instance)
    actual = {p.relative_to(root).as_posix(): p for p in root.rglob('*') if p.is_file()}
    if set(actual) != set(manifest['files']):
        raise ValueError('Desk file selection changed; rebuild')
    for name in actual:
        relative(name)
    return actual


def read_build(instance):
    """Publication verifies all currently stored bytes before consuming the build."""
    manifest = _build_manifest(instance)
    check_photo_choices(instance, manifest.get('photo_choices', {}))
    actual = _build_paths(instance, manifest)
    if any(sha(path.read_bytes()) != manifest['files'][name] for name, path in actual.items()):
        raise ValueError('Desk file bytes changed; rebuild')
    return actual


def check_photo_choices(instance, expected):
    from .photo_choices import choice_files, choice_inbox, choice_state
    if choice_state(choice_files(choice_inbox(instance)).values()) != expected:
        raise ValueError('Desk photo choices changed; rebuild before serving or publishing')


class CheckedDesk:
    """Pin verified delivery; stat the set, hash again only on a new build record."""

    def __init__(self, instance):
        self.instance = instance
        self.lock = RLock()
        self.marker = instance._inside('.secrets/desk-build.json')
        if not self.marker.is_file():
            _build_manifest(instance)  # Preserve the actionable missing-build diagnostic.
        self.files, self.etags, self.metadata = {}, {}, {}
        self.immutable_paths = {name for name in shell() if name.startswith('assets/')}
        self.reload()

    def stamp(self):
        from familiar.instance.directory import regular_files
        from familiar.instance.writer import _metadata
        from .model import output
        result = regular_files(output(self.instance))
        path, raw = decision(self.instance)
        config = self.instance.root / 'familiar.toml'
        result[str(self.marker)] = _metadata(self.marker)
        result[str(path)] = sha(raw)
        result[str(config)] = sha(config.read_bytes())
        return result

    def reload(self):
        from concurrent.futures import ThreadPoolExecutor
        from .model import output

        self.invalid = True
        before = self.stamp()
        manifest = _build_manifest(self.instance)
        self.paper_withdrawals = manifest.get('paper_withdrawals')
        self.photo_choices = manifest.get('photo_choices', {})
        self.photo_choice_listing = object()
        root = output(self.instance)
        names = {name for name in before if not os.path.isabs(name)}
        if names != manifest['files'].keys():
            raise ValueError('Desk file selection changed; rebuild')
        files, etags, changed = {}, {}, []
        for name, digest in manifest['files'].items():
            relative(name)
            info = before[name]
            etag = etags[name] = '"' + digest + '"'
            if info[3] and self.metadata.get(name) == info and self.etags.get(name) == etag:
                files[name] = self.files[name]
            else:
                changed.append(name)

        def verify(name):
            data = (root / name).read_bytes()
            if sha(data) != manifest['files'][name]:
                raise ValueError('Desk file bytes changed; rebuild: ' + name)
            return data

        with ThreadPoolExecutor(max_workers=12) as pool:
            files.update(zip(changed, pool.map(verify, changed)))
        before = self.confirm_links(before, etags)
        self.active = source(self.instance)
        self.memory = None
        self.check_memory(files)
        self.check_photo_choices()
        self.files = files
        self.etags = etags
        self.metadata = before
        self.invalid = False

    def confirm_links(self, before, etags):
        """Opening a hard link on Windows can refresh its directory change time.
        Accept only that difference, with a second hash and a stable inventory."""
        from .model import output
        after = self.stamp()
        if after == before:
            return before
        if before.keys() != after.keys():
            raise ValueError('Desk file selection changed; rebuild')
        root = output(self.instance)
        for name, info in after.items():
            if info == before[name]:
                continue
            if (name not in etags or info[:4] != before[name][:4]
                    or '"' + sha((root / name).read_bytes()) + '"' != etags[name]):
                raise ValueError('Desk changed while checking build; rebuild')
        if self.stamp() != after:
            raise ValueError('Desk changed during verification; rebuild')
        return after

    def check(self):
        from familiar.instance.writer import _metadata
        from familiar.instance.paper_withdrawals import stamp
        with self.lock:
            if _metadata(self.marker) != self.metadata[str(self.marker)]:
                self.reload()
            if self.paper_withdrawals != stamp(self.instance):
                raise ValueError('Paper withdrawals changed; rebuild the desk')
            if self.invalid:
                raise ValueError('Desk changed; rebuild')
            try:
                self.metadata = self.confirm_links(self.metadata, self.etags)
            except (OSError, ValueError):
                self.invalid = True
                raise
            self.check_memory(self.files)
            self.check_photo_choices()

    def check_photo_choices(self):
        from familiar.instance.directory import directory
        from .photo_choices import choice_inbox
        inbox = choice_inbox(self.instance)
        listing = directory(inbox) if inbox.is_dir() else None
        if listing != self.photo_choice_listing:
            check_photo_choices(self.instance, self.photo_choices)
            self.photo_choice_listing = listing

    def check_memory(self, files):
        from familiar.instance.memory_visibility import check_delivery, stamp
        from familiar.instance.writer import _change

        def current():
            listings = {}
            return {p: (info, _change(p, listings, info) or sha(p.read_bytes()))
                    for p, info in stamp(self.active).items()}

        before = current()
        if before != self.memory:
            check_delivery(self.active, files)
            if current() != before:
                raise ValueError('Desk memory changed during review; retry')
            self.memory = before

    def resource(self, name):
        with self.lock:
            self.check()
            return self.files[name], self.etags[name]


@boundary('consume')
def build(instance, *, local=False):
    from .model import excluded_work

    if message := excluded_work(instance):
        print(f'WARNING: {message}', flush=True)
    from familiar.instance.gate import QUARANTINE, resting_collector
    from familiar.instance.writer import state_memory, store_desk
    QUARANTINE.clear()
    with resting_collector(), _assembled(instance, save=True, local=local) as bundle:
        store_desk(instance, bundle)
        # Quarantine never goes quiet: the build names what waits, publish counts it before sending.
        waiting = [row for rows in QUARANTINE.values() for row in rows]
        state_memory(instance, 'desk-quarantine.json', {'quarantine': waiting})
        for row in waiting:
            print(f"QUARANTINE: {row['file']} ({row['author']}): waits for {', '.join(row['waits'])}; not on the site")
    return len(bundle.files)


@boundary('consume')
def export_demo(instance, out, *, teaching_copy=False):
    """A portable, read-only desk for an explicitly fictional family only."""
    if instance.config.get('family', {}).get('fictional') is not True:
        raise ValueError('Static demo export requires family.fictional = true')
    from familiar.instance.gate import publication
    from familiar.instance.writer import InputWatch
    decision(instance)
    active = source(instance)
    if active.id != instance.id or active.root != instance.root:
        raise ValueError('Demo reader must use its own fictional family root')
    watch = InputWatch(active)
    stamp = watch.stamp()
    checked = publication(active, 'reader', for_review=teaching_copy)
    checked.check(active)
    bundle = _assemble_checked(instance, active, settings(instance), checked.files(), watch, stamp,
                               public_reader=True, teaching_copy=teaching_copy)
    files = dict(bundle.files)
    def links(value, key=''):
        if isinstance(value, dict):
            return {k: links(v, k) for k, v in value.items()}
        if isinstance(value, list):
            return [links(v, key) for v in value]
        if key in {'asset', 'full', 'url', 'href'} and isinstance(value, str) and value.startswith('/') and not value.startswith('//'):
            return value[1:]
        return value
    files['graph.json'] = encode(links(json.loads(files['graph.json'])))
    language = json.loads(files['reader-profile.json'])['family']['source_language']
    if language == 'ru':
        notice = 'Вымышленная семья · учебная копия' if teaching_copy else 'Вымышленная семья · показ'
    else:
        notice = 'Fictional family · teaching copy' if teaching_copy else 'Fictional family · demonstration'
    for name, raw in list(files.items()):
        if not name.endswith('.html'):
            continue
        text = raw.decode('utf-8')
        text = re.sub(r'((?:href|src)=")/(?!/)', r'\1', text)
        # Each real HTML file has a base back to the site root. Hash routes and
        # source documents therefore survive direct navigation and refresh on Pages.
        base = '../' * (len(Path(name).parts) - 1) or './'
        head = '<base href="' + base + '"><meta name="familiar-static-demo" content="true">'
        if re.search(r'<head\b', text):
            text = re.sub(r'(<head\b[^>]*>)', r'\1' + head, text, count=1)
        else:
            text = re.sub(r'(<html\b[^>]*>)', r'\1<head>' + head + '</head>', text, count=1)
        text = re.sub(r'(<span class="desk-private-label">).*?(</span>)',
                      lambda m: m[1] + notice + m[2], text)
        files[name] = text.encode('utf-8')
    # This is a derived display, not a reader generation to be consumed again.
    manifest = json.loads(files['reader-manifest.json'])
    if teaching_copy:
        manifest['teaching_copy'] = True
    manifest['files'] = {name: sha(files[name]) for name in manifest['files']}
    files['reader-manifest.json'] = encode(manifest)
    files = with_parts(files)
    files['.nojekyll'] = b''
    from familiar.instance.writer import save_demo_site
    save_demo_site(instance, out, replace(bundle, files=files))
    return len(files)
