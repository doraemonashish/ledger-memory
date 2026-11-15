# Results: sleep_fc_sample__e5

100 questions · scorer `substring` · profile `local_sleep` · git `ed127583` · frozen (sleep-frozen): True

FactConsolidation gives the system a numbered list of short facts in which later facts contradict earlier ones, then asks about the final state, in one step (single-hop) or by chaining two to four facts (multi-hop). The facts are deliberately false about the real world. Scored by the benchmark's rule: the gold answer appears in the response. `versions` is how many times the asked fact was stated (single-hop only).

## Main results

| System | n | Substring match % [95% CI] | Full credit % | Abstained % | Evidence in context % | Citation coverage % | Citations on gold turns % | Context tokens | $/query | Scored by rule % |
|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 100 | 60.0 [51.0–70.0] | 60.0 | 3.0 | 93.9 | 100.0 | 30.7 | 7,953 | 0.0000 | 100 |
| L+ | 100 | 42.0 [33.0–52.0] | 42.0 | 18.0 | 95.9 | 100.0 | 46.3 | 7,962 | 0.0000 | 100 |
| LS | 99 | 71.7 [62.6–80.8] | 71.7 | 8.1 | 96.9 | 100.0 | 73.5 | 4,340 | 0.0000 | 100 |
| LS-spec | 99 | 70.7 [61.6–79.8] | 70.7 | 8.1 | 93.8 | 100.0 | 72.9 | 3,938 | 0.0000 | 100 |
| LS-recall | 99 | 70.7 [61.6–79.8] | 70.7 | 8.1 | 93.8 | 100.0 | 72.9 | 3,938 | 0.0000 | 100 |

## Substring match by hop (%)

| System | single |
|---|---|
| B4 | 60.0 (100) |
| L+ | 42.0 (100) |
| LS | 71.7 (99) |
| LS-spec | 70.7 (99) |
| LS-recall | 70.7 (99) |

## Substring match by versions (%)

| System | 1 | 2 |
|---|---|---|
| B4 | 88.6 (35) | 44.4 (63) |
| L+ | 82.9 (35) | 17.5 (63) |
| LS | 97.1 (34) | 60.3 (63) |
| LS-spec | 97.1 (34) | 58.7 (63) |
| LS-recall | 97.1 (34) | 58.7 (63) |

## Substring match by length (%)

| System | 32k |
|---|---|
| B4 | 60.0 (100) |
| L+ | 42.0 (100) |
| LS | 71.7 (99) |
| LS-spec | 70.7 (99) |
| LS-recall | 70.7 (99) |

## Substring match by hop and versions (%)

| hop | versions | n | B4 | L+ | LS | LS-spec | LS-recall |
|---|---|---|---|---|---|---|---|
| single | 1 | 35 | 88.6 | 82.9 | 97.1 | 97.1 | 97.1 |
| single | 2 | 63 | 44.4 | 17.5 | 60.3 | 58.7 | 58.7 |
| single | – | 2 | 50.0 | 100.0 | 0.0 | 0.0 | 0.0 |

## L+ against each system (same questions)

| Compared with | n | L+ higher | L+ lower | Difference, points [95% CI] | p |
|---|---|---|---|---|---|
| B4 | 100 | 8 | 26 | -18.0 [-29.0, -7.0] | 0.00294 |
| LS | 99 | 2 | 32 | -30.3 [-40.4, -20.2] | 6.94e-08 |
| LS-spec | 99 | 2 | 31 | -29.3 [-39.4, -19.2] | 1.31e-07 |
| LS-recall | 99 | 2 | 31 | -29.3 [-39.4, -19.2] | 1.31e-07 |

These questions come from 1 history; the intervals resample questions and say nothing about other histories.

## Wrong answers decided by rule, by kind

| System | miss | stale |
|---|---|---|
| B4 | 11 | 29 |
| L+ | 18 | 40 |
| LS | 11 | 17 |
| LS-spec | 11 | 18 |
| LS-recall | 11 | 18 |

## Where L+ loses credit

| Stage | Count |
|---|---|
| Retrieval: no gold evidence reached the context | 4 |
| Retrieval: only part of the gold evidence reached the context | 0 |
| Reading: all gold evidence was in the context | 54 |
| No evidence labels for the question | 0 |

## Predictions written before the run

| Prediction | Observed (score or difference, points) | n | Held |
|---|---|---|---|
| LS at least level with hybrid retrieval | +12.1 | 99 | yes |
| LS at least level with L+ | +30.3 | 99 | yes |
| Speculative answering costs at most 2 points | -1.0 | 99 | yes |
| LS-recall at least level with LS (written before LS-recall's first FactConsolidation run) | -1.0 | 99 | no |
