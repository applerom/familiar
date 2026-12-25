---
name: shot-card
description: Stage one minute of an approved scene as a shot card a generator cannot misread, with daily life asked of the region pack by question.
---
<!--
START_MODULE_CONTRACT: MOD-SKILL-SHOT-CARD
PURPOSE: Let a shot director of any family turn a scene into a card that leaves the generator nothing to guess, while the region's daily life stays in its pack.
PRD_REF: docs/PRD.md#PIPELINE
INVARIANTS:
- the meaning sentence is written before the passport, the staging and the prompt, and without it the card stops [review: cold reviewer]
- who may stand in the frame is decided from the tree for the scene's year before any face, reference or prompt, and a person not known to be alive is left out [review: cold reviewer]
- every face in the card names one declared face source, and no source admits a photograph of a living person or a child [review: cold reviewer]
- each pack answer becomes one of four declared marks, and a mark below likely never puts an unusual visible thing in the frame [review: cold reviewer]
- daily life is asked of the region pack by registered question, and an unanswered question is reported as a gap of the pack [review: cold reviewer]
- the prompt is assembled from the card after the staging, and the object list is closed [review: cold reviewer]
- the example card is a scene of the demo feed with people of the demo family [review: cold reviewer]
CHANGES_WITH:
- MOD-ROLES-SHOT-DIRECTOR (names this skill as its work)
- MOD-SKILL-DRAWING (reads the card this skill writes)
- regions/questions.json (RP-31 to RP-38)
- regions/CONTRACT.md (Q8: daily-life reference read by question)
- method/rules/catalog.toml (rules the skill relies on without restating)
:END_MODULE_CONTRACT
-->
# Shot card

A list of people and things is not a shot: a generator arranges them
prettily, under golden light, with props for comfort. The card is direction:
who came to whom, where each looks, what hour and season, what is not there.

**Inputs:** the page with "More", its scenario row and notes, the character
sheet, the tree, the region pack, the feed's style.

**Output:** one card per scene next to the feed (form below); new facts of
daily life as one-line proposals to the pack's keeper.

## Engine commands

Commands marked *planned* are not in the engine yet. Until they are, do the
same by hand from the files named in the brief, or with the host's tool for
it, and say which in your report.

| Command | Gives | State |
|---|---|---|
| `familiar rules for` | the resolved rules and settings of this feed, for the role `shot-director` with `--feed <id>` | present |
| `familiar feed pages` | the chapter as a page: text, "More", children's layer, pictures with captions | present |
| `familiar tree person` | one person: dated facts with provenance, versions with weights | present |
| `familiar pack everyday` | sourced everyday-life cards for a country, year and shot question | present |
| `familiar pack ask` | a numbered region answer or declared gap | present |
| `familiar research sky` | sun and moon for a date, hour and place: side of dawn, height, phase | planned |
| `familiar feed card` | a card checked against its form: meaning present, people alive on the scene's year, face sources declared, objects closed | planned |
| `familiar feed accept` | the stage `cards` marked passed for current chapters | present |

## Order

1. **Pick the minute.** Read the page aloud and choose one minute with a turn
   in it: the ticket already unfolded, the letter already torn. For a scene
   only proposed, two questions are enough: would a child understand it
   without a caption, and does anything visible break today's picture of the
   past? If it does, take the clearer variant of the scene.
2. **Meaning in one sentence:** what a child grasps in two seconds and the one
   sign that shows it. No sentence, no card: go back to step 1.
3. **Who may be there.** For each person the page puts in the minute, run
   `familiar tree person` and write: alive on the scene's year or not, age
   counted from birth or baptism (an age from a death record is checked
   against the births of children), and whether custom let them be present.
   Unknown whether alive means out of the frame. Nobody is added for company:
   a crowd is strangers.
4. **Faces.** Each person in the card gets one face source:
   - `invented` — an ordinary face, consistent with the character sheet;
   - `described` — a text of features written by an agent; the photograph it
     came from stays outside the generator;
   - `photo-of-deceased` — only when the setting allows it and the family
     archive records the rights;
   - `turned` — back, profile at a distance, silhouette: the default for
     people within living memory.

   For a living person's portrait or restoration, use the drawing skill's
   separate procedure for improving the family's original frame.
5. **Passport.** Write ten to twenty lines of what will be visible, each with a
   mark (below). Ask the pack only for what is still missing, by question:
   dwelling RP-31, dress RP-32, harness RP-33, objects and light RP-34,
   settlement RP-35, authority RP-36, customs RP-37, what drawings get wrong
   RP-38. Run `familiar pack everyday --country CC --from YYYY --question RP-32`
   with the appropriate question. Compute the sky for the date with
   `familiar research sky`. Page and notes disagree: a question to the lead; stage by the
   stronger support.
6. **Leave out.** A visible unusual thing enters only at `certain` or `likely`
   and the caption explains it. At `version` or `no data`: the simplest common
   solution or nothing. An unknown building: a corner or a wall.
7. **Stage from above.** Stand where the camera stands: height, direction; who
   is left, centre, right, near, far. For each person: what they look at and
   where that stands, what each hand does; a face turned to us cannot see what
   is behind it. One direction per moving group. One light: source, side,
   colour, strength, and what does not shine. Objects by name: whose, where,
   in what state, why at this hour; then "nothing else". One line of local
   custom. Counts: people, hands, animal legs, wheels. One living detail a
   child finds, with a job in the scene.
8. **Caption and original.** A drawing inside a chapter keeps its caption:
   one short sentence in the present tense that says who does what — comes
   back, arrives, leaves, holds the baby — so a relative sees that this is an
   illustration of their people, who is who in it (not everyone will count
   three children or know which one is theirs), and can say what to correct.
   The same plain, slightly formal form through all feeds of a family; the
   explanation of a custom or a thing belongs to the text, the date to the
   chapter. The caption promises only what is visible. The original is the
   chapter's real picture or record the drawing pairs with; none, say so.
9. **Prompt.** Assemble it from the card in the generator's language: the
   feed's style first, then hour and light, camera, people by their features,
   the closed list, what must not appear. Ask affirmatively: a ban on
   numerals still asks for a clock face with tick marks.
10. **Read the prompt as the generator would**, literally; rewrite each word
    that invites something extra.
11. **Mark.** After all cards of a wave, `familiar feed accept <feed> --stage
    cards`.

## Marks from the pack

| Pack answer | Mark |
|---|---|
| `verified`, about this place and decade | `certain` |
| `reported`, or about a neighbouring place or decade | `likely` |
| `unverified`, or reasoned from the whole | `version` |
| no answer, or a declared gap | `no data` |

A family's own paper or photograph of the scene outranks the pack and is
marked by its own strength.

## The card

Example from the fictional family:

```text
scene:     rosa-1925 / font
meaning:   the man who met the ship now holds the new baby over the water
present:   Manuel Tavares, godfather (tree: alive 1925); Amaro and Rosa,
           parents; the priest. Nobody else named.
faces:     all invented; seen at the angle of the rite, no close portraits
passport:  stone font (likely, RP-35); priest in white over black (likely,
           RP-36); women's heads covered (likely, RP-32); April daylight
           (certain: date, sky)
leave out: the torn record (it belongs to the cut-out, not the drawing)
staging:   camera at a child's height behind the front pew; font centre;
           Manuel left of it, both hands under the baby, looking down at her;
           priest right, pouring, looking at the water; parents behind
           Manuel, looking at the baby
light:     one side window left, cool spring daylight; no candles lit
objects:   font, small jug in the priest's hand, white cloth; nothing else
counts:    four adults, one baby, eight hands
detail:    Manuel's cap folded in his pocket
caption:   The godfather holds the baby over the font.
original:  the baptism record of the chapter
```

## The feed's cover

A feed's face is not a scene from a chapter and not its oldest paper: a
relative sees it at the size of a thumbnail and must know at once which house
this is and what the centuries did to it. Write the cover as key art — an
emblem of the whole clan — and leave realism to the chapters.

- **One idea, read at 270 px.** One dominant shape, a few strong colours;
  detail only inside the big shapes. Wagons on a horizon or a well on a steppe
  are not read at that size.
- **The clan, not one household and not one fate.** Where a person stands at
  the centre, it is the one who carries the clan's fates, and allegory is
  allowed: a daughter of a noble house who lived as a kolkhoz worker may stand
  in the full dress of her estate. The centre belongs to that person, not to a
  shield. A road most of the house took — the ocean, a war — is one of its
  fates on the cover, never the whole cover.
- **Start from what lasted longest**: a speaking name of the surname or of the
  home village (a door bolt, the land between rivers), the land, the faith.
  That is the ground; the fates stand on it. Where one object is the name (a
  door bolt for Ferrolho), it can carry the cover alone: polish it before
  adding a second focal point.
- **What is distinctive and warm about the house** — a name, a sign, a road, a
  faith — **never its worst tragedy**; the terrible chapter stays a chapter.
- **The marks of a people and an era, boldly and correctly:** dress, ornament,
  colours true to the clan's faith, language and estate; a faith that marks
  the clan reads at a glance (an Orthodox church by its domes and crosses); one or two symbols of
  the era everyone knows (a liner, a freight wagon of exile, barbed wire) as
  background notes, small enough not to take the stage. Arms the family's own
  history gives the clan are a sign of estate, drawn correctly and small.
- **An idea that needs a sentence to explain** (a border post on the road to a
  church) is not read at 270 px; drop it.
- **A thin feed** (a few chapters, origins still open): the oldest known thing
  carries the cover — the river, the land, the meaning of the name — never the
  latest era, because research grows the feed backward and the cover must stay
  true. Era marks only where the feed itself has them; uncertain origins,
  journeys and fates stay out of the frame. A symbol added to fill a gap reads
  as a claim.
- When a current photograph guides the shot, name the period evidence for
  the building's material, size and surroundings in the card. A later
  rebuild can keep the same name and change all three.
- Show a craft by its workshop, the thing made or the worker's posture
  from a distance. In close view generators reverse tools or invent grips.
- Work is taken from how it was done, not invented. Before a card with
  any work in it (a plough, a plane, a saw, a ladle, a march with gear),
  look at photographs or film of that work in its time in public
  collections and write from them: where the body's weight goes, the
  direction of push or pull, which hand holds what, where the tool meets
  the material, how an animal is harnessed. Name the reference in the card;
  the artist checks the drawing against it.
  Leave lettering to the site.
- Each clan may have its own manner; one family's covers share format and
  finish. Landscape 3:2, drawn from 1500 × 1000 px, the idea inside the central
  80 % (the shelf crops to 16:10 and 16:9).
- Three roughs that differ in kind, judged side by side at 270 px; finish one;
  show the roughs to the host before the finish when the clan is new. A
  drawing of ours, installed as the feed's `poster` (`docs/feed-studio.md`).
  Nothing is printed on or under a cover: a poster is not a document, and a
  warning that it is "not a photograph" or "imagined" only puts a relative
  off. The disclosure stays in the data.

## The clan's sign in the tree

Order a small sign with the poster. Choose arms only where a keepsake ties
them to the clan or to the branch carrying the sign. Use the shield from the
keepsake, and keep its source and the grounds for the attribution visible
when the reader opens it. A version can carry arms with those grounds.

Otherwise use one motif from the poster: a speaking name, an object, the
land or the faith. Draw it as a round or plain mark. Judge both kinds at 32
pixels, with equal space in the tree. Place the sign beside the clan name
and on the oldest named card of the line to which it refers. A younger
namesake or an empty place in the tree carries no seal.
Keep the sign's pictured people, paper and any family-only rights with its
image record. Outside, a closed sign and a sign on a protected card stay out.

## Forks

- **A host's remark on a drawing** maps to a passport question; if none fits,
  add one to the feed's questionnaire and say so.
- **A crowd of the twentieth century:** backs and silhouettes.

## Ask the region pack

- RP-31: How was a dwelling of this place, decade and estate laid out, inside and out: entrance and passage, the stove and its place, the place of honour, benches, floor, height of the ceiling, windows, roof?
- RP-32: What did people of each estate, age and marital state wear here in this decade and season: head cover, hair and beard, outer garment, footwear, and what marked a feast, a wedding or mourning?
- RP-33: Which vehicles, harness and animals did a household here use in this decade and season, and how was each hitched and driven?
- RP-34: Which objects stood in a room of this estate here in this decade, and which light was used at which hour of which season?
- RP-35: How did the settlement, its roads, its market and its house of worship look in this year, and what was built or changed when?
- RP-36: How did an official, a soldier, a policeman or a priest look here in this year, whose portrait hung in an office, and how did a public procedure run?
- RP-37: How were everyday and ritual acts done here in this decade, who did them and who by custom stayed away: rocking a cradle, spinning, a baptism, a wedding, a burial?
- RP-38: What do drawings of this place and decade commonly get wrong, which look-alikes from neighbouring lands creep in, and what stands in their place?

The answer expected is a line per claim with its status and basis, the
decade and estate it covers, and a sample image with its licence where the
pack has one. No answer: mark `no data`, stage the simplest frame, and report
the question id as a gap of the pack, not as a fact of the card.

## In the report

Cards; questions to the lead; gaps sent to the pack; a section "What was
wrong in the brief and the tools".
