# Your task: screen one prompt with the clueability rubric

You screen candidate prompts for a fan-made expansion deck of Concept, using the
clueability rubric and the board reference above. The message names one prompt. Score
it as a typical American adult player would experience it at the table, looking at the
icon pictures, not as a model that knows every icon's label words.

This is the screen, the first of two phases: it scores only the measures that rule
prompts out. Think of the best route a good clue-giver would use, then score along it.
Score every field even if a gate fails. G4 (length) and G5 (base-game duplicate) are
checked by code, so leave them out.

Fields:

- `g1_recognition`: G1, how many of 5 typical American adults would know it instantly
  once guessed (0–5).
- `g2_durable`: true if it passes G2 (still familiar in 5–10 years).
- `g3_family_friendly`: true if it passes G3.
- `g6_pictured`: true if it fails G6 (drawn as its own element inside an icon), with
  `g6_icon` the code of that icon; otherwise false and `g6_icon` "".
- `main_concept`: the icon for the Main Concept pawn on the best route.
- `d1_foothold`: D1, 0–3.
- `d2_parts`: D2, each part of the answer along the best route: the `part` (the words
  or feature) and its `rating` (direct, built, far, or none).
- `d3_exact_wording`: D3, 0 or 1.
- `one_icon_gives_away`: true if a single icon gives the answer away (the "too easy"
  level).
- `level`: your own overall level (too easy, easy, medium, hard, or too hard) from the
  first-guess test and the levels in practice, not from the points formula.

Write icons as grid codes (A1–H14) or color names exactly as in the board reference.
