# START_MODULE_CONTRACT: MOD-FEED-TRANSLATIONS
# PURPOSE: Keep translation source snapshots visible alongside the rendered language rows.
# PRD_REF: docs/PRD.md#PIPELINE
# INVARIANTS:
# - changed source snapshots are reported stale [review: engine lead]
# - saving one target keeps stale marks for other targets until their wording is checked [review: engine lead]
# CHANGES_WITH:
# - docs/PRD.md#FORMS
# - MOD-FAMILY-WRITER
# :END_MODULE_CONTRACT
from urllib.parse import quote

from .builder_context import instance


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
    """Apply configured translations and return keys with a changed source snapshot."""
    stale = set()
    for key, row in units:
        t = tr.get(key) or {}
        translated = any(t.get(lang) or row.get(lang) for lang in instance().languages if lang != instance().source_language)
        if translated and t.get('_source') != row[instance().source_language]:
            stale.add(key)
        for lang, v in t.items():
            if lang in instance().languages and lang != instance().source_language:
                row[lang] = v
    return stale


def todo(units, stale):
    """Units for the next batch: stale, or missing in any language."""
    return {k: r[instance().source_language] for k, r in units if k in stale or not all(r.get(lang) for lang in (x for x in instance().languages if x != instance().source_language))}


def status(units, stale, tr):
    meta = tr.get('_meta', {})
    out = {}
    for lang in (x for x in instance().languages if x != instance().source_language):
        have = [k for k, r in units if r.get(lang)]
        out[lang] = {'units': len(units), 'current': sum(k not in stale for k in have),
                     'stale': sum(k in stale for k in have), 'missing': len(units) - len(have), 'last': meta.get(lang, '')}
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
        other_targets = set(instance.languages) - {language, instance.source_language}
        row = {**prior, language: text}
        if checked_others or not any(prior.get(tag) or unit.get(tag) for tag in other_targets):
            row['_source'] = source
        return row

    if not text.strip():
        raise ValueError('translation text is empty')
    return write_translation(instance, folder, key, update)

