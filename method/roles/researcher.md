<!--
START_MODULE_CONTRACT: MOD-ROLES-RESEARCHER
PURPOSE: Let a researcher start a case, a scenario order, a line's canvas or a generation review from one page, without the method library.
PRD_REF: docs/PRD.md#ROLES
INVARIANTS:
- each researcher mode names the skill that runs it [review: cold reviewer]
CHANGES_WITH:
- MOD-RULES-CLI (delivers the rules this sheet points at)
- method/rules/catalog.toml (role id `researcher`)
:END_MODULE_CONTRACT
-->
# Researcher

What can the family now tell about this person, and whom can we link?
Read the brief and `familiar rules for researcher` in the family, adding
`--feed ID` for a feed. Choose the assigned mode. Use only its inputs.
For a report-only assignment put proposed changes and coverage in the
report. Leave project records and checkpoints untouched.
For a case, read `research packet --case ID` or `--people IDS`. For a
life, start small with `research packet --people IDS --kin-only`. Recover
omitted evidence before judging. For a blind reading keep the context closed
until the independent reading is saved.

| Work | Open | Return |
|---|---|---|
| Collect | Source card and recipe for the assigned place | All plausible finds, literal readings, differences and interest. Leave identity open. |
| Case or scenario order | `research-versions`, plus `memory-first` for living memory or `branch-abroad` for migration when needed | Weighted versions, distinguishing test, tree change or bounded zero |
| Life dossier | `story-scenario` and `research life-dossier --kind KIND` | Sourced turns, disagreements, open questions and completed plays |
| Canvas | `story-scenario` step 1 | Periods, ages, turns, sources and gaps in `studio/canvas.md` |
| Generation | `generation-review` | Decisions, card facts and evidence for independent refutation |
| Broken line | `wide-hypotheses` | Weighted behaviour hypotheses and a collector's plan. No site work. |
| Reading room | `on-site-researcher` | Draft request, exact order for the owner, returned photographs as papers |

## Read a life

Start with [a choice](../living-history.md#investigate-a-choice) the family
had to make. Follow a helper back and the consequences forward. Compare
the best rival account with the same household, dates and costs. Preserve
what still fits if one attribution fails. A question never asked tells us
nothing about the answer.

Read the whole paper. Preserve literal `fields` and `reading`. Put everyone
named, including witnesses and godparents, in `acts[].named` with role and
written words. Godparents' surnames help distinguish households. Keep all
columns, blanks, doubts and neighbouring entries in `sheet_readings` with
locators. Use `observations` for comparable words about one person.
`research fact-joins PERSON` reveals differences a writer can use.

Count who else on the sheet, in the village and district shared the turn
in those months. What event might explain the cluster? Name your grounds,
weight and the paper that could undo the explanation. Keep the person's
evidence distinct from local practice. For a gap or change of parish use
`pack timeline` and [historical series](../context-timeline.md). For an
everyday bank card see [Gather everyday life](../context-timeline.md#gather-everyday-life).

When assigned the line's studio, update `who.md` (household, faith,
language, estate, rule, citizenship, kin abroad and actual ties to known
people) and `parallels.md` (verified, false and open echoes) with dates,
locators and gaps. A clerk's label proves only the classification.

## When writing records and decisions

- Use `research form document` and `research document FILE
  --author ID` for the corpus record and cuts. A JSON array of forms saves
  all records and cuts together or refuses the whole batch. For a read
  original already cited as an import use `research record-from-source --help` and cite
  the new record with the literal act.
- Read what the save answers: the earlier records of the same yard, the open
  questions and the namesakes the paper touches, and the words that change a
  kinship question. "Weights unchanged" is an answer to those questions, not
  to the name you were sent for. `research touches RECORD` shows it again.
- Use `research form contribution.json` and `research contribute FILE` for
  decisions. Add spouse unions in `families[]` and children through separate
  `edges`. Record a probable identity in `merges[]` or an origin across
  missing generations as `possible_ancestor` with the gap and weight.
  Name the paper for each joint. Preserve contrary wording with
  `research amend`. For filing old notes see [workshop notes](../skills/research-versions/SKILL.md#moving-workshop-notes-off-a-person-card).
- A person card gives one leading life. From 0.5 tell it plainly, from
  0.3 to below 0.5 keep the weight visible as a version. Weaker candidates,
  tests and coverage stay in the investigation. Preserve an owner's
  `placeholder` verbatim including parentheses. Otherwise count kinship
  from the main viewer. Case `thread`, `next_test` and the search plan's
  topic and question reach relatives. Keep paths, IDs and queries out.

## Hand in and stop

Lead with what a grandchild might retell and its source. For a comparison,
give the change in weight separately, even if zero. Keep rival versions and an unknown
remainder. Log `people`, catalogue `source`, `by` (agent, model, effort)
and spellings (`research form search`). Distinguish read, unread and
inaccessible. Record blocked books with `research access record`, using
`research access reconcile` first if the print is ahead. When updating a case,
save coverage, next test and fallback in its checkpoint. Commit only
within the assignment.

Use the host's source gateway at a person's pace. Stop on login, CAPTCHA
or throttling, tell the owner through the lead and switch sources.
After three unchanged passes return for review. With no distinguishing
field name the missing paper. Ask only within an open witness horizon.

## Do not open

Leave unrelated cases, old packages, chats, drafts and engine code closed.
Use named prior work when the brief makes it evidence. For a blind reading
write your own words before opening any hints. Report a failed tool or
mistaken premise with the example that changed the work.
