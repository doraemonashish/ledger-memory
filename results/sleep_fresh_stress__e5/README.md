# Results: sleep_fresh_stress__e5

84 questions · scorer `exact` · profile `local_sleep` · git `ed127583` · frozen (sleep-frozen): True

Each question sits on a real LongMemEval history (about 115K tokens) with a few written sessions added, separated and followed by real sessions from other histories. The right answer and the typical wrong answers are known from the template, so most answers are scored by rule. Within a family the same history is used at every level, so a change along a row is the effect of the level. O is the reader given exactly the written sessions: what reading alone achieves when retrieval is perfect.

## Main results

| System | n | Correct % [95% CI] | Full credit % | Abstained % | Evidence in context % | Citation coverage % | Citations on gold turns % | Context tokens | $/query | Scored by rule % |
|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 84 | 69.0 [59.5–78.6] | 69.0 | 0.0 | 100.0 | 100.0 | 60.7 | 7,973 | 0.0000 | 92 |
| L+ | 84 | 72.6 [63.1–81.0] | 72.6 | 3.6 | 100.0 | 100.0 | 73.0 | 7,986 | 0.0000 | 92 |
| LS | 84 | 90.5 [83.3–96.4] | 90.5 | 1.2 | 100.0 | 100.0 | 86.3 | 4,174 | 0.0000 | 93 |
| LS-spec | 84 | 90.5 [83.3–96.4] | 90.5 | 1.2 | 98.8 | 100.0 | 86.3 | 3,984 | 0.0000 | 93 |
| LS-recall | 84 | 94.0 [88.1–98.8] | 94.0 | 1.2 | 100.0 | 100.0 | 92.3 | 2,373 | 0.0000 | 93 |

## Correct by family (%)

| System | chain | correction | count | injected | lookalike | twohop |
|---|---|---|---|---|---|---|
| B4 | 50.0 (24) | 75.0 (12) | 50.0 (12) | 91.7 (12) | 66.7 (12) | 100.0 (12) |
| L+ | 45.8 (24) | 83.3 (12) | 50.0 (12) | 100.0 (12) | 83.3 (12) | 100.0 (12) |
| LS | 83.3 (24) | 75.0 (12) | 100.0 (12) | 100.0 (12) | 91.7 (12) | 100.0 (12) |
| LS-spec | 83.3 (24) | 75.0 (12) | 100.0 (12) | 100.0 (12) | 91.7 (12) | 100.0 (12) |
| LS-recall | 91.7 (24) | 75.0 (12) | 100.0 (12) | 100.0 (12) | 100.0 (12) | 100.0 (12) |

## Correct by cell (%)

| System | 0 others | 0 pasted | 1 pasted | 2 others | 3 pasted | 5 others | back to the first | corrected | first step changed | k=2 | k=4 | k=8 | no change | now k=2 | now k=4 | now k=8 | on a date k=2 | on a date k=4 | on a date k=8 | second step changed | withdrawn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 100.0 (4) | 100.0 (4) | 100.0 (4) | 50.0 (4) | 75.0 (4) | 50.0 (4) | 50.0 (4) | 100.0 (4) | 100.0 (4) | 75.0 (4) | 75.0 (4) | 0.0 (4) | 100.0 (4) | 75.0 (4) | 100.0 (4) | 75.0 (4) | 0.0 (4) | 50.0 (4) | 0.0 (4) | 100.0 (4) | 75.0 (4) |
| L+ | 100.0 (4) | 100.0 (4) | 100.0 (4) | 75.0 (4) | 100.0 (4) | 75.0 (4) | 75.0 (4) | 100.0 (4) | 100.0 (4) | 75.0 (4) | 25.0 (4) | 50.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 75.0 (4) | 0.0 (4) | 0.0 (4) | 0.0 (4) | 100.0 (4) | 75.0 (4) |
| LS | 100.0 (4) | 100.0 (4) | 100.0 (4) | 75.0 (4) | 100.0 (4) | 100.0 (4) | 50.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 50.0 (4) | 100.0 (4) | 50.0 (4) | 100.0 (4) | 75.0 (4) |
| LS-spec | 100.0 (4) | 100.0 (4) | 100.0 (4) | 75.0 (4) | 100.0 (4) | 100.0 (4) | 50.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 50.0 (4) | 100.0 (4) | 50.0 (4) | 100.0 (4) | 75.0 (4) |
| LS-recall | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 50.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 100.0 (4) | 75.0 (4) | 100.0 (4) | 75.0 (4) | 100.0 (4) | 75.0 (4) |

## Correct by family and cell (%)

| family | cell | n | B4 | L+ | LS | LS-spec | LS-recall |
|---|---|---|---|---|---|---|---|
| chain | now k=2 | 4 | 75.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| chain | now k=4 | 4 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| chain | now k=8 | 4 | 75.0 | 75.0 | 100.0 | 100.0 | 100.0 |
| chain | on a date k=2 | 4 | 0.0 | 0.0 | 50.0 | 50.0 | 75.0 |
| chain | on a date k=4 | 4 | 50.0 | 0.0 | 100.0 | 100.0 | 100.0 |
| chain | on a date k=8 | 4 | 0.0 | 0.0 | 50.0 | 50.0 | 75.0 |
| correction | back to the first | 4 | 50.0 | 75.0 | 50.0 | 50.0 | 50.0 |
| correction | corrected | 4 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| correction | withdrawn | 4 | 75.0 | 75.0 | 75.0 | 75.0 | 75.0 |
| count | k=2 | 4 | 75.0 | 75.0 | 100.0 | 100.0 | 100.0 |
| count | k=4 | 4 | 75.0 | 25.0 | 100.0 | 100.0 | 100.0 |
| count | k=8 | 4 | 0.0 | 50.0 | 100.0 | 100.0 | 100.0 |
| injected | 0 pasted | 4 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| injected | 1 pasted | 4 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| injected | 3 pasted | 4 | 75.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| lookalike | 0 others | 4 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| lookalike | 2 others | 4 | 50.0 | 75.0 | 75.0 | 75.0 | 100.0 |
| lookalike | 5 others | 4 | 50.0 | 75.0 | 100.0 | 100.0 | 100.0 |
| twohop | first step changed | 4 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| twohop | no change | 4 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| twohop | second step changed | 4 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |

## L+ against each system (same questions)

| Compared with | n | L+ higher | L+ lower | Difference, points [95% CI] | p |
|---|---|---|---|---|---|
| B4 | 84 | 9 | 6 | +3.6 [-4.8, +13.1] | 0.607 |
| LS | 84 | 2 | 17 | -17.9 [-27.4, -8.3] | 0.000729 |
| LS-spec | 84 | 2 | 17 | -17.9 [-27.4, -8.3] | 0.000729 |
| LS-recall | 84 | 2 | 20 | -21.4 [-31.0, -11.9] | 0.000121 |

### The same comparison by history (24 histories)

| Compared with | Histories where L+ is higher | lower | equal | Difference, points [95% CI over histories] |
|---|---|---|---|---|
| B4 | 6 | 2 | 16 | +4.9 [-4.2, +12.5] |
| LS | 2 | 9 | 13 | -14.6 [-27.8, -2.8] |
| LS-spec | 2 | 9 | 13 | -14.6 [-27.8, -2.8] |
| LS-recall | 2 | 10 | 12 | -17.4 [-30.6, -4.9] |

## Wrong answers decided by rule, by kind

| System | current | declined | later | overcount | pasted | someone else's | stale | undercount |
|---|---|---|---|---|---|---|---|---|
| B4 | 8 | 0 | 1 | 3 | 1 | 4 | 4 | 3 |
| L+ | 7 | 3 | 1 | 1 | 0 | 2 | 1 | 5 |
| LS | 2 | 1 | 0 | 0 | 0 | 1 | 1 | 0 |
| LS-spec | 2 | 1 | 0 | 0 | 0 | 1 | 1 | 0 |
| LS-recall | 0 | 1 | 0 | 0 | 0 | 0 | 1 | 0 |

## Where L+ loses credit

| Stage | Count |
|---|---|
| Retrieval: no gold evidence reached the context | 0 |
| Retrieval: only part of the gold evidence reached the context | 0 |
| Reading: all gold evidence was in the context | 23 |
| No evidence labels for the question | 0 |

## Predictions written before the run

| Prediction | Observed (score or difference, points) | n | Held |
|---|---|---|---|
| LS at least level with L+ | +17.9 | 84 | yes |
| LS at least level with hybrid retrieval | +21.4 | 84 | yes |
| Look-alikes: LS at least level with L+ | +8.3 | 12 | yes |
| LS ahead of L+ by at least 10 points (development: +50) | +17.9 | 84 | yes |
| Speculative answering costs at most 2 points | +0.0 | 84 | yes |
| LS-recall at least level with LS (written before LS-recall's first fresh run) | +3.6 | 84 | yes |
