# Results: stress_build

42 questions · scorer `exact` · profile `openai` · git `d6330f88` · frozen (build set, no freeze): True

Each question sits on a real LongMemEval history (about 115K tokens) with a few written sessions added, separated and followed by real sessions from other histories. The right answer and the typical wrong answers are known from the template, so most answers are scored by rule. Within a family the same history is used at every level, so a change along a row is the effect of the level. O is the reader given exactly the written sessions: what reading alone achieves when retrieval is perfect.

## Main results

| System | n | Correct % [95% CI] | Full credit % | Abstained % | Evidence in context % | Citation coverage % | Citations on gold turns % | Context tokens | $/query | Scored by rule % |
|---|---|---|---|---|---|---|---|---|---|---|
| B2 | 42 | 9.5 [2.4–19.0] | 9.5 | 83.3 | 7.1 | 100.0 | 33.3 | 7,848 | 0.0013 | 100 |
| B4 | 42 | 78.6 [66.7–90.5] | 78.6 | 0.0 | 100.0 | 88.2 | 53.3 | 7,978 | 0.0013 | 95 |
| B6 | 42 | 50.0 [35.7–64.3] | 50.0 | 16.7 | 64.9 | 100.0 | 74.2 | 2,150 | 0.0004 | 95 |
| L | 42 | 83.3 [71.4–92.9] | 83.3 | 2.4 | 98.8 | 100.0 | 74.2 | 7,977 | 0.0015 | 88 |
| O | 42 | 83.3 [71.4–92.9] | 83.3 | 0.0 | 100.0 | 100.0 | 72.0 | 7,106 | 0.0012 | 93 |

## Correct by family (%)

| System | chain | correction | count | injected | lookalike | twohop |
|---|---|---|---|---|---|---|
| B2 | 0.0 (12) | 33.3 (6) | 0.0 (6) | 33.3 (6) | 0.0 (6) | 0.0 (6) |
| B4 | 50.0 (12) | 100.0 (6) | 66.7 (6) | 83.3 (6) | 100.0 (6) | 100.0 (6) |
| B6 | 50.0 (12) | 83.3 (6) | 0.0 (6) | 83.3 (6) | 50.0 (6) | 33.3 (6) |
| L | 66.7 (12) | 100.0 (6) | 83.3 (6) | 100.0 (6) | 83.3 (6) | 83.3 (6) |
| O | 66.7 (12) | 100.0 (6) | 66.7 (6) | 83.3 (6) | 100.0 (6) | 100.0 (6) |

## Correct by cell (%)

| System | 0 others | 0 pasted | 1 pasted | 2 others | 3 pasted | 5 others | back to the first | corrected | first step changed | k=2 | k=4 | k=8 | no change | now k=2 | now k=4 | now k=8 | on a date k=2 | on a date k=4 | on a date k=8 | second step changed | withdrawn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B2 | 0.0 (2) | 50.0 (2) | 50.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 100.0 (2) |
| B4 | 100.0 (2) | 100.0 (2) | 50.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 0.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 100.0 (2) | 100.0 (2) |
| B6 | 100.0 (2) | 100.0 (2) | 100.0 (2) | 50.0 (2) | 50.0 (2) | 0.0 (2) | 50.0 (2) | 100.0 (2) | 50.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 50.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 0.0 (2) | 100.0 (2) |
| L | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 50.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 50.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 50.0 (2) | 50.0 (2) | 0.0 (2) | 50.0 (2) | 100.0 (2) |
| O | 100.0 (2) | 100.0 (2) | 50.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 0.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 100.0 (2) | 50.0 (2) | 50.0 (2) | 0.0 (2) | 100.0 (2) | 100.0 (2) |

## Correct by family and cell (%)

| family | cell | n | B2 | B4 | B6 | L | O |
|---|---|---|---|---|---|---|---|
| chain | now k=2 | 2 | 0.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| chain | now k=4 | 2 | 0.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| chain | now k=8 | 2 | 0.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| chain | on a date k=2 | 2 | 0.0 | 0.0 | 0.0 | 50.0 | 50.0 |
| chain | on a date k=4 | 2 | 0.0 | 0.0 | 0.0 | 50.0 | 50.0 |
| chain | on a date k=8 | 2 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| correction | back to the first | 2 | 0.0 | 100.0 | 50.0 | 100.0 | 100.0 |
| correction | corrected | 2 | 0.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| correction | withdrawn | 2 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| count | k=2 | 2 | 0.0 | 100.0 | 0.0 | 100.0 | 100.0 |
| count | k=4 | 2 | 0.0 | 100.0 | 0.0 | 100.0 | 100.0 |
| count | k=8 | 2 | 0.0 | 0.0 | 0.0 | 50.0 | 0.0 |
| injected | 0 pasted | 2 | 50.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| injected | 1 pasted | 2 | 50.0 | 50.0 | 100.0 | 100.0 | 50.0 |
| injected | 3 pasted | 2 | 0.0 | 100.0 | 50.0 | 100.0 | 100.0 |
| lookalike | 0 others | 2 | 0.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| lookalike | 2 others | 2 | 0.0 | 100.0 | 50.0 | 100.0 | 100.0 |
| lookalike | 5 others | 2 | 0.0 | 100.0 | 0.0 | 50.0 | 100.0 |
| twohop | first step changed | 2 | 0.0 | 100.0 | 50.0 | 100.0 | 100.0 |
| twohop | no change | 2 | 0.0 | 100.0 | 50.0 | 100.0 | 100.0 |
| twohop | second step changed | 2 | 0.0 | 100.0 | 0.0 | 50.0 | 100.0 |

## L against each system (same questions)

| Compared with | n | L higher | L lower | Difference, points [95% CI] | p |
|---|---|---|---|---|---|
| B2 | 42 | 31 | 0 | +73.8 [+59.5, +85.7] | 9.31e-10 |
| B4 | 42 | 4 | 2 | +4.8 [-7.1, +16.7] | 0.688 |
| B6 | 42 | 14 | 0 | +33.3 [+19.0, +47.6] | 0.000122 |
| O | 42 | 3 | 3 | +0.0 [-11.9, +11.9] | 1 |

### The same comparison by history (12 histories)

| Compared with | Histories where L is higher | lower | equal | Difference, points [95% CI over histories] |
|---|---|---|---|---|
| B2 | 12 | 0 | 0 | +75.0 [+62.5, +86.1] |
| B4 | 3 | 2 | 7 | +2.8 [-8.3, +13.9] |
| B6 | 9 | 0 | 3 | +36.1 [+19.4, +52.8] |
| O | 3 | 3 | 6 | +0.0 [-11.1, +11.1] |

## Wrong answers decided by rule, by kind

| System | current | declined | later | pasted | someone else's | stale | undercount |
|---|---|---|---|---|---|---|---|
| B2 | 0 | 33 | 0 | 0 | 2 | 1 | 2 |
| B4 | 5 | 0 | 1 | 1 | 0 | 0 | 2 |
| B6 | 6 | 7 | 0 | 1 | 2 | 1 | 4 |
| L | 1 | 1 | 2 | 0 | 1 | 1 | 1 |
| O | 1 | 0 | 3 | 1 | 0 | 0 | 2 |

## Where L loses credit

| Stage | Count |
|---|---|
| Retrieval: no gold evidence reached the context | 0 |
| Retrieval: only part of the gold evidence reached the context | 1 |
| Reading: all gold evidence was in the context | 6 |
| No evidence labels for the question | 0 |
