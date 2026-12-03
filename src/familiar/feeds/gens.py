"""Read-only advice on the line of generations above each chapter."""
from .builder import read
from .service import folders


def inventory(instance, feed=None):
    """Per feed: the declared line and the chapters that show none; a host reads it as advice, not a gate."""
    for folder in folders(instance, feed):
        meta = read(folder / 'feed.json', {})
        chapters = read(folder / 'chapters.json', [])
        gens = meta.get('gens', [])
        missing = [c.get('id') for c in chapters if not c.get('gen')]
        outside = [c.get('id') for c in chapters if c.get('gen') and not c['gen'].get('at')]
        row = {'feed': folder.name, 'generations': len(gens),
               'chapters': len(chapters), 'without-line': missing, 'outside-generations': outside}
        if not gens:
            row['advice'] = 'declare the clan under "## Generations" in studio/plan.md and "gen:" in each chapter strip'
        elif missing:
            row['advice'] = ('give these chapters "gen: at=..."; a surname page or a chapter of the whole land '
                             'takes "gen: at=-" and shows the line with nothing lit')
        yield row
