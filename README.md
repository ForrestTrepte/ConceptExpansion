# New Notions

*An unofficial fan expansion for Concept.*

A free, printable, fan-made expansion deck of new prompts for the party game
[*Concept*](https://boardgamegeek.com/boardgame/147151/concept) by Repos Production.
This project is not affiliated with or endorsed by Repos Production or Asmodee.

## Goals

- **Modern, familiar prompts.** The base deck has dated references and obscure
  phrases (e.g. "What's bred in the bone comes out the flesh"). Every prompt here
  should be something a typical American adult today would recognize right away.
- **Clueable with the board.** Each prompt must be guessable using the icons on the
  Concept board (see the player aid below and [docs/board-icons.md](docs/board-icons.md)).
  Hard prompts should be hard because they need clever clues, not because nobody
  knows what they mean.
- **Drop-in compatible.** Cards use the same 3×3 layout as the base game, so they
  can be swapped with the base deck and play by the normal rules.
- **Easy to print at home.** The cards are Magic: The Gathering size, printed on
  ordinary US Letter paper, cut out, and slid into standard MTG sleeves.
- **Free to share.** Every prompt is original or taken from an openly licensed source,
  and we record where each one came from.

## Resources

- [deep-research-report.md](deep-research-report.md): a ChatGPT deep research report
  on existing expansions, fan content, and open word sources. Use it for ideas only.
  It is not a plan.
- [Concept player aid (PDF)](https://cdn.svc.asmodee.net/production-rprod/storage/games/concept/new-box/helpsheets2026/con-en01-player-aid-mkt-1767696650pHOQV.pdf):
  every board icon and what it can mean. Use it to check whether players can clue a
  word or phrase with the game's concepts. There is a text version in
  [docs/board-icons.md](docs/board-icons.md).
- [Concept rules (PDF)](https://cdn.svc.asmodee.net/production-rprod/storage/games/concept/new-box/rules2026/con-us01-rules-mkt-1767695504Rco5p.pdf):
  the official rules of the game.

## Card format

Each card follows the base game's layout: **9 numbered prompts in three bands of 3**.

| Prompts | Band color | Difficulty |
|---|---|---|
| 1–3 | Blue | Easy |
| 4–6 | Red | Difficult |
| 7–9 | Black | Most difficult |

- **Size:** 60.5 × 85.9 mm, portrait. That's MTG size (63.5 × 88.9 mm, 2.5 × 3.5 in)
  made 3 mm smaller each way, so slightly uneven hand-cut cards still slide into MTG sleeves.
- **Sheet:** 9 cards per US Letter page (3 × 3), with cut marks.
- **Fronts only.** Opaque-backed sleeves hide the back.
- Cards get a small set mark and card number so expansion cards can be told apart
  from base cards. The set mark is "NN" (*New Notions*), followed by the version
  (e.g. "NN v0.1").
- **Version:** the content version in `data/VERSION`. Bump it when the prompts on the
  cards change (prompts added, removed, reworded, or moved between cards or bands),
  not for layout or other cosmetic tweaks. 0.x versions are playtest decks; the
  first release will be 1.0.
- **No official art.** Do not use Concept artwork, logos, or trade dress. Use plain
  text and the three band colors only.

## Conventions

- **Language:** American English spelling and usage.
- **Capitalization:** capitalize the first letter of each prompt. Write the rest the
  way it is normally written (proper nouns and titles capitalized, common words
  lowercase). Examples: "Bee", "Fire station", "Break the ice", "The Lion King".
- **Prompt content:** follow the rules in [docs/prompt-guidelines.md](docs/prompt-guidelines.md).
- **Playtesting:** text playtests by chat follow
  [docs/playtesting.md](docs/playtesting.md). Logs go in `playtests/`.
- **LLM calls** (simulated playtests) go through llmemo, which caches them in
  `sim-playtests/cache/` and records spending in `llm-spend/`. Both are committed. See
  [docs/simulated-playtesting.md](docs/simulated-playtesting.md).
- **Prompt data and printing:** all prompts are stored in `data/prompts.csv`, and
  `tools/cards.py` checks them and builds the PDF. See
  [docs/data-and-printing.md](docs/data-and-printing.md).
- **Provenance:** for every prompt, record where it came from (original, or which
  dataset and license). We need this for attribution and licensing.
- **Private material** (such as a transcribed base-game prompt list for duplicate
  checks) goes in `private/`, which is gitignored. Never commit it.
  Generated PDFs go in `output/`, which is also gitignored.
- **Borrowed prompts:** keep prompts from third-party sources to a small share of
  the deck, and prefer original ones. Material from someone else stays under their
  terms, so every borrowed prompt makes it harder to license the deck commercially later.

## Development

**Setup:** the Python environment is managed with [uv](https://docs.astral.sh/uv/). The
dev container installs uv and runs `uv sync`. Elsewhere, install uv and run `uv sync`
from the repo root. This creates `.venv/` with the packages pinned in `uv.lock`. To
change dependencies, use `uv add` or `uv remove` (`--dev` for dev tools) and commit
`pyproject.toml` and `uv.lock` together.

| Command | What it does | Details |
|---|---|---|
| `uv run python tools/run_all.py` | Runs everything below except recording, and reports a summary | |
| `uv run mypy` | Type-checks `tools/` and `tests/` in strict mode | |
| `uv run pytest` | Runs the tests. LLM calls replay from the cache | [simulated-playtesting.md](docs/simulated-playtesting.md) |
| `uv run python tools/simplay.py run <spec>` | Plays a simulated-playtest spec from `sim-playtests/specs/`, replaying from the cache | [simulated-playtesting.md](docs/simulated-playtesting.md#storing-results) |
| `uv run python tools/simplay.py all` | Replays every recorded simulated run and rewrites its results | [simulated-playtesting.md](docs/simulated-playtesting.md#storing-results) |
| `LLMEMO_MODE=record uv run python tools/simplay.py play play` | Interactive game: you guess against the clue-giver model on an unplayed draft prompt; the game is logged in `playtests/` (live calls) | [playtesting.md](docs/playtesting.md#playing-against-the-clue-giver-model) |
| `uv run python tools/playtest_logs.py check` | Checks that the playtest logs in `playtests/` follow the format simulated playtests read | [playtesting.md](docs/playtesting.md#recording-results) |
| `uv run python tools/ineg_logs.py` | Converts the IneG/concept rounds in `private/` into playtest logs in `private/ineg-concept/logs/` (needs the dataset) | [prompt-pipeline.md](docs/prompt-pipeline.md#converted-logs) |
| `uv run python tools/player_aid.py` | Downloads the player aid; writes coded PDF and icon images to `output/player-aid/` | [data-and-printing.md](docs/data-and-printing.md#player-aid-with-icon-codes) |
| `uv run python tools/illustrate_logs.py` | Writes copies of the playtest logs and simulated runs with icon pictures to `output/illustrated/` (needs the player aid) | [playtesting.md](docs/playtesting.md#recording-results) |
| `uv run python tools/scoresheet.py <cards>` | Writes a printable score sheet for a tabletop round to `output/` (prompts by card and number only) | [playtesting.md](docs/playtesting.md#tabletop-sessions) |
| `uv run python tools/rubric.py preview <prompt>` | Prints the rubric request for a prompt (no call) | [prompt-pipeline.md](docs/prompt-pipeline.md#1-analyze) |
| `uv run python tools/rubric.py score <set> --phase screen\|rank [--samples N]` | Scores a set of prompts with the clueability rubric, replaying from the cache | [prompt-pipeline.md](docs/prompt-pipeline.md#1-analyze) |
| `uv run python tools/rubric.py all` | Rewrites the outcome tables and replays every rubric run | [prompt-pipeline.md](docs/prompt-pipeline.md#5-evaluate-and-revise) |
| `uv run python tools/rubric.py compare <rev> <rev> ... [--samples N]` | Compares rubric versions on the same prompts, tabletop and IneG apart, with bootstrap intervals; writes a report to `rubric/compare/` | [prompt-pipeline.md](docs/prompt-pipeline.md#comparing-rubric-versions) |
| `uv run python tools/rubric.py eval <set>` | Checks a set's rubric scores against play; writes a report to `rubric/evals/` (index: [rubric/evals/README.md](rubric/evals/README.md)) | [prompt-pipeline.md](docs/prompt-pipeline.md#5-evaluate-and-revise) |
| `uv run llmemo limits` | How much of the Claude Pro 5-hour and weekly windows $1 of API-equivalent calls uses, and how much is left now, from the ledger | [simulated-playtesting.md](docs/simulated-playtesting.md#backends) |
| `uv run python tools/cards.py check` | Validates `data/prompts.csv` | [data-and-printing.md](docs/data-and-printing.md#commands) |
| `uv run python tools/cards.py g5` | Lists base-game duplicates and near matches (G5) by name in `private/base-game/g5-report.md` (needs the private list) | [data-and-printing.md](docs/data-and-printing.md#base-game-duplicates-g5) |
| `uv run python tools/overlap.py --cards <round> --against <earlier>` | Lists pairs in a round's cards that may overlap each other or earlier rounds' prompts (shared word or route) | [data-and-printing.md](docs/data-and-printing.md#overlapping-prompts-dataoverlap-reviewedcsv) |
| `uv run python tools/cards.py pdf` | Builds `output/cards.pdf` | [data-and-printing.md](docs/data-and-printing.md#commands) |

**Recording LLM calls:** code always asks llmemo for replay, so a cache miss fails
instead of calling a model. To record, set the mode on that one command, e.g.
`LLMEMO_MODE=record uv run pytest -m llm`, then commit `sim-playtests/cache/` and
`llm-spend/`. Never export `LLMEMO_MODE` in a shell profile. `run_all.py` always
replays, even if it is set.

## Licenses

- **Code** (scripts in `tools/` and so on): MIT. See [LICENSE](LICENSE).
- **Card content** (prompts, card layouts, generated PDFs):
  [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
  See [LICENSE-CONTENT.md](LICENSE-CONTENT.md). Third-party prompts keep their
  original licenses, which are recorded per prompt and credited.
- The project owner may also license their own content under other terms, including
  commercially. The CC license is non-exclusive.

## Contributing

By contributing prompts or other content, you agree that it is released under the
licenses above, and that the project owner may also license your contributions under
other terms, including commercially.

## Decisions

Newest at the bottom. Include the date and a one-line reason.

| Date | Decision | Why |
|---|---|---|
| 2026-11-16 | English-language (American English) expansion | Our players' language |
| 2026-11-16 | MTG-size cards (2.5 × 3.5 in), 9 per US Letter page, fronts only | Prints on ordinary paper and fits standard MTG sleeves |
| 2026-11-16 | Same 3×3 layout as the base game (3 Blue, 3 Red, 3 Black) | Mixes into the base deck with no rule changes |
| 2026-11-16 | Deck will be shared publicly for free | Others have the same problem with the base deck |
| 2026-11-16 | Only original or openly licensed prompts. Never copy base-game prompts or other commercial games' cards | Required to share publicly |
| 2026-11-16 | No official Concept artwork or logos | Avoid trademark and copyright issues |
| 2026-11-16 | Prompts come from a mix: AI-drafted candidates plus filtered open datasets, reviewed by humans and playtested | Combines speed with judgment about what players actually know |
| 2026-11-16 | Target 100 cards (900 prompts). Playtest about 25 cards first | Matches the base game's size |
| 2026-11-16 | Include some recent pop culture in the main deck, but only items likely to stay recognizable for years. No separate swappable module | Keeps the deck fresh without dating fast |
| 2026-11-16 | Card content license: CC BY-NC-SA 4.0. Code stays MIT. Contributors agree to let the owner relicense | Prevents others from selling the deck, keeps the owner able to license it commercially, and allows NC-SA sources such as Monikers |
| 2026-11-16 | Keep borrowed third-party prompts to a minimum and prefer original ones | Third-party prompts can't be relicensed without their creators' permission |
| 2026-11-16 | Prompts are stored in one CSV (`data/prompts.csv`), one row per prompt, with a blank card number for the unassigned pool | Simple to edit by hand or in a spreadsheet, and git diffs stay readable |
| 2026-11-16 | Python + reportlab generate the PDF. No gaps between cards; cut marks in the margins, with an optional outline | 3×3 MTG cards only fit on Letter paper with no gaps |
| 2026-11-16 | Print a small, faint "+" at every card corner, in addition to the margin marks | Margin marks are lost after the first round of cuts. Full cut lines showed on the finished cards |
| 2026-11-16 | Board icons are referred to by grid codes (A1–H14) from the player aid, and colors by name. `tools/player_aid.py` makes a local annotated copy of the player aid and icon images. Neither is committed | Naming an icon by one of its labels would tell the guesser which meaning is intended. The artwork is copyrighted |
| 2026-11-16 | Text playtests in chat, in both directions, using code-based clue notation, with a log per session in `playtests/` | Lets us test prompts without the physical game. The logs keep the clue sequences |
| 2026-11-16 | Prompts whose parts each map directly to an obvious icon go in Blue. Hard-to-show ideas are welcome in Red and Black | Card 1 playtest: Food truck went in one step. Selfie and Break the ice were hard but fun |
| 2026-11-16 | Use multi-word phrases only when they're set phrases said word for word; otherwise trim to the core ("Snooze button", not "Hit the snooze button") | Card 1 playtest: the guesser had the idea quickly but got stuck on the exact words |
| 2026-11-16 | In playtest notation, a cube line with no color uses the color of the last pawn or colored cube | Clue-giver's request: less typing during play |
| 2026-11-16 | Name: *New Notions: an unofficial fan expansion for Concept*. Set mark "NN" | "Notion" is a synonym for concept and "new" says more prompts. "Concept" stays out of the name itself so it isn't mistaken for an official product |
| 2026-11-16 | Bands are set by how far a prompt's hardest part is from the icons (direct / built / far), plus a first-guess test. See [docs/prompt-guidelines.md](docs/prompt-guidelines.md) | Explained every playtest result better than the earlier band descriptions. Literal idioms and signature-feature titles went in one step |
| 2026-11-16 | Red and Black prompts must record a clue route for their hardest part and their likely neighbors, in `notes` | *Selfie* failed for lack of a route. Near-miss neighbors made the best moments |
| 2026-11-16 | The first 18 cards are assembled from one pool: all existing prompts (approved included) plus new drafts. Choose by band standard, then by fun | Approved prompts earn their place by comparison, not by having been first |
| 2026-11-16 | Black leans toward idioms (about half); real people are allowed but rare | Idioms are the most reliable kind of hard; real people are hard to clue and can date |
| 2026-11-16 | Idioms and compounds with one easily built noun and otherwise direct words (*Black sheep*, *Third wheel*, *Top dog*) are Red. Black idioms need a built part plus a verb or meaning the icons don't hand over (*Break the ice*, *Hit the hay*) | Re-banding the pool: the first-guess test put these in Red, and "when in doubt, choose the easier band" |
| 2026-11-16 | Each of the first 18 cards has one pop-culture prompt in Red and at most one in Black. Black on each card is two idioms plus one other, or one idiom, one compound concept, and one title or person | Meets the per-card pop-culture limits and the half-idiom Black target |
| 2026-11-16 | Cards 1–18 approved as assembled, including the re-banding behind them | Owner reviewed the selection |
| 2026-11-16 | Cards are 3 mm narrower and 3 mm shorter than MTG (60.5 × 85.9 mm) | Second test print: 61.5 × 88.9 mm was still too big for the sleeves |
| 2026-11-16 | Track a content version in `data/VERSION` (now 0.1; release will be 1.0) and print it after the set mark. Bump it only when the prompts on the cards change | Tells printed decks apart by content; cosmetic changes don't make a new deck |
| 2026-11-17 | No prompt may be something drawn as its own element inside an icon (e.g. the octopus in A4, the lightbulb in A8). Compounds built from one are fine (*Lighthouse*). Routes must not depend on cubes placed on picture details | Tabletop playtest: some groups place cubes on picture details, which makes such prompts trivial |
| 2026-11-17 | Bands assigned by reading a prompt are provisional until playtested | First tabletop playtest: many prompts were harder than expected, and some were skipped or failed |
| 2026-11-17 | Playtest notation has one standard form for committed logs: one line per marker, one-letter groups (`?g`, `!r`/`y`/`b`/`k`), the group letter on a cube line only when it changes, `[...]` for comments. Chat shorthand is allowed but converted in logs. Group colors carry no meaning, and markers may be placed in any order | Clue-givers used several shortcuts at the table. One form keeps logs consistent and doesn't imply a pawn-then-cubes order |
| 2026-11-17 | Test 9 allows a broader category that includes a pictured element when players read the picture as its own meaning (*Emoji* vs. C6's smiley face). Reconsider if playtesters name it from a cube on the picture | Owner's call after the card 6 playtest: C6 reads as "happy", not as emojis in general |
| 2026-11-17 | Cards can be left unbalanced between rounds of card assembly. `check` keeps treating a band without exactly 3 prompts as an error, so no PDF can be built until the cards are rebalanced | Avoids temporary filler that the next round would redo, and keeps half-finished cards from being printed |
| 2026-11-19 | The elements drawn in every icon are listed in [docs/pictured-elements.md](docs/pictured-elements.md), and `tools/player_aid.py` makes an illustrated local copy. 38 pictured prompts are rejected, 8 of them taken off cards | Owner reviewed the labels; test 9 needs a list to check prompts against |
| 2026-11-19 | Test 9 counts small details and parts of a drawing (*Window*), other forms of a pictured thing (*Full moon*), and look-alikes (*Abraham Lincoln*, *Coca-Cola*) as pictured. Things a pictured element only symbolizes stay (*Halloween* vs. B10's jack-o'-lantern) | Owner: a cube can sit right on a small detail and give the prompt away, but a symbol isn't a picture of the thing itself |
| 2026-11-19 | Simulated playtests run first on the owner's Claude subscription through the headless CLI (`claude -p`). OpenRouter (guessers that aren't Claude, more volume) comes later, only if calibration shows it's needed | No extra cost; a blind, tool-less test call worked. Claude-only calibration will show whether other models are needed |
| 2026-11-19 | Simulation results are committed as a cache of LLM calls (raw replies keyed by a hash of every input). Logs and summaries are generated from the cache | A permanent record to study without rerunning; after a fix or tweak, calls whose inputs didn't change replay for free |
| 2026-11-19 | The cache comes from a reusable package the owner will find or build. Harness work waits for it | The owner uses this caching approach across projects |
| 2026-11-22 | LLM calls use [llmemo](https://github.com/ForrestTrepte/llmemo) v0.1.0, pinned by git tag in `pyproject.toml`. Cache in `sim-playtests/cache/`, spending ledger in `llm-spend/`, both committed | The owner's package meets the cache requirements; the ledger keeps a record of spending, subscription calls included |
| 2026-11-22 | uv manages the Python environment: `pyproject.toml` lists the dependencies, `uv.lock` pins them, and commands run with `uv run` | Owner's choice; matches llmemo, and the lock file pins every package, including llmemo's commit |
| 2026-11-22 | General caching, backend, spending, and cache-maintenance features go into llmemo, not this repo | Keeps this repo about the game and makes the features reusable in the owner's other projects |
| 2026-11-22 | Python code is type-checked with mypy in strict mode and tested with pytest (dev dependencies) | Owner's preference; the code was already fully annotated |
| 2026-11-22 | LLM code and tests set `mode="replay"`; recording happens only with `LLMEMO_MODE=record` on a single command. Tests that use the cache are marked `llm`. The smoke check is a pytest test, not a script | Plain test runs are free and fail loudly on a cache miss; one definition of each request |
| 2026-11-22 | The README's Development section lists every command; topic docs keep the details and options | One place to start, without duplicating each script's options |
| 2026-11-22 | `tools/run_all.py` runs mypy, pytest, the simulated runs, the player aid, the prompt check, and the PDF, always in replay mode | One command to check and rebuild everything, with no spending |
| 2026-11-22 | Simulated runs are defined by spec files (`sim-playtests/specs/`); results go to `sim-playtests/runs/`. Both roles get the icon and picture tables cut from the docs, never the docs' intros or worklists | Recorded runs stay reproducible; the worklists name prompts |
| 2026-11-22 | In simulated games, a separate judge (fixed model: Sonnet, low effort) decides whether a guess is correct, seeing only the answer and the guesses. The clue-giver only answers Yes or No | Scoring must not change when clue-giver models are compared, and a clue-giver may judge its own success too generously |
| 2026-11-22 | Human clue sequences for human-clues runs are transcribed in `sim-playtests/human-games.toml`, with a new step at each pawn unless the log gives a step count | The logs don't record where each guess turn began |
| 2026-11-22 | Upgrade to llmemo v0.2.0. `simplay.py` stops a run at the Claude usage limit and prints when it resets | v0.2.0 adds the usage-limit error this project asked for; rerunning after the reset replays everything already recorded |
| 2026-11-22 | Simulated runs have two modes, named for who gives the clues: `model-clues` and `human-clues` | "Replay" already means replaying from the cache, and the names match the human playtest logs (`claude-clues`, `human-clues`) |
| 2026-11-22 | `human-clues` runs read the playtest logs directly; `human-games.toml` is gone. Text logs mark pauses (where the guesser replied) with blank lines in clue blocks; tabletop logs never have pauses, and the script splits them at each change of group. `tools/playtest_logs.py check` validates the log format | One source of truth. At the table, clues and guesses overlap, so there are no pauses to record |
| 2026-11-22 | Illustrated copies of the playtest logs and simulated runs are generated into `output/illustrated/` (not committed): each clue block becomes icon pictures, each followed by its pawn or cubes in the group's color, plus the board after each step when it differs | Reading grid codes is slow. The icons are copyrighted, so only the text logs are committed |
| 2026-11-23 | `simplay.py play`: the owner guesses in the terminal against the clue-giver model, on random unassigned drafts not in any log. Games are logged as `### Pool:` entries in that day's `claude-clues` log, with real pauses | Calibration needs more human guessing; each game also tests the model's clues on a person and can be replayed to model guessers |
| 2026-11-23 | Specs choose the board reference format: `tables` (default; the docs' tables as they are) or `list` (one line per icon, meanings and picture together, no backgrounds). `play` now uses Opus at high effort with `list`; play logs record the clue-giver's model and effort | Sonnet at medium effort picked codes that didn't match its own plans, likely from reading two icons per table row. A setting keeps recorded runs replaying |
| 2026-11-23 | Guessers can run on OpenRouter (`backend = "openrouter"` in a spec's `[guesser]`); the judge and clue-giver stay on Claude. First test: five cheap non-Claude models on the 44 human-guessed games (`calibrate-or-*`) | Claude guessers read model clues that people couldn't; other model families may read the icons more like people |
| 2026-11-23 | Guesser replies have one field, `guesses`; an empty list is a pass (the `pass` field is gone, for every guesser). OpenRouter reasoning models can run with `effort = "none"`. All guesser runs were re-recorded | Gemma got stuck writing blank space between the two fields and ran out of tokens reasoning. No model guesser had ever passed |
| 2026-11-24 | OpenRouter calls have a hard 60 s limit on the whole call and run in daemon threads; a call with no reply counts as a failed attempt and is saved (`failures="replay"`), so replays repeat it | Some providers trickled replies for 10+ minutes, blocking games and the end of the run |
| 2026-11-24 | Simulated guessers aren't used to re-rank prompts; human play is the evidence | Neither Haiku nor five OpenRouter models separated the games people solved from those they failed by more than 15 points |
| 2026-11-25 | Prompts are chosen by a loop: score with a clueability rubric (cheap screen, then a fuller ranking), playtest 3 cards (27 prompts) the group hasn't seen with the owner's group, check the rubric against the results, revise. About 1/3 of each round are prompts chosen to learn from. See [docs/prompt-pipeline.md](docs/prompt-pipeline.md) | Simulation doesn't predict people; a rubric's separate measures can be tested against playtests, and the group plays about 27 prompts per two sessions |
| 2026-11-25 | Tabletop logs record who clued and guessed, plus result, time, difficulty, and interest, from a printed score sheet (`tools/scoresheet.py`) and photos of the final board. Skips are allowed and recorded with a reason | Structured ratings make each round comparable with the rubric; a skip is the clearest sign of no foothold |
| 2026-11-25 | New candidate generation (LLM brainstorming, open lists) waits in the backlog | About 630 unplayed drafts are enough for many rounds |
| 2026-11-25 | Difficulty is one five-level scale everywhere: too easy, easy, medium, hard, too hard. Rubric predictions and the group's ratings both use it; easy / medium / hard go in Blue / Red / Black slots. Time is logged in whole minutes | Predictions and ratings compare directly; "medium" is the word players reach for (the owner wrote it while rating), and minutes are more exact than ranges |
| 2026-11-25 | Clueability rubric v3 approved: gates G1–G6 (replacing the numbered tests), difficulty measures D1–D4 scored along the best route (parts direct / built / far / none) and summed into points, quality measures Q1–Q4. Hand-set weights until data allow fitting | One place for each rule; separate measures can each be checked against playtests, and ~45 played prompts are too few to fit weights |
| 2026-11-25 | The IneG/concept dataset is used only to study and calibrate the clueability rubric: kept in `private/`, never committed, never a prompt source or duplicate check, never used to score our prompts directly. Only the rubric and findings in our own words are committed, with no base-game prompts. Rules in [docs/prompt-pipeline.md](docs/prompt-pipeline.md#the-inegconcept-dataset) | Its terms allow research and non-commercial use only; general lessons aren't licensed, so the deck stays clear for possible commercial licensing |
| 2026-11-25 | IneG llmemo calls use their own cache in `private/ineg-concept/cache/`. `private/` is its own git repo, backed up to the owner's private GitHub repo and cloned back after a container rebuild. Redacting entries for the public cache was rejected | The cache must survive rebuilds to replay; redacted entries would still reveal base-game items through replies and guessable hashes, and would lose the rubric's reasoning |
| 2026-11-27 | The base-game list for duplicate checks was transcribed from photos of the owner's deck into `private/base-game/prompts.csv`. The photos stay out of git, even in the private repo | No public list exists, and IneG/concept is reserved for the rubric. Once checked, the CSV is all that's needed |
| 2026-11-28 | Playtest logs may have guess lines (`> Wasp, Bee (Correct)`) in clue blocks: the guesses made at that point, which also end a step. Our own playtests rarely use them and keep listing notable guesses | IneG games record every guess per step; one format keeps them readable by the same tools |
| 2026-11-28 | IneG rounds are converted into our log format (`tools/ineg_logs.py`, BGA icon IDs mapped by the committed `data/bga-icon-ids.csv`), kept in `private/ineg-concept/logs/`. Rounds with unmapped clues are skipped; undocumented BGA moves become cubes marked `[BGA move]` | Calibration reads IneG and our games through one parser, and the logs can be illustrated |
| 2026-11-28 | G5 (base-game duplicate) is checked by code, never a model: a normalized-key match (case, accents, punctuation, leading article, plurals) is rejected; near matches are flagged for a person to decide. See [G5 in detail](docs/prompt-guidelines.md#gates) | An exact case-insensitive match misses plurals and articles; the base-game list must never enter an LLM request, since our requests go to the committed cache |
| 2026-11-28 | Rubric scoring: the rank phase uses Opus at high effort with 3 samples; the screen uses Sonnet at low effort (Haiku tried on the played set). An estimate is shown and approved before each recording step | Opus at high effort read the `list` board reference reliably in `play`; estimates keep spending visible |
| 2026-11-28 | Rubric runs record the git revision of `prompt-guidelines.md` they used, and replays rebuild requests from it. Recording refuses uncommitted changes to that doc | Old runs keep replaying after the rubric changes, so a round can be re-scored with the version used to select it |
| 2026-11-28 | In rubric evaluation, model-clued games are reported apart from tabletop games, weigh less, and are dropped if they add nothing. Played prompts named in the rubric text are found automatically from the text each run sent and reported only as a sanity check. See [prompt-pipeline.md](docs/prompt-pipeline.md#5-evaluate-and-revise) | A failure on model clues may be the clues' fault; 21 of 52 played prompts are rubric examples, some with their results |
| 2026-11-28 | Rubric requests also include the game rules (`tools/sim_prompts/rules.md`). All three docs they're built from (rubric, board icons, pictured elements) are pinned to one commit, and run files are named `<set>-<phase>-<commit>` | The rubric assumes the reader knows the game. One pin keeps the board reference from changing under an old run; the commit is the rubric version without a number to keep up by hand |
| 2026-11-28 | The rank reply adds "one icon gives it away" (for the *too easy* level) and the first guess; G1 at 3 of 5 passes only for a hard level | Code can't compute *too easy* otherwise; the first guess makes the first-guess test checkable; the G1 rule names Blue and Red as needing 4 |
| 2026-11-28 | Evaluation orders our results as solved in 1 step < solved < failed < skipped, and IneG effort as ratios to each game's median. `ineg-sample` is 33/33/34 per band from targets played at least twice, in a fixed hash order. The pilot set is 5 played prompts the rubric doesn't name (Lego, Drone, Hospital, Sloth, Rat race) | Routine choices: one ordinal outcome for rank correlations; per-game ratios offset table size; repeat plays average out noise; the pilot should test unprimed scoring |
| 2026-11-30 | Upgrade to llmemo v0.3.0: the cache was converted to entry format 2 (old entries keep their IDs, so runs and ledger rows still match), new entries get random IDs, logs show only calls that reach a backend (`log_calls="misses"`), and recording runs of `simplay.py` and `rubric.py` write usage readings to the ledger at their start and end | Random IDs keep the committed ledger from confirming guesses about private (IneG) requests; the readings measure runs against the Pro limits without manual `/usage` checks |
| 2026-11-30 | Round 1 (cards 19–21, content v0.2) was chosen by reading, without rubric scores, as a dry run of the playtest loop: approved prompts that no logged game has used, not named in the rubric text, off cards 5–6, with no pictured part. They cover the IneG findings: weak-foothold concepts, literal idioms whose exact words must be found, famous people and landmarks, titles, and built-part objects. Printed from a copy of the CSV holding only those cards, since the other cards are unbalanced | Game night came before the pool could be scored; tabletop results on prompts the rubric doesn't name are the evidence calibration lacks |
| 2026-11-30 | Card size 60.5 × 85.9 mm confirmed: the round 1 cards, hand-cut, fit standard MTG sleeves | First print at that size, checked at game night |
| 2026-12-02 | Upgrade to llmemo v0.4.0. Estimates of Pro usage come from `uv run llmemo limits`, which computes % per $1 from the ledger's readings and calls (5-hour window 3.37%, week 0.35% on 2026-12-02) | Replaces hand-computed rates; the figures stay current as runs are recorded |
| 2026-12-03 | Tabletop times are logged as timed, in minutes and seconds (`Time: 1:25`); whole minutes (`Time: 3 min`) only for estimates. The score sheet's column is "Time (m:ss)". Replaces whole minutes only (2026-11-25) | The group timed round 1 to the second; rounding lost most of the spread, since 11 of 15 games took under a minute |
| 2026-12-03 | Round 1 verdicts: Ice cream and Robot are too easy (to the pool), Tent moves to Red, and Time flies is dropped to keep When pigs fly. The card moves are applied after the round's last session | Owner's call from the 2026-11-30 ratings and the players' note; moving prompts now would renumber the unplayed ones in the CSV |
| 2026-12-04 | Overlapping prompts: within a round, no two share a key word or clue alike; across the deck, no two clue alike or feel like the same joke (a shared ordinary word is fine). `tools/overlap.py` flags candidates for a round's cards against each other (words, compounds, routes sharing at least 3 icons) and against earlier rounds' cards (exact words, very strong routes only). The selecting session swaps out flagged candidates; `data/overlap-reviewed.csv` records only pairs kept on purpose (`ok`) or conflicts confirmed in play, and `check` fails on a conflict with both prompts on cards | Time flies and When pigs fly were on different cards, so the same-card rule missed them. Checking all 154 prompts on cards flagged 72 pairs, mostly among prompts that may never make the deck, and a deck of 900 would flag thousands; per round it's a few, and swapping from the large pool needs no decision |
| 2026-12-08 | Round 1, second session verdicts: Batman to Blue; Neil Armstrong and The Matrix to Red; Going viral off its card (too hard); Pet peeve removed (rejected); Albert Einstein stays in Red despite a hard rating; Spill the beans left open. Moves applied with the 2026-12-03 ones as content v0.3 | Owner's call from the 2026-12-07 ratings. Pet peeve was skipped by a player and "peeve" is very hard to narrow in on; Spill the beans was skipped on a whim; Einstein scores medium by the rubric |
| 2026-12-09 | The rubric is revised one change at a time, each tested before the next. First change: the examples. Three variants are scored on the same prompts: (a) the current examples (`eddb617`), (b) reserved examples written for the purpose, never put on cards, and (c) no examples. Tabletop and IneG results are reported separately, with paired-bootstrap 95% intervals, by a `rubric.py compare` command | The owner wants to see each change's effect. Base-game examples would prime the IneG calibration targets and reopen three decisions. Rejected prompts make thin examples. One shared prompt set keeps the variants directly comparable |
| 2026-12-10 | Rubric examples: keep variant (c), no examples (`35a52d0`), as the live rubric. Later rubric changes are measured against it at 3 samples | Full-scale comparison: (c) within 0.05 of (b) on IneG (+0.02 / +0.01) and no worse on tabletop, the approved pass mark; one sample had pointed the other way |
| 2026-12-11 | Rubric variant (d), play lessons as rules without names (`1c55f6a`), is not kept: (c) stays live | Points' ρ on IneG fell to +0.15 / +0.22 (guesses / steps) against (c)'s +0.21 / +0.26 and (a)'s +0.28 / +0.34; the approved pass mark needed within 0.05 of (a) or 0.05 ahead of (c) |
| 2026-12-11 | Prompts that fail G5 are removed from `data/prompts.csv`: deleted, or kept as `rejected` when logs, specs, or rubric runs use them. The 50 on cards come off, leaving the cards short until the next assembly round | Owner's call. Deleting keeps the current files free of a list of base-game prompts; the used ones are already named in committed logs, and keeping them keeps replays and outcomes working |
| 2026-12-11 | The examples change ends with (c), no examples, as the live rubric; the next rubric changes are the formula and level thresholds (tested first on stored replies, free) and the verbs lesson | Owner's call after (d) failed: the only untried source of examples, model-clued games, is weak evidence |

## Next steps

1. **Check the rubric against played prompts.** `tools/rubric.py` (scoring, replay,
   `eval`) and the outcome tables ([rubric/outcomes.md](rubric/outcomes.md), and the
   private IneG effort table) are built and tested, with no calls recorded yet. How
   requests, sets, and scores work is in
   [prompt-pipeline.md](docs/prompt-pipeline.md#1-analyze); which games count, in
   [Evaluate and revise](docs/prompt-pipeline.md#5-evaluate-and-revise); the IneG method,
   in [How to calibrate on IneG](docs/prompt-pipeline.md#how-to-calibrate-on-ineg).
   Remaining order, with an estimate shown and the owner's approval before each
   recording step:
   - **(c) Pilot: done 2026-11-30** (`rubric/runs/pilot-*`, `rubric/evals/pilot-*`).
     20 calls, $1.00 API-equivalent: screen $0.19 (5 calls), rank $0.81 (15). All
     replies parsed on the first try. The first 3 calls of each phase run in parallel
     and each pays to write the prompt cache (screen $0.056, rank $0.13); later calls
     read it (screen $0.009, rank $0.034).
     **Usage:** the 5-hour window went 11% → 14% across both runs, so about **3% of
     the 5-hour window per $1** (readings are whole points: roughly 2–4%). The weekly
     window stayed at 27%, so under about 1% of the week per $1.
     **First look** (5 prompts, no conclusions): the rank phase rated Lego and Drone
     easy, but the group rated both medium at the table; the screen rated them medium.
     Sloth and Rat race (both failed with model clues) came out medium. The model's own
     level matched the computed one in 14 of 15 samples. `first_guess` was sometimes a
     sentence, so its instruction was tightened and checked by code, and the rank pilot
     re-recorded. A first version with "It may be the answer itself" and the example
     "Turtle" gave Rat race as its own first guess in all 3 samples, so both were
     removed and the rank pilot re-recorded again ($0.79): first guesses for Rat race
     are now Horse race, Horse race, Rat race, and for Sloth Sloth, Sloth, Turtle (one
     Sloth sample now easy). Each run moved the 5-hour window by 2 points, which fits
     about 3% per $1.
   - **(d) Played set: done 2026-11-30** (`rubric/runs/played-*`,
     [rubric/evals/played-eddb617.md](rubric/evals/played-eddb617.md)). 190 new calls,
     $5.56 (screen $0.41, rank $5.15); 2 retries, no failures. **Usage, better than the
     pilot's:** the 5-hour window went 24% → 44%, about **3.6% per $1**; the weekly
     window 29% → 31%, about **0.4% per $1**. Findings:
     - **Too few honest tabletop prompts.** 12 of the 16 tabletop games are named in the
       rubric, leaving 4 (Drone, Lego, Statue of Liberty, Elvis Presley). Nothing can be
       concluded from them, except that the rank phase rated Statue of Liberty (failed)
       easy and Elvis Presley (failed) medium.
     - **Model-clued games (27 not named): little signal.** Rank level ρ +0.12, AUC
       0.52; screen level ρ +0.20, AUC 0.61. These failures may be the clues' fault.
     - **Named prompts: strong signal** (rank points AUC 0.88), as expected: the model
       read the examples. They're not evidence.
     - **The model's own level** differs from the computed one for 13 of 52 prompts
       (rank) and did slightly better on model-clued games (ρ +0.29, AUC 0.64). Keep it.
     - So the played set can't calibrate the rubric; IneG (step e) is the real test, and
       later rounds of tabletop play will add honest prompts.
   - **(e) Done 2026-11-30:** `ineg-trial` (20 targets, $2.31), then the full
     `ineg-sample` (100 targets; 325 new calls, $9.65; the 5-hour window went 56% →
     90%, about 3.5% per $1, and the week 33% → 37%). Findings are in
     [IneG calibrations](docs/prompt-pipeline.md#ineg-calibrations): the rank phase
     predicts effort modestly (points ρ +0.28 with guesses, +0.34 with steps) and better
     than the designers' band; the screen predicts nothing; foothold (D1) is the
     strongest measure and built parts help, while far parts, exact wording, neighbors,
     and recognition add little. A simpler score, (3 − D1) + built, did better on the
     same data (+0.34 / +0.43), but was chosen after seeing it.
     **Next decision (owner):** check a revised formula on targets not used to choose it
     before changing the rubric. Weights are computed by code, so any formula can be
     tested on stored replies for free; only new targets cost calls. Options: score a
     second sample of about 100 targets with the same rubric (about $9.50, about 34% of
     a 5-hour window), or all remaining 433 (rank only, 3 samples: about $47, about 165%
     of a 5-hour window and 19% of the week, over several windows). Either way, drop the
     screen phase for IneG. Owner, 2026-12-01: finish the round 1 playtest (next step 2)
     before resuming this. Round 1 is played and scored (2026-12-09, step 2): on its 31
     honest tabletop prompts both formulas did about equally well, and the rubric's
     levels ran about one step easy. Owner, 2026-12-09: no second IneG sample for now;
     revise the rubric one change at a time instead (step 3), the formula after the
     examples.
   - **(f)** Revise the rubric (next step 3), record the findings under "IneG
     calibrations" in the pipeline doc, and only then score the pool.
2. **Round 1 playtest (cards 19–21, v0.2): played.** Logged in
   [playtests/2026-11-30-tabletop.md](playtests/2026-11-30-tabletop.md) (#1–#5 of each
   card, and Pet peeve skipped) and
   [playtests/2026-12-07-tabletop.md](playtests/2026-12-07-tabletop.md) (the other 11).
   Of 27 prompts, 24 were solved, Going viral was given up (too hard), and Pet peeve and
   Spill the beans were skipped. Round observations are at the end of the second log.
   - **Done 2026-12-08:** the owner's 2026-12-03 moves are applied (Ice cream, Robot,
     and Time flies off their cards to the pool; Tent to Red), and `data/VERSION` is
     0.3. Cards 19–21 are now unbalanced, like cards 1–18. `overlap.py --cards 19-21`
     flags nothing new.
   - **Done 2026-12-08, the 2026-12-07 verdicts** (see Decisions): Batman to Blue,
     Neil Armstrong and The Matrix to Red, Going viral off card 21 to the pool, Pet
     peeve off card 20 and rejected, Albert Einstein kept in Red. Spill the beans stays
     on card 19 with its verdict open. Still in v0.3, since nothing was printed between
     the two sets of moves.
   - **Done 2026-12-09: round 1 scored.** The `played` set is built from the logs, so
     rescoring it (`score played --phase rank --rev eddb617`) recorded only round 1's 27
     prompts: 82 calls, $3.22 (about $0.04 per call). Report:
     [rubric/evals/played-eddb617.md](rubric/evals/played-eddb617.md). Tabletop prompts
     the rubric doesn't name are now 31 (5 unsolved). Findings:
     - **The rank phase predicts tabletop play:** points ρ +0.74 with the outcome
       (AUC 0.81) and +0.58 with the group's difficulty rating; level +0.63 / +0.57.
       Foothold (D1, ρ −0.63) and built parts (+0.62) carry it, as on IneG. Quality
       measures (Q1–Q4) predict nothing, including interest.
     - **Levels run about one step too easy.** Of 18 prompts predicted easy, 10 were
       rated medium or hard and Statue of Liberty failed. Both skips were predicted
       hard or too hard.
     - **The revised formula, (3 − D1) + built, on these held-out prompts:** ρ +0.68
       with outcome (AUC 0.82), +0.65 with difficulty, against the current formula's
       +0.74 / +0.58. A tie at n = 31, so this doesn't settle step 1 (e).
     - Caveats: one group, 31 prompts, and the outcome mostly separates solved in one
       step from solved in more.
   - Still to do for later rounds: track who has seen what (`- Players:` lines in
     text-playtest logs, `simplay.py play` writing one, a per-player listing), and score
     the pool before selecting. From round 2 on, the selecting session runs `overlap.py`
     with `--against` the earlier rounds' cards (see
     [prompt-pipeline.md](docs/prompt-pipeline.md#2-select-a-round)). To print a round
     while other cards are unbalanced, run `cards.py pdf --cards <round>` on a copy of
     `data/prompts.csv` holding only that round's cards.
3. **Revise the rubric one change at a time** (decision 2026-12-09). Each change is a
   commit of `docs/prompt-guidelines.md`, scored and compared before the next. Variant
   commits must stay reachable (merge PRs with merge commits, not squash), since runs
   replay from them.
   - **First change, done 2026-12-11: the examples; (c), no examples, stays live.** The section of the rubric that's sent
     (from "Clueability rubric" through "Levels in practice") names about 30 of our
     own prompts, most of them on cards 1–18 (21 of them played), plus paraphrased
     hints ("self", "snooze", "check"). Plan:
     1. **Done 2026-12-09 (owner approved):** 24 reserved examples, 16 new and 8
        unplayed pool drafts, with status `example` in `data/prompts.csv`; each one's
        `notes` give its route and the rule it illustrates. The policy is in
        [Rubric examples](docs/prompt-guidelines.md#rubric-examples). None is played,
        on a card, or a base-game prompt (checked by code).
     2. **Done 2026-12-09:** variant (b) committed as `3ae4645` (its rubric version):
        every example replaced, reasoning instead of play results, no paraphrased
        hints, and ordinary words that are also prompts reworded ("key", "up").
        `cards.py check` now fails if the sent rubric names any CSV prompt other than
        examples and unplayed rejected ones (the current rubric (a) fails with 41
        errors), or if an example is on a card or played.
     3. **Done 2026-12-10 (owner approved):** variant (c) committed as `35a52d0` (its
        rubric version; the live rubric is now (c) until the comparison picks one). Every
        example column, named example, worked score, and the full example are gone;
        rules that only had an example now say it in general terms. Descriptions of
        kinds (G2's "memes, single-season hits") stay, since they define a criterion.
        The sent rubric is about 1,850 words against (b)'s 2,460.
     4. **Done 2026-12-10:** `rubric.py compare` (see
        [Comparing rubric versions](docs/prompt-pipeline.md#comparing-rubric-versions))
        and `score --samples N`. On sample 1 of (a): 31 tabletop prompts (points ρ
        +0.75 with the outcome, level bias −0.62) and 96 IneG targets.
        **Pass marks (owner approved 2026-12-10),** on points' ρ; IneG (step and guess
        ratios) is the main evidence, tabletop supports:
        - Keep (c) if it's within 0.05 of (b) on both IneG outcomes and not clearly worse
          on tabletop (its interval not entirely below 0).
        - Otherwise keep (b) if it's within 0.10 of (a) on both IneG outcomes.
        - Otherwise stop and look at why particular examples matter.
        - Run full scale (3 samples) before deciding if the decision rests on a
          difference smaller than 0.1. Level bias is reported but decides nothing here.
        (a) can't stay live: `cards.py check` fails on it.
     5. **Done 2026-12-10:** (b) and (c) recorded with 1 sample on `played` and
        `ineg-sample` (369 calls, $14.35: played $3.35 / $3.24, IneG $3.82 / $3.94).
        Compared on 31 tabletop prompts and 96 IneG targets that no version names, and
        c against b directly on 43 / 100 (only (b) and (c) need be unnamed). The 1-sample
        reports were removed once full scale superseded them; `compare ... --samples 1`
        rebuilds them from the cache for free.
        Points' ρ, a / b / c:
        - **IneG:** guess ratio +0.25 / +0.26 / +0.23, step ratio +0.30 / +0.31 /
          +0.27. (b) − (a) is +0.02 / +0.01. (c) − (b) is −0.03 / −0.04 on the 96, and
          −0.04 / −0.06 on the 100. No interval excludes 0.
        - **Tabletop:** outcome +0.75 / +0.66 / +0.55, rating +0.64 / +0.52 / +0.34.
          (b) − (a) on outcome is −0.09 [−0.22, −0.00], just below 0; (c) − (a) on
          rating is −0.30 [−0.57, −0.06]. (c) − (b) crosses 0 on every outcome.
        - Level bias is unchanged (about −0.6 tabletop, −0.3 IneG).
        - **Against the pass marks:** (c) is right at the 0.05 mark (inside it on the
          96, outside on step ratio on the 100); (b) passes its 0.10 mark easily. The
          choice between (b) and (c) rests on differences under 0.1, so the marks call
          for full scale before deciding.
     6. **Done 2026-12-10: full scale** (samples 2–3 of (b) and (c) on both sets:
        about 740 calls, $27.48, over two 5-hour windows, since a 30-minute codespace
        idle timeout stopped the first attempt). Report:
        [rubric/compare/eddb617-3ae4645-35a52d0-1c55f6a.md](rubric/compare/eddb617-3ae4645-35a52d0-1c55f6a.md) (all four versions)
        and [3ae4645-35a52d0.md](rubric/compare/3ae4645-35a52d0.md) (c against b).
        Points' ρ, a / b / c, IneG guesses +0.28 / +0.19 / +0.21, steps +0.34 / +0.24 /
        +0.26; tabletop outcome +0.74 / +0.67 / +0.68. (c) − (b) is +0.02 / +0.01, so
        **(c) is kept** by the pass marks and stays live. Details in
        [IneG calibrations](docs/prompt-pipeline.md#ineg-calibrations).
        (a) beat both on IneG by about 0.08 ((b) − (a) −0.10, interval just below 0;
        about 2–5% likely by chance once the model's sample noise is counted, and
        (c) − (a) about 6–14%). The lead was almost all in the Blue band (points vs.
        steps within Blue: a +0.41, b +0.05, c +0.08), and (a) scored more
        consistently (one prompt's samples: SD 0.32 points against 0.43–0.50).
     7. **Done 2026-12-11: variant (d)** (`1c55f6a`): (c) plus the play results (a)'s
        examples carried, written as general rules with no names (footholds and
        neighbors of easy-looking things, simple things that are built, short words
        that are far, guessers stopping at the meaning, fast famous titles). 3 samples,
        568 calls, $20.73. Reports: all four side by side,
        [rubric/compare/eddb617-3ae4645-35a52d0-1c55f6a.md](rubric/compare/eddb617-3ae4645-35a52d0-1c55f6a.md),
        and d against c directly, [35a52d0-1c55f6a.md](rubric/compare/35a52d0-1c55f6a.md).
        Reports name each version from
        [rubric/versions.csv](rubric/versions.csv) (letter, name, description).
        Points' ρ, a / c / d: IneG guesses +0.28 / +0.21 / +0.15, steps +0.34 / +0.26 /
        +0.22; tabletop outcome +0.74 / +0.68 / +0.48. Within Blue it recovered part of
        (a)'s lead (+0.19) but lost Black (+0.04). Level bias moved toward 0 (IneG −0.17
        against −0.40, tabletop −0.48 against −0.66): the rules made it score harder
        overall, not rank better. **Fails the pass mark** (within 0.05 of (a), or 0.05
        ahead of (c)), so **(c) stays live**; the doc was restored to `35a52d0`.
        What in (a) helps isn't its lessons as rules; what's left is named, played
        examples with their results, which can't be used without naming played prompts
        (losing them as tabletop evidence). **Owner, 2026-12-11: accept (c) for now and
        move on.** Examples from model-clued games (not tabletop evidence) stay an option,
        under "Rubric experiments" in Future tasks.
   - **Later changes,** one at a time in the same way:
     - **Next: formula and level thresholds,** first on stored replies, which is free:
       code turns the model's measures into points and levels, so alternatives can be
       computed on the 3-sample runs of (c). Candidates: (3 − D1) + built (step 1 (e);
       chosen after seeing IneG, so the 31 tabletop prompts are the fair test), and
       thresholds shifted for round 1's levels running about one step easy. If one
       holds up, rewriting "Scores" makes a new version (the model's own level reads
       it), recorded at 3 samples (about $21) to confirm.
     - **Verbs:** add the owner's lesson from round 1 (log of 2026-12-07), without
       naming played prompts: nouns can be built from parts, but verbs mostly can't,
       so a verb with no close icon is a far part, and a vague verb ("going") may have
       no route.
   - **Measuring a change:** on IneG the live version (c) has ρ +0.21 (guesses) and
     +0.26 (steps) at 3 samples ((a) had +0.28 / +0.34). A paired
     comparison on the 96-target sample can detect differences of about 0.08–0.1.
     Compare at 3 samples; one sample misled on the examples.
4. **G5 duplicate check: done 2026-12-11.** `cards.py check` checks every prompt that
   isn't rejected against `private/base-game/prompts.csv` (990 prompts; never commit it
   to this repo), and `cards.py g5` writes the names to `private/base-game/g5-report.md`
   and adds new near matches to `private/base-game/g5-reviewed.csv` for a verdict. See
   [Base-game duplicates (G5)](docs/data-and-printing.md#base-game-duplicates-g5).
   183 prompts failed (178 matches, 125 of them single words, plus 5 near matches the
   owner reviewed as duplicates; 3 near matches are fine). Per the owner, they're out
   of `data/prompts.csv`: 154 rows deleted, and 29 that logs, specs, or rubric runs use
   kept as `rejected`, so replays and the outcome table keep working. **50 came off
   cards** (40 from cards 1–18, 9 from round 1's cards 19–21, 1 more on card 17), so
   most cards are now short and must be refilled at the next assembly round. Still
   content v0.3: nothing has been printed since v0.3.
5. **Proposed (2026-12-01): check simulation against IneG.** Simulated guessers were
   set aside on 44 games with only solved / failed outcomes. IneG has 1,110 rounds with
   every human clue and guess, so the model can be compared step by step: steps to
   solve, and overlap between its guesses and people's at each step.
   - **(a) Model guesser on human clues** (`human-clues` mode on IneG rounds): does it
     read human clues like people? Start with the IneG sample's 283 rounds (Haiku
     guesser, Sonnet judge: about $6–7, about 25% of a 5-hour window; all 1,110 rounds
     about $25). Set the pass mark before running, e.g. ρ ≥ 0.3 between model and human
     steps per round.
   - **(b) Model clue-giver and guesser** (`model-clues` on IneG targets), compared
     with human effort per target: the version that could help screen our pool, which
     has no human clues. Only if (a) passes, and only if it adds to the rubric's
     ρ ≈ 0.3. Roughly $30–60 for 96 targets.
   - **Engineering first:** `simplay.py` needs the routing `rubric.py` has for IneG: the
     private cache, and specs and runs in `private/`, since specs name prompts; labels
     and tags must never name targets.
6. **Repeat the loop** (score, select 27, playtest, evaluate, revise) toward about 25
   playtest-tested cards, then 100. After a couple of rounds, publish an alpha on BGG
   for feedback and outside playtesters.

### Future tasks

- **Prompt generation pipeline** (more candidates, testers outside the group): see [docs/prompt-pipeline.md](docs/prompt-pipeline.md#backlog).
- **Rubric experiments** (owner, 2026-12-11), each measured like the examples change
  (step 3: `rubric.py compare`, 3 samples, pass marks set first), against (c), the live
  rubric, with (a)–(d) as reference points (see [rubric/versions.csv](rubric/versions.csv)):
  - **Other models, alone or combined, on rubrics (a)–(d).** So far every rank-phase
    run is Opus at high effort. Try Sonnet or Haiku (cheaper; the screen phase on
    Sonnet predicted nothing, but that was a shorter request), models on OpenRouter,
    and combinations, such as the mean of two models' points. Run versions are keyed
    by docs revision, so a model setting must become part of a run's name.
  - **A mainly examples-based rubric.** Replace most of the spelled-out measures with a
    varied set of examples with known results, and see whether the model infers the
    principles better. Hints so far: (a)'s named, played examples beat both reserved
    examples (b) and their lessons as rules (d), mostly by picking out which
    easy-looking prompts are hard (Blue band). Pick examples to cover different cases
    and levels of difficulty and interest. Sources and limits:
    - Played tabletop prompts: any named in the rubric drop out of tabletop evidence.
    - Model-clued games: not tabletop evidence, so free to use, but weaker results.
    - IneG: **not allowed** as examples for scoring our prompts. Base-game prompts
      can't go into requests stored in the committed cache, and IneG can't be used to
      score our prompts ([rules](docs/prompt-pipeline.md#the-inegconcept-dataset)). An
      IneG-examples rubric could only be studied in `private/`, on IneG targets.
  - **Embedding similarity to the board.** Measures from how close a prompt's
    embedding is to each icon's meanings and pictured elements: the best match
    (foothold), how many icons are close, how far the nearest icon is for each word.
    Calibrate on the 96 IneG targets and the tabletop prompts; it costs no model calls
    if the embedding model runs locally. Similarity to IneG items themselves is not
    allowed, only to the board.
- **Publish the printable PDF for others to download.** Plan: publish it as a GitHub
  Release asset (e.g. `v0.1-playtest`, `v1.0`), ideally built automatically by a
  GitHub Action when a version tag is pushed, rather than committing the PDF to the
  repo. A release gives each version a stable download link without adding a new
  binary to git history every time the PDF is rebuilt.
