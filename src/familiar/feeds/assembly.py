"""Fit illustrated parts onto a board, using attributed catalogue pictures."""


def picture_keys(spec):
    if not isinstance(spec, dict):
        return
    if isinstance(ground := spec.get('ground'), str):
        yield ground
    for part in spec.get('parts', []) if isinstance(spec.get('parts'), list) else ():
        if isinstance(part, dict):
            for key in ('picture', 'alternate'):
                if isinstance(picture := part.get(key), str):
                    yield picture


def images(assembly):
    yield assembly['ground']
    for part in assembly['parts']:
        yield part['picture']
        if 'alternate' in part:
            yield part['alternate']


def coordinates(value, length):
    return (isinstance(value, list) and len(value) == length
            and all(type(n) in (float, int) and 0 <= n <= 100 for n in value))


def has_text(value):
    words = value.values() if isinstance(value, dict) else (value,)
    return bool(words) and all(isinstance(s, str) and s.strip() for s in words)


def resolve(spec, picture):
    if (not isinstance(spec, dict)
            or not all(has_text(spec.get(key)) for key in ('title', 'ask', 'after'))
            or not isinstance(spec.get('ground'), str)
            or not isinstance(spec.get('parts'), list) or not spec['parts']):
        return None
    if (ground := picture(spec['ground'])) is None:
        return None
    parts, targets = [], set()
    for part in spec['parts']:
        if (not isinstance(part, dict) or not all(has_text(part.get(key)) for key in ('label', 'place'))
                or not isinstance(part.get('picture'), str)
                or not coordinates(part.get('rect'), 4) or not coordinates(part.get('at'), 2)
                or ('group' in part and not isinstance(part['group'], str))):
            return None
        x, y, w, h = part['rect']
        target = tuple(part['at'])
        if not w or not h or x + w > 100 or y + h > 100 or target in targets:
            return None
        targets.add(target)
        if (art := picture(part['picture'])) is None:
            return None
        layer = {k: part[k] for k in ('label', 'place', 'rect', 'at', 'group') if k in part}
        layer['picture'] = art
        if 'alternate' in part:
            if not isinstance(part['alternate'], str) or (other := picture(part['alternate'])) is None:
                return None
            layer['alternate'] = other
        parts.append(layer)
    result = {k: spec[k] for k in ('title', 'ask', 'after', 'sources') if k in spec}
    result.update(ground=ground, parts=parts)
    if any('alternate' in part for part in parts):
        if not all(has_text(spec.get(key)) for key in ('compare', 'difference')):
            return None
        result.update(compare=spec['compare'], difference=spec['difference'])
    return result
