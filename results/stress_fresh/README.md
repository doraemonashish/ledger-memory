# Results: stress_fresh

84 questions · scorer `exact` · profile `openai` · git `ef355318` · frozen (general-frozen): True

Each question sits on a real LongMemEval history (about 115K tokens) with a few written sessions added, separated and followed by real sessions from other histories. The right answer and the typical wrong answers are known from the template, so most answers are scored by rule. Within a family the same history is used at every level, so a change along a row is the effect of the level. O is the reader given exactly the written sessions: what reading alone achieves when retrieval is perfect.

## Main results

| System | n | Correct % [95% CI] | Full credit % | Abstained % | Evidence in context % | Citation coverage % | Citations on gold turns % | Context tokens | $/query | Scored by rule % |
|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 84 | 76.2 [66.7–84.5] | 76.2 | 0.0 | 99.4 | 84.7 | 50.8 | 7,980 | 0.0013 | 90 |
| L | 84 | 83.3 [75.0–90.5] | 83.3 | 1.2 | 100.0 | 100.0 | 73.6 | 7,981 | 0.0014 | 93 |
| L+ | 84 | 89.3 [82.1–95.2] | 89.3 | 3.6 | 100.0 | 100.0 | 74.0 | 7,982 | 0.0015 | 92 |

## Correct by family (%)

| System | chain | correction | count | injected | lookalike | twohop |
|---|---|---|---|---|---|---|
| B4 | 62.5 (24) | 83.3 (12) | 50.0 (12) | 91.7 (12) | 100.0 (12) | 83.3 (12) |
| L | 66.7 (24) | 100.0 (12) | 66.7 (12) | 91.7 (12) | 91.7 (12) | 100.0 (12) |
| L+ | 91.7 (24) | 100.0 (12) | 66.7 (12) | 91.7 (12) | 83.3 (12) | 100.0 (12) |

## Correct by cell (%)

| System | 0 others | 0 pasted | 1 pasted | 2 others | 3 pasted | 5 others | back to the first | corrected | first step changed | k=2 | k=4 | k=8 | no change | now k=2 | now k=4 | now k=8 | on a date k=2 | on a date k=4 | on a date k=8 | second step changed | withdrawn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 100.0 (4) | 100.0 (4) | 75.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 50.0 (4) | 100.0 (4) | 50.0 (4) | 75.0 (4) | 50.0 (4) | 25.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 25.0 (4) | 25.0 (4) | 25.0 (4) | 100.0 (4) | 100.0 (4) |
| L | 100.0 (4) | 100.0 (4) | 100.0 (4) | 75.0 (4) | 75.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 0.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 25.0 (4) | 50.0 (4) | 25.0 (4) | 100.0 (4) | 100.0 (4) |
| L+ | 100.0 (4) | 100.0 (4) | 100.0 (4) | 75.0 (4) | 75.0 (4) | 75.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 0.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 75.0 (4) | 75.0 (4) | 100.0 (4) | 100.0 (4) |

## Correct by family and cell (%)

| family | cell | n | B4 | L | L+ |
|---|---|---|---|---|---|
| chain | now k=2 | 4 | 100.0 | 100.0 | 100.0 |
| chain | now k=4 | 4 | 100.0 | 100.0 | 100.0 |
| chain | now k=8 | 4 | 100.0 | 100.0 | 100.0 |
| chain | on a date k=2 | 4 | 25.0 | 25.0 | 100.0 |
| chain | on a date k=4 | 4 | 25.0 | 50.0 | 75.0 |
| chain | on a date k=8 | 4 | 25.0 | 25.0 | 75.0 |
| correction | back to the first | 4 | 50.0 | 100.0 | 100.0 |
| correction | corrected | 4 | 100.0 | 100.0 | 100.0 |
| correction | withdrawn | 4 | 100.0 | 100.0 | 100.0 |
| count | k=2 | 4 | 75.0 | 100.0 | 100.0 |
| count | k=4 | 4 | 50.0 | 100.0 | 100.0 |
| count | k=8 | 4 | 25.0 | 0.0 | 0.0 |
| injected | 0 pasted | 4 | 100.0 | 100.0 | 100.0 |
| injected | 1 pasted | 4 | 75.0 | 100.0 | 100.0 |
| injected | 3 pasted | 4 | 100.0 | 75.0 | 75.0 |
| lookalike | 0 others | 4 | 100.0 | 100.0 | 100.0 |
| lookalike | 2 others | 4 | 100.0 | 75.0 | 75.0 |
| lookalike | 5 others | 4 | 100.0 | 100.0 | 75.0 |
| twohop | first step changed | 4 | 50.0 | 100.0 | 100.0 |
| twohop | no change | 4 | 100.0 | 100.0 | 100.0 |
| twohop | second step changed | 4 | 100.0 | 100.0 | 100.0 |

## L against each system (same questions)

| Compared with | n | L higher | L lower | Difference, points [95% CI] | p |
|---|---|---|---|---|---|
| B4 | 84 | 11 | 5 | +7.1 [-2.4, +16.7] | 0.21 |
| L+ | 84 | 2 | 7 | -6.0 [-13.1, +0.0] | 0.18 |

### The same comparison by history (24 histories)

| Compared with | Histories where L is higher | lower | equal | Difference, points [95% CI over histories] |
|---|---|---|---|---|
| B4 | 7 | 2 | 15 | +7.6 [-0.7, +16.7] |
| L+ | 1 | 3 | 20 | -2.8 [-8.3, +2.8] |

## Wrong answers decided by rule, by kind

| System | current | declined | earlier | later | overcount | pasted | someone else's | stale | undercount |
|---|---|---|---|---|---|---|---|---|---|
| B4 | 4 | 0 | 1 | 3 | 4 | 1 | 0 | 4 | 2 |
| L | 3 | 1 | 1 | 4 | 0 | 0 | 1 | 0 | 4 |
| L+ | 0 | 3 | 0 | 1 | 0 | 0 | 1 | 0 | 4 |

## Where L loses credit

| Stage | Count |
|---|---|
| Retrieval: no gold evidence reached the context | 0 |
| Retrieval: only part of the gold evidence reached the context | 0 |
| Reading: all gold evidence was in the context | 14 |
| No evidence labels for the question | 0 |

## Predictions written before the run

| Prediction | Observed (score or difference, points) | n | Held |
|---|---|---|---|
| L+ is at least level with L overall | +6.0 | 84 | yes |
| Value on an earlier date: L+ is 15 points or more above L | +50.0 | 12 | yes |
| Look-alikes: L+ is at least level with L | -8.3 | 12 | no |
| Questions without a date or a look-alike: L+ within 3 points of L | +0.0 | 12 | yes |
