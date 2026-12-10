# Prompt guidelines

How to choose, grade, and select prompts for the expansion. Revise this file as
playtesting shows what works. Back to [README](../README.md).

Every candidate goes through one rubric: **gates** decide whether it qualifies,
**difficulty** measures put it on a level (and catch prompts that can't be clued), and
**quality** measures rank prompts at the same level. The sections after the rubric
give examples, prompt types, how to record a candidate, and how to build cards.

## Clueability rubric

**Not yet checked against playtest data;
the weights are a starting guess.** Each measure is scored separately so it can be
checked against playtest results (see [prompt-pipeline.md](prompt-pipeline.md)). Score each prompt as
a typical American adult player would experience it, looking at the icon pictures, not
as a model that knows every icon's label words. Name the actual icons from
[board-icons.md](board-icons.md).

Older logs and decisions refer to numbered tests: test 1 is G1, tests 5–9 are G2–G6
(test 9, pictured on the board, is G6), and tests 2–4 are now D1, D2, and D4.

### Levels

Predictions use the same five levels as the group's difficulty rating, so the two can
be compared directly:

| Level | Meaning | Card band |
|---|---|---|
| **too easy** | One icon gives it away, usually because it's pictured (G6) | none |
| **easy** | | Blue |
| **medium** | | Red |
| **hard** | | Black |
| **too hard** | Can't be clued, or not reliably | none |

Band colors are used only for card slots: a prompt rated *medium* goes in a Red slot.

### Gates

Yes/no each. A prompt that fails a gate is marked `rejected`, with the gate as the
reason.

| # | Gate | Fails when |
|---|---|---|
| G1 | **Recognition** | Of 5 typical American adults, fewer than 3 would know it instantly once guessed, or fewer than 4 for Blue and Red. Score the count (0–5). Nobody should need it explained |
| G2 | **Durability** | It's unlikely to be familiar in 5–10 years: memes, single-season hits, and short-lived celebrities fail. Recent pop culture is welcome if it has already lasted or crossed into the mainstream (a franchise, an app everyone uses, a widely known star) |
| G3 | **Family-friendly** | It's crude, sexual, hateful, or likely to upset people at a mixed table |
| G4 | **Length** | It's longer than about 24 characters |
| G5 | **Base-game duplicate** | It matches a base-game prompt, including obvious variants (singular/plural, small wording changes). Checked against the private list, not scored by a model |
| G6 | **Pictured on the board** | It's drawn as its own element inside an icon (see below) |

**G5 in detail.** G5 is checked by code against `private/base-game/prompts.csv`, never
by a model: the base-game list must not go into any LLM request, since requests for our
prompts are stored in the committed cache. The check is skipped when the list is
missing. It has two levels:

- **Rejected:** the prompt's normalized form equals a base-game prompt's. That form is
  lowercase, without accents, punctuation, spaces, or a leading "the", "a", or "an"
  (the normalization `tools/simplay.py` uses to match guesses), with each word made
  singular.
- **Flagged for review:** close but not equal, such as the same main words in another
  order or a high string similarity. A person decides, since "small wording changes"
  needs judgment. Flags aren't rejections.

A case-insensitive exact match alone isn't enough: it misses plurals, articles, and
accents.

**G6 in detail.** Some groups place a cube right on a picture detail, which makes
pictured prompts trivial. Look at the icon images, not just the labels; the elements
drawn in each icon are listed in [pictured-elements.md](pictured-elements.md).

- **These count as pictured:** small details and parts of a larger drawing; another
  form of a pictured thing (a different shape, phase, or version of it); and drawings
  of a specific real person, thing, brand, or date that the icon doesn't name.
- **These are fine:** compounds built from a pictured element plus other parts, and
  things a pictured element only symbolizes (the drawing stands for it but isn't a
  picture of it). Score such prompts with the pictured part counted as direct.
- A broader category that includes a pictured element is fine when players read the
  picture as the icon's meaning, not as one member of that category. Reconsider such a
  prompt if playtesters name it from a cube placed on the picture.

### Difficulty

Difficulty comes from **how far the words are from the icons**, not from how obscure
the answer is. Find the **best route**: the clue plan a good clue-giver would use,
from a Main Concept to the answer. Routes must work by placing markers on whole
icons, not on one detail inside an icon's picture; some groups do that, but it isn't
standard play. Then break the answer into its **parts** (each word a guesser must say,
for phrases and titles; each main feature, for things) and rate how the route reaches
each one:

- **Direct:** one obvious icon shows it by its main meaning or an obvious picture.
- **Built:** it takes a Sub-Concept, or two or three icons combined, to show something
  no single icon shows.
- **Far:** no combination states it outright. It needs a secondary label, a metaphor,
  a pun, a chain of ideas, or a final hunt for exact words.
- **None:** no icons get a guesser there at all. One such part makes the prompt too
  hard.

Sometimes the best route clues what an idiom means instead of its words. Then score
the meaning as a single part, not each word: when no clue-giver would build the words,
the meaning, shown with several icons combined, is one built part. The guesser's jump
from the meaning to the exact phrase is scored by D3, exact wording.

| # | Measure | Scale |
|---|---|---|
| D1 | **Foothold**: how well the clue-giver can start | 0: no Main Concept fits and no first association comes to mind, or there are fewer than two other features to show · 1: a Main Concept fits, but the first markers point to many things · 2: Main Concept plus one strong feature narrows it to a small family · 3: Main Concept plus one or two icons is enough for most people |
| D2 | **Parts** along the best route | Each part direct, built, far, or none, with its icons. Count built and far parts |
| D3 | **Exact wording**: can guessers have the right idea and still say something else? | 0: no; once they have the idea, they say the answer (one common name) · 1: yes: a set phrase or title whose exact words must be found, or a thing with a more common name that comes out first |
| D4 | **Neighbors**: the 1–3 likeliest wrong answers from the obvious clue | For each, the icon that separates it, or *none*. Count the ones with none |

### Quality

For ranking prompts at the same level: what makes a prompt fun to clue and guess.

| # | Measure | Scale |
|---|---|---|
| Q1 | **Routes**: distinct clue plans that reach the answer, the best route included. Routes are distinct when they rest on a different idea, not different icons for the same idea. Different clue-givers can take different paths | count |
| Q2 | **Aha neighbor**: a plausible wrong guess that one more clue turns into the answer | yes/no |
| Q3 | **Picture play**: the clue-giver uses an icon's shape or picture cleverly | yes/no |
| Q4 | **New angle**: the best route sees the thing from an unexpected side | yes/no |

The table should groan or laugh at the end, not ask what it means; that's G1.

### Scores

**Difficulty points** = (3 − foothold) + built parts + 3 × far parts + exact wording +
neighbors with no separating icon.

| Points | Level |
|---|---|
| (one icon gives it away) | too easy |
| 0–1 | easy |
| 2–3 | medium |
| 4–5 | hard |
| 6 or more, **or** foothold 0, **or** a part with no route | too hard |

**Quality** = min(Q1, 3) + Q2 + Q3 + Q4, from 0 to 6. Within a level, prefer higher
quality.

These weights are a starting guess, set by hand. They
will be checked against the playtested prompts and refit when there's enough data
(see [prompt-pipeline.md](prompt-pipeline.md#5-evaluate-and-revise)).

**Two phases** (see [prompt-pipeline.md](prompt-pipeline.md#1-analyze)): the screen
scores the gates, D1, D3, and the number of far and none parts; the full ranking
scores everything for the prompts that pass.

## Levels in practice

| Level | What it usually looks like |
|---|---|
| **easy** (Blue) | Every part is direct. A person's first guess from the Main Concept plus the two or three most obvious icons is probably right. One near-miss neighbor is fine |
| **medium** (Red) | Exactly one part is built, **or** every part is direct but the obvious icons point first to a common neighbor. Specific characters, places, and titles with one signature feature. Idioms and titles whose words are all direct icons |
| **hard** (Black) | A built part **and** exact wording (idiom, title, set phrase), **or** two or more built parts, **or** one far part |

**The first-guess test.** As a check on the score, ask what a *person* (not Claude)
would guess from the Main Concept plus the two or three most obvious icons. If that
guess is the answer, the prompt is easy, whatever its form. Claude guessed every
human-clued prompt in one step in the card 2 playtest, so Claude's own sense of
difficulty runs easy. When in doubt, choose the easier level.

**Grading by reading a prompt runs easy.** In the first tabletop playtest (two humans,
printed cards), many prompts were harder than expected, and some were skipped or
failed. A prompt that looks easy can still be hard to build from icons, or the guesser
may not make the association the clue-giver needs. A written route is necessary but
not enough. Levels assigned without play are provisional until playtested. Working
through actual clues, not just naming icons, gives a better estimate.

Lessons from playtesting behind these levels:

- **Direct compounds are easy.** When each part is one obvious icon, the first guess
  is right.
- **Literal idioms and signature titles are not hard.** An idiom whose words are each a
  direct icon can be spelled out with two bare pawns, and a character or title falls
  as soon as its signature feature is clued.
- **One easy built noun doesn't make an idiom hard.** Once the noun is built, the
  direct word next to it gives the phrase: medium. Hard idioms also need a verb or
  meaning the icons don't hand over.
- **Famous titles with direct words go fast.** A well-known title whose words are each
  a direct icon went in one step even from a Red slot: score it easy.
- **No route, no solve.** A part with no route can't be guessed however well the rest
  is clued, and a prompt with nothing concrete to point at can't be started.

Lessons from play about things that look easy:

- **Familiar doesn't mean a foothold.** A concrete, everyday thing has foothold 3 only
  if the Main Concept plus one or two icons picks it out from its siblings. When what
  sets it apart can't be shown (one dish among many, with no shape or color of its
  own), its foothold is 0 or 1, and players skipped such a prompt.
- **A trait points to the most common thing that has it.** Clued by its best-known
  trait, a thing loses to the more common thing with the same trait: guessers name
  that first. Then the foothold is at most 1, and that thing is a neighbor in D4.
- **Common animals and objects have a close neighbor.** Even a well-known animal
  usually has one that shares its colors or home, and a device has a sibling device.
  Foothold 2, with that neighbor in D4, is more typical than 3.
- **Simple things can still be built.** An everyday object that no single icon shows,
  put together from its material, temperature, and shape, is a built part, not direct.
- **Short, ordinary words can be far.** A small word with no icon of its own (a
  pronoun, or a word used in a special sense) is far, even inside a familiar compound.
  Such prompts were among the hardest in play, and one failed because no route to its
  small word landed.
- **Guessers stop at the meaning.** With the right idea, guessers said a plain word
  for it, or the thing's common name, and stopped. That's D3, even when the idea came
  quickly.
- **The favorites used the pictures.** The prompts players enjoyed most were clued
  with an icon's shape or drawing (Q3).
- **Neighbors make good difficulty.** The best moments were plausible wrong answers
  that one more clue fixed (Q2).
- **Hard to show is fine for medium and hard**, as long as there is a route and
  players know the prompt instantly once they get it.
- **Prompts are harder at the table than on paper.** See the tabletop playtest of
  2026-11-16 in `playtests/`.

## Good prompt types

- Everyday objects, animals, foods, places, jobs, activities.
- Modern compounds people actually say: *video call*, *delivery driver*, *escape room*.
- Enduring characters, people, films, books, games, and brands.
- Common idioms whose words suggest concrete icons but need building: *spill the
  beans*, *break the ice*, *elephant in the room*.
- Real people, used sparingly: only names known across generations, with a clueable
  signature (job, look, famous work). They are usually hard.

## Avoid

Each of these scores badly on the rubric; the list is a reminder when drafting.

- Proverbs, literary quotations, and phrases where the exact wording is the whole
  challenge (D3, far parts).
- Long wordings of a simple idea (G4, D3). Use a multi-word phrase only when it's a
  set phrase people always say exactly that way (*Break the ice*). Otherwise trim it
  to its core: *Snooze button*, not *Hit the snooze button*.
- Wordings whose last step is hunting for a verb or function word no icon shows (a far
  part).
- Words about "self", "personal", or "your" as the key part (far or none). Allow at
  most a rare hard prompt like this, and only with a written route.
- Archaic, regional, or specialist vocabulary (G1).
- Things with only one clueable feature: purely abstract single words with no concrete
  angle (D1).
- Near-synonyms of a prompt already on the same card, and prompts that overlap
  another in the same round or the deck (see building cards, below).

## Recording a candidate

Use the `notes` column of `data/prompts.csv`, in this order:

```
Clue: <Main Concept + supporting icons>; Hard: <hardest part = route>; Neighbors: <likely wrong guesses → separating icon>
```

These are the rubric's foothold (D1), hardest part (D2), and neighbors (D4), written
out. `Hard:` is required for Red and Black and optional for Blue. Playtest feedback
goes after these fields.

## Building cards from the pool

Cards are assembled from the whole pool: new drafts, earlier drafts, and approved
prompts alike. A prompt being approved or already on a card doesn't reserve it a
slot.

1. **Score every prompt** with the rubric, re-checking earlier ones too. Its
   `difficulty` is the band for the level it scores, not the band it was drafted for.
2. **Fill slots band by band.** Within a band, prefer higher quality, then the prompts
   that sit most clearly in the level.
3. **Balance each card:**
   - The nine prompts come from different categories (no three animals in Blue).
   - Each band is about as hard as the same band on other cards.
   - At most one pop-culture prompt (title, character, person, brand) in each card's
     Black band, and at most two on the card overall.
   - No near-synonyms or shared key words on the same card.
4. **Balance the deck:**
   - Black leans toward idioms: roughly half idioms and set phrases, the rest split
     between titles/characters/people and compound concepts (*Bucket list*, *Breaking
     news*).
   - Red and Blue lean toward concrete things, with a few phrases and titles in Red.
   - Real people stay rare, roughly one per few cards.
   - **No overlapping prompts.** Overlapping prompts replay each other: the second one
     is clued the same way, or the guessers jump to the first (*Time flies* and *When
     pigs fly* were clued with the same three icons in round 1).
     - **Within a round** (the cards played together), no two prompts share a key word
       or clue alike.
     - **Across the deck** the rule is looser: no two prompts clue alike or feel like
       the same joke. Sharing an ordinary word (*Ice cream*, *Break the ice*) is fine.
     - `tools/overlap.py` flags candidates when a round is selected. See
       [data-and-printing.md](data-and-printing.md#overlapping-prompts-dataoverlap-reviewedcsv).
5. **Leave the rest in the pool** (blank `card`). Mark prompts `rejected` only when
   they fail a gate, so they aren't suggested again.

## Rubric examples

A prompt named in the rubric can't be fairly scored by it: the model reads the example
and its verdict. So the rubric names only prompts reserved for it:

- **Examples:** prompts with status `example` in `data/prompts.csv`, written for the
  purpose. They never go on cards and are never played; they are original, never
  base-game prompts or IneG targets. Their `notes` give the route and the rule each
  one illustrates.
- **Rejected prompts nobody has played,** for gate failures (G6 especially).

The rubric explains the reasoning behind each example rather than play results, and
states lessons from play in general terms. `tools/cards.py check` enforces this: an
example has no card and isn't in any playtest log, and the part of this file that
rubric requests send (from "Clueability rubric" through "Levels in practice") names
no other prompt in the CSV. The check matches whole words, so an ordinary word that's
also a prompt counts too: reword it. Words the rubric uses only as neighbors or
illustrations (skunk, carousel, killjoy) aren't prompts; drafting one later makes the
check fail, which is the point.
