# Context results: sleep_dev_lme__e5

100 questions · context only (no reader, no judge) · profile `openai` · git `734f6b91` · frozen (build set, no freeze): True

## Main results

| System | n | Evidence turns in context % [95% CI] | All evidence % | Evidence sessions % | MRR | Hit@10 % | Context tokens | Adapter used % |
|---|---|---|---|---|---|---|---|---|
| B4 | 94 | 92.9 [88.5–96.7] | 86.2 | 98.7 | 0.755 | 96.8 | 7,974 | 0 |
| B4+A | 94 | 93.2 [88.8–97.0] | 87.2 | 98.7 | 0.804 | 96.8 | 7,971 | 72 |
| L+ | 94 | 99.5 [98.6–100.0] | 97.9 | 100.0 | 0.638 | 94.7 | 7,973 | 0 |
| L+A | 94 | 99.5 [98.6–100.0] | 97.9 | 100.0 | 0.625 | 95.7 | 7,968 | 72 |
| LS | 94 | 99.5 [98.6–100.0] | 97.9 | 100.0 | 0.625 | 95.7 | 7,964 | 72 |
| LS-noA | 94 | 99.5 [98.6–100.0] | 97.9 | 100.0 | 0.638 | 94.7 | 7,974 | 0 |
| LS-hard | 94 | 99.5 [98.6–100.0] | 97.9 | 100.0 | 0.621 | 95.7 | 7,969 | 76 |
| LS-ict | 94 | 99.3 [98.3–100.0] | 96.8 | 100.0 | 0.632 | 94.7 | 7,973 | 37 |
| LS-ungated | 94 | 99.1 [97.7–100.0] | 97.9 | 100.0 | 0.626 | 95.7 | 7,964 | 100 |

## Against L+ (same questions, paired)

| System | Metric | n | Difference [95% CI] | p | Better / worse |
|---|---|---|---|---|---|
| B4 | Evidence turns in context | 94 | -6.5 [-11.0, -2.9] | 0.001 | 0 / 12 |
| B4 | All evidence in context | 94 | -11.7 [-18.1, -5.3] | 0.001 | 0 / 11 |
| B4 | Evidence sessions in context | 94 | -1.3 [-2.9, +0.0] | 0.247 | 0 / 3 |
| B4 | MRR (top 50) | 94 | +0.118 [+0.038, +0.199] | 0.005 | 40 / 20 |
| B4 | Hit@10 | 94 | +2.1 [+0.0, +5.3] | 0.500 | 2 / 0 |
| B4+A | Evidence turns in context | 94 | -6.3 [-10.7, -2.6] | 0.001 | 0 / 11 |
| B4+A | All evidence in context | 94 | -10.6 [-17.0, -5.3] | 0.002 | 0 / 10 |
| B4+A | Evidence sessions in context | 94 | -1.3 [-2.9, +0.0] | 0.247 | 0 / 3 |
| B4+A | MRR (top 50) | 94 | +0.167 [+0.091, +0.241] | 0.000 | 40 / 14 |
| B4+A | Hit@10 | 94 | +2.1 [+0.0, +5.3] | 0.500 | 2 / 0 |
| L+A | Evidence turns in context | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| L+A | All evidence in context | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| L+A | Evidence sessions in context | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| L+A | MRR (top 50) | 94 | -0.013 [-0.038, +0.011] | 0.329 | 12 / 8 |
| L+A | Hit@10 | 94 | +1.1 [+0.0, +3.2] | 1.000 | 1 / 0 |
| LS | Evidence turns in context | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS | All evidence in context | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS | Evidence sessions in context | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS | MRR (top 50) | 94 | -0.013 [-0.038, +0.011] | 0.329 | 12 / 8 |
| LS | Hit@10 | 94 | +1.1 [+0.0, +3.2] | 1.000 | 1 / 0 |
| LS-noA | Evidence turns in context | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | All evidence in context | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | Evidence sessions in context | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | MRR (top 50) | 94 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-noA | Hit@10 | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-hard | Evidence turns in context | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-hard | All evidence in context | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-hard | Evidence sessions in context | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-hard | MRR (top 50) | 94 | -0.017 [-0.042, +0.006] | 0.186 | 11 / 11 |
| LS-hard | Hit@10 | 94 | +1.1 [+0.0, +3.2] | 1.000 | 1 / 0 |
| LS-ict | Evidence turns in context | 94 | -0.2 [-0.6, +0.0] | 1.000 | 0 / 1 |
| LS-ict | All evidence in context | 94 | -1.1 [-3.2, +0.0] | 1.000 | 0 / 1 |
| LS-ict | Evidence sessions in context | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ict | MRR (top 50) | 94 | -0.006 [-0.025, +0.013] | 0.600 | 5 / 6 |
| LS-ict | Hit@10 | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ungated | Evidence turns in context | 94 | -0.4 [-1.6, +0.5] | 1.000 | 1 / 1 |
| LS-ungated | All evidence in context | 94 | +0.0 [-3.2, +3.2] | 1.000 | 1 / 1 |
| LS-ungated | Evidence sessions in context | 94 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ungated | MRR (top 50) | 94 | -0.012 [-0.046, +0.020] | 0.481 | 14 / 14 |
| LS-ungated | Hit@10 | 94 | +1.1 [+0.0, +3.2] | 1.000 | 1 / 0 |

## Evidence turns in context by qtype (%)

| System | knowledge-update | multi-session | single-session-assistant | single-session-preference | single-session-user | temporal-reasoning |
|---|---|---|---|---|---|---|
| B4 | 100.0 (15) | 86.2 (24) | 100.0 (11) | 77.8 (6) | 100.0 (13) | 92.0 (25) |
| B4+A | 100.0 (15) | 87.2 (24) | 100.0 (11) | 77.8 (6) | 100.0 (13) | 92.0 (25) |
| L+ | 100.0 (15) | 99.3 (24) | 100.0 (11) | 94.4 (6) | 100.0 (13) | 100.0 (25) |
| L+A | 100.0 (15) | 99.3 (24) | 100.0 (11) | 94.4 (6) | 100.0 (13) | 100.0 (25) |
| LS | 100.0 (15) | 99.3 (24) | 100.0 (11) | 94.4 (6) | 100.0 (13) | 100.0 (25) |
| LS-noA | 100.0 (15) | 99.3 (24) | 100.0 (11) | 94.4 (6) | 100.0 (13) | 100.0 (25) |
| LS-hard | 100.0 (15) | 99.3 (24) | 100.0 (11) | 94.4 (6) | 100.0 (13) | 100.0 (25) |
| LS-ict | 100.0 (15) | 98.5 (24) | 100.0 (11) | 94.4 (6) | 100.0 (13) | 100.0 (25) |
| LS-ungated | 100.0 (15) | 100.0 (24) | 100.0 (11) | 86.1 (6) | 100.0 (13) | 100.0 (25) |

## Evidence turns in context by other person (%)

| System | no | yes |
|---|---|---|
| B4 | 91.8 (81) | 100.0 (13) |
| B4+A | 92.1 (81) | 100.0 (13) |
| L+ | 99.4 (81) | 100.0 (13) |
| L+A | 99.4 (81) | 100.0 (13) |
| LS | 99.4 (81) | 100.0 (13) |
| LS-noA | 99.4 (81) | 100.0 (13) |
| LS-hard | 99.4 (81) | 100.0 (13) |
| LS-ict | 99.1 (81) | 100.0 (13) |
| LS-ungated | 99.0 (81) | 100.0 (13) |

## Sleep

| Projection | Sleeps | Slots | One-value slots | Updates | Corrections | Outside claims | Said of someone else | Unresolved | Vetoed links | Tests | Held-out MRR before | after | Kept % | Regressions | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hard | 100 | 38089 | 493 | 924 | 65 | 38 | 16 | 109 | 138 | 37601 | 0.884 | 0.903 | 77 | 51 | 2875 |
| ict | 100 | 38089 | 493 | 924 | 65 | 38 | 16 | 109 | 138 | 37601 | 0.884 | 0.884 | 37 | 148 | 2132 |
| main | 100 | 38089 | 493 | 924 | 65 | 38 | 16 | 109 | 138 | 37601 | 0.884 | 0.901 | 72 | 50 | 5425 |
| noA | 100 | 38089 | 493 | 924 | 65 | 38 | 16 | 109 | 138 | 37601 | 0.884 | – | – | 0 | 59 |
| ungated | 100 | 38089 | 493 | 924 | 65 | 38 | 16 | 109 | 138 | 37601 | 0.884 | 0.901 | 100 | 52 | 1654 |

Held-out MRR is the sleep's own exam (questions made from the graph, scored against the turns each fact came from), before and after the adapter it trained; an adapter is kept only when the gate passes.

