# Independent reading of the invented Russian demonstration

`attestations.json` was written with `feed review --kind reader` and
`feed accept --kind reader` after reader `u13-codex-gpt-6.1-sol` read the
Russian introduction, chapter, literal two-field excerpt, child question,
profile and projected eleven-person tree on 17 November 2026.
The original family was authored for the fictional replay on 12 November.

The reader corrected unsupported packing details, the missing excerpt caused
by chapter subject inheritance, and an unconfirmed imported death displayed
on Gottlieb's timeline. His birth year comes from the invented certificate;
the raw GEDCOM and attributed hypothesis remain preserved. A private paper's
catalogue title no longer repeats a living person's birth details.
Corrected projections were read again before the command accepted four units.
This does not claim another independent review of those small corrections.

The public projection shows only names and kinship for protected people.
Friedrich's childhood passage and the living daughter's birthplace are absent;
the story remains complete without omission markers. Only literal text excerpts
are shown. Placeholder images are not scans and were not accepted or published.
Other state files and caches are disposable; this reading registry is not.

The tree was read again after making update order independent of checkout
modification times. Its recorded dates and source ids now determine the order;
the same reviewed tree is built from a clean archive on Linux.

## Living history, 0.69.0

The saved marks refer to earlier bytes. Prepare the new reading from the
fictional family root:

```sh
familiar feed review volga-1941 --kind reader --out REVIEW_DIR
```

Read the eight Russian text units in the ticket: the introduction, five
chapters and both age layers, the tree and the profile. Inspect the seven
registered images. Check the surname and arrival
pages, the light and dark sequence, the diagrams, both attributed literal
excerpts and their grounds in More. Check both death decisions against their
original imports and the separate witness accounts. Verify that the closed
relatives and full papers contribute only what the public projection permits.

The independent reader records the inspected ticket with the implementation
agent as author:

```sh
familiar feed accept volga-1941 --kind reader --stage reading --ticket REVIEW_DIR/review-ticket.json --author gpt-6.2-sol-m7 --reviewer REVIEWER_ID
```

For a reimport, write the draft with `feed chapters volga-1941 --out DIR`.
Keep the two reviewed literal entries in `documents.json` and map the draft's
record references back to their IDs before preparing the new reading. The
public delivery needs each excerpt's explicit field and subject bindings.
