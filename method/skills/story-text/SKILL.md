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

A family reads to learn how its people lived in a changing land. Start with
`studio/canvas.md`, the keeper's frame and the scenario.

## The chapter

- Use the surname alone for the feed. Page one explains it. Page two tells
  who came together, where they came from and why they moved. Follow
  generations and years. Give each chapter a turn in a named life. Work,
  faith, weddings, school and trade give the reader room between hard pages.
- Give the chapter a plain title that names its subject. A clause saying
  what the subject did can give the turn away.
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
- Say every old measure straight in the reader's own day, in things a
  child of today knows and whose price is about one for everybody: an ice
  cream, a pizza, a cinema ticket, a hamburger — counted for larger sums
  ("as thirty cinema tickets") — or an ordinary pay of today ("a week's
  pay"); an area as football fields, a road as the way to school, a term
  of service as school years: "it was as if…". A bicycle, sneakers, a
  phone or a car come cheap and dear and weigh nothing; nobody weighs
  anything in loaves of bread. Where nothing fits, reckon for a middle
  income in Poland and Belarus. Leave the old number out of the telling
  unless the number itself is the story; keep it with the arithmetic in
  "More". This holds for every number in the feed, not only for facts of
  the bank. Use separate evidence for what an ancestor actually did. Put the
  basis in "More" and use a period picture or object where one is available.
  Take a change in the selection or balance back to the scenarist.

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
- Aim for four to seven short paragraphs and about 1,200 characters. Put
  a cut, picture or frame after one to three paragraphs. Follow it
  with what the event meant for the life. Let the last sentence lead on.

## Both layers and hand-in

With `kids.layer = "separate_text"`, tell the same course more simply. With
`block`, write the children's block and try its question aloud. With `none`,
the main text carries the reading. Ask only what a witness could answer.
Keep living people to name and kinship outside the family. Keep addresses
and modern papers private.

Import with `familiar feed chapters` and place people with `feed person`.
Declare each prose block's `people` and record IDs in `sources`. A protected
passage can have an `otherwise` with its own subjects. Restore source links
after edits. Run `feed check` and read `feed rhythm` as advice. Read both
layers and their joins. Check new claims and finish the rough feed with
the keeper before art, restoration or games.

The invented [Ferrolho chapters](../../../demo/feeds/ferrolho/studio/chapters/)
show the rhythm. Hand in the chapters, missing readings and what the
reader's pass changed.
