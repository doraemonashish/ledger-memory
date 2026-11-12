# Results: fc_test

200 questions · scorer `substring` · profile `openai` · git `8403600b` · frozen (hard-frozen): True

FactConsolidation gives the system a numbered list of short facts in which later facts contradict earlier ones, then asks about the final state, in one step (single-hop) or by chaining two to four facts (multi-hop). The facts are deliberately false about the real world. Scored by the benchmark's rule: the gold answer appears in the response. `versions` is how many times the asked fact was stated (single-hop only).

## Main results

| System | n | Substring match % [95% CI] | Full credit % | Abstained % | Evidence in context % | Citation coverage % | Citations on gold turns % | Context tokens | $/query | Scored by rule % |
|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 200 | 28.5 [22.5–35.0] | 28.5 | 14.0 | 93.9 | 24.4 | 29.6 | 7,953 | 0.0013 | 100 |
| L | 200 | 26.0 [20.0–32.0] | 26.0 | 17.5 | 95.9 | 100.0 | 50.1 | 7,963 | 0.0017 | 100 |

## Substring match by hop (%)

| System | multi | single |
|---|---|---|
| B4 | 4.0 (100) | 53.0 (100) |
| L | 0.0 (100) | 52.0 (100) |

## Substring match by versions (%)

| System | 1 | 2 |
|---|---|---|
| B4 | 88.6 (35) | 31.7 (63) |
| L | 88.6 (35) | 30.2 (63) |

## Substring match by length (%)

| System | 32k |
|---|---|
| B4 | 28.5 (200) |
| L | 26.0 (200) |

## Substring match by hop and versions (%)

| hop | versions | n | B4 | L |
|---|---|---|---|---|
| multi | – | 100 | 4.0 | 0.0 |
| single | 1 | 35 | 88.6 | 88.6 |
| single | 2 | 63 | 31.7 | 30.2 |
| single | – | 2 | 100.0 | 100.0 |

## L against each system (same questions)

| Compared with | n | L higher | L lower | Difference, points [95% CI] | p |
|---|---|---|---|---|---|
| B4 | 200 | 15 | 20 | -2.5 [-8.5, +3.5] | 0.5 |

These questions come from 1 history; the intervals resample questions and say nothing about other histories.

## Wrong answers decided by rule, by kind

| System | miss | stale |
|---|---|---|
| B4 | 102 | 41 |
| L | 106 | 42 |

## Where L loses credit

| Stage | Count |
|---|---|
| Retrieval: no gold evidence reached the context | 3 |
| Retrieval: only part of the gold evidence reached the context | 0 |
| Reading: all gold evidence was in the context | 45 |
| No evidence labels for the question | 100 |

## Predictions written before the run

| Prediction | Observed (score or difference, points) | n | Held |
|---|---|---|---|
| Multi-hop stays below 30% for Ledger | 0.0 | 100 | yes |
| Multi-hop stays below 30% for hybrid retrieval | 4.0 | 100 | yes |
| Ledger does not beat hybrid retrieval here (difference at most +2) | -2.5 | 200 | yes |
| Switching supersession off changes Ledger by less than 3 points | – | 0 | – |
| Hybrid retrieval, single-hop: facts stated once beat overwritten facts by 10 points or more | +56.8 | 98 | yes |
