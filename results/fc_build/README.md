# Results: fc_build

60 questions · scorer `substring` · profile `openai` · git `8403600b` · frozen (build set, no freeze): True

FactConsolidation gives the system a numbered list of short facts in which later facts contradict earlier ones, then asks about the final state, in one step (single-hop) or by chaining two to four facts (multi-hop). The facts are deliberately false about the real world. Scored by the benchmark's rule: the gold answer appears in the response. `versions` is how many times the asked fact was stated (single-hop only).

## Main results

| System | n | Substring match % [95% CI] | Full credit % | Abstained % | Evidence in context % | Citation coverage % | Citations on gold turns % | Context tokens | $/query | Scored by rule % |
|---|---|---|---|---|---|---|---|---|---|---|
| B1t | 60 | 35.0 [23.3–46.7] | 35.0 | 5.0 | 100.0 | 0.0 | – | 7,182 | 0.0012 | 100 |
| B4 | 60 | 38.3 [26.7–50.0] | 38.3 | 3.3 | 100.0 | 0.0 | – | 5,913 | 0.0010 | 100 |
| L | 60 | 23.3 [13.3–35.0] | 23.3 | 8.3 | 100.0 | 100.0 | 45.8 | 7,404 | 0.0016 | 100 |

## Substring match by hop (%)

| System | multi | single |
|---|---|---|
| B1t | 20.0 (30) | 50.0 (30) |
| B4 | 33.3 (30) | 43.3 (30) |
| L | 6.7 (30) | 40.0 (30) |

## Substring match by versions (%)

| System | 1 | 2 |
|---|---|---|
| B1t | 100.0 (6) | 37.5 (24) |
| B4 | 83.3 (6) | 33.3 (24) |
| L | 83.3 (6) | 29.2 (24) |

## Substring match by length (%)

| System | 6k |
|---|---|
| B1t | 35.0 (60) |
| B4 | 38.3 (60) |
| L | 23.3 (60) |

## Substring match by hop and versions (%)

| hop | versions | n | B1t | B4 | L |
|---|---|---|---|---|---|
| multi | – | 30 | 20.0 | 33.3 | 6.7 |
| single | 1 | 6 | 100.0 | 83.3 | 83.3 |
| single | 2 | 24 | 37.5 | 33.3 | 29.2 |

## L against each system (same questions)

| Compared with | n | L higher | L lower | Difference, points [95% CI] | p |
|---|---|---|---|---|---|
| B1t | 60 | 8 | 15 | -11.7 [-26.7, +3.3] | 0.21 |
| B4 | 60 | 7 | 16 | -15.0 [-30.0, +0.0] | 0.0931 |

These questions come from 1 history; the intervals resample questions and say nothing about other histories.

## Wrong answers decided by rule, by kind

| System | miss | stale |
|---|---|---|
| B1t | 26 | 13 |
| B4 | 26 | 11 |
| L | 31 | 15 |

## Where L loses credit

| Stage | Count |
|---|---|
| Retrieval: no gold evidence reached the context | 0 |
| Retrieval: only part of the gold evidence reached the context | 0 |
| Reading: all gold evidence was in the context | 18 |
| No evidence labels for the question | 28 |
