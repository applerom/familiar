# START_MODULE_CONTRACT: MOD-TREE-CLI
# PURPOSE: Expose graph inspection and explicit family surname decisions to the host.
# PRD_REF: docs/PRD.md#FEATURES
# INVARIANTS:
# - comparison returns failure for a different baseline [review: engine lead]
# CHANGES_WITH:
# - MOD-FAMILY-GATE (the shared family boundary contract)
# - docs/PRD.md#INSTANCE
# :END_MODULE_CONTRACT
import json
from pathlib import Path

from familiar.instance.model import Instance

from .builder import build
from .canonical import canonical, encode, stats


def register(commands):
    parser = commands.add_parser("tree")
    actions = parser.add_subparsers(dest="tree_action", required=True)
    for action in ("build", "stats"):
        sub = actions.add_parser(action)
        sub.add_argument("--output", type=Path)
        sub.add_argument("--compare", type=Path)
        sub.add_argument('--view', choices=('working', 'reader'), default='working',
                         help='Private working graph (default), or permission-filtered reader graph')
    person = actions.add_parser("person")
    person.add_argument("person")
    actions.add_parser('duplicates', help='List likely repeats and conflicts for the family editor')
    actions.add_parser('papers', help='List papers a person cites twice that no record or archive address joins')
    surname = actions.add_parser('surname', help='One reversible display spelling per clan')
    surname_actions = surname.add_subparsers(dest='surname_action', required=True)
    surname_set = surname_actions.add_parser('set')
    surname_set.add_argument('clan')
    surname_set.add_argument('--form', help='Spelling adopted in family memory; otherwise select by attributed sources')
    surname_set.add_argument('--variant', action='append', required=True,
                             help='Equivalent literal surname spelling; repeat for every variant')
    surname_set.add_argument('--person', action='append', default=[],
                             help='Limit the decision to these person ids; otherwise match equivalent surnames')
    names = actions.add_parser('names', help='Saved names in the reader’s language')
    name_actions = names.add_subparsers(dest='name_action', required=True)
    name_actions.add_parser('fill', help='Write only missing reader-language forms')
    name_set = name_actions.add_parser('set', help='Correct one reader-language form')
    name_set.add_argument('person')
    name_set.add_argument('language')
    name_set.add_argument('--given')
    name_set.add_argument('--surname')
    name_set.add_argument('--spouse', help='Correct the surname used in this marriage')
    places = actions.add_parser('places', help='Saved names of places in the reader’s language')
    places.add_argument('place_action', choices=['set'])
    places.add_argument('place')
    places.add_argument('language')
    places.add_argument('text')
    story = actions.add_parser('story', help='Save the story on a person’s card')
    story.add_argument('story_action', choices=['set'])
    story.add_argument('person')
    story.add_argument('language')
    words = story.add_mutually_exclusive_group(required=True)
    words.add_argument('--text')
    words.add_argument('--file', type=Path, help='Read the story as UTF-8 text')
    parser.set_defaults(run=run)


def run(args):
    instance = Instance(args.root)
    if args.tree_action == 'story':
        from familiar.instance.edition import set_story
        try:
            text = args.file.read_text(encoding='utf-8-sig') if args.file is not None else args.text
            print(json.dumps(set_story(instance, args.person, args.language, text), ensure_ascii=False))
            return 0
        except (ValueError, OSError, TypeError, RuntimeError) as exc:
            print(str(exc))
            return 1
    if args.tree_action == 'names':
        from .name_fill import save_missing, set_name
        try:
            result = (save_missing(instance) if args.name_action == 'fill' else
                      set_name(instance, args.person, args.language, args.given, args.surname, args.spouse))
            print(json.dumps(result, ensure_ascii=False))
            return 0
        except (ValueError, OSError, TypeError) as exc:
            print(str(exc))
            return 1
    if args.tree_action == 'places':
        from familiar.reader.card_reading import set_place
        try:
            print(json.dumps(set_place(instance, args.place, args.language, args.text), ensure_ascii=False))
            return 0
        except (ValueError, OSError, TypeError) as exc:
            print(str(exc))
            return 1
    if args.tree_action == 'duplicates':
        from .duplicates import audit
        try:
            print(json.dumps(audit(instance), ensure_ascii=False, indent=2))
            return 0
        except ValueError as exc:
            print(str(exc))
            return 1
    if args.tree_action == 'papers':
        from familiar.instance.gate import fixed_inputs
        from .papers import repeats
        with fixed_inputs():
            print(json.dumps(repeats(instance), ensure_ascii=False, indent=2))
        return 0
    if args.tree_action == 'surname':
        from .surnames import set_form
        try:
            print(json.dumps(set_form(instance, args.clan, args.form, args.variant, args.person),
                             ensure_ascii=False, indent=2))
            return 0
        except (ValueError, OSError, TypeError) as exc:
            print(str(exc))
            return 1
    if args.tree_action == "person":
        from .person import person
        try:
            print(json.dumps(person(instance, args.person), ensure_ascii=False, indent=2))
            return 0
        except ValueError as exc:
            print(str(exc))
            return 1
    try:
        data = build(instance, view=args.view)
    except ValueError as exc:
        print(str(exc))
        return 1
    errors = data.get("research", {}).get("contributions", {}).get("errors", [])
    if errors:
        print(json.dumps({"contribution_errors": errors}, ensure_ascii=False, indent=2))
        return 1
    result = encode(data)
    summary = stats(data)
    if args.output:
        from .builder import save
        save(instance, args.output, view=args.view)
    if args.compare:
        from familiar.instance.writer import generation
        if args.view == 'working' and (args.compare / 'working-tree.json').is_file():
            baseline = json.loads((args.compare / 'working-tree.json').read_text(encoding='utf-8'))['graph']
        else:
            path = generation(instance, args.compare) / 'graph.json' if args.compare.is_dir() else args.compare
            baseline = json.loads(path.read_text(encoding='utf-8'))
        summary["matches"] = canonical(data) == canonical(baseline)
    print(
        json.dumps(summary, indent=2)
        if args.tree_action == "stats" or args.output or args.compare
        else result
    )
    return 1 if summary.get("matches") is False else 0
