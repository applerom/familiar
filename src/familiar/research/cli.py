# START_MODULE_CONTRACT: MOD-RESEARCH-CLI
# PURPOSE: Expose research forms, amendment proposals, what a saved record touches at home, search forms by key, the identity score, source coverage, line plans, the search map, the access ledger, offline replay, and research delivery.
# PRD_REF: docs/PRD.md#FORMS
# INVARIANTS:
# - only a private, nonblind packet can open the household lookup [review: engine lead]
# - packet failures return an error without writing family data [review: engine lead]
# - replay refusals explain permission and region recipe requirements without a traceback [review: engine lead]
# - journal migration is a dry run unless --apply; coverage reads files only and stores JSON only with --save [review: engine lead]
# - workshop filing and restoration use the validated family contribution writer [review: engine lead]
# - declaring a read import requires a locator and literal act reading [review: engine lead]
# CHANGES_WITH:
# - docs/PRD.md#FORMS
# - MOD-SOURCE-SEARCH
# - MOD-SEARCH-LEDGER
# - MOD-RESEARCH-COVERAGE
# - MOD-MATCH-SCORE
# - MOD-RESEARCH-CIRCLE
# - MOD-SEARCH-MAP
# - MOD-RESEARCH-TOUCHES
# - MOD-ACCESS-LEDGER
# :END_MODULE_CONTRACT
import json
import sys
from pathlib import Path

from familiar.instance.model import Instance

from .packet import packet


def register(commands):
    from .access_ledger import STATES
    parser = commands.add_parser('research')
    actions = parser.add_subparsers(dest='action', required=True)
    template = actions.add_parser('form')
    template.add_argument('name', help='memory.toml, paper.toml or a JSON form: search-request, capture, documents, chapters, evidence (JSON suffix optional)')
    template.set_defaults(run=print_form)
    review = actions.add_parser('validate-review')
    review.add_argument('input', type=Path)
    vocabulary = actions.add_parser('vocabulary')
    vocabulary.set_defaults(run=print_vocabulary)
    contribution = actions.add_parser('contribute', help='Apply a sourced contribution or documentary decision JSON')
    contribution.add_argument('input', type=Path)
    workshop = actions.add_parser('workshop-note', help='Archive a workshop note from a card by its exact label')
    workshop.add_argument('person', nargs='?')
    workshop.add_argument('label', nargs='?')
    workshop.add_argument('--text', help='Exact text when the label matches several facts')
    workshop.add_argument('--batch', type=Path, help='JSON array of person, label and optional exact text')
    restore = actions.add_parser('restore-workshop-note', help='Undo a workshop filing by its returned contribution path')
    restore.add_argument('file', type=Path)
    for action in (workshop, restore):
        action.add_argument('--author', required=True)
        action.add_argument('--reason', required=True)
        action.set_defaults(run=deliver)
    doc = actions.add_parser('document',
        help='Save a literal corpus record and cut-outs, or a batch in one transaction')
    doc.add_argument('input', type=Path, help='JSON document form or nonempty array of forms (all or none)')
    doc.add_argument('--author', required=True)
    touch = actions.add_parser('touches', help='What a saved record touches at home: earlier records of the yard, open questions, the same names there')
    touch.add_argument('record', nargs='+', help='Record ID or its file')
    touch.add_argument('-n', type=int, default=5, help='Lines per group (default 5)')
    touch.set_defaults(run=run_touches)
    original = actions.add_parser('record-from-source', help='Register an original act already read from an imported source')
    original.add_argument('source', help='Existing imported source ID')
    original.add_argument('--id', required=True, help='New corpus record and documentary source ID')
    original.add_argument('--author', required=True)
    original.add_argument('--subject', action='append', required=True, help='Working person ID named in the act; repeat for each subject')
    original.add_argument('--locator', required=True, help='Exact entry, page or folio of the original')
    original.add_argument('--reading', required=True, help='Literal reading from the original act')
    original.add_argument('--language', action='append', default=[], help='Language tag as read; repeat for each language')
    original.add_argument('--acts', type=Path, help='JSON array of structured acts from this original')
    original.set_defaults(run=deliver)
    replay = actions.add_parser('replay', help='Replay a local captured response; no network access')
    replay.add_argument('--request', required=True, type=Path)
    replay.add_argument('--capture', required=True, type=Path)
    replay.add_argument('--allow-replay', action='store_true', help='Explicit host permission for this family replay')
    command = actions.add_parser('packet', help='Assemble an internal research packet',
                                 description='Internal research only. The packet can contain private family evidence.')
    selection = command.add_mutually_exclusive_group(required=True)
    selection.add_argument('--case')
    selection.add_argument('--people', nargs='+')
    command.add_argument('--mode', choices=['owner', 'second-look'], default='owner')
    command.add_argument('--stage', choices=['evidence', 'argument'], default='evidence')
    command.add_argument('--kin-only', action='store_true', help='Short working household and alternatives, without a family verdict')
    command.add_argument('--max-chars', type=int, help='Character budget including metadata (default 24000, household 5000)')
    command.add_argument('--json', action='store_true')
    card = actions.add_parser('person', help='One screen about a person: who, the leading version, the papers with their addresses, what is open; --wide for the long tail')
    card.add_argument('person', help='Exact tree ID or a name, including a person absent from the tree')
    card.add_argument('--alias', action='append', default=[], help='Additional recorded spelling; repeatable')
    card.add_argument('--relative', action='append', default=[], help='Tree ID to search as a candidate relative; does not assert kinship')
    card.add_argument('--catalog', type=Path, help='Read-only trial of a TOML research.person_card configuration')
    card.add_argument('--said', action='store_true', help='Only what the family itself said about this person, as plain text')
    card.add_argument('--wide', action='store_true', help='The long tail as JSON: relatives, namesakes and every surname hit in the declared collections; slow')
    card.add_argument('--papers', action='store_true', help='Every recorded question and every cited paper of the short card')
    card.add_argument('--max-chars', type=int, default=800000)
    card.add_argument('--inline', action='store_true', help='Repeat literal data values instead of sharing them within the card')
    card.add_argument('--full', action='store_true', help='Include literal bodies and import envelopes instead of the compact reading card')
    card.add_argument('--observation', type=int, help='Read one overview row by its zero-based index, with literal body and original locators')
    migrate = actions.add_parser('migrate-searches', help='One-time: add people, catalogue source and parsed executor to old search journal rows (dry run unless --apply)')
    migrate.add_argument('--apply', action='store_true', help='Write the migrated journals through the family writer')
    migrate.add_argument('--executors', metavar='FILE', help='JSON map of executor labels or prefixes to recorded model and effort')
    migrate.add_argument('--legacy', action='append', metavar='PATH', help='Legacy SEARCHES*.jsonl file or directory inside the family (default: research/team)')
    cover = actions.add_parser('coverage', help='Searches, read records and remaining gaps by person, source or family line')
    cover.add_argument('--person', help='One person: every source with dates and executors')
    cover.add_argument('--family', action='store_true', help='The whole person-by-source matrix')
    cover.add_argument('--recheck', nargs='?', type=int, const=15, metavar='N', help='The N most useful cells to look at again (default 15)')
    cover.add_argument('--line', help='One surname line or its starting person ID; also filters --recheck')
    cover.add_argument('--lines', action='store_true', help='Ancestral chains, open questions and coverage gaps by surname line')
    cover.add_argument('--json', action='store_true', help='JSON instead of markdown')
    cover.add_argument('--save', action='store_true', help='Also store the matrix and full queue in coverage.json in the instance state directory')
    plan = actions.add_parser('plan', help='Research approaches and next step for each family line')
    plan.add_argument('--line', help='Surname line or its starting person ID')
    plan.add_argument('--json', action='store_true', help='JSON instead of markdown')
    plan.set_defaults(run=run_plan)
    for action, help_text, argument in (
        ('life-dossier', 'Questions by kind of fate and source classes by land', '--kind'),
        ('fate-plays', 'Fate by play: where it applies and whether it ran', '--feed'),
        ('frontier', 'Missing page reasons, life dossiers and full-paper readings', '--feed'),
        ('fact-joins', 'Lay one person’s readings side by side before editing or a merge', 'person'),
        ('brief-check', 'Advise on the question a research brief answers', 'input'),
    ):
        command = actions.add_parser(action, help=help_text)
        command.add_argument(argument, **({'type': Path} if argument == 'input' else {}))
        if action == 'brief-check':
            command.add_argument('--feed')
        command.add_argument('--json', action='store_true')
        command.set_defaults(run=run_life)
    smap = actions.add_parser('map', help='The search map: record series year by year, name bases, and the empty cells ranked')
    smap.add_argument('--line', help='Surname line or its starting person ID')
    smap.add_argument('--json', action='store_true', help='JSON instead of markdown')
    smap.set_defaults(run=run_map)
    step = actions.add_parser('next', help='What to ask next for a line: questions about the people at its open joint, each with its reason and command')
    step.add_argument('--line', help='Surname line or its starting person ID; default: every line the family works on')
    step.add_argument('-n', type=int, default=5, help='Questions per line (default 5)')
    step.add_argument('--again', action='store_true', help='Every zero a mended source has voided, for the whole family')
    step.add_argument('--json', action='store_true', help='JSON instead of text')
    step.set_defaults(run=run_next)
    access = actions.add_parser('access', help='The access ledger: which books of a place exist, read or not, and how to reach them')
    access.add_argument('--line', help='Only places that name this surname line')
    access.add_argument('--place')
    access.add_argument('--order', action='store_true', help='The reading-room order list')
    access.add_argument('--json', action='store_true', help='JSON instead of markdown')
    access.add_argument('--markdown', action='store_true', help='The whole ledger as one page: every row with its verdict, copies to order, the reading-room list')
    access.add_argument('--save', action='store_true', help='With --markdown: write it beside the ledger (ACCESS.md); every later verdict renews it')
    access.set_defaults(run=run_access)
    commands = access.add_subparsers(dest='verdict')
    reconcile = commands.add_parser('reconcile', help='Carry edits from ACCESS.md into the ledger and renew the lists')
    reconcile.add_argument('--file', type=Path, help='Proposed access.json for rows whose structured fields must be supplied')
    reconcile.set_defaults(run=run_access_reconcile)
    words = commands.add_parser('note', help='Words around the rows: the header, a section, a place or the reading-room list')
    words.add_argument('text', nargs='?', help='The words, or a JSON row by language; empty text removes them')
    words.add_argument('--file', type=Path, help='Read the words from a UTF-8 file')
    words.add_argument('--place', help='Words about this place; with --section also files it there')
    words.add_argument('--section', help='Title of a section of the print')
    words.add_argument('--room', action='store_true', help='Words above the reading-room list')
    words.add_argument('--title', help='Title of the page, or of the place in the print')
    words.set_defaults(run=run_access_note)
    verdict = commands.add_parser('record', help='Record one verdict: without --id always a new row, with --id only the given fields of that row change. Words may be a JSON row by language')
    verdict.add_argument('--id', help='Row to change, as research access prints it')
    verdict.add_argument('--place', help='Village or parish')
    verdict.add_argument('--line', action='append', default=[], help='Surname line of the place; repeatable')
    verdict.add_argument('--kind', help='parish, revision, census, household, estate, civil, tax, voters, commission ... or your own word')
    verdict.add_argument('--state', choices=STATES, help='home: opens from home; copy: the archive sells a copy remotely; room: reading room only; letter: the archive answers letters; '
                         'known: exists, is unread and access has not been established; '
                         'unknown: not settled where it is; read; none: lost, or this holder has none')
    for name, text in (('title', 'What it is, if the kind is not enough'), ('years', '"1860-1918" or "1816; 1858"'),
                       ('holder', 'Archive'), ('reference', 'Call number'), ('online', 'Where it opens from home'),
                       ('unit', 'What --read counts: pages, years'), ('coverage', 'Coverage in words when one count would not describe it'),
                       ('price', 'What a copy costs'),
                       ('needs', 'What is missing to order it, e.g. the sheet numbers of the village'), ('letter', 'Correspondence ID'),
                       ('look-for', 'What to look for in the reading room'), ('report', 'File of the verdict'), ('note', 'Note')):
        verdict.add_argument('--' + name, help=text)
    for name in ('read', 'of', 'order'):
        verdict.add_argument('--' + name, type=int)
    verdict.add_argument('--doubtful', action='store_true', default=None, help='Not sure the book holds our place: it neither opens nor closes the road')
    verdict.add_argument('--by', required=True, help='Who gave the verdict')
    verdict.add_argument('--at', help='Date YYYY-MM-DD (default today)')
    verdict.set_defaults(run=run_access_record)
    from familiar.tree.amendments import FIELDS
    amend = actions.add_parser('amend', help='Keep a proposed amendment beside a family statement or a document reading; the original is not touched')
    amend.add_argument('--id', help='Name of the proposal (default PERSON-FIELD); an existing one is restated')
    amend.add_argument('--person', required=True, help='Tree ID')
    amend.add_argument('--field', required=True, choices=FIELDS)
    amend.add_argument('--original', required=True, help='What was told or read, literally')
    amend.add_argument('--of', required=True, help='Memory item or record that says so')
    amend.add_argument('--value', required=True, help='What we propose instead')
    amend.add_argument('--weight', required=True, type=float, help='From 0.5 the card tells it')
    amend.add_argument('--basis', required=True, help='Why, in words the family reads: the stone, the act, a later word')
    amend.add_argument('--source', action='append', default=[], help='Record or memory item of the basis; repeatable')
    amend.add_argument('--by', required=True, help='Who proposes')
    amend.add_argument('--report', help='File of the argument')
    amend.add_argument('--state', choices=('proposed', 'confirmed', 'declined'), help='Decided outside the site')
    amend.set_defaults(run=run_amend)
    forms = actions.add_parser('forms', help='Search forms of names or places: dictionary forms, then forms the family wrote that share the key (suggestions)')
    forms.add_argument('words', nargs='+')
    forms.add_argument('--kind', choices=['surname', 'place', 'given_name'], default='surname')
    forms.add_argument('--year', type=int)
    forms.add_argument('--json', action='store_true')
    forms.set_defaults(run=run_forms)
    match = actions.add_parser('compare', help='Score one person or two: {"a", "b"} or {"target", "candidates"}, optional "pool"; never merges')
    match.add_argument('input', type=Path)
    match.add_argument('--json', action='store_true')
    match.set_defaults(run=run_compare)
    circle = actions.add_parser('circle', help='Private household research from the people named in read acts')
    focus = circle.add_mutually_exclusive_group(required=True)
    focus.add_argument('--person', help='Tree person ID')
    focus.add_argument('--couple', nargs=2, metavar=('PARENT', 'PARENT'), help='Two tree IDs or full names as read')
    focus.add_argument('--surname', help='Surname as read, with --place')
    focus.add_argument('--act', help='Rank households for a baptism at RECORD[:INDEX] (one-based)')
    focus.add_argument('--rates', action='store_true', help='Measure the signs from read acts for a place or the family')
    circle.add_argument('--place', help='Place as read')
    circle.add_argument('--predict', type=int, metavar='YEAR', help='Predict godparent surnames for a missing baptism of this couple')
    circle.add_argument('--window', type=int, default=15, metavar='YEARS', help='Comparison window for ranking, prediction or rates')
    circle.add_argument('--past-only', action='store_true', help='Rank using strictly earlier years only')
    circle.add_argument('--exclude-surname', action='append', default=[], help='Ignore this surname in ranking or rates; repeatable')
    circle.add_argument('--json', action='store_true')
    circle.set_defaults(run=run_circle)
    parser.set_defaults(run=run)
    migrate.set_defaults(run=run_migrate)
    cover.set_defaults(run=run_coverage)
    template.set_defaults(run=print_form)
    review.set_defaults(run=validate_review)
    card.set_defaults(run=run_person)
    contribution.set_defaults(run=deliver)
    doc.set_defaults(run=deliver)
    replay.set_defaults(run=run_replay)


def run_replay(args):
    from .search_host import SingleFamilyHost
    from .source_search import search
    try:
        if not args.allow_replay:
            raise ValueError('Повтор не разрешён: добавьте --allow-replay после разрешения хозяина для этой семьи.')
        instance = Instance(args.root)
        request = json.loads(args.request.read_text(encoding='utf-8-sig'))
        capture = json.loads(args.capture.read_text(encoding='utf-8-sig'))
        if not isinstance(request, dict) or not isinstance(capture, dict):
            raise TypeError('Запрос и захват должны быть JSON-объектами; примеры: research form search-request и research form capture.')
        request.pop('_about', None)
        host = SingleFamilyHost(instance.id, lambda url: capture, allow=True)
        print(json.dumps(search(instance, host=host, **request), ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research replay: {exc}', file=sys.stderr)
        return 1


def run_migrate(args):
    from .search_ledger import migrate
    try:
        print(json.dumps(migrate(Instance(args.root), apply=args.apply, executors=args.executors, legacy=args.legacy), ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research migrate-searches: {exc}', file=sys.stderr)
        return 1


def run_coverage(args):
    from .coverage import coverage
    try:
        if args.line is not None and (args.lines or args.person or args.family):
            raise ValueError('--line cannot be combined with --lines, --person or --family')
        data, text = coverage(Instance(args.root), person=args.person, queue=args.recheck, lines=args.lines, save=args.save,
                              line=args.line, family=args.family)
        print(json.dumps(data, ensure_ascii=False, indent=1) if args.json else text)
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research coverage: {exc}', file=sys.stderr)
        return 1


def run_forms(args):
    from .search_variants import forms
    try:
        data = forms(Instance(args.root), args.words, args.kind, args.year)
        if args.json:
            print(json.dumps(data, ensure_ascii=False, indent=1))
        for word, rows in ({} if args.json else data).items():
            table = [r['text'] for r in rows if r['via'] in {'word', 'dictionary'}]
            print(f"{word}: {', '.join(table)}")
            if clan := [r['text'] for r in rows if r['via'] == 'clan']:
                print(f"  by clan decision {next(r['from'] for r in rows if r['via'] == 'clan')}: {', '.join(clan)}")
            for r in rows:
                if r['via'] == 'key':
                    print(f"  by key ({r['key']}, {r['from']}): {r['text']}")
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research forms: {exc}', file=sys.stderr)
        return 1


def run_compare(args):
    from .match_score import compare, rank
    try:
        data = json.loads(args.input.read_text(encoding='utf-8-sig'))
        instance = Instance(args.root)
        result = (rank(instance, data['target'], data['candidates'], data.get('pool')) if 'target' in data else
                  compare(instance, data['a'], data['b'], data.get('pool')))
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=1))
        elif 'target' in data:
            for row in result['candidates']:
                print(f"{row['id']}: share {row['share']:.3f}, weight {row['weight']:.3f}; {row['words']}")
            print(f"unseen: {result['unseen']['count']} men of the pool {result['pool']}, share {result['unseen']['share']:.3f}")
        else:
            print(f"weight {result['weight']:.3f} among {result['pool']} ({result['pool_basis']}); {result['words']}")
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research compare: {exc}', file=sys.stderr)
        return 1


def run_circle(args):
    from familiar.instance.root import RootNotFound
    from .circle import circle, format_circle
    try:
        if args.surname and not args.place:
            raise ValueError('--surname needs --place')
        if args.predict is not None and (not args.couple or not 1 <= args.predict <= 9999):
            raise ValueError('--predict needs --couple and a valid year')
        if args.past_only and not args.act:
            raise ValueError('--past-only needs --act')
        result = circle(Instance(args.root), person=args.person, couple=args.couple, surname=args.surname,
                        place=args.place, act=args.act, predict=args.predict, rates=args.rates, window=args.window,
                        past_only=args.past_only, exclude=args.exclude_surname)
        print(json.dumps(result, ensure_ascii=False, indent=1) if args.json else '\n'.join(format_circle(result)))
        return 0
    except (RootNotFound, ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research circle: {exc}', file=sys.stderr)
        return 1


def run_plan(args):
    from .research_plan import plan
    try:
        data, text = plan(Instance(args.root), line=args.line)
        print(json.dumps(data, ensure_ascii=False, indent=1) if args.json else text)
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research plan: {exc}', file=sys.stderr)
        return 1


def run_life(args):
    from .life import brief_advice, fate_plays, frontier, frontier_text, life_method
    from .paper_reading import fact_joins

    try:
        instance = Instance(args.root)
        if args.action == 'brief-check':
            advice = brief_advice(instance, args.input, args.feed)
            if not args.json:
                for message in advice:
                    print(message)
                return 0
            result = {'advice': advice}
        elif args.action == 'frontier':
            result = frontier(instance, args.feed)
            if not args.json:
                print(frontier_text(result, instance.source_language))
                for report in result:
                    for row in report['paper_orders']:
                        print(f"{report['feed']} · {row['path']} · {row['kind']} · {', '.join(row['people'])}")
                return 0
        elif args.action == 'fate-plays':
            result = fate_plays(instance, args.feed)
            if not args.json:
                print(f"{len(result['open'])} open / {result['applicable']} applicable")
                for row in result['open']:
                    print(f"{row['feed']} · {row['person']} · {row['play']} · {row['path']}")
                return 0
        elif args.action == 'fact-joins':
            result = fact_joins(instance, args.person)
        else:
            result = life_method(instance, args.kind)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research {args.action}: {exc}', file=sys.stderr)
        return 1


def run_map(args):
    from .search_map import search_map
    try:
        data, text = search_map(Instance(args.root), line=args.line)
        print(json.dumps(data, ensure_ascii=False, indent=1) if args.json else text)
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research map: {exc}', file=sys.stderr)
        return 1


def run_touches(args):
    from .touches import WORDS, touches
    try:
        instance = Instance(args.root)
        w = WORDS['ru' if instance.source_language == 'ru' else 'en']
        for rid, text in touches(instance, [Path(r).name.removesuffix('.json') for r in args.record], limit=args.n):
            print(f"{w['title']} {rid}\n{text or w['nothing']}")
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research touches: {exc}', file=sys.stderr)
        return 1


def run_next(args):
    from .search_map import next_steps
    try:
        data, text = next_steps(Instance(args.root), line=args.line, limit=args.n, voided=args.again)
        print(json.dumps(data, ensure_ascii=False, indent=1) if args.json else text)
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research next: {exc}', file=sys.stderr)
        return 1


def worded(value):
    """A text, or a row by language given as JSON."""
    return json.loads(value) if isinstance(value, str) and value.lstrip().startswith('{') else value


def run_access_note(args):
    from .access_ledger import note
    try:
        text = args.file.read_text(encoding='utf-8-sig').strip() if args.file else args.text
        note(Instance(args.root), worded(text), place=args.place, section=args.section, room=args.room, title=worded(args.title))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research access note: {exc}', file=sys.stderr)
        return 1


def run_access(args):
    from .access_ledger import printed, read, save_print, show
    try:
        if args.markdown:
            instance = Instance(args.root)
            path, _, problems = read(instance)
            if problems:
                raise ValueError(f'{problems[0][0]}: {problems[0][1]}')
            if args.save:
                print(save_print(instance))
            else:
                print(printed(instance, json.loads(path.read_text(encoding='utf-8-sig')) if path.is_file() else {'places': []}))
            return 0
        data, text = show(Instance(args.root), line=args.line, place=args.place, order=args.order)
        print(json.dumps(data, ensure_ascii=False, indent=1) if args.json else text)
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research access: {exc}', file=sys.stderr)
        return 1


def run_access_record(args):
    from .access_ledger import print_path, record
    try:
        instance = Instance(args.root)
        values = {k: worded(getattr(args, k)) for k in ('kind', 'title', 'years', 'state', 'holder', 'reference', 'online', 'read', 'of',
                                                'unit', 'coverage', 'letter', 'look_for', 'price', 'needs', 'order', 'doubtful', 'by', 'report', 'note')}
        row = record(instance, args.place, values | {'at': args.at},
                     identity=args.id, lines=args.line)
        print(json.dumps(row, ensure_ascii=False))
        files = ' '.join(p.relative_to(instance.root).as_posix() for p in (instance.path('access'), print_path(instance)) if p.is_file())
        print(f'Commit it now: git commit --only -m "Access ledger: {row["id"]}" -- {files}\nOne file holds every '
              "reader's rows. A neighbour's row that leaves with yours keeps its own `by` and `report`.", file=sys.stderr)
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research access record: {exc}', file=sys.stderr)
        return 1


def run_access_reconcile(args):
    from .access_ledger import reconcile_print
    try:
        proposed = json.loads(args.file.read_text(encoding='utf-8-sig')) if args.file else None
        if args.file and proposed is None:
            raise ValueError('the proposed ledger must be a JSON object')
        print(reconcile_print(Instance(args.root), proposed))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research access reconcile: {exc}', file=sys.stderr)
        return 1


def run_amend(args):
    from familiar.tree.amendments import record
    try:
        row = record(Instance(args.root), {
            'id': args.id, 'person': args.person, 'field': args.field, 'original': {'text': args.original, 'source': args.of},
            'value': args.value, 'weight': args.weight, 'basis': args.basis, 'sources': args.source, 'by': args.by,
            'report': args.report, 'state': args.state})
        print(json.dumps(row, ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research amend: {exc}', file=sys.stderr)
        return 1


def deliver(args):
    from .delivery import (archive_workshop_note, archive_workshop_notes, contribute, document,
                           record_from_source, restore_workshop_note)
    try:
        instance = Instance(args.root)
        if args.action == 'workshop-note':
            if args.batch is not None:
                if any(value is not None for value in (args.person, args.label, args.text)):
                    raise ValueError('Use --batch or select one note')
                rows = json.loads(args.batch.read_text(encoding='utf-8-sig'))
                result = {'contributions': archive_workshop_notes(instance, rows, args.author, args.reason)}
            elif args.person and args.label:
                result = archive_workshop_note(instance, args.person, args.label, args.text, args.author, args.reason)
            else:
                raise ValueError('Give a person and label, or use --batch')
        elif args.action == 'restore-workshop-note':
            result = restore_workshop_note(instance, args.file, args.author, args.reason)
        elif args.action == 'record-from-source':
            acts = {'acts': json.loads(args.acts.read_text(encoding='utf-8-sig'))} if args.acts else {}
            result = record_from_source(instance, args.source, args.id, args.author, args.subject,
                                        args.locator, args.reading, args.language, **acts)
        else:
            data = json.loads(args.input.read_text(encoding='utf-8-sig'))
            result = (document(instance, data, args.input, args.author) if args.action == 'document'
                      else contribute(instance, data))
        print(json.dumps(result, ensure_ascii=False))
        if args.action in ('document', 'record-from-source'):
            from .touches import told
            sys.stdout.flush()
            print(told(instance, result if isinstance(result, list) else [result]))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research {args.action}: {exc}', file=sys.stderr)
        return 1


def run_person(args):
    from .person_card import person_card
    try:
        if args.said:
            from .family_words import family_words
            print(family_words(Instance(args.root), args.person, catalog=args.catalog, aliases=args.alias))
            return 0
        if not (args.wide or args.full or args.inline or args.alias or args.relative or args.catalog or args.observation is not None):
            from .card_overview import brief
            print(brief(Instance(args.root), args.person, papers=args.papers))
            return 0
        result = person_card(Instance(args.root), args.person, catalog=args.catalog,
                             aliases=args.alias, relatives=args.relative, max_chars=args.max_chars, inline=args.inline, full=args.full, observation_index=args.observation)
        print(json.dumps(result, ensure_ascii=False, separators=(',', ':')))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research person: {exc}', file=sys.stderr)
        return 1


def print_vocabulary(args):
    from familiar.instance.research_forms import VOCABULARY
    print(json.dumps(VOCABULARY, ensure_ascii=False, indent=2))
    return 0


def validate_review(args):
    print('Review completeness is judged by the reader; method form lint was removed.')
    return 0


def print_form(args):
    from familiar.rules.roles import method_root
    base = method_root().parent
    directory = base / ('_forms' if (base / '_forms').exists() else 'forms')
    name = args.name if Path(args.name).suffix else args.name + '.json'
    name = {'card-document.json': 'document.json'}.get(name, name)  # one form per command, under the command's name
    path = directory / name
    if Path(name).name != name or not path.is_file():
        print('Unknown form; available: ' + ', '.join(p.name for p in directory.iterdir()), file=sys.stderr)
        return 1
    print(path.read_text(encoding='utf-8'), end='')
    return 0


def run(args):
    try:
        result = packet(Instance(args.root), case=args.case, people=args.people or (), mode=args.mode,
                        stage=args.stage, max_chars=args.max_chars, kin_only=args.kin_only)
        if args.kin_only and not args.json:
            print('Internal preview · excerpts · family verdict not checked')
            print(*result['kin'], *result['version_index'], *result['argument_samples'], sep='\n')
            if result['skipped']:
                print('Skipped ·', json.dumps(result['skipped'], ensure_ascii=False))
        else:
            sys.stdout.write(json.dumps(result, ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f'research: {exc}', file=sys.stderr)
        return 1
