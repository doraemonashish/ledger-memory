# Context results: sleep_dev_beam__e5

160 questions · context only (no reader, no judge) · profile `openai` · git `ed127583` · frozen (build set, no freeze): True

BEAM asks 20 questions per conversation, two for each of ten memory abilities. Each question has a rubric; a judge model gives every rubric item 1, 0.5 or 0 and the score is the mean. Event-ordering questions are scored by the order of the listed items (Kendall tau-b, rescaled to 0..1), as in BEAM's code. A session here is one thread of the conversation: a main question and its follow-ups.

## Main results

| System | n | Evidence turns in context % [95% CI] | All evidence % | Evidence sessions % | MRR | Hit@10 % | Context tokens | Adapter used % |
|---|---|---|---|---|---|---|---|---|
| B4 | 142 | 66.6 [60.1–73.1] | 52.8 | 72.4 | 0.565 | 80.3 | 7,973 | 0 |
| B4+A | 142 | 66.9 [60.4–73.4] | 53.5 | 72.9 | 0.567 | 80.3 | 7,974 | 13 |
| L+ | 142 | 71.8 [65.8–77.4] | 55.6 | 84.7 | 0.526 | 80.3 | 7,957 | 0 |
| L+A | 142 | 73.3 [67.7–78.8] | 57.0 | 85.6 | 0.523 | 81.7 | 7,956 | 13 |
| LS | 142 | 74.3 [68.6–79.7] | 57.7 | 87.2 | 0.523 | 81.7 | 7,960 | 13 |
| LS-recall | 142 | 74.3 [68.6–79.8] | 57.7 | 87.2 | 0.598 | 81.7 | 7,960 | 13 |
| LS-orders | 142 | 74.8 [69.2–80.3] | 58.5 | 88.0 | 0.587 | 81.0 | 7,965 | 13 |
| LS-noA | 142 | 73.4 [67.6–79.0] | 57.0 | 87.0 | 0.526 | 80.3 | 7,959 | 0 |
| LS-hard | 142 | 73.4 [67.4–79.0] | 57.0 | 86.4 | 0.529 | 80.3 | 7,956 | 25 |
| LS-ict | 142 | 73.4 [67.6–79.0] | 57.0 | 87.0 | 0.526 | 80.3 | 7,959 | 0 |
| LS-ungated | 142 | 74.6 [68.9–80.0] | 58.5 | 84.6 | 0.560 | 83.8 | 7,959 | 100 |

## Against L+ (same questions, paired)

| System | Metric | n | Difference [95% CI] | p | Better / worse |
|---|---|---|---|---|---|
| B4 | Evidence turns in context | 142 | -5.2 [-10.6, +0.1] | 0.056 | 11 / 36 |
| B4 | All evidence in context | 142 | -2.8 [-9.2, +3.5] | 0.523 | 9 / 13 |
| B4 | Evidence sessions in context | 142 | -12.4 [-18.3, -6.4] | 0.000 | 7 / 45 |
| B4 | MRR (top 50) | 142 | +0.038 [-0.012, +0.088] | 0.133 | 50 / 37 |
| B4 | Hit@10 | 142 | +0.0 [-4.2, +4.2] | 1.000 | 4 / 4 |
| B4+A | Evidence turns in context | 142 | -4.8 [-10.2, +0.4] | 0.072 | 11 / 36 |
| B4+A | All evidence in context | 142 | -2.1 [-8.5, +4.2] | 0.664 | 9 / 12 |
| B4+A | Evidence sessions in context | 142 | -11.9 [-17.8, -5.9] | 0.000 | 7 / 43 |
| B4+A | MRR (top 50) | 142 | +0.041 [-0.009, +0.090] | 0.099 | 49 / 36 |
| B4+A | Hit@10 | 142 | +0.0 [-4.2, +4.2] | 1.000 | 4 / 4 |
| L+A | Evidence turns in context | 142 | +1.5 [-0.1, +3.8] | 0.250 | 3 / 1 |
| L+A | All evidence in context | 142 | +1.4 [+0.0, +3.5] | 0.500 | 2 / 0 |
| L+A | Evidence sessions in context | 142 | +0.8 [-0.3, +2.7] | 0.504 | 2 / 1 |
| L+A | MRR (top 50) | 142 | -0.004 [-0.018, +0.007] | 0.592 | 5 / 3 |
| L+A | Hit@10 | 142 | +1.4 [+0.0, +3.5] | 0.500 | 2 / 0 |
| LS | Evidence turns in context | 142 | +2.5 [-0.5, +5.8] | 0.117 | 11 / 6 |
| LS | All evidence in context | 142 | +2.1 [-0.7, +5.6] | 0.375 | 4 / 1 |
| LS | Evidence sessions in context | 142 | +2.4 [+0.1, +5.2] | 0.063 | 11 / 6 |
| LS | MRR (top 50) | 142 | -0.004 [-0.018, +0.007] | 0.592 | 5 / 3 |
| LS | Hit@10 | 142 | +1.4 [+0.0, +3.5] | 0.500 | 2 / 0 |
| LS-recall | Evidence turns in context | 142 | +2.5 [-0.5, +5.8] | 0.117 | 11 / 6 |
| LS-recall | All evidence in context | 142 | +2.1 [-0.7, +5.6] | 0.375 | 4 / 1 |
| LS-recall | Evidence sessions in context | 142 | +2.4 [+0.1, +5.2] | 0.063 | 11 / 6 |
| LS-recall | MRR (top 50) | 142 | +0.072 [+0.029, +0.116] | 0.002 | 50 / 28 |
| LS-recall | Hit@10 | 142 | +1.4 [-1.4, +4.2] | 0.625 | 3 / 1 |
| LS-orders | Evidence turns in context | 142 | +3.0 [-0.7, +7.0] | 0.127 | 13 / 9 |
| LS-orders | All evidence in context | 142 | +2.8 [-1.4, +7.0] | 0.344 | 7 / 3 |
| LS-orders | Evidence sessions in context | 142 | +3.3 [+0.6, +6.3] | 0.024 | 11 / 5 |
| LS-orders | MRR (top 50) | 142 | +0.061 [+0.013, +0.109] | 0.015 | 51 / 33 |
| LS-orders | Hit@10 | 142 | +0.7 [-2.1, +3.5] | 1.000 | 3 / 2 |
| LS-noA | Evidence turns in context | 142 | +1.6 [-1.1, +4.6] | 0.262 | 10 / 7 |
| LS-noA | All evidence in context | 142 | +1.4 [-1.4, +4.2] | 0.625 | 3 / 1 |
| LS-noA | Evidence sessions in context | 142 | +2.3 [-0.1, +5.1] | 0.086 | 11 / 7 |
| LS-noA | MRR (top 50) | 142 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-noA | Hit@10 | 142 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-hard | Evidence turns in context | 142 | +1.6 [-1.0, +4.4] | 0.249 | 11 / 6 |
| LS-hard | All evidence in context | 142 | +1.4 [-1.4, +4.2] | 0.625 | 3 / 1 |
| LS-hard | Evidence sessions in context | 142 | +1.7 [-0.2, +3.9] | 0.107 | 11 / 5 |
| LS-hard | MRR (top 50) | 142 | +0.002 [-0.019, +0.024] | 0.844 | 11 / 7 |
| LS-hard | Hit@10 | 142 | +0.0 [-2.8, +2.8] | 1.000 | 2 / 2 |
| LS-ict | Evidence turns in context | 142 | +1.6 [-1.1, +4.6] | 0.262 | 10 / 7 |
| LS-ict | All evidence in context | 142 | +1.4 [-1.4, +4.2] | 0.625 | 3 / 1 |
| LS-ict | Evidence sessions in context | 142 | +2.3 [-0.1, +5.1] | 0.086 | 11 / 7 |
| LS-ict | MRR (top 50) | 142 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-ict | Hit@10 | 142 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ungated | Evidence turns in context | 142 | +2.8 [-1.3, +7.0] | 0.196 | 20 / 11 |
| LS-ungated | All evidence in context | 142 | +2.8 [-2.1, +7.7] | 0.388 | 8 / 4 |
| LS-ungated | Evidence sessions in context | 142 | -0.2 [-4.4, +4.0] | 0.938 | 16 / 15 |
| LS-ungated | MRR (top 50) | 142 | +0.034 [-0.004, +0.071] | 0.081 | 44 / 26 |
| LS-ungated | Hit@10 | 142 | +3.5 [-0.7, +7.7] | 0.180 | 7 / 2 |

## Evidence turns in context by qtype (%)

| System | contradiction_resolution | event_ordering | information_extraction | instruction_following | knowledge_update | multi_session_reasoning | preference_following | summarization | temporal_reasoning |
|---|---|---|---|---|---|---|---|---|---|
| B4 | 87.5 (16) | 22.4 (16) | 76.0 (16) | 49.0 (16) | 89.6 (16) | 77.0 (16) | 74.0 (16) | 28.6 (14) | 90.6 (16) |
| B4+A | 87.5 (16) | 23.6 (16) | 76.0 (16) | 49.0 (16) | 89.6 (16) | 77.0 (16) | 74.0 (16) | 27.1 (14) | 93.8 (16) |
| L+ | 86.2 (16) | 42.2 (16) | 70.8 (16) | 55.2 (16) | 91.7 (16) | 81.8 (16) | 77.1 (16) | 36.5 (14) | 100.0 (16) |
| L+A | 86.2 (16) | 43.4 (16) | 70.8 (16) | 61.5 (16) | 91.7 (16) | 81.8 (16) | 83.3 (16) | 36.5 (14) | 100.0 (16) |
| LS | 89.4 (16) | 42.0 (16) | 77.1 (16) | 53.6 (16) | 91.7 (16) | 83.9 (16) | 83.3 (16) | 43.5 (14) | 100.0 (16) |
| LS-recall | 89.4 (16) | 42.0 (16) | 77.1 (16) | 53.6 (16) | 91.7 (16) | 83.9 (16) | 83.3 (16) | 43.5 (14) | 100.0 (16) |
| LS-orders | 90.9 (16) | 39.6 (16) | 77.1 (16) | 64.6 (16) | 91.7 (16) | 81.8 (16) | 80.2 (16) | 43.2 (14) | 100.0 (16) |
| LS-noA | 89.4 (16) | 40.8 (16) | 77.1 (16) | 53.6 (16) | 91.7 (16) | 83.9 (16) | 77.1 (16) | 43.5 (14) | 100.0 (16) |
| LS-hard | 89.4 (16) | 44.0 (16) | 70.8 (16) | 52.1 (16) | 91.7 (16) | 83.9 (16) | 83.3 (16) | 41.4 (14) | 100.0 (16) |
| LS-ict | 89.4 (16) | 40.8 (16) | 77.1 (16) | 53.6 (16) | 91.7 (16) | 83.9 (16) | 77.1 (16) | 43.5 (14) | 100.0 (16) |
| LS-ungated | 89.4 (16) | 45.0 (16) | 77.1 (16) | 57.3 (16) | 91.7 (16) | 88.9 (16) | 77.1 (16) | 40.4 (14) | 100.0 (16) |

## Evidence turns in context by other person (%)

| System | no | yes |
|---|---|---|
| B4 | 66.0 (121) | 70.0 (21) |
| B4+A | 66.6 (121) | 69.1 (21) |
| L+ | 71.1 (121) | 75.8 (21) |
| L+A | 72.9 (121) | 75.8 (21) |
| LS | 73.9 (121) | 76.4 (21) |
| LS-recall | 73.9 (121) | 76.4 (21) |
| LS-orders | 74.6 (121) | 75.6 (21) |
| LS-noA | 72.9 (121) | 76.4 (21) |
| LS-hard | 72.7 (121) | 77.4 (21) |
| LS-ict | 72.9 (121) | 76.4 (21) |
| LS-ungated | 74.5 (121) | 74.8 (21) |

## Evidence turns in context by ability (%)

| System | contradiction_resolution | event_ordering | information_extraction | instruction_following | knowledge_update | multi_session_reasoning | preference_following | summarization | temporal_reasoning |
|---|---|---|---|---|---|---|---|---|---|
| B4 | 87.5 (16) | 22.4 (16) | 76.0 (16) | 49.0 (16) | 89.6 (16) | 77.0 (16) | 74.0 (16) | 28.6 (14) | 90.6 (16) |
| B4+A | 87.5 (16) | 23.6 (16) | 76.0 (16) | 49.0 (16) | 89.6 (16) | 77.0 (16) | 74.0 (16) | 27.1 (14) | 93.8 (16) |
| L+ | 86.2 (16) | 42.2 (16) | 70.8 (16) | 55.2 (16) | 91.7 (16) | 81.8 (16) | 77.1 (16) | 36.5 (14) | 100.0 (16) |
| L+A | 86.2 (16) | 43.4 (16) | 70.8 (16) | 61.5 (16) | 91.7 (16) | 81.8 (16) | 83.3 (16) | 36.5 (14) | 100.0 (16) |
| LS | 89.4 (16) | 42.0 (16) | 77.1 (16) | 53.6 (16) | 91.7 (16) | 83.9 (16) | 83.3 (16) | 43.5 (14) | 100.0 (16) |
| LS-recall | 89.4 (16) | 42.0 (16) | 77.1 (16) | 53.6 (16) | 91.7 (16) | 83.9 (16) | 83.3 (16) | 43.5 (14) | 100.0 (16) |
| LS-orders | 90.9 (16) | 39.6 (16) | 77.1 (16) | 64.6 (16) | 91.7 (16) | 81.8 (16) | 80.2 (16) | 43.2 (14) | 100.0 (16) |
| LS-noA | 89.4 (16) | 40.8 (16) | 77.1 (16) | 53.6 (16) | 91.7 (16) | 83.9 (16) | 77.1 (16) | 43.5 (14) | 100.0 (16) |
| LS-hard | 89.4 (16) | 44.0 (16) | 70.8 (16) | 52.1 (16) | 91.7 (16) | 83.9 (16) | 83.3 (16) | 41.4 (14) | 100.0 (16) |
| LS-ict | 89.4 (16) | 40.8 (16) | 77.1 (16) | 53.6 (16) | 91.7 (16) | 83.9 (16) | 77.1 (16) | 43.5 (14) | 100.0 (16) |
| LS-ungated | 89.4 (16) | 45.0 (16) | 77.1 (16) | 57.3 (16) | 91.7 (16) | 88.9 (16) | 77.1 (16) | 40.4 (14) | 100.0 (16) |

## Evidence turns in context by category (%)

| System | Asking Recommendation | Coding | Legal and Administrative | Lifestyle | Math | Philosophical or Ethical Discussion | Therapy and Emotional Support | Writing Assistant & Learning |
|---|---|---|---|---|---|---|---|---|
| B4 | 53.4 (18) | 63.0 (18) | 69.6 (18) | 63.9 (18) | 68.4 (18) | 56.6 (18) | 80.1 (16) | 79.4 (18) |
| B4+A | 53.4 (18) | 63.0 (18) | 69.6 (18) | 63.9 (18) | 68.4 (18) | 56.6 (18) | 80.1 (16) | 82.2 (18) |
| L+ | 64.1 (18) | 77.7 (18) | 72.8 (18) | 66.9 (18) | 72.5 (18) | 61.3 (18) | 82.8 (16) | 77.2 (18) |
| L+A | 64.1 (18) | 77.7 (18) | 72.8 (18) | 66.9 (18) | 72.5 (18) | 61.3 (18) | 82.8 (16) | 89.4 (18) |
| LS | 66.9 (18) | 77.7 (18) | 76.0 (18) | 69.4 (18) | 79.4 (18) | 61.9 (18) | 75.7 (16) | 87.2 (18) |
| LS-recall | 66.9 (18) | 77.7 (18) | 76.0 (18) | 69.4 (18) | 79.4 (18) | 61.9 (18) | 75.7 (16) | 87.2 (18) |
| LS-orders | 64.6 (18) | 79.1 (18) | 77.8 (18) | 71.9 (18) | 79.7 (18) | 61.2 (18) | 75.7 (16) | 88.3 (18) |
| LS-noA | 66.9 (18) | 77.7 (18) | 76.0 (18) | 69.4 (18) | 79.4 (18) | 61.9 (18) | 75.7 (16) | 80.6 (18) |
| LS-hard | 66.9 (18) | 77.7 (18) | 76.0 (18) | 69.4 (18) | 70.3 (18) | 61.9 (18) | 75.7 (16) | 89.4 (18) |
| LS-ict | 66.9 (18) | 77.7 (18) | 76.0 (18) | 69.4 (18) | 79.4 (18) | 61.9 (18) | 75.7 (16) | 80.6 (18) |
| LS-ungated | 60.9 (18) | 80.0 (18) | 85.2 (18) | 63.1 (18) | 76.3 (18) | 65.8 (18) | 78.5 (16) | 87.2 (18) |

## Sleep

| Projection | Sleeps | Slots | One-value slots | Updates | Corrections | Outside claims | Said of someone else | Unresolved | Vetoed links | Tests | Held-out MRR before | after | Kept % | Regressions | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hard | 8 | 7165 | 77 | 66 | 1 | 8 | 12 | 7 | 840 | 3200 | 0.596 | 0.680 | 25 | 39 | 297 |
| ict | 8 | 7165 | 77 | 66 | 1 | 8 | 12 | 7 | 840 | 3200 | 0.596 | 0.594 | 0 | 106 | 205 |
| main | 8 | 7165 | 77 | 66 | 1 | 8 | 12 | 7 | 840 | 3200 | 0.596 | 0.684 | 12 | 51 | 499 |
| noA | 8 | 7165 | 77 | 66 | 1 | 8 | 12 | 7 | 840 | 3200 | 0.596 | – | – | 0 | 94 |
| ungated | 8 | 7165 | 77 | 66 | 1 | 8 | 12 | 7 | 840 | 3200 | 0.596 | 0.681 | 100 | 49 | 207 |

Held-out MRR is the sleep's own exam (questions made from the graph, scored against the turns each fact came from), before and after the adapter it trained; an adapter is kept only when the gate passes.

