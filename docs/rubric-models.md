# Other models on the rubric (plan, 2026-12-17)

**Progress (2026-12-25).** Owner's calls: no Fable, a $20 OpenRouter budget for stages
0–1, batch for the OpenRouter models, Sonnet at low effort on `ineg-trial` only, and
stage 2 only within $2. Stages 0 and 1 are done: the smoke test on `pilot`
([health](../rubric/compare/models-pilot-35a52d0.md)), `ineg-trial`
([report](../rubric/compare/models-ineg-trial-35a52d0.md); its ρ are noise), and the
first look, all 11 models but Sonnet at 1 sample on `ineg-sample` with Opus's sample 4
([report](../rubric/compare/models-ineg-sample-35a52d0.md)), about $9.80 OpenRouter.
Against Opus at 3 samples (ρ +0.21): no model gains +0.05 combined with Opus (best
Hydrogen +0.04, Astra +0.03, every interval reaching zero), and Opus's sample 4 adds
nothing. Alone, Hydrogen (+0.27), Astra (+0.23), and Argon (+0.20) reach the screen's
+0.20; Hydrogen and Astra cost under $0.02 a prompt. Luna (−0.12), Sol, Flash Lite, and
Gemma are weak.

Stage 2a, within the owner's $2: DeepSeek V4.1 Flash had reached +0.26 on `ineg-sample`
but lost 25 targets, 82 replies spending all 8,000 tokens on reasoning and 42 batch
calls refused (HTTP 403). With 16,000 tokens (`deepseek-flash-16k`) on all 433
`ineg-explore` targets ($0.59) every target got a valid reply, and ρ alone fell to
+0.13 [+0.04, +0.22] ([report](../rubric/compare/models-ineg-explore-35a52d0.md)); on
the 100 `ineg-sample` targets it is +0.04, so the earlier +0.26 came from the targets it
lost. It doesn't reach the screen's +0.20. Hydrogen and Astra on `ineg-explore` (about
$9.60) and 2b (more samples) were not run.

**Batches:** one batch can take a day to come back, and the collector only runs while
the codespace is up. Send all of a run's prompts at once (`--concurrency` above the
number of prompts) and rerun the same command to collect: finished calls replay and
pending batches are collected, never paid twice.

**Status: ended (owner, 2026-12-26).** No model improved on Opus, and DeepSeek V4.1
Flash failed as a cheap screen. Hydrogen and Astra weren't tested further as screens and
aren't used for now: they cost OpenRouter credit, while Opus runs on the subscription.
The rank phase stays Opus at high effort alone; stages 2b–4 weren't run. See the
README's Decisions (2026-12-26). Back to [README](../README.md).

**The question.** Every rank-phase score so far comes from Opus 5.5 at high effort.
Do models from other families (OpenAI, Google), alone or combined with Opus, score the
live rubric (c) (`35a52d0`) better or more cheaply? Two goals, each tested on its own:

1. **Improve on the rubric:** a model that, combined with Opus's points or in their
   place, ranks prompts closer to people's effort than Opus alone.
2. **A cheap screen:** a model good enough alone to sort new candidates before Opus
   ranks them. The old screen (Sonnet at low effort, a shorter request) failed at this
   (ρ +0.04 with guesses on IneG), and embeddings did too (best ρ +0.18). Either the
   model or the shortened request may have been at fault, so the screen candidates
   here answer the full rank request.

The design follows the embedding and simulation checks
([embedding-similarity.md](embedding-similarity.md),
[simulated-playtesting.md](simulated-playtesting.md#checking-against-ineg-plan-2026-12-13)):
explore on one set of targets, pick at most two finalists per goal, and confirm them
once on targets the exploration never touched, with pass marks set first. To keep the
cost down, every new model starts at **one sample per prompt**, and more samples or
more targets are recorded only for models that look promising.

**What's fixed.** The rubric text and the board reference stay at `35a52d0`, and the
phase instructions (`tools/rubric_prompts/rank.md`) don't change, so every model gets
the same system text and message and the existing Opus runs keep replaying. Code still
computes the points, the level (with the cuts of 2026-12-16), and the gates from the
reply. Only the model changes.

## Rules this plan keeps

- **IneG** ([rules](prompt-pipeline.md#the-inegconcept-dataset)): rubric requests
  carrying IneG targets may go to the OpenAI and Google models below through
  OpenRouter, with no provider restriction (owner, 2026-12-17). They are cached in the
  private cache only, and committed reports give statistics only, with no target named.
- **Tabletop prompts held out.** The 91 `played` prompts (55 tabletop) are scored by
  new models only in the confirmation (stage 4). The setup's smoke test runs on
  `pilot` (5 of them), but only reply validity, tokens, and cost are read; their scores
  aren't looked at until stage 4.
- **`ineg-confirm` stays unread** until stage 4. It was used to confirm the simulation
  and the formula, but nothing has been chosen on it, so it is still a fair test.
- **Every call goes through llmemo**, in replay mode except one recording command at a
  time, with a `spend_limit`. Before each recording step, show the estimate (calls by
  model, cost, Pro shares from `uv run llmemo limits`) and wait for approval.
- **OpenRouter requests set `max_tokens`** (OpenRouter reserves credit for it) and a
  whole-call time limit long enough for a rubric reply (the simulation's 60 s is too
  short for high effort; setup measures it).
- **Batch (proposed).** OpenRouter calls go through `llmemo.OpenRouterBatch` (llmemo
  0.6.0): the same requests and cache entries as normal calls, billed at about half
  price, with replies in minutes to hours (up to 96 on Google Vertex). Each call is a
  batch of one; a run stopped partway resumes its batches within 30 days instead of
  paying again. Gemma 4 31B has no batch endpoint and runs normally. Batch doesn't
  apply to the Claude CLI models (Opus, Haiku, Sonnet).

## Models

One setting per model, to keep the grid small (routine choices; the owner can change
them). Per-call costs are estimates for a rubric request: about 6,200 tokens of system
text, and 1,000–3,000 output tokens with reasoning (Opus at high effort: 1,400). The
low end assumes cached input and short reasoning, the high end neither. The smoke test
replaces them with measured costs.

### For improvement (strong models)

| Model | OpenRouter ID | Price per M (in / out) | Effort | Est. per call | Why |
|---|---|---|---|---|---|
| Opus 5.5 (baseline) | Claude CLI, `claude-opus-5-5` | Pro plan | high | $0.037 measured | The live rank phase (3 samples) |
| Opus 5.5, more samples (control) | same | Pro plan | high | $0.037 | Tells a second model's gain apart from just averaging more samples |
| GPT-6.3 Astra | `openai/gpt-6.3-astra` | $8 / $40 | medium | $0.04–0.17 | OpenAI's flagship. Medium effort, since high would roughly double the cost |
| GPT-6.2 Sol | `openai/gpt-6.2-sol` | $2 / $10 | high | $0.02–0.04 | OpenAI's mid-high tier. As a simulation clue-giver it read the board well and replied cleanly |
| Gemini 4 Argon | `google/gemini-4-argon` | $4 / $20 | high | $0.03–0.09 | Google's flagship reasoning model |
| Gemini 4 Hydrogen | `google/gemini-4-hydrogen` | $1.5 / $7.5 | high | $0.01–0.03 | Google's efficient Gemini 4 model, priced like Sol |
| *Optional:* Fable 5.2 | `anthropic/claude-fable-5.2` | $8 / $40 | high | $0.06–0.17 | Anthropic's top model; not covered by the Pro plan, so OpenRouter only |

### For the screen (cheap models)

| Model | Backend and ID | Price per M (in / out) | Effort | Est. per call |
|---|---|---|---|---|
| GPT-6 Luna | OpenRouter, `openai/gpt-6-luna` | $0.10 / $0.50 | medium | $0.001–0.002 |
| GPT-6.1 Terra | OpenRouter, `openai/gpt-6.1-terra` | $1 / $5 | medium | $0.005–0.016 |
| Gemini 3.5 Flash Lite | OpenRouter, `google/gemini-3.5-flash-lite` | $0.30 / $2.50 | medium | $0.004–0.007 |
| Gemini 3.8 Flash | OpenRouter, `google/gemini-3.8-flash` | $0.83 / $4.13 | medium | $0.005–0.013 |
| Gemma 4 31B | OpenRouter, `google/gemma-4-31b-it` | $0.20 / $0.40 | reasoning on | about $0.002 |
| DeepSeek V4.1 Flash | OpenRouter, `deepseek/deepseek-v4.1-flash` | $0.05 / $0.48 | medium | about $0.001 |
| Haiku 5.5 | Claude CLI, `claude-haiku-5-5` | Pro plan | low | $0.002–0.004 |
| Sonnet 5.5 | Claude CLI, `claude-sonnet-5-5` | Pro plan | low | about $0.01 (the old screen measured $0.0099) |

Sonnet at low effort on the full request is the bridge to the old screen: if it does
well here, the old screen failed because of its shorter request, not the model. A
screen model's cost per prompt is its cost per call times its samples; Opus's rank
phase costs about $0.11 a prompt (3 samples, API-equivalent).

Any model from either list can be combined with any other in the analysis; the lists
only say which goal each model is mainly for.

## Sets

| Set | Targets | Used for |
|---|---|---|
| `pilot` | 5 of our played prompts | Setup's smoke test: valid replies, tokens, cost |
| `ineg-sample` | 100 IneG targets played at least twice; Opus (c) scored | Stages 1 and 2 |
| `ineg-explore` (new) | the 433 IneG targets outside `ineg-confirm`, `ineg-sample` among them | Stage 2a, screen candidates only (no Opus scores needed for ρ alone) |
| `ineg-confirm` | 100 fresh IneG targets; Opus (c) scored | Stage 4 only |
| `played` | 91 prompts with human guessers, 55 of them tabletop; Opus (c) scored | Stage 4 only |
| `pool` | 586 unplayed prompts | Stage 4b, after the pool is scored (README next step 1) |

Effort is the IneG effort table as in the earlier checks. The headline measure is ρ
with the mean of the guess and step ratios; the markers + guesses ratio is reported
beside it. Tabletop: the outcome and the group's difficulty rating.

## Measures

For each model and each combination, on the same targets:

- **ρ of points with effort**, alone, overall and within bands, with 95% bootstrap
  intervals.
- **Δ over Opus**: the paired difference from Opus (c) at 3 samples (the live setup)
  and from Opus with as many samples as the combination has in all (the control), with
  the same 2,000 resamples for every entry, as in `rubric.py compare`.
- **Combinations**: Opus's 3 samples plus the other model's samples, by the mean rank
  of the two models' points, as in the simulation check (official); the mean of all
  samples' points pooled across models reported beside it; and all strong models
  together.
- **Agreement**: ρ between models' points. Two models that agree at +0.9 have little to
  add to each other.
- **Repeatability** (models with 3 samples only): single-sample reliability (Opus (c):
  0.81).
- **Level bias** against the designers' band (Opus (c) runs easy), and how often each
  gate fails.
- **Reply health and cost**: invalid replies, retries, lost prompts, tokens (cached
  input included), cost per call, time per call.
- **Screen only:** the keep rate. When the screen drops its hardest third, what share
  of the prompts Opus rates easy or medium does it keep?

## Stages

Each stage ends with a short write-up in this doc and a pause for the owner.

**0. Setup (code, no spending until the smoke test).**

- `tools/rubric.py`: a model table (short name, backend, ID, effort, `max_tokens`,
  time limit, batch or not) and `score --model <name>`. Batched models run with many
  calls in flight (each waits minutes or more), not the 3 at a time used now. Opus's run names stay as they are
  (`<set>-rank-<rev>`), so existing runs keep replaying; other models' runs are named
  `<set>-rank-<rev>-<model>`, since run names were keyed by docs revision only.
  OpenRouter requests carry the same system text and message, built like
  `simplay.openrouter_request` (the schema loosened the same way, with replies outside
  it rejected and retried), ideally from one shared helper. A new set `ineg-explore`.
  `rubric.py all` replays every model's runs.
- A report that compares runs across models and combinations, extending `rubric.py
  compare` (which compares docs revisions today) to take a run's model and sample count,
  and combinations such as `opus+sol`. IneG sections give statistics only.
- Tests for the request builder and run names, and replays of one recorded entry per
  backend (marked `llm`); `uv run mypy` and `tools/run_all.py` pass.
- **Smoke test:** `pilot`, 1 sample, every model in both lists (about 65 calls).
  Checks structured replies on each provider, grid codes, tokens, the time limit, and
  real per-call costs, including how much input is cached. Through batch it also shows
  how long a batch takes and whether OpenRouter's unpublished batch rate limits (`429`
  at submit, logged as warnings) get in the way. The estimates for the later
  stages are redone from these figures before stage 1. Under $2 OpenRouter, about $0.07
  Pro.

**1. First look: every model, 1 sample, `ineg-sample`.** The 8 cheap and 4 strong
models (5 with Fable), 100 targets each (1,200–1,300 calls), plus Opus's sample 4 (100
calls, the control for Opus + one sample of another model). Report each model's ρ
alone, agreement with Opus, keep rate, reply health, and cost, and for every model the
Δ of Opus (3 samples) + that model (1 sample) over Opus at 3 and at 4 samples.

One sample on 100 targets is a first look, not a ranking: ρ's standard error is about
0.1 and a paired Δ's about 0.05, so it separates clearly weak models from possible ones
but not close ones. Fewer targets wouldn't help: on the 20 of `ineg-trial` ρ's
standard error is about 0.22, so they show reply health and cost, which the smoke test
already does, and almost nothing about effort. Every call made here replays as sample 1
if a model goes on to 3 samples.

About $12–37 OpenRouter ($4–17 of it Astra; $18–54 with Fable) and $5 Pro.

**2. Follow-up (each step optional; the owner picks from the first look).**

- **2a. Screen.** Up to 3 cheap models, and their best pair combined, on the other 333
  `ineg-explore` targets at 1 sample. With 433 targets ρ's standard error is about
  0.05. About $1–12 OpenRouter, or up to $3.30 Pro if a Claude model is among them.
- **2b. Improvement.** For a strong model whose first-look Δ is promising but within the
  noise, samples 2–3 on `ineg-sample` (sample 1 replays) and Opus's samples 5–6 as the
  control. About $2–34 OpenRouter per model, depending on the model, and $7.40 Pro once.

**3. Choose finalists.** At most two per goal, written into this doc before stage 4.

- **Improvement:** a setup is Opus (3 samples) plus another model (1 or 3 samples), or
  another model alone. Chosen by Δ over Opus at 3 samples on `ineg-sample`, and only
  setups that also beat Opus with the same number of samples in all (4 or 6); otherwise
  more Opus samples are the cheaper way to the same gain, on the Pro plan. Opus with
  more samples is itself eligible as a finalist if it beats 3 samples. With about 10
  entries on 100 targets, the best will look about 0.1 better than it is.
- **Screen:** chosen by ρ alone on `ineg-explore` (or `ineg-sample` if 2a is skipped),
  among candidates at no more than $0.02 a prompt. About 0.05 of selection optimism on
  433 targets, 0.1 on 100.

**Pass marks (set by the owner, 2026-12-17).**

- **Improvement** (could replace or join Opus in the rank phase): on `ineg-confirm`,
  the finalist's gain over Opus at 3 samples, averaged over the guess and step ratios,
  is at least +0.05 with a paired 95% interval above zero. At least +0.05 with an
  interval reaching zero is *promising*. On the tabletop prompts it is no more than
  0.05 below Opus against the outcome and against the group's rating. The same marks as
  the formula and embedding tests.
- **Screen** (sorts candidates before the rank phase): on `ineg-confirm`, ρ alone at
  least +0.20 against the mean of the guess and step ratios, with its interval above
  zero; positive against the group's rating on the tabletop prompts; and at most $0.02
  a prompt (a fifth of the rank phase). The same ρ mark as the embedding filter. The
  keep rate is reported, not a mark.

**4. Confirm.** Score the finalists once on `ineg-confirm` and `played` (191 prompts),
at the samples they were chosen with, and report against the pass marks here and in
[prompt-pipeline.md](prompt-pipeline.md#ineg-calibrations); the decision goes in the
README. An improvement finalist costs about $2–33 OpenRouter at 1 sample and $6–100 at
3 (Astra highest); Opus's extra samples on both sets, for the control beside it, about
$7 Pro per sample. A screen finalist costs about $0.20–3.

**4b. Screen agreement on the pool (after README next step 1).** Once Opus has scored
the pool, a passing screen finalist scores it too (586 prompts, 1 sample, about
$1–10). Reported, not a pass mark: ρ with Opus's points, the keep rate, and the share
of Opus's gate failures (G1–G3, G6) the screen also flags. IneG targets rarely fail
gates, so this is the only check on the screen's gates.

**5. If a finalist passes.** *Improvement:* score the pool with the added model as
well, at its sample count (586 calls at 1 sample, about $6–100 depending on the model;
three times that at 3), and use the combined points in round selection. *Screen:* use
it to sort the candidates of the generation pipeline
([backlog](prompt-pipeline.md#backlog)) before the rank phase. Neither changes the
rubric text, so nothing is re-recorded.

## Costs

Rough, before the smoke test gives measured figures; an estimate is shown before each
recording step. *Batch* halves the OpenRouter figures (prompt-cache prices under batch
vary by model, so the halving is approximate); the Pro column is the same either way.

| Stage | OpenRouter, normal | OpenRouter, batch | Pro (API-equivalent) |
|---|---|---|---|
| 0. Smoke test | under $2 | under $1 | $0.07 |
| 1. First look | $12–37 (Astra $4–17; $18–54 with Fable) | $6–19 (Astra $2–9; $9–27 with Fable) | $5 |
| 2a. Screen follow-up (optional) | $1–12 | $0.50–6 | up to $3.30 |
| 2b. Improvement follow-up (optional, per model) | $2–34 | $1–17 | $7.40 once |
| 4. Confirmation, improvement finalist at 1 sample | $2–33 | $1–17 | $7 |
| 4. Confirmation, screen finalist | $0.20–3 | $0.10–1.50 | — |
| 4b. Pool agreement | $1–10 | $0.50–5 | — |

The shortest path (smoke test, first look, one confirmation of each kind) comes to
about $16–75 OpenRouter at normal prices and $8–38 through batch, plus $12 Pro, against
$45–220 for the 3-sample version of this plan at normal prices. Stages 0 and 1 alone,
which give a feel for every model, are about $14–39, or $7–20 through batch.

**Other ways to spend less**, besides fewer samples:

- **Caching.** The system text is the same in every request, so OpenAI and Gemini
  cache it after the first call; the high ends above assume no caching. Running each
  model's calls with few in flight at once makes cache hits likelier. The smoke test
  measures the cached share.
- **Lower effort** for Astra and Argon (low instead of medium or high) would cut their
  reasoning tokens, which are most of the cost, at some risk to their scores.
- **Flex tier (not used; owner, 2026-12-17).** `"service_tier": "flex"` in the
  request body asks for a normal call at lower priority and a lower price. llmemo sends the body as given, so it needs
  no llmemo change (it does change the cache key, so it's chosen per model before
  recording). On 2026-12-17 flex was offered for Hydrogen, Luna, Terra, Flash Lite, and
  3.8 Flash at about half price, but not for Astra, Sol, Argon, or Fable (DeepSeek's
  flex isn't cheaper). It saves about $2–3 of the first look. Flex can refuse a call
  when it has no capacity, so the smoke test should check how often that happens.
- **Batch prices.** OpenRouter's Batch API runs requests at about half price, with
  results within 24 hours (usually minutes), and covers the expensive models too
  (Astra, Sol, Argon, Fable). llmemo 0.6.0 supports it (`OpenRouterBatch`; this repo
  upgraded on 2026-12-18), and the batch column above assumes it. The cost is waiting:
  a run takes minutes to hours instead of seconds.
- **Fewer strong models.** Astra is the most expensive by far; Argon next. Keeping one
  strong model per family (Sol and Hydrogen, the cheap ones) would bring the first look
  to about $5–11, but loses the flagships, which are the likeliest to add something.

The trial can run beside scoring the pool (README next step 1, 28% of the week), since
most of it is on OpenRouter.

## Owner's calls

1. **Models and budget:** the two lists above, with or without Fable, and Astra at
   medium effort; an OpenRouter budget for stages 0 and 1.
2. **Batch:** send every OpenRouter call through the Batch API (about half price,
   replies in minutes to hours), or only some models.
