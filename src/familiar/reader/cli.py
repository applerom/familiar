# START_MODULE_CONTRACT: MOD-READER-CLI
# PURPOSE: Expose isolated reader export, verification and checked local delivery through the installed command.
# PRD_REF: docs/PRD.md#ARCH
# INVARIANTS:
# - preview exposes the permission-filtered projection without a generation or publication authority [review: engine lead]
# CHANGES_WITH:
# - MOD-CLI (capability registration)
# - docs/reader-export.md (print command and private review preparation)
# :END_MODULE_CONTRACT
import json
import sys
from pathlib import Path

from familiar.instance.model import Instance

from .export import export, verify


def register(commands):
    parser = commands.add_parser('reader')
    actions = parser.add_subparsers(dest='reader_action', required=True)
    for action in ('export', 'verify', 'serve', 'preview', 'book', 'guest'):
        command = actions.add_parser(action)
        if action == 'guest':
            command.add_argument('cut', type=Path, help='TOML cut for a separate guest reading')
            guest = command.add_mutually_exclusive_group(required=True)
            guest.add_argument('--output', type=Path, help='Prepare a local preview and ticket')
            guest.add_argument('--attest', type=Path, help='Confirm the ticket after independent reading')
            command.add_argument('--author')
            command.add_argument('--reviewer')
        else:
            command.add_argument('--output', type=Path)
        if action in ('export', 'serve', 'preview', 'book'):
            command.add_argument('--host-private', action='store_true', help='Local host view; never for publication')
        if action == 'book':
            command.add_argument('--language', help='Reader language; default: family source language')
            command.add_argument('--kids', action='store_true', help="Use the reader's children's layer")
            command.add_argument('--page-size', choices=('A5', 'A4'), default='A5')
        if action == 'serve':
            command.add_argument('--port', type=int, default=8768)
        command.set_defaults(run=run)


def run(args):
    try:
        if args.reader_action == 'guest':
            from familiar.instance.gate import fixed_inputs, guest_preview
            from familiar.instance.writer import review_material
            text = args.cut.read_text(encoding='utf-8-sig')
            instance = Instance(args.root)
            if args.attest:
                from familiar.instance.review import attest
                attest(instance, 'guest', reviewer=(args.reviewer or '').strip(), author=(args.author or '').strip(),
                       ticket=json.loads(args.attest.read_bytes()), selection=text)
                print('Independent reading saved for this guest cut')
                return 0
            with fixed_inputs():
                material = guest_preview(instance, text)
                ticket = review_material(instance, args.output, material)
            data = material.data()
            print(json.dumps({'state': 'preview', 'open': str(ticket.parent / 'piece/index.html'),
                              'people': len(data['people']), 'hidden': len(data['hidden']), 'papers': len(data['papers']),
                              'chapters': data['chapters'], 'games': data['games'],
                              'omitted': material.verdict.get('omitted', []),
                              'review_ticket': str(ticket)}, ensure_ascii=False))
            return 0
        if args.reader_action == 'book':
            from .book import export_book
            if args.output is None:
                raise ValueError('reader book requires an explicit empty --output directory')
            result = export_book(Instance(args.root), args.output, language=args.language,
                                 kids=args.kids, page_size=args.page_size, host_private=args.host_private)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.reader_action == 'preview':
            from familiar.instance.gate import publication
            from familiar.instance.writer import review_material
            instance = Instance(args.root)
            material = publication(instance, 'reader-private' if args.host_private else 'reader', for_review=True)
            if args.output:
                ticket = review_material(instance, args.output, material)
                print(json.dumps({'state': 'preview', 'review_ticket': str(ticket), 'publication': False}))
            else:
                files = material.files()
                print(json.dumps({'state': 'preview', 'publication': False,
                    'profile': json.loads(files['reader-profile.json']),
                    'graph': json.loads(files['graph.json'])}, ensure_ascii=False, indent=2))
            return 0
        if args.reader_action == 'serve':
            from .server import serve
            instance = Instance(args.root)
            if args.host_private and args.output is None:
                raise ValueError('host-private reader requires a separate explicit --output directory')
            if args.host_private and not ((args.output or instance.path('export')) / 'CURRENT.json').exists():
                export(instance, args.output, host_private=True)
            serve(instance, args.output if args.output is not None else instance.path('export'), args.port,
                  host_private=args.host_private)
            return 0
        result = (export(Instance(args.root), args.output, host_private=args.host_private)
                  if args.reader_action == 'export' else verify(Instance(args.root), args.output))
        print(json.dumps({'schema_version': result['schema_version'], 'state': result['state'], 'files': len(result['files'])}))
        if args.reader_action == 'export' and result['state'] == 'clean':
            from familiar.instance.publication import PUBLIC_SCAN_SCOPE
            print(PUBLIC_SCAN_SCOPE, file=sys.stderr)
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(str(exc))
        return 1
