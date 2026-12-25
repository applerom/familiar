---
name: story-scenario
description: Find the turns where the land changed a family's lives, show the keeper the frame and order searches for what the story needs.
---
<!--
START_MODULE_CONTRACT: MOD-SKILL-STORY-SCENARIO
PURPOSE: Let a writer make a feed a grandparent reads aloud.
PRD_REF: docs/PRD.md#PIPELINE
INVARIANTS:
- the keeper sees the frame before the chapters are written [review: cold reviewer]
- the chapter file layout is the contract between writer and import [review: cold reviewer]
- a reader reads the whole before the final mend and art follows agreement on text [review: cold reviewer]
CHANGES_WITH:
- MOD-ROLES-FEED-AUTHOR
- MOD-SKILL-STORY-TEXT
- method/rules/catalog.toml
- docs/feed-studio.md
:END_MODULE_CONTRACT
-->
# Story scenario

The [scenarist](../../roles/scenarist.md) decides what the film is; this skill
serves them with the canvas, the orders for the search and the chapter file.

Find the history a family will want to read aloud. Look for the point
where the land's history became this person's fate. A ship that later burned,
a brother who disappeared or a job on another shore gives the story its force.

1. **Start from the canvas.** The researcher lays out `studio/canvas.md`
   before a scenario exists. List places and periods, the wars, borders,
   work, faith and other changes that moved lives. Put the family's
   people and their ages on that timeline, including people known without a
   paper. Note ten to twenty turns where a large force touched a life,
   its sources and its unknowns. Read the canvas first. Use `studio/who.md`
   and `studio/parallels.md` for family questions and checked echoes.
   At a change of address, a missing generation or a dated scene, use
   `familiar pack timeline` to compare the event with local conditions and
   documentary coverage. Follow [Historical context for a life](../../context-timeline.md)
   for timing, social group, competing explanations and the next paper to read.
   [Investigate a choice](../../living-history.md#investigate-a-choice)
   before drafting. Put the strongest account and a rival beside one
   practical test. A helper's earlier life, the time needed to earn a
   deposit or the next season's work can change the whole story.
2. **Show the keeper the frame.** Use `studio/plan.md` with the surname alone
   as its first heading and the introduction under `## Lead`. Show the most
   compelling turns and ask what the family wants answered. The scenarist
   chooses the opening and the order. For each give the person, turn, local cause, supporting points,
   missing link and light or dark. Use `feeds/shared-events.md` to give sibling
   feeds their own side of a shared event.
   Above every chapter the reader sees the clan's line of generations,
   oldest on the left, with the one this page tells lit and a line saying
   who that is to them ("Леон — прадед"). It is how a child and a grandmother
   keep their place across two centuries. Write the line under
   `## Generations` in the plan, one line per generation with its tree
   people, and give every chapter its `gen:`. A surname page or a chapter
   of the whole land takes `gen: at=-`.
3. **Order the search.** Ask what discovery would make the reader see the
   life differently and which joint the plot still needs. Each order names
   the person and turn, the finding sought, where and when to look, and what
   the answer would change. A strange death may call for the neighbouring
   parish's book for that month. Follow a ship past the voyage, a regiment
   to the week it served, a village to its owner's estate papers, and a year
   of departures to the people who also left that year. The researcher
   returns the find and its limits, or a zero with coverage.
   Keep the reason to tell each page (LIFE-ORDER) in the plan and in
   the chapter header. Start search orders with a stable ID, for example
   `- **A1 → 04.**`. Open a dossier from `research form life-dossier`
   for a life a page stands on. First ask for what a grandchild might retell
   with its source. Use `research life-dossier --kind KIND` for questions
   and source classes, and `research fate-plays` for ways still worth trying.
4. **Choose everyday life for the telling.** Once the chapters have their
   turns, look for a place between papers where a concrete thing people did,
   used or paid helps the reader inhabit the time. Ask the
   [everyday-life bank](../../../regions/CONTRACT.md#everyday-life-bank-q8)
   with `familiar pack everyday --country CC --from YYYY --to YYYY --theme THEME`.
   Check whose life each fact describes. Choose the balance for this feed:
   a story already rich in life may need few cards. Read
   `feeds/shared-everyday.md` and give each selected card to one feed in
   the family. Mark the chapter or turn before handing the plan to the writer.
5. **Read three chapters, then the whole.** Give the strongest writer the
   updated canvas, orders and evidence. Write a possible course from the
   settled points in the past tense. A missing detail stays open or in
   "More". Invented speech, thoughts and momentary gestures break trust.
   Give a hard chapter its measure, with work, faith or family life between
   losses. Place papers with readings and other media in the text. After
   the fact check, use `feed storyboard` and the
   [reader's pass](../../../docs/feed-studio.md#the-readers-pass). One
   author mends, checks new claims and imports with `feed chapters`.
   Agree the whole with the keeper before art, restoration or games.

Choose a period view of the place, a thing people saw or used, or our own
drawing of the moment. A map demands study on a phone and gives the reader
topography when the chapter owes them what happened to a person. Keep maps
with the research.

Every chapter opens with such a picture of its time: the reader learns to
find the century at the top of a page, and a paper, a face or nothing there
breaks the page's form. Papers stand inside the text, after the paragraph
they prove. Put later transcripts, index tables and sample forms in
“More” as `derived-paper`. For a drawing from a current photograph,
give the shot director the period material, size and surroundings.
The first chapter opens with its own picture; the poster stays on the
shelf.

Use a timeline when the passage would otherwise ask the reader to keep a
run of names and dates. Give each stop the year and a few words about what
changed for the people. An optional image can show one concrete change.
Use a drawing line with `timeline=key` and keep its drawing or placeholder
as the fallback. See [Feed studio](../../../docs/feed-studio.md).

Faces live in the tree, and a reader comes to the feed from there. Show a
family portrait in a chapter only when that photograph is itself the turn
being told.

A wound, a lost limb or an illness is part of a fate: tell it once, plainly,
where it happened. Title the chapter and carry it by what the person did
afterwards, as one speaks of a living person today.

## The chapter file

```
# NN · Title · years
id: <stable-id>
reason-to-tell: <one sentence worth retelling>
fates: <tree ids whose lives carry this page, or "-">
people: <space-separated tree ids the page is about>
picture: <same alternatives as L; "-" while the page has none>
gen: at=<III | II-III | I, IV | -> | who=<names> | where=<places>
kind: <surname | fork | truth | visit>
fact: <a short line beside the telling> | people=<optional tree ids>
place: name=<place> | note=<what happened there> | map=<lat lon zoom> | url=<link>
link: <key in links.json>
parent: id=<tree id or symbol> | name=<name> | year=<year>
child: id=<...> | name=<...> | year=<...>
highlight: <ids lit in the small tree>
clan: <ids of the parents>
family: head=<id> | spouse=<id> | kids=<ids>
play: <key to keep when the import rebuilds play.json>
kids-records: off
---
T: <paragraph>
L: file=<path> | caption=<what, who made it, when>
L: placeholder | kind=<drawing|real-image|family-photo> | ratio=<3:2> | says=<what will be there>
R: record=<record id> | cut=<the line to show> | reading=<plain reading> | caption=<caption>
R: record=<index entry id> | caption=<caption> | reading=<plain reading>
R: file=<path> | record=<optional record id> | caption=<caption> | reading=<plain reading>
R: doc=<paper key in documents.json, made by feed doc> | caption=<caption> | pick=<optional crop numbers>
D: kind=<guess|find|choice|count|trace> | ask=<question> | options=<a / b / c; "-" if none; trace: A -> B -> C> | answer=<shared answer> | after=<closing line>
D: kind=choice | ask=<open question> | options=<a / b> | answers=<case for a / case for b> | after=<closing line>
D: kind=assembly | key=<assembly from play.json>
---
KIDS: <children's text; "-" while not written>
ASK: <question for the child>
MORE:
- <source, weight or reconstruction>

BOX: <title of a side box>
T: <paragraph>
R: <a paper, as above>
L: <its picture>
KIDS: <optional>
MORE:
<its lines>

VERSION: <title of one version of a fork>
T: <paragraph>
MORE:
<what speaks for it>
```

Separate fields with " | " and give paths from the family root. Put each
open-choice answer in its option's position. The closing line can say what
the family still seeks. Use `**words**` to highlight them in a reading.
To let the reader inspect a scan before seeing its reading, add
`inspect=<record id>` to `D: kind=choice`. Give exactly one earlier inline
`R:` for that record in the chapter with one local scan. Ask about a
visible detail and keep the consequence for `after=`.

`play:` preserves an existing entry in `games`, `spots` or `panos` during
import. The reader shows the page's default game at the `feed-id/chapter-id`
key and finds spots and panoramas by the displayed picture's asset path.
Use a `D:` line for an activity placed between paragraphs.

On a real `picture:` or `L:` line, add `kind=period-picture`,
`kind=ours-drawing` or `kind=generated-reconstruction`, with `credit=`,
`holder=` and `license=` as applicable. Keep `id=` when updating a picture
with a stable catalogue key. Use `kind=-` to declare an untyped image.
A coloured copy goes on the next
line as `ours: file=… | caption=… | kind=photo-treatment | disclosure=…`.
The first line names the original, its corpus `record=` and its pictured
`subjects=` (write `-` for an explicitly empty list). Use `orig:` to give
a reconstruction's reference image its own caption and credit. Import
compiles this metadata into the picture catalogue.

"More" is a list of "- " lines or prose kept line for line. A box or version
starts at its own line after "More". Translations stay attached to the
sentence: an unchanged sentence keeps its pl, en and sv on import.

Read `feed rhythm` as advice. The invented Ferrolho
[canvas](../../../demo/feeds/ferrolho/studio/canvas.md),
[plan](../../../demo/feeds/ferrolho/studio/plan.md) and
[chapters](../../../demo/feeds/ferrolho/studio/chapters/) show the route from
land to life. Hand in the frame, research orders and what reading changed.
