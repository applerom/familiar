<!--
START_MODULE_CONTRACT: MOD-DEMO-FEED
PURPOSE: Show how a land canvas and three fictional chapter strips become a desk feed with diagrams and literal readings.
PRD_REF: docs/PRD.md#USE-CASES
INVARIANTS:
- every person symbol, document, cut-out and flow position of a chapter resolves [review: engine lead]
- each chapter has a story text, a "More" list marking what the story supposes, and a "For children" block [review: cold reviewer]
- each cut draws on a literal field of an invented record [review: engine lead]
- the surname, crossing and parish follow the land canvas, with evidence and reconstruction in "More" [review: reviewer]
CHANGES_WITH:
- MOD-DEMO-RECORDS (record paths in documents.json)
- MOD-DEMO-VERSIONS (variant ids)
- docs/PRD.md#PIPELINE
:END_MODULE_CONTRACT
-->
# Contract of `feeds/ferrolho/`

Edit `studio/chapters/NN-slug.md`, then run `familiar --root demo feed chapters ferrolho`.
Use `familiar --root demo feed storyboard ferrolho` for a phone-width reading with strips.
Open `studio/canvas.md` first. The plan, search orders and evidence are in
`studio/plan.md`, `studio/fates.md`, `studio/who.md` and `studio/parallels.md`.
The desk shows original diagrams and literal readings of invented records.

- `feed.json`: `id`, `title`, `lead` (ends with the invented mark), `period`,
  `line`, `cover` (optional feed cover), `people[]` (symbols), `profile` (`anchor`,
  `readers`, `kids`, `pictures`, `depth`, `languages`, `games`, `names`), `parts[]`,
  `gens[]` (`name`, `years`, `ids[]` symbols), `persons` (symbol to person id).
- `chapters.json`: a list of chapters: `id`, `year`, `part`, `title`, `kind`,
  `people[]`, `text` (paragraphs split by a blank line), `more` ("- " lines),
  `ask` (the "For children" block), `picture`, `records[]` (`doc`, `title`,
  `pick[]` cut-out indexes), `flow[]` (`after` paragraph, `record` index),
  `facts[]`, `variants[]` (`title`, `text`, `more`, `version`: question/version),
  `places[]` (`name`, `note`, `map` or null).
- `documents.json`: document id to `fictional`, `record` (path from the family
  root), `caption` (starts with "Invented"), `full` (null), `source`, `where`,
  `snippets[]` (`asset`: null, `field`, `read`).
