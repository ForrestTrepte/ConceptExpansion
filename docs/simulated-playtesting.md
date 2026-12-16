# Simulated playtesting with LLMs

Plan for playtests where one model gives clues and another guesses. Back to
[README](../README.md).

**Outcome (2026-12-14): not used to score prompts.** Simulated games don't predict
people's difficulty well enough: guessers alone didn't (2026-11-24), and model
clue-givers with model guessers, checked against IneG, added nothing to the rubric's
points on fresh targets ([Checking against IneG](#checking-against-ineg-plan-2026-12-13)).
The harness and every recorded run still replay.

**Status (2026-11-22): phase 1 done.** LLM calls go through
[llmemo](https://github.com/ForrestTrepte/llmemo) (v0.5.0 since 2026-12-16), pinned in `pyproject.toml`.
`tools/simplay.py` plays both modes. The dry run (`sim-playtests/runs/dry-run-*.md`)
cost $0.13 API-equivalent for 6 games, about 8k tokens and 3–5 s per call, nearly all
of it the shared system prompt. Haiku as guesser solved every prompt, including ones
humans failed, so calibration (phase 2) has a real gap to close.

## Why

Reading a prompt doesn't show how hard it is to clue. The 2026-11-16 tabletop playtest
found many prompts harder than expected: clue-givers couldn't see how to start (Taco,
Déjà vu), and guessers missed associations (Popcorn, Snail, Statue of Liberty). A
simulation could screen many prompts cheaply, but only if it agrees with human results.
Simulated results are weaker evidence than human playtests and are used only after
calibration.

## How a simulated game works

A Python script (`tools/simplay.py`) runs the game. The models never talk to each
other directly. The rules and notation are those in [playtesting.md](playtesting.md).

- **Clue-giver (Claude):** gets the prompt, [board-icons.md](board-icons.md),
  [pictured-elements.md](pictured-elements.md) (as a text stand-in for the pictures),
  and the notation rules. It does **not** get the routes recorded in `notes`: the
  tabletop showed human clue-givers don't follow them. Before a game it rates its
  confidence and may skip, like the tabletop skips. It replies in a structured format:
  placements, a verdict on the last guesses (`Correct` / `Yes: <guess>` / `No`), or
  give up. No picture-detail placements. It answers only Yes or No; whether a guess is
  correct is the judge's call.
- **Guesser:** gets only the board reference and the clues so far. llmemo runs each
  `claude -p` call in an empty temporary folder with no tools, so it can't read answers.
  It gives 1–3 guesses per turn, or passes.
- **Both roles get the same board reference,** in one of two formats set by the
  spec's `reference`. `tables` (the default, used by every run before 2026-11-23) sends
  the icon tables from [board-icons.md](board-icons.md) and the picture tables from
  [pictured-elements.md](pictured-elements.md) as they are, cut out by heading so the
  docs' intros and worklists (which name prompts) are never sent. `list`
  (`tools/board.py`) sends one line per icon with its meanings and picture together,
  without backgrounds: `A4: Fauna / Animal. Picture: Octopus; …`. The docs stay in
  their two-icons-per-row layout for people; only the text sent to models differs. The rules summary and role
  instructions are in `tools/sim_prompts/`.
- **The script** validates every placement code and allows nothing but notation, so
  no label words or hints leak. Lines are checked against the board (`tools/notation.py`),
  and an invalid reply is retried with the error. A "Yes" must name one of the guesses.
- **Judge:** a guess that matches the answer (ignoring case, punctuation, accents, and
  a leading article) wins without a call. Otherwise a separate judge call decides,
  using a fixed model (Sonnet, low effort, set in code as `JUDGE`) and
  `tools/sim_prompts/judge.md`. It sees only the answer and the guesses, never the
  clues, and is strict: wording variants a human would accept count, but parts of a
  phrase, broader or narrower things, and neighbors don't. Its request has no variant,
  so every trial and spec shares one verdict for the same answer and guesses. Both modes
  use it, so changing the clue-giver model can't change the scoring. It caps the number of rounds and writes each game in
  the standard notation. It must not use unseeded randomness, so reruns make exactly
  the same calls.
- **Each call is a single prompt.** The Claude CLI request has a system prompt and a
  prompt, not a message history, so the script writes the game so far into the prompt.
  Pass the long reference docs as separate parts of `system` (a list of strings), so
  llmemo stores each one once.
- **Two modes:**
  - **Human clues** (`human-clues`): feed the exact clue sequences from human playtest logs to the model
    guesser. This measures guesser bias directly (does it get Popcorn from the clues
    the human missed?). The clues are read straight from the logs in `playtests/` whose
    guessers were people (tabletop and `claude-clues`), by `tools/playtest_logs.py`;
    the answer is the prompt as it was played. Text logs mark where the guesser
    replied with blank lines (the 2026-11-16 one had them filled in by assumption).
    Tabletop logs have no such pauses, so the script starts a new step at each change
    of group. After the last step the guesser gets
    `extra_rounds` more turns with no new markers, like a human staring at the
    board. Correct guesses are decided by the judge, as in model-clue games; "Yes" answers come
    from the guesses the log marks Yes.
  - **Model clues** (`model-clues`): model clue-giver against model guesser.
- **Repeats:** each prompt is played about 3 times, as llmemo variants (`trial-1`,
  `trial-2`, …). Retries after an invalid reply use llmemo's `attempt`. Per-prompt
  summary: solve rate, average steps, skips, and the most common wrong guesses (the
  likely neighbors).

## Calibration

About 22 prompts have human guessers: card 1 (Claude clues,
`playtests/2026-11-16-claude-clues.md`) and cards 5–6
(`playtests/2026-11-16-tabletop.md`). Card 2 had Claude guessing, so it isn't human
ground truth. The test: does the simulation rank the known failures (Taco, Popcorn,
Snail, Statue of Liberty, Elvis Presley, Rain check, Déjà vu, Selfie) below the known
successes (Pizza, Lighthouse, Drone, Couch potato, Lego, Once in a blue moon, ...)?

Levers against the known bias (Claude guesses more easily than people):

- Cap guesses per turn; people don't list 20 candidates.
- Little or no extended thinking for the guesser. llmemo's Claude CLI request offers
  `effort` (`low` … `max`) but no way to turn thinking off; even a tiny Haiku smoke
  call thought for 63 tokens.
- A weaker guesser model.
- Later, guessers that aren't Claude (via OpenRouter).

Pick the configuration whose results best match the humans. Record it here.

### Findings so far (2026-11-23)

`human-clues` runs on the 20 human-guessed games with clues, Haiku at low effort, 3
trials each (`sim-playtests/runs/calibrate-*.md`, $2.06 in all). "Humans failed: model
solved" should be low; it wasn't for any setting.

| Run | Humans solved: model solved | Humans failed: model solved | Same outcome |
|---|---|---|---|
| `calibrate-baseline` (3 guesses) | 34/42 | 17/18 | 58% |
| `calibrate-1guess` | 33/42 | 15/18 | 60% |
| `calibrate-instinct` (first-instinct wording) | 34/42 | 18/18 | 57% |
| `calibrate-instinct-1guess` | 33/42 | 17/18 | 57% |

- Prompt-side levers on Haiku don't close the gap. The model solves almost every human
  failure (Statue of Liberty, Elvis Presley, Snail, Popcorn, Rain check) in 1–3 steps.
- It fails some human successes: Umbrella (reads E1 as cold, not rain), Couch potato,
  and Lighthouse. The last two rely on where markers sat on the board.
- Written clue comments ("[cube on the crown]") hint far more strongly than a cube on a
  picture did for people. Reports also show agreement without those games.
- The human side is thin: one two-player session plus one text session, one game per
  prompt. More human games would make every comparison more trustworthy.

**Model clues, human guesser (`calibrate-play`, $0.50).** The same guesser on the
owner's 24 `simplay.py play` games, whose clues came from Sonnet (14) or Opus (10):

| Clues from | Humans solved: model solved | Humans failed: model solved |
|---|---|---|
| Sonnet | 21/21 | 12/21 |
| Opus | 6/9 | 18/21 |
| All | 27/30 | 30/42 |

- Haiku decodes model-written clues that the owner couldn't, usually at step 1:
  Rat race (the owner passed after 10 steps), Writer's block, Sloth, Rock paper
  scissors, Soup, Friday the 13th. Models seem to share a way of reading the icons
  that people don't.
- So a Claude guesser can't stand in for people, either to rate prompts or to judge
  clue-givers: it would reward clues only models find clear. Whether non-Claude
  guessers (phase 3) read the icons more like people is the open question.

**Non-Claude guessers (phase 3, 2026-11-24).** All guesser runs were re-recorded after
the reply format changed (no `pass` field), so the Haiku numbers above shifted by a game
or two. Five OpenRouter guessers on all 44 human-guessed games (3 trials each). A
useful guesser solves much more of what people solved than of what they failed:

| Guesser | Humans solved: model solved | Humans failed: model solved | Gap |
|---|---|---|---|
| Haiku (`calibrate-baseline` + `-play`) | 61/72 (85%) | 48/60 (80%) | +5 |
| `openai/gpt-6-luna` | 62/72 (86%) | 45/60 (75%) | +11 |
| `mistralai/mistral-small-3.2-24b-instruct` | 30/72 (42%) | 16/60 (27%) | +15 |
| `google/gemma-4-26b-a4b-it` (reasoning off) | 33/72 (46%) | 20/60 (33%) | +13 |
| `deepseek/deepseek-v4-flash` (reasoning off) | 38/72 (53%) | 29/60 (48%) | +5 |
| `meta-llama/llama-4-scout` | 12/72 (17%) | 7/60 (12%) | +5 |

- No guesser separates the games people solved from the ones they failed by much.
  Stronger models solve nearly everything; weaker ones fail nearly everything; the
  best gap (Mistral Small, +15 points) is small next to that.
- The human side is also noisy: one guesser per prompt (mostly the owner), so a
  single game is weak evidence about how hard a prompt is.
- Conclusion for now: simulated guessers don't predict human difficulty well enough
  to re-rank prompts. Human play (`simplay.py play`, tabletop sessions) is the
  evidence to use.

## Checking against IneG (plan, 2026-12-13)

README Next step 1, **finished 2026-12-14: not adopted.** Every stage below was
recorded; the confirmation failed its pass mark (results after the 96-target run).

**The question.** Does anything a simulated game measures (model clue-giver against
model guesser, the `model-clues` mode) rise with how hard people found the same
targets, and does it **add to the rubric's points**? The model doesn't need to play like
people, only to rank targets the way people's effort does. If it adds, step 2 (new
points formula and thresholds) tries simulation and points together. IneG rules:
[prompt-pipeline.md](prompt-pipeline.md#the-inegconcept-dataset).

**Why IneG.** The comparisons above had one human game per prompt, mostly the owner's.
`ineg-sample` has 96 targets (a third per band) with 2–7 rounds each, about 283
rounds in 90 BGA games, and the rubric's (c) points already exist for them.

**Measures: exploratory first, then confirmed.** Per target, averaged over trials, each
compared by Spearman ρ with people's step, guess, and marker ratios (each as a ratio to
the BGA game's median, averaged over the target's rounds), alone and combined with the
(c) points:

- **Steps to solve.** A step is one turn: the clue-giver places a batch of markers
  (usually 1–5), then the guesser gives up to 3 guesses. An IneG step is the same unit:
  the clues placed until a guesser spoke up, then the guesses made.
- **Markers placed** (pawns and cubes) until solved.
- **Guesses to solve:** every guess in earlier steps plus the correct guess's position
  in its step (guessers list their best first). People's guesses are counted the same
  way, up to and including the correct one.
- **Markers + guesses** (the owner's leading candidate).
- **Solve rate**, and the clue-giver's **confidence** (1–5, free with the first call).
- Unsolved games (out of rounds, gave up, passed) rank below every solved game.

Free extra: whether the clue-giver's first Main Concept is one people chose for `?g`
(the route check in prompt-pipeline.md).

With about 18 measure pairs tried on 96 targets, the best will look better than it is.
So the 96-target run picks a measure, and a **confirmation run** on fresh targets
(about 200 more were played at least twice) tests it before step 2 relies on it. That
run also needs rubric (c) points for them, about $0.11 a target (Opus, 3 samples).

**Pass mark.** First proposed (2026-12-13): within 0.05 of points' ρ alone, or the
combination with points beating points alone by ≥ 0.08. Replaced by the owner's pass
marks of 2026-12-14, in stage 4 below.

**Setup.** The `model-clues` prompts and the `list` board reference, with two changes
for these runs:

- **No skipping** (owner, 2026-12-13): the clue-giver still rates its confidence, but
  must clue. A skip gives no markers, guesses, or steps to measure, and confidence
  carries the same signal. Give-ups stay; they count as unsolved, as people's give-ups
  do in IneG.
- **Clue-givers on OpenRouter** too. Their requests carry IneG targets; the owner
  approved sending them there (2026-12-13), with no provider restriction.

Judge unchanged (Sonnet, low). `max_rounds` 8, 3 guesses a step.

| Clue-giver | Backend and ID | Effort |
|---|---|---|
| Fable 5.2 | Claude CLI, `claude-fable-5-2` | medium |
| Opus 5.5 | Claude CLI, `claude-opus-5-5` | high |
| Sonnet 5.5 | Claude CLI, `claude-sonnet-5-5` | high |
| Astra | OpenRouter, `openai/gpt-6.3-astra` | medium |
| Sol | OpenRouter, `openai/gpt-6.2-sol` | high |
| Terra | OpenRouter, `openai/gpt-6.1-terra` | high |
| DeepSeek V4 Pro | OpenRouter, `deepseek/deepseek-v4-pro` | high |
| DeepSeek V4 Flash | OpenRouter, `deepseek/deepseek-v4-flash` | high |

Guessers: Haiku 5.5 at low effort (Claude) and DeepSeek V4 Flash (OpenRouter; it solved
about half the games in the earlier calibration). Two families, so a clue-giver that
does well with both is good on its own, and one that does well only with its own
family's guesser shows the shared-reading effect.

**Stages.** Each with an estimate approved first, as CLAUDE.md requires.

1. **Screen:** every clue-giver against both guessers, `ineg-trial` (20 targets,
   7/7/6 per band), 1 trial: 320 games. The first clue-giver call is the same request
   for both guessers, so it replays. Estimated ~$17.50 Pro (about 61% of a 5-hour
   window, 8% of the week, at the 2026-12-12 rates) and ~$10–35 OpenRouter (Astra over
   half; less at medium effort). With 20 targets it can't rank setups by ρ; it screens
   on valid replies, cost per game, spread of outcomes (not nearly all solved at step 1,
   not nearly all failed), and gives measured per-call costs.
2. **Trial agreement:** trials 2 and 3 for the 2–3 best setups on the same targets
   (trial 1 replays), about $1–3 each. Decides 3 trials on 96 targets or 1 trial on
   more: targets limit ρ's precision, and averaging trials removes noise that weakens it.
3. **96-target run:** 3–4 setups at most, since 96 targets detect only differences of
   about 0.08–0.1. Per setup at 1 trial, roughly: Fable ~$20, Opus ~$10, Sonnet ~$5
   (Pro); Astra ~$19–65, Sol ~$5–16, Terra ~$2.50–8, DeepSeek Pro ~$1.50–4, DeepSeek
   Flash < $0.50 (OpenRouter); plus ~$1.30 Pro for the judge each. The screen replaces
   the OpenRouter ranges with measured costs.
4. **Confirmation run** on fresh targets, with the measure and setup chosen in 3.
   Chosen 2026-12-14 (owner): **markers** with Terra + Haiku at 3 trials, combined with
   the (c) points by mean rank. Two checks, pass marks set before either is recorded:
   - **IneG** (`ineg-confirm`: the next 33/33/34 targets after `ineg-sample` in the
     same hash order, none shared): the gain over points alone, against people's
     markers + guesses ratio, has a paired 95% interval above zero (**pass**); a gain of
     at least +0.05 whose interval reaches zero is **promising**; anything less fails.
     The targets need (c) points first:
     `rubric.py score ineg-confirm --phase rank --rev 35a52d0` (about 320 Opus calls,
     $12).
   - **Tabletop** (spec `tabletop-terra-haiku`, our 43 tabletop-played prompts): no
     worse than points alone against the outcome (a gain of at least 0). Points already
     reach about +0.57 there, and 43 prompts can't show a gain reliably, so this checks
     that markers doesn't hurt on our own prompts.

   Markers + guesses and markers + confidence are reported beside it, not tested.
5. **Before step 2 relies on it:** scoring the pool (491 prompts) by simulation costs
   about $30 (cheap clue-giver) to $300 (Fable) at 3 trials, on top of the rubric's
   $55. Not needed: the confirmation failed.

**Screen results (2026-12-13).** 16 pairings: every clue-giver in the table above
except Fable, plus Luna (`openai/gpt-6-luna`, OpenRouter)
and Haiku 5.5 as cheap clue-givers, both at high effort; 20 targets, 1 trial. Headline ρ: markers + guesses against people's
markers + guesses ratio. Δ: how much the mean rank of that measure and the (c) points
beats points alone. Points alone have ρ ≈ 0.00 on these 20 targets (about +0.26 on the
96), so Δ here is mostly simulation's own signal.

| Clue-giver | Guesser | Solved | At step 1 | ρ | Δ | $/game | Invalid replies | Lost games |
|---|---|---|---|---|---|---|---|---|
| DeepSeek V4 Pro | Haiku | 90% | 50% | +0.47 [-0.04, +0.84] | +0.24 | 0.013 | 10 | 0 |
| Terra | Haiku | 80% | 60% | +0.46 [+0.04, +0.75] | +0.28 | 0.021 | 0 | 0 |
| DeepSeek V4 Flash | DeepSeek V4 Flash | 70% | 40% | +0.45 [-0.01, +0.82] | +0.22 | 0.014 | 29 | 2 |
| Sol | Haiku | 90% | 75% | +0.43 [-0.02, +0.74] | +0.30 | 0.015 | 0 | 0 |
| Terra | DeepSeek V4 Flash | 75% | 35% | +0.43 [-0.02, +0.77] | +0.23 | 0.021 | 7 | 0 |
| Opus | DeepSeek V4 Flash | 80% | 45% | +0.43 [+0.01, +0.75] | +0.23 | 0.088 | 4 | 0 |
| Astra | DeepSeek V4 Flash | 70% | 40% | +0.42 [-0.02, +0.76] | +0.25 | 0.035 | 3 | 0 |
| Sonnet | DeepSeek V4 Flash | 70% | 40% | +0.41 [-0.05, +0.72] | +0.19 | 0.057 | 11 | 0 |
| Astra | Haiku | 90% | 65% | +0.40 [-0.01, +0.73] | +0.23 | 0.021 | 0 | 0 |
| DeepSeek V4 Flash | Haiku | 90% | 60% | +0.39 [-0.07, +0.75] | +0.19 | 0.009 | 11 | 0 |
| Haiku | DeepSeek V4 Flash | 55% | 35% | +0.39 [-0.04, +0.72] | +0.20 | 0.024 | 10 | 1 |
| Sol | DeepSeek V4 Flash | 85% | 40% | +0.34 [-0.14, +0.69] | +0.20 | 0.035 | 2 | 0 |
| Sonnet | Haiku | 85% | 60% | +0.33 [-0.13, +0.68] | +0.16 | 0.047 | 2 | 0 |
| Luna | Haiku | 80% | 45% | +0.22 [-0.31, +0.67] | +0.15 | 0.015 | 4 | 0 |
| DeepSeek V4 Pro | DeepSeek V4 Flash | 75% | 40% | +0.20 [-0.28, +0.60] | +0.14 | 0.016 | 25 | 1 |
| Haiku | Haiku | 80% | 50% | +0.18 [-0.35, +0.59] | +0.01 | 0.018 | 4 | 0 |
| Luna | DeepSeek V4 Flash | 65% | 25% | +0.16 [-0.32, +0.61] | +0.11 | 0.019 | 10 | 0 |
| Opus | Haiku | 90% | 60% | +0.10 [-0.31, +0.46] | +0.05 | 0.073 | 1 | 0 |

![Scatterplot of the screen setups: ρ against cost per game, Haiku guesser as blue circles and DeepSeek V4 Flash guesser as orange squares. The cheap DeepSeek and OpenAI clue-givers reach ρ +0.4 to +0.47 for $0.01–0.02 a game; Opus and Sonnet cost 3–6 times as much for no more ρ; Luna, Haiku, and DeepSeek V4 Pro with the DeepSeek guesser cluster near +0.2, and Opus with the Haiku guesser is lowest at +0.10.](images/screen-rho-cost.svg)

- Every setup is positive. The brackets are 95% bootstrap intervals over targets; only
  Terra + Haiku and Opus + DeepSeek V4 Flash stay above zero, the next nine reach only
  just below it (−0.01 to −0.07), and the other seven reach −0.13 to −0.35. Every interval is
  about 0.8 wide, so with 20 targets the differences between setups are mostly noise.
- **Claude clue-givers did worse with the Claude guesser:** Opus +0.10 with Haiku
  against +0.43 with the DeepSeek V4 Flash guesser, Sonnet +0.33 against +0.41, Haiku +0.18 against +0.39.
  That fits the earlier finding that Claude guessers read Claude clues people couldn't
  (same-family reading), though 20 targets can't confirm it. The other families showed
  no such pattern.
- The cheapest clue-givers (Luna, Haiku) are among the weakest; DeepSeek V4 Flash is as
  cheap and isn't.
- Steps alone does about as well as markers + guesses.
- Confidence carries little: Sol and Astra rated every game 5, Terra and Luna nearly
  every one, Opus and Haiku nearly always 4; it ran positive for Sonnet and DeepSeek V4 Pro
  and negative for DeepSeek V4 Flash.
- Solved at step 1: 25–75% per setup, so the ceiling isn't a problem. Haiku clue-giving
  for the DeepSeek V4 Flash guesser gave up on 2 games, the only give-ups.
- Reply problems. "Invalid replies" counts replies from either role that the script
  rejected and asked again (with the error), plus calls with no reply (timeouts);
  "Lost games" are games that ended as errors after 3 failed tries. DeepSeek
  clue-givers (V4 Pro and Flash) sometimes put the verdict into the markers list, and
  the DeepSeek V4 Flash guesser sometimes returns a bare list; retries fix most. Terra,
  Sol, and Astra with the Haiku guesser had none. Parsers weren't loosened, so recorded
  games keep replaying.
- Measured clue-giver cost per call: DeepSeek V4 Flash $0.0004, Luna $0.0005, V4 Pro
  $0.0008, Haiku $0.0014, Terra $0.003, Sol $0.004, Astra $0.006–0.007 (at medium
  effort its replies are under 100 tokens), Sonnet $0.012, Opus $0.027. The judge (about $0.0044 a call) is most of a cheap setup's
  cost.
- **Fable isn't covered by the Pro plan.** Every Fable call through `claude -p` failed
  at once with HTTP 429 ("out of usage credits"), with the 5-hour window nearly empty:
  Fable needs paid usage credits. The 60 failures were saved in the private cache, and
  `screen-fable-*` replayed as all errors; on 2026-12-16 they and those two run files
  were removed, so the specs show as never recorded. Since llmemo 0.5.0 an account that
  can't pay raises `InsufficientCredit`, which is never saved and stops the run. Fable
  can still run on OpenRouter
  (`anthropic/claude-fable-5.2`, $8/$40), a new request, for about $5–8.
- **OpenRouter reserves credit for `max_tokens`** at the output price on every request,
  and with no `max_tokens` it reserves for the model's maximum reply. On a small balance
  that fails with HTTP 402 (saved as a failure before llmemo 0.5.0; the 143 saved ones
  were removed on 2026-12-16, and none was in a recorded run). Every OpenRouter clue-giver
  spec now sets `max_tokens` (Sol 16000, Astra 4000; Sol's longest reply was about 2,000
  tokens).

**Trial agreement (2026-12-13).** Six setups, owner's picks from the screen, on the
same 20 targets with 3 trials each, `notation_reminder` and `lenient` on (so trial 1 is
a new request, not the screen game). ρ uses each target's mean over the 3 trials. Trial
agreement is the mean Spearman ρ between two trials' scores: how well one trial's
ranking of the targets repeats.

| Clue-giver | Guesser | Solved | At step 1 | ρ (3-trial mean) | ρ per trial | Trial agreement | Δ | $/game | Invalid replies | Reply warnings | Lost games |
|---|---|---|---|---|---|---|---|---|---|---|---|
| DeepSeek V4 Flash | Haiku | 88% | 45% | +0.38 [-0.10, +0.77] | +0.32 / +0.32 / +0.21 | +0.60 | +0.21 | 0.011 | 7 | 1 | 1 |
| Terra | Haiku | 87% | 70% | +0.37 [-0.07, +0.70] | +0.38 / +0.45 / +0.10 | +0.60 | +0.21 | 0.014 | 1 | 0 | 0 |
| DeepSeek V4 Pro | Haiku | 87% | 45% | +0.28 [-0.21, +0.65] | +0.20 / +0.35 / +0.14 | +0.57 | +0.14 | 0.012 | 6 | 3 | 0 |
| Sol | Haiku | 87% | 65% | +0.28 [-0.18, +0.64] | +0.34 / +0.12 / +0.01 | +0.38 | +0.21 | 0.020 | 1 | 0 | 0 |
| DeepSeek V4 Flash | DeepSeek V4 Flash | 77% | 27% | +0.27 [-0.25, +0.66] | +0.10 / +0.34 / +0.24 | +0.53 | +0.19 | 0.015 | 17 | 24 | 0 |
| Terra | DeepSeek V4 Flash | 83% | 50% | +0.25 [-0.24, +0.62] | +0.40 / +0.12 / +0.20 | +0.67 | +0.12 | 0.018 | 0 | 13 | 0 |

![Scatterplot of the trial-agreement setups: ρ of the 3-trial means against cost per game, Haiku guesser as blue circles and DeepSeek V4 Flash guesser as orange squares. DeepSeek V4 Flash and Terra with the Haiku guesser are highest, near +0.38, at $0.011 and $0.014 a game; the other four sit between +0.25 and +0.28, at $0.012 to $0.020.](images/trial-rho-cost.svg)

- **One trial is noisy.** Within a setup, single trials' ρ differ by up to 0.33 (Sol:
  +0.34, +0.12, +0.01). Trials agree with each other at +0.38 to +0.67, about +0.6
  for most setups; by Spearman–Brown, the mean of 3 trials repeats at about 0.8.
- **The screen's best results regressed.** Every pairing's ρ is lower than in the
  screen (+0.39 to +0.47 there, +0.25 to +0.38 here). Setups were picked partly for a
  lucky single trial, and the reminder changed every request.
- **Models agree with themselves more than with people.** Trial agreement (about
  +0.6) is about twice the ρ with people (about +0.3), so even with the noise averaged
  away, simulated effort tracks people's effort only moderately. People's own ratios
  are noisy too (most targets have 2–4 plays), which caps any ρ.
- **Δ over points is +0.12 to +0.21**, but points have ρ ≈ 0.00 on these 20 targets,
  so this is simulation's own signal; whether it adds to points needs the 96 targets,
  where points reach about +0.26.
- **The reminder and lenient parsing worked.** With the Haiku guesser, invalid replies
  fell to 1–7 per 60 games (screen: 0–11 per 20), and one game was lost in 360. The
  DeepSeek V4 Flash guesser still slips most (13–24 warnings, 17 invalid with the
  DeepSeek clue-giver), mostly bare lists, now accepted.
- **Cost per game $0.011–0.020.** The Sonnet judge is half to three quarters of it
  ($0.007–0.014 a game); clue-givers cost $0.0008 (DeepSeek V4 Flash) to $0.010 (Sol)
  a game.

**96-target run (2026-12-14).** The two best trial setups (owner's picks) on
`ineg-sample`, 3 trials, specs `sample-*`; the report counts 100 targets. ρ is against
people's markers + guesses ratio; on these targets the (c) points alone have +0.31
[+0.11, +0.49]. Δ is the gain of the mean rank of the measure and points over points
alone, with its paired 95% interval.

| Clue-giver + guesser | Solved | At step 1 | Markers + guesses ρ | Δ with points | Markers ρ | Δ with points | Trial agreement | $/game | Invalid replies | Lost games |
|---|---|---|---|---|---|---|---|---|---|---|
| Terra + Haiku | 88% | 65% | +0.41 [+0.24, +0.56] | +0.11 [+0.01, +0.21] | +0.44 [+0.26, +0.58] | +0.12 [+0.03, +0.23] | +0.70 | 0.015 | 5 | 1 |
| DeepSeek V4 Flash + Haiku | 87% | 47% | +0.30 [+0.12, +0.46] | +0.04 [−0.07, +0.15] | +0.34 [+0.17, +0.50] | +0.06 [−0.05, +0.17] | +0.63 | 0.011 | 35 | 3 |

- **Terra + Haiku adds to points.** Markers + guesses reaches +0.41 alone, more than
  points' +0.31, and combined with points it gains +0.11, with an interval just above
  zero. Markers alone does a little better (+0.44, Δ +0.12 [+0.03, +0.23]), and the
  same holds against people's marker ratio (Δ +0.12 to +0.13). These are the best of
  about 24 measure-and-ratio pairs per setup, so the confirmation run must test one
  measure chosen in advance.
- **DeepSeek V4 Flash + Haiku doesn't.** It tracks people about as well as points do
  (+0.30), but adds only +0.04, an interval spanning zero: it seems to rank targets
  much as points do.
- **Terra's confidence carries signal here** (+0.36 against the markers + guesses
  ratio; Δ +0.04 with points, interval from +0.00), unlike in the screen. DeepSeek V4
  Flash's confidence carries none (+0.05).
- **But Terra's confidence mostly repeats the rubric** (checked 2026-12-14 on the 99
  targets with a rating in every trial). Low confidence correlates +0.56 with (c)
  points: both are a model's read of the prompt before any clue. So it adds little to
  points (+0.34 combined against +0.30 alone), while markers, which come from play,
  add +0.12. Alone, its 3-trial mean (+0.34) ties points (+0.30; paired difference
  [−0.11, +0.23]), but it can't replace the rubric:
  - Terra rated 256 games 5 and 43 games 4, nothing lower; in trial 1, 89 of 99
    targets got 5. It flags about a quarter of prompts as less sure and can't rank the
    rest, too coarse to pick Blue, Red, and Black.
  - One rating (trial 1 alone) reaches only +0.19; it needs 3 trials to match points.
  - In the screen, Terra rated nearly every game 5, and confidence carried little.
  - The rubric also checks the gates (pictured elements, base-game duplicates,
    familiarity), records routes, and scores quality.

  It is cheap: three Terra first calls cost about $0.008 a prompt, against about
  $0.11 for the rubric's 3 Opus samples. Markers + confidence reached +0.49, the best
  combination seen, but it was found after many tries, so it counts only if named as
  the confirmation run's measure in advance.
- **Trials repeat better than on 20 targets:** agreement +0.70 (Terra) and +0.63, so
  the 3-trial means repeat at about 0.85.
- **Per-trial ρ:** Terra +0.34 / +0.43 / +0.30, DeepSeek V4 Flash +0.33 / +0.25 / +0.21.
  One trial would have shown Terra at +0.30 to +0.43.
- **Cost:** $4.54 (Terra) and $3.26 (DeepSeek V4 Flash) for 300 games each, the 60
  trial games included, about $0.015 and $0.011 a game. Scoring 491 pool prompts this
  way at 3 trials would cost about $22 with Terra + Haiku.

**Confirmation (2026-12-14): fails.** The official test (markers with Terra + Haiku,
combined with the (c) points) on fresh targets and on our tabletop prompts, with the
pass marks set beforehand (plan step 4).

| Check | Markers ρ | Points ρ | Δ markers + points over points | Verdict |
|---|---|---|---|---|
| IneG, `ineg-confirm` (100 fresh targets, against people's markers + guesses ratio) | +0.23 [+0.01, +0.43] | +0.36 [+0.16, +0.53] | −0.03 [−0.14, +0.07] | **fail** |
| Tabletop (43 prompts, against the outcome) | +0.43 [+0.15, +0.68] | +0.57 [+0.30, +0.78] | +0.00 [−0.13, +0.13] | pass (no worse) |

- **The 96-target gain didn't hold up.** On fresh targets markers ranks targets less
  well than points do and adds nothing to them. The +0.12 on `ineg-sample` was the best
  of many tries, and it shrank to below zero, as such results tend to.
- **No other measure adds either.** Every simulated measure's Δ with points on
  `ineg-confirm` is −0.06 to +0.01, and every interval includes zero. Markers +
  guesses: ρ +0.24, Δ −0.03. Confidence: ρ +0.15, Δ −0.04.
- **Tabletop:** markers does no harm but adds nothing (Δ +0.00). Guesses looked better
  there (Δ +0.06 with the outcome, +0.10 with the rating), but that's another
  after-the-fact pick on 43 prompts, so it doesn't count. Every measure, against the
  outcome (solved in one step < solved < failed < skipped) and the group's difficulty
  rating, with 95% intervals for ρ alone and the gain combined with points:

  | Measure | ρ, outcome | ρ, rating | Δ with points, outcome | Δ with points, rating |
  |---|---|---|---|---|
  | steps | +0.48 [+0.22, +0.70] | +0.60 [+0.36, +0.76] | +0.02 [−0.09, +0.13] | +0.01 [−0.08, +0.08] |
  | **markers** (official) | +0.43 [+0.15, +0.68] | +0.58 [+0.33, +0.76] | +0.00 [−0.13, +0.13] | +0.05 [−0.06, +0.18] |
  | guesses | +0.55 [+0.29, +0.75] | +0.68 [+0.47, +0.82] | +0.06 [−0.05, +0.20] | +0.10 [−0.02, +0.26] |
  | markers + guesses | +0.47 [+0.18, +0.71] | +0.62 [+0.38, +0.78] | +0.03 [−0.09, +0.17] | +0.09 [−0.04, +0.24] |
  | unsolved | +0.34 [+0.09, +0.56] | +0.44 [+0.22, +0.63] | −0.01 [−0.03, +0.00] | −0.01 [−0.04, +0.01] |
  | low confidence | +0.47 [+0.23, +0.66] | +0.56 [+0.34, +0.71] | +0.01 [−0.01, +0.04] | +0.01 [−0.00, +0.04] |
  | rubric points | +0.57 [+0.30, +0.78] | +0.54 [+0.27, +0.75] | – | – |

  Unlike on IneG, every simulated measure tracks our games: markers ρ +0.43 with the
  outcome and +0.58 with the rating, near points (+0.57, +0.54). They just overlap
  with points, so combining gains little. The run: 129 games (43 prompts × 3 trials),
  87% solved, 81% of those at step 1, no invalid replies or lost games, $0.014 a game.
  Full tables: `sim-playtests/runs/tabletop-terra-haiku.md`.
- **The runs themselves were clean:** trial agreement +0.72, 2 invalid replies and no
  lost games in 300 IneG games. Simulation is consistent; it just doesn't rank prompts
  like people beyond what the rubric already does.
- **Conclusion:** simulation isn't used to score prompts. The 2026-11-24 decision
  (simulated guessers don't re-rank prompts) stands. Cost of the confirmation: $1.85
  (tabletop), $11.37 (rubric points on `ineg-confirm`), $4.33 (simulation),
  API-equivalent; $2.48 of it was OpenRouter credit.

**How it's set up** (built 2026-12-13):

- **Spec settings** (`tools/simplay.py`): `prompt_set = "ineg-trial"` (or
  `ineg-sample`, `ineg`) plays an IneG set instead of `prompts`; `skip = false` drops
  the skip option from the clue-giver's reply format and the sentence allowing it from
  its instructions (the confidence rating stays); `[clue_giver]` can use
  `backend = "openrouter"`, with `timeout_s` for the whole-call limit (default 60 s;
  the screen specs use 300 s for reasoning clue-givers).
- **Private routing, like `rubric.py`.** IneG specs live in
  `private/ineg-concept/sim/specs/`; `simplay.py` finds a spec in either folder, and a
  private spec uses `private/ineg-concept/cache/` and writes its runs to
  `private/ineg-concept/sim/runs/`. A spec with `prompt_set` must be private. Spec
  IDs, labels, and tags reach the committed ledger, so they never name a target.
  `simplay.py all` replays private runs too when `private/` is there.
- **Notation reminder and lenient parsing** (built 2026-12-13, after the screen; spec
  settings, off by default, so the screen runs replay unchanged).
  `notation_reminder = true` adds a point to the clue-giver's instructions after "Codes
  only": lines hold notation only, the Yes or No goes in `verdict`, a pawn is removed
  with `-?g` or `-!r` (no code), and a group cleared with `-r all` (no pawn sign). It
  changes the request, so every call is new. `lenient = true` accepts the slips the
  screen saw most instead of asking again: a verdict repeated as a line (dropped),
  `-!k all` (read as `-k all`), `-!y C3` when that pawn is on C3 (read as `-!y`), and a
  guesser's bare list of guesses. Each accepted slip is a **reply warning**, kept per
  game and counted in the report next to invalid replies; anything else is still
  invalid and retried. In the screen, these slips were about 60 of 75 invalid replies
  in the four DeepSeek setups, and the first errors of all 4 lost games.
- **Specs:** `screen-<clue-giver>-<guesser>` for the 16 screen pairings
  (clue-givers `fable`, `opus`, `sonnet`, `astra`, `sol`, `terra`, `dspro`, `dsflash`;
  guessers `haiku`, `dsflash`), identical except for the models. `trial-<clue-giver>-<guesser>`
  for trial agreement: the same settings with 3 trials, `notation_reminder`, and
  `lenient`. `sample-*` (the 96-target run) and `confirm-terra-haiku` are the same
  settings on `ineg-sample` and `ineg-confirm`. The public `tabletop-terra-haiku`
  (in `sim-playtests/specs/`) plays our tabletop prompts with them.
- **Against tabletop play** (built 2026-12-14): a model-clues spec on our prompts with
  `against_tabletop = true` (every prompt needs a tabletop game) adds a section to its
  run's Markdown: each measure's ρ with the outcome (solved in one step < solved <
  failed < skipped) and the group's difficulty rating, alone and combined with the (c)
  points on `played`.
- **Usage per role:** each game's usage now has calls and cost per role, so a run
  gives per-call costs by model and role for later estimates.
- **Report** (`tools/sim_ineg.py`): every IneG run's Markdown gets an "Against
  people" section: each measure's ρ with each of people's effort ratios, alone and
  combined with the (c) points (from the rubric run on `ineg-sample`, or on
  `ineg-confirm` for that set), with bootstrap intervals over targets. Both sections
  start with the **official test** line: markers combined with points against the
  people's measure named in the pass mark, its gain with the paired interval, and the
  verdict; the report has it as an "Official Δ" column.
  `uv run python tools/sim_ineg.py report screen` writes a table across the runs
  (`private/ineg-concept/sim/reports/screen.md`): solve rates, solved at step 1, give-ups,
  errors, invalid replies, reply warnings, cost per game and per clue-giver call, and
  the headline ρ (markers + guesses against people's markers + guesses ratio). With
  several trials, ρ uses each target's mean over them, and two more columns show each
  trial's ρ alone and the trial agreement (mean ρ between two trials' scores). It also draws a
  scatterplot of that ρ against cost per game (`<prefix>-rho-cost.svg`, next to the
  report; cost on a log scale, or linear with `--linear-cost`), with only model names
  and aggregates in it, so `--figure
  docs/images/<prefix>-rho-cost.svg` copies it into the docs. Committed findings are
  aggregates only, in [prompt-pipeline.md](prompt-pipeline.md#ineg-calibrations) and
  here.
- **People's effort** (`tools/outcomes.py`) now also has the marker ratio and the
  markers + guesses ratio per target, next to the guess and step ratios.
- **To record the screen** (after the estimate is approved), each spec in turn:
  `LLMEMO_MODE=record uv run python tools/simplay.py run screen-opus-haiku …`.
  Run each clue-giver's `haiku` spec before its `dsflash` one, so the shared first
  clue-giver call replays. Then commit and push `private/` and commit `llm-spend/`.

**Not planned: model guesser on people's clues.** Replaying IneG rounds' human clues
to a model guesser would show whether models *read* clues like people, but that isn't
needed to score prompts, and our unplayed prompts have no human clues. It's worth
running only if the full run fails and we want to know whether the guesser or the
clue-giver is to blame. If so, ask the guesser at each logged step separately, with
people's earlier guesses as history: a solved log stops at the step people solved it,
so replaying a whole round would correlate model and human steps by construction.

## Backends

Both are llmemo's built-in backends. Requests need full model IDs (llmemo rejects
aliases such as `sonnet`).

- **Now: the owner's Claude subscription** through `claude -p` (llmemo's `ClaudeCli`).
  The plan is Pro, which has the smallest usage limits, shared with interactive use.
  The CLI reports an API-equivalent cost, which counts toward llmemo's spending limit
  and ledger, so it's the measure of usage. Estimate: about 100k input tokens per game,
  mostly cached; measure it in the phase 1 dry run. Use Sonnet as clue-giver and Haiku
  or Sonnet as guesser; Opus drains the limits fast. The CLI can't set temperature, so
  variety comes from repeats.
  - **Usage limit:** when the limit refuses a call, llmemo raises `UsageLimitReached`
    (never cached). `simplay.py run` stops, writes nothing for that spec, and prints when
    the limit resets. Rerun the same command after that; calls already recorded replay.
  - **Long recordings in a Codespace:** a 3-sample rubric run of both sets takes about
    30 minutes, and a Codespace stops after its idle timeout (30 minutes by default),
    which counts only the user's typing, not output. Consider raising the timeout (GitHub
    Settings → Codespaces → Default idle timeout; it applies to
    codespaces created afterward) or type in the terminal during the run. On
    2026-12-10 a `rubric.py` run that hit the usage limit seemed not to exit before the
    codespace stopped; if a stopped run hangs, check for calls still in flight.
    If a codespace does shut down during a run, completed calls are cached, and the
    run can be resumed after restarting the codespace.
  - **Usage readings:** when a run records, `simplay.py` and `rubric.py` write two
    `subscription-usage` rows to the ledger (llmemo's `ClaudeCli.record_usage`, a tiny
    Haiku probe of about $0.0002): one just before the run's first backend call and one
    at the end, with the source `simplay <spec>` or `rubric <run>` plus `start` or
    `end`. Each holds every limit window's utilization (whole percentage points) and
    reset time, so the change across a run, divided by the run's cost, gives "% of
    usage per $". The readings cover the whole account, so other use at the same time
    counts too. A run that only replays takes no readings.
  - **Current rates:** run `uv run llmemo limits`. From the ledger's readings and
    calls, it prints each window's % per $1 API-equivalent (with a range from the
    whole-point readings), a full window in API $, the latest reading, and about how
    many API $ are left now. It pairs readings within each run by default, so
    interactive use between runs doesn't count. On 2026-12-02 (10 spans, $19.91): the
    5-hour window **3.37% per $1** (3.36–3.59), about **$30** per window; the week
    **0.35% per $1** (0.34–0.56), about **$284** per week, still a wide range since
    only a few weekly points have moved. Pro has a 5-hour and a weekly window, no daily
    one. Quote the command's current figures in estimates; the numbers here are only a
    snapshot.
  - **Speed:** the smoke call (Haiku, structured output) took 14 s. Structured output
    costs the CLI an extra turn. A game of about 12 calls may take a few minutes, so run
    games in parallel with `Cache.acall`, and compare plain-text replies if that's too
    slow.
- **OpenRouter for non-Claude guessers** (llmemo's `OpenRouter`), added 2026-11-23
  after Claude guessers proved too easy. A spec's `[guesser]` sets
  `backend = "openrouter"` with an OpenRouter model ID; `effort` becomes OpenRouter's
  reasoning effort (`"none"` turns reasoning off), and `max_tokens` caps the reply.
  The first attempt showed why both matter: at "low" effort, gemma often reasoned
  until it hit `max_tokens`, and with a two-field reply (`guesses`, `pass`) it often
  got stuck writing blank space after the guesses. Guesser replies now have only
  `guesses`; an empty list is a pass. No model guesser had ever passed.
  The request carries the same system text and prompt as a Claude guesser, with a
  JSON-schema `response_format`. The judge and clue-giver stay on Claude. Calls spend
  the owner's OpenRouter credit; the key is in `OPENROUTER_API_KEY`, a Codespaces
  secret. The `calibrate-or-*` specs try five cheap models from different families
  (OpenAI, Google, Meta, Mistral, DeepSeek) on the 44 human-guessed games.

## Storing results

Results are committed to the repo as llmemo's cache of LLM calls: each raw reply is
stored under a hash of everything sent. Logs and summaries are generated from the
cache. Reruns after a bug fix or a tweak are free wherever a call's inputs haven't
changed.

- `sim-playtests/cache/`: the llmemo cache. Commit it.
- `llm-spend/<branch>/<developer>.jsonl`: llmemo's spending ledger, one row per paid
  call (subscription calls at their API-equivalent cost). Commit it with the entries it
  paid for.
- `sim-playtests/specs/<id>.toml`: a run's settings (mode, prompts, trials, models,
  effort, caps, spend limit). Write one per run; change settings by making a new spec,
  so recorded runs stay reproducible.
- `sim-playtests/runs/<id>.json` and `<id>.md`: written by
  `uv run python tools/simplay.py run <id>`. The JSON has the settings, every game, usage
  per game, and the cache entries used (collected with llmemo's `on_entry_used` hook,
  for pruning). The Markdown has a summary table, usage, and each game in playtest
  notation with the clue-giver's private plans. `simplay.py all` (part of
  `tools/run_all.py`) replays every spec that has a recorded run.
  `uv run python tools/illustrate_logs.py` (also in `run_all.py`) writes a copy with
  icon pictures to `output/illustrated/sim-playtests/`.
- `uv run python tools/simplay.py preview <id> <prompt>` prints the requests a game
  starts with, without calling a model.

Notes:

- Every script and test that calls a model sets `mode="replay"` in code, so a cache
  miss raises `CacheMiss` instead of calling the model. To record, set
  `LLMEMO_MODE=record` on that one command (e.g. `LLMEMO_MODE=record uv run pytest -m llm`);
  never export it in a shell profile. Always set a `spend_limit`. Tests that use the
  cache are marked `@pytest.mark.llm`.
- Editing [board-icons.md](board-icons.md) or [pictured-elements.md](pictured-elements.md)
  changes every call's input, so it invalidates the whole cache. Finish the
  pictured-elements re-banding before calibrating.
- `sim-playtests/` contains answers. A guessing agent must not read it (see CLAUDE.md and
  [playtesting.md](playtesting.md)).

## Phases

1. **Build the harness** on llmemo with the subscription backend and both modes.
   Dry-run 2–3 prompts to measure usage and speed.
2. **Calibrate** on the ~22 human-tested prompts, 3 runs each. Tune the guess cap,
   models, effort, and round cap. Record the findings here.
3. **(Optional) Add OpenRouter guessers** and compare.
4. **If calibrated, use it in card reassembly** (README Next steps): re-rank a
   shortlist per band. The whole pool (about 2,300 games) is too much for Pro. Not
   calibrated: see the outcome at the top.
5. **Record decisions** in the README and update Next steps.
