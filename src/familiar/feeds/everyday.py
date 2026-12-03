"""Report ledger rows whose card is missing from the configured banks."""
import re

from familiar.instance.gate import boundary
from familiar.instance.packs import everyday_life


SEPARATOR = re.compile(r'\s*:?-{3,}:?\s*')


def rows(path):
    lines = path.read_text(encoding='utf-8-sig').splitlines()
    for line, (raw, following) in enumerate(zip(lines, [*lines[1:], '']), 1):
        if not raw.lstrip().startswith('|'):
            continue
        cells = raw.strip().strip('|').split('|', 2)
        if len(cells) != 3 or all(SEPARATOR.fullmatch(cell) for cell in cells):
            continue
        next_cells = following.strip().strip('|').split('|')
        if all(SEPARATOR.fullmatch(cell) for cell in next_cells):
            continue  # Markdown table heading.
        fact, feed, turn = (cell.strip().strip('`') for cell in cells)
        yield {'line': line, 'fact': fact, 'feed': feed, 'turn': turn}


@boundary('diagnostic')
def ledger(instance):
    path = instance.path('feeds') / 'shared-everyday.md'
    entries = list(rows(path)) if path.is_file() else []
    ids = {fact for pack in instance.packs for fact in everyday_life([pack], None, None, None, view='ids')} if entries else set()
    return {'ledger': str(path), 'checked': len(entries), 'missing': [entry for entry in entries if entry['fact'] not in ids]}
