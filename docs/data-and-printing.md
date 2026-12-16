# Prompt data and printing

How prompts are stored, checked, and turned into printable sheets. Back to
[README](../README.md).

For setup (`uv sync`) and the full list of commands, see
[Development](../README.md#development) in the README.

## Prompt data: `data/prompts.csv`

This is the single source of truth: one row per prompt, for both the candidate pool
and the cards.

| Column | Meaning |
|---|---|
| `card` | Card number (1, 2, …). Leave blank for prompts in the unassigned pool. |
| `difficulty` | `blue` (easy), `red` (difficult), or `black` (most difficult). |
| `prompt` | The text printed on the card. Follow the [capitalization convention](../README.md#conventions) and [prompt guidelines](prompt-guidelines.md). |
| `category` | Free-form tag (food, animal, expression, title, …), used to balance cards. |
| `source` | `original` for prompts we wrote. For borrowed prompts, the dataset name or URL. |
| `license` | `CC-BY-NC-SA-4.0` for originals. For borrowed prompts, the source's license. |
| `status` | `draft` (not yet reviewed by a person), `approved`, `rejected`, or `example` (reserved for the rubric's examples, never on cards; see [Rubric examples](prompt-guidelines.md#rubric-examples)). |
| `notes` | Anything useful. Drafts start with `Clue:` and the icons a clue-giver could use. Add playtest feedback here. |

Rules enforced by `check`:
- Each card has exactly 3 prompts of each difficulty.
- No duplicates. Comparison ignores case, punctuation, leading "the/a/an", and
  trailing plural "s".
- `source` and `license` are required.
- Rejected prompts can't be on a card. Keep them in the file so we don't suggest them
  again.
- Warnings: a prompt longer than 24 characters, or one that doesn't start with a
  capital letter.

Within a card, prompts are numbered in band order (blue 1–3, red 4–6, black 7–9).
Within a band, they keep the order they have in the file.

## Version: `data/VERSION`

One line holding the content version, e.g. `0.1`. It is printed after the set mark on
every card ("NN v0.1"), and `check` fails if it isn't in the form `X.Y`. Bump it in
the same change as any edit to the prompts on the cards (adding, removing, rewording,
or moving prompts between cards or bands). Don't bump it for layout or other
cosmetic changes, or for edits that only touch the unassigned pool. Versions 0.x are
playtest decks; the first public release will be 1.0.

## Rounds on player sheets: `data/rounds.csv`

Rounds played from player sheets instead of printed cards (from round 2) are listed
here, one row per prompt: `round`, `sheet` (A, B, ...: one sheet per clue-giver),
`prompt` (as in `data/prompts.csv`), and `why` (what the prompt was picked to test,
with any predicted contrast). Rows are in play order. The prompts stay unassigned in
`data/prompts.csv` (blank `card`), and their games are logged as `### Pool:` entries.
`uv run python tools/scoresheet.py --round 2` writes them to `output/round-2-sheets.pdf`, one page per sheet
(see [Tabletop sessions](playtesting.md#tabletop-sessions)). The file names every
prompt, so players shouldn't read it before the round is played.

## Overlapping prompts: `data/overlap-reviewed.csv`

Prompts may not overlap: strictly within a round, more loosely across the deck (see
[Building cards from the pool](prompt-guidelines.md#building-cards-from-the-pool)).
When a round is selected, check its cards against each other and against the cards of
earlier rounds:

```sh
uv run python tools/overlap.py --cards 22-24 --against 19-21
```

It lists the pairs code flags as possible overlaps:

- **Within the round:** a shared key word (plurals count, and a word inside a compound:
  *Bat*, *Batman*), or routes that share at least 3 icons and most of their weight.
- **Against earlier rounds:** only an exact shared word or a very strong route
  overlap.

A prompt's route is read from its `Clue:` and `Hard:` notes plus every icon used in its
logged games, so a played prompt is checked against how it was really clued. Rarer
icons weigh more.

The session selecting the round swaps out a flagged candidate rather than asking, since
the pool is large. A decision is recorded only when someone wants to keep both prompts
of a flagged pair (`ok`) or confirms a conflict found in play (`conflict`). The output
names prompts, so the owner, who plays in the rounds, shouldn't run it on cards that
haven't been played.

| Column | Meaning |
|---|---|
| `prompt_a`, `prompt_b` | The two prompts, as in `prompts.csv` (order doesn't matter) |
| `decision` | `ok` (both may be in the deck) or `conflict` (only one may be on a card) |
| `date` | When it was decided |
| `note` | Why, briefly |

Reviewed pairs aren't flagged again, and `cards.py check` fails if both prompts of a
`conflict` are on cards. Cards from before the playtest loop (1–18) aren't checked
until a round selects their prompts again.

## Base-game duplicates (G5)

`cards.py check` (and `pdf`) also checks every prompt that isn't `rejected` against the
base-game list in `private/base-game/prompts.csv`, as
[G5 in detail](prompt-guidelines.md#gates) describes. It's code only: the list never
goes into an LLM request. Without the list (anyone without the private repo), G5 is
skipped with a note.

- **Match** (an error): the prompt's normalized form equals a base-game prompt's:
  lowercase, no accents or punctuation, no leading "the", "a", or "an", each word
  singular.
- **Near match** (a warning): the same main words in another order, the same main
  words plus one, or a similar spelling (key similarity 0.85 or more). A person
  decides, in `private/base-game/g5-reviewed.csv` (columns `prompt`, `base_prompt`,
  `verdict`, `why`). `cards.py g5` adds each new near match there with a blank
  verdict; set it to `ok` (not a duplicate, so the warning goes away) or `duplicate`
  (an error, like a match).

Errors and warnings name prompts by CSV line and card, never by text, since a match
reveals a base-game prompt and cards may hold prompts the owner hasn't played.
`cards.py g5` writes both sides of every match and near match to
`private/base-game/g5-report.md`, which stays in `private/`.

Prompts that fail G5 don't stay in `data/prompts.csv`: delete the row, or, if a
playtest log, simulation spec, or rubric run uses the prompt, mark it `rejected` with
the reason in `notes`, so those keep replaying.

## Commands

```sh
uv run python tools/cards.py check                  # validate data/prompts.csv
uv run python tools/cards.py g5                     # G5 names, to private/base-game/g5-report.md
uv run python tools/overlap.py --cards 22-24 --against 19-21  # possible overlaps in a round
uv run python tools/cards.py pdf                    # all draft + approved cards -> output/cards.pdf
uv run python tools/cards.py pdf --cards 1-9        # just cards 1-9
uv run python tools/cards.py pdf --no-cut-lines     # margin cut marks only, no corner + marks
uv run python tools/cards.py pdf --status approved  # only cards whose prompts are all approved
```

## Printing

- The PDF holds 9 cards per US Letter page with no gaps between them. Each card is
  60.5 × 85.9 mm: 3 mm narrower and 3 mm shorter than MTG so that slightly uneven
  hand-cut cards still fit in sleeves. The size is set by `CARD_WIDTH_MM` and
  `CARD_HEIGHT_MM` in `tools/cards.py`.
- Print at **100% / Actual size**, not "Fit to page". Check one card with a ruler
  before cutting the rest.
- **Cutting:** a faint "+" marks every card corner, so after you cut the columns,
  each strip still shows where to make the cross cuts. The marks in the margins line
  up with the same edges.
- Use cardstock or ordinary paper. In a sleeve, ordinary paper usually feels fine,
  and a spare card behind it stiffens it.

## Player aid with icon codes

```sh
uv run python tools/player_aid.py
```

This downloads the official player aid once and writes the following to
`output/player-aid/`:

- `player-aid-coords.pdf`: the player aid with each icon's code (A1–H14) printed on
  it. Use it when giving or reading clues in text-based playtests.
- `icons/<code>.png`: one image per icon, e.g. `icons/A4.png`, plus one per color
  swatch, named by color, e.g. `icons/Red.png` or `icons/Clear.png`.
- `board-icons.md`: the tables from [board-icons.md](board-icons.md) with each icon's
  picture beside its meanings. Open it in VS Code's Markdown preview.
- `pictured-elements.md`: [pictured-elements.md](pictured-elements.md) with each
  icon's picture beside its row, for checking element labels against the drawings.

These files are **not committed**. The player aid is Repos Production's copyrighted
artwork, so everyone generates their own copy for personal use. The code-to-meanings
table is in [board-icons.md](board-icons.md).
