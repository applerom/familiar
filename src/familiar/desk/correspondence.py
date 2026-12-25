# PURPOSE: Present the letters to send now, by the place they go to, the most urgent first.
import html
import json
from familiar.instance.correspondence_view import pack_position
from familiar.instance.gate import publication
from familiar.instance.writer import desk_checked

from .model import listing
from .pages import journal_date, page


STATE_ICON = {'draft': '○', 'ready': '●', 'sent': '◷', 'answered': '✓', 'closed': '✓', 'not_needed': '−'}


def checked_letters(instance):
    root = instance.path('correspondence')
    paths, names = listing(root, '*.json')
    listings = {(root, '*.json'): names}
    if not paths:
        return [], {}, listings
    inputs = {p: p.read_bytes() for p in paths}
    for raw in list(inputs.values()):
        for reply in json.loads(raw).get('replies', []):
            original = instance.local(reply['original'])
            inputs[original] = original.read_bytes()
    for key in ('versions', 'questions', 'tree_snapshot', 'contributions'):
        location = instance.path(key)
        paths, listings[location, '**/*.json'] = listing(location, '**/*.json')
        for p in paths:
            inputs[p] = p.read_bytes()
    for key in ('evidence', 'tree_metadata', 'identity_decisions'):
        p = instance.path(key)
        inputs[p] = p.read_bytes() if p.is_file() else None
    items = desk_checked(instance, 'correspondence', lambda: publication(instance, 'correspondence').data()['items'])
    return items, inputs, listings


def project(instance, w, items, *, language=None, texts=None, local_names=None):
    """The letters page; another reader language translates the family's notes, never the letter itself."""
    if not items:
        return {}
    language, texts, local_names = language or instance.source_language, texts or {}, local_names or {}
    tr = lambda value: texts.get(value.strip(), value) if isinstance(value, str) and value.strip() else value
    c = w['correspondence']
    if language != instance.source_language:
        shown = ('settles', 'title', 'why_now', 'relevance', 'recipient', 'context', 'cost_note', 'how', 'sender', 'line', 'place_label')
        # The letter keeps its own subject: the translated title never becomes the subject sent to an archive.
        items = [row | {k: tr(row.get(k)) for k in shown if k in row} | {'subject': row.get('subject') or row.get('title')}
                 | ({'pack': {k: tr(v) for k, v in row['pack'].items()}} if row.get('pack') else {})
                 | {'people': [p | {'name': local_names.get(p.get('id')) or tr(p.get('name'))} for p in row.get('people') or []]}
                 for row in items]
    e = lambda v: html.escape(str(v), quote=True)
    def text(value, cls='desk-prose'):
        return '<p class="' + cls + '">' + e(value) + '</p>' if value else ''
    def link(href, label):
        return '<a target="_blank" rel="noopener noreferrer" href="' + e(href) + '">' + e(label) + '</a>' if href else ''
    def copy_field(key, value, language=''):
        if not value:
            return ''
        return ('<div class="mail-field"><div class="mail-field-heading"><h3>' + e(c[key])
                + '</h3><button type="button" data-copy="' + key + '" aria-label="' + e(c['copy'] + ': ' + c[key]) + '">'
                + e(c['copy']) + '</button></div><div class="desk-prose" data-value="' + key
                + '" lang="' + e(language or instance.source_language) + '">' + e(value) + '</div></div>')

    def detail(row, identity):
        state = row['state']
        subject = row['subject'] or row['title']
        content = '<div class="mail-detail" id="letter-' + identity + '" hidden><h2 tabindex="-1">' + e(subject) + '</h2>'
        to = link(row['destination_link'], row['recipient']) or e(row['recipient'])
        content += '<p class="mail-where">' + e(c['to']) + ': ' + to + '</p>'
        content += copy_field('letter', row['text'], row['language'])
        content += text(row['how'] and c['how'] + ': ' + row['how'], 'mail-meta')
        if not row['destination_link']:
            content += copy_field('destination', row['destination'])
        if row['kind'] in {'archive', 'society'} or row['destination_link'].startswith('mailto:'):
            content += copy_field('subject', subject)
        content += text(row['context'] and c['about'] + ': ' + row['context'], 'mail-meta')
        content += text(row['relevance'], 'mail-relevance') + text(row['cost_note'], 'mail-meta')
        content += text(c['sender'] + ': ' + row['sender'], 'mail-meta')
        content += '<p class="mail-meta" data-sent-info data-sender="' + e(row['sender']) + '"' + (' hidden' if not row['sent_by'] else '') + '>' + e(c['sent_info'].format(by=row['sent_by'], at=journal_date(row['sent_at'][:10], instance) if row['sent_at'] else '')) + '</p>'
        content += '<button type="button" data-sent' + ('' if state == 'ready' else ' hidden') + '>' + e(c['sent']) + '</button>'
        content += '<div data-follow' + ('' if state in {'sent', 'answered', 'closed'} else ' hidden') + '>' + (link(row['follow_up'], c['follow_up']) or text(c['follow_up_own'], 'mail-meta')) + '</div><div data-replies>'
        for reply in row['replies']:
            content += '<div class="mail-reply" data-feedback="' + e(reply['feedback']) + '">' + text(reply['by'] + ' · ' + reply['at'][:10], 'mail-meta') + text(reply['text']) + '<h3>' + e(c['meaning']) + '</h3>' + text(reply['meaning'] or c['pending_meaning']) + '</div>'
        content += '</div><form data-reply' + ('' if state in {'sent', 'answered'} else ' hidden') + '><label>' + e(c['reply']) + '<textarea rows="5" maxlength="6000" required></textarea></label><button type="submit">' + e(c['save_reply']) + '</button></form>'
        content += '<button type="button" data-remark' + ('' if state in {'answered', 'closed'} else ' hidden') + '>' + e(w['remark']) + '</button><p role="status" aria-live="polite"></p></div>'
        return content

    def card(row):
        identity, state = e(row['id']), row['state']
        status = ('<span class="mail-state" data-status="' + e(state) + '">'
                  '<span data-state-icon aria-hidden="true">' + STATE_ICON[state] + '</span> '
                  '<span data-state-label>' + e(c['state_' + state]) + '</span></span>')
        title = row['pack']['title'] if pack_position(row) else row['title']
        return ('<article class="mail-item" id="document-' + identity + '" data-state="' + e(state)
                + '" data-priority="' + str(row['priority']) + '" data-sender="' + e(row['sender'])
                + '" data-line="' + e(row['line']) + '"><button class="mail-row" type="button" data-letter="' + identity
                + '" aria-expanded="false" aria-controls="letter-' + identity + '"><strong>' + e(title)
                + '</strong><span class="mail-to">' + e(row['recipient']) + '</span>' + status + '</button>'
                + detail(row, identity) + '</article>')

    def places(rows):
        """Letters of one place stay together; places follow their most urgent letter."""
        found = {}
        for row in rows:
            found.setdefault((row['place'], row['place_key']), []).append(row)
        sections = {}
        for (kind, _), letters in found.items():
            sections.setdefault(kind, []).append(letters)
        content = ''
        for kind, groups in sections.items():
            total = sum(map(len, groups))
            # The page opens as one line per kind of place, the most urgent first; a tap opens one.
            content += ('<details class="mail-section" data-place="' + e(kind) + '"' + (' open' if len(sections) == 1 else '') + '><summary><h2>'
                        + e(c['place_' + kind]) + '</h2><span class="mail-count">' + str(total) + '</span></summary>')
            for letters in groups:
                if len(letters) > 1:
                    # The place is named by what its letters say most often; a bare address only when none names it.
                    labels = [row['place_label'] for row in letters]
                    label = max(labels, key=lambda v: (labels.count(v) * ('/' not in v), labels.count(v)))
                    content += ('<section class="mail-place"><h3><span>' + e(label)
                                + '</span><span class="mail-count">' + str(len(letters)) + '</span></h3>'
                                + ''.join(map(card, letters)) + '</section>')
                else:
                    content += ''.join(map(card, letters))
            content += '</details>'
        return content

    def folded(key, rows):
        if not rows:
            return ''
        return ('<details class="mail-folded"><summary><h2>' + e(c[key]) + '</h2><span class="mail-count">'
                + str(len(rows)) + '</span></summary>' + ''.join(map(card, rows)) + '</details>')

    now = [row for row in items if row['state'] == 'ready' and not row['shelved']]
    choices = ''
    for key, label in (('sender', c['sender']), ('line', c['line'])):
        values = sorted({row[key] for row in now if row[key]}, key=str.casefold)
        if len(values) > 1:
            choices += ('<label>' + e(label) + '<select data-filter="' + key + '"><option value="">' + e(c['everyone'])
                        + '</option>' + ''.join('<option>' + e(v) + '</option>' for v in values) + '</select></label>')
    content = '<div class="mailbox"><div class="mail-list">'
    content += ('<div class="mail-filters">' + choices + '</div>' if choices else '')
    content += places(now) if now else '<p class="mail-now-empty">' + e(c['empty_ready']) + '</p>'
    content += folded('drafts', [row for row in items if row['state'] == 'draft' and not row['shelved']])
    content += folded('sent_letters', [row for row in items if row['state'] in {'sent', 'answered'}])
    content += folded('shelved', [row for row in items if row['shelved'] and row['state'] not in {'sent', 'answered'}])
    content += '</div><aside class="mail-pane" aria-label="' + e(c['letter']) + '"></aside></div>'
    content += '<script defer src="/desk/correspondence.js"></script><link rel="stylesheet" href="/desk/correspondence.css">'
    name = 'desk/correspondence.html' if language == instance.source_language else f'desk/correspondence.{language}.html'
    return {name: page(c['title'], content, language)}
