# Familiar — PRD

> Product truth for Familiar. One file on purpose: it also carries early design
> notes and the plan until a split reduces drift more than it costs.
> The map from this file to code and method is the Why Graph: a router
> (`docs/why-graph.xml`) and one shard per capability. How the layer works
> here: `docs/why-layer.md`.
>
> Status 2026-11-12: architecture fixed, first capability (rules) being built.
> Everything marked `pilot` works inside the pilot instance (a private family
> repository) and has to earn its way here.

---

## 1) Problem

A family knows its last three generations by memory and almost nothing before.
Archives hold the rest as dead lines: a baptism entry, a passenger list, a card
in a military file. Turning those lines into a story a grandparent reads aloud
takes years of evenings, three or four scripts, palaeography, local history,
writing and drawing. One person rarely has all of it.

Agents can do that work. The pilot showed it on two family lines. It also
showed what breaks when the work is steered by hand: hundreds of rules written
after single remarks, checks that guard taste harder than truth, writers who
must read 190 KB before the first sentence, and a method that only works where
a rural parish kept its books.

## 2) Product

Familiar is an agent-run engine that researches a family and tells its living
history. A familiar is a companion that acts on its own: it searches records,
compares hands, weighs versions, restores the setting of a place and time, and
writes living history. The land bounds the course of a life, papers fix points
in it, and the grounds sit one tap away.

Familiar is the engine and the method. A family is an instance that uses it.

## 3) Users

- **Primary: the family's agents.** They read this repository first and then
  explain it to their host. Entry documents are written for them.
- **The host** — the person who keeps the family instance: brings papers and
  memories, logs in to archives, decides what is published.
- **Readers** — relatives of any age, usually on a phone. They never see
  engine vocabulary.

## 4) Use cases
<!-- PRD_ANCHOR: USE-CASES -->

- **UC-START** — a new family begins from living memory, home papers and an
  optional GEDCOM, and reaches a first honest page.
- **UC-RESEARCH** — an agent extends a line: finds records, reads them, weighs
  identity and kinship, records versions with weights.
- **UC-STORY** — evidence becomes a feed: scenario, text, document cut-outs,
  drawings, translations.
- **UC-READ** — a relative reads a chapter; "More" shows facts, weights and
  doubts; a document shows its cut-out and reading.
- **UC-CORRECT** — the family corrects a memory or a reading; affected pages
  are flagged, nothing is silently rewritten.
- **UC-TUNE** — the host changes voice, language, depth, privacy or drawing
  style through declared settings, never by editing the engine.
- **UC-REGION** — a family from another region plugs in a region pack: sources,
  site recipes, name variants, calendars, daily-life reference.
- **UC-SHOW** — the app is shown to strangers in demo mode with a fictional
  family.

## 5) Layers
<!-- PRD_ANCHOR: LAYERS -->

Four layers. A layer never contains content of a layer below it in this table.

| Layer | Holds | Changes when |
|---|---|---|
| **Engine and method** | skills, role sheets, trust core, pipeline, app, build | Familiar itself changes |
| **Region pack** | sources and their access rules, site recipes, variant dictionary, scripts and calendars, visual reference of daily life | the family comes from another region |
| **Family instance** | people, cases, versions, decisions, feeds, taste settings, media | always: this is the family |
| **Host environment** | which subscriptions, which models per role, concurrency, schedule, UI | the host works differently |

A region can describe separate sources on one host. Use their distinct ids
and routes. Preserve unknown years, the access boundary, a control query
and any need to read images or material missing from the text search.

This repository holds the first layer and the contracts of the other three.
The default host environment is one subscription and no orchestration tooling.
Multi-subscription fleet management is a separate, project-independent tool;
Familiar only declares the interface it needs from it (model tier per role, a
gate before launching an agent). With one subscription the agent writes and the
host or another person independently reads and confirms the exact material.
Publication is an optional host-selected adapter: `none` by default, or explicit
`aws`; local build and loopback serving need no cloud configuration.

## 5a) Architecture
<!-- PRD_ANCHOR: ARCH -->

Three things on disk, never mixed.

```
familiar/                 the engine: this repository
  src/familiar/           code; one package, one command `familiar`
  method/                 the method as text and data
    rules/                trust core, rule catalog, settings registry
    roles/                role entry sheets
    skills/               skills
  regions/                region pack contract; packs may also live outside
  demo/                   the fictional family: an instance like any other
  scripts/                repository tooling (WHY validator)
  docs/  tests/

<family>/                 an instance: the family's own private repository
  familiar.toml           the family root: id, languages, region packs, paths,
                          settings and rule modes of this family
  exceptions.toml         "this rule does not apply here, because"
  tree/ cases/ versions/ feeds/ media/ ...   family data

<region pack>/            sources, recipes, variants, calendars, reference
  pack.toml               pack id, settings and rule modes of the region
```

- **The engine is installed, the instance is opened.** Family commands run
  against a family root found in this order: `--root`, `FAMILIAR_ROOT`, the
  nearest `familiar.toml` upward from the working directory. `method list/show`
  instead reads bundled resources without family lookup or startup maintenance.
- **The engine never writes into itself** while working for a family, and an
  instance never holds engine code. A family that needs different behaviour
  changes a setting, a mode or records an exception; if none fits, that is a
  request to the engine, not a local patch.
- **Data has a declared shape.** Each kind of family data the engine reads is
  named in the instance contract with its path key in `familiar.toml`. Code
  reads paths from the root, never from constants.
- **The demo family is the test fixture.** Every engine test runs on fictional
  data; the pilot proves the same code on a real family from outside.
- **Capabilities** (router of the Why Graph) are the unit of ownership and of
  extraction: rules, roles, instance, tree, research, pipeline, build, region,
  demo, host interface, governance.

## 5b) Instance contract
<!-- PRD_ANCHOR: INSTANCE -->

What a family root holds and how the engine finds it. Version 1.1 (major schema_version remains 1); the first
audit of the pilot found its paths bound in code in at least fifteen places of
the feed core alone, so the contract is introduced by pointing `[paths]` at
where things are today and moving one kind of data at a time.

```toml
schema_version = 1
region_packs = []            # ordered; later packs win

[family]
id = "<stable opaque id>"
title = "<title for readers>"
source_language = "<BCP-47>"  # the language the family writes in
languages = ["<BCP-47>"]      # languages readers get
fictional = false             # optional boolean; invented demonstration family

[paths]                       # every key optional; defaults below
tree_snapshot = "tree/snapshot"            # people and families, normalised
imports = "imports"                        # originals of GEDCOM and exports, immutable
evidence = "tree/evidence.json"            # the research graph over the snapshot
contributions = "tree/contributions"       # packets from researchers, authorship kept
identity_decisions = "tree/identity-decisions.json"
working_version = "tree/working-version.json"
associations = "tree/associations.json" # links alongside evidence.associations
card_reviews = "tree/card-reviews.json"
tree_metadata = "tree/metadata.json" # import origins, root, original-card and removed-edge annotations
cases = "cases"
versions = "versions"
asks = "family/asks"
answers = "family/answers"
horizons = "family/horizons.json"  # lines nobody in the family can be asked about
memory = "family/memory"
privacy = "family/privacy.json"            # closed topics and people: data, not rules
variant_overrides = "family/variants.json" # the family's own name and place forms
feeds = "feeds"                            # one directory per feed
edition = "edition/cards.json"             # hand-written additions to cards
gallery = "edition/gallery.json"
records = "records"                        # any read document; literal fields kept
originals = "originals"                    # documents as received, read-only after intake
captures = "captures"                      # pages saved while searching
media = "media"                            # cut-outs and pictures, with a manifest
searches = "searches"                      # what was searched and what it covered
series = "sources/series.json"             # record series: what exists, where, which years (research map)
access = "research/access.json"             # access ledger: books of a place, read or not, how to reach them
state = ".state"
build = ".build"
export = "export"                          # regenerated; never the only copy of anything

[settings]                    # values of declared settings
[modes]                       # modes of declared non-trust rules
```

- **Engine changes.** Development follows commits. Published releases use tags.
  See [upgrading](upgrading.md) for the approach to stored forms.
- **Paths are relative to `familiar.toml`**, never to the working directory or
  to a source file. A path that leaves the root is an error unless the host
  maps it (an external disk for `originals`).
- **Empty is valid.** A missing optional directory reads as an empty
  collection. The minimum for a first chapter: `[family]`, a snapshot of people
  (families may be empty), one feed directory, the documents and media that
  feed uses. No GEDCOM, drawing, game, translation or orchestration tool is
  required.
- **Executable v1 decisions (2026-11-12).** `Instance(root)` validates before
  returning metadata (`id`, `source_language`, `languages`, `region_packs`),
  `config`, `root`, and `path(key)`. Version is the integer major `1`; booleans,
  missing versions and other majors fail. All four family fields above are
  required, languages is nonempty; language tags are nonempty strings (full
  BCP-47 validation is deferred). Unknown family/path keys and non-text paths fail. fictional is optional, boolean, default false.
  `collection(key)` returns sorted data files (no directories, hidden files or CONTRACT.md) or decoded JSON; missing
  collections return `[]`, malformed existing JSON fails rather than disappearing.
- **Host mapping.** `FAMILIAR_HOST_PATHS` is a JSON object keyed by the canonical
  absolute family root, whose value maps declared path keys to absolute paths.
  The host may instead pass this object as `host_paths=`. It is out of band,
  never persisted by Familiar. A mapped key replaces the family path. Unmapped
  paths, including region pack paths, must resolve inside the root; symlinks
  are resolved. External region pack mapping is deferred. This is a resolution
  boundary, not protection against concurrent filesystem replacement.
- **Commands.** `instance init <dir> --title <text> --language <tag>` creates
  only the config exclusively (defaults: Untitled family, en). `instance paths`
  reports every location and its origin. `instance check` loads the entire rules
  cascade and validates present forms and references; missing optional data is valid.
  Both human output and `--json` return every finding. `instance check --path
  records/collector/` (repeatable) or `--prefix records/collector-` validates only
  selected JSON/JSONL files against available reference indexes. It reports its
  file set and scope, never a family publication verdict. No match is an error.
  Chapter readiness requires people and authored chapter text; cycle readiness
  requires actual cases, versions, evidence edges and searches, with no validation
  errors. Historical truth and editorial judgement remain review work; media and
  presentation checks belong to `feed check`. Directories alone prove no readiness.
- **Working tree versus reader output.** `tree build` and `tree stats` default to
  the private working graph. Explicit `reader export/serve --host-private --output DIR`
  provides the local family reader with facts, narrative and held papers for
  people of every life status. Structured addresses remain excluded. Its labelled
  `host-private` generation cannot be published or certified as a clean release.
  Unclassified addresses in free prose require editorial review. Readable family inputs, including unpermitted living
  dates and places, remain available to the host and researchers. An unrelated
  unfinished chapter does not block this view. `--output DIR` stores a labelled
  `working-tree.json`, without a publication pointer or clean verdict.
  Private working trees and host-private readers take a stable **display input
  snapshot**: explicit record/source/provenance references in declared inputs
  select records (including recursive record references and saved index captures).
  Unreferenced records and search logs are neither read nor fingerprinted and
  cannot influence life assessment or enter the private bundle. Used records
  must pass their own form checks. `reader export --host-private --output DIR`
  remains a single command while collectors edit unrelated records/searches.
  Changes to selected inputs still refuse snapshot/build/commit and invalidate
  the local reader. This is not a publication waiver: public tree/reader output
  retains the whole-family gate, fingerprints, permissions and independent reading.
  Original/capture/import archives are selected by explicit file references.
  Absolute original references also resolve below the host-mapped `originals`
  root, just as local document delivery does; other external paths still fail.
  Record source metadata (`image`, `scan`, `original`) is descriptive, not a
  delivery route; only a record's declared `saved_result` selects a local file.
  The permanent media manifest declares its media files. Other archive bytes
  are absent from the private snapshot. Mutable forms are copied; immutable
  archives use hard links on the same volume with a verified-copy fallback.
  A family edit takes no snapshot (docs/gate.md). Public validation fingerprints the adopted corpus and its selected files.
  Collector captures and unreferenced original/import/media archive bytes are
  working research material outside the gate snapshot and watch; explicit file
  references, import JSON and the media manifest select the inputs actually used.
  Their cleanup remains the host's responsibility.
  Snapshot scratch lives under `paths.state/snapshots`, beside the family by
  default. CLI startup and library snapshot use reap only leased Familiar
  directories older than 24 hours with a confirmed absent owner process;
  live, inaccessible, unmarked and legacy system-temp directories are retained.
  Cleanup reports one stderr line; logical snapshots of at least 256 MiB
  announce their size and archive-link policy without contaminating JSON output.
  **Reader words:** present the confident result, without justifying obvious
  deductions. Inferred name components stay in research data; a surname supplied
  from children has one plain explanation on the full card. Public living-name exclusions
  remain in force. Memory, including the host's account, is simply "family
  memory"; documents carry their own title. No operator/narrator terminology,
  "our version", "needs confirmation" labels or question-mark badges.
  Uncertainty stays in quiet colour/dotted links and "More"; an explicit derived
  basis appears only there, in one human sentence for a historically non-obvious
  conclusion. A host-supplied `placeholder` is the complete literal display name,
  in normal type, in every reader view; never strip its surname or parentheses.
  A tree card answers **who this is**: given name and surname without patronymic,
  known life years, and birthplace when known. Names wrap instead of truncating.
  Kinship, confidence, source variants and explanations belong to the full card;
  a possible connection is shown by the dotted line alone.
  Only without a placeholder may an unnamed person get a generated surname and
  formal kinship from the main viewer. Documents and researcher
  decisions lead the card, followed by family memory; retired versions stay in
  "More". Say little when little is known.
  `--view reader` selects permission-filtered output and checked generations.
  Python `build(instance, view='working')` is explicit; the existing Python
  default remains the checked reader projection for adapter compatibility.
  Ordinary unpermitted living fields are omitted, not a veto on the whole family.
  Public delivery withholds protected chapter documents. Invalid image uses can
  stop publication and name the item. Free prose needs independent R1 reading.
  `reader preview` prints the permission-filtered reader graph/profile in a
  `state: preview` envelope; `--output DIR` saves exact review files and a ticket
  into a new directory. It needs no prior independent reading and creates no
  generation pointer, release or permission to publish. Other public guarantees
  still apply; it is suitable for inspecting living-person omissions before reading.
- **Rules compatibility.** Historical rules-only configs without both schema
  version and family metadata may still be loaded by the rules adapter, through
  `Instance(..., legacy_rules=True)`. Versioned configs always get full validation;
  new instances and instance commands never use this compatibility mode.
- **Intake normalises.** A GEDCOM, a home paper or a single memory all become
  people and families with provenance that tells memory from paper from import.
  The original import is kept unchanged.
- **Ids are opaque strings**, unique within a family and kind; nothing in the
  engine assumes a format. A document or picture is addressed by id; the
  manifest names the file.
- **Authored data, built data and export are separate.** What a person or an
  agent wrote is never stored only inside something a build regenerates.
- **Writes** go only to the instance's own roots; `originals` is read-only
  after intake; a build commits its checked generation by atomic pointer replacement.
- **Schemas carry a version.** An unknown major version stops a command before
  it writes.

What is not in the instance:

| Belongs to | Examples |
|---|---|
| Region pack | sources, site recipes and access rules, scripts and calendars, shared name and place forms, daily-life reference. A family's correction to a pack is a proposal, not a write into the installed pack |
| Host environment | where a pack is installed, port and address, publish target and credentials, browser sessions, model tiers and the launch gate, backup, and the shared ledger of load on sources: two families of one host do not get two independent limits on one site |

### Family data forms · contract 1.1
<!-- PRD_ANCHOR: FORMS -->

### Kinship words
<!-- PRD_ANCHOR: KINSHIP-WORDS -->

The reader names a relationship with its language's exact word first. A tap on
the word, or a line beside a rarer one in a list, gives its plain meaning and the
way to this person through the permitted tree, name by name. One table resolver
uses gender, the viewer's gender, parent/spouse side and generation distances;
unknown sex or a missing word keeps a descriptive fallback. The existing
qualification of uncertain links remains visible. Literal narrator kinship
still heads the card for that narrator, with computed kinship alongside it.

Russian, Polish and English language packs own their vocabulary and explanations,
including historical words with an explicit marker. The offline “Kinship words”
page is reachable from each explanation and is no menu entry. It lists only words
somebody in the permitted reader graph answers to, each with that person, counted
from the selected viewer or the home person; it never reads research files. Half-siblings require known differing parents; step and spiritual
kinship require explicit links. A missing parent never proves a step relation.
The glossary has no separate children's mode; explanations use short definitions.

### Attributed card wording

**Attributed card wording.** Table memory items may retain literal `kinship`;
the memory's canonical `narrator` anchors it. The reader exposes each wording as
`person.reportedKinship: [{viewer, text, sources}]`. For that viewer the literal
word heads the card, even without a graph path; the computed path is a separate
qualified explanation. It is firm evidence of what the narrator said, not a new
kinship decision. Older combined person/kin table items can be projected from
their retained literal text. Switching the viewer never reuses another person's
wording. Kinship remains a permitted living-person surface.

A canonical name may carry `inferred_parts`, keyed by `given`, `patronymic`, or
`surname`, each with nonempty `basis` and optional source `provenance`. Other
parts retain their original status. Editable memory/table drafts accept this
structure; intake does not guess missing components from a parent. Private
cards mark the particular parts and show their bases. Public canonical names,
feed name signatures and person nodes omit inferred parts for living/unknown
people. Authored free prose still needs
independent reading; component metadata cannot classify arbitrary prose.

**Clan surname display.** `tree_metadata.surname_forms[]` stores explicit decisions:
`id`, `form`, `variants[]`, `basis` (`family-memory` or `document-frequency`) and
optional `people[]` restricting membership. Without `people`, all people whose
literal surname matches an equivalent spelling are included, including regular
gender forms in the family language. Use `tree surname set ID --form FORM
--variant SPELLING` (repeat `--variant` and, if needed, `--person`). Omit `--form`
to select the most frequent attributed family-memory spelling, falling back to
the most frequent documentary spelling; ties retain source order. The command
saves the selected form, so later sources do not silently change the decision.
Change the row's `form` once or repeat the command to update every member's
tree, lists, line captions and generation strip on the next build. Canonical
`names[]`, record fields, quotes and crops remain literal. The full card says
“Written in records” using only that person's documentary surname spellings.
Regular Russian and Polish gender endings use the selected display language;
other surnames remain invariant. Cases in line titles follow existing reader rules.
A named father with no surname may receive a `derived-from-children` name with
`inferred_parts.surname` and the child ids as its basis; this is a reversible graph
derivation, never an input correction. Ambiguous fathers or competing child clans
prevent that inference. No mother's maiden name is supplied this way. Full cards
explain the derivation; public living/unknown names still omit inferred parts.
Instance checks report paternal spelling differences without a decision as
nonblocking `surname_findings`, with the next action “назови форму рода”.
Clan membership, form selection and these findings use birth surnames. Explicit
married names are excluded; an untyped surname shared with the woman's husband
is treated as married unless explicitly marked as a birth name. Ordinary gender
endings compare as one spelling. Attributed input names remain unchanged.

**Names in the reader's language.** `tree/reader-names.json` holds an entry per
person ID. Each `forms` entry has a language, a `given` name, an optional
`surname` override and an `origin` of `generated` or `edited`. The birth
surname can come from the person's clan. Each `surname_forms[].by_language`
entry supplies a spelling or the `masculine` and `feminine` forms separately.
`marriages` records surnames by spouse ID and language. A marriage can also
use a clan spelling, with a language override where needed. An empty spouse
key records a known married surname for a spouse without a tree card.
`default_spouse` selects which title to show in a list. A tree with a specific
couple uses the surname recorded for that marriage. The birth surname appears
below it when the two differ and is included in search.

Run `tree names fill` after adding people. It saves missing forms with the
regional given-name equivalents and transliteration. A family editor can run
`tree names set PERSON pl --given NAME` or edit the corresponding entry.
Use `--surname` to correct a surname and add `--spouse PERSON` for a married
surname. Changing the clan entry updates its reader spellings together.
Families can propose a spelling through the card's existing feedback.
Names and quotations in paper readings remain as written.

Derived facts use an origin-matching heading and badge. A firm place from a
combined birth/death column stays firm, with `uncertainty: event-kind`: only
the kind of event is unknown. Memory source captions say whose account it was
and when it was recorded; an internal operator role becomes the family narrator.
The reader does not repeat a death cause already present in its death fact.

Reader bundles carry the declared `paths.world_map` atlas and feed `play.json`: interactive picture spots, choice/lot games and registered panorama images. Public atlas people need a canonical `person_id` for a tree card assessed as deceased. Public places and home markers name their participants in `people`. Places, homes and paths follow the reader's paper exclusions for declared `sources`, and a public path needs every stop to be visible. The local host view can show unattributed namesakes. Game document rewards follow the enclosing chapter’s document exclusions. These are typed data, never executable family content.

**Naming an unnamed tree person.** A contribution may use its existing
`people` map to fill an existing card whose `name` and all recorded name parts
are empty. Supply only `names` (given/patronymic/surname with resolved
`provenance` source ids), optionally the matching `name`. The working card
retains the earlier `name` and `names` in `nameHistory`, with author and
contribution locator. A named card still refuses replacement; use a separate
evidence decision for a correction. No duplicate person or merge is needed.

**Text for the host.** `family requests [ASK] --text` reads the witness, opener,
question and photo note from `family/asks/<id>.json`, or configured `paths.asks`.
`research form ask` prints the template. `family ask migrate` carries older
questions and relative letters over to this collection.
`feed pages [FEED] --text [--page CHAPTER]` reads title, story, children's block
and support; its first line calls unreviewed, released or changed material a
draft. A current independent reading of the source page permits the reviewed
label. The text renderer is a private working view of the family's own page, with its
papers and words intact. It is labelled working material, not a reader publication.
The family display needs no permission requests for living or unknown people.

`family confirmation` explains the machine checks, the reader's job, lapsing
confirmation and the limits of release; it is also printed before reading or
blind acceptance. `family next` gives at most two ordinary current actions,
such as a draft request,
dated wait, answer and its recorded decision, paper bridge, missing test or
unreviewed story. An unchanged wait stays a wait, without reissuing the request.
With accepted memories or papers but no question yet, `family next` asks for a
first case and discriminating paper; a tree alone asks for attributed memory.
Only an empty family gets the initial intake invitation.
`family summary` separates papers, firm testimony, hearsay, open questions with
their test paper, and stories ready for reading or needing a reader. A paper's
entry is not by itself a decision of identity or kinship.

All five are read-only, snapshot-based private `host` views. Their seal cannot
be committed as a reader generation. Unrelated publication failures do not deny
access to the host's own words. Source-language packs provide the wording;
missing wording reports a pack gap. Stored prose is never translated or rewritten.
Reader narrative is associated with canonical people, never by word matches.
Optional chapter `prose` divides title, text, more, ask or text_kids into
`{people: [...], text: ...}` blocks. Blocks about protected people require summary
permission; without it they are silently omitted, while other blocks remain.
A block may carry `otherwise: {people: [...], text: ...}`, an alternative written
by the author for exactly this case. It is shown only if its own declared people
permit it, and is part of the exact bytes independently reviewed. No engine
explanation or chapter `kind` becomes reader text. Optional `people` on each
place, fact, variant, extra, link or children's object permits independently
attributed parts to survive; absent attribution conservatively inherits chapter
people. This authoring attribution is not exported as prose.
Optional `sources` on a block or its alternative names the corpus records or
tree sources it draws from. Public prose inherits their exclusions.
Unsplit prose defaults to chapter people. Feed `prose` uses the same blocks
for title, lead, period and line; private host text retains them all. A name match only enters the review
worklist; meaning still requires independent reading. Neither command sends or publishes.

`family next`, `family requests` and `family summary` derive their omission
inventory from the same projection that removes reader bytes: each person once,
with affected chapter and paragraph counts and other omitted parts named.
Unknown life status produces a researcher question with the known birth date
and place. Known living people produce a request for permission to show the
exact omitted words, added to the existing family letter rather than a separate
letter per person; without a matching recipient it asks the relative to forward
the named question. It does not infer a recipient's identity from a nickname.
An explicit reply still has to be recorded; no question grants permission.

`instance init --language ru --address informal` connects the shipped Russian
pack and selects ты; `formal` (default) selects вы. `names[].patronymic` is an
optional literal part of a name. Identity proposals compare all names across
scripts and report matched fields; only an explicit decision merges people.

Life status is `dead`, `living` or `unknown` and is assessed after identity.
`privacy.living_years` in the setting registry defaults to 100 for every intake.
A birth upper bound before current year minus this horizon implies dead for
privacy, not a historical death date. Approximate births use a five-year margin; after-dates have no historic upper bound.
The family reader and signed-in desk also use `privacy.family_years` (default
75) for people whose status is unestablished, using a recorded birth. Reader
estimates, amendments and inferred identity dates provide no life evidence.
Family declarations and refusals survive a merge. A precautionary import flag
leaves status unknown. At home, an explicit death decision on the canonical
card can resolve a merged participant's protection. Outside, each separate
original card in the merge must have its own grounds for death. A retained
imported alias can use its active card's dated age bound. When both original
versions are beyond the horizon, contradictory dates in a merge can still
establish deceased status for disclosure.
An attributed participant was born by the latest possible date of the act.
A verified stated age in a dated record can tighten that bound. A child's
recorded birth bounds a parent across a verified link. A baptism can date a
parent when the act names both people and supports that link and the child's
dated event. The family display also uses its own attributed memory and kinship.
At home, a chapter can show an archival paper with a recorded date beyond the
family horizon even when the corpus has no tree links for its subjects. The
chapter's cast is not evidence of who appears on the paper. Protected records
and papers with identified protected participants stay closed. The outside
reader still requires structured attribution independently of the paper's age.
A paper names its recorded participants and their accepted identity aliases.
A probable identity keeps separate cards and can suggest kinship, with its
explanation on the private card. A doubtful identity, proposed event or date
in free text supplies no bound. Disagreeing recorded births retain the youngest year.
`privacy.json` may hold `life_decisions`: `{person, status, scope, basis, by, at, revoked}`.
Use `home` for a death decision based on the family age horizon and `everywhere`
for recorded death or an established age beyond the common horizon. Living and
unknown decisions protect in both views. Legacy death decisions missing scope
continue in the family view until the author reviews their basis. Setting revoked=true cancels a decision.
An explicit living privacy declaration overrides derived death classifications.
Unknown remains distinct and receives the same reader protection as living.

A literal text document excerpt names record `excerpt` field keys. The record's
`field_subjects` assigns canonical people to each selected field; every displayed
reading must equal that literal field. An excerpt carries no full reading, scan,
asset or full-sheet link. Its closure includes only those fields' subjects plus
any additional author-declared subjects; a full sheet retains every subject.
Documents about protected people are excluded in every display. A home paper
copied from the family's feedback inbox remains protected, including an excerpt
from it. A separate account may tell the kinship.
Document subjects also accumulate from card galleries, chapter attachments and
facts and family relationships citing their sources. Shared record, source and scan references retain the
union of these subjects in both reader modes; a protected attachment cannot be
released through an ancestor's gallery. Unattached documents remain withheld.
Public census and family annex records need `subjects_complete: true`, with
children and other household members included. Recognized protected names in
the paper's literal words also withhold the public full document.
A protected person's citation can be treated as an inference from someone
else's paper when the canonical record lists every subject and marks it
`subjects_complete: true`. A citation of the person's own name or event still
counts as their paper.
A source or record whose `subjects` name everybody it is about stays theirs when a
living relative's told fact infers from it ("his father was …"): a fact is no
likeness. It stays withheld when it states no subjects, when the living person's own
name or event cites it, or when its own words name that person. `instance check`
names the papers withheld for such a fact alone and how to state their subjects.
Image crops still need a reviewed derivative route; this text route cannot certify pixels.

The family gate produces a publication capability from a private input snapshot.
Only `instance/writer.py` writes family data in engine code, validating the changed
items. Other drafts do not block intake; family agents may hand-edit inputs. The
output boundary, not sole authorship, holds the trust promises in `docs/gate.md`.
Writer/output discipline is held by engine review and the retained data journey.
Reader fields are default-deny declarations in `instance/publication.py`: unknown
fields disappear at every depth; scalar declarations reject nested surfaces.
Outside the family, living and unknown people project to names and kinship.
The public reader withholds their documents. Structured addresses remain excluded.
Canonical IDs and local symbols resolve independently of chapter.people; document
record mappings, picture subjects, mini-trees and covers also participate.

All declared text (all languages, captions, metadata, children's layers and literal
record pages) is literal NFC text, escaped by rendering. Text-form lint is
removed; undeclared fields still disappear. Restriction and name matches feed a nonblocking
review worklist. Clean output requires independent attestations bound to displayed
page and image bytes, language and scoped safety inputs; unreviewed output is preview.
`method/vocabulary.toml` supplies method enums and delivered
method vocabulary (`research vocabulary`). Probabilities are finite [0,1]; accepted
ones must be at least .5 with sources, basis and decision. JSON NaN/Infinity fail.
Acceptance applies recursively across all engine collections; quoted originals
are raw evidence, not engine acceptance decisions.

Output directories contain immutable `.generations/<digest>/` plus atomically
replaced `CURRENT.json`. Input fingerprints include permission/restriction bytes,
config and packs for snapshot consistency; provenance records engine version and
method hash, not source-code comments. Payload digests bind the exact generation.
Inputs are rechecked immediately before commit. A uses manifest records each shown
item/person/field/permission. Checked consumption refuses withdrawn uses or changed
payloads and names removals; unrelated edits make it outdated and still readable.
Diagnostics carry `output.state=preview` and a current blocked/clear verdict.
An external/static copy and direct filesystem reads outside the engine cannot be
revoked locally. See [gate guarantees and extension rules](gate.md).

**Family archive declaration (`paths.archive_rights`, default `family/archive-rights.json`)**

One storage-only object declares `schema_version: 1`, `kind: family-photograph`,
`holder`, `declared_by`, ISO dates `declared_at` and `effective_from`, and boolean
`permissions` (`family_app`, `processing`, `colourisation`). These cover
family display, commissioned restoration and added colour, respectively.
A registered family frame binds `family_photographs[asset].original` and
`original_sha256` to the archived file. A decision attached to a specific
image governs its uses within the archive permissions. The declaration binds
publication and chapter approvals and stays in storage. Original archive bytes
remain untouched.

A living or unknown person opens «Ещё» → «Настройки» to see their photo
choice, who recorded it and when. A change takes a separate save. The keeper
can select another person there to record their word. The choice is a
private `photo_choice` feedback envelope. `photo_choice_allowed` records on or off.
`photo_choice_mode` records `self` or `by_word` with the keeper's
authenticated identity. The server records `sender` and `received_at`.
A published shared desk can bind `publication.shared_person` to one person.
It records `self` with the shared entry named in `sender`. The binding
authorizes photo choices for that person alone.
The latest choice follows the person's canonical ID. Off retains the original
and hides the restoration in the family view. When the person sent the
photograph, intake binds their ID as `received_from_person`. Without a
recorded choice, the archive declaration governs. Public output still gives
outsiders only a living or unknown person's name and kinship.

**Family photograph intake (`intake photo`)**

Attach a local file to working-tree person IDs with `--person` (repeat for a
group), `--caption`, `--received-from` and optional `--when` (literal date or
era). `--table` reads UTF-8 CSV or TSV with columns `file`, `people`, `caption`,
`received_from` and optional `when`. Relative files resolve beside the table;
`people` is a space-separated list of working IDs. A batch is one writer
transaction. Replaying the same bytes, subjects, caption, date and attribution
keeps one attachment. The effective archive declaration supplies family-app rights.

`paths.gallery` stores a `family_photographs` map keyed by the local asset
path. Each entry binds every identified person, the caption, date or era,
private receipt attribution, original path under `paths.originals`, and
original and display SHA-256. The writer preserves the original byte for byte.
If the original cannot safely travel as reader media, the `images` extra makes
a metadata-free display image under `paths.media`. We append the same image to
each identified person's card, following explicit identity merges. The family
display includes living subjects' photographs. A public projection excludes
frames that include anyone whose death is unestablished. The photo route
does not grant permission to show documents or addresses.

**Scenario (`feeds/<id>/scenario.json`)**

An authored scenario holds `level` (card/page/feed), `basis` (case, version,
record and person locators), `through_object`, `rows`, `hardship_map`, and
`not_taken` (each fact's locator, reason and destination, usually More).
Each row carries a stable chapter id, hero, want/fear, turn, support locators,
versions, document placements, windows into daily life, and a children's
question. These are author judgements, not generated facts. The pipeline hashes
scenario.json with the other catalogs; a change invalidates prior approvals.
The method (`story-scenario`) now writes a feed as plain files in the feed's
`studio/`: the land timeline (`canvas.md`), family questions, verified echoes, the plan
and chapter strips in the skill's layout. `feed chapters` imports the strips; a feed may have no `scenario.json`.
The writer also hands in `studio/joints.md`, the sentences that join two
facts with each link's weight, for the researcher's check; one reader then
reads the whole storyboard before the family and hands in a table
(`docs/feed-studio.md`).

`feed pages [id]` exposes materialized chapters in order plus the explicit
`chapters[].hardships` annotations (kind, people, description). Missing
annotations are reported as unassessed pages; no deaths are inferred from prose.
`familiar feed rhythm [id]` measures the full text in the source language and
reports separate children's words, paragraphs, look and play beats, draft
frames, the longest uninterrupted paragraph run and feed medians. Two advisory
counts give chapters naming a tree person in the first paragraph and chapters
with a placed paper cut (`R:`). Rhythm and storyboard also show
[advisory prose cues by chapter and age layer](feed-studio.md#the-readers-pass).
The investigation links to the strip of beats on the local desk.
The six advisory settings are `story.max_words` (200),
`story.max_paragraph_words` (55), `story.max_text_run` (2),
`story.min_look_do` (3, including frames), `story.max_kids_words` (80)
and `story.max_no_do_run` (1). Folded side stories and supplementary text
do not count toward the chapter's rhythm.
`feed accept ID --stage reading --pages CHAPTER_ID ...` updates only those
pages; a whole-feed acceptance omits --pages. Unknown ids fail without writing.
`feed doc ID KEY --index READING --source SOURCE --where LOCATOR` creates an
index-only document with `kind=index` and `image_seen=false`, without assets.
`tree person ID` retains names/events, graph claims/links, sources, version
weights, touching cases, questions and records, with file locators; missing
weights stay unknown. `pack calendar YYYY-MM-DD --country CC --style
julian|gregorian` resolves a covering pack before converting; calendar choice
must come from reading the register. Church seasons/fasts remain explicit gaps
unless the pack supplies computable tables.

**Deferred parish norm form**

`research norm` needs a read-only index collection: stable entry id, source and
page/line locator, parish/place, record kind, literal date with calendar style,
normalized date, person and household ids, and explicit coverage intervals,
missing pages and indexing fraction. A household link must carry its evidence
and uncertainty so birth intervals do not merge namesakes. Counts must return
the denominator and coverage. Current instance forms have no such collection;
therefore the command remains planned.


Feed materialization: `feed build [id] --out DIR` commits `feeds.json` and
`status.json` in a checked generation below DIR (default paths.build/feeds). No family script is executed.
`feed read --out DIR` verifies a stored catalogue and returns each feed with
its stored `output` state and the units awaiting reading.
`feed status [id]` diagnoses the selected feeds' per-chapter fingerprints, pending
stages and translation gaps. `feed translate ID LANG UNIT TEXT` saves one unit
under the studio import lock. `feed accept ID --stage STAGE` records a human or
agent review against the current dependencies; it is never called by build.
`feed new ID`, `feed person ID PERSON --name SOURCE_FORM`, and
`feed doc ID KEY FRAME BOX READING` prepare authored catalogs. The last one also
enters the cut and its frame in the media manifest. Cropping requires Pillow. They intentionally edit author data, unlike build/status.

`paths.feed_graph` optionally supplies an already materialized graph; without it,
person IDs come from snapshot people and evidence. `paths.media_archive` supplies
parked local assets. Defaults are export/graph.json and media-archive. Both follow
the instance path confinement and explicit host mapping contract.
Translations use `_source` as the source-snapshot key, independently of the
configured source language. Catalogs use stable corpus record IDs, never paths.
Crop indices use explicit `index_base`, defaulting to one-based; `field` is literal data. Build preserves order and chapter/catalog content.
The guest branch retains the fictional-family flag on its profile and
the fictional notice on its document pages. Each guest reading uses
the subjects and permissions of its own paragraph or fact.

A first visit opens the full story. Readers under 14 start with the short
reading when available. A saved choice takes precedence until the reader
selects a person or follows a personal link with a known birth year.

Placed paper cuts appear in both reading modes by default. In the children's mode,
placed cuts use the four-crop chapter allowance first. For unplaced papers,
`kids: true` selects crops in catalogue order from the remaining allowance.
Without marks, the default unplaced selection is the first record and its
first extra crop. `kidsRecords: false` hides all chapter records.


JSON objects may carry `_about` and `fictional` metadata. Required fields are
marked R, optional fields O; empty arrays are valid unless stated otherwise.
Ids are nonempty strings unique within their kind. `records` is recursive;
each record id equals its filename stem, unique throughout that root.
`provenance` is a nonempty array of record ids, memory **item** ids, import ids,
or `host`. Version arguments additionally accept `pack:<pack>/<source>`;
this qualified syntax identifies a pack source, not proof of its historical claim.

**Intake additions**

`intake memory input.toml` or `input.json`: id, told_by, date, items (id,
text, strength, witness defaulting to told_by), people (local id, optional existing person id, sex, living, names,
events, notes), families (id, husband/wife local ids, children local ids,
provenance). Each name/event/note and family cites memory item ids in
provenance. An unnamed remembered person has names = []. Missing living
status defaults true for privacy. No text inference is performed.
An item with `role: note` and a local or working-tree `person` ID contributes
its literal text as a card fact using the optional `label`. `status: possible`
or `strength: hearsay` retains it as a hypothesis. Search-only memory does
not contribute card facts. `--original` saves the source file byte for byte,
including JSON archives whose fields do not follow Familiar's form.

**Kin Sheet 1 — лист родных.** A table is a telling, never a tree import.
`intake table relatives.xlsx --id relatives --told-by host --date YYYY-MM-DD
--language ru [--mapping columns.toml]` prepares private
`.state/intake/table-relatives/{memory.toml,reading.json,original.xlsx}`;
CSV/TSV use the same route. First nonempty row per sheet is the header.
Review the editable memory TOML and the complete addressed cell ledger, then
`intake memory .state/intake/table-relatives/memory.toml --original
.state/intake/table-relatives/original.xlsx`. Its SHA-256 binds the original;
acceptance copies it under originals and repeated acceptance is unchanged.
Preparation does not mutate the tree; it refuses replacement of a different draft.
Unknown headers are notes; `columns."Sheet1!A"="person"` in a separate TOML
mapping overrides a column (roles: person, person_kin, kin, birth, death,
birth_place, death_place, place, notes, witness, living).
Missing person columns reject together with all cell findings.
Every nonempty cell is an attributed literal item or addressed loss (headers).
Raw Excel serial, date format, rendered text and link remain with the item;
unsupported displays and cached formulas are reported. Excel display locale
is not stored reliably: d mmmm yyyy assumes Russian, builtin 14 assumes US;
other date displays stay raw with a loss, never a fabricated display.
Unambiguous parent/grandparent items without doubt default to firm, assuming
acquaintance; other items are hearsay. Every item names the applied rule and
witness; reviewers must check this assumption. Exact textual/Excel dates become
events. Doubtful dates and shared birth/death places stay card facts with status,
never accepted events. A dash is an addressed empty-value loss. Parsed names use title case; literal items retain exact spelling. Pack-labelled card facts
exclude duplicate names and events; narrator questions are separate from reviewer hints.
Dictionary paths create bridges. Patronymic, an exact surname or neighbouring surname context and compatible
generations can propose a family in `relationship_hypotheses`; `enabled=false`
removes that family and both card notes before acceptance. Similar surnames never merge.
No name matches merge people. The narrator is living and anchors the tree; memory
may name `narrator` by local person id (or `told_by` matching that key).
Unnamed bridge people carry `placeholder` in the family language, never an invented
name. Intake-generated facts, families and parent edges carry `derived=true` and
`basis` (one family-language rationale); narrator statements omit `derived`, even
when doubtful. Draft `narrator` is a local id; accepted metadata `narrator` and
`root` are canonical ids. Working graph `narrator`, `defaultViewer` and `root`
resolve identity aliases. Reader projection must retain `placeholder`, `derived`,
`basis`, `narrator` and `defaultViewer`; the display owns kin labels and layout.
Other life status is unknown unless explicitly supplied;
existing living protections apply to this ordinary memory intake.
`forms/kin-sheet.csv` is the blank Russian template: одна строка — один человек,
сомнение помечать «?», ничего не выдумывать, пустое оставлять пустым.
RU synonyms and kin paths, PL/EN template headers live in language packs.
The host downloads Google Sheets: public sheets offer `.../export?format=xlsx`.
No network or automatic identity acceptance. External links stay in literal items
and private reading-report research leads; card prose points to the original cell.
`research form research-permission.json` supplies a short permission form; save it
at `paths.research_permission` (default `family/research-permission.json`). It records
authorizer, recipient, date, transmission, research and personal-show scope, excluding
publication. Summary reports its presence. It grants no publication permission;
document and address exclusions and independent reading remain required.
Initialization supplies `* -text` git attributes and ignores environment, state, build
and default reader-output directories, preserving any existing git policy files.

`intake paper reading.toml --original scan`: id, people/families as above,
record (title, source, language, fields, reading, doubt, people mapping literal
names to local ids). Reading and literal fields must be supplied by a reader.
Original bytes are preserved under originals/<id>/; the record id is the intake
id. Claims cite that id. Torn text stays in fields/reading and doubt.

`intake gedcom file --id id --living-years 100 --as-of YYYY-MM-DD` accepts UTF-8
GEDCOM, preserves original bytes under imports/<id>/ and emits an import
manifest. Supported individual names, sex, inline notes, dated/placed events,
family spouses, children and union events normalize into snapshot forms.
`_MARNM` becomes a married name, and `EVEN/TYPE` preserves the event description.
`PHRASE` wording survives in attributed notes beside its full tag path and parent
value, including unsupported adoption/role enums. Union notes remain in the
snapshot; they have no public reader declaration. Preserving a phrase does not
interpret its role or create an adoption relationship; unsupported parent tags
still appear in the loss report.
GEDCOM claims and imported kinship default to hypotheses attributed to their
GEDCOM source; `intake gedcom --own` declares the
family's own tree, whose claims enter as firm family statements instead;
inline/referenced `SOUR` titles,
`PAGE` and `QUAY` remain source text, never family testimony or a weight.
Unrepresented tags (including subfields of supported tags) appear with counts
in .state/intake/<id>.json. A tag retained only in the original is a loss from
the normalized forms. Unknown birth defaults living; otherwise no death and
latest birth year newer than as-of year minus threshold means living.

`intake kinship-case CASE --id ID` previews a UTF-8 register migration. With
`--apply` one writer transaction preserves the full case ZIP in imports and
saves namespaced cards, life decisions, attributed records, versions and
coverage journals. Distinct candidates stay separate, dependent copies share
one argument chain, and contradicted links stay in the research versions.
See [Move a kinship research case](moving-from-kinship-research.md).

Reports in .state/intake include digest, counts, losses, next_step and
candidates. A repeated id with identical content is idempotent; changed content
requires a new id. Existing IDs must be explicitly declared via existing;
names alone never merge. Candidates use canonical, alias, sources, evidence,
next_test and status=candidate. They are proposals for identity_decisions.merges,
never automatically accepted. `research form identity.json` lists the required
presentation and decision fields. An accepted identity redirects both edge
endpoint spellings and families, retains both sets of names/events/claims, and
resolves old document references to the active canonical card. Removing the
decision restores the unchanged source cards. Identity acceptance does not
promote the imported claims to accepted facts.

**Probable branches in the tree.** Two links draw a found branch above a family person
before it is proven; the drawing follows the weight (0.5+ solid, 0.3–0.5 dotted, below
0.3 not drawn). The weight is the weight of the version, not a confidence in each link.
- *Accepted identity with a weight*: below 0.9 the merge weighs on exactly the links a line crosses
  between the two cards. Parents known by one card hang over the children known by the other with no
  more than the merge's weight; when the card with the parents knows children too, the other card's
  children carry the cap instead. Links within one card, an identity from 0.9 and a family's own
  confirmation change nothing; a lower weight written on a link stays.
- *Probable identity*: a `merges[]` entry with `status: "probable"`, `weight` 0.3–0.5,
  `basis` and `sources`. The found card leaves the tree (its id becomes an alias, its
  facts are not merged); its parents hang above the family person on a junction with the
  version's weight, and the card's "More" names the found person with the basis. From
  0.5 write an accepted merge; below 0.3 the cards stay apart. Use it when a found
  person is probably someone the family already has.
- *Origin with missing generations*: an association `possible_ancestor` (`from` the
  ancestor, `to` the family person, `weight`, `missing`, optional `missing_max`,
  `basis`, `sources`). The reader draws the missing generations as haze, so the
  ancestor and his own tree stand beyond the gap. A long gap opens in one step
  and keeps a row for each missing generation, with century marks when its
  ends can be dated. The depth readout and kinship count the same generations.
  Anchor on the person every
  candidate path goes through. `possible_parent` is the same link with no missing
  generation. Use it when the line leads into a nest but nobody knows the parent.
- *One of the possible branches*: when a person has nobody above and the leading
  origin (the largest weight among its `possible_ancestor`/`possible_parent` links) is
  below 0.3, that one link from 0.1 is drawn fainter than a dotted line (pale cards,
  thick haze); "More" says "one of the possible branches". Below 0.1 nothing is drawn.
  The anchor shows the way down through the missing generations to the person.
- *The family's main line*: `main_line: true` on a `possible_parent`,
  `possible_ancestor` or probable identity marks the version the family chose as its
  working one. It is drawn as the main branch (a probable line in the line's colour)
  whatever its weight, which stays honest in "More". Inside it every link keeps its own
  form: a document solid, an assumption dotted with a light haze behind the card, a
  missing generation as haze. A chain of possible parents one above another is drawn link
  by link; each free line takes its leading link from 0.1. A probable identity on the
  main line applies below 0.3; from 0.5 it may stay probable (facts kept apart).
The snapshot additionally retains display/tag/plain adapter fields for the
current graph builder. Contributions preserve attributed claim sources in the
derived graph. Intake does not establish document identity or kinship truth.

**Documentary decisions and card documents.** `research form contribution.json`
supplies the form for `research contribute FILE.json`. The writer saves a new
attributed package, validates it atomically and leaves the snapshot untouched.
`families[]` adds spouse unions: `id`, `husband`, `wife` (existing IDs or people
from the same package), `status`, `text`, `sources`, `basis`, and `weight` (0–1;
0.5 and above solid, 0.3–0.5 dashed). Add known children through ordinary `edges`;
a spouse union alone does not establish parenthood.
`relationship_decisions[]` selects exactly one existing union (`family`) or
parent/child pair; `previous_status` protects against stale decisions. Sources,
status, plain text and basis are required. `main_line: true` or `false` moves the
family's choice between a person's links; a link put below 0.3 or refused leaves
the main line by itself. Old link data stays in derived history;
accepting a union does not accept its parent links. `fact_replacements[]` names
one prior text/source set, its replacement and a retirement reason; the old fact
survives in `retiredFacts`. `events` adds dated, record-backed person events.
A documentary birth or death replaces earlier events of its own type on the
same card. The superseded readings remain in their original inputs.
The merge first resolves package additions, including forward references.
Decisions, replacements and dated revisions then follow ascending relative
package paths (case-folded, with the original spelling as the tiebreaker).
A package that cannot apply its revisions leaves no additions behind.
Removing a contribution restores the unchanged inputs.

`research form document` supplies the form for `research document
FILE.json --author ID`: canonical `record`, existing canonical `subjects`, optional
`snippets` with file, caption and literal read. File names are relative to the
form. A JSON array of forms saves all records, sources, per-person attachments
and checksummed PNG/JPEG/WebP cut-outs in one transaction with a shared manifest.
Existing records, contributions and media are refused; use a new ID. A document
attachment itself establishes no identity or relationship. The usual accumulated
subject and living-document exclusions apply to its reading, scan and source link.
Record `subjects` accepts canonical ID strings for attachments; structured roles
still require the literal `written` name. Attaching a card invents neither.
With empty `subjects`, give `record.place_scope` as `{"place": "Ponta do Moinho", "surname": "Calhau"}`.
The corpus keeps the literal reading as text and retains any private cut-outs.
Coverage and the family reader use the recorded place. An explicit subject
link can also bring the paper to a person's card. In the corpus use
`record_role: research-trace` for search result screens, finding aids used for
a search, and coverage captures. These stay in research and are excluded from
the count of held papers.

**Person (`tree_snapshot/people.json`, wrapper `people[]`)**

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `id` | R | Stable person id | always |
| `sex` | R | Recorded sex or unknown | permission:sex |
| `living` | R | Boolean living status | never |
| `names[]` | R | given, surname, type (birth/married/as-written/recorded/indexed), provenance; optional `lang` of a reader form | always |
| `events[]` | R | Events below | permission:events |
| `notes[]` | R | text and provenance | permission:notes |

**Family (`families.json`, wrapper `families[]`)**

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `id` | R | Stable family id | kinship always; events require subject policy |
| `husband, wife` | O | Person ids or null; no placeholder people | kinship always; events require subject policy |
| `children[]` | R | Person ids | kinship always; events require subject policy |
| `events[]` | R | Events of the union | kinship always; events require subject policy |
| `provenance[]` | R | Ground for family assertions | kinship always; events require subject policy |

**Event**

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `type` | R | Event kind | permission for living subject; always for deceased |
| `date` | R | Literal date text, including uncertainty | permission for living subject; always for deceased |
| `place` | O | Place text or null; a map may be absent | permission for living subject; always for deceased |
| `provenance[]` | R | Ground for the assertion | permission for living subject; always for deceased |
| `value, note` | O | Recorded value and explanation | permission for living subject; always for deceased |
| `open_question` | O | Id in versions; unresolved place may remain null | permission for living subject; always for deceased |

**Evidence graph (`evidence`)**

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `sources[]` | O | id, kind, record id; memory points to memory item; import points to an import manifest, never a fabricated document | declared graph projection; research/context/withdrawals never |
| `edges[]` | R | type, from/to person ids, sources, confidence (same/probable/possible) | declared graph projection; research/context/withdrawals never |
| `people, context` | O | Additional graph assertions and context | declared graph projection; research/context/withdrawals never |
| `remove_edges[], research[]` | O | Withdrawals; case and question links | declared graph projection; research/context/withdrawals never |

**Memory (`memory/*.json`)**

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `id, told_by, date` | R | Telling id, narrator, telling date | never (research only) |
| `items[]` | R | id, text, strength (firm/hearsay), witness (how teller could know), layers (skeleton/attribute) | never (research only) |
| `blanks[]` | O | person and the field the telling left empty | never (research only) |

**Read record (`records/**/*.json`)**

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `id` | R | Filename stem | never for living subjects; declared record projection otherwise |
| `kind` | R | home-paper / archive-record / index-entry | never for living subjects; declared record projection otherwise |
| `title` | R | Document title | never for living subjects; declared record projection otherwise |
| `source` | R | Holder/archive locator, received date, description, image or null | never for living subjects; declared record projection otherwise |
| `language[]` | R | Document languages | never for living subjects; declared record projection otherwise |
| `fields` | R | Literal field names and readings | never for living subjects; declared record projection otherwise |
| `reading` | R | Literal reading, or empty when nonempty literal fields are preserved; empty reading and fields together fail | never for living subjects; declared record projection otherwise |
| `doubt[]` | O | field and explanation of uncertain letters | never for living subjects; declared record projection otherwise |
| `people` | O | Written name to person id mapping | never for living subjects; declared record projection otherwise |
| `person, events[], relatives[], match, privacy` | O | Extraction, identity assessment and publication restrictions | never for living subjects; declared record projection otherwise |

Missing descriptive source fields are null, not a reason to discard a record.
Name components, sex and event dates may be absent/null; names, event types,
provenance and collection structure remain required. A record with literal
fields needs no `reading`; null/absent reading is valid with nonempty fields.
Wrong field types still fail; no name, date or sex is inferred.

Records, version questions/alternatives and searches may carry optional
`interest: {level, tell}`: finite level 0–1 and one line of what to tell.
Either member or the object may be null/absent (unassessed). This is editorial
interest, separate from probability, retained for the story-scenario shortlist
and never used to discard research or automatically select a chapter. It is
research metadata and has no reader projection. `research form record.json`,
`version.json`, `search.json` and `paper.toml` show the supplied forms.

**Open question (`versions/*.json`)**

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `id, title, line, people[], status` | R | Question identity, scope and current status | never (research only) |
| `unknown_weight` | R | Share reserved for unknown alternatives | never (research only) |
| `versions[]` | R | id, label, weight, for/against arrays of text and sources; optional state, people, place, reading | never (research only) |
| `tests[]` | R | Next discriminating tests: text, where, would | never (research only) |
| `updated, summary, advice[]` | O | Revision date, orientation and recommendations | never (research only) |
| `story_choice` | O | The version the story tells: version, by (`weight`, or `interest` among versions of at least half the heaviest weight), basis, date; never a weight ([method](research-coverage.md#when-the-family-can-say-no-more)) | never (research only) |

**Search and coverage (`searches/*.jsonl`)**

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `id, at, by, source, question, query, hits` | R | Search identity, time, executor `{agent, model, effort}`, region catalogue source id, question id, actual query and hit count | never (research only) |
| `people[]` | O | Tree ids the search was run for; `people_basis` (declared, inferred, unresolved) after migration. `research coverage` reads it | never (research only) |
| `coverage` | R | Actual read scope: years, forms, read, note; optional indexed/total counts | never (research only) |
| `meaning` | R for zero hits | What absence can and cannot establish | never (research only) |
| `strict, control, saved[], result` | O | Matching mode, positive control, record ids and result | never (research only) |

**Case (`cases/*.json`)**

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `id, question` | R | Case and open-question id | never (research only) |
| `state` | R | open / waiting-for-family / bridged / review / waiting / closed | never (research only) |
| `waiting_on` | R when waiting-for-family | Request id | never (research only) |
| `story_level` | R | card / story-page / feed | never (research only) |
| `basis[]` | R | Provenance supporting the level | never (research only) |
| `narrative` | O | Companion working Markdown, not machine state | never (research only) |

**Research additions (existing field changed: case state enum only)**

Cases add `outcome` (required nonempty text when closed), `waiting` (required
when waiting: reason, resumes_on, holder = family/source-access/reviewer),
optional `budget` (unit, finite nonnegative limit and spent, checkpoint).
Spent may exceed limit: this records exhaustion, never erases work already done.
Legacy waiting-for-family remains valid with its request reference.

Version arguments add required `dependency_group`: arguments from the same
original, including copies/indexes/readings, share this group and count once.
An argument's `sources[]` may also name `search:<id>` for a saved search with
positive hits. This is weak index support, not a read original or documentary
acceptance; record the limitation in argument text and keep its weight low.
Copies and index rows from one source share `dependency_group`. No conversion
of every hit to a record is required. Missing, empty or inaccessible searches
cannot supply this positive support. There is no automatic weight arithmetic.
Tests add required `outcomes[]`: kind, observation, nonempty effects[]. Include
positive, contrary, unavailable and unreadable. Each effect names version
(version id or unknown), change (raise/lower/unchanged/reconsider), reason.
Existing text/where/would remain descriptive; no automatic weight arithmetic.

Cases add optional `second_looks[]`: id, claim, scope, inspected[] (nonempty
locators), missing[] (may be empty), objections[] (may be empty; text, locator,
strength strong/moderate/weak), verdict correct/contested/error, next_test,
owner_response {state, text}. Use state=pending with an explicit pending text
until the owner answers; a reviewer cannot impersonate the owner.

`research packet --case <id>` or `--people <ids>` assembles a private preview.
For a brief, use `research packet --people p-rosa --kin-only` (5000 characters
by default, plain text or `--json`). It reads the applied tree and selected
questions without running the publication checks. The host can remember the
plain report while the working files stand. JSON and full packets read afresh.

The opening `kin` lines number people once. An asterisk marks the focus.
Each parent link gives its own status. Siblings may share only one parent,
and both links must hold. Two parents on a card imply no marriage. Dates
and places retain their event labels. Card estimates, hypotheses and conflicting
readings carry their qualifications. Living and unknown cards contribute names
and kinship only to this summary. Brackets give IDs for follow-up with
`research person ID --papers`. The household and `version_index` are excerpts.
An ellipsis can stand for the rest of a label or a whole question after its ID.
`argument_samples` quotes grounds with their direction, without recalculating
weights. `skipped` counts budget omissions in the summary and protected questions.

The full packet always reports the diagnostic verdict. `--mode owner` offers
linked records, testimony, cards and selected arguments before wider collections.
`--mode second-look` starts with literal record fields, testimony and search
coverage. It withholds working cards, links and arguments. Save an independent
evidence table before opening `--stage argument`, which also unlocks the household.
Earlier reviews and stories stay closed. This is an agent protocol. The
engine cannot judge whether a literal reading contains interpretation.

`--max-chars` bounds the serialized packet (default 24000, minimum 1000).
The omission manifest counts whole entries left out by collection separately
from the excerpts. Use the linked IDs and relative locators or repeat with a
larger budget. A JSONL line number starts at one. Missing collections are named.
Original images are referenced, never certified as read by packet assembly.

<!-- PRD_ANCHOR: PERSON-CARD -->
<a id="person-card"></a>

`research person <ID-or-name>` answers on one screen of plain text: who the
person is with the nearest kin, the card dates supplemented by an unambiguous
recorded birth or death when the display has no date and permits showing
one, each recorded question
with its versions by weight and what is still to ask, and the cited papers
with the address of a copy and of the record. A name borne by several people
lists them with their IDs. A living or unknown person gets name and kinship
only. `--papers` lists every paper. A repeated question is answered from the
remembered report while the family's files have not changed.

`research person <ID-or-name> --wide` is the story author's private discovery card.
It works for a person absent from the tree too. It keeps parents, spouses,
children, siblings and half-siblings with their attributed relation status;
`--relative ID` adds a candidate research seed without asserting kinship.
It searches canonical research inputs and extra collections declared by the
family, including unlinked observations and surname neighbours. `--alias NAME`
adds a spelling; the engine never rejects a hit for a conflicting date, parent
or place. Recorded versions, weights, literal fields and match qualifications
remain at their source; missing weights stay unknown. Retrieval is not an
identity or kinship decision.

`research person ID --said` lists as plain text only what the family itself said:
words filed on the person's card, items of `family/memory`, questions asked and
their answers. A similar name stands apart for the author to check. Notes kept
elsewhere join through a `[[research.person_card.sources]]` row with
`kind = "memory"`. A living or unknown person gets no list.

Default canonical discovery includes both JSON and JSONL (including the search
log); coverage counts read files and retains each matching line's locator.
`research form search` (or `search.json`) supplies fields and storage instructions.

The front table repeats literal family fields and typed relatives of direct
name/relative hits, with their source locators and recorded match levels.
Grouping identical written family fields is not a merger of people; a parent's
surname is never inferred from a child's. A second table quotes version labels,
supplied weights and the unknown share, without reweighting them. Unlabelled
cells and free prose remain in the observations for the author to interpret.

Configuration belongs to `familiar.toml`, for example (invented family):

```toml
[research.person_card.aliases]
"Bea Example" = ["Beatrice Example"]

[[research.person_card.sources]]
id = "old-readings"
path = "research/readings"
glob = "**/*.md"
historical = true

[[research.person_card.sources]]
id = "village-index"
path = "research/village.json"
historical = true
```

Each source has a unique `id`, `path` relative to the family, or `path_key`
with an optional path confined below that declared instance/host root. Hidden
directories are skipped; use `exclude` glob patterns to skip other caches.
JSON arrays/containers split into whole observations (optional `pointer` selects
a subtree); JSONL uses line locators. Text retains complete matching paragraphs
or table rows and exact line ranges, retaining context under matching person
headings (`heading_context = false` disables that expansion; context collections
default to it disabled). SQLite requires `format = "sqlite"` and a
single `query = "SELECT ..."`; it opens with `mode=ro`, `immutable=1` and `query_only`, optional
`key` names a stable row ID, and `decode = ["payload"]` parses JSON columns.
A nonempty WAL is an explicit access gap: supply a checkpointed snapshot;
the card never checkpoints or creates database sidecars. A source changing
during a read is reported and its observations discarded.
For imported record histories, `record_arrays = { "/previous" = "/record" }`
declares arrays of independent observations: each payload has its exact nested
locator, each container's remaining context is retained in `origins`, and the
parent lists its `expanded_arrays` rather than repeating their bodies. A matched
parent retains every historical payload without a second name/date filter.
Privacy is assessed separately on each payload and its container context;
unexpanded nested protected records conservatively close the containing body.
`kind` labels a collection; `terms` adds place or context search terms; `include`
explicitly includes an entire small context source. Matching is token based,
case/diacritic folded; it is not transliteration or fuzzy identity matching.
An alias that contains just a surname broadens retrieval deliberately.
Optional `people` limits a collection to named queries/IDs, with a visible
out-of-scope coverage mark. `reference_roots` lists additional relative family
directories for resolving old copy pointers; file-relative pointers are also
checked. A `kind = "context"` source alone may declare `context_fields` to show
just, for example, its title; the remaining field names and exact full-content
locator remain in the card. Family record observations are not projected this
way.

`historical = true` declares a family-reviewed historical collection, not an
automatic age inference. Unclassified legacy bodies stay closed by default.
Canonical living/unknown cards expose name and kinship only; protected subject
IDs, known living names, record privacy flags, living-status prose cues and closed-topic cues close
observation bodies with reasons. Name-only hits in historical prose require
review and do not identify that prose with an unknown canonical person.
This diagnostic is a preview, never a checked reader publication or permission
to expose living documents. No source is modified and no URL is fetched.

The default is a reading overview: every open observation has a short excerpt,
retrieval scope and supplied match qualification. Its zero-based row index is
a locator: `--observation N` returns that whole observation with every original
file/line/JSON/SQLite locator, copy pointer and import envelope. Use identical
query/seeds/catalog and unchanged inputs. Closed row indices refer to the
`--full --inline` closed array. Written-name
groups do not merge identities. Story/context row indices point into the same
manifest. Folded counts cover bodies, import envelopes, container context and
copy pointers. Ellipses mark shortened prose; the complete record remains at
its locator. Reader relationship calculation and Russian words are reused
(Node.js required for this part); an absent tree candidate has no asserted kinship.
`--full` restores literal bodies and reversible sharing described below.

`--catalog FILE` trials the same `[research.person_card]` TOML configuration
without changing family settings. Compact JSON on stdout is bounded by
`--max-chars` (default 800000 Unicode characters): all retrieved locators,
closed reasons, unreadable/missing collection coverage and body omissions are
explicit. If even the locator manifest cannot fit, the command fails rather
than claim complete retrieval. Identical observations share locators; distinct
readings are never collapsed. Canonical import envelopes are retained alongside
each representation of the same unchanged observation. By default repeated
data values are shared inside observation data/copies (`$ref` into `shared_values`,
`$literal` escapes a source object); recurring record layouts use
`{"$row": [ID, cells]}` with their exact keys in `value_columns[ID]`.
Repeated HTML, URL and line fragments use `{"$text": parts}`: concatenate the
resolved string parts to recover the exact original, including markup and
uncertain letters. This does not render, clean or shorten the source reading.
Repeated locators use `$Cx` and
`locator_values`, repeated locator prefixes use `@Lx` and `locator_roots`, and closure reason codes
resolve in `closure_reasons`. These are reversible encodings, not abridgements.
Repeated metadata keys are declared once in `table_columns`; the named sections
use arrays in that column order, with null for absent summary metadata. Literal
record fields are unchanged. `--inline` returns object rows, repeated values and
full locators instead. Copy pointers say local, missing, undeclared host
or remote; assembly never claims an image was inspected. An undeclared collection
or unlisted spelling is a coverage gap, not absence of a family record.
`familiar.research.card_context.expand_card` expands a compact card to ordinary
object rows, literal record fields, full locators and written closure reasons,
without opening a family or fetching a URL. The installed journey compares
these observation fields with the inline form from the same installed engine.

Collector records and search journals report form findings as `research_in_progress`
without blocking display, desk, reader, feeds or release; `instance check --path`
remains strict. Explicit references from tree, memory, feeds, cases or versions
adopt research recursively: those inputs must validate and remain stable for output.

`instance check` reports research_ready and next role/skill independently of
chapter readiness: researcher: memory-first, name a bridge paper before indexes;
parish-first researchers select research-versions after inspecting the anchor.

**Request to relatives (`questions/*.json`)**

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `id, case, question` | R | Request, case id and question id | never (research only) |
| `our_version` | R | Our version for relatives to correct | never (research only) |
| `paper` | R | One paper as text, never an array | never (research only) |
| `why_this_paper` | R | Discriminating field expected | never (research only) |
| `outcomes` | R | Answer to next action mapping, >=2 entries including no-paper | never (research only) |
| `addressee, holder_reason` | R | Who and why they may hold the paper | never (research only) |
| `state` | R | draft / asked / answered / not-presented / closed | never (research only) |
| `answer` | R when answered | Id in answers | never (research only) |
| `witness_question, fallback, priority, asked_at, answered_at` | O | Witness-bounded question, alternative, ordering and dates | never (research only) |

**Feed head (`feeds/<id>/feed.json`)**

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `id, title, lead` | R | Feed identity and introduction | declared feed projection; persons/profile stay internal |
| `persons` | R | Local symbol to person id map | declared feed projection; persons/profile stay internal |
| `profile` | R | anchor, readers, kids, pictures, depth, languages, games, names | declared feed projection; persons/profile stay internal |
| `people[], period, line, cover, parts[], gens[]` | O | Presentation order, period, line, cover and divisions | declared feed projection; persons/profile stay internal |

Crop selection uses explicit `index_base` (0 or 1), on a reference or its document;
absence means 1. Snippet `field` never changes indexing. Invalid selections stop
build with a chapter locator. Replacing a full frame under existing crops is
rejected: use a new document key and recrop. Approval fingerprints include authored
scenario/lab/studio inputs, effective settings/rules, records and nested media.
`profile.scripts` optionally maps language tags to Unicode script names for
generation-label validation; the engine assumes no language alphabet.

**Chapter (`chapters.json` array)**

`research form chapters` emits the complete array; `research form chapter`
emits one object to place inside that array.

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `id, title, text, people[], records[]` | R | Identity, prose, local person symbols, document references (doc, pick) | declared chapter projection; unknown fields never |
| `text_kids` | R when kids.layer=separate_text | Separate children prose | declared chapter projection; unknown fields never |
| `year, part, kind, more, ask, picture, flow[], facts[], variants[], places[]` | O | Date/division, expansion, kids block, art, placement, evidence and places; map nullable | declared chapter projection; draft frames only at home |

**Feed document (`documents.json`, keyed by document id)**

`research form documents` emits the complete object, one value under each document id.
`research form document` is the form of the command `research document`.
`research form evidence` emits the `tree/evidence.json` object with sources
and edges arrays; replace the fictional person and source references with saved ids.
A source introduced by intake is declared only by that intake contribution;
evidence edges reference its id without redeclaring it in evidence sources.

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `record, caption, source, snippets[]` | R | Record id, caption, attribution, snippets (asset nullable, field, read) | declared document projection; never for living subjects |
| `full, where, fictional` | O | Full image nullable, locator, invented marker | declared document projection; never for living subjects |

Each `flow` entry follows paragraph `after` (zero-based). A draft frame or
activity can start the chapter at `after: -1`. For example:

```json
{"after": 0, "placeholder": {"kind": "map", "ratio": [4, 3], "says": "The island and its harbour"}}
{"after": 2, "do": {"kind": "game", "key": "ferrolho/amaro-1921"}}
```

Frame kinds are `period-picture`, `drawing`, `map` and `family-photograph`.
`ratio` gives width and height as positive integers, and `says` is one line.
In `do`, `game` names an entry in `play.json` `games`. `spots` and `pano`
name the matching asset key under `spots` or `panos` for the chapter picture or
a figure. The short children's text uses its own paragraphs and keeps the
order of the chapter's beats. Blank lines mark the author's paragraphs.
Continuous children's prose can be split at sentence boundaries for the layout.
Public feed and reader builds name the chapters whose frames need replacing or
removal. The signed-in family desk shows the described frames with either login.

A game with one step and one plain answer opens that answer in place. Give it a
`route` in its entry under `games` to make the answer follow a route on an
existing chapter picture or figure:

```json
{
  "title": "Trace the route",
  "steps": [{"q": "Follow the ship from the island to the mainland.", "choices": [
    {"text": "Show the answer", "outcome": "The ship crossed from the island to the mainland."}
  ]}],
  "truth": {"text": "Amaro paid for the passage himself."},
  "route": {
    "asset": "/pictures/vaqueira-crossing.png",
    "points": [
      {"x": 18, "y": 68, "label": "Ilha Vaqueira"},
      {"x": 81, "y": 32, "label": "Mainland"}
    ]
  }
}
```

Use the picture's registered reader asset and list the stops in travel order.
Open the picture in an image editor, point at each stop and divide its pixel
offset from the upper left by the full width or height, then multiply by 100.
`x` runs right and `y` runs down. Labels may use the game's language rows.
The existing answer button works while the map is a draft, with the picture and
points added together when it is ready.

Chapter `extras[]` carries title/text/more/kids, records and a picture (catalogue
key or image object). An image `orig` may be a local asset string (projected as
an image asset object), or a nested image object; both undergo asset checks.

**Image trust forms.** Pictures use `kind`: `period-picture` (source and open
licence), `family-photograph` (holder; archive registration and rights for restorations of living or unknown subjects),
`document-scan` (record reference, no open licence requirement), or
`generated-reconstruction` (reconstruction=true and disclosure; never a portrait).
Legacy untyped pictures remain period pictures. `subjects[]` names local feed
symbols or canonical person ids; [] explicitly says no people are shown.
Missing subjects beside living people is an unverified association signal.
`media_roots` in familiar.toml is a nonempty list of declared path keys, default
["media", "media_archive"]; each file must exist inside one of these roots.

Records optionally carry `subjects[] = {person, role, written}` for every person
in a marriage, census or newspaper. Legacy `person` and `people` remain valid.
The optional boolean `subjects_complete` attests that the listed `subjects`
cover the whole document, including people written only by initials.
An index-entry can have `saved_result: null`: it is a locator with an unsaved
result, never proof of a read original. A non-null saved_result is a local file
path inside the family or an `archive:` path, never a machine's absolute one,
included in the immutable input snapshot and dependency fingerprint. An entry
that cites a record whose saved result cannot be opened is refused when it is written.
Missing saved results are reported as evidence gaps when used in a feed.
Literal record fields may contain nested maps and lists: every key and leaf is
rendered as escaped text and restriction-scanned, without language filtering.
This does not authorize arbitrary nested metadata in other reader fields.

Restricted vocabulary entries may remain strings or become `{term,
family_person, family_period:[first_year,last_year]}`. The binding exempts only
a chapter explicitly naming that tree person and dated within that period;
undated chapters still require review. It never exempts every use of a surname.
Life status is living/dead/unknown, combined with privacy.living; absent dates
or explicit classification remain unknown and are reported separately.

**Privacy (`privacy`)**

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `closed_topics[]` | O | Family-defined closed subjects | never (research only) |
| `living[]` | O | Person IDs, or objects containing `id`; classifies living people without field permissions | never (research only) |
| `living_rule` | O | Family explanation; cannot weaken TRUST-06 | never (research only) |

**Answer (`answers/*.json`)**

| Field | Required | Meaning | Publication |
|---|---|---|---|
| `id, request, by, at, text` | R | Answer id, request id, narrator, time, actual reply | never (research only) |

Without a permission record a living person is limited to name and kinship.

Reader card surface dictionary (the recursive allow-list is
`instance/publication.py`; unknown nested keys are discarded):

`paths.edition` selects an optional JSON file or a directory of JSON files with
`schema_version: 1` and `people: {person_id: patch}`. Stories on the family
desk compares the current checked graph with the last successful desk build.
New chapters, people, first portraits of deceased people and newly readable
papers appear for seven calendar days from that build (UTC). The first build
establishes a baseline. Stories groups additions of the same kind and day and
shows up to three lines leading to readable destinations.

In the edition, `announcements` pins destinations in reading order and
`hide_announcements` hides them, including pinned ones. Each row names a
`person`, a `paper` (reader source id), or a `feed` with an optional `chapter` id.
A feed without a chapter in the hide list hides news for the whole feed.
Patches can set name, namePresentation, cardPresentation, story, storyMore,
summary, facts, media, illustrations and relationshipUncertain. Story and
storyMore are text or configured language maps; a story can retain the reader's
`\n---\n` separator for its expandable continuation. Card years and dateBasis
are presentation decisions, never research events or life-status evidence.
`birthGuess` is the engine's orientation year for a person without a recorded
birth (`tree/birth_guess.py`, setting `tree.first_child_age`): the first known
child minus a parent's usual age at a first child, else a spouse, brothers and
sisters, then parents; a real date beats a chain of guesses and one timeline
keeps a guessed parent older than every child. Dated things the card itself tells
(a wedding, a baptism, service told by a fact firm or weighted from 0.3) hold the
estimate at or before the latest year they allow, unless close relatives' real years
leave no such year: then the estimate keeps to the relatives and `instance check`
says so. Life assessment never uses these bounds. It is computed at each reader
build after the restriction, rounded to five years, dead-only in a public
projection, and is never stored, a research bound or life-status evidence.
An edition fact list replaces the curated list, retaining only additional facts
explicitly marked `card: true`; evidence statuses and acceptance rules still apply.
Canonical cards win collisions with merged aliases. Duplicate cards across files
are errors. Selected media must have local asset URLs (and optional originalAsset,
full, source IDs, photo flag and title); missing files fail instance validation,
even for private cards. The projection applies the edition inside the privacy
boundary; no caller can reinstate private editorial fields after that boundary.

| Field | Reader meaning and shape | Disclosure |
|---|---|---|
| `placeholder` | family-language role for an unnamed person; fallback is “name not recorded” | name and kinship only |
| `events[].cause` | literal cause of death | same permission as the event |
| `facts[].derived, testimony, basis` | our inference versus firm/uncertain family account, with its reason | same permission as the fact |
| `families[].status, derived, basis` | qualified union; basis may contain narrative | basis requires dead family members in public mode |
| `narrator, defaultViewer` | declared viewer references; absent viewer never implies “your” | kinship only |
| `readerLabels` | language-pack display words | no family data |
| `namePresentation` | display/full/source name, `byLanguage` reader titles, given and birth name parts by language, married surnames by spouse, patronymic, maiden surname, note, sex and marriage flags | reader title for everyone when safe, remaining fields for the family or the deceased |
| `story, storyMore` | multilingual card narrative and expandable continuation | dead only |
| `illustrations[]` | selected attributed images using the image schema | dead only |
| `confirmation` | level, identityAccepted, research, translated basis and source references; does not confirm relatives | dead only |
| `retiredFacts[]` | fact fields plus `retiredBecause`; previous claims, never current facts | dead only |
| `public_fact` | attributed reader prose, not a publication permission | dead only |
| `status` | card-level research qualification, separate from fact and relationship status | dead only |
| `identityAliases[]` | former person references for navigation; global alias map remains navigation | dead only on person |
| `cardStatuses[person]` | origin flags, badges(text/title/kind), review(kind/likelihood/text/replaces/sources), confirmed facts and documented/candidate edges | dead owner only; relationship explanations also require dead endpoints |
| `cardPresentation` | birth/death/place and kinds/role; translated connectionNote/connectionShort/dateBasis/dateReference | family display for everyone; public output dead only |
| `living_basis` | internal assessment supporting privacy classification | never |
| `author` | internal contributor attribution, potentially an agent identifier | never |
| `imported_context` | raw import context, possibly private source details and locators | never |

“Dead only” in this dictionary describes public output.
The family display includes all declared card surfaces for everyone. Public output
limits living and unknown people to names and kinship, with no consent widening
path. The family display includes held documents regardless of the subjects'
life status. Structured addresses and image rights follow their own rules.
A changed life assessment invalidates affected public output.

**Legacy, read through adapters.** The existing graph builder's snapshot,
evidence, identity decisions and contributions remain its adapter inputs; no
conversion or graph rewriting is implied here. Older snapshot/import shapes
need their existing tree adapter before strict normalized-form validation.
Legacy feed document `record` paths are accepted by the instance validator
alongside record ids; the demo retains these paths for feed consumers.
Legacy Markdown cases keep their prose, but need a JSON state companion.
Legacy questions `note/items` queues and help prose (topic/question/why/hint/who,
status=open) require an explicit request adapter; prose alone cannot prove one
paper or exhaustive outcomes. Legacy edition people/updates/feeds is read by
its edition adapter, not treated as canonical cards. Distributed searches,
privacy rules, variants and archives require manifests/adapters; missing
normalized data must never be certified complete. Strict instance checking
reports unmigrated forms, rather than silently treating them as valid.

**File-valued settings.** Keep `privacy.closed_topics_file`,
`privacy.present_day_politics_file`, `lang.lexicon` as settings so existing
feed-scoped overrides and provenance survive. They do not become new path keys.
`Instance.data_file(value)` resolves them inside the root (including symlink
resolution), rejecting traversal and absolute escapes. Empty returns `empty`,
a nonexistent file `missing`, read failure `unreadable`, otherwise `readable`.
Registry validates confinement on loading every assignment; instance checking
reports all effective family/feed outcomes and treats missing/unreadable
configured files as errors. Consumers must use this resolver, never root/value
string concatenation. No file-setting host override is implicit.



## 5c) Region pack
<!-- PRD_ANCHOR: REGION-PACK -->

A pack is the detachable knowledge of a place or of a language: true for any
family from there and empty of every family. Packs are what families can share.
The working detail of each file is in `regions/CONTRACT.md`.

`pack timeline` compares a page, person or line with dated local evidence.
A page separates context it already uses from other candidates in its time
window. A line keeps dated records and events even for places outside the
bank. A letter's date can precede the change that the letter announces.
Timeline headings, research questions and notes use the family's source
language (English, Polish or Russian, with English for other research
locales). Authored accounts, citations, topic and filter IDs stay intact.

**Questions a pack answers** (driven by roles and skills, not by files):

Host wording also declares supported address forms, date templates and month
names, and integer plural categories in `host_format`. English, Polish and
Russian use the same engine path; missing host resources produce an explicit
pack gap, never a fallback language on this host-text surface. Separate built-in
word fallbacks exist in `desk.words` and table intake (bundled ru/pl/en); the
reader intake also uses bundled English for the initial unmapped English instance.
These defaults do not supply a region pack or its source recipes.
Language-specific limits (such as vocative
forms) remain declared gaps rather than inferred family facts.

| # | Question | Kind | File |
|---|---|---|---|
| Q1 | Which sources exist for this place and years, what does each cover? | data | `sources.toml` |
| Q2 | How is a source reached: open, host sign-in, request, paid; which recipe? | data, recipe id | `sources.toml`, `recipes/` |
| Q3 | How does a source read a zero; how much of its catalogue is indexed? | data | `sources.toml` |
| Q4 | Who keeps a record of this class and year now, who may ask, how long closed? | data | `custody.toml` |
| Q5 | Which fields did a certificate carry in each decade? | data | `custody.toml` |
| Q6 | Calendar, border, administration and language of records in a year | data | `chronology.toml` |
| Q7 | Forms of names, surnames and places in each alphabet and period | data | `variants.toml` |
| Q8 | Daily life of a place and decade for drawings and text | text by question | `reference/` |
| Q9 | Numbered questions of engine skills (RP-1 ...) | text by question | `answers.md` |

- **Kinds of content.** Data is read by code and agents; text for an agent is
  read by question, never whole; a recipe is read by a search tool. A recipe
  needs a source record; a source without a recipe is normal.
- **Status of every claim:** `verified` (seen on `checked`, with `basis`),
  `reported` (secondary, not rechecked), `unverified` (general knowledge or a
  candidate; never the ground of a letter or a "not found"). A verified claim
  older than a year reads as reported.
- **Unknown source years:** `years=[]` retains a candidate with «годы неизвестны»
  in a year-filtered answer and requires a gap naming its id and the missing
  coverage. Mixed cards with outside observations are reported, with dates
  and observers in their basis.
- **Gaps are declared** in `pack.toml` `[[gap]]`; a missing file never reads as
  "nothing exists". A skill whose question the pack cannot answer reports the
  gap to the pack, not into its text.
- **Never in a pack:** a person, family, case, version, decision, a family's
  search or its coverage; family-only ids, paths, file-level archive
  references; a village chosen because a family lived there; ranking of
  sources by value for one family. A family's correction is a proposal to the
  pack's keeper. Loading checks identity, kind, confined file paths and unique
  source ids; the keeper reviews schemas, family neutrality, historical claims
  and rights. The source-class vocabulary lives in `regions/CONTRACT.md`.
- **Pace is not a pack value.** A source states what the site publishes; the
  host's shared ledger sets the pace for all families of one host.
- **Two kinds, one mechanism.** `pack.kind` is `region` or `language`. A region
  pack names the languages of its records (`record_languages`); a language pack
  holds gendered and case forms of surnames, transliteration, word lists of the
  voice checks and words of faith and daily life. Region packs are an ordered
  list (later wins on settings; a source id repeated across packs is a load
  error); language packs are keyed by tag, one per tag, and apply only to text
  in their language. A question is answered by the region pack whose countries
  and years cover it; answers are never merged.
- **Where packs live.** In this repository under `regions/`, or anywhere the
  host maps a pack id to a path; the family names packs, the host resolves them.

Pack resolution precedence is host mapping (`FAMILIAR_HOST_PACKS`, a JSON
object of id to absolute path), then bundled id under `regions/` (also shipped
in the wheel), then an existing confined family-relative path. Host overrides
are explicit; symlinks cannot escape the family boundary. `instance paths`
reports the resolved pack file and origin. Historical local region layers with
no passport remain region layers; an explicit wrong `pack.kind` is rejected.
`language_packs = { en = "example-language" }` selects one pack for each tag.
A language pack has `[pack] kind = "language"`, optional settings/modes and
`[language]` data (inline `lexicon`, surname forms and transliteration tables).
`Registry.language_data(scope)` returns that data only for the selected tag.
The old `lang.lexicon` file setting remains deprecated for compatibility;
new packs use inline language data, never a path to a family's lexicon.

A scope may append `/language:en` to an existing feed/chapter/item scope,
or be `language:en` alone. Exact tags match; no implicit language fallback.
Unqualified scopes keep their previous results. Language base and feed layers
precede their region counterparts, then family. `lang.preferred_terms` and
`names.gendered_surnames` now admit language rather than region assignments.
A feed's source and each translation pass their own language in the scope.

`familiar pack ask RP-1 --country BY --year 1950` returns one answer from the
last region pack covering country and year, without merging packs. Missing
coverage and missing answers are explicit; declared gaps accompany the latter.
`familiar pack everyday` reads the Q8 bank by country, years, theme or shot
question. An indexed historical land has its own coverage, including
neighbouring lands without a full pack. See [the pack contract](../regions/CONTRACT.md#everyday-life-bank-q8).
Data catalogues have a budget of 100 array-table records and 2000 lines;
code and prose retain the 400-line warning.

## 6) Trust core
<!-- PRD_ANCHOR: TRUST -->

Twelve invariants. They are the only rules that are never a setting.

1. A document is never invented: no paper, no reference to a missing one, no
   drawing made to look like a record.
2. Cut-out, caption and text agree; the reading is literal; doubt is marked.
3. A passage without a document names its grounds and weight in More.
4. Identity and kinship are versions with weights; a weak version is never
   written into a card as accepted. Nationality is not inferred.
5. "Not found" always states what was actually covered.
6. We tell family stories about everyone, including living and unknown people,
   without requesting permission. The family display shows every held paper a
   family adds. Structured addresses are excluded. Public output gives outsiders
   only names and kinship for living and unknown people. We improve photographs
   held by the family at its request and retain the original in its documents.
   The person's own recorded choice governs showing improvements at home.
7. Closed family topics and present-day politics stay out (lists are family
   data, the mechanism is engine).
8. Label a reconstructed scene, and keep drawings out of portraits and
   documents. A portrait or restoration from a family photograph links to its
   original. Use only the sitter's own face.
9. No person in a frame who was not there; the unusual only by source.
10. Period images carry a source and an open licence; documents are stored
    locally, never hot-linked.
11. The host publishes. Strangers see demo mode.
12. No people, faith or neighbourhood is blamed as a group: what a document
    attributes to an authority or to named persons is told as theirs. (How
    hardship is framed beyond that is a setting.)

## 7) Rules and settings
<!-- PRD_ANCHOR: SETTINGS -->

The pilot grew 116 rules in 24 days; 62 came from a single remark each. The
system below replaces "a thousand knobs" with four kinds and one cascade.

| Kind | Lives in | Enforced by | Configurable |
|---|---|---|---|
| **trust** | trust core (above) | engine check where mechanical, strong review otherwise | no |
| **craft** | the rule catalog, delivered to the role it serves by command | advice; never blocks | the role may deviate with one line of reason |
| **taste** | a declared setting with a default | check in mode `block`, `advise` or `off` | yes: region, family, feed |
| **process** | the pipeline and role sheets | pipeline state | by the host environment |

- **One registry of settings.** Each has an id, the layer that owns it, a
  default, and the use case it serves. An undeclared setting does not exist.
- **Family address.** `host.address` is `formal` (default) or `informal`, scoped
  to language or family. The source-language pack supplies the corresponding
  wording; unsupported forms are reported as a pack gap. Set it as
  `"host.address" = "informal"` under the family's `[settings]` table.
- **Cascade:** engine default → region pack → family → feed → single exception
  with a reason. The default for a new family is `advise`.
- **Exceptions are first-class.** One command records "this rule does not apply
  here, because…". Three exceptions to one rule mean the check is wrong.
- **Where a remark lands.** A host remark is classified first: trust → rule and
  check now; craft → a line in a role sheet; taste → a setting of that family.
  Craft becomes a rule only after it repeats.
- **A check serves the story.** Core data, privacy and installation guarantees
  carry weights in `src/familiar/check-weights.json`; only these and the single
  installed journey block. Text, style and editorial-completeness lint is removed.
  Existing `text-review` exceptions remain readable and cannot suppress core data
  findings or replace independent reading. `feed check --text FILE` explains that
  prose is accepted manually; it certifies neither data nor publication readiness.

### Data model
<!-- PRD_ANCHOR: RULES-MODEL -->

Rules and settings are data. Engine files live in `method/rules/`.

**Rule** (`trust.toml`, `catalog.toml`):

| Field | Meaning |
|---|---|
| `id` | stable, e.g. `TRUST-04`, `TASTE-NUMBERS` |
| `kind` | `trust`, `craft`, `taste`, `process` |
| `statement` | one or two sentences an agent can act on |
| `roles` | the roles it is delivered to |
| `serves` | the use case it protects |
| `check` | `check:<id>` for a mechanical check, `review:<role>` for a judgement, empty for advice; a list when a rule has both |
| `mode` | default mode: `block`, `advise` or `off` |
| `reads` | ids of the settings its check or its wording depends on |

**Setting** (`settings.toml`): `id` (dotted, e.g. `reader.default_age`),
`type`, `default`, `help`, `serves`, `scopes` (which layers may set it:
`language`, `region`, `family`, `feed`). Optional `choices` closes the list of
values; `item_choices` closes the list of items of an array.

**Layer file** (a region's `pack.toml`, a family's `familiar.toml`): a
`[settings]` table of values, a `[modes]` table of rule modes, and the same two
tables per feed under `[feed.<id>]`.

**Exception** (`exceptions.toml` of the family): `rule`, `scope` (feed,
chapter or item), `reason`, `date`, `by`.

What the kinds allow:

| Kind | Modes a layer may set | Notes |
|---|---|---|
| trust | none | always enforced; loading a layer that touches it is an error |
| craft | `advise`, `off` | never blocks; a role deviates by recording a reason |
| taste | `block`, `advise`, `off` | engine default for a new family is `advise` |
| process | `block`, `advise`, `off` | set by the family or the host environment |

Resolution always returns the value together with the layer that decided it.
A layer that names an undeclared setting or rule fails to load. Commands:
`familiar rules check`, `familiar rules for <role>`, `familiar rules explain
<id>`, `familiar rules waive`, `familiar rules report`.

Implementation conventions (rules core):

- `region_packs = ["id-or-path", ...]` in `familiar.toml` names directories containing
  `pack.toml` or pack files; paths must stay inside the family root unless host-mapped. Later packs
  win. Base region layers precede family; all feed overrides follow base layers
  (region feeds first, family feeds last).
- Dotted setting IDs are literal TOML keys: `[settings]` then `"voice.depth" = 2`.
  Registry table keys supply `id`; an explicit `id` must agree. Supported types:
  `string`, `integer`, `float`, `boolean`, `array`, `table` (strict, including bool
  versus int); optional `choices` restricts values.
- Exceptions are `[[exception]]` records. Scopes are `feed:<id>`,
  `feed:<id>/chapter:<n>` or `feed:<id>/item:<id>`. A waiver sets mode `off`
  for that scope and descendants; more specific scopes win, then later records.
  A nonblank reason, date and author are mandatory. CLI fills the date; the author is
  `host` unless `--by` names a role or an agent (never an OS account name). Trust always has engine mode `block`.
- Process modes may be set only in the family base layer. Setting `scopes`
  independently controls which layers may supply its values.
- `rules explain <id> --scope ...` returns the matching assignment chain and
  winner. Python `Registry(engine, root=None)` exposes
  `resolve_setting(id, scope=None)` and `rule_mode(id, scope=None)`; each returns
  `Resolution(value, layer, chain)`. Construction validates every feed, including
  feeds other than the one being resolved. `rules --engine <directory>` allows
  an explicit engine-data directory. Installed wheels include method resources.
  Numeric settings declare inclusive `minimum` and `maximum` in the registry;
  defaults and every layer obey them. Exception reports resolve `rules.exception_alarm`.
  Delivered JSON includes `check` and `serves`; text names each enforcer.

## 8) Roles
<!-- PRD_ANCHOR: ROLES -->

`src/familiar/rules/roles.py::ROLES` is the single declared registry consumed by
rule loading and delivery. Sheet stems and registry ids must match
exactly; unknown rule or reviewing roles fail loading. Packaging bundles the
whole `method/` tree as `familiar/_method`; checkout discovery uses the same layout.

`familiar method list`, `familiar method show role <id>` and
`familiar method show skill <id>` expose these installed resources by closed
identifier, never by an arbitrary path. They neither discover a family nor run
its startup maintenance, even with `--root` or `FAMILIAR_ROOT` present. Rules
remain family-scoped: `familiar --root <explicit-root> rules for <role>`.
`agent-skill/familiar/SKILL.md` is the thin portable Agent Skills entry for
0.3.x; it routes to the installed method rather than copying it. The host
chooses the family and retains source access, sending and publication.
The entry skill uses engine commands for family writes and reports missing
write operations; it supplies neither an installer, a plugin loader nor MCP.

Nine roles. Each has one entry sheet (target 6 KB), a "do not open" list, and
receives the rules that apply to it by command, not by reading a book. Target
context before work: 30 KB, 40 KB for the feed author.

| Role | Id | Delivers |
|---|---|---|
| Lead | `lead` | portfolio, budgets, briefs, acceptance |
| Researcher (case, scenario order, generation review) | `researcher` | links, versions with weights |
| Second look (reader, refuter) | `second-look` | corrected reading, objections by strength |
| Recipe searcher | `recipe-searcher` | coverage tables from known sources |
| Scenarist (the telling) | `scenarist` | pages as plain text, questions for the search |
| Feed author (papers, grounds, game) | `feed-author` | chapters |
| Shot director | `shot-director` | shot cards |
| Artist | `artist` | drawings |
| Reviewer (blind check, page reading) | `reviewer` | findings per page or picture |
| Translator | `translator` | translations that follow the primary language |

The id is the name of the role's sheet in `method/roles/`, the value used in a
rule's `roles`, and the argument of `familiar rules for <role>`.

The pilot's `blind-check` skill is the reference shape for an entry sheet.

## 9) Pipeline and research starts
<!-- PRD_ANCHOR: PIPELINE -->

Stages: intake → research → versions → scenario → text → shot card → drawing →
blind check → reading → translation → connect. Connect is a step of the pipeline run by an engine command, not a role. State is data: each stage
records what it was built from, so a changed input marks its dependants stale.

For a story, the lead and researcher start with a household facing a choice,
a plausible rival explanation and a practical way to distinguish them.
The scenarist can send a question back before writing. Readers weigh
the consequences for an adult and a younger reader before opening the
author's notes. See [Investigate a choice](../method/living-history.md#investigate-a-choice).

An outside preview once kept the picture and lost the whole reading when
a passage depended on a withheld source. During `feed review --kind reader`
the editor learns which chapter lost an authored title, adult or children's
text in the source language. This private advice leaves review bytes, privacy
decisions and the author's choice to omit a reading intact.

Research has two starts, chosen by what the family has:

- **parish-first** — a deep tree and a rural parish with continuous registers:
  read the parish, measure the local norm, find the anomaly, tell what changed for the family.
- **memory-first** — living memory of people born in the twentieth century,
  often in a large city with closed registers: home papers first, witnesses
  asked with our version in the question, then cemeteries, award and military
  files, address books, obituaries, civil-registry requests by a relative.

The level of a story follows the evidence: card, story page, feed. A family
line with no document about its own people is not yet a feed.

## 10) Features
<!-- PRD_ANCHOR: FEATURES -->

State: `pilot` — works in the pilot instance, not extracted; `planned`;
`extracted` — lives here with a contract and a test.

| ID | Feature | State |
|---|---|---|
| FEAT-TRUST | Trust core with engine checks | extracted (mechanical checks plus explicit review limits) |
| FEAT-SETTINGS | Settings registry, cascade, exceptions | extracted (bounded installed slice) |
| FEAT-ROLES | Role entry sheets and per-role rule delivery | extracted (nine sheets and rule delivery) |
| FEAT-PIPELINE | Feed pipeline with fingerprints and next step | extracted (fingerprints and stage marks) |
| FEAT-BUILD | Feed build and reader app | extracted (installed catalogues, checked reader and packaged shell) |
| FEAT-START-PARISH | Parish-first research | pilot |
| FEAT-START-MEMORY | Memory-first research | extracted (installed intake and method) |
| FEAT-INSTANCE | Family root: one config for tree, feeds, media, export, port | extracted (bounded installed slice) |
| FEAT-INTAKE | GEDCOM and paper intake with a loss report | extracted (bounded installed slice) |
| FEAT-TREE | Family graph: snapshot, evidence, contributions and identity decisions become one graph with provenance | extracted (bounded installed slice) |
| FEAT-REGION | Region pack contract and first pack | extracted (contract, sources, custody, chronology, answers; recipes, variants and reference queued) |
| FEAT-LANGUAGE-PACK | Language pack: surname forms, transliteration, word lists, words of faith | extracted (bounded installed slice) |
| FEAT-DEMO | Fictional family, zero to first chapter | extracted (bounded installed slice) |
| FEAT-BOUNDARY | Layer map and validator | pilot (narrow) |
| FEAT-FACE | Name, voice, "how it works" page | pilot (media only) |

## 11) Definition of Done
<!-- PRD_ANCHOR: DOD -->

Engine acceptance follows the weighted core guarantees and single installed
journey in `docs/why-layer.md` section 9. Form/surface lint is removed; timing
advises, test size blocks. Optional WHY diagnostics preserve explicit links.
Resolve the reader's root URL at runtime for installations under a subpath.
The optional reader rebuild runs lint and bundling separately under the
same file permissions. The visibility control preserves direct restrictions
while checking that exclusions also reach copies and derivatives.


- **Extraction.** A piece moves here only when a second consumer needs it. It
  arrives with a module contract, a Why Graph node, and a fictional-data path
  through it in a journey or gate test. No names, ids, paths or decisions of any real family.
- **Cold start.** A strong agent with only this repository and the fictional
  family reaches a first chapter without the host's chat history, on one
  subscription.
- **Roles.** Entry context is measured, not promised.
- **Trust.** Each of the twelve invariants names its check or its reviewer.
- **Settings.** No check reads a value that the registry does not declare.

## 12) Not in scope

- A hosted service, accounts, a shared platform of records.
- Paid sources as a default path: they are listed as options.
- Bypassing site protection of any kind.
- Rules written in advance for regions nobody is researching.

## 13) Plan
<!-- PRD_ANCHOR: PLAN -->

The pilot instance keeps working throughout: Familiar grows by extraction, not
by rewrite. Stages follow real work.

| Stage | Driven by | Lands here |
|---|---|---|
| 0. Order | the pilot's own friction | trust core, settings registry, role sheets |
| 1. Memory-first start | two hard family lines in the pilot | the skill, the source classes, the story levels |
| 2. Family root | a second family | instance contract, intake, build and app that read it |
| 3. Region pack | that family's region | pack contract, first pack split out |
| 4. Fictional family | cold-start exam | demo data, "start a new family" for agents |
| 5. Opening | the author's decision | licence, public entry, pricing by subscription |

Open design questions (decided when the first real case needs them):

- **Language is not region**: decided, see the region pack section (one
  mechanism, two kinds of pack); the language layer of the cascade is implemented.
- **Readiness for a full cycle** checks normalized forms and references; it
  does not certify historical truth or visual quality.

Own engine code, method and pack texts use MIT; third-party resources retain
their notices. Open decisions for the author: whether the name is free to use
publicly; when the repository becomes visible.

<!-- PRD_ANCHOR: PRINT-BOOK -->
### Print book

`reader book --output EMPTY-DIR` delivers one self-contained HTML book, local
images and `book.css`, with no runtime dependencies or external resources.
It preserves feed/chapter order, cover and contents, document placement and
original readings, and chapter-end grounds and versions. Full text is default;
`--kids`, `--language`, `--page-size A5|A4` and `--host-private` select the same
reader layers and privacy projection. Independent reading must match the current
reader units and safety inputs; pipeline marks and host releases do not qualify.
Unaccepted/changed chapters are excluded and counted with reasons. The public
mode retains the full family gate; the local family book never authorizes upload.
The reader's current translation rule applies: retain stale translations until
replacement and report stale/missing units, with its existing en/ru fallback.
Interaction prompts, games, sound, video and outbound links are omitted.
The replaceable stylesheet defines A5/A4 pages, binding margins, chapter page
breaks, crop/caption grouping and CSS page counters; browser support is verified
by the host's PDF print, not guaranteed for every browser. There is no new tree
layout. Details, semantic classes and the static-copy boundary: `docs/reader-export.md#offline-print-book`.

## Installed slice and enforcement boundaries (14 November 2026)

An installed engine can ingest attributed memory and papers, build an evidence
graph, recover research packets, validate forms and trust, and build JSON story
catalogues. The wheel includes the portable reader shell: export/verify and
loopback serve show a tree and chapters without Node or a pilot checkout.
The agent authors chapters; `feed build` materializes catalogues, while reader
export/serve provides the rendered reading surface. Canonical forms ship with
`research form NAME` (see README); cropping uses the images extra. Local desk
build/serve need host authorization and valid family data, not AWS.

The output writer owns the trust boundary: ordinary builds refuse mechanical
blocking findings before creating output. Historical and visual review remain
human/agent work. Acceptance is shared across versions, contributions and chapter
facts: accepted requires a strong status, sources, basis and an auditable decision.
The privacy checker examines declared published fields, not stored private dates;
subject completeness in prose requires review. Approval dependencies include
permission and restricted-vocabulary contents. Research packets preserve graph
contribution locators; owner decisions are staged separately from primary inputs.
Zero-read observations can be recorded as access-gap, never as negative evidence.
An adopted citation's record chain is validated when written. A saved validation
verdict is reusable only while its cited file dependencies still match.
"No record", "unread" and "no access from home" are three outcomes: the access ledger
holds the books of each place with their state, the plan and the search map show them
apart; a copy the archive sells is a step from a chair (`copy`, with `price` and what is still
missing in `needs`), and a closed road proposes a reading-room order or a letter
(`docs/research-coverage.md`). The ledger is the one truth; `ACCESS.md` beside it is its
print, renewed with every verdict.
Frame downloads carry an intended scope. Only reading evidence supplies a
depth, and a reading scoped to part of a series keeps the year open.

<!-- PRD_ANCHOR: SOURCE-SEARCH -->
### Bounded source search and host access

Research consumes recipes and period-filtered general forms from the family's
resolved region packs; `family/variants.json` adds family-only forms using the
same `variant` array shape. A search key from pack rules (region `name_key`,
language `surname_key`) proposes marked forms the family already wrote; they never
become required forms. The identity score multiplies likelihood ratios (name
rarity from the family's own tree, surname, age, place, rite, family as one damped
group) and ranks candidates beside the unseen ones; it never accepts identity.
These are search suggestions, not documentary assertions.

The host interface has three operations: `authorize(family_id, source, url)`
returns a permission token or denies; `fetch(token, url)` returns one bounded
capture (`status`, `html`, `text`, `responses` URL/post/body triples);
`report(token, outcome)` records completion or failure. Denial invokes no
transport. Sessions, secrets, waiting, challenge handling, shared source budgets
and cross-family accounting belong to the host. `PilotGateHost` injects its
existing Gate and browser transport; callers must not wrap an already gated
transport a second time. `SingleFamilyHost` needs explicit opt-in and serves
one family without shared accounting; it is unsuitable for concurrent families.

`research.source_search.search` resolves one region recipe, checks its HTTP(S)
URL and obtains explicit host authorization before reading the capture.
It validates the captured coverage, then stages an exclusive search record
through the writer: record forms, numeric domains and references are checked
before commit, independently of unrelated unfinished family drafts. Invalid
records are rolled back; this is not whole-family publication approval.
It records query/forms/years, returned/total/read, saved local record
locators, pack version and recipe id. Callers declare rows actually inspected;
capturing a page does not declare its documents read. A loaded zero is one read
index response (`unit=index-response`), never one document. Unloaded pages and
refusals are access gaps, never negative evidence. Challenges take precedence
over any JSON results. No retries or automatic pagination are implemented.

Four readers are available: Geneteka, Szukaj w Archiwach, Pamyat Naroda and
OBD Memorial. OBD has no verified empty signal; its shell remains not_ready.
The offline replay entry is `familiar --root ROOT research replay
--request request.json --capture capture.json --allow-replay`. Complete fictional
examples are available through `research form search-request` and `research form capture`.
`question` references a saved versions-file id (the matching `research form version`
example is `versions/birthplace.json`), not the question text or a family letter id.
For that Geneteka example declare `region_packs = ["belarus-podlasie"]` in
`familiar.toml`; a language pack supplies wording, not a recipe. Replay uses the same
gate and record path and never opens a network connection. Live transport is
provided by the host, not bundled in the engine.

`feed pages --text` and `family summary` distinguish accepted reader pages
from the separate feed view. They recompute the reader review against its current
bytes and safety inputs; a confirmed reader page is explicitly reported even
when the separate feed projection still needs reading. They do not transfer
attestations across different projections or permissions.

## Private narrator desk
<!-- PRD_ANCHOR: FAMILY-DESK -->

Relatives groups open conversation prompts by living witness and ranks them by
their aim and its current version. The desk shows prompts in the matching feed
step and person card. Private ask feedback stays in research memory with
`visibility: search-only`. It cannot enter the family reader or hosted desk.

<!-- PRD_ANCHOR: BLANKS -->
**A card with blanks is an invitation.** Three layers make up what a family tells: the
*skeleton* (who is whose parent, surnames, villages, a father's name read from a child's
patronymic) holds; *attributes* (years, the form of an old name, deaths, the number of
brothers and sisters) drift; an *empty field* means nobody asked or somebody was not sure.
Intake stores `layers` on every memory item and an empty table cell as a `blanks[]` entry
(`person`, `field`); tellings taken in earlier are read by the same rule.

On the signed-in desk the card of a direct ancestor shows what it lacks as unfilled lines
of the card itself: name, patronymic (where the main language has one), year of birth, wife
or husband; with two of them missing also occupation, brothers and sisters. One tap opens the
ordinary remark form with the person and the field already named. A leading guess stands in
the line: an open version option from 0.3 that says which field it would fill (`guess`:
`person`, `field`, `value`), or the probable father the tree draws with a dotted link. "Yes"
sends one remark (`confirm`), "it was..." opens the form (`decline` with the words). The remark
arrives in the same inbox; `intake feedback-draft` carries its person, field, answer and version.
*Horizon:* the person, or a child of theirs, was born within `research.witness_horizon_years`
(or that child is alive); the person is established deceased for a guess, the line's horizon is not closed
(`family horizon`) and every link down to the family weighs 0.5 or more. Nobody alive knew an
older ancestor: that card stays silent. A card with a story, with its name and year, or with a
field an open ask covers or a relative already spoke to, offers nothing there.

`research plan` names a *thin link* of a line (a person with no year and an incomplete name,
or only a name read from a patronymic): what is missing, our guess, the skeleton to lean on and
the attributes to loosen. If no relative saw the card, the next step is to show it; the place
and the small lists by occupation (`role-lists`) come before surname bases. `instance check`
advises when a line has 30 or more journal rows and such a card was never put before a relative.

<!-- PRD_ANCHOR: AMENDMENTS -->
**An amendment is a proposal beside the original.** `family/amendments/<id>.json` (path key
`amendments`, `research form amendment`, one command `research amend`) names a person, a field,
the original (`text` as told or read, `source`: memory item or record), the proposed `value`,
its `weight`, `basis`, `sources` and `state` (`proposed`, `confirmed`, `declined`). Nothing
edits the original. From weight 0.5 the card tells the proposal; below it the original leads;
either way "More" keeps the two side by side. The desk offers a proposal from 0.3 on the card
within the same horizon: "as it was told ... we think ...". The local owner or a
signed-in owner or tree-linked relative can answer the exact offer. The private
inbox keeps the literal answer, its sender, the card and an `amendment_revision`
checked against the delivered offer. A restatement needs a new yes. The owner
can reopen a refusal. Declined proposals and proposals quoting withheld sources
stay out of reader files. The public projection carries only a safe leading
reading, with no pair or reasoning. A death in an amendment is a presentation
reading. Life assessment uses the attributed source event itself.

The owner's Documents page keeps prepared external letters beside family asks.
`family/correspondence` (or `paths.correspondence`) stores recipient, channel
(`forum`, `archive`, `message`), optional destination email/HTTP(S) URL, reply
URL, recipient language, literal text, person/question/request references and a
host or named relative as sender. States are `draft`, `ready`, `sent`, `answered`,
`closed`; sending records who and when. Replies preserve literal text, author,
date, origin, original UTF-8 bytes and the researcher's interpretation.
An interpretation is research advice; it never changes the tree automatically.
Letters can carry an `aim` with people, line, version, expected result (`settles`),
value between 0 and 1, and the reason to act now (`why_now`). The person and
version references resolve against the working family. `family ask migrate`
carries old questions and relative letters to `family/asks`, preserving the
letter and literal replies alongside the new form.

`research form correspondence` supplies a fictional example. Under
`family correspondence`, use `create FILE`, `update ID PATCH`, `sent ID --by NAME`,
`reply ID --text TEXT` (or `--file UTF8_FILE`) `--by NAME --source ORIGIN`,
`interpret ID --reply 1 --meaning TEXT`, `close ID`, or `--text` to list open work.
For a binary original, combine `--file FILE --text LITERAL_TRANSCRIPT`; we retain
the original and its digest, marking the supplied text as a transcript rather
than claiming that the engine read the file.
`--at` records a known sending/reply date; without it the current UTC time is used.
Updates change draft/ready letter fields; sent text and literal replies remain history.
Optional `subject`, `cost` (`free`/`paid`/`unknown`),
`cost_note`, recipient `kind` (`archive`/`forum`/`person`/`specialist`), `how` and
`relevance` describe the next human action. Planning metadata can change after
sending; `state=not_needed` shelves an unnecessary letter without losing its history.
`destination` may also be a postal address; only email and HTTP(S) destinations open links.
Researchers receive `"host.correspondence_voice"` from the family's `[settings]`;
the default is neutral and polite. They review outgoing living-person prose with
the same rules as family letters: names and kinship only.

An optional `pack` puts a draft or ready letter in the evening list. Its
positive integer `order` is the numbered position. Letters at the same position
follow their `step`, which defaults to 1. Give each a short `title`, `settles`,
`cost` and `manual` step for the list. Set `pack` to null to take a letter out.
Ready letters come first in their declared `priority` (`first`, `second`/`next`,
`third`, `later`), then evening-list order, then rank by value, line weight,
uncertainty, cost and freshness. They are grouped by where they go (forum, chat,
archive or office, a person), from the letter's own destination, channel and kind;
a place with several letters gets its heading and count. Drafts, sent letters and
letters set aside fold below. Rows can be narrowed to one sender or line, and
`#document-<id>` opens one letter by link. A paid route ranks below a free route to the same goal. A settled
version or a leading weight above .9 sets a letter aside, with the authored
relevance explanation taking precedence. Letters without an aim appear last.
Each compact row opens its letter inline on a phone or in a wide reading pane.
Copy preserves the destination, subject or complete text separately, with text
selection when the clipboard is unavailable. Sent and reply actions use the existing feedback inbox.
Local receipt applies marks through the family writer; `desk fetch-feedback`
does the same for hosted feedback, retaining its signed login identity and raw
envelope. Retries do not duplicate replies. Researchers rebuild the desk after
interpretation; a hosted mark is pending locally until feedback is fetched.
Shared-login publication omits correspondence, its navigation and feedback data,
and refuses its actions: a shared password identifies no owner. Personal hosted
marks require an identified owner; loopback origin is explicit. Reader roles
cannot fetch this page or forge its actions; public demo exports omit correspondence. Familiar sends nothing and signs into no external service.

Personal AWS desks offer an owner-only Access page for issuing a tree-linked
login, resetting its password, enabling/disabling or deleting it. Each API call
verifies the signed owner cookie against current Cognito attributes and KVS.
The host hands over a permanent password personally. It appears once on
issue or reset. Each of its two groups holds a random short word and four
random digits so a relative can read it back over the phone. The terminal
and both forms share the generator. The terminal clears the private AWS
request after each call. There is no saved handout or invitation email.
The pool minimum on provision is 15 characters. First sign-in works
immediately. A relative with verified email may reset the password, or
the host can issue a new one. Revocation matches the CLI. The current
owner cannot change their own login through the page. IAM grants only
the desk's pool and KVS.

A narrator sees their family's personal reader, progress and questions locally
on loopback, or behind one shared login when optionally hosted on AWS, and
sends literal corrections back to the family instance.
This is a separate host-authorized delivery, not a public reader release:
ordinary living-person projection and independent reading requirements remain.
`family/desk-access.json` records host, recipient, decision date, reason, family,
the accepted personal-reader dataset (`dataset="accepted-family-reader"`)
and allowed desk pages. Updating accepted family material needs no new access
decision. Revoking
or changing it blocks the next build/publication; already delivered bytes must
be withdrawn or replaced by the host. Every HTML page labels the personal copy
with a quiet lower-edge “private version” label and the engine version, before
JavaScript runs. There is no upper private-copy banner.

`familiar desk build` only assembles a directory. It reuses, or re-seals when its
data dependencies change, a checked `reader export --host-private` generation from `[desk].source` (`.` by
default; its private display snapshot is independent of unrelated research drafts),
the packaged unmodified shell, and declared pages: `desk/journal/*.md`,
`desk/stories/*.md` linked as separate stories from progress, open cases'
thread/next step, `desk/plan.md`, and questions' witness question before our
version with a separate answer field. Absent journal/plan are stated honestly.
An optional `plan` path with `plan_format="search-table"` projects only the
topic and question columns of a research search plan, excluding internal bookkeeping.
Only selected fields are escaped into HTML; raw records, source files, bundle
internals, credentials and deployment state are not delivery resources.
The disposable directory defaults to `.secrets/desk-site`; output must be a
separate child of `.secrets`. Local build and serve neither read nor validate
publication settings, including unknown targets. They check the host decision,
family identity and selected inputs. `desk serve` without a build points to
`desk build` or `desk serve --build`; `--port 0` chooses a free loopback port
and Ctrl+C stops serving.

Local desk delivery verifies the build once, pins its bytes, checks file-set
metadata on requests and revalidates only when the build record changes; damaged
builds refuse delivery. Both local servers use persistent HTTP, long private
caching for hashed shell assets and conditional ETags for stable URLs.
Loopback-only listening also accepts `localhost` and `*.localhost` with matching
same-origin feedback (for example `http://family.localhost:8768/`). Local feedback
accepts consecutive messages without a ten-second pause.

`desk/show.json` projects the investigation as cumulative counters, source-type
volumes, every recorded alternative (including ruled-out ones with literal contrary
arguments), numeric weight histories and newest-first event pages of 24 rows.
Recent substantive shifts come first; git dates order events internally but no
date, clock, visit delta or speed enters this projection. Git history is read in
one log and one batch of version blobs; routine checks coalesce in ordered
portions of at most 60, independent of elapsed time. Commit subjects,
query text and internal paths are never delivered. Versions about people outside
the checked reader are omitted; living-person version details use generic labels.
The show also works without git or search history; absent volume data never
creates activity. A confirmed version counts as in the tree only when its
supporting source is present in the checked reader. Document readings count
saved archive/home records with fields or a literal reading; index hits and
pages are not documents. Unknown source types remain explicitly unknown.
This page is a derived display: researchers must read versions and search logs instead of treating it as family evidence.

The optional “Where we searched” block contains only counts: known/checked
sources, recorded attempts by ordinal working day, repeat passes on distinct
days and attempts by source category. Known sources combine connected region
`sources.toml` catalogues and sources encountered in the journal. Categories
come from existing catalogue classes: military, registers, census, trees,
repression, press and other; a multi-purpose source gets one category in that
order. Unknown sources are other. A small alias table in `desk/search_volume.py`
and unambiguous catalogue domains normalize common spellings only while counting.
This approximate display adds no collector step, form field, validation or
maintained family registry. No family details enter the block.

Growth means first journal appearance during the last three recorded working
days (or all recorded days if fewer), rather than an invented catalogue discovery
date. Undated attempts stay in totals and are excluded from day bars, growth and
repeat evidence. Access gaps remain attempts, never evidence of a searched
source's negative result. No journal attempts means no block, even with a known
region catalogue. Categories count attempts so their sum equals the total.

`desk serve [--build] [--port N]` serves that exact checked publication directory
on `127.0.0.1`, without login. The same relative feedback endpoints work locally
and when hosted: POST saves the literal message envelope; GET with `subject`
returns messages for that person or question. Local writes go through the family
writer into the immutable feedback inbox. `desk publish` without `--build`
uploads the reviewed bytes; serving never rebuilds unless explicitly requested.

The desk tree offers a labelled "add a relative" entry beside the tree, relation
buttons in the person card, a pointer from the remark sheet, glowing places in
builder mode, long press and context menu. One sheet adds one person with plain
fields (names, maiden name, birth, living or died, how it is known, a note);
only a name or a relation is required, and "add another" keeps the anchor. A
table path remains for many people at once. `add_person` feedback carries the
accepted `anchor`, `relation`, optional `place` address, the bounded
`new_person` strings and a readable `text` composed from them. Dashed pending cards survive browser reloads and
subsequent desk builds, never modifying the accepted graph. A small family gets
seven initial places; “I do not know” leaves a place open. `reviewed_pending`
ids in the show clear browser copies after the researcher reads the inbox.
Every screen (tree, families, person card, search, investigation and a full-screen
feed step) offers “Remark”: on wide screens quietly at the lower right, on phones
as the first line of the page top's “More”, so the lower row keeps its four
places. Click opens a small card; phones use a bottom sheet. Drafts survive closing and browser reload.
An unnamed or incomplete name has a direct “Give a name” action (`name_person`).
Card corrections, new relatives and question answers use the same sender and inbox.

A remark, a card correction, a feed-step remark and an answer to an ask can carry
pictures: a quiet paperclip beside the words opens the phone's camera or gallery,
and a computer takes files or a drop. Thumbnails fill as each file leaves; a
picture alone is a whole remark. Only a signed-in relative of a personal desk, or
the host on loopback, sees the control; the shared login sends words only.
`desk/attachments.py` is the one rule for both paths, and the hosted function
carries it verbatim: a file is a JPEG, PNG, WebP, HEIC/HEIF, AVIF, TIFF or PDF by
its first bytes, never by its name, which stays display text; at most 30 MB a
file, 10 files and 100 MB a message, 40 files and 300 MB a sender a day. A refused
file is marked and named in plain words. The other pictures can still arrive.

The browser sends the words under a stable remark ID before reading or sending
any pictures. The first stored text is acknowledged independently, including
when a sender edits the text after losing the acknowledgement. Each picture is
reserved and committed separately. The browser reuses the reservation and sends
only missing parts when the person chooses the file again from that receipt.
The rolling quota and reservation are updated together. A personal grant lasts
up to 35 minutes and can be renewed for the same file within 24 hours.
`PUT /api/feedback/file` takes immutable parts of up to 1 MiB. Loopback checks
Host and Origin and stages parts under `.state`; hosted staging expires under
`feedback-rate/`. Signing out clears the browser cookies even if the attempt to
revoke the server-side grants fails. The signed session has a one-hour lifetime.

The server checks length, type and SHA-256 before completing a picture. A file
is identified by its digest within its sender's remark. A picture-only remark
appears when the first original is accepted. Older inbox envelopes remain
readable and the text and accepted bytes stay immutable.

`desk fetch-feedback` brings the envelope and each completed original home
independently. Failed reads of completed originals are reported by remark and
file. New bytes are stored by digest under `originals/feedback/<id>/`, with
stable local file numbers in `added.json`. Existing numbered originals stay
at their original paths. Old upload declarations without completed originals
are skipped when fetching a 0.53.1 envelope.
`familiar family next` counts files waiting and `familiar intake attachment`
lists them. `familiar intake attachment ID` takes them into the gallery with the
remark's person, the first line or file name as caption, and the signed sender
as provenance. The host can override these fields. A worker renders new pixels
for family display, including the first page of a PDF. It receives the original
without the host's environment or other open handles. It decodes inside a
Windows AppContainer, Linux Landlock and seccomp, or macOS Seatbelt policy.
The untouched original stays private. The `images` extra installs the decoders.

Every message includes `page` (path, query and anchor), `screen`, stable `person`,
`question`, `feed`, one-based `step`, actual `text_mode` (`kids` or `full`),
`language`, `selection` (at most 300 characters), `viewport`, `engine_version`,
`build` and client/server times. The human `where` line locates the visible place.
The opened form freezes that context, including for a recovered draft. Receipt
“Received” appears after the inbox acknowledges the id. Browser-owned ids list
only that reader's remarks: sent, read, addressed, with an explicit researcher reply.
`family/feedback/read/<id>.json` may contain `status="read"|"addressed"` and
`reply` (literal text to this reader); an older mark still means read. Other mark
fields stay internal. Local GET returns live receipts; hosted receipts enter
`desk/feedback.json` on the next build/publication.

The show counts questions, alternatives explored, ruled-out alternatives,
versions confirmed in the tree and remaining work. Every open question offers
feedback through the existing sender with its original safe question ID and
human title. The work log pages turn entirely in the browser over prepared
portions; all time fields stay out of the delivered data.

On phones the reader's tabs include the investigation; the reserved lower edge
holds the private label and remark entry. Ghost places are hidden. The addition sheet uses “Who would you like
to add?” with a separate literal “next to: name” caption. Wide-screen child
places are kept inside the visible tree area as its camera changes; a relocated
place gets no misleading wire through unrelated people.

`[publication]` selects optional publication: absence of the table or
`target="none"` means local-only work; explicit `target="aws"` chooses AWS.
There is no `local` target: local viewing needs no publication target.
Cloud commands (`provision`, `publish`, `fetch-feedback`, `verify`, `delete-stack`)
validate this selection before any disk mutation, startup maintenance or external
process. At `none` they explain local build/serve and the AWS configuration;
an unknown target names the two valid choices. Even `publish --build` refuses
before rebuilding. AWS uses region `eu-north-1`, an optional CLI profile, a
dedicated `familiar-*` stack and a family tag.
`desk provision` creates/updates one CloudFormation stack, saves generated
login/password and deployment coordinates only to ignored `.secrets/desk.txt`,
and tests anonymous 401 before any data upload. Missing AWS CLI or profile
is a safe actionable error. Failed provisioning may retain credentials and
stack identity for retry; other cloud commands name all missing deployment
fields and direct the host to `desk provision`. A discovered stack is never
adopted without matching saved identity; lost identity requires restoring its
private state backup. Stack operations use Express
mode with rollback disabled, so a failed resource can be fixed and retried.
Existing stack tags and its identity must match. `desk publish` checks the
recorded decision and built file manifest before uploading only that delivery
allowlist; it does not rebuild or rerun CloudFormation. `desk publish --build`
explicitly combines local rebuilding and publication for frequent development updates.
The template creates a
private encrypted S3 bucket, two origin access controls, a CloudFront Function
containing only a credential hash, CloudFront distribution/headers, and an
IAM-authenticated Lambda URL whose policy permits only that distribution.
All viewer behaviors authenticate before cache lookup; indexing is disallowed.
Static files cache on CloudFront for five minutes and browsers revalidate.
Publication syncs the built directory and requests `/*` invalidation without
waiting for it. Feedback is never cached. The default is a development desk:
short update cycles and retryable infrastructure, rather than availability machinery.
The AWS adapter is replaceable without changing local desk assembly.

The separate desk script handles navigation and the common sender; the shell
declares stable context and routes its existing actions there. Feedback carries exact text, page/person/question context,
client and server time and an idempotency id. JSON is limited to 20 KB and
text to 6000 characters; inbox ids are atomic and idempotent. Unknown fields and
nonempty string kinds are retained for compatible receiver evolution, with no
cooldown, captcha or new rate gate. The browser signs the request-body digest before CloudFront's origin
signing. `desk fetch-feedback` saves immutable raw JSON under
`family/feedback/inbox/`, retaining remote originals. Nothing is accepted into
memory automatically. `family next/summary` count unread inbox files (a matching
`family/feedback/read/<id>.json` marks a researcher-read item). Receivers deployed
before contextual remarks reject the new envelope: run `desk provision` to update
that owned stack before publishing a 0.8 desk. Assembly never deploys it.
Removal uses CloudFormation on this owned stack only; the bucket is deliberately
retained so feedback is not lost. A host separately removes only its retained
bucket after saving the inbox. No account-wide cleanup is part of this feature.
