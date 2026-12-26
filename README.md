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
| `uv run python tools/simplay.py all` | Replays every recorded simulated run and rewrites its results (private IneG runs too, when `private/` is there) | [simulated-playtesting.md](docs/simulated-playtesting.md#storing-results) |
| `uv run python tools/sim_ineg.py report <prefix> [--figure <svg>] [--linear-cost]` | Compares private simulated IneG runs whose spec IDs start with `<prefix>`: outcomes, cost, and ρ with people's effort; writes `private/ineg-concept/sim/reports/<prefix>.md` and a scatterplot of ρ against cost, which `--figure` also copies into the docs | [simulated-playtesting.md](docs/simulated-playtesting.md#checking-against-ineg-plan-2026-12-13) |
| `LLMEMO_MODE=record uv run python tools/simplay.py play play` | Interactive game: you guess against the clue-giver model on an unplayed draft prompt; the game is logged in `playtests/` (live calls) | [playtesting.md](docs/playtesting.md#playing-against-the-clue-giver-model) |
| `uv run python tools/playtest_logs.py check` | Checks that the playtest logs in `playtests/` follow the format simulated playtests read | [playtesting.md](docs/playtesting.md#recording-results) |
| `uv run python tools/ineg_logs.py` | Converts the IneG/concept rounds in `private/` into playtest logs in `private/ineg-concept/logs/` (needs the dataset) | [prompt-pipeline.md](docs/prompt-pipeline.md#converted-logs) |
| `uv run python tools/player_aid.py` | Downloads the player aid; writes coded PDF and icon images to `output/player-aid/` | [data-and-printing.md](docs/data-and-printing.md#player-aid-with-icon-codes) |
| `uv run python tools/illustrate_logs.py` | Writes copies of the playtest logs and simulated runs with icon pictures to `output/illustrated/` (needs the player aid) | [playtesting.md](docs/playtesting.md#recording-results) |
| `uv run python tools/scoresheet.py <cards>` | Writes a printable score sheet for a tabletop round to `output/` (prompts by card and number only) | [playtesting.md](docs/playtesting.md#tabletop-sessions) |
| `uv run python tools/scoresheet.py --round <N>` | Writes a PDF with one player sheet per clue-giver for a round in `data/rounds.csv` to `output/` (shows the prompts) | [playtesting.md](docs/playtesting.md#tabletop-sessions) |
| `uv run python tools/rubric.py preview <prompt>` | Prints the rubric request for a prompt (no call) | [prompt-pipeline.md](docs/prompt-pipeline.md#1-analyze) |
| `uv run python tools/rubric.py score <set> --phase screen\|rank [--samples N]` | Scores a set of prompts with the clueability rubric, replaying from the cache | [prompt-pipeline.md](docs/prompt-pipeline.md#1-analyze) |
| `uv run python tools/rubric.py all` | Rewrites the outcome tables and replays every rubric run | [prompt-pipeline.md](docs/prompt-pipeline.md#5-evaluate-and-revise) |
| `uv run python tools/rubric.py compare <rev> <rev> ... [--samples N]` | Compares rubric versions on the same prompts, tabletop and IneG apart, with bootstrap intervals; writes a report to `rubric/compare/` | [prompt-pipeline.md](docs/prompt-pipeline.md#comparing-rubric-versions) |
| `uv run python tools/rubric.py formulas <rev>` | Compares points formulas and fits level cuts on a rubric version's stored replies (no calls); writes `rubric/compare/formulas-<rev>.md` | [prompt-pipeline.md](docs/prompt-pipeline.md#testing-a-points-formula) |
| `uv run python tools/rubric.py eval <set>` | Checks a set's rubric scores against play; writes a report to `rubric/evals/` (index: [rubric/evals/README.md](rubric/evals/README.md)) | [prompt-pipeline.md](docs/prompt-pipeline.md#5-evaluate-and-revise) |
| `uv run llmemo limits` | How much of the Claude Pro 5-hour and weekly windows $1 of API-equivalent calls uses, and how much is left now, from the ledger | [simulated-playtesting.md](docs/simulated-playtesting.md#backends) |
| `uv run python tools/embed_board.py smoke` | Replays the stage 0 checks of the four embedding models (vector sizes, options, pictures kept by hash only) | [embedding-similarity.md](docs/embedding-similarity.md#stages) |
| `uv run python tools/embed_eval.py stage1` | Replays stage 1 (do people's icons rank high in each embedding space) and writes `embeddings/reports/stage1.md` | [embedding-similarity.md](docs/embedding-similarity.md#stages) |
| `uv run python tools/embed_eval.py stage2` | Replays stage 2 (embedding measures against people's effort on the IneG explore set) and writes `embeddings/reports/stage2.md` (needs `private/` and the uncommitted vocabulary cache, cents to rebuild) | [embedding-similarity.md](docs/embedding-similarity.md#stages) |
| `uv run python tools/cards.py check` | Validates `data/prompts.csv` | [data-and-printing.md](docs/data-and-printing.md#commands) |
| `uv run python tools/cards.py g5` | Lists base-game duplicates and near matches (G5) by name in `private/base-game/g5-report.md` (needs the private list) | [data-and-printing.md](docs/data-and-printing.md#base-game-duplicates-g5) |
| `uv run python tools/overlap.py --cards <round> --against <earlier>` | Lists pairs in a round's cards that may overlap each other or earlier rounds' prompts (shared word or route) | [data-and-printing.md](docs/data-and-printing.md#overlapping-prompts-dataoverlap-reviewedcsv) |
| `uv run python tools/cards.py pdf` | Builds `output/cards.pdf` | [data-and-printing.md](docs/data-and-printing.md#commands) |

**Recording LLM calls:** code always asks llmemo for replay, so a cache miss fails
instead of calling a model. To record, set the mode on that one command, e.g.
`LLMEMO_MODE=record uv run pytest -m llm`, then commit `sim-playtests/cache/` and
`llm-spend/`. Never export `LLMEMO_MODE` in a shell profile. `run_all.py` always
replays, even if it is set.

### Dependency updates

Security fixes follow the owner's
[recommended process](https://github.com/ForrestTrepte/GitHubSecurityAudit#fixing-alerts-recommended-process):

- Dependabot opens one grouped PR for security updates and no routine version bumps
  ([.github/dependabot.yml](.github/dependabot.yml)).
- CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs on every PR and on
  `main`. Merge a Dependabot PR when its checks pass, but review major-version bumps
  first. The `player aid` check downloads a PDF from Asmodee, so it can fail when their
  site is down and shouldn't be a required check.
- CI skips `cards.py check` and `cards.py pdf`, which fail while cards are short.
- If Dependabot's PR is out of date or can't fix an alert, run `uv lock --upgrade` and
  `uv sync`, then `uv run python tools/run_all.py`. For harder cases, see the process.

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
| 2026-12-12 | Plan order: check simulation against IneG, then the points formula (with simulation as a measure if it passes), then round 2 with verb pairs among the learning picks; the verbs lesson waits for round 2's results | Owner's call. The verbs lesson needs a $21 recording and few played prompts have verbs, so round 2 should supply evidence first; simulation could feed the formula change |
| 2026-12-13 | Simulation is checked against IneG with model clue-givers and model guessers, judged above all by what a measure adds to the rubric's points. Measures (steps, markers, guesses, markers + guesses, solve rate, confidence) are explored on a 20-target screen and 96 targets, then the chosen one is confirmed on fresh targets. A model guesser on people's clues isn't planned | Scoring our prompts needs both roles, and the model only has to rank targets like people's effort, not play like people; many measures on 96 targets would find one by chance |
| 2026-12-13 | In the IneG simulation runs the clue-giver can't skip (it still rates its confidence), clue-givers may run on OpenRouter, and IneG targets may be sent there with no provider restriction. Screen: Fable and Astra at medium effort; Opus, Sonnet, Sol, Terra, DeepSeek V4 Pro and Flash at high; guessers Haiku and DeepSeek V4 Flash | Owner's calls. A skip leaves nothing to measure; two guesser families show whether a clue-giver only works with its own family |
| 2026-12-14 | The 96-target simulation run uses 3 trials and two setups: DeepSeek V4 Flash + Haiku and Terra + Haiku, with the notation reminder and lenient parsing | Owner's call after trial agreement: single trials swing by up to 0.33 and the 3-trial mean repeats at about 0.8; these two had the best ρ, and the cheapest and the cleanest replies |
| 2026-12-14 | Simulation's official measure is markers (Terra clue-giver, Haiku guesser, 3 trials), combined with the (c) points by mean rank. It is confirmed twice before scoring the pool: on IneG (`ineg-confirm`, 100 fresh targets) it passes if its gain over points alone against people's markers + guesses ratio has a paired 95% interval above zero, and is promising if the gain is at least +0.05; on our 43 tabletop prompts it passes if it does no worse than points alone against the outcome. Markers + guesses and markers + confidence are reported beside it | Owner's call after the 96-target run, where markers led (Δ +0.12 [+0.03, +0.23]); a measure picked as the best of many needs fresh targets, and the confirmation costs only about $2.80 beyond the Pro plan |
| 2026-12-14 | Simulation isn't used to score prompts; the 2026-11-24 decision stands. Step 1 (check simulation against IneG) is finished | The confirmation failed its pass mark: on 100 fresh IneG targets markers combined with points changed ρ by −0.03 [−0.14, +0.07] (markers +0.23, points +0.36), and no simulated measure added to points; on 43 tabletop prompts it was +0.00 |
| 2026-12-14 | Points formula and level thresholds are tested on (c)'s stored replies (`35a52d0`, no calls), with pass marks set before any result. **Formula:** (3 − D1) + built + 3 × far replaces the current points if on `ineg-confirm` (100 targets not used to choose it) its paired ρ gain, averaged over the guess and step ratios, is at least +0.05, and on the 43 tabletop prompts its ρ with the outcome is no more than 0.05 lower; (3 − D1) + built is reported beside it. **Thresholds:** the easy/medium and medium/hard cuts are fit for the chosen formula to the group's ratings and the designers' bands with equal weight (mean absolute level error), too-hard rules unchanged, and are adopted if their held-out error (tabletop by leave-one-out, IneG on `ineg-confirm`) is at least 0.05 levels lower than the current cuts' | Owner's calls. A re-recording costs about $21, so the formula must gain, not just tie; far parts are almost never scored (3 of 100 targets), so the test is whether dropping D3 and D4 helps, and keeping far keeps one far part hard. Levels run 0.7 easy against the group but 0.4 against the bands, so both count |
| 2026-12-14 | The points formula and level cuts stay as they are; the formula step of the 2026-12-12 plan order is finished | Both failed their pass marks: on `ineg-confirm`, (3 − D1) + built + 3 × far changed ρ by −0.01 [−0.11, +0.08] (it led by +0.07 on `ineg-sample`, where it was chosen), and the best cuts for the current formula (easy only at 0 points) lowered the held-out level error by 0.02, not 0.05. See [prompt-pipeline.md](docs/prompt-pipeline.md#ineg-calibrations) |
| 2026-12-14 | Round 2 is played from player sheets, not printed cards: 4 prompts per clue-giver (12 for three players), listed in `data/rounds.csv` and logged as `### Pool:` games. No timing, no photos, and no step count; the group ticks result, difficulty, and interest. Bands aren't shown on the sheets | Owner's call: an evening doesn't fit 9 prompts each, and the times and photos were more bookkeeping than the analysis uses. Without a step count the outcome loses solved-in-1-step, which carried most of round 1's outcome spread, so the group's difficulty rating becomes the main measure; hidden bands keep it unprimed |
| 2026-12-14 | Round 2 was chosen by reading, without rubric scores, and the rubric scores it after play (`played` at `35a52d0`, about 36 calls). Picks: two verb pairs (a close icon vs. none), 0- and 1-point Blue-like prompts to test the easy bias of the levels, and deck checks (approved card prompts and pool drafts, one pop-culture prompt). Each row of `data/rounds.csv` says why it was picked | Scoring the pool first (about $60) would use nearly all of the weekly Pro limit left before it resets on 2026-12-17, and the owner wanted prompts this week. The rubric never sees results, so scoring after play still tests its predictions |
| 2026-12-15 | Round 2 verdicts: Rainforest and Ceiling fan approved for Red; Blow off steam, Zip your lip, and Drop the ball approved for Black; SpongeBob and Barista stay in Red; Treehouse too easy (off card 16 to the pool); Alarm clock dropped; Go the extra mile, Speed bump, and Comfort zone rejected as too hard. Content v0.4 | Owner's call from the 2026-12-14 ratings. Alarm clock played hard and the group wondered whether it's dated; the rejected three were given up or skipped with no route |
| 2026-12-16 | Level cuts changed in code (`CUTS` in `tools/rubric.py`): easy is 0 points only, medium 1–3, hard 4–5 (was easy 0–1, medium 2–3). The rubric text's Scores table isn't edited, so the model's own level and the live rubric version (`35a52d0`) stay as they are; the table is updated with the next recorded text change. Replaces the cuts part of the 2026-12-14 decision | With round 2's prompts the fitted cuts met the 2026-12-14 pass mark (held-out level error 0.57 against 0.62, exactly 0.05 lower), and tabletop bias fell from −0.50 to −0.26. Editing the text would make a new rubric version that needs a $21 recording |
| 2026-12-16 | Try embedding similarity to the board: an exploratory phase on IneG (all targets but `ineg-confirm`), then up to two finalists confirmed on `ineg-confirm` and the tabletop prompts with pass marks set first. Plan in [docs/embedding-similarity.md](docs/embedding-similarity.md) | Owner's call. Embeddings cost a fraction of a cent per prompt, so many variants can be explored, but choosing among many needs held-out targets |
| 2026-12-16 | Embedding plan details: commercial models on OpenRouter (Gemini Embedding 2, Cohere Embed 5 Pro, Qwen3 Embedding 8B, OpenAI text-embedding-3-large), every call cached through llmemo, and the cache of board and our prompts' vectors committed (about 50 MB); two goals with their own pass marks (adds to the rubric's points; a cheap filter alone); icon images (Gemini, Cohere), Haiku glosses, and board text with and without small details are all tried; IneG targets may be sent to these models. Icon pictures are sent as `HashOnly` values, so the cache keeps only their hashes and image entries are committed too | Owner's calls. Cost isn't a factor at about $1; the two multimodal models put prompts and icon pictures in one space; llmemo handles embeddings, and `HashOnly` (asked for and added in 0.5.0) keeps the copyrighted artwork out of the cache; committing the cache makes results replay from a fresh clone |
| 2026-12-16 | Upgrade to llmemo v0.5.0. An account that can't pay (OpenRouter 402, a model the Pro plan doesn't cover) raises `InsufficientCredit`, which is never saved; `simplay.py`, `rubric.py`, and `play` stop on it as on the usage limit. The 203 account errors saved before (143 OpenRouter 402s, 60 Fable 429s) were removed from the private cache with `Cache.remove()`, with the two all-error Fable screen runs | Saved account errors made a run spend its retries and then replay the failure after the account was fixed; no recorded result used them. 0.5.0 also brings `HashOnly` for the embedding work; its entries can't be read by llmemo 0.4 or earlier |
| 2026-12-17 | Embedding stage 1 keeps three variants for stage 2: OpenAI with whole-icon texts and Haiku glosses, Gemini with label texts and the prompt, and Cohere with labels + pictures, glosses, and `search_query`. Qwen, icon pictures, and small details are dropped; exploration stays at 1024 dimensions | Top three on 845 IneG rounds, within 0.01 of each other (R@10 about 0.59 against popularity's 0.36), one per model family; pictures and details added nothing; full size gained only +0.01 R@10 |
| 2026-12-17 | Embedding similarity ends after stage 2: no finalists, stages 3–5 not run, and embeddings aren't used to score or filter prompts. The code, caches, and reports stay so the results replay | Owner's call. The best of 36 measures reached ρ +0.18 with people's effort on 433 IneG targets (designers' band +0.21) and added at most +0.03 to the (c) points, short of both goals' pass marks before selection optimism |
| 2026-12-17 | Other models on the rubric ([plan](docs/rubric-models.md)): rubric requests carrying IneG targets may go to OpenAI and Google models through OpenRouter, with no provider restriction. Pass marks: *improvement* gains at least +0.05 over Opus at 3 samples on `ineg-confirm` (mean of guess and step ratios, paired interval above zero; *promising* if it reaches zero) and is no more than 0.05 below Opus on the tabletop prompts; *screen* reaches ρ +0.20 alone on `ineg-confirm` (interval above zero), is positive against the group's rating, and costs at most $0.02 a prompt | Owner's calls. The same marks as the formula and embedding tests; the earlier approvals covered simulation and embeddings, not rubric scoring |
| 2026-12-18 | Upgrade to llmemo v0.6.0, which adds `OpenRouterBatch`: OpenRouter requests sent through the Batch API at about half price, with the same keys and cache entries as normal calls, one request per batch, replies in minutes to hours, and resuming after a stop from a gitignored `.pending.lock` record | Asked for (llmemo #16) for the other-models trial, whose cost is mostly expensive OpenRouter models with no other discount; no format change, so existing caches replay as before |
| 2026-12-26 | The other-models trial ([plan](docs/rubric-models.md)) ends after stages 0–2a: the rank phase stays Opus at high effort alone, with no second model combined with it and no screen before it. Stages 2b–4 aren't run. The code, runs, and reports stay so the results replay | Owner's call. On `ineg-sample` no model added the +0.05 to Opus's points that the pass mark needs (best Hydrogen +0.04 [−0.03, +0.11], Astra +0.03), and Opus's sample 4 added nothing. DeepSeek V4.1 Flash failed as a cheap screen: once a 16k token limit gave every target a valid reply, its ρ alone on 433 `ineg-explore` targets was +0.13 [+0.04, +0.22], short of +0.20. Hydrogen (+0.27) and Astra (+0.23) alone, on 100 targets, weren't tested further as screens and aren't used for now, since they cost OpenRouter credit while Opus runs on the subscription. About $10.35 OpenRouter spent |
| 2026-12-26 | Spill the beans is removed (rejected, off card 19). Content v0.5 | Owner's call: it was skipped in round 1, and the clue path to "spill" is tenuous; the pool has plenty of other prompts |
| 2026-12-26 | Dependabot opens grouped security PRs only, and CI runs the checks that work without `private/`. No auto-merge for now | Follows the owner's [process](https://github.com/ForrestTrepte/GitHubSecurityAudit#fixing-alerts-recommended-process) for fixing alerts; auto-merge can wait until a few Dependabot PRs have gone through CI |

## Next steps

**Where things stand (2026-12-17).** The live rubric is variant (c), no examples
(`35a52d0`), with its formula and cuts unchanged; simulation isn't used, and the
formula tested on 2026-12-14 wasn't adopted; the level cuts were shifted on 2026-12-16
(easy at 0 points only), in code only (results in
[prompt-pipeline.md](docs/prompt-pipeline.md#ineg-calibrations) and
[rubric/compare/](rubric/compare/)). Rounds 1 (cards 19–21) and 2 (player sheets, 12
prompts, [playtests/2026-12-14-tabletop.md](playtests/2026-12-14-tabletop.md)) are
played, scored, and their verdicts applied: 55 tabletop prompts in all. On round 2 the
rubric's levels ranked the group's ratings about as well as choosing by reading and ran
less easy (bias −0.33 against −0.58; see
[Tabletop calibrations](docs/prompt-pipeline.md#tabletop-calibrations)). The two verb
pairs gave the verbs lesson little support. The G5 check and the verdicts left most
cards short. Content version 0.5, not printed. Embedding similarity to the board was
tried and isn't used (2026-12-17; see
[embedding-similarity.md](docs/embedding-similarity.md)). Other models on the rubric were tried
and aren't used: none improved on Opus, and DeepSeek V4.1 Flash failed as a cheap screen
(2026-12-26; see [rubric-models.md](docs/rubric-models.md)).

**Security updates, once CI is on `main`:** confirm Dependabot alerts and security updates
are on, and make the `tests`, `simulated runs`, and `rubric runs` checks required (owner,
in GitHub settings). Then refresh `uv.lock`: pypdf needs 7.4.2 or later (Dependabot's PR
#13 stops at 7.2.0), and Pillow 13.0.0 has CVE-2026-137940, with no fixed version listed
on 2026-12-26.

Before each recording step, show the owner an estimate and wait for approval (see
CLAUDE.md). Rank-phase calls on Opus cost about $0.037 each; check `uv run llmemo limits`.

1. **Score the pool** after the weekly Pro limit resets (2026-12-17): live rubric, rank
   phase, 3 samples, with `--rev 35a52d0` (the newest docs commit, `e27fd73`, has the
   same docs but would name the run differently), about 1,600 calls, about $60, about two 5-hour windows and 28% of
   the week. It ranks the pool for round 3 and for assembling the deck.
2. **Round 3 on player sheets,** chosen from the pool scores: about 2/3 top candidates
   and 1/3 to learn from (see [Select a round](docs/prompt-pipeline.md#2-select-a-round)),
   4 per clue-giver, listed in `data/rounds.csv`, checked with `overlap.py` (on a copy of
   the CSV with the round on a temporary card) and printed with
   `scoresheet.py --round 3`. Levels use the cuts of 2026-12-16 (easy at 0 points
   only) and still run a little easy (tabletop bias −0.26). More verb pairs are optional: round 2 showed that an idiom's
   other words can fail first, so pair verbs whose other words are direct.
3. **Revise the rubric** one change at a time once the pool rounds add evidence (the
   verbs lesson needs about $21 to record and more support than two pairs). Then repeat
   the loop toward about 25 playtested cards' worth of prompts, then 100, and refill the
   short cards while assembling the deck. After a couple of rounds, publish an alpha on
   BGG for feedback and outside playtesters.
   - Track who has seen what: `- Players:` lines in text-playtest logs, `simplay.py
     play` writing one, and a per-player listing.

### Future tasks

- **Prompt generation pipeline** (more candidates, testers outside the group): see [docs/prompt-pipeline.md](docs/prompt-pipeline.md#backlog).
- **Rubric experiments** (owner, 2026-12-11), each measured like the examples change
  (`rubric.py compare`, 3 samples, pass marks set first; see [Comparing rubric versions](docs/prompt-pipeline.md#comparing-rubric-versions)), against (c), the live
  rubric, with (a)–(d) as reference points (see [rubric/versions.csv](rubric/versions.csv)):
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
  - **Word rarity beside the points.** In the embedding experiment, word rarity (Zipf
    frequency from `wordfreq`, free) added +0.08 [−0.06, +0.21] to the (c) points on
    `ineg-sample`, more than any embedding measure. It was noticed after looking, so
    test it like the formula change: a pass mark set first, then `ineg-confirm` and the
    tabletop prompts. No calls needed.
- **Publish the printable PDF for others to download.** Plan: publish it as a GitHub
  Release asset (e.g. `v0.1-playtest`, `v1.0`), ideally built automatically by a
  GitHub Action when a version tag is pushed, rather than committing the PDF to the
  repo. A release gives each version a stable download link without adding a new
  binary to git history every time the PDF is rebuilt.
