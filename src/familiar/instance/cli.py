# START_MODULE_CONTRACT: MOD-INSTANCE-CLI
# PURPOSE: Expose family initialization, structural readiness and resolved path provenance to the host.
# PRD_REF: docs/PRD.md#INSTANCE
# INVARIANTS:
# - initialization creates config and byte-preserving git defaults without replacing existing files [test: tests/journeys/test_installed_engine.py::test_installed_engine]
# - scoped diagnostics list every selected finding and cannot imply family publication readiness [review: engine lead]
# - whole-instance reports count and name working research findings separately from blocking errors [review: engine lead]
# CHANGES_WITH:
# - docs/PRD.md#INSTANCE
# - MOD-INSTANCE-PACKS (question source cards, language answers and everyday-life cards)
# :END_MODULE_CONTRACT
import json
import sys
from pathlib import Path
from uuid import uuid4

from .model import DEFAULTS, Instance
from .root import RootNotFound


def register(commands):
    parser = commands.add_parser("instance")
    actions = parser.add_subparsers(dest="action", required=True)
    check = actions.add_parser("check")
    check.add_argument("--json", action="store_true")
    selection = check.add_mutually_exclusive_group()
    selection.add_argument('--path', action='append', help='Own JSON/JSONL file or directory, relative to family root; repeatable')
    selection.add_argument('--prefix', help='Own path/filename prefix, relative to family root')
    actions.add_parser("paths")
    citations = actions.add_parser('keep-citations', help='Preserve files cited under tmp/ in captures/evidence/')
    citations.add_argument('--dry-run', action='store_true', help='List the proposed transfers without writing')
    init = actions.add_parser("init")
    init.add_argument("directory", type=Path)
    init.add_argument("--title", default="Untitled family")
    init.add_argument("--language", default="en")
    init.add_argument("--address", choices=('formal', 'informal'), default='formal',
                      help='How to address relatives: formal (вы) or informal (ты)')
    register_pack(commands)
    parser.set_defaults(run=run)


def advice_lines(findings):
    groups = {}
    for row in findings:
        groups.setdefault((row.get('check'), row['message']), []).append(row)
    for (_, message), rows in groups.items():
        examples = []
        for row in rows:
            scope = row.get('scope', '')
            where = row['location']
            if scope and scope != 'family':
                where = f"{scope} ({row['chapter_id']}): {where}" if row.get('chapter_id') else f'{scope}: {where}'
            if where not in examples:
                examples.append(where)
            if len(examples) == 3:
                break
        if len(rows) == 1:
            yield f'ADVICE: {examples[0]}: {message}'
        else:
            yield f"ADVICE ×{len(rows)}: {message} · {'; '.join(examples)}"


def run(args):
    try:
        if args.action == "init":
            from .writer import initialize
            config = args.directory / 'familiar.toml'
            pack = {'ru': 'ru', 'pl': 'pl', 'en': 'demo-english'}.get(args.language)
            packs = f'language_packs = {{ {json.dumps(args.language)} = {json.dumps(pack)} }}\n' if pack else ''
            initialize(args.directory, f'schema_version = 1\nregion_packs = []\n{packs}\n'
                       '[family]\n'
                       f'id = "{uuid4()}"\ntitle = {json.dumps(args.title)}\n'
                       f'source_language = {json.dumps(args.language)}\n'
                       f'languages = [{json.dumps(args.language)}]\n\n[settings]\n'
                       f'"host.address" = {json.dumps(args.address)}\n')
            print(str(config.resolve()))
            return 0
        instance = Instance(args.root)
        if args.action == 'keep-citations':
            from .citations import preserve
            kept, missing, files = preserve(instance, apply=not args.dry_run)
            for name, target in sorted(kept.items()):
                print(f'{name} -> {target}')
            for name in missing:
                print(f'MISSING: {name}')
            action = 'would preserve' if args.dry_run else 'preserved'
            print(f'{action}: {len(kept)} files; {len(files)} citation files; {len(missing)} missing')
            return 0
        if args.action == "check":
            from .validation import check
            report = check(instance, paths=args.path, prefix=args.prefix)
            from familiar import __version__
            report['engine_version'] = __version__
            if args.json:
                print(json.dumps(report, indent=2))
            else:
                print(f"instance: {'valid' if report['valid'] else 'invalid'}; "
                      f"{len(report['errors'])} errors; engine: Familiar {__version__}")
                if report.get('scope'):
                    print(f"scope: {report['scope']}; {len(report['files'])} files; not a publication check")
                for error in report['errors']:
                    print(f"{error['location']}: {error['message']}")
                if images := report.get('image_findings', []):
                    print(f"documents: {len(images)} cited records name an image that is not on disk")
                    for finding in images:
                        print(f"HINT: {finding['location']}: {', '.join(finding['images'])}; {finding['message']}")
                papers = report.get('paper_findings', {})
                for key, label in (
                    ('unreachable', 'held papers with an image and no card, place or chapter'),
                    ('feed_without_card', 'chapter cuts whose record has no person card'),
                ):
                    if key in papers:
                        rows = papers[key]
                        prefix = 'ADVICE' if rows else 'documents'
                        print(f"{prefix}: {len(rows)} {label}")
                        for row in rows:
                            print(f"  {row['id']} · {row['title']}" if row['title'] else f"  {row['id']}")
                for row in report.get('quarantine', []):
                    print(f"QUARANTINE: {row['file']} ({row['author']}): waits for {', '.join(row['waits'])}; "
                          'not applied until committed')
                for advice in advice_lines(report.get('advice', [])):
                    print(advice)
                if work := report.get('research_in_progress'):
                    label = {'ru': 'исследование в работе', 'pl': 'badania w toku'}.get(instance.source_language,
                                                                                         'research in progress')
                    print(f"{label}: {work['count']} findings; {len(work['paths'])} files")
                    from .research_forms import RECORD_KIND_RULE, RECORD_LANGUAGE_RULE
                    forms = {}
                    for row in work['findings']:
                        if row['weight'] in {RECORD_KIND_RULE, RECORD_LANGUAGE_RULE}:
                            forms.setdefault(row['location'], []).append(row['message'])
                    for path in work['paths']:
                        problems = forms.get(path, [])
                        print(f'  {path}' + (': ' + '; '.join(problems) if problems else ''))
                for finding in report.get('surname_findings', []):
                    print(f"{finding['location']}: {', '.join(finding['spellings'])}; {finding['message']}")
                if hints := report.get('name_findings', []):
                    print(f"names: {len(hints)} tile names a reader may not recognize (all in --json)")
                for finding in hints[:5]:
                    print(f"HINT: {finding['location']}: {finding['name']}; {finding['message']}")
                for key in (() if report.get('scope') else ('first_chapter_missing', 'full_cycle_missing')):
                    print(f"{key}: {', '.join(report[key]) or 'ready'}")
                if not report.get('scope'):
                    print(f"research_ready: {report.get('research_ready', False)}; next: {report.get('research_next', 'lead: resolve validation errors')}")
            return int(not report['valid'])
        else:
            print(json.dumps([{ "key": key, "path": str(instance.path(key)),
                                "exists": instance.path(key).exists(),
                                "origin": "host" if key in instance.host_paths else
                                "set" if key in instance.overrides else "default"}
                              for key in DEFAULTS if key != 'questions'] + [
                                  {"key": "pack:" + pack['id'], "path": str(pack['path']),
                                   "exists": pack['path'].exists(), "origin": pack['origin']}
                                  for pack in [*instance.packs, *instance.language_pack_data.values()]
                              ], indent=2))
        return 0
    except (ValueError, OSError, RootNotFound) as error:
        if getattr(args, 'json', False):
            print(json.dumps({'valid': False, 'errors': [
                {'location': 'configuration', 'message': str(error)}]}))
            return 1
        print(f"instance: {error}", file=sys.stderr)
        return 1


def register_pack(commands):
    from .packs import EVERYDAY_QUESTIONS

    parser = commands.add_parser('pack')
    actions = parser.add_subparsers(dest='action', required=True)
    ask = actions.add_parser('ask')
    ask.add_argument('question')
    ask.add_argument('--country')
    ask.add_argument('--year', type=int)
    ask.add_argument('--language', help='Read the explicitly selected language pack')
    everyday = actions.add_parser('everyday', help='Find sourced everyday-life facts')
    everyday.add_argument('--country', required=True, type=str.upper, help='Present-day ISO country code')
    everyday.add_argument('--from', dest='first_year', type=int, help='Start year (required unless listing themes)')
    everyday.add_argument('--to', dest='last_year', type=int, help='Inclusive end year (defaults to --from)')
    everyday.add_argument('--land', help='Select a land by its id')
    everyday.add_argument('--theme', help='Select one theme, for example money or post')
    everyday.add_argument('--question', choices=EVERYDAY_QUESTIONS)
    views = everyday.add_mutually_exclusive_group()
    views.add_argument('--brief', dest='everyday_view', action='store_const', const='brief',
                       help='Print the fact, its present-day comparison and its scope')
    views.add_argument('--themes', dest='everyday_view', action='store_const', const='themes',
                       help='List themes and matching card counts')
    everyday.set_defaults(everyday_view='full')
    history = actions.add_parser('timeline', help='Compare dated family events and historical evidence')
    history.add_argument('--land', action='append', default=[], help='Place id, repeatable')
    history.add_argument('--from', dest='start', help='Inclusive year, month or day')
    history.add_argument('--to', dest='end', help='Inclusive end, defaults to the precision of --from')
    anchor = history.add_mutually_exclusive_group()
    anchor.add_argument('--line', help='Family line tagged on reviewed cards or named in the tree')
    anchor.add_argument('--person', help='Working tree id, include personal and spousal events')
    anchor.add_argument('--feed', help='Show the historical bank for the feed’s studio pages')
    history.add_argument('--page', help='Studio page id or number, with --feed')
    history.add_argument('--lens', action='append', default=[], help='Historical question id, repeatable')
    history.add_argument('--group', action='append', default=[], help='Documented social or occupational group, repeatable')
    history.add_argument('--lenses', action='store_true', help='List questions and sources for investigating them')
    history.add_argument('--json', action='store_true')
    calendar = actions.add_parser('calendar')
    calendar.add_argument('date', help='YYYY-MM-DD in the explicitly selected style')
    calendar.add_argument('--country', required=True)
    calendar.add_argument('--style', choices=('julian', 'gregorian'), required=True)
    parser.set_defaults(run=ask_pack)


def ask_pack(args):
    import re

    from .packs import answer_sources, everyday_life, question_coverage
    try:
        instance = Instance(args.root)
        if args.action == 'timeline':
            from .timeline import describe, lenses, timeline
            if args.page and not args.feed:
                raise ValueError('--page requires --feed')
            if args.feed:
                from .timeline_feed import describe_feed, feed_timeline
                if args.start or args.end or args.land or args.lenses:
                    raise ValueError('--feed takes its window and lands from the studio pages')
                result = feed_timeline(instance, args.feed, page=args.page, filters=args.lens, groups=args.group)
                print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else '\n'.join(describe_feed(result, instance.source_language)))
                return 0
            if args.lenses:
                registry = lenses(instance.source_language)
                lines = (f"{key} — {v['name']}\n  {v['question']}\n  {v['source']}" for key, v in registry.items())
                print(json.dumps(registry, ensure_ascii=False, indent=2) if args.json else '\n'.join(lines))
                return 0
            if not args.start:
                raise ValueError('--from is required for a timeline lookup')
            result = timeline(instance, args.start, args.end, lands=args.land, line=args.line,
                              person=args.person, filters=args.lens, groups=args.group)
            print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else '\n'.join(describe(result, instance.source_language)))
            return 0
        if args.action == 'everyday':
            listing_themes = args.everyday_view == 'themes'
            if args.first_year is None and (not listing_themes or args.last_year is not None):
                raise ValueError('--from is required for a card lookup or with --to')
            end = args.first_year if args.last_year is None else args.last_year
            cards = list(everyday_life(instance.packs, args.country, args.first_year, end,
                                       land=args.land, theme=args.theme, question=args.question,
                                       view=args.everyday_view))
            if not cards:
                print('Everyday-life gap: no cards match this query in the selected packs.')
            elif listing_themes:
                from collections import Counter
                for theme, count in sorted(Counter(cards).items()):
                    print(f'{theme} ({count})')
            else:
                print('\n\n'.join(cards))
            return 0
        if args.action == 'calendar':
            from .calendar import calendar
            print(json.dumps(calendar(instance, args.date, args.country, args.style), ensure_ascii=False, indent=2, default=str))
            return 0
        if not re.fullmatch(r'RP-[0-9]+', args.question):
            raise ValueError('question must be RP-n')
        if args.language:
            pack = instance.language_pack_data.get(args.language)
            if pack is None:
                print('Language pack gap: no selected pack for ' + args.language)
                return 0
            coverage = question_coverage(pack)
            if args.question not in coverage:
                raise ValueError('unknown registered question: ' + args.question)
            row = coverage[args.question]
            print(f"pack: {pack['id']} ({pack['origin']}); language {args.language}")
            print(row['text'] if row['state'] == 'answered' else json.dumps(row, ensure_ascii=False))
            return 0
        if args.country is None or args.year is None:
            raise ValueError('region questions require --country and --year; language questions use --language')
        chosen = None
        for pack in reversed(instance.packs):
            meta = pack['data'].get('pack', {})
            years = meta.get('years', [])
            if args.country not in meta.get('countries', []) or len(years) != 2:
                continue
            if not years[0] <= args.year <= years[1]:
                continue
            coverage = question_coverage(pack)
            if args.question not in coverage:
                raise ValueError('unknown registered question: ' + args.question)
            row = coverage[args.question]
            if chosen is None:
                chosen = pack, row
            if row['state'] == 'answered' or not row.get('implicit'):
                chosen = pack, row
                break
        if chosen:
            pack, row = chosen
            print(f"pack: {pack['id']} ({pack['origin']}); {args.country}, {args.year}")
            if row['state'] == 'answered':
                print(row['text'])
                for source in answer_sources(pack, row['text'], args.country, args.year):
                    print(json.dumps(source, ensure_ascii=False, default=str))
            else:
                print('Pack gap (implicit)' if row['implicit'] else 'Pack gap (declared)')
                print(json.dumps(row, ensure_ascii=False, default=str))
            return 0
        print('No region pack covers this country and year.')
        return 0
    except (ValueError, OSError, RootNotFound) as error:
        print(f'pack: {error}', file=sys.stderr)
        return 1
