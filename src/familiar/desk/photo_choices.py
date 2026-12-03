# START_MODULE_CONTRACT: MOD-PHOTO-CHOICES
# PURPOSE: Read the latest signed choice about improving someone's family photographs.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - the sender is a signed person, a keeper recording their word or the shared entry bound to the subject [review: engine lead]
# - the choice is a private inbox envelope and never a public disclosure permission [review: engine lead]
# CHANGES_WITH:
# - MOD-DESK-FEEDBACK
# - MOD-PHOTO-RESTORATIONS
# :END_MODULE_CONTRACT
import json
from datetime import datetime


PHOTO_CHOICE = 'photo_choice'


def choice_capacity(subject, sender):
    if not isinstance(subject, str) or not subject or not isinstance(sender, dict) or not sender.get('username'):
        return None
    if sender == shared_choice_sender(subject):
        return 'self'
    role = sender.get('role')
    if role in {'owner', 'reader'} and sender.get('sub') and sender.get('person') == subject:
        return 'self'
    if role == 'owner' and (sender.get('sub') or sender.get('loopback') is True):
        return 'by_word'
    return None


def shared_choice_sender(person):
    return {'username': 'shared entry bound to ' + person, 'person': person, 'shared_entry': True}


def choice_allowed(data, sender):
    mode = choice_capacity(data.get('subject'), sender)
    return (mode is not None and data.get('photo_choice_mode') == mode
            and type(data.get('photo_choice_allowed')) is bool and 'files' not in data)


def choice_state(rows, canonical=None):
    latest = {}
    for row in rows:
        if row.get('kind') != PHOTO_CHOICE or not choice_allowed(row, row.get('sender')):
            continue
        try:
            at = datetime.fromisoformat(row['received_at'])
            if at.tzinfo is None:
                continue
            order = at, row['id']
        except (KeyError, TypeError, ValueError):
            continue
        person = row['subject']
        if canonical is not None:
            person = canonical.get(person, person)
        if person not in latest or order > latest[person][0]:
            latest[person] = (order, {'allowed': row['photo_choice_allowed'], 'at': row['received_at'],
                                     'by': row['sender']['username'], 'mode': row['photo_choice_mode']})
    return {person: choice for person, (_, choice) in latest.items()}


def choice_files(inbox):
    """Select only photo choices as private display dependencies."""
    found = {}
    for path in inbox.glob('*.json'):
        try:
            raw = path.read_bytes()
            if b'photo_choice' not in raw:
                continue
            row = json.loads(raw)
            if isinstance(row, dict) and row.get('kind') == PHOTO_CHOICE:
                found[path] = row
        except (FileNotFoundError, ValueError):
            continue
    return found


def choice_inbox(instance):
    return getattr(instance, '_photo_choice_inbox', instance._inside('family/feedback/inbox'))


def inbox_stamp(inbox):
    try:
        stat = inbox.stat()
    except FileNotFoundError:
        return None
    return stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino
