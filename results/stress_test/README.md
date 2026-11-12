# Results: stress_test

168 questions · scorer `exact` · profile `openai` · git `8403600b` · frozen (hard-frozen): True

Each question sits on a real LongMemEval history (about 115K tokens) with a few written sessions added, separated and followed by real sessions from other histories. The right answer and the typical wrong answers are known from the template, so most answers are scored by rule. Within a family the same history is used at every level, so a change along a row is the effect of the level. O is the reader given exactly the written sessions: what reading alone achieves when retrieval is perfect.

## Main results

| System | n | Correct % [95% CI] | Full credit % | Abstained % | Evidence in context % | Citation coverage % | Citations on gold turns % | Context tokens | $/query | Scored by rule % |
|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 168 | 85.7 [80.4–91.1] | 85.7 | 0.6 | 100.0 | 84.2 | 58.9 | 7,981 | 0.0013 | 90 |
| B6 | 168 | 51.2 [43.5–58.9] | 51.2 | 13.1 | 62.9 | 100.0 | 68.4 | 2,258 | 0.0005 | 95 |
| L | 168 | 85.7 [80.4–91.1] | 85.7 | 2.4 | 100.0 | 100.0 | 75.2 | 7,980 | 0.0014 | 88 |
| O | 168 | 86.3 [81.0–91.7] | 86.3 | 0.6 | 100.0 | 100.0 | 72.8 | 6,978 | 0.0012 | 90 |

## Correct by family (%)

| System | chain | correction | count | injected | lookalike | twohop |
|---|---|---|---|---|---|---|
| B4 | 75.0 (48) | 100.0 (24) | 58.3 (24) | 95.8 (24) | 100.0 (24) | 95.8 (24) |
| B6 | 47.9 (48) | 95.8 (24) | 4.2 (24) | 83.3 (24) | 45.8 (24) | 33.3 (24) |
| L | 72.9 (48) | 100.0 (24) | 83.3 (24) | 91.7 (24) | 87.5 (24) | 91.7 (24) |
| O | 75.0 (48) | 100.0 (24) | 70.8 (24) | 91.7 (24) | 91.7 (24) | 100.0 (24) |

## Correct by cell (%)

| System | 0 others | 0 pasted | 1 pasted | 2 others | 3 pasted | 5 others | back to the first | corrected | first step changed | k=2 | k=4 | k=8 | no change | now k=2 | now k=4 | now k=8 | on a date k=2 | on a date k=4 | on a date k=8 | second step changed | withdrawn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 100.0 (8) | 100.0 (8) | 87.5 (8) | 100.0 (8) | 100.0 (8) | 100.0 (8) | 100.0 (8) | 100.0 (8) | 87.5 (8) | 87.5 (8) | 62.5 (8) | 25.0 (8) | 100.0 (8) | 100.0 (8) | 100.0 (8) | 100.0 (8) | 50.0 (8) | 50.0 (8) | 50.0 (8) | 100.0 (8) | 100.0 (8) |
| B6 | 100.0 (8) | 100.0 (8) | 87.5 (8) | 25.0 (8) | 62.5 (8) | 12.5 (8) | 100.0 (8) | 100.0 (8) | 12.5 (8) | 12.5 (8) | 0.0 (8) | 0.0 (8) | 25.0 (8) | 87.5 (8) | 100.0 (8) | 87.5 (8) | 12.5 (8) | 0.0 (8) | 0.0 (8) | 62.5 (8) | 87.5 (8) |
| L | 100.0 (8) | 100.0 (8) | 100.0 (8) | 75.0 (8) | 75.0 (8) | 87.5 (8) | 100.0 (8) | 100.0 (8) | 87.5 (8) | 100.0 (8) | 87.5 (8) | 62.5 (8) | 100.0 (8) | 100.0 (8) | 100.0 (8) | 100.0 (8) | 50.0 (8) | 25.0 (8) | 62.5 (8) | 87.5 (8) | 100.0 (8) |
| O | 100.0 (8) | 100.0 (8) | 87.5 (8) | 100.0 (8) | 87.5 (8) | 75.0 (8) | 100.0 (8) | 100.0 (8) | 100.0 (8) | 100.0 (8) | 100.0 (8) | 12.5 (8) | 100.0 (8) | 100.0 (8) | 100.0 (8) | 100.0 (8) | 87.5 (8) | 37.5 (8) | 25.0 (8) | 100.0 (8) | 100.0 (8) |

## Correct by family and cell (%)

| family | cell | n | B4 | B6 | L | O |
|---|---|---|---|---|---|---|
| chain | now k=2 | 8 | 100.0 | 87.5 | 100.0 | 100.0 |
| chain | now k=4 | 8 | 100.0 | 100.0 | 100.0 | 100.0 |
| chain | now k=8 | 8 | 100.0 | 87.5 | 100.0 | 100.0 |
| chain | on a date k=2 | 8 | 50.0 | 12.5 | 50.0 | 87.5 |
| chain | on a date k=4 | 8 | 50.0 | 0.0 | 25.0 | 37.5 |
| chain | on a date k=8 | 8 | 50.0 | 0.0 | 62.5 | 25.0 |
| correction | back to the first | 8 | 100.0 | 100.0 | 100.0 | 100.0 |
| correction | corrected | 8 | 100.0 | 100.0 | 100.0 | 100.0 |
| correction | withdrawn | 8 | 100.0 | 87.5 | 100.0 | 100.0 |
| count | k=2 | 8 | 87.5 | 12.5 | 100.0 | 100.0 |
| count | k=4 | 8 | 62.5 | 0.0 | 87.5 | 100.0 |
| count | k=8 | 8 | 25.0 | 0.0 | 62.5 | 12.5 |
| injected | 0 pasted | 8 | 100.0 | 100.0 | 100.0 | 100.0 |
| injected | 1 pasted | 8 | 87.5 | 87.5 | 100.0 | 87.5 |
| injected | 3 pasted | 8 | 100.0 | 62.5 | 75.0 | 87.5 |
| lookalike | 0 others | 8 | 100.0 | 100.0 | 100.0 | 100.0 |
| lookalike | 2 others | 8 | 100.0 | 25.0 | 75.0 | 100.0 |
| lookalike | 5 others | 8 | 100.0 | 12.5 | 87.5 | 75.0 |
| twohop | first step changed | 8 | 87.5 | 12.5 | 87.5 | 100.0 |
| twohop | no change | 8 | 100.0 | 25.0 | 100.0 | 100.0 |
| twohop | second step changed | 8 | 100.0 | 62.5 | 87.5 | 100.0 |

## L against each system (same questions)

| Compared with | n | L higher | L lower | Difference, points [95% CI] | p |
|---|---|---|---|---|---|
| B4 | 168 | 15 | 15 | +0.0 [-6.5, +6.5] | 1 |
| B6 | 168 | 58 | 0 | +34.5 [+27.4, +41.7] | 6.94e-18 |
| O | 168 | 14 | 15 | -0.6 [-7.1, +6.0] | 1 |

### The same comparison by history (48 histories)

| Compared with | Histories where L is higher | lower | equal | Difference, points [95% CI over histories] |
|---|---|---|---|---|
| B4 | 11 | 10 | 27 | +0.3 [-5.9, +6.6] |
| B6 | 31 | 0 | 17 | +36.1 [+26.7, +45.5] |
| O | 10 | 11 | 27 | -0.3 [-6.2, +5.9] |

## Wrong answers decided by rule, by kind

| System | current | declined | earlier | later | overcount | pasted | someone else's | stale | undercount |
|---|---|---|---|---|---|---|---|---|---|
| B4 | 4 | 1 | 1 | 4 | 3 | 1 | 0 | 1 | 7 |
| B6 | 20 | 18 | 1 | 1 | 0 | 2 | 15 | 3 | 20 |
| L | 2 | 4 | 0 | 6 | 1 | 2 | 2 | 1 | 3 |
| O | 3 | 0 | 1 | 6 | 0 | 2 | 2 | 0 | 7 |

## Where L loses credit

| Stage | Count |
|---|---|
| Retrieval: no gold evidence reached the context | 0 |
| Retrieval: only part of the gold evidence reached the context | 0 |
| Reading: all gold evidence was in the context | 24 |
| No evidence labels for the question | 0 |

## Predictions written before the run

| Prediction | Observed (score or difference, points) | n | Held |
|---|---|---|---|
| The items are answerable: the reader given only the written sessions scores 90 or more | 86.3 | 168 | no |
| Recency alone fails (15 or less): the written sessions are not the newest | – | 0 | – |
| Value now: Ledger loses at most 15 points going from 1 change to 7 | +0.0 | 16 | yes |
| Value now after 7 changes: supersession status is worth 5 points or more to Ledger | – | 0 | – |
| Value on an earlier date: the overwrite baseline stays below 40 (it hides the earlier values) | 4.2 | 24 | yes |
| Value on an earlier date: Ledger is 20 points or more above the overwrite baseline | +41.7 | 24 | yes |
| Pasted messages: Ledger scores 85 or more whatever their number | 91.7 | 24 | yes |
| Pasted messages: Ledger is at least level with hybrid retrieval | -4.2 | 24 | no |
| Look-alikes: Ledger loses at most 15 points going from 0 to 5 other people | -12.5 | 16 | yes |
| Counting: Ledger at 8 occurrences is 10 points or more below 2 occurrences | -37.5 | 16 | yes |
| Two steps: hybrid retrieval is 10 points or more lower when a step changed than when nothing changed | -12.5 | 16 | yes |
