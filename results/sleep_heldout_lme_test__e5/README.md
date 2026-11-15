# Context results: sleep_heldout_lme_test__e5

150 questions · context only (no reader, no judge) · profile `openai` · git `ed127583` · frozen (sleep-frozen): True

## Main results

| System | n | Evidence turns in context % [95% CI] | All evidence % | Evidence sessions % | MRR | Hit@10 % | Context tokens | Adapter used % |
|---|---|---|---|---|---|---|---|---|
| B4 | 141 | 94.0 [91.0–96.7] | 87.2 | 97.3 | 0.737 | 96.5 | 7,972 | 0 |
| B4+A | 141 | 93.7 [90.4–96.6] | 87.9 | 97.6 | 0.737 | 97.2 | 7,962 | 74 |
| L+ | 141 | 97.6 [95.5–99.3] | 94.3 | 99.8 | 0.672 | 97.2 | 7,974 | 0 |
| L+A | 141 | 97.7 [95.8–99.3] | 94.3 | 100.0 | 0.664 | 98.6 | 7,964 | 74 |
| LS | 141 | 97.7 [95.8–99.3] | 94.3 | 100.0 | 0.664 | 98.6 | 7,969 | 74 |
| LS-recall | 141 | 97.7 [95.8–99.3] | 94.3 | 100.0 | 0.771 | 97.9 | 7,969 | 74 |
| LS-orders | 141 | 98.1 [96.3–99.5] | 95.0 | 100.0 | 0.786 | 97.9 | 7,974 | 74 |
| LS-noA | 141 | 97.6 [95.5–99.3] | 94.3 | 99.8 | 0.672 | 97.2 | 7,975 | 0 |
| LS-hard | 141 | 98.8 [97.7–99.6] | 95.7 | 100.0 | 0.667 | 97.9 | 7,970 | 77 |
| LS-ict | 141 | 97.6 [95.5–99.3] | 94.3 | 99.8 | 0.666 | 97.9 | 7,972 | 29 |
| LS-ungated | 141 | 99.2 [98.4–99.8] | 96.5 | 100.0 | 0.655 | 97.9 | 7,966 | 100 |

## Against L+ (same questions, paired)

| System | Metric | n | Difference [95% CI] | p | Better / worse |
|---|---|---|---|---|---|
| B4 | Evidence turns in context | 141 | -3.6 [-6.3, -1.4] | 0.002 | 1 / 12 |
| B4 | All evidence in context | 141 | -7.1 [-11.3, -2.8] | 0.002 | 0 / 10 |
| B4 | Evidence sessions in context | 141 | -2.4 [-4.7, -0.7] | 0.015 | 0 / 7 |
| B4 | MRR (top 50) | 141 | +0.064 [+0.006, +0.124] | 0.033 | 50 / 29 |
| B4 | Hit@10 | 141 | -0.7 [-4.3, +2.1] | 1.000 | 2 / 3 |
| B4+A | Evidence turns in context | 141 | -3.9 [-6.9, -1.5] | 0.002 | 1 / 11 |
| B4+A | All evidence in context | 141 | -6.4 [-10.6, -2.8] | 0.004 | 0 / 9 |
| B4+A | Evidence sessions in context | 141 | -2.2 [-4.5, -0.5] | 0.030 | 0 / 6 |
| B4+A | MRR (top 50) | 141 | +0.065 [+0.008, +0.121] | 0.030 | 49 / 30 |
| B4+A | Hit@10 | 141 | +0.0 [-2.8, +2.8] | 1.000 | 2 / 2 |
| L+A | Evidence turns in context | 141 | +0.1 [-1.1, +1.4] | 1.000 | 1 / 1 |
| L+A | All evidence in context | 141 | +0.0 [-2.1, +2.1] | 1.000 | 1 / 1 |
| L+A | Evidence sessions in context | 141 | +0.2 [+0.0, +0.7] | 1.000 | 1 / 0 |
| L+A | MRR (top 50) | 141 | -0.008 [-0.039, +0.022] | 0.593 | 22 / 20 |
| L+A | Hit@10 | 141 | +1.4 [+0.0, +3.5] | 0.500 | 2 / 0 |
| LS | Evidence turns in context | 141 | +0.1 [-1.1, +1.4] | 1.000 | 1 / 1 |
| LS | All evidence in context | 141 | +0.0 [-2.1, +2.1] | 1.000 | 1 / 1 |
| LS | Evidence sessions in context | 141 | +0.2 [+0.0, +0.7] | 1.000 | 1 / 0 |
| LS | MRR (top 50) | 141 | -0.008 [-0.039, +0.022] | 0.593 | 22 / 20 |
| LS | Hit@10 | 141 | +1.4 [+0.0, +3.5] | 0.500 | 2 / 0 |
| LS-recall | Evidence turns in context | 141 | +0.1 [-1.1, +1.4] | 1.000 | 1 / 1 |
| LS-recall | All evidence in context | 141 | +0.0 [-2.1, +2.1] | 1.000 | 1 / 1 |
| LS-recall | Evidence sessions in context | 141 | +0.2 [+0.0, +0.7] | 1.000 | 1 / 0 |
| LS-recall | MRR (top 50) | 141 | +0.098 [+0.048, +0.149] | 0.000 | 50 / 19 |
| LS-recall | Hit@10 | 141 | +0.7 [-1.4, +3.5] | 1.000 | 2 / 1 |
| LS-orders | Evidence turns in context | 141 | +0.5 [+0.0, +1.4] | 1.000 | 1 / 0 |
| LS-orders | All evidence in context | 141 | +0.7 [+0.0, +2.1] | 1.000 | 1 / 0 |
| LS-orders | Evidence sessions in context | 141 | +0.2 [+0.0, +0.7] | 1.000 | 1 / 0 |
| LS-orders | MRR (top 50) | 141 | +0.113 [+0.065, +0.162] | 0.000 | 53 / 15 |
| LS-orders | Hit@10 | 141 | +0.7 [-1.4, +3.5] | 1.000 | 2 / 1 |
| LS-noA | Evidence turns in context | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | All evidence in context | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | Evidence sessions in context | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | MRR (top 50) | 141 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-noA | Hit@10 | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-hard | Evidence turns in context | 141 | +1.2 [+0.0, +3.1] | 0.492 | 2 / 0 |
| LS-hard | All evidence in context | 141 | +1.4 [+0.0, +3.5] | 0.500 | 2 / 0 |
| LS-hard | Evidence sessions in context | 141 | +0.2 [+0.0, +0.7] | 1.000 | 1 / 0 |
| LS-hard | MRR (top 50) | 141 | -0.005 [-0.036, +0.025] | 0.737 | 20 / 18 |
| LS-hard | Hit@10 | 141 | +0.7 [+0.0, +2.1] | 1.000 | 1 / 0 |
| LS-ict | Evidence turns in context | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ict | All evidence in context | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ict | Evidence sessions in context | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ict | MRR (top 50) | 141 | -0.006 [-0.019, +0.006] | 0.357 | 5 / 7 |
| LS-ict | Hit@10 | 141 | +0.7 [+0.0, +2.1] | 1.000 | 1 / 0 |
| LS-ungated | Evidence turns in context | 141 | +1.6 [+0.0, +3.6] | 0.125 | 5 / 1 |
| LS-ungated | All evidence in context | 141 | +2.1 [-0.7, +5.7] | 0.375 | 4 / 1 |
| LS-ungated | Evidence sessions in context | 141 | +0.2 [+0.0, +0.7] | 1.000 | 1 / 0 |
| LS-ungated | MRR (top 50) | 141 | -0.017 [-0.052, +0.016] | 0.319 | 26 / 24 |
| LS-ungated | Hit@10 | 141 | +0.7 [+0.0, +2.1] | 1.000 | 1 / 0 |

## Evidence turns in context by qtype (%)

| System | knowledge-update | multi-session | single-session-assistant | single-session-preference | single-session-user | temporal-reasoning |
|---|---|---|---|---|---|---|
| B4 | 100.0 (22) | 88.4 (36) | 100.0 (17) | 90.7 (9) | 100.0 (19) | 91.1 (38) |
| B4+A | 100.0 (22) | 90.2 (36) | 100.0 (17) | 90.7 (9) | 100.0 (19) | 88.0 (38) |
| L+ | 100.0 (22) | 96.2 (36) | 100.0 (17) | 96.3 (9) | 100.0 (19) | 95.6 (38) |
| L+A | 100.0 (22) | 94.9 (36) | 100.0 (17) | 96.3 (9) | 100.0 (19) | 97.4 (38) |
| LS | 100.0 (22) | 94.9 (36) | 100.0 (17) | 96.3 (9) | 100.0 (19) | 97.4 (38) |
| LS-recall | 100.0 (22) | 94.9 (36) | 100.0 (17) | 96.3 (9) | 100.0 (19) | 97.4 (38) |
| LS-orders | 100.0 (22) | 96.2 (36) | 100.0 (17) | 96.3 (9) | 100.0 (19) | 97.4 (38) |
| LS-noA | 100.0 (22) | 96.2 (36) | 100.0 (17) | 96.3 (9) | 100.0 (19) | 95.6 (38) |
| LS-hard | 100.0 (22) | 96.2 (36) | 100.0 (17) | 96.3 (9) | 100.0 (19) | 100.0 (38) |
| LS-ict | 100.0 (22) | 96.2 (36) | 100.0 (17) | 96.3 (9) | 100.0 (19) | 95.6 (38) |
| LS-ungated | 100.0 (22) | 97.7 (36) | 100.0 (17) | 96.3 (9) | 100.0 (19) | 100.0 (38) |

## Evidence turns in context by other person (%)

| System | no | yes |
|---|---|---|
| B4 | 94.3 (127) | 91.7 (14) |
| B4+A | 94.2 (127) | 89.3 (14) |
| L+ | 97.6 (127) | 97.6 (14) |
| L+A | 97.8 (127) | 97.6 (14) |
| LS | 97.8 (127) | 97.6 (14) |
| LS-recall | 97.8 (127) | 97.6 (14) |
| LS-orders | 98.1 (127) | 97.6 (14) |
| LS-noA | 97.6 (127) | 97.6 (14) |
| LS-hard | 98.9 (127) | 97.6 (14) |
| LS-ict | 97.6 (127) | 97.6 (14) |
| LS-ungated | 99.1 (127) | 100.0 (14) |

## Predictions written down before the run

| Prediction | Observed | n | Held |
|---|---|---|---|
| Sleep training helps Ledger: LS above LS-noA on evidence turns in context | +0.1 points | 141 | yes |
| The adapter adds 1 to 4 points of evidence recall (LS minus LS-noA at least 1) | +0.1 points | 141 | no |
| The adapter is general: B4+A at least level with B4 | -0.4 points | 141 | no |
| B4+A above B4 on MRR | +0.0 points | 141 | yes |
| LS at least level with L+ (adoption rule) | +0.1 points | 141 | yes |
| Counterfactual negatives matter where other people's facts compete: LS above LS-ict | +0.0 points | 14 | no |

## Sleep

| Projection | Sleeps | Slots | One-value slots | Updates | Corrections | Outside claims | Said of someone else | Unresolved | Vetoed links | Tests | Held-out MRR before | after | Kept % | Regressions | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hard | 150 | 71013 | 545 | 244 | 25 | 9 | 12 | 39 | 3099 | 59996 | 0.862 | 0.883 | 78 | 111 | 2879 |
| ict | 150 | 71013 | 545 | 244 | 25 | 9 | 12 | 39 | 3099 | 59996 | 0.862 | 0.860 | 29 | 369 | 2528 |
| main | 150 | 71013 | 545 | 244 | 25 | 9 | 12 | 39 | 3099 | 59996 | 0.862 | 0.881 | 75 | 115 | 5953 |
| noA | 150 | 71013 | 545 | 244 | 25 | 9 | 12 | 39 | 3099 | 59996 | 0.862 | – | – | 0 | 144 |
| ungated | 150 | 71013 | 545 | 244 | 25 | 9 | 12 | 39 | 3099 | 59996 | 0.862 | 0.883 | 100 | 120 | 2282 |

Held-out MRR is the sleep's own exam (questions made from the graph, scored against the turns each fact came from), before and after the adapter it trained; an adapter is kept only when the gate passes.

