# Prompt pipeline

How prompts go from candidates to cards: analyze them with a rubric, playtest the most
promising ones with the owner's group, check the rubric against what happened, and
repeat. Back to [README](../README.md).

Simulated playtesting (models giving clues and guessing) doesn't predict what people
solve, so it isn't part of this loop. See
[simulated-playtesting.md](simulated-playtesting.md#findings-so-far-2026-11-23).

## The loop

```
  candidate pool (data/prompts.csv)
        │
        ▼
  1. analyze ── rubric scores for each prompt (screen, then rank)
        │
        ▼
  2. select ─── 3 cards (27 prompts) the group hasn't seen
        │
        ▼
  3. playtest ─ the group plays them; score sheet + board photos
        │
        ▼
  4. log ────── playtests/YYYY-MM-DD-tabletop.md, with ratings
        │
        ▼
  5. evaluate ─ which rubric measures predicted the results?
        │
        └──▶ revise the rubric and guidelines, re-score, next round
```

One round is about the size the group plays in two weekly sessions.

## 1. Analyze

The rubric is in [prompt-guidelines.md](prompt-guidelines.md#clueability-rubric). It
breaks clueability into separate measurements (foothold, parts and their distance from
the icons, exact wording, neighbors, routes, fun) rather than a single opinion, so each
measurement can be checked against playtest results.

`tools/rubric.py` applies the rubric through llmemo (cached, so a rubric change
re-scores at a known cost and unchanged prompts replay free). It runs in two phases to
keep the cost down on the ~780-prompt pool:

- **Screen** (Sonnet, low effort, 1 sample): the measures that rule prompts out:
  the gates, foothold, the parts' ratings, and exact wording. Its points leave out
  neighbors, so they're a lower bound. Clear failures are marked `rejected` with the
  reason.
- **Rank** (Opus, high effort, 3 samples per prompt): the full rubric, with the best
  route's icons, neighbors, and fun. Disagreement between samples (the `spread` of
  levels) is itself a signal that a prompt is borderline.

**What the model sees.** The system text is the game rules
(`tools/sim_prompts/rules.md`), the rubric (from "Clueability rubric" through "Levels in
practice"), the `list` board reference, and the phase's instructions
(`tools/rubric_prompts/`). The message is only the prompt, never its `notes` or a
logged route. The three docs (rubric, board icons, pictured elements) are read at one
pinned commit, `docs_rev` in the run file, so a run keeps replaying after the docs
change; recording refuses uncommitted changes to them. Run files are named
`<set>-<phase>-<rev>` after that commit.

The rules text and the phase instructions (`tools/sim_prompts/rules.md`,
`tools/rubric_prompts/`) are *not* pinned: editing them changes every request, so
existing runs stop replaying (`rubric.py all` fails on a cache miss) until they're
re-recorded. Change them only when you mean to re-score, and include the cost in the
estimate. Keep examples out of the instructions: in the pilot, an example guess and the
line "It may be the answer itself" pulled `first_guess` toward the answer (one prompt
named itself in all 3 samples); without them, its first guesses were near-misses.

**What code works out.** The model scores G1–G3, G6, D1–D4, Q1–Q4, whether one icon
gives the answer away, a first guess, and its own level. Code checks every grid code
(an invalid reply is retried, up to 3 tries, with the reason), and computes G4, part
counts, points, the level, and quality. G1 at 3 of 5 passes only for a hard level. Per
prompt, the summary is the median level over samples, the mean points, and the gates
most samples failed.

**Sets.** `played` (prompts with human guessers), `pilot` (5 of them, none named in the
rubric), `ineg-sample` (33/33/34 IneG targets per band, from those played at least
twice, in a fixed hash order), `ineg-trial` (its first 7/7/6, so a subset), `ineg-confirm`
(the next 33/33/34 in that order, none shared with the sample, for confirming a finding), `ineg` (all 533), and `pool` (every prompt in
`data/prompts.csv` that isn't rejected). Our runs go to `rubric/runs/` (committed);
IneG runs, effort tables, and evaluations go to `private/ineg-concept/rubric/`.

An AI session reviews the results, especially borderline prompts, and assembles cards.
The script's output is evidence, not the final word.

## 2. Select a round

- **27 prompts on 3 cards**, balanced as in
  [prompt-guidelines.md](prompt-guidelines.md#building-cards-from-the-pool).
- **No overlapping prompts.** Run `tools/overlap.py` on the round's cards against
  the cards of earlier rounds, and swap out flagged candidates (see
  [data-and-printing.md](data-and-printing.md#overlapping-prompts-dataoverlap-reviewedcsv)).
- **Only prompts the guessers haven't seen.** A player has seen a prompt if they
  clued or guessed it in a logged game. So far that's cards 5 and 6 for the group
  (tabletop 2026-11-16), plus, for Forrest, the text playtests and every `play` game.
  Merely glancing at a printed card doesn't count. The logs record who played.
- **About 2/3 best candidates, 1/3 to learn from.** If only top-scoring prompts are
  played, nobody finds out whether the rubric wrongly marks some prompts down. The
  "learn" third are prompts where the measures disagree, the samples disagree, or the
  score is near a level boundary. No label is needed: the evaluation re-scores the
  round with the rubric version used for selection (llmemo replays it free), so it
  can see which prompts were borderline.

## 3–4. Playtest and log

See [playtesting.md](playtesting.md#tabletop-sessions). From round 2, each clue-giver
gets a player sheet with their prompts (`tools/scoresheet.py --round N`) and ticks the
result, difficulty, and interest; no timing
or photos. Round 1 used printed cards, a score sheet with times, and photos of the
final board. An AI session turns the sheets into log entries.

## 5. Evaluate and revise

Compare each rubric measure with the playtest results: solved / gave up / skipped,
time, and the group's difficulty and interest ratings.

**Which games count, and how much.**

- **Tabletop games** (human clue-giver, human guessers) are the main evidence.
- **Model-clued games** (`claude-clues` logs, including every `simplay.py play` game) are
  always reported apart from tabletop games and weigh less: a failure there may be the
  model's clues, not the prompt. Drop them from the analysis if they add nothing that
  the tabletop games don't show.
- **Games with model guessers** (`human-clues` logs) aren't evidence of how people
  guess. Use them only to compare clue routes.
- **Prompts named in the rubric text.** The rubric's examples at `eddb617` and earlier
  include played prompts, some with their results, so scoring them mostly tests whether
  the model read the examples. Later versions name only reserved examples (see
  [Rubric examples](prompt-guidelines.md#rubric-examples)), but the search still runs.
  The evaluation finds them automatically: it searches the rubric text that the run
  actually sent (at the run's pinned revision) for each scored prompt, as a
  whole word, ignoring case and accents. They are reported as a sanity check, apart
  from the rest, and the list is printed for review. A common-word prompt may match by
  accident; that only makes the honest set smaller. The board reference isn't
  searched: prompts named there (such as pictured elements) are part of the board,
  not examples.

**The outcome tables.** `rubric.py outcomes` (also run by `all`) writes
[rubric/outcomes.md](../rubric/outcomes.md): every game with human guessers, with its
kind, result, steps, time, ratings, and the band it was played in. For correlations the
result is ordered solved in 1 step < solved < failed < skipped. The IneG effort table
(see below) goes to `private/ineg-concept/rubric/effort.csv`. `rubric.py eval <set>`
compares a set's runs (at the newest docs revision, or `--rev`) with these tables and
writes a report to `rubric/evals/` (IneG: `private/ineg-concept/rubric/evals/`), and
rewrites the index of both, [rubric/evals/README.md](../rubric/evals/README.md).

Questions to answer each round:

- Which measures separate solved from failed or skipped prompts? Which predict nothing?
- Does the predicted band match the group's difficulty rating?
- Do "fun" measures (routes, picture play, neighbors) match the interest rating?

**How to combine the measures.** The difficulty and quality scores in the rubric are
weighted sums with hand-set weights. With about 45 played prompts, fitting the weights
by regression would overfit: an ordinal logistic regression (the levels are ordered)
needs roughly 10 outcomes per measure, and there are 5 difficulty measures. So, for
now:

1. Check the hand-set score against the results: rank correlation with the group's
   difficulty rating, and how well it separates solved from failed or skipped.
2. Check each measure on its own the same way. Drop or rewrite the ones that predict
   nothing, and adjust weights only where the data clearly point one way.
3. Fit the weights (ordinal logistic regression, few predictors, checked by
   leave-one-out) once there's enough data: after several rounds, or sooner on the
   IneG/concept dataset (about 1,100 English rounds, see below). Weights fit on the
   base game would then be checked on our own playtests.

Record what changed in prompt-guidelines.md, and re-score the pool.

### Tabletop calibrations

**2026-11-30, rubric at eddb617, pilot and played set.** Of 16 tabletop games, 12 were
of prompts the rubric names, leaving too few to judge
([report](../rubric/evals/played-eddb617.md)). On 27 unnamed model-clued games, the rank
phase showed little signal (level ρ +0.12, AUC 0.52); those failures may be the clues'
fault. The model's own level differed from the computed one for 13 of 52 prompts and
did slightly better on model-clued games, so both are kept.

**2026-12-09, round 1 (cards 19–21) added, eddb617, rank phase.** 31 tabletop prompts the
rubric doesn't name, 5 unsolved:

- **The rank phase predicts tabletop play:** points ρ +0.74 with the outcome (AUC 0.81)
  and +0.58 with the group's difficulty rating. Foothold (D1, −0.63) and built parts
  (+0.62) carry it, as on IneG. The quality measures (Q1–Q4) predict nothing, interest
  included.
- **Levels run about one step too easy:** of 18 prompts predicted easy, 10 were rated
  medium or hard and one failed. Both skips were predicted hard or too hard.
- **The simpler formula (3 − D1) + built**, chosen on IneG, tied here: +0.68 with the
  outcome, +0.65 with the rating.
- Caveats: one group, 31 prompts, and the outcome mostly separates solved in one step
  from solved in more.

**2026-12-15, round 2 (player sheets) added, 35a52d0, rank phase.** 12 prompts chosen
by reading and scored after play ([report](../rubric/evals/played-35a52d0.md)); 9
solved, 2 given up, 1 skipped. With no step counts, the group's rating is the main
measure.

- **On the 12 alone,** the rubric's level ranks the ratings about as well as the bands
  chosen by reading (ρ +0.64 against +0.69) and runs less easy: 5 exact and 11 within
  one level, bias −0.33, against 4 exact and −0.58 for reading. Its biggest miss was
  Alarm clock (predicted easy, rated hard); SpongeBob, Drop the ball, and Speed bump
  also played one level harder. It called Comfort zone too hard, and it was skipped.
- **All 55 tabletop prompts:** level ρ +0.65 with the outcome and +0.70 with the
  rating; points +0.55 and +0.63. The outcome correlations fell from round 1's because
  round 2's games have no step count.
- **Formulas:** neither tested formula differs clearly from the current points on the
  55 prompts ([formulas-35a52d0.md](../rubric/compare/formulas-35a52d0.md)), so the
  2026-12-14 decision stands.
- **Verb pairs:** Go the extra mile (no icon for "go") failed and Blow off steam (close
  icon) was solved, as predicted, but the players said "extra" and "mile" were what
  couldn't be clued. Drop the ball (close icon) and Zip your lip (built through
  "zipper") both played hard. Two pairs give the verbs lesson little support.
- **Level cuts, adopted 2026-12-16:** with round 2 added, the cuts fit for the current
  points (easy at 0 points only, medium 1–3) met the 2026-12-14 pass mark: held-out
  level error 0.57 against 0.62. Bias fell from −0.50 to −0.26 on tabletop and to −0.16
  and −0.02 on the two IneG sets. The level's rank correlations fell (tabletop ρ with
  the outcome +0.65 → +0.52, with the rating +0.70 → +0.64), since more prompts now
  share the medium level; ranking within a level uses points, which didn't change.

### Comparing rubric versions

The rubric is changed one step at a time, and each step is tested against the version
before it (decision of 2026-12-09). A version is a commit of the docs the requests are
built from, so each one gets its own run files.

1. Commit the change on its own. Its commit is the new version. Give it the next
   letter, a short name, and a one-line description in `rubric/versions.csv`, which
   reports use to name each version (a version not listed there is named by its short
   commit).
2. Score the `played` and `ineg-sample` sets at that commit, rank phase only. To try
   a change cheaply first, record one sample per prompt (`--samples 1`); a later run
   with the default 3 replays that sample and records the other two.
3. Run `uv run python tools/rubric.py compare <old> <new> ...` (oldest first; the first
   is the baseline; list every version you want side by side). Add `--samples 1` to compare only each run's first sample, so a
   1-sample run of a new version meets sample 1 of an older one.

The report goes to `rubric/compare/` and is committed: its IneG section gives
statistics only, never a target. Only prompts every version scored, and that no
version's rubric names, are used, so the versions are compared on the same items. For
each version it gives the points' ρ with play (tabletop: the outcome and the group's
difficulty rating; IneG: guess and step ratios), the AUC for unsolved prompts, and the
level bias (mean predicted level minus the group's rating, or the designers' band on
IneG). Intervals are 95% percentile intervals from 2,000 bootstrap resamples of the
prompts, the same resamples for every version, so each difference from the baseline is
paired: above 0 is a real improvement, below 0 a real loss, across 0 within noise.
Tabletop sets are small (about 30 prompts), so their intervals are wide; IneG (96
targets) can detect differences of about 0.1.

Set the pass marks before recording a change, and record them in the README.

### Testing a points formula

Code turns the measures in each reply into points and a level, so a different formula
or different level cuts can be tried on stored replies with no calls:
`uv run python tools/rubric.py formulas <rev>` re-scores the `played`, `ineg-sample`,
and `ineg-confirm` runs at that docs revision and writes
`rubric/compare/formulas-<rev>.md` (IneG: statistics only). The candidate formulas are
listed in `tools/rubric_formulas.py`.

- **Formulas:** each one's points against play, as in a version comparison, with paired
  intervals for its difference from the current formula. A formula chosen on
  `ineg-sample` is judged on `ineg-confirm`.
- **Level cuts** (the fewest points for medium and for hard) are fit for each formula
  by the mean absolute level error, the group's ratings and the designers' bands
  weighted equally. The held-out error (tabletop by leave-one-out, IneG on
  `ineg-confirm` with cuts fit on `ineg-sample`) is compared with the current cuts'.
  The too-hard rules stay as they are.

The report also says whether each candidate meets the pass marks of 2026-12-14
(README). Adopting a formula means rewriting "Scores" in
[prompt-guidelines.md](prompt-guidelines.md), since the model's own level reads it, and
recording that version. Cuts can be adopted in code alone (`CUTS` in `tools/rubric.py`),
since the computed level is all code; the table in the rubric text then waits for the
next recorded text change. **Adopted 2026-12-16:** easy at 0 points only, medium 1–3
(the text still says 0–1 and 2–3, so the model's own level keeps the old cuts).

## The IneG/concept dataset

[IneG/concept](https://huggingface.co/datasets/IneG/concept) holds Board Game Arena
logs of base-game rounds: the target prompt, its card number and difficulty band, each
step's clues and guesses, and whether it was found. The English file has about 1,100
rounds (818 after the authors' filtering) from 100 games. The paper,
[Gevers & Daelemans 2025](https://arxiv.org/abs/2510.13271), is CC BY 4.0; cite it
when using its findings (for example, humans found about 92% of targets, and rounds
that needed more clues were found less often).

The dataset is gated. Its license is CC BY-NC 4.0, and the access terms add "research
and non-commercial use only". Nothing defines "research". We read the two together:
the dataset is used only to study what makes prompts clueable, and the deck is built
from what we learn, never from the data. That keeps the deck's provenance clean if
the owner licenses it commercially later.

**Allowed**

- Download it into `private/ineg-concept/` (gitignored). Note the dataset commit used.
- Analyze it to check and calibrate the clueability rubric: test which measures
  predict found / not found, steps, and clue counts, and fit or adjust weights.
- Send IneG targets to model APIs (Claude, and OpenRouter's providers) to score them
  or play simulated games on them (owner, 2026-12-13).
- Commit the rubric and a short summary of the findings in our own words, at the
  level of measures and weights, with no prompts or per-round results.

**Not allowed**

- Committing the data, or anything per round or per item derived from it (feature
  tables, rubric scores of IneG items, fitted residuals). Those stay in `private/`.
- Base-game prompts in any committed file, including as rubric anchors or examples.
  Use our own prompts for those.
- Using it as a source of prompts, or for duplicate checks against the base game.
- Using the data itself to score our prompts: lookups, similarity to IneG items, or
  any model trained on IneG items. Our prompts are scored only by the rubric.
- Committed llmemo caches holding IneG calls. Scoring IneG items through llmemo
  uses its own cache, `private/ineg-concept/cache/`, and labels, variants, and
  usage-reading sources (which go into the committed `llm-spend/` ledger) never name
  items. Since llmemo 0.3.0, ledger rows carry random entry IDs, stored only in the
  entries, so without the private repo the public ledger can't be traced to a request
  or checked against a guessed one. With it, `Cache.find` looks up any row's entry. Redacting request
  texts so entries could go in the public cache was considered and rejected: replies
  would still describe the items, a hash can be confirmed by hashing a guessed prompt
  with the public rubric, and numbers-only replies would lose the reasoning.

**Backup.** The IneG cache holds paid calls that can't be recreated for free, so it
must survive a container rebuild. `private/` is its own git repo (the main repo
ignores it), pushed to a private GitHub repo owned by the owner:

- Never make that repo public, and don't add collaborators who haven't accepted the
  IneG terms themselves; sharing it would redistribute the dataset.
- It holds the dataset files (keeping the pinned version), the IneG cache, and the
  analysis outputs, plus the base-game prompt list once there is one.
- After recording, commit and push it along with the main repo's `llm-spend/` commit.
- The repo is `ForrestTrepte/ConceptExpansion-private`. In a Codespace,
  `.devcontainer/devcontainer.json` asks for write access to it and clones it into
  `private/` when the container is created; approve the access when GitHub asks.
  Elsewhere, or if the clone was skipped, clone it by hand:
  `git clone https://github.com/ForrestTrepte/ConceptExpansion-private.git private`.
  Replays then work again with no new calls.

**Record each calibration** under "IneG calibrations" below: date, dataset commit,
what was computed, and what changed in the rubric. That record shows what the
dataset was and wasn't used for.

**Practical limits**

- Few failures: with about 92% found, there are only about 65 failed English rounds.
  Steps and clues used are likely better difficulty signals than found / not found.
- Measures that depend on clue routes need BGA's clue IDs mapped to our grid codes.
  Measures based only on the prompt itself (kind, word count, parts direct / built /
  far) don't.
- These are online games on the base deck's prompts, not tabletop games with our
  group. Weights fit here must still be checked on our own playtests.

### Converted logs

`uv run python tools/ineg_logs.py` converts the English rounds into our playtest-log
format ([playtesting.md](playtesting.md#recording-results)), one file per Board Game
Arena game in `private/ineg-concept/logs/ineg-<game>.md`, so analysis code reads IneG
games and ours through the same parser (`tools/playtest_logs.py`, `load_logs`). The logs
name base-game prompts, so they stay in `private/`. `tools/illustrate_logs.py` also
writes illustrated copies to `output/illustrated/ineg/` (gitignored) when they exist.

- **Icons:** BGA numbers the icons 0–117 in its own order. The committed table
  [data/bga-icon-ids.csv](../data/bga-icon-ids.csv) maps them to our grid codes. Every
  label was compared with our meanings, and the close pairs (rings, sizes, heights)
  were checked against the icon pictures.
- **Entries:** headed `### IneG card N, <band>: Prompt`, with the band from the
  dataset's difficulty (easy, hard, challenging = Blue, Red, Black). Each BGA step
  (the clues given until a guesser interrupted) is a part of the clue block, followed by
  a guess line with all its guesses: ` (Yes)` where BGA's clue-giver marked a guess
  "almost correct", ` (Correct)` on the guess matching the target. Feedback was given on
  only about 40% of guesses, so an unmarked guess isn't known to be wrong.
- **Markers:** colors 1–5 become groups g, r, y, b, k (color 1 holds the Main Concept
  pawn). A pawn placed again is written as a removal and a new placement.
- **Not converted:** rounds with a clue that has only pixel coordinates and no icon ID
  (64), and rounds with no Main Concept pawn (1). Guesses made before any clue (157)
  are dropped. 1,110 of 1,175 rounds are converted, with 13,255 guesses.
- **BGA moves:** the dataset's `moves` field isn't documented in the dataset card or
  the paper. About half repeat a marker already at that spot and are dropped; the rest
  (324) are written as cubes with the comment `[BGA move]`, since their source spot
  isn't recorded. Treat routes with `[BGA move]` lines as less certain.
- **No timing:** the authors removed it when anonymizing the logs.

### What the data can measure

Findings from exploring the English file (2026-11-27), before any rubric scoring:

- **Unsolved rounds are real give-ups.** The 100 unsolved rounds are spread over 49
  games, and none is the last round of its game. They took more effort than solved
  ones (median 6 steps, 15 clues, and 15 guesses, against 3, 6, and 6).
- **"Found" mostly measures persistence.** Guessing is unlimited: half the solved
  rounds took 5 guesses or fewer, but 15% took more than 20 (up to 161). Guesses and
  steps per round are the better difficulty signals, and they rise with the band
  (mean guesses to solve: Blue 8.0, Red 11.7, Black 14.7). Experienced BGA players may
  also remember cards from the small base deck.
- **Guessers aren't recorded.** The number and skill of the guessers is unknown, and a
  big table guesses more. Compare rounds within a game, or adjust for each game's
  typical guess count.
- **No more data from BGA.** Board Game Arena has no public log export, and its terms
  of use forbid automated collection (sections VII.A and XIII.D). Timing or more games
  could only come from asking the paper's authors.

### How to calibrate on IneG

Notes for the first calibration (written 2026-11-28, before any scoring). Our ~45
played prompts are the evidence for skips, time, and the group's ratings. IneG adds a
graded measure of effort and the routes people actually used.

**Outcomes beyond found / not found.** With only 92 failures among the converted
rounds, use effort as the main outcome, normalized within each game (rank or ratio to
the game's median), and averaged over repeat plays of the same target (1,110 rounds
cover about 550 targets):

- guesses and steps until solved;
- clues placed, and restarts (the Main Concept pawn placed again, groups cleared): a
  clue-giver changing plan suggests a weak foothold;
- guesses marked `(Yes)` and guesses sharing words with the target before the
  `(Correct)` one: guessers who had the idea but not the words.

`tools/outcomes.py` computes these per round and per target (533 targets): guesses and
steps also as a ratio to their game's median, restarts as the `?g` pawn placed again
plus groups cleared, and near-word guesses as sharing a content word with the target
(or a 4+ letter prefix: *toast* ~ *toaster*). Effort rises with the band: mean guesses
per target 8.3 (Blue), 12.7 (Red), 17.6 (Black); ratio to the game's median 1.20,
1.51, 1.76.

**Each measure against its own signal**, not just the total:

| Measure | IneG signal to check it against |
|---|---|
| D1 foothold | restarts; guesses at step 1; whether the first Main Concept was kept |
| D2 parts | sub-concepts and icons used; steps |
| D3 exact wording | `(Yes)` and near-word guesses before solving; guesses after the first `(Yes)` |
| D4 neighbors | the actual frequent wrong guesses vs. the rubric's predicted neighbors |
| Q1 routes | distinct Main Concept icons across repeat plays of the same target |
| Levels | the dataset's band (a designer's label), and whether the rubric separates effort better than the band does |

**Routes.** Compare the rubric's best route with what clue-givers did: does its Main
Concept match the human `?g` icon, and do its direct parts appear among the first
icons placed? Where they differ, note why (a secondary label, picture play, a better
idea the rubric missed). This is the most direct test of whether a model scores
clueability the way people clue.

**Explore before fitting.** Read a sample of illustrated games
(`output/illustrated/ineg/`) and look for patterns the rubric doesn't capture yet: how
people clue people and titles, how often colors and shapes are used, what kinds of
prompts drive long guess streaks. Feed them back as rubric changes.

**Cautions.**

- Score IneG prompts from the prompt alone, never with the logged routes in the
  request, or the calibration is circular.
- Confounds: BGA players may remember base-game cards, some base-game prompts are
  dated or obscure (score G1 and keep it as a covariate), and the guessers' number and
  skill are unknown.
- Rounds with `[BGA move]` lines have less certain routes; check results with and
  without them.
- Cost: score each distinct target once (not each round), try a small sample before
  the whole set, and record only when the owner asks.
- Committed findings stay at the level of measures and weights, in our own words, with
  no prompts or per-round results.

### IneG calibrations

**2026-11-30, rubric at docs revision eddb617, dataset commit 847f416.** Scored
`ineg-sample` (100 targets played at least twice, a third per band; 4 left out as named
in the rubric text) with both phases, and compared each measure with each target's
effort, averaged over its rounds. With 96 targets, |ρ| above about 0.20 is unlikely by
chance. Effort: guesses and steps as a ratio to the game's median, restarts, and
`(Yes)` plus near-word guesses.

- **The rank phase predicts effort, modestly; the screen doesn't.** Rank points: ρ
  +0.28 with guesses, +0.34 with steps, +0.40 with `(Yes)` and near-word guesses, and
  +0.27 within bands. Screen points: +0.04, +0.11, +0.16, +0.00.
- **It adds to the designers' band**, which on this sample barely tracks effort
  (guesses +0.04, steps +0.08; +0.20 over all 533 targets).
- **Foothold (D1) is the strongest single measure:** −0.38 with guesses, −0.43 with
  steps. Built parts: +0.23 and +0.36. Far parts, exact wording (D3), open neighbors
  (D4), and recognition (G1) show little or nothing on guesses and steps; D3 does
  track the signal it was meant for, `(Yes)` and near-word guesses (+0.25).
- **Spread between samples** (+0.19 with guesses) is a weak sign that borderline
  prompts take more effort.
- **Quality measures** aren't checked by effort; Q2 (aha neighbor) correlates +0.22
  with guesses, as expected from near-misses.
- **Simpler scores did better here:** (3 − D1) + built gave ρ +0.34 / +0.43 (guesses /
  steps), and (3 − D1) alone +0.38 / +0.43, against +0.28 / +0.34 for the current
  points. These were chosen after seeing the data, so they need checking on targets
  not used to choose them. Weights are computed by code from stored replies, so
  testing a new formula costs no calls.
- **Routes look like people's:** the rubric's Main Concept was the most common human
  first Main Concept for 51% of targets and was used in some round for 75%; 94% of
  rounds placed one of the route's icons in their first step. Only 19% of predicted
  neighbors were actually guessed.
- **Levels run easy:** of 34 Black targets, the rank phase rated 8 easy, 20 medium, 5
  hard, and 1 too hard.

No rubric change yet. A 20-target trial before this sample pointed the other way on
several measures, a reminder of how noisy small sets are.

**2026-12-10, the examples (eddb617 / 3ae4645 / 35a52d0), same sample.** Rank phase,
3 samples each, compared with `rubric.py compare`
([report](../rubric/compare/eddb617-3ae4645-35a52d0-1c55f6a.md)). Points' ρ on the 96 targets
no version names, (a) current examples / (b) reserved examples / (c) no examples:

- **Guesses +0.28 / +0.19 / +0.21, steps +0.34 / +0.24 / +0.26.** (b) − (a) is −0.10
  on both, with intervals just below 0; (c) − (a) is −0.07 / −0.08, crossing 0.
  (c) − (b) is +0.02 / +0.01 on the 100 targets neither names.
- **Tabletop** (31 prompts): outcome +0.74 / +0.67 / +0.68, rating +0.58 / +0.60 /
  +0.43; no difference is clear.
- **Levels** run easy in all three by about the same amount (−0.3 to −0.4 on IneG,
  −0.7 on tabletop), so examples don't fix that.
- **One sample misleads:** at 1 sample (b) led (c) on IneG and (a) led by less; with 3
  samples (b) fell 0.07 and (a) rose 0.03.
- **Outcome:** (c) is kept by the pass marks (within 0.05 of (b)). (a) did about 0.08
  better on IneG: about 2–5% likely by chance against (b) and 6–14% against (c), once
  each prompt's samples are resampled too (the report's bootstrap resamples only
  prompts, so its intervals are a little narrow). Its lead was almost all within the
  Blue band (points vs. steps: +0.41 against +0.05 and +0.08).
- **Sample noise:** one prompt's 3 samples differ by an SD of 0.32 points with (a)'s
  examples and 0.43–0.50 without, against about 1.4 across prompts (single-sample
  reliability 0.89 for (a), 0.81 for (b) and (c)). Small per prompt, but a single
  sample's ρ moved by up to 0.14.

**2026-12-11, variant (d) (1c55f6a), same sample.** (c) plus the play results (a)'s
examples carried, as general rules with no names
([report](../rubric/compare/eddb617-3ae4645-35a52d0-1c55f6a.md)). Points' ρ, a / c / d:
guesses +0.28 / +0.21 / +0.15, steps +0.34 / +0.26 / +0.22; within Blue +0.41 / +0.08
/ +0.19, within Black +0.19 / +0.16 / +0.04. Level bias moved toward 0 (−0.17 against
−0.40): the rules made the model score harder across the board rather than pick out
which prompts are hard. Not kept. Lessons stated as rules don't carry what (a)'s named
examples did.

**2026-12-13, simulation screen on `ineg-trial` (20 targets).** Model clue-givers
against model guessers, 16 pairings, 1 trial
([results](simulated-playtesting.md#checking-against-ineg-plan-2026-12-13)). Markers +
guesses against people's markers + guesses ratio: ρ +0.10 to +0.47, every pairing
positive; points alone about 0.00 on these targets. Too few targets to rank setups; the
96-target run is the real test. Nothing in the rubric changed.

**2026-12-13, simulation trial agreement on `ineg-trial`.** Six of the screen's
pairings, 3 trials each, with the notation reminder and lenient parsing
([results](simulated-playtesting.md#checking-against-ineg-plan-2026-12-13)). ρ of the
3-trial means +0.25 to +0.38, below each pairing's screen ρ; single trials swing by up
to 0.33. Trials agree with each other at about +0.6, twice their ρ with people, so
averaging trials helps, but simulated effort tracks people's only moderately. Nothing
in the rubric changed.

**2026-12-14, simulation 96-target run on `ineg-sample`.** Two setups, 3 trials
([results](simulated-playtesting.md#checking-against-ineg-plan-2026-12-13)). Terra
clue-giver with the Haiku guesser: markers + guesses ρ +0.41 against people's markers +
guesses ratio, where (c) points have +0.31; combined with points it gains +0.11 [+0.01,
+0.21]. DeepSeek V4 Flash with Haiku: +0.30, gain +0.04 (interval spans zero). The best
of many measure pairs, so a confirmation run on fresh targets comes next. Nothing in
the rubric changed.

**2026-12-14, simulation confirmation on `ineg-confirm` (100 fresh targets) and our 43
tabletop prompts: fails.** The official test, markers with Terra + Haiku combined with
(c) points
([results](simulated-playtesting.md#checking-against-ineg-plan-2026-12-13)): on IneG,
markers ρ +0.23 against points' +0.36, and combining them changes ρ by −0.03 [−0.14,
+0.07]; on tabletop, +0.00 [−0.13, +0.13]. No simulated measure adds to points on the
fresh targets. Simulation isn't used to score prompts; the points alone stay. On these
fresh targets (c) points reach +0.36 against people's markers + guesses ratio, +0.34
against the guess ratio, and +0.29 against the step ratio.

**2026-12-14, points formula and level cuts at (c) (`35a52d0`): neither changes.**
Computed from stored replies with `rubric.py formulas`
([report](../rubric/compare/formulas-35a52d0.md)); pass marks set first (README).

- **(3 − D1) + built + 3 × far fails.** On `ineg-sample`, where it was chosen, it led
  the current points by +0.07 (mean of the guess and step ratios); on the 100 fresh
  `ineg-confirm` targets it was −0.01 [−0.11, +0.08], and on the 43 tabletop prompts
  −0.03 with the outcome (+0.06 with the rating). (3 − D1) + built did the same. Exact
  wording and open neighbors neither help nor hurt the points' ranking.
- **Shifted cuts fail.** For the current formula the best cuts make only 0 points easy
  (medium 1–3): the level bias falls from −0.55 to −0.26 on tabletop and from −0.27 to
  −0.02 on `ineg-confirm`, but the held-out level error falls only from 0.62 to 0.60
  (pass mark 0.05): moving the prompts at 1 point from easy to medium places about as
  many wrongly as before. Levels still run easy.

**2026-12-17, embedding similarity to the board: not used.** Stages 0–2 of
[embedding-similarity.md](embedding-similarity.md), on the 433 IneG targets outside
`ineg-confirm`. The embedding spaces rank people's first-step icons well (about 59% in
their top 10, against 36% for icon popularity), but closeness to the board predicts
effort only weakly: the best of 36 measures reached ρ +0.18 with the mean of the guess
and step ratios (designers' band +0.21), and none added more than +0.03 to the (c)
points on `ineg-sample`. The owner ended the experiment before choosing finalists, so
`ineg-confirm` stays fresh. Side observation: word rarity (Zipf frequency) added +0.08
[−0.06, +0.21] to the points, more than any embedding measure; it was noticed after
looking, so it would need its own test.

## Backlog

- **More candidates.** There are about 630 unplayed drafts, enough for many rounds. If
  analysis shows gaps (too few strong prompts in a band or category): an LLM
  brainstorming command using several models, and the CC BY 4.0
  [Open Party Game Word Lists](https://github.com/ylwl1997/party-game-word-lists).
  See [deep-research-report.md](../deep-research-report.md) for other sources.
- **Testers outside the group.** After a couple of rounds, an alpha release on BGG to
  ask for feedback and recruit playtesters. A web page where people guess from
  recorded clue sequences could add several guessers per prompt.
- **Simulation, revisited.** Only if much more human data (several guessers per
  prompt) suggests a model could match people after all.
