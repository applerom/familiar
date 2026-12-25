# START_MODULE_CONTRACT: MOD-STRIP-ATTRIBUTION
# PURPOSE: Carry chapter membership and passage disclosure through studio import.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - a name alone brings nobody new onto a page, and people named in declared prose only affect its disclosure [test: tests/gate/test_data_guarantees.py::test_corrected_word_brings_no_strangers]
# - an entire carried sentence can retain its people and papers, while a shared name carries no source scope [test: tests/gate/test_data_guarantees.py::test_edited_paragraph_keeps_page_scope]
# - an unchanged installed passage keeps its finer boundaries and disclosure [test: tests/gate/test_data_guarantees.py::test_edited_paragraph_keeps_page_scope]
# CHANGES_WITH:
# - MOD-NARRATIVE-DISCLOSURE
# :END_MODULE_CONTRACT
"""Carry disclosure scope when an authored feed's strips are recompiled."""

import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from functools import cache
from itertools import accumulate

from familiar.checks.engine import life_status
from familiar.instance.narrative import PARAGRAPH, text_sources
from familiar.instance.subjects import explicit_subjects


_SENTENCE = re.compile(r'\S[^\n]*?(?:[.!?…]+[»”’"\')\]]*(?=\s|$)|(?=\n|$))')
_WORD = re.compile(r'[^\W\d_]+')

# A small correction keeps its local passage attribution.
EDIT_IN_PLACE = 0.8


def _literal(value, language):
    return value.get(language, '') if isinstance(value, dict) else value or ''


def _sentences(text):
    return {sentence.strip() for sentence in _SENTENCE.findall(text)}


def refine_passages(blocks, installed, language, make_block):
    """Keep installed boundaries that can be located in the incoming wording."""
    if len(installed) < 2:
        return blocks, list(range(len(blocks)))

    before = [_literal(block['text'], language).split() for block in installed]
    wanted = set(list(accumulate(map(len, before)))[:-1])
    text = [_literal(block['text'], language) for block in blocks]
    spans = [list(re.finditer(r'\S+', passage)) for passage in text]
    old_words = [word for passage in before for word in passage]
    words = [span[0] for passage in spans for span in passage]
    matches = ([(0, 0, len(words))] if old_words == words else
               SequenceMatcher(None, old_words, words, autojunk=False).get_matching_blocks())
    cuts = {new + boundary - old for old, new, size in matches if size
            for boundary in wanted if old <= boundary <= old + size}

    result, after = [], []
    offset = 0
    for passage, block, tokens in zip(text, blocks, spans, strict=True):
        indexes = sorted(cut - offset for cut in cuts if offset < cut < offset + len(tokens))
        if indexes:
            starts = [0, *(tokens[n].start() for n in indexes), len(passage)]
            result.extend(make_block(passage[left:right].strip()) for left, right in zip(starts, starts[1:]))
        else:
            result.append(block)
        after.append(len(result) - 1)
        offset += len(tokens)
    return result, after


def _literal_passages(passages):
    fields = defaultdict(list)
    for field, _, text, _ in passages:
        fields[field].extend(text.split())
    return fields


def _installed_blocks(before, incoming):
    """Match unchanged blocks in order, even when the studio's whitespace differs."""
    old = defaultdict(list)
    new = defaultdict(list)
    for field, _, text, block in before:
        old[field].append((tuple(text.split()), block))
    for field, index, text, _ in incoming:
        new[field].append((tuple(text.split()), index))
    result = {}
    for field, blocks in new.items():
        earlier = old[field]
        matches = SequenceMatcher(None, [text for text, _ in earlier], [text for text, _ in blocks],
                                  autojunk=False).get_matching_blocks()
        for src, dst, size in matches:
            for offset in range(size):
                result[field, blocks[dst + offset][1]] = earlier[src + offset][1]
    return result


def _edited_in_place(text, earlier):
    """The installed passage this one corrects: the author changed some words and left the rest."""
    words = text.split()
    best = max(((SequenceMatcher(None, old.split(), words, autojunk=False).ratio(), n, old, block)
                for n, (old, block) in enumerate(earlier)), default=None, key=lambda row: row[:2])
    return best[2:] if best and best[0] >= EDIT_IN_PLACE else None


def _passages(chapter, language, *, installed):
    prose = chapter.get('prose', {})
    for field in ('title', 'text', 'ask', 'more', 'kids', 'text_kids'):
        if field == 'kids':
            blocks = [chapter['kids']] if chapter.get('kids') else []
        elif field in prose:
            blocks = prose[field]
        elif installed or field == 'text_kids':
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


def _page_scope(page, passages, documents, *, read_record=None, include_furniture=False):
    people, sources = set(page.get('people', [])), set(text_sources(page))
    if include_furniture:
        tree = page.get('tree', {})
        people.update(tree.get('highlight', []))
        for side in ('parents', 'children'):
            people.update(node['id'] for node in tree.get(side, []) if node.get('id'))
        for field in ('facts', 'places'):
            for item in page.get(field, []):
                if isinstance(item, dict):
                    people.update(item.get('people', []))

    for key in _attached_papers(page):
        document = documents.get(key, {})
        rid = document.get('record')
        if rid:
            sources.add(rid)
        if read_record is not None:
            people.update(document.get('subjects', []))
            if rid:
                record = read_record(rid)
                if 'excerpt' in document:
                    for field in document['excerpt']:
                        people.update(record.get('field_subjects', {}).get(field, []))
                else:
                    people.update(explicit_subjects(record))
    for _, _, _, block in passages:
        people.update(block.get('people', []))
        sources.update(text_sources(block))
    if read_record is not None:
        for record in text_sources(page):
            people.update(explicit_subjects(read_record(record)))
    return people, sources


def _attached_papers(page):
    return {spec.get('doc') for part in (page, *page.get('extras', []), *page.get('variants', []))
            for spec in part.get('records', [])}


def _name_index(known):
    """Index whole given-name and surname forms, including the tree's written variants."""
    index = defaultdict(set)
    for pid, person in known.items():
        shown = person.get('namePresentation') or {}
        values = [person.get('name'), shown.get('full'), *(shown.get('byLanguage') or {}).values()]
        for row in person.get('names') or []:
            if not row:
                continue
            given, surname = row.get('given'), row.get('surname')
            values.append(row.get('display'))
            if given and surname:
                values.extend((f'{given} {surname}', f'{surname} {given}'))
        for value in values:
            if isinstance(value, str) and len(words := _WORD.findall(value.casefold())) > 1:
                index[tuple(words)].add(person.get('id', pid))
                index[words[0], words[-1]].add(person.get('id', pid))
    return index


def _authored_prose(chapter):
    cid = chapter['id']
    for field in ('title', 'kids', 'ask', 'more'):
        yield f'{cid}.{field}', chapter.get(field, '')
    for tag, value, where in chapter['flow']:
        if tag == 'T':
            yield where, value
        elif tag in {'R', 'L'} and value.get('caption'):
            yield f'{where} caption', value['caption']
    for group in ('extras', 'variants'):
        for n, box in enumerate(chapter.get(group, []), 1):
            for field in ('title', 'kids', 'more'):
                yield f'{cid}.{group}[{n}].{field}', box.get(field, '')
            for paragraph in box['text']:
                yield f'{cid}.{group}[{n}].text', paragraph


def refuse_prose_ids(feed, chapters, record_ids):
    """Report together the machine references the writer accidentally left in display prose."""
    ids = {ref for ref in record_ids if ref}
    # A short ordinary word can be an ID as well. Only a code span makes that use unambiguous.
    distinctive = {ref for ref in ids if re.search(r'[-_]|\w\d|[a-z][A-Z]', ref)
                   and not re.fullmatch(r'\d+(?:-\d+)*', ref)}
    tokens = (re.compile(r'(?<![\w-])(?:' + '|'.join(map(re.escape, sorted(distinctive, key=len, reverse=True)))
                         + r')(?![\w-])') if distinctive else None)
    findings = []
    for chapter in chapters:
        for where, text in _authored_prose(chapter):
            hit = ids.intersection(re.findall(r'\x60([^\x60\n]+)\x60', text))
            if tokens:
                hit.update(tokens.findall(text))
            if hit:
                findings.append(f'{where}: {", ".join(sorted(hit))}')
    if findings:
        raise ValueError(f'{feed}: internal record IDs in reader prose. Describe the papers in words '
                         'and keep IDs in the source fields.\n' + '\n'.join(findings))


def carry_attribution(previous, chapters, old_documents, documents, language, notes, *, declared, read_record, known_people):
    current = {page['id']: list(_passages(page, language, installed=False)) for page in chapters}
    installed = {cid: list(_passages(page, language, installed=True)) for cid, page in previous.items()}
    by_text = defaultdict(list)
    by_sentence = defaultdict(set)
    by_place = defaultdict(list)
    old_scopes = {}
    changed = set()
    for cid, page in previous.items():
        passages = installed[cid]
        old_scopes[cid] = _page_scope(page, passages, old_documents)
        if Counter(text for _, _, text, _ in passages) - Counter(
            text for _, _, text, _ in current.get(cid, [])
        ):
            changed.add(cid)
        for field, _, text, block in passages:
            by_text[text].append((cid, block))
            by_place[cid, field].append((text, block))
            if field != 'title':
                for sentence in _sentences(text):
                    if len(sentence.split()) > 1:
                        by_sentence[sentence].add(text)

    @cache
    def known():
        return known_people()

    @cache
    def canonical(ref):
        return known().get(ref, {}).get('id', ref)

    @cache
    def name_index():
        index = _name_index(known())
        return index, {len(words) for words in index}

    @cache
    def installed_people():
        # A declared strip can protect a named participant already known to the feed.
        # A homonym elsewhere in the tree need not be the person in its story.
        return {canonical(ref) for people, _ in old_scopes.values() for ref in people}

    @cache
    def named_people(text):
        index, lengths = name_index()
        people = set()
        for run in re.split(r'[^\w\s-]+', text.casefold()):
            words = _WORD.findall(run)
            for size in lengths:
                for start in range(len(words) - size + 1):
                    ids = index.get(tuple(words[start:start + size]), ())
                    if len(ids) == 1:
                        people.update(ids)
        return people

    def named_as(pid):
        person = known().get(pid, {})
        year = next((str(event['date']) for event in person.get('events') or []
                     if event.get('type') == 'birth' and event.get('date')), '')
        return ', '.join(filter(None, (person.get('name') or pid, year)))

    def origins_here(matches, cid, *, local_only):
        local = [(origin, block) for origin, block in matches if origin == cid]
        if local:
            return local
        # A sentence found on several pages does not identify a source page.
        return matches if not local_only and len({origin for origin, _ in matches}) == 1 else []

    paper = cache(read_record) if read_record is not None else None
    for page in chapters:
        cid = page['id']
        new_page = cid not in previous
        declared_people = cid in declared
        prior = previous.get(cid, {})
        same_words = _literal_passages(current[cid]) == _literal_passages(installed.get(cid, []))
        same_papers = _attached_papers(page) == _attached_papers(prior)
        kept = _installed_blocks(installed.get(cid, []), current[cid])
        # The writer's `people:` line is the page's cast: an older page under this name hands nobody down to it.
        # What a passage inherits still decides what a stranger may see of the passage.
        keep_cast = (not declared_people and same_words and same_papers and 'people' in prior
                     and set(page['people']).issubset(prior['people']))
        # A stock sentence on a new undeclared page can repeat without any passage having moved.
        local_only = new_page and not declared_people and not changed
        own_people, own_sources = _page_scope(
            page, (), documents, read_record=None if keep_cast else paper, include_furniture=new_page)
        prior_cast = set(prior.get('people', []))
        refs = {canonical(ref): ref for ref in sorted(own_people | prior_cast)}
        refs.update({canonical(ref): ref for ref in page['people']})

        def references(ids):
            return {refs.get(canonical(ref), ref) for ref in ids}

        prior_cast = references(prior_cast)
        own_people = references(own_people)
        page_people = set(page['people']) | own_people
        strangers = {}
        has_sources = bool(own_sources)

        def carry(origin, old, people, sources):
            stays = origin == cid
            old_people, old_sources = ((), ()) if stays else old_scopes[origin]
            inherited = references(old.get('people') or old_people)
            people.update(inherited)
            sources.update(text_sources(old) or (old_sources if not old.get('people') else ()))
            if not declared_people:
                page_people.update(inherited)

        for field, index, text, block in current[cid]:
            old = kept.get((field, index), {})
            if 'people' in old:
                # The installed passage is already attributed, including its alternate wording.
                block.clear()
                block.update(old)
                if not declared_people:
                    page_people.update(references(old['people']) & prior_cast)
                continue
            people, sources = references(block.get('people', [])), set(text_sources(block))
            if not declared_people:
                page_people.update(people)
            local = local_only or field == 'title' or len(text.split()) == 1
            matches = origins_here(by_text.get(text, []), cid, local_only=local)
            edited = None if matches else _edited_in_place(text, by_place[cid, field])
            if matches and matches[0][0] == cid:
                matches = [(cid, old) for before, old in by_place[cid, field] if before == text] or matches
            elif not edited:
                people.update(own_people)
                sources.update(own_sources)

            for origin, old in matches:
                carry(origin, old, people, sources)

            if not matches:
                before = ''
                if edited:
                    before, old = edited
                    carry(cid, old, people, sources)
                for sentence in _sentences(text) - _sentences(before):
                    earlier = [match for passage in by_sentence[sentence] for match in by_text[passage]]
                    for origin, old in origins_here(earlier, cid, local_only=local):
                        carry(origin, old, people, sources)
                block.pop('otherwise', None)
            if not matches or matches[0][0] != cid:
                named = named_people(text)
                if declared_people:
                    people.update(references(named & installed_people()))
                else:
                    # The tree may hold only a namesake. A page takes those its feed already knows; a living or
                    # undated bearer still closes the paragraph to strangers; the rest are named to the writer.
                    known_here = references(named & installed_people())
                    people.update(known_here)
                    page_people.update(known_here)
                    for pid in sorted(named - installed_people()):
                        if life_status(known().get(pid, {'id': pid}), {}) != 'dead':
                            people.add(pid)
                        strangers.setdefault(pid, named_as(pid))
            if len(matches) == 1:
                old = matches[0][1]
                if isinstance(old['text'], dict):
                    block['text'] = old['text']
                if field != 'kids' and old.get('otherwise'):
                    block['otherwise'] = old['otherwise']
            block['people'] = sorted(people)
            if sources:
                block['sources'] = sorted(sources)
                has_sources = True
        page['people'] = prior['people'] if keep_cast else sorted(page_people)
        if strangers := {pid: name for pid, name in strangers.items() if pid not in references(page_people)}:
            notes.append(f'{cid}: the tree has bearers of names on this page, not linked: '
                         + ', '.join(f'{name} ({pid})' for pid, name in sorted(strangers.items()))
                         + '. If one is meant, name the whole cast on people:')
        if new_page and not (page_people or has_sources):
            notes.append(f'{cid}: names no people and rests on no papers')
        elif local_only:
            notes.append(f'{cid}: uses its own page people and sources')
