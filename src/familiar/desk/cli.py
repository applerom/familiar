# START_MODULE_CONTRACT: MOD-DESK-CLI
# PURPOSE: Offer separate local build, AWS publication and feedback retrieval operations.
# PRD_REF: docs/PRD.md#FAMILY-DESK
# INVARIANTS:
# - only explicit user add/reset prints that user's permanent password once; deployment credentials stay private [review: engine lead]
# - provisioning can finish and prove the anonymous gate before any family upload [review: engine lead]
# - cloud selection precedes even an explicitly requested local rebuild [review: engine lead]
# - only an explicit local build reuses supplemental desk pages [review: engine lead]
# CHANGES_WITH:
# - MOD-CLI (desk registration)
# :END_MODULE_CONTRACT
import sys
from pathlib import Path

from familiar.instance.model import Instance


def register(commands):
    desk = commands.add_parser('desk', help='Private narrator desk')
    actions = desk.add_subparsers(dest='desk_action', required=True)
    for name in ('build', 'provision', 'publish', 'fetch-feedback', 'verify', 'delete-stack', 'research-share'):
        action = actions.add_parser(name)
        if name == 'publish':
            action.add_argument('--build', action='store_true', help='Rebuild locally, then publish in one command')
        action.set_defaults(run=execute)
    budget = actions.add_parser('budget', help='Plan monthly AWS account email alerts (offline by default)')
    intent = budget.add_mutually_exclusive_group()
    intent.add_argument('--dry-run', action='store_true', help='Show the plan without contacting AWS')
    intent.add_argument('--check', action='store_true', help='Read the named budget and verify its subscriptions')
    intent.add_argument('--apply', action='store_true', help='Create only if absent, never change existing budgets')
    budget.add_argument('--email', help='Budget recipient (defaults to publication.budget_email)')
    budget.set_defaults(run=execute)
    guest = actions.add_parser('guest', help='Stage or deliver one independently reviewed historical cut')
    guest_actions = guest.add_subparsers(dest='guest_action', required=True)
    for name in ('stage', 'publish', 'remove'):
        action = guest_actions.add_parser(name)
        action.add_argument('slug')
        if name != 'remove':
            action.add_argument('cut', type=Path)
        if name == 'stage':
            action.add_argument('--output', type=Path, required=True, help='New local directory')
        action.set_defaults(run=execute)
    local = actions.add_parser('serve', help='Review the exact publication directory on loopback')
    local.add_argument('--build', action='store_true', help='Build before serving')
    local.add_argument('--port', type=int, default=0)
    local.set_defaults(run=execute)
    demo = actions.add_parser('export-demo', help='Export a fictional desk as a standalone static site')
    demo.add_argument('--output', required=True, type=Path)
    mode = demo.add_mutually_exclusive_group()
    mode.add_argument('--public-reader', action='store_true', help='Use the accepted public reader (default)')
    mode.add_argument('--teaching-copy', action='store_true',
                      help='Label an invented copy that uses the public privacy checks before independent reading')
    demo.set_defaults(run=execute)
    users = actions.add_parser('user', help='Host-managed personal Cognito logins')
    user_actions = users.add_subparsers(dest='user_action', required=True)
    add = user_actions.add_parser('add')
    audience = add.add_mutually_exclusive_group(required=True)
    audience.add_argument('--person')
    audience.add_argument('--guest', metavar='SLUG', help='One published guest cut')
    add.add_argument('--correspondent', metavar='ID', help='Required with --guest')
    add.add_argument('--username')
    add.add_argument('--email')
    add.add_argument('--role', choices=('reader', 'owner'), default='reader')
    add.set_defaults(run=execute)
    for name in ('list', 'reset', 'disable', 'enable', 'remove'):
        action = user_actions.add_parser(name)
        if name != 'list':
            action.add_argument('username')
        action.set_defaults(run=execute)

    paper = actions.add_parser('paper', help='Withdraw a paper or erase its copies at home')
    paper_actions = paper.add_subparsers(dest='paper_action', required=True)
    withdraw = paper_actions.add_parser('withdraw', help='Record a reversible withdrawal')
    withdraw.add_argument('paper', nargs='?')
    withdraw.add_argument('--request', help='Request ID from fetch-feedback')
    from familiar.instance.paper_withdrawals import REASONS
    withdraw.add_argument('--reason', choices=sorted(REASONS))
    withdraw.add_argument('--witness', help='Person ID of the narrator of a working note')
    withdraw.add_argument('--apply', action='store_true', help='Write the decision (otherwise a read-only preview)')
    withdraw.set_defaults(run=execute)
    erase = paper_actions.add_parser('erase', help='Inventory or erase copies of a withdrawn paper')
    erase.add_argument('paper')
    erase.add_argument('--apply', action='store_true', help='Remove located bytes (otherwise a read-only preview)')
    erase.set_defaults(run=execute)


def execute(args):
    try:
        instance = Instance(args.root)
        if args.desk_action == 'guest':
            from .guests import stage, deliver
            print(stage(instance, args.slug, args.cut, args.output) if args.guest_action == 'stage'
                  else deliver(instance, args.slug, getattr(args, 'cut', None)))
        elif args.desk_action == 'budget':
            from .aws import budget
            print(budget(instance, check=args.check, apply=args.apply, email=args.email))
        elif args.desk_action == 'user':
            from .accounts import execute as user_execute
            print(user_execute(instance, args))
        elif args.desk_action == 'paper':
            import json
            if args.paper_action == 'erase':
                from .paper_erase import erase
                result = erase(instance, args.paper, apply=args.apply)
            else:
                from .papers import withdraw
                if bool(args.paper) == bool(args.request) or args.request and args.reason:
                    raise ValueError('Provide a paper and reason, or a request ID')
                result = withdraw(instance, args.paper, reason=args.reason, request=args.request,
                                  witness=args.witness, apply=args.apply)
            print(json.dumps(result, ensure_ascii=False))
            if result['state'] == 'incomplete':
                return 1
        elif args.desk_action == 'serve':
            if args.build:
                from .build import build
                print(f'Desk built: {build(instance, local=True)} delivery files')
            from .server import serve
            serve(instance, args.port)
        elif args.desk_action == 'export-demo':
            from .build import export_demo
            count = export_demo(instance, args.output, teaching_copy=args.teaching_copy)
            print(f'{"Teaching copy" if args.teaching_copy else "Public demo"} exported: {count} delivery files')
        elif args.desk_action == 'build':
            from .build import build
            print(f'Desk built: {build(instance, local=True)} delivery files')
        elif args.desk_action == 'research-share':
            import json
            from .photo_choices import research_share_consent
            print(json.dumps(research_share_consent(instance._inside('family/feedback/inbox')), ensure_ascii=False))
        else:
            from .model import publication
            publication(instance)
            from . import aws
            if args.desk_action == 'publish':
                result = aws.publish(instance, rebuild=args.build)
            else:
                result = {'provision': aws.provision, 'fetch-feedback': aws.fetch_feedback,
                          'verify': aws.verify, 'delete-stack': aws.delete_stack}[args.desk_action](instance)
            print(result)
        return 0
    except (ValueError, OSError, KeyError, TypeError, RuntimeError) as exc:
        # AWS errors can contain resource addresses. Its adapter deliberately
        # returns only safe operation/status diagnostics.
        print(str(exc), file=sys.stderr)
        return 2
