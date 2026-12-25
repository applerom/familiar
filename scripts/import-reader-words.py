"""Import editor TSV columns by semantic slot. Never ship locations, notes or CLI diagnostics."""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def write(path, data):
    lines = [json.dumps(key, ensure_ascii=False) + ': ' + json.dumps(value, ensure_ascii=False)
             for key, value in sorted(data.items())]
    (ROOT / path).write_text('{\n  ' + ',\n  '.join(lines) + '\n}\n', encoding='utf-8', newline='\n')


# A few functions have several literals in the same slot. Give the ordered
# rows stable names in the shipped catalogues instead of keeping line numbers.
SLOTS = {
    'session.inline': ('nav_access', 'nav_logout'),
    'desk.choiceSettings': ('choice_saving', 'choice_saved', 'choice_pending', 'choice_reload', 'choice_failed'),
    'desk.choiceSettings.choiceText': ('choice_off', 'choice_older', 'choice_on'),
    'desk.choiceSettings.load': ('choice_loading', 'choice_error'),
    'desk.choiceSettings.show': ('choice_default', 'choice_archive'),
    'desk.choiceSettings.show.by': ('choice_shared',),
    'desk.choiceSettings.show.source': ('choice_reported',),
    'desk.deskSettings': ('choice_link', 'settings_error'),
    'desk.open': ('draft_preview',),
    'reader-profile.loadProfile': ('unavailable', 'invalid'),
    'reader-profile.loadReader': ('data', 'changed', 'data', 'graph'),
    'reader-root.ReaderRoot': ('host', 'loading'),
}


def main(source, languages):
    reader, desk, counts = {}, {}, Counter()
    with Path(source).open(encoding='utf-8-sig', newline='') as file:
        for row in csv.DictReader(file, delimiter='\t'):
            location, _, key = row['location'].partition(' | ')
            values = {lang: row[lang].replace('\\n', '\n') for lang in languages if row.get(lang)}
            module = Path(location.partition(':')[0]).stem
            slot = module + '.' + key
            if slot in SLOTS:
                name = SLOTS[slot][counts[slot]]
                counts[slot] += 1
                if values and module in ('desk', 'session'):
                    desk[name] = {lang: text.replace('${years}', '{years}') for lang, text in values.items()}
                elif values:
                    reader['errors.' + name] = values
                continue
            if not values:
                continue
            if module == 'desk' and key.startswith('paperWords['):
                desk['paper_action_' + key[11:-1]] = values
                continue
            if 'kinship.json' in location:
                slot = 'kinship.' + key
            elif 'pack.toml' in location and key.startswith('desk.'):
                desk[key[5:]] = values
                continue
            elif key.startswith('guest_shell.') or key == 'nav_settings':
                desk[key] = values
                continue
            elif location.startswith('reader-src/app/'):
                if slot == 'feed.PAIR_WORDS.check':
                    values = {lang: text.replace('${n.', '{') for lang, text in values.items()}
                if module == 'flax-words' and slot in reader:
                    slot += 'More'
                if module == 'model' and not key.startswith(('WORDS.', 'agree.', 'MAYBE')):
                    continue
                if module == 'guest-kin' and not key.startswith(('words.', 'familyPaper', 'GuestKin.relation')):
                    continue
                if key.startswith(('load', 'ReaderRoot', 'NAMES.', 'Coverage.', 'Families.count', 'Ruler',
                                   'FeedViewer', 'FeedCovers.', 'PanoViewer')):
                    continue
            else:
                continue
            if not re.search(r'\$\{', str(values)):
                reader[slot] = values
    write('reader-src/app/words.json', reader)
    write('src/familiar/desk/reader-words.json', desk)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2:] or ['be', 'uk', 'pl'])
