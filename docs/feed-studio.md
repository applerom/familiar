# Feed studio

The surname alone names the feed and its first page explains it. The
second page follows the clan to this place. Later pages follow generations
and years. The [method](../method/living-history.md) explains why the family's
history and its land belong in the same telling.

Keep `studio/who.md` for family questions and `studio/parallels.md` for
verified echoes from the first search. Make `studio/canvas.md`, the land's
timeline with family ages and ten to twenty turns, before writing
`studio/plan.md`. Show the keeper the frame and turns. Use the
[scenario skill](../method/skills/story-scenario/SKILL.md) to order the
missing searches and write the chapter strips. Read three chapters, then
the rough whole, before pictures, restoration or games.

## Everyday life and pictures

While planning the chapter strips, the scenarist chooses what everyday
life will give the reader room between papers. Use
`familiar pack everyday --country CC --from YYYY --to YYYY --theme THEME`
and check each card's place, years, people and basis. A feed already full of
such moments may use few. Work each chosen fact into the telling as an act,
habit or thing the reader can picture. Give the source in "More".

Keep one table for the family in `feeds/shared-everyday.md`.

| Fact ID from the bank | Feed ID | Chapter ID or planned turn |
|---|---|---|
| `<land>/<fact>` | `<feed>` | `<chapter>` |

Check the table across sibling feeds before selecting a card. Reserve a
card with one row before drafting and update the row when its assignment
changes. When scenarists work in parallel, coordinate the rows with the
lead before drafting. Different families can use the same card.

Reserve cards with the permanent `land/fact` IDs printed by `pack everyday`.
For a proposal awaiting the bank keeper, put its draft file and heading in
the scenario and coordinate the proposal with the lead. Move it to the ledger
once it has an ID. `familiar feed everyday` lists unresolved ledger rows by
line, card, feed and planned turn so the scenarist can check each assignment.

`familiar feed measures [ID]` finds candidates in the current strips, including
questions, games and "More". It lists the sentence, chapter and count per feed. Put the old
amount and its basis in "More" and say the comparison in the telling. Check
the sentence before editing, especially when the amount is itself the story.

Use a period view, a real object or our drawing for what the story needs.
Keep maps with research. A map needs study on a phone and interrupts the
reader following what happened to the people. Place links can still open
the reader's atlas or a location. To find old map candidates, run
`familiar feed maps [ID]`. The command looks for maps, plans and schemes by
kind, caption and filename. It lists chapter placements, draft frames and
catalogue entries with no placement.
Inspect the candidates before replacing them.

`familiar feed pictures [ID]` gives the scenarist and picture editor counts
and chapter locations for a paper, portrait, stamp, vertical period frame,
missing image or much later photograph at the top, a family portrait inside a chapter, and a grey or sepia period
picture still shown without colour. The original in the corner stays outside
the colour count. The date advice uses the latest stated chapter year and
a gap of at least 25 years. Check dates and subjects against the image
credits before editing. A portrait can stay when the photograph is itself
the story. This is read-only advice. Colour inspection uses the `images`
extra and lists period pictures whose colour could not be read.

The check also reports derived papers, the pixel dimensions of undersized
images, and likely tints with their original and measured luminance difference.
It uses a 2× screen with a 720 px top frame or 680 px text column. The reader
caps images at the device's density and reserves a 3:1 top frame before loading.

Set `kind=derived-paper` on an `R:` or `L:` line for a typed transcript,
index table, printed modern edition or sample form. Its image and reading
go in “More”. A cited cut of the actual sheet can stand in the strip.

For a timeline placed amid the text, add `timeline=key` to an `L:`
drawing or drawing placeholder. In `play.json`, set `timelines.key` to an
ordered list of stops with `year` and a localized `label`. A stop may name
a `picture` key from the picture catalogue. The drawing remains the
fallback when the list is missing or incomplete.

## Read a paper together

We can let the reader look at a line before we read it aloud. Ask about
something visible on the paper and save what it changes for `after=`.

```text
R: file=register.png | record=entry-14 | caption=The April register | reading=**12 April**, baptism
D: kind=choice | inspect=entry-14 | ask=Which came first? | options=Baptism / Marriage | answers=The first line gives the baptism. / The wedding came six days later. | after=By the wedding day the child had already been baptised.
```

`inspect=` names the corpus record of exactly one earlier inline `R:` in
this chapter. It needs one local scan with a reading. For a catalogue
paper use `pick=` to select one crop. Keep that crop unique among the
chapter's `R:` lines. The question replaces the ordinary
cut in the reader. A tap enlarges it. A choice opens the reading, caption,
matching answer and closing line. In child mode, inline questions get first
pick of the four available crops. A mode that hides the cut skips the question.

## A playable day

An optional `episode` in the chapter's main `games` entry in `play.json`
opens from Stories, the chapter, or the hero's card. It survives importing
the same activity key. The link adds `&play=1` to the chapter address.
Choose a `hero` from the chapter's people, an integer `year` and the
`paper` asset of a visible inline record. Removing that record or person
removes the episode. Write localized `title`, `intro` and `end`.
Introduce the imagined task in the opening. End with a detail a child
can find on the paper. Keep family decisions and losses outside the score.

Both boards use two `roles` with localized `name` and `to` (the short
line under the name). For `kind: tailor`, the two people need a coat.
For `kind: crossing`, give each passenger a `street`, a passenger list
`row` number and optionally the vertical centre of that row in the scan
as `line` (percent from the top). The crossing uses localized `port` and
`arrival`, and ISO dates `depart` and `land` ten days apart. Weather,
paths and cloth layouts are game pieces. The original scan stays intact.

## Assembly games

Put `D: kind=assembly | key=loom` where the reader should assemble the
object. Keep a finished drawing in an adjacent `L:` beat so it can be read
with the story. Set `assemblies.loom` in `play.json` with localized `title`,
a one-line `ask`, a one-sentence `after`, a `ground` picture catalogue key
and an ordered list of `parts`. Give each part a localized `label` and
`place` (where the button is), a transparent catalogue `picture`,
`rect: [left, top, width, height]` and `at: [x, y]` for the center of the
tap target, all as percentages of the ground image. Give interchangeable
parts the same `group`. Layer order follows the list. Keep the tap targets
far enough apart at phone width, and give each picture its usual credit.

For a second form, add a localized `compare` button name and `difference`
sentence, plus an `alternate` picture key on each part that changes. Use
the same rectangle for both pictures. Put the plates and features that
support each state in “More” and list any dependent record IDs in the
assembly's `sources`. The storyboard prints the text for reading aloud.
Play through the desk reader to check the targets and both drawings.

## The line of generations

Above each chapter the reader sees the clan's generations, oldest first,
the one the page tells lit and its kinship to the reader. Declare the line
in `studio/plan.md`, one line per generation under `## Generations`:

```
## Generations
- name=Ancestors | years=XVIII c.
- years=1887–1896 | people=<tree id> <tree id>
```

`people` are tree cards: the first one the reader's tree reaches gives the
kinship line, and their first names name the generation unless `name`
does. `kids=` may give the children's label. Import writes
`gens` into `feed.json` and `gen` into each chapter; the plan is the
line's only home in a studio feed. `familiar feed gens [ID]` lists feeds
with no line and chapters that show none.

## Commands

`familiar feed chapters <id>` imports the studio strips into the feed's
catalogs; `familiar feed storyboard <id> --out <file.html>` renders a private
phone-width reading page with the strips. Run from the family root or put
`--root FAMILY` before `feed`. Both read `feeds/<id>/studio/chapters/`.

- `--studio PATH` chooses another studio inside the family.
- `--source-ref REF` reads the chapter files, import settings and image lists
  from a family commit.
- `feed chapters --out DIR` writes draft catalogs to a separate directory for
  inspection; without `--out` it updates the feed.
- `feed storyboard` renders even an incomplete feed. Its title comes from the
  first heading of `studio/plan.md` and its introduction from `## Lead` or
  the equivalent heading in Russian. Use `--host-paths FILE` for originals
  outside the family when the host wrapper has not set the map.

`feed look ID [CHAPTER]` opens the installed feed in the family's last built
desk, on this machine only and without writing. Reload the page after an
import. The tree, cards and other feeds are as of the last build, and a new
cut has no full marked sheet until the desk is built.

`feed check ID` reads this feed alone. `feed check --all` reads every feed and
the family files, and building still asks the whole family.

Chapter words live in `studio/chapters`. Import keeps a digest of what it wrote
in `state.json`. When words were added to `chapters.json` past the studio, it
stops and prints them. Carry them into the chapter file or pass `--discard-edits`.

`feed pages ID --preview` gives the host working pages as JSON, including
when the public projection is refused. The JSON is marked `preview`.

`feed status ID` computes pending stages from the current catalogue and
recorded acceptance fingerprints. `translation_units` gives the source wording
of each missing or stale unit. If review is blocked, the status includes the
reason alongside the language units. Use `instance check` for the family verdict
and `feed read` to verify a saved generation.

## The chapter file

Follow the [chapter file format in the scenario skill](../method/skills/story-scenario/SKILL.md#the-chapter-file).

Add `people: <space-separated tree IDs>` to name the people the page is about.
New chapters and edits to a chapter's prose or paper attachments can pick up
people from its papers. A re-import of unchanged prose and attachments keeps
the installed cast. It keeps the finer boundaries of installed passages
where the wording still lines up, including their people, papers and alternate
wording. A paragraph or whole sentence carried from an identifiable passage
keeps its people and papers. A small correction keeps its local attribution.
A full personal name adds a person to an undeclared page only when the feed
already knows them. For anyone else import names the bearer in the tree and
leaves the link to the writer: the tree may hold only a namesake. On a declared page an already attributed person can affect
the disclosure of the passage that names them. A surname on its own never
adds anyone. Import retains the installed cast of a legacy page without a
declaration or configured mentions.
Import reports a new page with no people or papers once.

Use the `scenarist` role for the telling: one page and the trust rules. `feed-author` pins the papers with its own rules
and role sheet.

Import can use the corpus link already held in the media registry.
Each file can carry its own caption and reading, even for cuts of the same record. A cut without a corpus
record stays in the home projection and needs historical subject attribution.
Its file may be a registered export or a local PNG, JPEG or WebP. The archive
locator goes under More. Legacy strips
without a caption import with a file-and-line note and an empty caption.
For a local cut or a credited period picture with embedded metadata, import
saves a clean display image and hashes the bytes it registers. The input
image stays as it was. Import refreshes the checksum of a credited period
picture registered by this studio when its working file is replaced.
To open with a record's cut, give `picture:` the file of its `R:` line in
that chapter or give the export of a cut registered to a corpus record.
The cut is shown in the header. Its reading and locator stay with the `R:` line.
With the `images` extra, import matches the cut against the record's held raster sheets.
A confident match saves the sheet and its rectangle in the media catalogue.
A record can name additional private raster scans under `source.family_sheets`
when its regular locator names only part of the paper.
In the family reader a tap opens the marked sheet with the cut's reading.
When a sheet is missing or the match is ambiguous, import keeps the cut as it is.
For an index entry, the reader shows the reading and locator.
Keep `id:` when changing a file's slug so
facts, places and stored translations keep their chapter; without it the
identifier comes from the slug. For passages and "More" that rely on a
paper, declare its record ID in the passage's `sources` in `chapters.json`.
The importer carries the link over for unchanged passages. Restore it after
editing a linked passage. Review the intended projection before delivery.

## `studio/import.json`

Keep the title and lead in `feed.json` aligned with `studio/plan.md`.
Optional `studio/import.json` sets:

- `parts`: start chapter number to part title;
- `cuts`: corpus record id to registered media export (the researcher adds
  it when a kept frame becomes a cut);
- `exports`: studio file to registered media export;
- `mentions`: person id to `[chapter numbers or ids, pattern]`. Use patterns
  for individual people. A match in new wording on a strip without `people:`
  puts the person's chip under the chapter, and the reader's
  "For whom?" choice shows the kinship of that person to whoever reads.

The import counts the numbered files in the selected studio. Before replacing
`chapters.json`, we check that every installed chapter ID is present and that
any existing `chapter_count` still matches the sequence starting at 00.
Use `--out DIR` to inspect an incomplete set and `--allow-remove-chapters`
to confirm the replacement. Update any old expected count for future imports.
When the image extra is installed,
an import points out cuts that shrink to a very thin strip on a 390 px phone.

Existing image lists and per-feed credits can be read there. The storyboard
accepts available chapters even when the planned sequence is incomplete.

## Portraits and posters

Order the clan's tree sign with its poster. Declare it beside the poster in
`feed.json` as `"sign": {"asset": "/posters/ferrolho-sign.png", "at": "AMARO"}`,
where `at` is the oldest named card the sign represents. A clan mark opens
the feed. For arms, add `"keepsake"` with the full-size asset path of the
one arms keepsake in this feed. The small asset then opens the keepsake
with its origin, attribution and full-size file. Both assets follow the
keepsake's visibility.

Keep the original print and each new image as separate [registered media](reader-export.md#permanent-media).
Use their export names with a leading slash. `Get-FileHash -Algorithm SHA256 FILE`
gives the checksums for the catalogue and the restoration recipe.

- In `edition/cards.json`, place the completed [photo restoration form](../forms/photo-restoration.json)
  under `people.<tree-id>.portrait`. Give it a unique `ours.id` and choose
  the default with `ours.primary`.
  Say in the disclosure what the print supplied and what we changed. In
  the recipe record the actual crop, model, prompt and comparison. For a
  photograph reproduced in a book, use `kind: "period-picture"` on the
  original, name its corpus `record` and give the book and page in `credit`.
  The portrait leads wherever the reader shows that exact original photograph,
  including the chapter header, figures, photo entries among the documents and card.
  Several portraits from one photograph can lead together. Keep the original asset
  name in the catalogue. Use `document-scan` for a page, register or book card with
  text. If a `documents.json` entry carries a photograph alongside a reading, give
  the entry `kind: "period-picture"` or `"family-photograph"`. A single untyped
  cut without a reading can use the portrait when the cut itself has the exact
  original asset. Cuts of one source sheet keep their own depicted subjects.
  Set `recipe.framing` to `"portrait"` when the output uses a different aspect
  ratio. Record the whole actual source rectangle in `recipe.crop`.
  Centre the face across the frame and keep it near the upper third for
  the tree's small round crop. Restorations use photographs of people
  known to be deceased.
- In `feeds/<id>/feed.json`, add an independent poster:
  `"poster": {"asset": "/posters/ferrolho.jpg", "kind": "ours-drawing", "reconstruction": true, "disclosure": "Drawing made for the family story"}`.
  Add an image description in `caption`, a credit if applicable, and declare
  any people portrayed in `subjects`. The shelf and the first page both use
  a 3:2 landscape frame. Draw at 1500 × 1000 px or larger in that ratio.
  Keep faces and details in the central 80% of width and height for margin.
  The reader adds the title beneath the image and prints no caption,
  credit or disclosure with a poster: those stay in the data. Other ratios
  are cropped from the centre.

Run `familiar --root FAMILY instance check`, then open the local reader with
`familiar --root FAMILY reader serve --host-private --output EMPTY-DIR`.

## The reader's pass

A reader who wrote none of the feed opens `feed look`, or `feed storyboard` for a
feed not yet imported, at phone width.
Read the adult and children's versions whole before looking at the plan
or the writer's notes. Run `feed check` for data findings. The storyboard and
`feed rhythm` count paragraphs between media, chapter size and speech marks.
They flag likely relative clauses in chapter and separate children's titles.
For each age layer they count day-and-month dates, year mentions beyond two,
numbered military units and institutions, paper introductions, memory
attributions and stated gaps. English and Russian have their own phrase
patterns. Read the matches in context before making a craft finding.

1. **Opening and order.** Name any title qualifier and any first page
   whose subject is something other than the surname. Check that page two
   tells where the clan came from, why and who came together. Check the
   sequence by generation and year.
2. **Land and life.** Name a chapter built around one paper or its fields
   without the land around it. Find the local change that reached a named
   person. Check whether an echo or juxtaposition implies a link the
   evidence cannot carry.
3. **Reconstruction.** Quote direct speech or private thoughts attributed
   to a real person, a gesture invented for one occasion, a present-tense
   staged scene or a narrator's aphorism. Quote hedges in the voice. Read
   "More" for the grounds, weights, reconstruction and any open kinship.
   Compare each cut with its reading and caption.
4. **Reading rhythm.** Name the chapter and passage if four paragraphs run
   without a medium. Read the endings into the next beginnings. Name both
   titles if two dark chapters sit together. Check that the ordinary life
   between them carries its own interest.
5. **People and privacy.** Check names, the seat of kinship and what the
   page discloses about anyone living.

Give the writer one row per chapter, weak ones first, and a note for
findings about the title or whole. Keep the living lines visible so the
writer can mend around them.

| Chapter or whole | Where and why | Keep word for word | What needs to change | How sure |
|---|---|---|---|---|

The writer answers the reader's experience in their own words. Use
"certainly" for a fault the keeper would stop over, "probably" for a
finding that merits a response, and "taste" for the writer's decision.
Record what the writer changed and pass new claims back to the checker.
