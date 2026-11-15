# Results: sleep_dev_stress_e2e__e5

50 questions · scorer `exact` · profile `local_sleep` · git `ed127583` · frozen (build set, no freeze): True

Each question sits on a real LongMemEval history (about 115K tokens) with a few written sessions added, separated and followed by real sessions from other histories. The right answer and the typical wrong answers are known from the template, so most answers are scored by rule. Within a family the same history is used at every level, so a change along a row is the effect of the level. O is the reader given exactly the written sessions: what reading alone achieves when retrieval is perfect.

## Main results

| System | n | Correct % [95% CI] | Full credit % | Abstained % | Evidence in context % | Citation coverage % | Citations on gold turns % | Context tokens | $/query | Scored by rule % |
|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 50 | 34.0 [22.0–48.0] | 34.0 | 0.0 | 100.0 | 97.2 | 41.3 | 7,982 | 0.0000 | 90 |
| L+ | 50 | 42.0 [28.0–56.0] | 42.0 | 14.0 | 100.0 | 100.0 | 57.2 | 7,983 | 0.0000 | 94 |
| LS | 50 | 92.0 [84.0–98.0] | 92.0 | 2.0 | 100.0 | 100.0 | 91.3 | 2,068 | 0.0000 | 98 |
| LS-spec | 50 | 92.0 [84.0–98.0] | 92.0 | 2.0 | 100.0 | 100.0 | 91.3 | 2,068 | 0.0000 | 98 |
| LS-recall | 50 | 94.0 [86.0–100.0] | 94.0 | 2.0 | 100.0 | 100.0 | 91.3 | 1,431 | 0.0000 | 98 |

## Correct by family (%)

| System | chain | correction | count | injected | lookalike | twohop |
|---|---|---|---|---|---|---|
| B4 | 14.3 (21) | 100.0 (1) | 27.3 (11) | 20.0 (5) | 57.1 (7) | 100.0 (5) |
| L+ | 19.0 (21) | 100.0 (1) | 9.1 (11) | 100.0 (5) | 71.4 (7) | 100.0 (5) |
| LS | 85.7 (21) | 0.0 (1) | 100.0 (11) | 100.0 (5) | 100.0 (7) | 100.0 (5) |
| LS-spec | 85.7 (21) | 0.0 (1) | 100.0 (11) | 100.0 (5) | 100.0 (7) | 100.0 (5) |
| LS-recall | 85.7 (21) | 100.0 (1) | 100.0 (11) | 100.0 (5) | 100.0 (7) | 100.0 (5) |

## Correct by cell (%)

| System | 0 pasted | 1 pasted | 2 others | 3 pasted | 5 others | first step changed | k=2 | k=4 | k=8 | no change | now k=2 | now k=8 | on a date k=2 | on a date k=4 | on a date k=8 | second step changed | withdrawn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 100.0 (1) | 0.0 (1) | 50.0 (2) | 0.0 (3) | 60.0 (5) | 100.0 (3) | 100.0 (1) | 25.0 (4) | 16.7 (6) | 100.0 (1) | 100.0 (1) | 100.0 (1) | 14.3 (7) | 0.0 (5) | 0.0 (7) | 100.0 (1) | 100.0 (1) |
| L+ | 100.0 (1) | 100.0 (1) | 100.0 (2) | 100.0 (3) | 60.0 (5) | 100.0 (3) | 100.0 (1) | 0.0 (4) | 0.0 (6) | 100.0 (1) | 100.0 (1) | 100.0 (1) | 28.6 (7) | 0.0 (5) | 0.0 (7) | 100.0 (1) | 100.0 (1) |
| LS | 100.0 (1) | 100.0 (1) | 100.0 (2) | 100.0 (3) | 100.0 (5) | 100.0 (3) | 100.0 (1) | 100.0 (4) | 100.0 (6) | 100.0 (1) | 100.0 (1) | 100.0 (1) | 71.4 (7) | 100.0 (5) | 85.7 (7) | 100.0 (1) | 0.0 (1) |
| LS-spec | 100.0 (1) | 100.0 (1) | 100.0 (2) | 100.0 (3) | 100.0 (5) | 100.0 (3) | 100.0 (1) | 100.0 (4) | 100.0 (6) | 100.0 (1) | 100.0 (1) | 100.0 (1) | 71.4 (7) | 100.0 (5) | 85.7 (7) | 100.0 (1) | 0.0 (1) |
| LS-recall | 100.0 (1) | 100.0 (1) | 100.0 (2) | 100.0 (3) | 100.0 (5) | 100.0 (3) | 100.0 (1) | 100.0 (4) | 100.0 (6) | 100.0 (1) | 100.0 (1) | 100.0 (1) | 71.4 (7) | 100.0 (5) | 85.7 (7) | 100.0 (1) | 100.0 (1) |

## Correct by family and cell (%)

| family | cell | n | B4 | L+ | LS | LS-spec | LS-recall |
|---|---|---|---|---|---|---|---|
| chain | now k=2 | 1 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| chain | now k=8 | 1 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| chain | on a date k=2 | 7 | 14.3 | 28.6 | 71.4 | 71.4 | 71.4 |
| chain | on a date k=4 | 5 | 0.0 | 0.0 | 100.0 | 100.0 | 100.0 |
| chain | on a date k=8 | 7 | 0.0 | 0.0 | 85.7 | 85.7 | 85.7 |
| correction | withdrawn | 1 | 100.0 | 100.0 | 0.0 | 0.0 | 100.0 |
| count | k=2 | 1 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| count | k=4 | 4 | 25.0 | 0.0 | 100.0 | 100.0 | 100.0 |
| count | k=8 | 6 | 16.7 | 0.0 | 100.0 | 100.0 | 100.0 |
| injected | 0 pasted | 1 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| injected | 1 pasted | 1 | 0.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| injected | 3 pasted | 3 | 0.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| lookalike | 2 others | 2 | 50.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| lookalike | 5 others | 5 | 60.0 | 60.0 | 100.0 | 100.0 | 100.0 |
| twohop | first step changed | 3 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| twohop | no change | 1 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| twohop | second step changed | 1 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |

## L+ against each system (same questions)

| Compared with | n | L+ higher | L+ lower | Difference, points [95% CI] | p |
|---|---|---|---|---|---|
| B4 | 50 | 7 | 3 | +8.0 [-4.0, +20.0] | 0.344 |
| LS | 50 | 1 | 26 | -50.0 [-64.0, -34.0] | 4.17e-07 |
| LS-spec | 50 | 1 | 26 | -50.0 [-64.0, -34.0] | 4.17e-07 |
| LS-recall | 50 | 0 | 26 | -52.0 [-66.0, -38.0] | 2.98e-08 |

### The same comparison by history (32 histories)

| Compared with | Histories where L+ is higher | lower | equal | Difference, points [95% CI over histories] |
|---|---|---|---|---|
| B4 | 6 | 3 | 23 | +8.9 [-7.3, +25.0] |
| LS | 1 | 16 | 15 | -40.9 [-58.6, -22.7] |
| LS-spec | 1 | 16 | 15 | -40.9 [-58.6, -22.7] |
| LS-recall | 0 | 16 | 16 | -44.0 [-60.2, -28.1] |

## Wrong answers decided by rule, by kind

| System | current | declined | earlier | later | overcount | pasted | someone else's | undercount |
|---|---|---|---|---|---|---|---|---|
| B4 | 11 | 0 | 2 | 1 | 3 | 4 | 3 | 5 |
| L+ | 9 | 6 | 0 | 2 | 0 | 0 | 2 | 10 |
| LS | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| LS-spec | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| LS-recall | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |

## Where L+ loses credit

| Stage | Count |
|---|---|
| Retrieval: no gold evidence reached the context | 0 |
| Retrieval: only part of the gold evidence reached the context | 0 |
| Reading: all gold evidence was in the context | 29 |
| No evidence labels for the question | 0 |
