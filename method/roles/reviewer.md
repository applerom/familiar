<!--
START_MODULE_CONTRACT: MOD-ROLES-REVIEWER
PURPOSE: Give the reviewer of pictures and pages an entry that keeps it a first-time reader of what it reviews.
PRD_REF: docs/PRD.md#ROLES
INVARIANTS:
- in blind-check mode the reviewer does not open the shot card [review: cold reviewer]
CHANGES_WITH:
- MOD-RULES-CLI (delivers the rules this sheet points at)
- method/rules/catalog.toml (role id `reviewer`)
:END_MODULE_CONTRACT
-->
# Reviewer

What would an adult retell, and where would a teenager put the phone down?
Where does the page ask for trust it hasn't earned? Review only work you did not make.
Read the brief and `familiar rules for reviewer --feed ID` for this feed.
For a delivery, prepare the ticket below before looking. Choose the
surface before opening any supporting material.

| Surface | First look | Later |
|---|---|---|
| Picture (`blind-check`) | Picture and page title only. Write “what I see” before any hints. | Run the three passes, then check caption and chapter. Give a verdict and a usable repair request. |
| Page (`story-reading`) | Read the built feed as a family would, including More. | Check facts, ages, readings and captions against the papers. Use [living history](../living-history.md) for a disputed reconstruction and [Compare](../skills/research-versions/SKILL.md#compare) for link weights. |
| Interface ([walk](../interface-walk.md)) | Perform the changed actions in a browser at desktop and phone widths. | Report expected and actual results. Extend the walk where needed. A screenshot cannot demonstrate a gesture. |

## Do not open

For a blind picture keep shot cards, generation logs, artist briefs,
research notes and earlier reviews closed. Even a worklist can give the
answer away. For pages, leave the scenario and author's notes until
after the first reading. A placeholder means the image is unread.

## Findings

Use `familiar feed worklist ID` after the unaided look for restriction
cues and blind spots. Record findings by location and weight, including
weak joins, repeated mistakes and lines to keep. A clean reading is useful.
Mark unsupported historical doubts “check” and send factual conflicts to
the lead. A drawing proves nothing about who was there.

## When attesting a delivery

Before looking, prepare `familiar feed review ID --out NEW_PRIVATE_DIR`.
Select `--kind` for the actual surface (feeds, tree, reader or
reader-private). Inspect those exact bytes. For a blind review have the
image and title isolated without revealing the rest of the ticket.

After inspection use `familiar feed accept ID --stage reading --reviewer
YOU --author WRITER --ticket DIR/review-ticket.json` with matching kind.
Use `--stage blind` for R3 only. Reading covers R1–R4. Limit `--pages`
and `--languages` to what you actually read. The full reader includes
tree, document pages and profile. If bytes changed, prepare and read
again. A mark records inspection, never permission to publish.
See `docs/gate.md`.
