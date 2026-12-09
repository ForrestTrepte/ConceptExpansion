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

| # | Gate | Fails when | Examples |
|---|---|---|---|
| G1 | **Recognition** | Of 5 typical American adults, fewer than 3 would know it instantly once guessed, or fewer than 4 for Blue and Red. Score the count (0–5). Nobody should need it explained | Pipe dream 4, Red herring 3 |
| G2 | **Durability** | It's unlikely to be familiar in 5–10 years. Recent pop culture is welcome if it has already lasted or crossed into the mainstream (a franchise, an app everyone uses, a widely known star) | memes, single-season hits, short-lived celebrities |
| G3 | **Family-friendly** | It's crude, sexual, hateful, or likely to upset people at a mixed table | |
| G4 | **Length** | It's longer than about 24 characters | |
| G5 | **Base-game duplicate** | It matches a base-game prompt, including obvious variants (singular/plural, small wording changes). Checked against the private list, not scored by a model | |
| G6 | **Pictured on the board** | It's drawn as its own element inside an icon (see below) | Hammer (drawn in B12), Cactus (drawn in B4) |

**G5 in detail.** G5 is checked by code against `private/base-game/prompts.csv`, never
by a model: the base-game list must not go into any LLM request, since requests for our
prompts are stored in the committed cache. The check is skipped when the list is
missing. It has two levels:

- **Rejected:** the prompt's normalized form equals a base-game prompt's. That form is
  lowercase, without accents, punctuation, spaces, or a leading "the", "a", or "an"
  (the normalization `tools/simplay.py` uses to match guesses), with each word made
  singular. So *Doughnuts*, *Wizard of Oz*, and *Pinata* match *Doughnut*,
  *The Wizard of Oz*, and *Piñata*.
- **Flagged for review:** close but not equal, such as the same main words in another
  order or a high string similarity. A person decides, since "small wording changes"
  needs judgment. Flags aren't rejections.

A case-insensitive exact match alone isn't enough: it misses plurals, articles, and
accents.

**G6 in detail.** Some groups place a cube right on a picture detail, which makes
pictured prompts trivial. Look at the icon images, not just the labels; the elements
drawn in each icon are listed in [pictured-elements.md](pictured-elements.md).

- **These count as pictured:** small details and parts of a larger drawing (*Doormat*:
  the mat at B14's door; *Anchor*: the emblem on A11's yacht); another form of a
  pictured thing (*Full moon*: E2's crescent moon); and drawings of a specific thing
  the icon doesn't name (*Abraham Lincoln* and *Cleopatra* in A2, *April Fools' Day*
  from A10's "1 APRIL" page).
- **These are fine:** compounds built from a pictured element (*Bookworm* = the A5
  book + a built worm), and things a pictured element only symbolizes (*Christmas*:
  B10 shows a Christmas tree, not Christmas). Score such prompts with the pictured part
  counted as direct.
- A broader category that includes a pictured element is fine when players read the
  picture as its own meaning: C6 shows a smiley face, but players read it as "happy",
  not as one member of a category it belongs to. Reconsider such a prompt if
  playtesters name it from a cube placed on the picture.

### Difficulty

Difficulty comes from **how far the words are from the icons**, not from how obscure
the answer is. Find the **best route**: the clue plan a good clue-giver would use,
from a Main Concept to the answer. Routes must work by placing markers on whole
icons, not on one detail inside an icon's picture; some groups do that, but it isn't
standard play. Then break the answer into its **parts** (each word a guesser must say,
for phrases and titles; each main feature, for things) and rate how the route reaches
each one:

- **Direct:** one obvious icon shows it by its main meaning or an obvious picture
  (food, vehicle, fire, cold, money).
- **Built:** it takes a Sub-Concept or two or three icons combined (lava = fire +
  liquid + stone; drowning = person + water + death).
- **Far:** no combination states it outright. It needs a secondary label, a metaphor,
  a pun, a chain of ideas, or a final hunt for exact words ("fine" in *Fine print*,
  "herring" in *Red herring*).
- **None:** no icons get a guesser there at all. One such part makes the prompt too
  hard.

Sometimes the best route clues what an idiom means instead of its words. Then score
the meaning as a single part, not each word. *Party pooper* is best clued as "a
person who makes a party sad": person (C2/D2) + sad (D6) + celebration (B10). Nobody
needs to build "pooper". That meaning is one built part (several icons combined). The guesser's jump from the meaning to the exact phrase is
scored by D3, exact wording.

| # | Measure | Scale | Anchors |
|---|---|---|---|
| D1 | **Foothold**: how well the clue-giver can start | 0: no Main Concept fits and no first association comes to mind, or there are fewer than two other features to show · 1: a Main Concept fits, but the first markers point to many things · 2: Main Concept plus one strong feature narrows it to a small family · 3: Main Concept plus one or two icons is enough for most people | 0: Irony, Paradox (nothing to point at). 1: Mall (building + money + clothing → store, shop, market), Janitor (job + building; cleaning has no icon). 2: Panda. 3: Doughnut, Raincoat |
| D2 | **Parts** along the best route | Each part direct, built, far, or none, with its icons. Count built and far parts | Lava = built (fire + liquid + stone). "Fine" in *Fine print* = far (only a secondary label of H11, whose picture reads "thin") |
| D3 | **Exact wording**: can guessers have the right idea and still say something else? | 0: no; once they have the idea, they say the answer (one common name) · 1: yes: a set phrase or title whose exact words must be found, or a thing with a more common name that comes out first | 0: Doughnut, Panda. 1: Red herring ("a false clue" isn't enough), Party pooper (they say "killjoy"), Automobile (they say "car") |
| D4 | **Neighbors**: the 1–3 likeliest wrong answers from the obvious clue | For each, the icon that separates it, or *none*. Count the ones with none | Panda vs. skunk: B4 (bamboo) or D13. Glasses vs. monocle: the number of circles. Doughnut vs. bagel: Pink (frosting) |

### Quality

For ranking prompts at the same level: what makes a prompt fun to clue and guess.

| # | Measure | Scale | Examples |
|---|---|---|---|
| Q1 | **Routes**: distinct clue plans that reach the answer, the best route included. Routes are distinct when they rest on a different idea, not different icons for the same idea. Different clue-givers can take different paths | count | Dracula: fangs and blood, or a coffin, a cape, and night. Slinky: the coil, or walking down stairs |
| Q2 | **Aha neighbor**: a plausible wrong guess that one more clue turns into the answer | yes/no | skunk → Panda, killjoy → Party pooper, carousel → Ferris wheel, golden goose → Cash cow |
| Q3 | **Picture play**: the clue-giver uses an icon's shape or picture cleverly | yes/no | Doughnut (G4 is the ring), Slinky (G3 is the coil), Ferris wheel (G4 + G14) |
| Q4 | **New angle**: the best route sees the thing from an unexpected side | yes/no | Raccoon (clued as a masked burglar raiding the trash) |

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

These weights are a starting guess, set by hand to match the examples below. They
will be checked against the playtested prompts and refit when there's enough data
(see [prompt-pipeline.md](prompt-pipeline.md#5-evaluate-and-revise)).

**Two phases** (see [prompt-pipeline.md](prompt-pipeline.md#1-analyze)): the screen
scores the gates, D1, D3, and the number of far and none parts; the full ranking
scores everything for the prompts that pass.

## Levels in practice

| Level | What it usually looks like | Examples |
|---|---|---|
| **easy** (Blue) | Every part is direct. A person's first guess from the Main Concept plus the two or three most obvious icons is probably right. One near-miss neighbor is fine | Doughnut 0, Panda 1, Raincoat 0, Slinky |
| **medium** (Red) | Exactly one part is built, **or** every part is direct but the obvious icons point first to a common neighbor (ferris wheel → carousel; Las Vegas → casino). Specific characters, places, and titles with one signature feature. Idioms and titles whose words are all direct icons | Ferris wheel, Las Vegas, Dracula, Cash cow, Dark horse |
| **hard** (Black) | A built part **and** exact wording (idiom, title, set phrase), **or** two or more built parts, **or** one far part | Bite the dust, Jump ship, Fine print 5, Red herring 5, The Wizard of Oz |

Worked scores: Party animal 1 (foothold 3, both words direct, exact wording 1): easy,
though a set phrase can look harder than it is. Fine print 5 (foothold 2, "fine" far,
exact wording 1): hard. Irony (foothold 0): too hard.

**A full example: *Cash cow*** (an AI-scored illustration; not playtested).

- **Gates:** pass. G1: about 5 of 5 know it. G2: lasting idiom. G3: fine. G4: 8
  characters. G5: no base-game match. G6: no cow is drawn on the board.
- **Best route:** Expression (B8) as the Main Concept, then the words: cash = money
  (C8), and cow = animal (A4) + Black + White (the spotted coat). The meaning,
  something that makes money again and again (C8 + G14), confirms the idiom.
- **D1 Foothold 2:** Expression + money + animal narrows it to a small family (cash
  cow, fat cat, golden goose).
- **D2 Parts:** "cash" direct, "cow" built. 1 built, 0 far.
- **D3 Exact wording 1:** a set phrase; a guesser with the idea may say "money maker"
  or "gold mine".
- **D4 Neighbors:** fat cat (separated by the cow's Black + White), golden goose
  (separated by Yellow and a bird), gold mine (separated by the animal). 0 with no
  separating icon.
- **Difficulty points:** (3 − 2) + 1 + 0 + 1 + 0 = 3, so **medium** (Red).
- **Q1 Routes 2:** the words (cash + cow) and the meaning (money again and again).
  **Q2 Aha neighbor:** yes, golden goose → Black + White → cash cow. **Q3 Picture
  play:** no. **Q4 New angle:** no.
- **Quality:** min(2, 3) + 1 + 0 + 0 = 3 of 6.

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

- **Direct compounds are easy.** *Raincoat* (clothing + rain): each part is one obvious
  icon, so the first guess is right.
- **Literal idioms and signature titles are not hard.** *Party animal* (celebration +
  animal) can be spelled out with two bare pawns. A character with one signature
  feature (*Dracula*: fangs and blood) falls as soon as that feature is clued.
- **One easy built noun doesn't make an idiom hard.** *Cash cow* and *Dark horse* are
  medium: once the animal is built, the direct word next to it gives the phrase. Hard
  idioms also need a verb or meaning the icons don't hand over (*Bite the dust*, *Jump
  ship*).
- **No route, no solve.** A part with no route can't be guessed however well the rest
  is clued, and a prompt with nothing to point at (*Irony*) can't be started.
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
