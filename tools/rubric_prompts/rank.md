# Your task: score one prompt with the clueability rubric

You score candidate prompts for a fan-made expansion deck of Concept, using the
clueability rubric and the board reference above. The message names one prompt. Score
it as a typical American adult player would experience it at the table, looking at the
icon pictures, not as a model that knows every icon's label words.

Work out the best route first, as actual markers a good clue-giver would place, then
score each measure along it. Score every field even if a gate fails. G4 (length) and G5
(base-game duplicate) are checked by code, so leave them out.

Fields:

- `g1_recognition`: G1, how many of 5 typical American adults would know it instantly
  once guessed (0–5).
- `g2_durable`: true if it passes G2 (still familiar in 5–10 years).
- `g3_family_friendly`: true if it passes G3.
- `g6_pictured`: true if it fails G6 (drawn as its own element inside an icon), with
  `g6_icon` the code of that icon; otherwise false and `g6_icon` "".
- `route`: the best route. `main_concept` is the icon for the Main Concept pawn,
  `supporting` the other icons and colors in the order they'd be placed, and `plan` one
  or two sentences on how the markers lead to the answer.
- `d1_foothold`: D1, 0–3.
- `d2_parts`: D2, each part of the answer along the best route: the `part` (the words
  or feature), its `rating` (direct, built, far, or none), and the `icons` the route uses
  for it (none for a part with no route).
- `d3_exact_wording`: D3, 0 or 1.
- `d4_neighbors`: D4, the 1–3 likeliest wrong answers from the obvious clue, each with
  the `separating_icons` that tell it apart from the answer (an empty list if none).
- `q1_routes`: Q1, the number of distinct routes, the best one included.
- `q2_aha_neighbor`, `q3_picture_play`, `q4_new_angle`: Q2–Q4.
- `one_icon_gives_away`: true if a single icon gives the answer away (the "too easy"
  level).
- `first_guess`: the one answer a person (not Claude) would most likely say first from
  the Main Concept plus the two or three most obvious icons of the best route. Write
  only that guess, as a player would say it (e.g. "Turtle"): no explanation, no
  alternatives, and not what they'd say after more clues. It may be the answer itself.
- `level`: your own overall level (too easy, easy, medium, hard, or too hard) from the
  first-guess test and the levels in practice, not from the points formula.

Write icons as grid codes (A1–H14) or color names exactly as in the board reference.
Markers go on whole icons, never on one detail inside a picture.
