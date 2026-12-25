# START_MODULE_CONTRACT: MOD-PHOTO-CHOICES
# PURPOSE: Read signed choices about improving photographs and sharing historical branches.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - the sender is a signed person, a keeper recording their word or the shared entry bound to the subject [review: engine lead]
# - the private research share envelope defaults to off and applies only to historical people, excluding the living [review: engine lead]
# CHANGES_WITH:
# - MOD-DESK-FEEDBACK
# - MOD-PHOTO-RESTORATIONS
# :END_MODULE_CONTRACT
import json
import uuid
from datetime import datetime


PHOTO_CHOICE = 'photo_choice'
RESEARCH_SHARE = 'research_share'
GUEST_MEDIA = 'guest_media'
CHOICE_KINDS = {PHOTO_CHOICE, RESEARCH_SHARE, GUEST_MEDIA}
RESEARCH_SHARE_FIELDS = {'id', 'kind', 'text', 'page', 'subject', 'research_share_mode',
                         'research_share_allowed', 'research_share_years'}


def choice_capacity(subject, sender, *, kind=PHOTO_CHOICE):
    if not isinstance(subject, str) or not subject or not isinstance(sender, dict) or not sender.get('username'):
        return None
    if kind != GUEST_MEDIA and sender == shared_choice_sender(subject):
        return 'self'
    role = sender.get('role')
    roles = {'owner'} if kind != PHOTO_CHOICE else {'owner', 'reader'}
    if role in roles and sender.get('sub') and sender.get('person') == subject:
        return 'self'
    if role == 'owner' and (sender.get('sub') or sender.get('loopback') is True):
        return 'by_word'
    return None


def shared_choice_sender(person):
    return {'username': 'shared entry bound to ' + person, 'person': person, 'shared_entry': True}


def choice_allowed(data, sender):
    kind = data['kind']
    mode = choice_capacity(data.get('subject'), sender, kind=kind)
    return (mode is not None and data.get(kind + '_mode') == mode
            and type(data.get(kind + '_allowed')) is bool and 'files' not in data
            and (kind != RESEARCH_SHARE or isinstance(sender['username'], str) and valid_share_years(data)))


def valid_share_years(data):
    years = data.get('research_share_years', 75)
    return type(years) is int and years in (75, 100)


def research_share_payload(data):
    if set(data) - RESEARCH_SHARE_FIELDS or not valid_share_years(data):
        raise ValueError('invalid_feedback')
    data.setdefault('research_share_years', 75)


def choice_conflict(previous, data):
    kind = data['kind']
    keys = ('kind', 'subject', 'sender', kind + '_mode', kind + '_allowed')
    if kind == RESEARCH_SHARE:
        keys += ('research_share_years',)
    return any(previous.get(key) != data.get(key) for key in keys)


def latest_choices(rows, canonical, kind):
    latest = {}
    for row in rows:
        if not isinstance(row, dict) or row.get('kind') != kind or not choice_allowed(row, row.get('sender')):
            continue
        try:
            at = datetime.fromisoformat(row['received_at'])
            if at.tzinfo is None:
                continue
            order = at, row['id']
            if kind != PHOTO_CHOICE and str(uuid.UUID(row['id'])) != row['id']:
                continue
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
        person = row['subject']
        if canonical is not None:
            person = canonical.get(person, person)
        if person not in latest or order > latest[person][0]:
            choice = {'allowed': row[kind + '_allowed'], 'at': row['received_at'],
                      'by': row['sender']['username'], 'mode': row[kind + '_mode']}
            if kind == RESEARCH_SHARE:
                choice['years'] = row.get('research_share_years', 75)
            latest[person] = order, choice
    return latest


def choice_state(rows, canonical=None, *, kind=PHOTO_CHOICE):
    return {person: choice for person, (_, choice) in latest_choices(rows, canonical, kind).items()}


def family_choice(rows, canonical=None, *, kind=RESEARCH_SHARE):
    choices = latest_choices(rows, canonical, kind)
    return max(choices.values(), key=lambda entry: entry[0])[1] if choices else None


def research_share_consent(inbox):
    """Current family-wide research sharing decision from the private inbox."""
    return family_choice(choice_files(inbox, kind=RESEARCH_SHARE).values()) or {
        'allowed': False, 'years': 100, 'at': '', 'by': '', 'mode': ''}


def guest_media_allowed(instance):
    """One owner decision for signed-in guests, independent of public research sharing."""
    inbox = instance._inside('family/feedback/inbox')
    choice = family_choice(choice_files(inbox, kind=GUEST_MEDIA).values(), kind=GUEST_MEDIA)
    return choice is None or choice['allowed']


def choice_files(inbox, *, kind=PHOTO_CHOICE):
    """Select only envelopes of the requested choice kind."""
    found = {}
    marker = kind.encode('ascii')
    for path in inbox.glob('*.json'):
        try:
            raw = path.read_bytes()
            if marker not in raw:
                continue
            row = json.loads(raw)
            if isinstance(row, dict) and row.get('kind') == kind:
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
