# START_MODULE_CONTRACT: MOD-READER-EXPERIENCES
# PURPOSE: Carry declared family atlases and interactive chapter media into the checked reader.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - public atlas people, places and routes use the tree's public life and paper decisions [test: scripts/check_demo_visibility.py::check_demo_projection]
# - games cannot restore a document or image removed from their enclosing chapter [review: engine lead]
# - public games inherit the exclusion of the papers they draw from [review: engine lead]
# - interactive data never executes family-supplied code [review: engine lead]
# CHANGES_WITH:
# - MOD-PUBLICATION (typed atlas, game and panorama fields)
# - MOD-INSTANCE-MODEL (world_map input location)
# :END_MODULE_CONTRACT
import copy
import json


def play(instance, graph):
    for feed in graph['feeds']:
        path = instance.path('feeds') / feed['id'] / 'play.json'
        data = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
        for chapter in feed.get('chapters', []):
            for picture in [chapter.get('picture'), *chapter.get('figures', []),
                            *[e.get('picture') for e in chapter.get('extras', [])]]:
                for image in [picture, picture.get('ours')] if picture else []:
                    if not image:
                        continue
                    for source, target in [('spots', 'spots'), ('panos', 'pano')]:
                        if image.get('asset') in data.get(source, {}):
                            image[target] = copy.deepcopy(data[source][image['asset']])
            if game := data.get('games', {}).get(f"{feed['id']}/{chapter['id']}"):
                chapter['game'] = chapter_game(chapter, game)


def chapter_game(chapter, game):
    result = copy.deepcopy(game)
    _protect_route(chapter, result)
    return result


def game_sources(game):
    from familiar.instance.narrative import text_sources

    def sources(value):
        if isinstance(value, dict):
            yield from text_sources(value)
            for key, child in value.items():
                if key != 'sources':
                    yield from sources(child)
        elif isinstance(value, list):
            for child in value:
                yield from sources(child)

    yield from sources(game)
    if ref := game.get('truth', {}).get('record'):
        yield ref


def _visible_route(route, images):
    if not isinstance(route, dict):
        return False
    asset = route.get('asset')
    points = route.get('points')
    if not isinstance(asset, str) or asset not in images:
        return False
    if not isinstance(points, list) or len(points) < 2:
        return False
    for point in points:
        if not isinstance(point, dict):
            return False
        for axis in ('x', 'y'):
            coordinate = point.get(axis)
            if type(coordinate) not in (int, float) or not 0 <= coordinate <= 100:
                return False
    return True


def _protect_route(chapter, game):
    if 'route' not in game:
        return
    pictures = [chapter.get('picture'), *chapter.get('figures', [])]
    images = {image['asset'] for picture in pictures if picture
              for image in (picture, picture.get('ours')) if image and image.get('asset')}
    if not _visible_route(game['route'], images):
        game.pop('route')


def protect_game_media(graph, *, host_private=False):
    """A game uses only the pictures and paper cut-outs its chapter can show."""
    for feed in graph.get('feeds', []):
        for chapter in feed.get('chapters', []):
            assets = {r.get('asset') for r in chapter.get('records', [])}
            assets.update(p.get('asset') for r in chapter.get('records', []) for p in r.get('parts', []))
            for beat in [chapter, *chapter.get('flow', [])]:
                placed = chapter if beat is chapter else beat.get('do', {})
                game = placed.get('game', {})
                # An illustrated scene can stand alone. Any paper it names must
                # still be visible in the same chapter as its protagonist.
                if episode := game.get('episode'):
                    paper = episode.get('paper')
                    stands = host_private if episode.get('kind') == 'meadow' else episode.get('hero') in chapter.get('people', [])
                    if not stands or 'paper' in episode and (not isinstance(paper, str) or not paper or paper not in assets):
                        game.pop('episode')
                truth = game.get('truth', {})
                if game.get('inspect') and (not truth.get('record') or truth['record'] not in assets):
                    beat.pop('game' if beat is chapter else 'do', None)
                    continue
                if truth.get('record') not in assets:
                    truth.pop('record', None)
                _protect_route(chapter, game)


def world(instance, graph, *, branch=False):
    path = instance.path('world_map')
    if not path.is_file():
        return
    source = json.loads(path.read_text(encoding='utf-8'))
    if source.get('schema_version') != 1:
        raise ValueError('world_map.schema_version: expected 1')
    findings = []
    for collection in ('people', 'places', 'homes', 'paths'):
        seen = set()
        for index, row in enumerate(source[collection]):
            location = f'world_map.{collection}[{index}]'
            identifier = row.get('id')
            if not isinstance(identifier, str) or not identifier or identifier in seen:
                findings.append(location + '.id: expected unique nonempty string')
            seen.add(identifier)
            for field, limit in (('lat', 90), ('lon', 180)):
                if field in row and (type(row[field]) not in (int, float) or not -limit <= row[field] <= limit):
                    findings.append(location + f'.{field}: coordinate out of range')
            if collection in ('places', 'paths') and (type(row.get('weight')) not in (int, float) or not 0 <= row['weight'] <= 1):
                findings.append(location + '.weight: expected probability')
    if findings:
        raise ValueError('\n'.join(findings))
    aliases = graph.get('identityAliases', {})
    people, errors = {}, []
    for row in source['people']:
        pid = aliases.get(row.get('person_id'), row.get('person_id'))
        if pid and pid not in graph['people']:
            errors.append(f"world_map.people.{row['id']}.person_id: unknown {pid}")
        people[row['id']] = {**row, 'person_id': pid}
    all_stops = {p['id'] for p in source['places']} | {h['id'] for h in source['homes']}
    for row in [*source['places'], *source['homes']]:
        if set(row.get('people', [])) - people.keys():
            errors.append(f"world_map.{row['id']}.people: unknown participant")
        if (chapter := row.get('chapter')) and not any(f['id'] == chapter['feed'] and any(c['id'] == chapter['id'] for c in f['chapters']) for f in graph['feeds']):
            if branch:
                row.pop('chapter')  # the referenced feed is outside this cut
            else:
                errors.append(f"world_map.places.{row['id']}.chapter: unknown chapter")
    for row in source['paths']:
        if row['person'] not in people or set(row['stops']) - all_stops:
            errors.append(f"world_map.paths.{row['id']}: unknown person or stop")
    if errors:
        raise ValueError('\n'.join(errors))
    graph['worldMap'] = {**source, 'people': people}


def project_world(atlas, cards, *, host_private, dead, withheld):
    """Use the reader's card, subject and paper decisions for every atlas route."""
    from familiar.instance.narrative import text_sources
    from familiar.instance.publication import SCHEMAS, confirmed_name

    def open_sources(row):
        refs = text_sources(row)
        return host_private or not any(map(withheld, refs))

    def fields(row, shape):
        return {key: value for key, value in row.items() if key in SCHEMAS[shape]}

    people = {}
    for key, row in atlas['people'].items():
        pid = row.get('person_id')
        if host_private or (pid and pid in cards and dead(pid) and row.get('privacy') != 'living-possible' and open_sources(row)):
            person = {k: row[k] for k in ('id', 'person_id', 'name', 'kin', 'card_status') if row.get(k) is not None}
            if not host_private:
                person['name'] = confirmed_name(cards[pid])
            people[key] = person

    def open_stop(row):
        cast = row.get('people', [])
        return bool(cast and people.keys() >= set(cast) and open_sources(row) and open_sources(row.get('story', {})))

    places = [fields(row, 'world-place') | {'uncertain': row['weight'] < .8} for row in atlas['places'] if open_stop(row)]
    homes = [row for row in atlas['homes'] if host_private or open_stop(row)]
    visible = {row['id'] for row in places + homes}
    uncertain = {row['id'] for row in places if row['uncertain']}
    routes = []
    for row in atlas['paths']:
        stops = [stop for stop in row['stops'] if stop in visible]
        if (row['person'] in people and len(stops) >= 2 and open_sources(row)
                and (host_private or len(stops) == len(row['stops']))):
            routes.append(fields(row, 'world-path') | {'stops': stops, 'uncertain': row['weight'] < .8 or bool(uncertain.intersection(stops))})
    used_stops = {stop for route in routes for stop in route['stops']}
    homes = [home for home in homes if home.get('group') == 'family' or home['id'] in used_stops]
    used_people = {p for stop in places + homes for p in stop.get('people', [])} | {route['person'] for route in routes}
    return {'schema_version': 1, 'people': {pid: person for pid, person in people.items() if pid in used_people},
            'places': places, 'paths': routes, 'unlocated': [], 'homes': [fields(home, 'world-home') for home in homes]}
