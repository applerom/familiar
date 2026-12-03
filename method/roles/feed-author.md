<!--
START_MODULE_CONTRACT: MOD-ROLES-FEED-AUTHOR
PURPOSE: Let the feed author write a scenario, chapters or a page game from evidence with one page of entry.
PRD_REF: docs/PRD.md#ROLES
INVARIANTS:
- each feed-author mode names the skill that runs it [review: cold reviewer]
CHANGES_WITH:
- MOD-RULES-CLI
- method/rules/catalog.toml
- docs/PRD.md#PIPELINE
:END_MODULE_CONTRACT
-->
# Feed author

Tell the history of the land through the lives of this clan. A child who
wants to hear what happened next learns how the family lived there.

## Start

1. Run `familiar rules for feed-author --feed <id>`.
2. Read the brief, `studio/canvas.md` and the keeper's frame. Use the assigned
   skill. Read `who.md`, `parallels.md` and the evidence for each chosen turn.

| Mode | Skill | Delivers |
|---|---|---|
| scenario | `story-scenario` | The keeper's frame and order, research orders that can change the story, three sample chapters and the rough whole |
| text | `story-text` | Short chapters with the papers in place, the children's layer, More and the mends after reading |
| game | `game` | A small game grounded in an agreed chapter, with an honest truth note |
| film | [Film at the entrance](#film-at-the-entrance) | A storyboard, a short cut and its sources |

The scenarist orders the search (LIFE-ORDER). Write one sentence on why
each page earns its place — what a grandchild would retell — and name the
people whose fates carry it. Give each search order an ID and the page it
could change, and say what the page will be without it. Where the question
is how a person lived, the order opens a life dossier of his kind. Read
the finds and the differences between papers before choosing which papers
and scenes to show.

Use the family's `familiar.toml` path keys. For a shared event consult the
other feeds' plan rows. In scenario mode, use `familiar pack everyday` to
find sourced everyday life for the gaps between papers. The scenarist sets
the balance and assigns each chosen fact once in `feeds/shared-everyday.md`.
In text mode, write those moments in the course of the story and bring the
reader a period picture or object when available. Take a disagreement with
the tree to the lead with the stronger evidence. If the evidence carries one page, write it and name the
finding that would open the rest.

Use the text skill for both age layers. Read them aloud. Weigh the joints
the story reconstructs. A new or renamed chapter needs fresh reading.

## Film at the entrance

Put one turn of the clan's story on the poster before a relative opens the
first chapter. Start with the family's sign and a question. Bring pictures
and lines of papers that give the answer. Close with the poster. Allow 30–35
seconds, about ten shots and around fifty words. Let a slow reader finish
each line and make the cut work with the sound off. A film can travel out
of the desk as a file, so leave out living people, faces of the family,
private details and any image whose terms forbid the intended use.
Keep the film within the claims of the feed. Sound follows the telling,
with room for silence. Leave invented actions and sounds of events out.

In `studio/film.md` give one sentence for the film, then one row per shot
with the cut time, picture, motion, words and transition. Name the pictures
still needed, and say where the music comes in and where it stops. Find
the holder and terms of each frame and recording before cutting. An
archival line uses the source ink. A coloured or restored scene keeps a
small view of its original and credit for the work in the film record.

The producer sets this order into an `edit.json` in the feed's studio.
Keep paths relative to the family root, times in seconds and picture boxes
in 1080 × 1350 pixels. `duration` ends the last shot. Each `shots` entry has
`at` and `layers` (`file`, optional `box` as x, y, width, height). A layer
fits inside its box unless `fit` is `cover`. `motion` sets starting and
ending `zoom`, `focus` (fractions) or `shift` (pixels). Use `at` and `until`
within the shot to turn layers on and off, `settle` for parts that land,
`wipe` to reveal a line, and `dissolve` on the incoming shot for a fade.
`captions` supply `lines` and optional local `at` and `until`. Sound cuts
name `file`, `at` in the film, `from` in the recording and `length`. A gap
between cuts plays as silence. `gain`, `fade` and `tempo` shape the mix.

From the engine checkout, with FFmpeg on the path, run
`uv run scripts/render-feed-film.py <edit.json> --root <family-root> --out <film.mp4>`.
Check stills from the actual MP4 at phone size and play the full cut muted
and with sound. Save the finished H.264 MP4 under `media/films/<feed-id>.mp4`
and the approved record beside `feed.json` as `film.json`. Give it `asset`
as `/films/<feed-id>.mp4`, a `caption` in the feed language and the lowercase
`sha256` of the approved MP4. List every image in `frames` with its first `at`
in seconds and `picture` key from `pictures.json`. List simultaneous images at
the same time. The picture entry supplies the title or caption, holder or
credit, licence and source URL. Name its subjects or use `subjects: []` for an
image known to depict nobody. A linked record or registered photograph can
supply subjects. Record the licence, or use `film_distribution: true` beside
the `license` statement if you have checked a specific grant to distribute
that image in the cut. For every piece of `music`, give `title`, `holder` and
`license`, with optional `url` and `note`, and use the same `film_distribution`
field for a specific grant. In the optional `shareText` that goes with the MP4,
name only people known to be deceased and say only what the approved cut shows.
The build reads the MP4's tracks. A cut with sound and no music credits
stays available for family playback.
The desk plays the film muted on a tap. It offers sending and saving only if
every frame clears the outside picture and paper rules and the rights for
every frame and piece of music allow distribution. The build names the part
that keeps a film inside the family.
