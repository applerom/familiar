---
name: story-reading
description: Read the whole feed as a family's living history, locate what breaks it, and leave findings and a reading mark.
---
<!--
START_MODULE_CONTRACT: MOD-SKILL-STORY-READING
PURPOSE: Let a reviewer of any family find what a linter cannot see, a dead page, by reading each page as its readers will, and turn findings into fixes or lessons.
PRD_REF: docs/PRD.md#PIPELINE
INVARIANTS:
- mechanical checks run before any page is read, and the scenario and the author's notes are opened only after the page was read as a reader [review: cold reviewer]
- three readers are declared, each with who reads, how and what they ask, and the number used in a pass comes from the settings [review: cold reviewer]
- the example finding carries page, place, reader, weight, a ready sentence and a class, all from declared values [review: cold reviewer]
- every weight of a finding has a route, and a finding repeated across pages is classified rather than fixed page by page [review: cold reviewer]
- a page is marked read only after it was read whole with its "More" [review: cold reviewer]
- the example finding points at a page of the demo feed [review: cold reviewer]
CHANGES_WITH:
- MOD-ROLES-REVIEWER (names this skill in its page-reading mode)
- MOD-CHECKS-CLI (the check the order runs first)
- MOD-FEED-CLI (the accept command that marks the reading stage)
- method/rules/catalog.toml (rules the skill relies on without restating; settings review.readers, review.readers_before_host)
- docs/PRD.md#SETTINGS (where a remark lands)
:END_MODULE_CONTRACT
-->
# Story reading

Read the clan's history as the family reads it, then locate each finding.
Start at the feed title. Stay through the last chapter. Say where the
reader's attention went and where the story brought it back. Give the
writer the passage to keep and the change the reader needs.

**Inputs:** the built feed page by page with its "More", the cut-outs and
captions, the research notes and versions for facts and weights, the owner's
earlier remarks on this family's feeds, the resolved rules.

**Output:** findings on the whole and on individual pages, the chapter order
marked light or dark, and acceptance for the bytes actually read.

## Engine commands

| Command | Gives |
|---|---|
| `familiar rules for reviewer --feed <id>` | this feed's rules and settings |
| `familiar feed check` | data findings and the trust verdict |
| `familiar feed pages` | both layers, "More", cuts, readings and hardships |
| `familiar research vocabulary` | readers, weights, classes and doubt marks |
| `familiar feed review` | exact delivery bytes and review ticket |
| `familiar feed accept` | review mark, limited by `--pages CHAPTER_ID` if supplied |

## The first question

After each page, before any other: **what happened to whom, and what was
different afterwards?** One sentence, without a date, an age, a spelling, a
kinship or a paper. If there is none, the page is a `breaks-story` finding,
however true, sad or finely written: it goes back to the scenarist, joins a
neighbour or goes. The surest reader knows nothing of the search: give the
bare telling, without "More", plan or reports, to somebody new.

## Readers

The settings say how many readers a pass uses: `review.readers` for an
ordinary pass, `review.readers_before_host` before the owner sees the feed. One
reader means the first below.

- **Family reading.** Read the full story first. What would an adult tell
  a friend tomorrow? Where does the choice become obvious or implausible?
  Name a question whose answer could change it. Then read aloud at the
  family's chosen age. Ask where I stumble, which word the child does not
  know and who did what. Can the child answer the closing question from
  this page or their own life? What will they retell? Nothing
  to retell is a `breaks-story` finding: the page shrinks to a line or merges,
  however well documented and sad it is (CRAFT-INTEREST).
- **Teenager on a phone.** Reads alone, fast, on a narrow screen. Asks: does
  this page hold on its own, whose life is this, what changed,
  why open the next page? Does a paragraph run past the screen, does a title or
  a sentence give the ending away?
- **Picky editor.** Reads with the owner's earlier remarks open as samples.
  Asks: do the facts and ages agree with "More" and the versions, does the
  cut-out show the person the caption names with the words the text uses, does
  the text claim as documented what the paper does not carry (a leading
  version told as it happened, with its weight in "More", is not that), does
  an internal key or a working note
  show, is an event told twice, do this page's end and the next page's start
  read as one?

## Order

1. **Checks first.** Run `familiar feed check <feed>`. Mechanical findings go
   back to the author for action (PROC-CHECKS-FIRST). Read the counts in `feed rhythm` as advice.
2. **Read the whole.** Use `feed storyboard` for a rough feed, or prepare
   the delivery with `feed review`. Read both layers of the whole before
   seeing the plan. Follow the [reader's pass](../../../docs/feed-studio.md#the-readers-pass).
   Use [story text](../story-text/SKILL.md) when locating a passage that
   needs work. Name both chapters if two dark ones adjoin.
3. **Read each page whole** with its "More", its cuts and its children's
   layer. Check the next opening against this ending. Check each echo
   and the evidence for the link a juxtaposition suggests.
4. **Write each finding where it occurs** (form below), with the passage
   to keep and what the rewrite must achieve. For a whole-feed issue,
   add a note to the report.
5. **Then the intentions.** Only after a page was read as a reader, open its
   scenario row and the research notes, to tell a wrong fact from a choice and
   to check a weight.
6. **Weigh and route** each finding (below). Collect what repeats across
   pages.
7. **Mark.** After reviewing the exact delivery, use the reviewer role's
   `feed accept` command with its ticket. For a partial read, list the inspected
   chapters and leave the whole reading open.

A story page is one element of `chapters.json`.

`feed pages` returns gate-validated content with `output.state=clean` and input
fingerprints. To diagnose a blocked page use `feed pages <feed> --preview`:
it returns `output.state=preview` and the current trust verdict; it cannot be
used as a checked export. Use `feed read` to verify a saved build before consuming it;
a changed permission or restriction makes the catalogue stale and removes it.

## A finding

Canonical weights, classes and readers come from `familiar research vocabulary`
(`method/vocabulary.toml`); validate a finding with `research validate-review`.

Example from the fictional family:

```json
{
  "page": "rosa-1925",
  "where": "second paragraph, on the parish",
  "reader": "parent-and-child",
  "weight": "stumble",
  "finding": "The word sponsor may stop an eight-year-old.",
  "fix": "Explain that a sponsor helps welcome the child into the church.",
  "class": "craft"
}
```

## Routes

- `trust`: stop; the page does not go on. The lead hears it now, with the
  place and the paper it contradicts.
- `breaks-story`: the author rewrites the page from its scenario row; a page
  with no hero or no turn may go back to the scenario.
- `stumble`: the author pastes the ready sentence or writes a better one.
- `taste`: the author decides; the owner's setting rules.
- **Repeated** on three or more pages: do not fix it page by page. Class it as
  PROC-REMARK-INTAKE asks: trust, craft or taste, each to its own place. A
  wrong check goes to the report.

## Forks

- **The page is clean.** Say so. Precision, not length.
- **A fact looks wrong but "More" explains it.** Not a finding of fact; maybe a
  stumble if the reader trips on it before "More".
- **You disagree with a version.** Not your call: a question to the lead with
  the paper you would check.
- **The children's question needs another page.** A finding on this page.

## In the report

Pages read and by which readers; findings by weight; the hardship map; what
repeats and where it should land; a section "What was wrong in the brief and
the tools".
