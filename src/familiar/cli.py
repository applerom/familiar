"""Entry point of the `familiar` command."""
# START_MODULE_CONTRACT: MOD-CLI
# PURPOSE: One command for every capability; each capability registers its own subcommands.
# PRD_REF: docs/PRD.md#ARCH
# INVARIANTS:
# - only plain household lookups may use a remembered packet, never the diagnostic verdict [review: engine lead]
# - method reads and cloud desk commands bypass family startup maintenance [review: engine lead]
# - other CLI startup reaps only expired, leased family snapshots before dispatch [review: engine lead]
# CHANGES_WITH:
# - MOD-HOST-CLI (family text command registration)
# - pyproject.toml (installed capability and method packaging)
# - docs/PRD.md#ARCH (how an instance is found)
# - MOD-RULES-CLI (capability command registration)
# - MOD-METHOD-CLI (family-independent resource reads)
# :END_MODULE_CONTRACT
from __future__ import annotations

import argparse
import importlib
import os
import sys

CAPABILITIES = ("familiar.research.cli", "familiar.rules.cli", "familiar.instance.cli", "familiar.tree.cli", "familiar.checks.cli", "familiar.intake.cli", "familiar.feeds.cli", "familiar.reader.cli", "familiar.instance.host_cli", "familiar.desk.cli", "familiar.method_cli")
REPORTS = {('research', 'plan'): 'plan', ('research', 'coverage', '--lines'): 'lines',
           ('instance', 'check'): 'check'}


def report_of(command):
    """The remembered report this command prints, or None: a fixed name, or one per set of arguments."""
    if command in REPORTS:
        return REPORTS[command]
    short = command[:2] == ('research', 'person') and not {a for a in command[2:] if a.startswith('--')} - {'--papers'}
    household = command[:2] == ('research', 'packet') and '--kin-only' in command and '--json' not in command
    if short or household or command[:2] in {('research', 'map'), ('research', 'next'), ('research', 'plan')} or (
            command[:2] == ('research', 'coverage') and '--save' not in command):
        import hashlib
        return 'reports/' + '-'.join(command[1:2]) + '-' + hashlib.sha256('\0'.join(command).encode()).hexdigest()[:16]
    return None


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    from familiar import __version__
    parser = argparse.ArgumentParser(prog="familiar")
    parser.add_argument("--version", action="version", version=f"Familiar {__version__}")
    parser.add_argument("--root", help="family root; default: nearest familiar.toml upward, or FAMILIAR_ROOT")
    commands = parser.add_subparsers(dest="capability", required=True)
    command = tuple(sys.argv[1:] if argv is None else argv)
    if command[:1] == ('--root',):
        command = command[2:]
    report = report_of(command) if os.environ.get('FAMILIAR_TERMINAL_CACHE') == '1' else None
    modules = CAPABILITIES
    if command and command[0] in ('research', 'rules', 'instance'):
        modules = ('familiar.' + command[0] + '.cli',)
    for name in modules:
        try:
            importlib.import_module(name).register(commands)
        except ModuleNotFoundError as error:
            if error.name and (name == error.name or name.startswith(error.name + ".")):
                continue
            print(f"capability {name} failed to import: {error}", file=sys.stderr)
            return 1
    args = parser.parse_args(argv)
    if args.capability == 'method' or (args.capability == 'desk'
                                      and args.desk_action not in ('build', 'serve')):
        return args.run(args)
    from familiar.instance.model import Instance
    from familiar.instance.root import RootNotFound
    from familiar.instance.writer import reap_snapshots
    try:
        instance = Instance(args.root)
        reap_snapshots(instance)
    except (RootNotFound, ValueError, OSError):
        pass  # Initialization/global forms need no family; the command owns config diagnostics.
    else:
        if report and not (instance.root / '.git').is_file():
            from familiar.instance.diagnostics import run
            return run(instance, report, lambda: args.run(args))
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
