"""Carry disclosure scope when an authored feed's strips are recompiled."""

from collections import Counter, defaultdict

from familiar.instance.narrative import PARAGRAPH, text_sources


def _literal(value, language):
    return value.get(language, '') if isinstance(value, dict) else value or ''


def _passages(chapter, language, *, installed):
    prose = chapter.get('prose', {})
    for field in ('title', 'text', 'ask', 'more', 'kids'):
        if field == 'kids':
            blocks = [chapter['kids']] if chapter.get('kids') else []
            if installed:
                blocks = [*blocks, *prose.get('text_kids', [])]
        elif field in prose:
            blocks = prose[field]
        elif installed:
            value = chapter.get(field)
            if field == 'text':
                blocks = [{'text': part} for part in PARAGRAPH.split(_literal(value, language))]
            else:
                blocks = [{'text': value}]
        else:
            blocks = []
        for index, block in enumerate(blocks, 1):
            if text := _literal(block.get('text'), language):
                yield field, index, text, block


def _page_scope(page, passages, documents):
    people, sources = set(page.get('people', [])), set(text_sources(page))
    for spec in page.get('records', []):
        if record := documents.get(spec.get('doc'), {}).get('record'):
            sources.add(record)
    for _, _, _, block in passages:
        people.update(block.get('people', []))
        sources.update(text_sources(block))
    return people, sources


def carry_attribution(previous, chapters, old_documents, documents, language, notes):
    current = {page['id']: list(_passages(page, language, installed=False)) for page in chapters}
    by_text = defaultdict(list)
    old_scopes = {}
    changed = set()
    for cid, page in previous.items():
        passages = list(_passages(page, language, installed=True))
        old_scopes[cid] = _page_scope(page, passages, old_documents)
        still_here = Counter(text for _, _, text, _ in current.get(cid, []))
        for _, _, text, block in passages:
            by_text[text].append((cid, block))
            if still_here[text]:
                still_here[text] -= 1
            else:
                changed.add(cid)

    for page in chapters:
        cid = page['id']
        destination = _page_scope(page, current[cid], documents)
        for field, index, text, block in current[cid]:
            people, sources = set(block.get('people', [])), set(text_sources(block))
            matches = by_text.get(text, [])
            origins = {origin for origin, _ in matches}
            # Only literal matches identify a passage. A missing old paragraph
            # may have moved, split or joined another, even to a different page.
            # A partial name match never narrows those possible origins.
            if not matches or (cid not in origins and changed - origins):
                if previous:
                    candidates = ((changed or previous.keys()) | origins | {cid}) & previous.keys()
                    people.update(destination[0])
                    sources.update(destination[1])
                    for origin in candidates:
                        old_people, old_sources = old_scopes[origin]
                        people.update(old_people)
                        sources.update(old_sources)
                    block.pop('otherwise', None)
                    if people or sources:
                        pages = ', '.join(sorted(candidates - {cid}))
                        extra = f' and from possible source pages {pages}' if pages else ''
                        notes.append(f'{cid}: {field} paragraph {index} inherits page people and sources{extra}')
            else:
                if cid not in origins:
                    people.update(destination[0])
                    sources.update(destination[1])
                for origin, old in matches:
                    old_people, old_sources = old_scopes[origin]
                    people.update(old.get('people') or old_people)
                    sources.update(text_sources(old) or (old_sources if not old.get('people') else ()))
                if len(matches) == 1:
                    old = matches[0][1]
                    if isinstance(old['text'], dict):
                        block['text'] = old['text']
                    if field != 'kids' and old.get('otherwise'):
                        block['otherwise'] = old['otherwise']
            block['people'] = sorted(people)
            if sources:
                block['sources'] = sorted(sources)
            for ref in sorted(sources | destination[1]):
                if f'`{ref}`' in text:
                    raise ValueError(f'{cid}: {field} paragraph {index}: describe the source in prose; '
                                     f'keep internal reference {ref!r} in the source field')
            page['people'] = sorted(set(page['people']) | people)
