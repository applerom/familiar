# START_MODULE_CONTRACT: MOD-FEED-LOOK
# PURPOSE: Show one feed as it stands on disk inside the family's last built desk, without rebuilding the desk.
# PRD_REF: docs/PRD.md#PIPELINE
# INVARIANTS:
# - looking writes nothing and serves loopback only [review: engine lead]
# - the feed passes the same private projection as the desk; everything else keeps its built bytes [review: engine lead]
# CHANGES_WITH:
# - src/familiar/reader/parts.py (the graph is divided anew around the replaced feed)
# - MOD-DESK-BUILD
# :END_MODULE_CONTRACT
import copy
import hashlib
import json
from http.server import ThreadingHTTPServer
from threading import Lock
from urllib.parse import unquote, urlsplit

from familiar.instance.gate import boundary, fixed_inputs
from familiar.reader.server import LocalHandler


def project(instance, folder, built):
    """The feed as the desk would deliver it. Papers keep the marked sheets the last build made for them."""
    from familiar.instance.publication import private_graph, project as declared
    from familiar.instance.subjects import attribute_documents
    from familiar.reader.card_reading import apply_places
    from familiar.reader.experiences import play
    from familiar.reader.export import external_links
    from familiar.rules.cascade import Registry
    from familiar.rules.roles import method_root
    from familiar.tree.builder import read_graph

    from .service import _materialize
    feed, _ = _materialize(instance, folder)
    graph = copy.deepcopy(read_graph(instance, family_display=True))
    graph['feeds'] = [feed]
    play(instance, graph)
    withheld = attribute_documents(instance, graph, family_display=True)
    shown = private_graph(instance, graph, host_private=True, withheld=withheld, feeds_only=True)
    shown = {'feeds': shown['feeds'], 'people': {}, 'sources': {}}
    apply_places(instance, shown)
    allowed = Registry(method_root() / 'rules', instance).resolve_setting('media.external_embeds').value
    shown = external_links(shown, allowed)
    feed, = declared({'feeds': shown['feeds']}, 'graph', instance.reader_languages, [])['feeds']
    made = {}

    def pictures(value, visit):
        if isinstance(value, dict):
            if value.get('asset'):
                visit(value)
            for child in value.values():
                pictures(child, visit)
        elif isinstance(value, list):
            for child in value:
                pictures(child, visit)

    def carry(row):
        before = made.get((row['asset'], row.get('record')), {})
        if 'read' in row:
            row.update({key: before[key] for key in ('full', 'thumbnail', 'page', 'sheet', 'kind') if key in before})
        if (before.get('ours') or {}).get('kind') == 'photo-restoration':
            row.setdefault('ours', before['ours'])

    pictures(built, lambda row: made.setdefault((row['asset'], row.get('record')), row))
    rows = []
    pictures(feed, rows.append)  # Listed first: a carried copy holds the same picture again.
    for row in rows:
        carry(row)
    return {**{key: built[key] for key in ('film', 'poster', 'sign_at') if key in built}, **feed}


class Look:
    def __init__(self, root, host_paths, feed):
        from familiar.desk.model import output
        from familiar.instance.model import Instance

        from .service import folders
        self.fresh = lambda: Instance(root, host_paths=host_paths)
        self.instance = self.fresh()
        self.folder, = folders(self.instance, feed)
        self.site = output(self.instance).resolve()
        if not (self.site / 'graph.json').is_file():
            raise ValueError(f'{self.site}: no built desk to look through; run desk build once')
        self.graph = json.loads((self.site / 'graph.json').read_bytes())
        self.lock, self.stamp, self.parts = Lock(), None, {}

    def refresh(self):
        """Read the feed again when its files changed since the last look."""
        from familiar.reader.export import encode
        from familiar.reader.parts import with_parts
        with self.lock:
            media = self.instance.path('media') / 'manifest.json'
            stamp = [(path.name, path.stat().st_mtime_ns) for path in [*sorted(self.folder.glob('*.json')), media]]
            if stamp == self.stamp:
                return
            self.instance = self.fresh()
            feeds = self.graph.setdefault('feeds', [])
            built = next((row for row in feeds if row['id'] == self.folder.name), {})
            with fixed_inputs():
                feed = project(self.instance, self.folder, built)
            if built:
                feeds[feeds.index(built)] = feed
            else:
                feeds.append(feed)
            # A digest of its own: the browser must not join these parts to the desk's.
            files = {'graph.json': encode(self.graph), 'reader-profile.json': (self.site / 'reader-profile.json').read_bytes()}
            self.parts = with_parts(files)
            self.stamp = stamp

    def resource(self, name):
        if name == 'index.html':
            self.refresh()
        if name in self.parts:
            return self.parts[name]
        path = (self.site / name).resolve()
        if path.is_relative_to(self.site) and path.is_file():
            return path.read_bytes()
        with self.lock:
            path = self.instance.media_file('/' + name)
        if path is None:
            raise FileNotFoundError(name)
        return path.read_bytes()


@boundary('diagnostic')
def look(instance, feed, chapter=None, port=0):
    view = Look(instance.root, {str(instance.root): instance.host_paths}, feed)
    view.refresh()
    chapters = [row['id'] for row in next(f for f in view.graph['feeds'] if f['id'] == feed)['chapters']]
    # The reader counts pages from one, and so does whoever asks for a page by its number.
    if chapter and chapter.isdigit() and 0 < int(chapter) <= len(chapters):
        chapter = chapters[int(chapter) - 1]
    if chapter and chapter not in chapters:
        raise ValueError(f'no chapter {chapter}; this feed has ' + ', '.join(chapters))

    class Handler(LocalHandler):
        def do_GET(self):
            if not self.local():
                return self.send_error(403)
            name = unquote(urlsplit(self.path).path).lstrip('/') or 'index.html'
            try:
                data = view.resource(name)
            except FileNotFoundError:
                return self.send_error(404)
            except (ValueError, OSError, KeyError, TypeError) as exc:
                print(f'{name}: {exc}', flush=True)
                return self.send_error(409, 'The feed cannot be read; see the terminal')
            self.deliver_bytes(name, data, '"' + hashlib.sha256(data).hexdigest() + '"')

        do_HEAD = do_GET

        def log_message(self, *_):
            pass

    # Windows lets a second server share a busy port, and the reader then shows somebody else's feed.
    server = type('Server', (ThreadingHTTPServer,), {'allow_reuse_address': False})
    try:
        http = server(('127.0.0.1', port), Handler)
    except OSError as exc:
        raise ValueError(f'port {port} is busy; leave out --port to take a free one') from exc
    with http:
        step = f'&step={chapters.index(chapter) + 1}' if chapter else ''
        print(f'http://127.0.0.1:{http.server_port}/#feed={feed}{step}\n'
              'Reload the page after feed chapters. Ctrl+C to stop.', flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
