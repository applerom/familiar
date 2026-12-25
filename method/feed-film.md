# Film at the entrance

Put one turn of the clan's story on the poster before a relative opens the
first chapter. Start with the family's sign and a question. Bring pictures
and lines of papers that give the answer. Close with the poster, or with
its sibling in the film's own look when the poster is drawn and the film
is photographic. Allow 30–35 seconds, about ten shots and around fifty
words; a film that needs a minute to land its turn may take it. Let a slow reader finish
each line and make the cut work with the sound off. A film can travel out
of the desk as a file, so leave out living people, private details and any
image whose terms forbid the intended use; a face of the family's dead comes
in only inside a reconstructed scene and only where the family's
`family/archive-rights.json` allows it. Keep the film within the claims of
the feed. Sound follows the telling, with room for silence, and the music
stays under the voice. A scene's own sound may carry a shot only when it
sounds like the thing itself (breath inside a mask is muffled, a foundry
roars); a sound that is nearly right cheapens the film more than silence.

Conceive the film whole before any frame exists. Write the one sentence it
is about and the feeling it must leave, then every shot in order: what is
seen, read and heard, and what that shot turns in the story. A shot does
not illustrate a word of the voice (a trade named, a man at that trade); it
is a turn of a fate, at the scale of the fate and not of a job. Draw all
the stills in one wave and one visual key, cut them in rhythm with the
words and sound, and show the owner that cut: the whole film without
motion. Only a film he accepts as a whole earns the polishing of a frame
or paid motion. Frames perfected one at a time answer whether a mask is
right, never whether there is a film.

A film still is a drawing and owes what a chapter drawing owes: a shot
card (skill `shot-card`) that stages the scene from above, and a blind
check (skill `blind-check`) before the owner sees the cut. A wave drawn
from one-paragraph frame notes repeats the errors the cards exist to stop:
a door that opens straight onto the yard, people asleep where nobody
slept, a lamp nobody carried. The director's own look counts hands and
legs; it does not replace the reader who asks how these people came in,
where they sleep and what lights the room.

Plan the light of the whole reel before the frames. A motif (a fire, a
lamp) stands only in the scenes where it truly was. Put into every scene,
it turns each one into the setting that shows it best, and a reel of night
frames reads as gloom in which the true night scenes lose their force. Let
what happened by day be day, and count the dark frames: more than half is
a reason to plan the reel again.

A film tells the fates of the family's own people, not a chronicle of the
time: every scene is their own, built from what real period photographs
show of the place, kit, work and light, never a stranger's photograph
brought to life and never an archival still standing in the cut. A scene
bursts into its moment at the height, about five seconds of action with the
telling things of that time and place: the fight under way, the work under
way, not the pose a photographer asked for. The motion is taken from how
the thing was really done (CRAFT-SHOT-PHYSICS) and who would have stood
there (a son leaving for good is seen off by his father and mother), and
its kit from real
photographs of that army or trade (a gas mask of that year, not a cloth over
the face). Each scene is first a still the owner approves, and the still
already says who, where and what by the place, the kit and the act,
readable at a glance. A face made from a family photograph is not owed to
every scene: one is enough for a film, and it is never a close-up, because
a made face is the first thing the family tests and the first to fail.
Motion adds action, never meaning; ask it for what moves well (water, fire,
smoke, light, the camera) and let the cut carry the energy.
The film record names the photographs each scene was built from.

When the film has a voice, the voice tells the clan's spirit the way a film
poster does: a hook, a rhythm, a rise, the name. It names the people by
their names, not by their order of birth, which relatives do not hold in
mind, and it is acted line by line, never read like a book. It does not read out the
papers (a register's column, a list's verdict); a paper may stand as a
picture. Find the spine in what the clan's people did again and again in
their own deeds, not in a saying stretched over them and never in a
division the readers stand on both sides of (CRAFT-READERS-ON-BOTH-SIDES).
A war belongs in such a film when it comes through a fate: every time
knows it, it names the epoch at a glance, and it is told with the blood and
pain that come with any valour, never as glory and never as a paper.
Agree the idea, the words and the whole shot list with the owner before an
executor draws a frame or any voice or motion is paid for; then direct the voice inside the text: pauses, emphasis, the stress of an old word.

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
