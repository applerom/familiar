# Language checks

The family gate reads shared `language.lexicon`, `text`, `writing`, and `terms`
resources through Registry for each configured text language. Literal quotations
are exempt where the pack requests it. Heuristic matches have review certainty;
they do not establish historical or linguistic errors and never block publication.
Unavailable resources appear in feed coverage under `language_unavailable`.

Families and feed tables may set `[language_settings.<tag>]` containing declared
setting ids and values. These values override the base settings for that exact
text language. Unqualified `lang.preferred_terms` applies to the source language;
without an explicit language scope the historical resolution API is preserved.
Other base settings remain language-independent defaults, with per-language overrides.
Unknown setting ids, types and disallowed layer scopes still fail at load time.

Names use the instance's configured languages, including a single arbitrary tag.
An optional `names.json` entry `_surname_forms.<tag>` selects `surname`, `gender`,
`paradigm`, and `case` (default `nom`). The builder inflects only that explicit
regular class from the selected language pack. Missing classes retain the authored
name. This does not infer gender, identity, transliteration or a widow's surname.

## Name forms by reader language

A tile and a card name a person the way the reader's language would at home; how a
document spelled the name stays in the card's "More", with the document.

- Keep every document's spelling as written in `names[]` with `type` `recorded`,
  `as-written` or `indexed` and its `provenance` (old letters, the act's case,
  Latin). These never reach a tile.
- The family's main-language form is `name_forms[].display` in
  `tree/identity-decisions.json` (with `evidence` and `sources`). A form for another
  reader language goes beside it in `by_language`, e.g.
  `{"person": "...", "display": "Фёдор Корнеев", "by_language": {"pl": "Teodor Korniejew"}}`.
  A researcher may instead write such a form as a `names[]` entry with `lang`
  (not a document type); a decision wins over it.
- Polish or Latin act → the Polish form of the act's name (Franciszek, not
  Franciscus); a Russian-only record → the accepted Polish form (Викентий → Wincenty).
  A list's diminutive (Янук, Marysia) becomes the baptismal name (Jan, Maria) on
  the tile; the diminutive stays in the record.
- The reader composes a whole title for each language. An edited given name,
  birth surname or marriage in `tree/reader-names.json` takes precedence over
  generated forms. A missing form can use the spelling tables and then a
  transliteration. A build does this in memory. An explicit `home` or a
  `nickname` in the family's name evidence stays in the spelling used at home.
  A short name alone does not establish a formal name.

## Adding a reader language

Both readers use the same language list. A family can add `be` and `uk`
without commissioning new book translations by adding these columns to the
UTF-8 file `work/names-by-language.tsv`. Use a `kind` column with `clan`,
`surname` or `place`, followed by language columns, including source spellings.
Separate masculine and feminine surname forms with ` / `. A place or surname
reaches the reader only where the corresponding record is displayed.
A name can specify `tradition` to select a variant of the shared given name.
An individual spelling can also be edited with `tree names set`.

For a new language in the engine, register the tag and native label in
`reader-src/app/languages.ts` and its spelling rules and column in
`src/familiar/tree/name_spelling.py` and `given-names.tsv`. Include the tag in
`family_table` for a reader-only language. Supply the corresponding kinship
matches, grammatical forms and number rules. Import an editor table with
`uv run python scripts/import-reader-words.py words.tsv be uk pl TAG`. The
first column identifies the source module and slot, separated by ` | `.
Keep all target columns in each import. Empty interface cells inherit Russian.
Build `bun run reader:shell` in `reader-src` and include its manifest.
Changes to family spellings alone need only a fresh reader build.

Guest prose stays in the language checked for that cut. The switch changes
the interface, permitted names and places. A notice identifies source text.
The review material includes `omitted.json` outside the guest piece.

To save a full translation, use `familiar feed translate FEED LANGUAGE UNIT
--file translation.txt` or pass `-` for UTF-8 standard input.

## Family title and card translations

`[family].title` is one text or a table by family language that includes the main one,
e.g. `title = { ru = "...", pl = "..." }`; the reader heads the page in its language.

A reader language without a translated text shows the family's main language
(`source_language`), then English, then Russian: never a third language before the family's own.

A person story is a language row in the family's editorial card. The main
language opens when a translation is missing. Its first part is the story and
text after a line of three dashes goes into the card details. Save a story with
`familiar tree story set PERSON LANGUAGE --file story.txt` (UTF-8), or pass
`--text` for a short story. Retry the command after a concurrent edit. The
source edit leaves existing translations marked for review in the owner's
drawer. Saving a translation updates only its source snapshot in `story._source`.
The same drawer reads `ownerNotes` on an editorial card and private notes from
the current tree and tellings. Mark a working fact `audience: "owner"` when
its wording is for the owner's drawer. The desk sends these notes only to
the loopback owner or a signed-in cloud owner.

Place labels live in `tree/reader-places.json`. A place has `forms` by language
and may list `aliases` from the family's sources. The same row supplies the
card, atlas, feed place label and paper index. A relative can use the correction
link on the card. The family editor can apply it with
`familiar tree places set "PLACE KEY" pl "New spelling"`. Readings stay with
their papers.

Card texts follow the main language through `tree/translations/<lang>.json`:
`{"schema_version": 1, "language": "pl", "texts": {"<exact main-language text>": "<translation>"}}`.
The reader export turns a matching card summary, fact label/text/basis, event and card place and
source title into a language row; a generated "date · place" line is matched part by part. A text
whose source changed no longer matches and shows the main language until it is translated again,
so the file needs no freshness marks. A document's reading is not a card text and stays as written.

Still incomplete: first-use state across chapters, inflected preferred terms,
lineage aliases, sentence abbreviations and full term explanation matching.
The legacy family migration inventory is not executable settings.
