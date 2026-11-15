# Context results: sleep_heldout_lme_test2__e5

150 questions · context only (no reader, no judge) · profile `openai` · git `ed127583` · frozen (sleep-frozen): True

## Main results

| System | n | Evidence turns in context % [95% CI] | All evidence % | Evidence sessions % | MRR | Hit@10 % | Context tokens | Adapter used % |
|---|---|---|---|---|---|---|---|---|
| B4 | 141 | 92.8 [89.2–96.0] | 86.5 | 97.0 | 0.708 | 95.0 | 7,970 | 0 |
| B4+A | 141 | 92.9 [89.3–96.0] | 86.5 | 96.5 | 0.715 | 95.7 | 7,961 | 79 |
| L+ | 141 | 96.1 [93.1–98.6] | 92.9 | 98.9 | 0.675 | 97.2 | 7,976 | 0 |
| L+A | 141 | 97.3 [94.9–99.2] | 94.3 | 98.8 | 0.657 | 97.2 | 7,968 | 79 |
| LS | 141 | 97.3 [94.9–99.2] | 94.3 | 98.6 | 0.657 | 97.2 | 7,969 | 79 |
| LS-recall | 141 | 97.3 [94.9–99.2] | 94.3 | 98.6 | 0.745 | 97.9 | 7,969 | 79 |
| LS-orders | 141 | 97.3 [94.8–99.2] | 94.3 | 98.6 | 0.739 | 97.2 | 7,962 | 79 |
| LS-noA | 141 | 96.1 [93.2–98.6] | 92.9 | 98.8 | 0.675 | 97.2 | 7,971 | 0 |
| LS-hard | 141 | 97.3 [94.8–99.1] | 93.6 | 98.7 | 0.645 | 97.2 | 7,968 | 79 |
| LS-ict | 141 | 96.3 [93.5–98.7] | 92.9 | 98.8 | 0.664 | 97.2 | 7,974 | 33 |
| LS-ungated | 141 | 97.5 [95.1–99.3] | 94.3 | 98.4 | 0.649 | 97.2 | 7,968 | 100 |

## Against L+ (same questions, paired)

| System | Metric | n | Difference [95% CI] | p | Better / worse |
|---|---|---|---|---|---|
| B4 | Evidence turns in context | 141 | -3.3 [-6.2, -0.5] | 0.022 | 1 / 12 |
| B4 | All evidence in context | 141 | -6.4 [-11.3, -2.1] | 0.012 | 1 / 10 |
| B4 | Evidence sessions in context | 141 | -1.9 [-3.5, -0.5] | 0.015 | 0 / 7 |
| B4 | MRR (top 50) | 141 | +0.033 [-0.032, +0.097] | 0.324 | 44 / 39 |
| B4 | Hit@10 | 141 | -2.1 [-5.7, +0.7] | 0.375 | 1 / 4 |
| B4+A | Evidence turns in context | 141 | -3.2 [-6.0, -0.5] | 0.023 | 1 / 12 |
| B4+A | All evidence in context | 141 | -6.4 [-11.3, -2.1] | 0.012 | 1 / 10 |
| B4+A | Evidence sessions in context | 141 | -2.4 [-4.3, -0.9] | 0.008 | 0 / 8 |
| B4+A | MRR (top 50) | 141 | +0.040 [-0.026, +0.107] | 0.230 | 44 / 40 |
| B4+A | Hit@10 | 141 | -1.4 [-4.3, +1.4] | 0.625 | 1 / 3 |
| L+A | Evidence turns in context | 141 | +1.2 [-0.2, +3.0] | 0.187 | 5 / 1 |
| L+A | All evidence in context | 141 | +1.4 [-1.4, +4.3] | 0.625 | 3 / 1 |
| L+A | Evidence sessions in context | 141 | -0.2 [-0.5, +0.0] | 1.000 | 0 / 1 |
| L+A | MRR (top 50) | 141 | -0.018 [-0.049, +0.012] | 0.252 | 18 / 21 |
| L+A | Hit@10 | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS | Evidence turns in context | 141 | +1.2 [-0.2, +3.0] | 0.187 | 5 / 1 |
| LS | All evidence in context | 141 | +1.4 [-1.4, +4.3] | 0.625 | 3 / 1 |
| LS | Evidence sessions in context | 141 | -0.4 [-0.9, +0.0] | 0.492 | 0 / 2 |
| LS | MRR (top 50) | 141 | -0.018 [-0.049, +0.012] | 0.252 | 18 / 21 |
| LS | Hit@10 | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-recall | Evidence turns in context | 141 | +1.2 [-0.2, +3.0] | 0.187 | 5 / 1 |
| LS-recall | All evidence in context | 141 | +1.4 [-1.4, +4.3] | 0.625 | 3 / 1 |
| LS-recall | Evidence sessions in context | 141 | -0.4 [-0.9, +0.0] | 0.492 | 0 / 2 |
| LS-recall | MRR (top 50) | 141 | +0.070 [+0.015, +0.126] | 0.015 | 44 / 25 |
| LS-recall | Hit@10 | 141 | +0.7 [+0.0, +2.1] | 1.000 | 1 / 0 |
| LS-orders | Evidence turns in context | 141 | +1.2 [-0.2, +3.0] | 0.187 | 5 / 1 |
| LS-orders | All evidence in context | 141 | +1.4 [-1.4, +4.3] | 0.625 | 3 / 1 |
| LS-orders | Evidence sessions in context | 141 | -0.4 [-0.9, +0.0] | 0.492 | 0 / 2 |
| LS-orders | MRR (top 50) | 141 | +0.064 [+0.010, +0.119] | 0.024 | 42 / 26 |
| LS-orders | Hit@10 | 141 | +0.0 [-2.1, +2.1] | 1.000 | 1 / 1 |
| LS-noA | Evidence turns in context | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | All evidence in context | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | Evidence sessions in context | 141 | -0.2 [-0.5, +0.0] | 1.000 | 0 / 1 |
| LS-noA | MRR (top 50) | 141 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-noA | Hit@10 | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-hard | Evidence turns in context | 141 | +1.1 [-0.2, +3.0] | 0.187 | 5 / 1 |
| LS-hard | All evidence in context | 141 | +0.7 [-1.4, +3.5] | 1.000 | 2 / 1 |
| LS-hard | Evidence sessions in context | 141 | -0.2 [-0.8, +0.2] | 0.497 | 1 / 2 |
| LS-hard | MRR (top 50) | 141 | -0.030 [-0.063, +0.000] | 0.059 | 15 / 20 |
| LS-hard | Hit@10 | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ict | Evidence turns in context | 141 | +0.2 [+0.0, +0.7] | 1.000 | 1 / 0 |
| LS-ict | All evidence in context | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ict | Evidence sessions in context | 141 | -0.2 [-0.5, +0.0] | 1.000 | 0 / 1 |
| LS-ict | MRR (top 50) | 141 | -0.011 [-0.029, +0.005] | 0.240 | 6 / 6 |
| LS-ict | Hit@10 | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ungated | Evidence turns in context | 141 | +1.4 [+0.2, +3.2] | 0.046 | 6 / 1 |
| LS-ungated | All evidence in context | 141 | +1.4 [-1.4, +4.3] | 0.625 | 3 / 1 |
| LS-ungated | Evidence sessions in context | 141 | -0.5 [-1.4, +0.0] | 0.492 | 0 / 2 |
| LS-ungated | MRR (top 50) | 141 | -0.026 [-0.060, +0.006] | 0.125 | 21 / 26 |
| LS-ungated | Hit@10 | 141 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |

## Evidence turns in context by qtype (%)

| System | knowledge-update | multi-session | single-session-assistant | single-session-preference | single-session-user | temporal-reasoning |
|---|---|---|---|---|---|---|
| B4 | 98.5 (22) | 87.4 (37) | 100.0 (16) | 88.9 (9) | 100.0 (19) | 89.1 (38) |
| B4+A | 98.5 (22) | 88.5 (37) | 100.0 (16) | 88.9 (9) | 100.0 (19) | 88.3 (38) |
| L+ | 98.5 (22) | 97.4 (37) | 100.0 (16) | 88.9 (9) | 100.0 (19) | 91.6 (38) |
| L+A | 98.5 (22) | 97.7 (37) | 100.0 (16) | 88.9 (9) | 100.0 (19) | 95.6 (38) |
| LS | 98.5 (22) | 97.7 (37) | 100.0 (16) | 88.9 (9) | 100.0 (19) | 95.6 (38) |
| LS-recall | 98.5 (22) | 97.7 (37) | 100.0 (16) | 88.9 (9) | 100.0 (19) | 95.6 (38) |
| LS-orders | 98.5 (22) | 97.7 (37) | 100.0 (16) | 88.9 (9) | 100.0 (19) | 95.6 (38) |
| LS-noA | 98.5 (22) | 97.4 (37) | 100.0 (16) | 88.9 (9) | 100.0 (19) | 91.6 (38) |
| LS-hard | 98.5 (22) | 97.2 (37) | 100.0 (16) | 88.9 (9) | 100.0 (19) | 96.1 (38) |
| LS-ict | 98.5 (22) | 97.4 (37) | 100.0 (16) | 88.9 (9) | 100.0 (19) | 92.5 (38) |
| LS-ungated | 98.5 (22) | 98.6 (37) | 100.0 (16) | 88.9 (9) | 100.0 (19) | 95.6 (38) |

## Evidence turns in context by other person (%)

| System | no | yes |
|---|---|---|
| B4 | 92.1 (124) | 98.0 (17) |
| B4+A | 92.6 (124) | 95.1 (17) |
| L+ | 95.8 (124) | 98.0 (17) |
| L+A | 97.2 (124) | 98.0 (17) |
| LS | 97.2 (124) | 98.0 (17) |
| LS-recall | 97.2 (124) | 98.0 (17) |
| LS-orders | 97.2 (124) | 98.0 (17) |
| LS-noA | 95.8 (124) | 98.0 (17) |
| LS-hard | 97.2 (124) | 98.0 (17) |
| LS-ict | 96.1 (124) | 98.0 (17) |
| LS-ungated | 97.4 (124) | 98.0 (17) |

## Predictions written down before the run

| Prediction | Observed | n | Held |
|---|---|---|---|
| Sleep training helps Ledger: LS above LS-noA on evidence turns in context | +1.2 points | 141 | yes |
| The adapter adds 1 to 4 points of evidence recall (LS minus LS-noA at least 1) | +1.2 points | 141 | yes |
| The adapter is general: B4+A at least level with B4 | +0.1 points | 141 | yes |
| B4+A above B4 on MRR | +0.8 points | 141 | yes |
| LS at least level with L+ (adoption rule) | +1.2 points | 141 | yes |
| Counterfactual negatives matter where other people's facts compete: LS above LS-ict | +0.0 points | 17 | no |

## Sleep

| Projection | Sleeps | Slots | One-value slots | Updates | Corrections | Outside claims | Said of someone else | Unresolved | Vetoed links | Tests | Held-out MRR before | after | Kept % | Regressions | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hard | 150 | 72150 | 648 | 257 | 39 | 18 | 9 | 47 | 3043 | 60000 | 0.860 | 0.880 | 79 | 98 | 4269 |
| ict | 150 | 72150 | 648 | 257 | 39 | 18 | 9 | 47 | 3043 | 60000 | 0.860 | 0.862 | 31 | 342 | 4107 |
| main | 150 | 72150 | 648 | 257 | 39 | 18 | 9 | 47 | 3043 | 60000 | 0.860 | 0.881 | 79 | 106 | 8880 |
| noA | 150 | 72150 | 648 | 257 | 39 | 18 | 9 | 47 | 3043 | 60000 | 0.860 | – | – | 0 | 136 |
| ungated | 150 | 72150 | 648 | 257 | 39 | 18 | 9 | 47 | 3043 | 60000 | 0.860 | 0.882 | 100 | 113 | 3524 |

Held-out MRR is the sleep's own exam (questions made from the graph, scored against the turns each fact came from), before and after the adapter it trained; an adapter is kept only when the gate passes.

