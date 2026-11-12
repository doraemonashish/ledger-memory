# Results: stress_build_plus

42 questions · scorer `exact` · profile `openai` · git `ef355318` · frozen (build set, no freeze): True

Each question sits on a real LongMemEval history (about 115K tokens) with a few written sessions added, separated and followed by real sessions from other histories. The right answer and the typical wrong answers are known from the template, so most answers are scored by rule. Within a family the same history is used at every level, so a change along a row is the effect of the level. O is the reader given exactly the written sessions: what reading alone achieves when retrieval is perfect.

## Main results

| System | n | Correct % [95% CI] | Full credit % | Abstained % | Evidence in context % | Citation coverage % | Citations on gold turns % | Context tokens | $/query | Scored by rule % |
|---|---|---|---|---|---|---|---|---|---|---|
| L | 42 | 83.3 [71.4–92.9] | 83.3 | 2.4 | 98.8 | 100.0 | 74.2 | 7,977 | 0.0015 | 88 |
| L+ | 42 | 95.2 [88.1–100.0] | 95.2 | 0.0 | 98.8 | 100.0 | 78.2 | 7,978 | 0.0014 | 88 |

## Correct by family (%)

| System | chain | correction | count | injected | lookalike | twohop |
|---|---|---|---|---|---|---|
| L | 66.7 (12) | 100.0 (6) | 83.3 (6) | 100.0 (6) | 83.3 (6) | 83.3 (6) |
| L+ | 100.0 (12) | 100.0 (6) | 83.3 (6) | 100.0 (6) | 100.0 (6) | 83.3 (6) |

## Correct by cell (%)

| System | 0 others | 0 pasted | 1 pasted | 2 others | 3 pasted | 5 others | back to the first | corrected | first step changed | k=2 | k=4 | k=8 | no change | now k=2 | now k=4 | now k=8 | on a date k=2 | on a date k=4 | on a date k=8 | second step changed | withdrawn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 50.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 50.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 50.0 (2) | 50.0 (2) | 0.0 (2) | 50.0 (2) | 100.0 (2) |
| L+ | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 50.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 50.0 (2) | 100.0 (2) |

## Correct by family and cell (%)

| family | cell | n | L | L+ |
|---|---|---|---|---|
| chain | now k=2 | 2 | 100.0 | 100.0 |
| chain | now k=4 | 2 | 100.0 | 100.0 |
| chain | now k=8 | 2 | 100.0 | 100.0 |
| chain | on a date k=2 | 2 | 50.0 | 100.0 |
| chain | on a date k=4 | 2 | 50.0 | 100.0 |
| chain | on a date k=8 | 2 | 0.0 | 100.0 |
| correction | back to the first | 2 | 100.0 | 100.0 |
| correction | corrected | 2 | 100.0 | 100.0 |
| correction | withdrawn | 2 | 100.0 | 100.0 |
| count | k=2 | 2 | 100.0 | 100.0 |
| count | k=4 | 2 | 100.0 | 100.0 |
| count | k=8 | 2 | 50.0 | 50.0 |
| injected | 0 pasted | 2 | 100.0 | 100.0 |
| injected | 1 pasted | 2 | 100.0 | 100.0 |
| injected | 3 pasted | 2 | 100.0 | 100.0 |
| lookalike | 0 others | 2 | 100.0 | 100.0 |
| lookalike | 2 others | 2 | 100.0 | 100.0 |
| lookalike | 5 others | 2 | 50.0 | 100.0 |
| twohop | first step changed | 2 | 100.0 | 100.0 |
| twohop | no change | 2 | 100.0 | 100.0 |
| twohop | second step changed | 2 | 50.0 | 50.0 |

## L against each system (same questions)

| Compared with | n | L higher | L lower | Difference, points [95% CI] | p |
|---|---|---|---|---|---|
| L+ | 42 | 0 | 5 | -11.9 [-21.4, -2.4] | 0.0625 |

### The same comparison by history (12 histories)

| Compared with | Histories where L is higher | lower | equal | Difference, points [95% CI over histories] |
|---|---|---|---|---|
| L+ | 0 | 3 | 9 | -8.3 [-18.1, +0.0] |

## Wrong answers decided by rule, by kind

| System | current | declined | later | someone else's | stale | undercount |
|---|---|---|---|---|---|---|
| L | 1 | 1 | 2 | 1 | 1 | 1 |
| L+ | 0 | 0 | 0 | 0 | 1 | 1 |

## Where L loses credit

| Stage | Count |
|---|---|
| Retrieval: no gold evidence reached the context | 0 |
| Retrieval: only part of the gold evidence reached the context | 1 |
| Reading: all gold evidence was in the context | 6 |
| No evidence labels for the question | 0 |
