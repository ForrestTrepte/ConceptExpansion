# Embedding similarity to the board (2026-12-16 to 2026-12-17)

**Status: ended after stage 2 (owner, 2026-12-17).** No finalists were chosen, and
stages 3–5 weren't run. Embeddings aren't used to score or filter prompts. The plan
below is kept as the record of what was tried.

**Conclusion.** Embedding spaces see which icons a clue-giver reaches for, but not how
hard a prompt will be. In stage 1 every model's best variant put about 59% of people's
first-step icons in its top 10, against 36% for icon popularity. In stage 2 the best
of 36 measures built on that closeness reached only ρ +0.18 with people's effort on
433 IneG targets, below the designers' band (+0.21). None added more than +0.03 to the
rubric's points, and both goals' pass marks needed +0.05 or ρ +0.20 on fresh targets,
after about 0.1 of selection optimism. The likely reason: a prompt's distance from
the icons misses how people actually solve it. Famous names match no icon yet are
often easy from a category, and some everyday objects with an obvious icon still take
long. All three stages cost $0.33. Back to [README](../README.md).

**The question.** Can embeddings tell how clueable a prompt is, from how close it sits
to the board's icons? Two goals, each tested on its own:

1. **Improve on the rubric:** a measure that adds to the rubric's points.
2. **A cheap filter:** a measure good enough alone to sort new candidates before the
   rubric scores them. The cheap rubric screen failed at this (Sonnet screen ρ +0.04
   with guesses on IneG); embeddings cost a fraction of a cent per prompt.

The design follows the simulation check
([simulated-playtesting.md](simulated-playtesting.md#checking-against-ineg-plan-2026-12-13)):
explore many variants on one set of targets, pick at most two, and confirm them on
targets the exploration never touched, with pass marks set first.

## Rules this plan keeps

- **IneG** ([rules](prompt-pipeline.md#the-inegconcept-dataset)): IneG targets are
  embedded only into the private cache, and compared only with the **board**, never
  with each other or with our prompts. No measure may be fit on raw IneG embeddings
  (for example a regression from a target's vector to its effort): that would score
  our prompts by their likeness to base-game prompts. Fitting a few weights on
  board-derived measures is allowed, as with the rubric's formula. Committed reports
  give statistics only, with no IneG target named. The owner approved sending IneG
  targets to the embedding models below and to the gloss model (2026-12-16).
- **Tabletop prompts held out.** Our 55 tabletop prompts' outcomes and ratings are
  used only in the confirmation (stage 4). Stage 1 may use our logs' icons, since that
  doesn't look at results.
- **Every call goes through llmemo** and is cached, so each text is embedded once per
  model (and per request option). One text per request, so adding prompts later
  misses only the new ones. The fixed vocabulary (below) is sent in fixed batches.
  Before each recording step, show an estimate and wait for approval (CLAUDE.md).
- **Icon artwork never enters git.** An image request carries the picture as base64,
  and llmemo stores the whole request in the entry, so each picture is marked
  `HashOnly(data_url)` (llmemo 0.5.0): the backend gets the picture, the cache keeps
  only its SHA-256. Image entries are then committed like the rest. Setup checks that
  no image bytes reach any cache or ledger file.
- Unplayed prompts of printed rounds stay out of replies and reports (CLAUDE.md).

## Caches

llmemo needs no new feature: `OpenRouter.embeddings_request` sends the request,
each reply's `embedding` is stored as a binary vector file (f32, `embeddings_dtype="f32"`),
and `HashOnly` keeps a picture out of the cache (0.5.0; entries recorded with it can't
be read by llmemo 0.4 or earlier).

| What | Cache | Committed |
|---|---|---|
| Board texts and icon images (images by hash only), our prompts, their words and glosses | `embeddings/cache/` (glosses: `sim-playtests/cache/`, with the other LLM calls) | Yes |
| IneG targets, their words and glosses | `private/ineg-concept/cache/` | Private repo |
| The vocabulary | `output/embeddings-cache/` | No (cents to rebuild) |

Vectors are requested at 1024 dimensions where the model and OpenRouter allow it (setup
checks), about 4 KB each in f32. Stage 1 checks on one model that this loses nothing
against the full size. The committed cache will be about 50 MB (about 12,000 vectors
for the four models), growing about 16 KB per new prompt. Committed (owner,
2026-12-16), so every result replays from a fresh clone, like the LLM cache.

## Data

| Set | Items | Used for |
|---|---|---|
| Board | 106 icons and 12 colors: 276 labels ([board-icons.md](board-icons.md)); 206 pictured elements, 6 look-alikes, and 70 small details ([pictured-elements.md](pictured-elements.md)); the 106 icon pictures from `tools/player_aid.py` | What prompts are compared with |
| IneG rounds | about 1,100 rounds with the icons people placed | Stage 1 |
| Our logs | text and tabletop playtests | Stage 1, icons only |
| **Explore** | the 433 IneG targets not in `ineg-confirm` (204 played at least twice); `ineg-sample` (100) is the part with (c) points | Stage 2 |
| **Confirm** | `ineg-confirm` (100 targets, with (c) points) and the 55 tabletop prompts | Stage 4 only |

Outcomes come from the IneG effort table (`private/ineg-concept/rubric/effort.csv`):
guess, step, and markers + guesses ratios to the game's median, restarts, and `(Yes)` +
near-word guesses. Single-play targets are noisy, so stage 2 reports both all 433 and
the 204 played at least twice.

## Approaches to try

A variant is a model, a board representation, a prompt text, and a measure.

### Models

Four commercial models on OpenRouter, from different families. Two are multimodal,
so the same space holds the prompt text and the icon pictures:

| Model | OpenRouter ID | Inputs | Price per M tokens | Why |
|---|---|---|---|---|
| Gemini Embedding 2 | `google/gemini-embedding-2` | text, images | $0.20 text, $0.45 image | Google's multimodal model; strong general-purpose text embeddings |
| Cohere Embed 5 Pro | `cohere/embed-5-pro` | text, images | $0.12 text, $0.40 image | Cohere's newest (2026-11); a second picture space |
| Qwen3 Embedding 8B | `qwen/qwen3-embedding-8b` | text | $0.01 | A different family; takes a task instruction, so the request can say what the similarity is for |
| OpenAI text-embedding-3-large | `openai/text-embedding-3-large` | text | $0.13 | The most widely used embedding model; a well-known baseline that takes a `dimensions` option |

If a multimodal model fails at setup (images refused, odd replies),
`mongodb/voyage-multimodal-3.5` stands in.

### Board representations

- **R1 labels:** each label of an icon on its own (`Fauna`, `Animal`); the icon's score
  is its best label.
- **R2 whole icon:** all of an icon's labels in one text.
- **R3 labels + pictures:** R1 plus each pictured element and look-alike as its own
  text, tried **with and without the small details** (R3a, R3b). It isn't clear that
  people clue with the details.
- **R4 images:** the icon picture alone (multimodal models).
- **R5 image + labels:** the picture and its labels in one input, which both
  multimodal models embed jointly.

### Prompt texts

- **The prompt as written.**
- **With an instruction** (Qwen only), such as "Find board icons a player could use to
  clue this word or phrase". Gemini and Cohere take a query or document type where
  OpenRouter passes it through; setup checks.
- **A gloss:** idioms and names embed by their literal words. A cheap model writes one
  plain line on what each prompt means and what it brings to mind, and the gloss is
  embedded instead of, or beside, the prompt. Haiku at low effort, one call per prompt.

### Measures

Each computed from a prompt's similarity to every icon (and color). Raw cosines differ
by model, so thresholds are set per model (z-scores against the board, or percentiles
over the explore set).

| Family | Measure | Rubric measure it shadows |
|---|---|---|
| Foothold | best icon's similarity; mean of the top 3 | D1 foothold |
| Breadth | icons above a threshold; entropy of a softmax over icons | Q1 routes, D4 neighbors |
| Weakest part | split the prompt into content words; each word's best icon; the minimum and mean over words | D2 parts (bands go by the hardest part) |
| Composition | greedily pick up to 5 icons whose summed vectors best match the prompt; the final cosine, and how much it rose after the first icon | built parts |
| Findability | rank the prompt among a vocabulary (the 10,000 most common English words from `wordfreq`, plus our pool; never IneG), seen from the composed clue vector; how many vocabulary items sit closer | D3 exact wording, D4 neighbors |

**Baselines** every measure must beat: word count, letter count, mean word frequency
(Zipf, from `wordfreq`), proper noun or not, the designers' band (IneG), and (c) points
where they exist.

## Stages

Each stage ends with a short write-up in this doc and a pause for the owner.

**0. Setup (done 2026-12-16).** `tools/embed_board.py` builds the board texts from
`tools/board.py` (R1–R3), the picture inputs (R4, R5), and OpenRouter embeddings
requests through llmemo (replay by default). `embed_board.py smoke` made the 15 test
calls (`LLMEMO_MODE=record ... smoke --spend-limit 0.25`; $0.00026 in all) and replays
them. Tests cover the board texts and requests and replay two entries (marked `llm`).
The measure functions, the report command, and `wordfreq` come with the stages that
use them (1 and 2). Results:

| Model | Full size | `dimensions: 1024` | Pictures | `input_type: "query"` |
|---|---|---|---|---|
| Gemini Embedding 2 | 3072 | honored | accepted, alone and with labels | changes the vector (cosine 0.79 with none) |
| Cohere Embed 5 Pro | 2048 | honored | accepted, alone and with labels | ignored (identical vector); Cohere may need its own names, such as `search_query` |
| Qwen3 Embedding 8B | 4096 | honored | n/a | n/a (instruction goes in the text) |
| OpenAI text-embedding-3-large | 3072 | honored | n/a | n/a; a batch of 3 texts returned 3 vectors in order |

- **No picture bytes** in the cache or the ledger: the 4 picture entries hold only
  `$llmemo.sha256` references.
- **Size:** 1024-dimension vectors in f32 are 4 KB, as planned.
- **Cost per call:** text $0.000000–0.000011 (a few tokens), a picture about $0.00012.

**1. Does the space see the board the way clue-givers do?** For each round, rank all
icons by similarity to the target and see where the icons people placed land: recall
of the first step's icons in the top 5 and top 10, and the reciprocal rank of the first
Main Concept icon. Compare with an icon-popularity baseline (always predict the most
used icons), which a space has to beat. Run every model × board representation × prompt
text. **Keep the 2–3 best combinations.** This step chooses without looking at effort,
so it doesn't inflate stage 2's ρ, and 1,100 rounds make it precise. It also shows
which icons people use by picture rather than label, and whether the small details
matter.

*Stage 1 results (2026-12-17).* `tools/embed_eval.py stage1` ranked the 118 board
codes for 845 IneG rounds (433 targets) and 48 of our games with people's clues, over
72 variants (4 models × up to 6 boards × prompt or gloss × input type), plus one
full-size check. It recorded 466 Haiku glosses ($0.24 API-equivalent) and 10,718
embeddings ($0.08); report in
[embeddings/reports/stage1.md](../embeddings/reports/stage1.md). R@10 below is the
share of the first step's icons in the top 10; MRR is for the first Main Concept icon.

| Variant | IneG R@10 | IneG MRR | Ours R@10 | Ours MRR |
|---|---|---|---|---|
| OpenAI, whole icon (R2), gloss | 0.596 | 0.402 | 0.586 | 0.428 |
| Gemini, labels (R1), prompt | 0.587 | 0.432 | 0.469 | 0.366 |
| Cohere, labels + pictures (R3b), gloss, `search_query` | 0.586 | 0.374 | 0.546 | 0.394 |
| Best Qwen: R3b, gloss | 0.516 | 0.331 | 0.551 | 0.339 |
| Popularity baseline | 0.362 | 0.232 | 0.206 | 0.349 |

IneG intervals are about ±0.03 on R@10 and MRR; ours are about ±0.08 and ±0.11, so
the IneG figures do the choosing.

- **Every model's best variant beats popularity by a wide margin** (R@10 0.52–0.60
  against 0.36 on IneG), so the spaces do see which icons a clue-giver reaches for.
  The top three variants are within 0.01 of each other, one per model.
- **Glosses help OpenAI, Cohere, and Qwen but not Gemini.** OpenAI's whole-icon board
  goes from 0.46 with the prompt to 0.60 with the gloss. Gemini is best with the
  prompt itself (its glosses drop R@10 by about 0.09).
- **Input types matter for Cohere and hurt the others.** Cohere's glosses need
  `search_query` (untyped, R1 with the gloss falls to 0.36, popularity level). Gemini's
  query and document types lower R@10 by up to 0.07. Qwen's task instruction lowers
  its gloss variants by 0.12–0.17.
- **Pictures don't help.** Picture alone (R4) is the weakest board for Gemini and
  Cohere, and on IneG picture + labels (R5) is below the label texts. (On our 48
  games Gemini R5 is Gemini's best, within the noise.) Whatever people take from the
  pictures, these spaces get more from the words.
- **Small details don't matter.** R3a and R3b are within 0.01 everywhere.
- **1024 dimensions lose a little.** The leader at full size (3,072) has R@10 0.604
  and MRR 0.416 on IneG (+0.01 and +0.015), and 0.599 and 0.482 on ours. That's small
  next to the gaps between variants, so 1024 is fine for choosing. Finalists can use
  full size for under a cent more.
- **Our clue-givers' first Main Concept is predictable from habit.** On our games
  popularity has MRR 0.35 (0.23 on IneG), about as good as most spaces: one group
  reuses the same few Main Concepts.

**Kept for stage 2:** the three leaders, one per model family. OpenAI R2 with the
gloss leads both sets. Gemini R1 with the prompt has the best MRR and needs no gloss,
so it's the cheapest filter. Cohere R3b with the gloss and `search_query` adds a third
family. Qwen is dropped.

**2. Measures against effort (explore set).** For the kept combinations, every measure
family and its variants, about 30 combinations. For each, Spearman ρ with the guess,
step, and markers + guesses ratios, with restarts (foothold measures) and `(Yes)` +
near-word guesses (findability), within each band, and partial ρ given word count, with
95% bootstrap intervals. On `ineg-sample`, the gain of each measure combined with (c)
points by mean rank, over points alone (paired bootstrap, as in the simulation check).
Read the top icons of a sample of targets where the best measure disagrees most with
people, to see what it misses (privately; no names in the doc).

*Stage 2 results (2026-12-17).* `tools/embed_eval.py stage2` computed 12 measures for
each kept variant (36 in all) and 5 baselines on the 433 explore targets. New calls:
1,566 embeddings ($0.0066): the content words of the targets, and the vocabulary in
fixed batches (100 words; 96 for Cohere, its limit). Batches match single calls
(cosine ≥ 0.9998). Report in [embeddings/reports/stage2.md](../embeddings/reports/stage2.md).
Composition stops adding icons when none raises the cosine ("up to 5"). Findability's
vocabulary for IneG targets is wordfreq alone: adding our pool would compare IneG
targets with our prompts, which the rules forbid; our pool joins it only when our
prompts are scored. The headline figures (ρ with the mean of the guess and step
ratios, 433 targets; Δ: the gain when combined with (c) points on the 100
`ineg-sample` targets, against points alone at +0.21):

| Measure | ρ | Partial ρ (word count) | Δ with points |
|---|---|---|---|
| Gemini R1, mean word | +0.18 [+0.09, +0.27] | +0.18 | +0.03 [−0.09, +0.15] |
| Gemini R1, weakest word | +0.18 [+0.09, +0.27] | +0.16 | −0.05 |
| Cohere R3b, top-3 mean | +0.18 [+0.09, +0.27] | +0.16 | −0.04 |
| Cohere R3b, composed cosine | +0.18 [+0.08, +0.26] | +0.16 | −0.03 |
| Best OpenAI: closer words, 1 icon | +0.14 [+0.04, +0.23] | +0.12 | −0.03 |
| Baseline: designers' band | +0.21 [+0.12, +0.30] | +0.19 | – |
| Baseline: letter count | +0.12 [+0.03, +0.21] | +0.09 | −0.12 |
| Baseline: rarity (−Zipf) | +0.11 [+0.02, +0.21] | +0.19 | +0.08 [−0.06, +0.21] |

- **Weak, though real.** The best measures reach ρ +0.18, with intervals above zero,
  and keep it with word count regressed out and within bands (about +0.13). They
  beat the free text baselines (letter count +0.12, rarity +0.11) but not the
  designers' band (+0.21).
- **Nothing adds to the points.** No measure gains +0.05 on `ineg-sample`; the best is
  +0.03 with an interval well across zero. The improvement goal's pass mark needs
  +0.05 with an interval above zero on fresh targets, after about 0.1 of selection
  optimism.
- **Below the filter's mark too.** The filter needs ρ ≥ +0.20 on `ineg-confirm`; the
  best explore-set ρ is +0.18 before that optimism.
- **Families:** foothold (top-3 mean), weakest part, composed cosine, and findability
  carry the signal and are close to each other. Breadth and the rise after the first
  icon carry none. OpenAI, the stage 1 leader at ranking people's icons, is the weakest
  at predicting effort.
- **What the best measure misses** (Gemini weakest word, read privately): it calls
  famous people and titles hard, since their name words match no icon, but people
  often found them easy by category; and it calls everyday objects with an obvious
  icon easy where some took people long. Most of the largest misses are targets
  played once, so noise is a large part.
- **A side observation, not a finding:** word rarity, a free baseline, did better
  with points (+0.08) than any embedding measure, and its partial ρ (+0.19) is as high
  as theirs. It was picked out after looking, so testing it would need its own pass
  mark on fresh targets.

*Stages 3–5 were not run (owner, 2026-12-17).*

**3. Choose finalists.** For each goal, at most two finalists, chosen by explore-set ρ
(filter) or gain on `ineg-sample` (improvement), and only ones that beat the
baselines. With about 30 combinations on 433 targets (ρ's standard error about 0.05),
the best will look about 0.1 better than it is. Pass marks (owner, 2026-12-16):

- **Improves on the rubric** (could join the points when selecting rounds): on
  `ineg-confirm`, the gain of the mean-rank combination over points alone, averaged
  over the guess and step ratios, is at least +0.05 with a paired 95% interval above
  zero. At least +0.05 with an interval reaching zero is *promising*. On the 55
  tabletop prompts, the combination is no more than 0.05 below points alone against the
  group's rating and against the outcome.
- **Cheap filter** (sorts new candidates before rubric scoring, the backlog's
  generation pipeline): ρ alone on `ineg-confirm` at least +0.20 against the mean of
  the guess and step ratios, with its interval above zero, and positive on the tabletop
  prompts against the group's rating.

**4. Confirm.** Compute the finalists on `ineg-confirm` and the tabletop prompts, once.
Report the result against the pass marks in this doc and in
[prompt-pipeline.md](prompt-pipeline.md#ineg-calibrations); decision in the README.

**5. If a finalist passes:** embed the pool and use the measure as its pass mark
allows: combined with points in round selection, or as a filter for new candidates.
Neither changes the rubric's text, so no re-recording.

## Costs

Rough, before setup's test calls give real figures; an estimate is shown before each
recording step.

- **Text embeddings:** per model about 3,000 of our texts, 2,000 IneG texts, and the
  10,000-word vocabulary, mostly 1–15 tokens each: well under 1M tokens in all. Under
  $0.20 per model, under $0.60 for the four (OpenRouter).
- **Images:** 106 icons, alone and with labels, on two models: about $0.05 (stage 0
  measured about $0.00012 a picture).
- **Glosses:** about 1,200 Haiku calls (our pool and IneG) at about $0.001 each: about
  $1.20 API-equivalent on the Pro plan, a few percent of a 5-hour window (check
  `uv run llmemo limits` first).

Total about $1 of OpenRouter credit (`spend_limit` $3) and about $1.20 of Pro usage.
Nothing here waits on the weekly Pro reset, so it can run beside scoring the pool.
