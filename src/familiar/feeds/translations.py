# START_MODULE_CONTRACT: MOD-FEED-TRANSLATIONS
# PURPOSE: Keep translation source snapshots visible alongside the rendered language rows.
# PRD_REF: docs/PRD.md#PIPELINE
# INVARIANTS:
# - changed source snapshots are reported stale [review: engine lead]
# - saving one target leaves every other target with the source it was made from [test: tests/gate/test_data_guarantees.py::test_each_language_keeps_its_own_source]
# CHANGES_WITH:
# - docs/PRD.md#FORMS
# - MOD-FAMILY-WRITER
# :END_MODULE_CONTRACT
from urllib.parse import quote

from .builder_context import instance


def source_of(row, language):
    """The source wording this language was translated from: its own snapshot, else the one shared by the row."""
    return (row.get('_from') or {}).get(language, row.get('_source'))


def snapshots(row):
    """Every source wording some language of this row was translated from."""
    return {row.get('_source'), *(row.get('_from') or {}).values()}


def _targets():
    return [lang for lang in instance().languages if lang != instance().source_language]


def catalog_units(pictures, play):
    """Localized rows in picture captions and interactive content, addressed by JSON pointer."""
    out = []
    def walk(value, path):
        if isinstance(value, dict):
            if isinstance(value.get(instance().source_language), str):
                out.append(('catalog:' + '/'.join(quote(str(x), safe='') for x in path), value))
            else:
                for key, child in value.items(): walk(child, [*path, key])
        elif isinstance(value, list):
            for i, child in enumerate(value): walk(child, [*path, i])
    for key, picture in pictures.items():
        for part, item in (('', picture), ('ours', picture.get('ours') or {})):
            if isinstance(item.get('caption'), dict): walk(item['caption'], ['pictures', key, *([part] if part else []), 'caption'])
    walk(play, ['play'])
    return out


def apply(units, tr):
    """Apply configured translations and return the (key, language) pairs whose source wording has changed."""
    stale = set()
    for key, row in units:
        t = tr.get(key) or {}
        for lang in _targets():
            if lang in t:
                row[lang] = t[lang]
            if row.get(lang) and source_of(t, lang) != row[instance().source_language]:
                stale.add((key, lang))
    return stale


def todo(units, stale):
    """Units for the next batch: stale, or missing in any language."""
    return {k: r[instance().source_language] for k, r in units
            if any((k, lang) in stale or not r.get(lang) for lang in _targets())}


def status(units, stale, tr):
    meta = tr.get('_meta', {})
    out = {}
    for lang in _targets():
        have = [k for k, r in units if r.get(lang)]
        out[lang] = {'units': len(units), 'current': sum((k, lang) not in stale for k in have),
                     'stale': sum((k, lang) in stale for k in have), 'missing': len(units) - len(have), 'last': meta.get(lang, '')}
    return out


def save(instance, folder, key, language, text, *, expected=None, checked_others=False):
    from familiar.instance.gate import fixed_inputs
    from familiar.instance.writer import write_translation

    from .builder import _Feed, context

    def update(prior):
        token = context.set(instance)
        try:
            with fixed_inputs():
                feed = _Feed(folder)
                selected = feed.meta.get('profile', {}).get('languages', instance.languages)
                if (language == instance.source_language or language not in instance.languages
                        or isinstance(selected, list) and language not in selected):
                    raise ValueError('choose a configured target language for this feed')
                feed._build()
                unit = dict(feed.units).get(key, {})
                source = unit.get(instance.source_language)
        finally:
            context.reset(token)
        if not source:
            raise ValueError(f'unknown translation unit {key!r}')
        if expected is not None and source != expected:
            raise ValueError('source wording changed; reread the translation unit')
        others = [tag for tag in instance.languages if tag not in (language, instance.source_language)
                  and (prior.get(tag) or unit.get(tag))]
        row = {**prior, language: text}
        row.pop('_from', None)
        if checked_others or all(source_of(prior, tag) == source for tag in others):
            return {**row, '_source': source}
        return {**row, '_from': {**(prior.get('_from') or {}), language: source}}

    if not text.strip():
        raise ValueError('translation text is empty')
    return write_translation(instance, folder, key, update)

