# Context results: sleep_build_fc__e5

60 questions · context only (no reader, no judge) · profile `openai` · git `734f6b91` · frozen (build set, no freeze): True

FactConsolidation gives the system a numbered list of short facts in which later facts contradict earlier ones, then asks about the final state, in one step (single-hop) or by chaining two to four facts (multi-hop). The facts are deliberately false about the real world. Scored by the benchmark's rule: the gold answer appears in the response. `versions` is how many times the asked fact was stated (single-hop only).

## Main results

| System | n | Evidence turns in context % [95% CI] | All evidence % | Evidence sessions % | MRR | Hit@10 % | Context tokens | Adapter used % |
|---|---|---|---|---|---|---|---|---|
| B4 | 30 | 100.0 [100.0–100.0] | 100.0 | 100.0 | 0.626 | 100.0 | 5,911 | 0 |
| B4+A | 30 | 100.0 [100.0–100.0] | 100.0 | 100.0 | 0.626 | 100.0 | 5,911 | 0 |
| L+ | 30 | 100.0 [100.0–100.0] | 100.0 | 100.0 | 0.334 | 93.3 | 7,286 | 0 |
| L+A | 30 | 100.0 [100.0–100.0] | 100.0 | 100.0 | 0.334 | 93.3 | 7,286 | 0 |
| LS | 30 | 100.0 [100.0–100.0] | 100.0 | 100.0 | 0.334 | 93.3 | 7,418 | 0 |
| LS-noA | 30 | 100.0 [100.0–100.0] | 100.0 | 100.0 | 0.334 | 93.3 | 7,418 | 0 |
| LS-hard | 30 | 100.0 [100.0–100.0] | 100.0 | 100.0 | 0.334 | 93.3 | 7,418 | 0 |
| LS-ict | 30 | 100.0 [100.0–100.0] | 100.0 | 100.0 | 0.334 | 93.3 | 7,418 | 0 |
| LS-ungated | 30 | 100.0 [100.0–100.0] | 100.0 | 100.0 | 0.334 | 93.3 | 7,418 | 0 |

## Against L+ (same questions, paired)

| System | Metric | n | Difference [95% CI] | p | Better / worse |
|---|---|---|---|---|---|
| B4 | Evidence turns in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| B4 | All evidence in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| B4 | Evidence sessions in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| B4 | MRR (top 50) | 30 | +0.292 [+0.153, +0.427] | 0.000 | 23 / 4 |
| B4 | Hit@10 | 30 | +6.7 [+0.0, +16.7] | 0.500 | 2 / 0 |
| B4+A | Evidence turns in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| B4+A | All evidence in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| B4+A | Evidence sessions in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| B4+A | MRR (top 50) | 30 | +0.292 [+0.153, +0.427] | 0.000 | 23 / 4 |
| B4+A | Hit@10 | 30 | +6.7 [+0.0, +16.7] | 0.500 | 2 / 0 |
| L+A | Evidence turns in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| L+A | All evidence in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| L+A | Evidence sessions in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| L+A | MRR (top 50) | 30 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| L+A | Hit@10 | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS | Evidence turns in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS | All evidence in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS | Evidence sessions in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS | MRR (top 50) | 30 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS | Hit@10 | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | Evidence turns in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | All evidence in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | Evidence sessions in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | MRR (top 50) | 30 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-noA | Hit@10 | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-hard | Evidence turns in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-hard | All evidence in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-hard | Evidence sessions in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-hard | MRR (top 50) | 30 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-hard | Hit@10 | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ict | Evidence turns in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ict | All evidence in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ict | Evidence sessions in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ict | MRR (top 50) | 30 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-ict | Hit@10 | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ungated | Evidence turns in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ungated | All evidence in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ungated | Evidence sessions in context | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ungated | MRR (top 50) | 30 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-ungated | Hit@10 | 30 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |

## Evidence turns in context by other person (%)

| System | no | yes |
|---|---|---|
| B4 | 100.0 (14) | 100.0 (16) |
| B4+A | 100.0 (14) | 100.0 (16) |
| L+ | 100.0 (14) | 100.0 (16) |
| L+A | 100.0 (14) | 100.0 (16) |
| LS | 100.0 (14) | 100.0 (16) |
| LS-noA | 100.0 (14) | 100.0 (16) |
| LS-hard | 100.0 (14) | 100.0 (16) |
| LS-ict | 100.0 (14) | 100.0 (16) |
| LS-ungated | 100.0 (14) | 100.0 (16) |

## Evidence turns in context by versions (%)

| System | 1 | 2 |
|---|---|---|
| B4 | 100.0 (6) | 100.0 (24) |
| B4+A | 100.0 (6) | 100.0 (24) |
| L+ | 100.0 (6) | 100.0 (24) |
| L+A | 100.0 (6) | 100.0 (24) |
| LS | 100.0 (6) | 100.0 (24) |
| LS-noA | 100.0 (6) | 100.0 (24) |
| LS-hard | 100.0 (6) | 100.0 (24) |
| LS-ict | 100.0 (6) | 100.0 (24) |
| LS-ungated | 100.0 (6) | 100.0 (24) |

## Sleep

| Projection | Sleeps | Slots | One-value slots | Updates | Corrections | Outside claims | Said of someone else | Unresolved | Vetoed links | Tests | Held-out MRR before | after | Kept % | Regressions | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hard | 1 | 252 | 202 | 91 | 0 | 23 | 0 | 1 | 10 | 252 | 0.742 | – | 0 | 0 | 0 |
| ict | 1 | 252 | 202 | 91 | 0 | 23 | 0 | 1 | 10 | 252 | 0.742 | – | 0 | 0 | 0 |
| main | 1 | 252 | 202 | 91 | 0 | 23 | 0 | 1 | 10 | 252 | 0.742 | – | 0 | 0 | 0 |
| noA | 1 | 252 | 202 | 91 | 0 | 23 | 0 | 1 | 10 | 252 | 0.742 | – | – | 0 | 0 |
| ungated | 1 | 252 | 202 | 91 | 0 | 23 | 0 | 1 | 10 | 252 | 0.742 | – | 0 | 0 | 0 |

Held-out MRR is the sleep's own exam (questions made from the graph, scored against the turns each fact came from), before and after the adapter it trained; an adapter is kept only when the gate passes.

