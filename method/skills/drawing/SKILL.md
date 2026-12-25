---
name: drawing
description: Draw one picture from a finished shot card: clear every reference before it reaches the generator, generate within a fixed number of attempts, check the result against the card in full-size crops, and store it as a reconstruction ready for a blind check.
---
<!--
START_MODULE_CONTRACT: MOD-SKILL-DRAWING
PURPOSE: Let an artist of any family turn a shot card into a picture with a host's image model, so that nothing private reaches the model and nothing drawn passes for a portrait or a record.
PRD_REF: docs/PRD.md#PIPELINE
INVARIANTS:
- only family-held photographs go to the generator as a source of a person; a public-domain photograph of a work, uniform or machine may guide posture and physics when nobody in it can be recognised in the result; a living or unknown person's frame may be improved for the family with the original retained and their choice respected [review: cold reviewer]
- attempts are bounded, and a gross error that repeats sends the card back instead of another attempt [review: cold reviewer]
- the stored picture carries the fields the engine's reconstruction and living checks read, and never a portrait or document role [review: cold reviewer]
- the drawing reaches a mark only after a blind check by another hand [review: cold reviewer]
- the skill states what it needs from the host environment and names no generator, model or service [review: cold reviewer]
CHANGES_WITH:
- MOD-ROLES-ARTIST (names this skill as its work)
- MOD-SKILL-SHOT-CARD (the card is this skill's only brief)
- MOD-SKILL-BLIND-CHECK (receives the drawing)
- MOD-CHECKS-ENGINE (checks generated-not-portrait and living-protected read the stored fields)
- MOD-CHECKS-PRIVACY (subjects of a generated picture)
- docs/gate.md (image metadata refused at publication)
:END_MODULE_CONTRACT
-->
# Drawing

Compare a present-day reference with the shot card's period material,
scale and surroundings before drawing. Send a card back if the old
building's form is open. Check the finished silhouette against the same
evidence. For a craft, keep the worker at a distance or show the workshop
and its work. A tool close to the hands invites invented or reversed action.

A drawing invents or reconstructs a scene; a `photo-treatment` processes the same real frame, with its original and explicit disclosure (`forms/photo-treatment.json`).
Treatments use non-generative tools and preserve subjects and dimensions. The treatment and original for a living or unknown person stay in family display.
Never transplant or blend faces; the author and reader verify unchanged features, which pixel dimensions alone cannot prove.

## A keepsake

A keepsake lets a family take home a coat of arms, seal, signature, mark or
line in an ancestor's hand. Begin with the best credited local source. For
arms and seals, write the blazon first, part by part, then paint the whole
achievement from it as an armorial plate of its time would give it, with
the source as the model for composition. Compare every part of the result
with the blazon and the named source, and explain each unclear detail. A
flat line version for a stamp or an engraving may stand beside the
painting; it is never the keepsake's face. If only a coat's name survives,
name the armorial used to draw it. For handwriting, crop and
correct the scan's tone at its native resolution, leaving every stroke as
it was. Give the reading and the writer, paper and year. Keep the source
leaf one tap away. A substitute seal or the clippings of an unidentified
hand can illustrate a story and do not become that person's keepsake.

Order it in the feed's `keepsakes.json` under the chapter ID. Each entry
has an `asset`, `caption`, `description`, `disclosure`, and `orig` with its
own `asset`, `credit`, `license` and corpus `record` when available. Put
the tree IDs of the people it belongs to in `owners`; where the people
have no tree cards, use an empty list. With `family_only: true`, the family
can still save the full-size file at home or behind its login, and the outside
view omits both the keepsake and its file. The chapter and each linked card show the
same image, reading, source and full-size file.

## Восстановление снимка

По поручению семьи можно улучшить её собственный снимок
(`photo-restoration`). Сначала зарегистрируй оригинал через `intake photo`,
укажи всех изображённых и, если известно, кто прислал снимок.
Проверь `permissions.family_app` и `permissions.processing`. Для добавления
цвета нужны `permissions.colourisation` и `recipe.colourisation: true`.
Посмотри последнее `photo_choice` в `family/feedback/inbox/` для изображённых
и отправителя. При отказе оставь показ оригинала. Без личного выбора
действует декларация семейного архива. Оба снимка живого человека или
человека с неизвестным статусом остаются в семейном кабинете.

Прежде чем делать портрет, поставь кадр ровно. Оттиск, переснятый под
углом, овал надгробного медальона, перекошенная рамка или горизонт
показывают, насколько повёрнут сам снимок; поворот снимка — не наклон
головы. Выровняй рабочую копию по оси овала или рамки и запиши угол в
`recipe.straighten_deg` (градусы против часовой стрелки); сам оригинал не
менять. Иначе генератор примет перекос бумаги за позу, и человек на
портрете склонит голову, как не склонял в жизни. Этот же угол читатель
сайта берёт из рецепта и показывает оригинал повёрнутым — в углу портрета,
открытым, в ленте и на карточке, целиком, с пустыми углами; файл и его
контрольная сумма остаются прежними. Нет угла — снимок показан как есть.

Сделать до трёх попыток. Каждую уменьшить до размера оригинала и размыть
для сопоставимой резкости; сравнить позу, контур лица, расстояния между
чертами, причёску, одежду и фон. Записать число попыток, выбранную попытку,
ширину сравнения, радиус размытия и среднюю абсолютную разницу интенсивности
0–255. Числа помогают повторить сверку, но не доказывают сходство лица.
Выбрать ближайшую к кадру, а не самую красивую. Спорное направление взгляда
или другую неразрешимую деталь сохранить отдельными вариантами.
Не предлагать бледную раскраску размытого кадра как готовый результат.

Нельзя пересаживать или смешивать лица, добавлять улыбку, знаки отличия,
форму или детали, которых нет на кадре, выдавать генерацию за оригинал.
Сохранять позу, одежду и фон; цвета и достроенные черты назвать в `invented`
и в подписи. Оригинал всегда рядом одним нажатием. Подпись под оттиском
исключить через `recipe.crop`, сам оригинал не менять.

Форма — `forms/photo-restoration.json`; `ours.kind: photo-restoration`, `id`,
`primary` и `versions`. У каждой версии свой файл, подпись, раскрытие и рецепт:
исходный кадр, SHA-256 обоих файлов, модель с ревизией, дата, точный запрос
или постоянная местная ссылка на него, список додуманного, числа сверки и
номер версии. Необязательное `label` версии (по языкам, как подпись) — человеческое
название варианта для переключателя, например "Смотрит в сторону"; без него
читатель видит "Вариант 1". Старые файлы и версии не перезаписывать. Все варианты доступны
читателю; основной открывается первым. Список для будущей пересборки:
`familiar --root FAMILY feed restorations`. Генерирует среда хозяина, не движок.

## A face for the tree

Family prints are small, grey and each in its own manner; on
the tree they read as smudges. A person's **portrait** is made from the print
for the tree and the card: the same form (`forms/photo-restoration.json`, under
`people.<id>.portrait` in `edition/cards.json`), but a different aim from the
restoration above — not the attempt nearest the print, but the one a relative
knows at once, carried to a good studio photograph of that decade.

- One manner across the whole tree, set on the first three and then kept:
  head and shoulders, the sitter's own pose and gaze, natural colour, soft
  daylight, a plain quiet background of one family of tones, square, sharp at
  1024 px and still a face at 96 px. Keep the actual source rectangle in
  `recipe.crop` and set `recipe.framing` to `"portrait"` if its aspect ratio
  differs from the portrait's.
- The likeness is the point: the build of the face, eyes, hair, the age on the
  print, the clothes of that year as on the print. Nothing the print does not
  show is added to the person; where a feature cannot be seen, the plain
  probable one, named as supplied. A face a little different from the print is
  acceptable because the original is one tap away; the poor print is never the
  main picture once a portrait exists.
- The family can commission a portrait from its own held print. A living or
  unknown person's original and portrait stay in the family's own view.
  Respect the person's recorded choice and keep the original one tap away.
- Where the eyes on the print span a few pixels, the generator supplies them,
  and the person or a close relative sees it at once. Say so in `inferred`.
  For the living, the person is the better source than any print: their word
  on a feature, or a close phone shot of the same print, makes the next version.
  The old one stays as a version.

The card is the authority on what the picture shows; you are the authority on
whether the picture shows it. You do not invent the scene again and you do not
fix the card in silence. Found an error in the card: record it, change in the
prompt only what does not contradict a fact, and send it to the director.

**Inputs:** the shot card whole, the feed's character sheet, one finished
drawing of the feed as a style sample; for a correction, the old file and the
recorded findings.

**Output:** the picture in the feed's media under a new version name, its
picture record, and a generation log.

## What the host environment provides

- An image model that accepts a text prompt and sample images, and returns a
  picture. Without one, this role cannot be held: say so and stop.
- A way to crop and resize an image and to strip its metadata.
- A reviewer who has not seen the card, for the blind check.

Which model, at what price and through which account is the host's choice; it
is not part of the method.

## Engine commands

Commands marked *planned* are not in the engine yet. Until they are, do the
same by hand from the files named in the brief, or with the host's tool for
it, and say which in your report.

| Command | Gives | State |
|---|---|---|
| `familiar rules for` | the resolved rules and settings of this feed, for the role `artist` with `--feed <id>` | present |
| `familiar tree person` | a person's dates and life status, to clear a photograph | present |
| `familiar feed refs` | every image of a generation log checked against the tree and the photo rights: living, child, unknown | planned |
| `familiar feed check` | mechanical findings, among them reconstruction and living-person checks of pictures | present |
| `familiar feed accept` | the stage `drawing` marked passed for current chapters | present |

## Order

1. **Plan from above.** Read the card and draw the plan in words: who stands
   where, who moves where, who looks at what. A plan that does not close
   (groups collide, a gaze target behind the head) goes back to the director
   before any generation: that is cheaper than three attempts.
2. **Clear the references.** List every image you mean to give the model: the
   style sample, the card's samples, sheets of characters, an old version.
   For each image that shows a person, run `familiar tree person` and write
   their life status and age at the time of the photograph. Only a family
   photograph that the card names as a face source can inform a drawn scene.
   Study a public-domain work reference locally for posture and physics.
   Log its holder and licence. Describe the mechanics to the generator
   without sending the outside photograph or reproducing a bystander's face.
   Use the restoration procedure above to improve a living or unknown
   person's own frame. Write the cleared list into the log first.
3. **Choose the way.** New shot or new staging: draw anew from the prompt; an
   old file serves only as a sample of style and place. A local error (a cap,
   teeth, an envelope): edit the old file, saying what changes and what stays.
4. **Tell each sample its job.** "style, not scene"; "cut of the coat, not the
   coat". Keep the feed's style; do not pick a new one.
5. **Generate and look.** At most three generations per shot. Each time look
   at the whole, then at full-size crops. The same gross error twice means the
   card is wrong, not the luck: stop and return the card with the error named.
6. **Self-check against the card and the plan:** meaning readable in two
   seconds; one direction per group; each gaze lands, in space and not only on
   the flat picture; one light of the card's colour; only listed objects,
   whole, on the right side, in the right state; counts by crops; no letters
   or digits; the caption says what is visible. An edit redraws more than it
   was asked to: check the whole frame again after every edit.
7. **Store.** A new version name; old versions are never overwritten. Strip
   all metadata the model wrote into the file: publication refuses it. Write
   the picture record:
   - `kind`: `generated-reconstruction`, `reconstruction`: `true`;
   - `caption`: the card's caption, in every language of the feed;
   - `subjects`: the feed symbols of the people drawn, `[]` for none;
   - `ours` and `orig` when the card names an original;
   - never a `role` of portrait or document, never in the feed's documents.
8. **Log honestly:** file, scene, chapter, prompt, the cleared references,
   attempts, what was checked, what did not work, what could not be counted
   (a limb behind a body). Small remains are no reason for a fourth attempt;
   they go in the log.
9. **Hand over.** Run `familiar feed check <feed>`; then give the picture and
   the page title, nothing else, to the reviewer for a blind check. After a
   verdict of keep or fix caption, `familiar feed accept <feed> --stage
   drawing`. You never check your own drawing blind.

## Known failures

- **A one-detail fix is not local.** "Turn only the boy" moved the boy and
  redrew the crowd into a collision. Look at the movement of the whole group.
- **A ban that empties a thing.** "Blank clock face" gives a clock with no
  face; ask for "tick marks, two hands, a pendulum, no numerals".
- **Props for comfort.** A candle by day, a vase on a clerk's desk, a pen of
  the wrong century. Closed by the card's "nothing else"; check it.
- **Golden light at night; a face "in shadow" as a black hole.** Name colour
  and strength; ask for "the edge of the cheek in cold light".
- **Counted on a thumbnail.** A foal with five legs is invisible at that size.
- **Twins in a crowd.** All differ in face, age, height, clothes; no more than
  two in one pose.
- **The caption promises more** than the picture shows: fix one of them.
- **A picture assembled by a program.** Asked for arms or for a castle as it
  stood, a builder wrote code that stacks shapes: a shield of four
  rectangles, boxes with roofs on a hill of stamped trees, a title across
  the sky. That is a diagram, and a family will not keep it. Paint the thing
  with the period source as the model, check it part by part against that
  source, and put no lettering in the frame.
- **Conservative photo-treatment:** a generator repaints faces and letters;
  use a separate non-generative tool. For a generated photo-restoration, follow
  the family-photo procedure above and disclose every inferred detail.

## Forks

- **No original exists.** The drawing stands alone; its sources say so.
- **The card asks for a face without an eligible reference.** Draw the
  person turned away and tell the director.

## In the report

Pictures drawn and attempts; the cleared references; what the card got wrong;
a section "What was wrong in the brief and the tools".
