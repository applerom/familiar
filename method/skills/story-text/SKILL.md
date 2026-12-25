---
name: story-text
description: Write short chapters of living history from the canvas, the scenario and the papers, with evidence one tap away.
---
<!--
START_MODULE_CONTRACT: MOD-SKILL-STORY-TEXT
PURPOSE: Let a feed author write a family's history aloud with the grounds in More.
PRD_REF: docs/PRD.md#PIPELINE
INVARIANTS:
- the author reads the actual cut before supplying its reading [review: cold reviewer]
- the children's layer follows the feed setting [review: cold reviewer]
CHANGES_WITH:
- MOD-ROLES-FEED-AUTHOR
- MOD-FEED-CLI
- method/rules/catalog.toml
- docs/feed-studio.md
:END_MODULE_CONTRACT
-->
# Story text

A family reads to learn what happened to its people. Start from the
scenarist's telling and keep its voice: here it gets its papers, its plate
and its "More".

## The chapter

- Use the surname alone for the feed. Each chapter is a turn in a life. Work,
  faith, weddings, school and trade give the reader room between hard pages.
- Use `story.titles`. Name the subject plainly or take a hook from a
  turn in the text, leaving the ending for the reader.
- A checked echo of the wider world belongs where it turns or frames a
  life on this page. A stray event takes the reader away from the family.
  Keep it in `studio/parallels.md` until a life gives it a place.
- Tell the leading supported course in the past tense. The place and time
  bound the connections. Invented speech, thoughts and one-time gestures
  make the true lines suspect too. Go straight to what happened. An
  announcement or aphorism puts the narrator between the family and the life.
- Put grounds, weights, alternatives, reconstruction, memory and open
  kinship in "More". Attributing the telling to family memory shifts its
  weight onto the witness. Leave gaps quiet in the story. A list of what
  is missing reads like the inventory of a biography.
- Use the everyday-life facts assigned to this feed in
  `feeds/shared-everyday.md`. Let the reader meet them through an action,
  price or object in the course of the story. Make the difference from today
  felt in plain words. Keep the claim within the card's place, years and
  people.
- An old measure becomes a thing of the reader's day (a week's pay, the way
  to school) once in a while, where the number itself carries the story.
  Constant conversion throws the reader out of the time. The figure and the
  arithmetic stay in "More". Evidence for what an ancestor did is separate
  from what such people usually did.

## The paper

- Tell the life the paper stands in. Show what brought the person there
  and what happened to them. Following the entries or describing the
  columns gives the reader a document report.
- Keep exact dates and numbers in "More", except where the reader needs
  them to follow the life. A page full of them reads like bookkeeping.
- End the paragraph on the event and place the cut there. Its reading
  can confirm the event without interrupting it with an introduction.
  Read the cut itself. Caption the person and moment, date a later
  publication by its own year and give an index its locator.
- About 1,200 characters. One paper, or none, is usually enough: a cut that
  has to be explained belongs in "More" (`placement=more`). End where the
  scene ends: no teaser, no "remember her", no question left hanging for effect.

## Both layers and hand-in

With `kids.layer = "separate_text"`, tell the same course more simply. With
`block`, write the children's block and try its question aloud. With `none`,
the main text carries the reading. Ask only what a witness could answer.
Keep living people to name and kinship outside the family. Keep addresses
and modern papers private.

Name the cast on the strip's `people:` line and import with `familiar feed
chapters`. The people and papers import gives each paragraph only decide what
a stranger may see, no reader sees them as links. Split them by hand only
where a page for strangers loses a passage it may keep, or give that passage
an `otherwise`. Open the page with `feed look FEED CHAPTER`, run `feed check
FEED` and read `feed rhythm` as advice. Read both layers and their joins. Check new claims and finish the rough feed with
the keeper before art, restoration or games.

The invented [Ferrolho chapters](../../../demo/feeds/ferrolho/studio/chapters/)
show the rhythm. Hand in the chapters, missing readings and what the
reader's pass changed.
