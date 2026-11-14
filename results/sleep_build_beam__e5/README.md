# Context results: sleep_build_beam__e5

20 questions · context only (no reader, no judge) · profile `openai` · git `734f6b91` · frozen (build set, no freeze): True

BEAM asks 20 questions per conversation, two for each of ten memory abilities. Each question has a rubric; a judge model gives every rubric item 1, 0.5 or 0 and the score is the mean. Event-ordering questions are scored by the order of the listed items (Kendall tau-b, rescaled to 0..1), as in BEAM's code. A session here is one thread of the conversation: a main question and its follow-ups.

## Main results

| System | n | Evidence turns in context % [95% CI] | All evidence % | Evidence sessions % | MRR | Hit@10 % | Context tokens | Adapter used % |
|---|---|---|---|---|---|---|---|---|
| B4 | 18 | 69.5 [50.6–86.9] | 55.6 | 76.4 | 0.497 | 66.7 | 7,965 | 0 |
| B4+A | 18 | 69.5 [50.6–86.9] | 55.6 | 76.4 | 0.497 | 66.7 | 7,965 | 0 |
| L+ | 18 | 75.4 [59.0–89.7] | 55.6 | 85.3 | 0.522 | 88.9 | 7,948 | 0 |
| L+A | 18 | 75.4 [59.1–89.7] | 55.6 | 85.3 | 0.522 | 88.9 | 7,948 | 0 |
| LS | 18 | 77.3 [62.4–90.0] | 55.6 | 87.8 | 0.522 | 88.9 | 7,959 | 0 |
| LS-noA | 18 | 77.3 [62.4–90.0] | 55.6 | 87.8 | 0.522 | 88.9 | 7,959 | 0 |
| LS-hard | 18 | 77.3 [62.6–90.2] | 55.6 | 87.8 | 0.522 | 88.9 | 7,959 | 0 |
| LS-ict | 18 | 77.3 [62.6–90.2] | 55.6 | 87.8 | 0.522 | 88.9 | 7,959 | 0 |
| LS-ungated | 18 | 70.8 [54.1–86.2] | 50.0 | 87.8 | 0.496 | 83.3 | 7,963 | 100 |

## Against L+ (same questions, paired)

| System | Metric | n | Difference [95% CI] | p | Better / worse |
|---|---|---|---|---|---|
| B4 | Evidence turns in context | 18 | -5.9 [-19.4, +3.7] | 0.438 | 2 / 4 |
| B4 | All evidence in context | 18 | +0.0 [-16.7, +16.7] | 1.000 | 1 / 1 |
| B4 | Evidence sessions in context | 18 | -8.9 [-23.3, +0.0] | 0.492 | 0 / 2 |
| B4 | MRR (top 50) | 18 | -0.025 [-0.210, +0.167] | 0.801 | 4 / 8 |
| B4 | Hit@10 | 18 | -22.2 [-44.4, -5.6] | 0.125 | 0 / 4 |
| B4+A | Evidence turns in context | 18 | -5.9 [-19.4, +3.7] | 0.438 | 2 / 4 |
| B4+A | All evidence in context | 18 | +0.0 [-16.7, +16.7] | 1.000 | 1 / 1 |
| B4+A | Evidence sessions in context | 18 | -8.9 [-23.3, +0.0] | 0.492 | 0 / 2 |
| B4+A | MRR (top 50) | 18 | -0.025 [-0.210, +0.167] | 0.801 | 4 / 8 |
| B4+A | Hit@10 | 18 | -22.2 [-44.4, -5.6] | 0.125 | 0 / 4 |
| L+A | Evidence turns in context | 18 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| L+A | All evidence in context | 18 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| L+A | Evidence sessions in context | 18 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| L+A | MRR (top 50) | 18 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| L+A | Hit@10 | 18 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS | Evidence turns in context | 18 | +1.9 [-0.6, +5.1] | 0.371 | 3 / 1 |
| LS | All evidence in context | 18 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS | Evidence sessions in context | 18 | +2.5 [+0.0, +6.4] | 0.492 | 2 / 0 |
| LS | MRR (top 50) | 18 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS | Hit@10 | 18 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | Evidence turns in context | 18 | +1.9 [-0.6, +5.1] | 0.371 | 3 / 1 |
| LS-noA | All evidence in context | 18 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | Evidence sessions in context | 18 | +2.5 [+0.0, +6.4] | 0.492 | 2 / 0 |
| LS-noA | MRR (top 50) | 18 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-noA | Hit@10 | 18 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-hard | Evidence turns in context | 18 | +1.9 [-0.6, +5.1] | 0.371 | 3 / 1 |
| LS-hard | All evidence in context | 18 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-hard | Evidence sessions in context | 18 | +2.5 [+0.0, +6.4] | 0.492 | 2 / 0 |
| LS-hard | MRR (top 50) | 18 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-hard | Hit@10 | 18 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ict | Evidence turns in context | 18 | +1.9 [-0.6, +5.1] | 0.371 | 3 / 1 |
| LS-ict | All evidence in context | 18 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ict | Evidence sessions in context | 18 | +2.5 [+0.0, +6.4] | 0.492 | 2 / 0 |
| LS-ict | MRR (top 50) | 18 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-ict | Hit@10 | 18 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-ungated | Evidence turns in context | 18 | -4.6 [-18.1, +4.8] | 0.661 | 4 / 3 |
| LS-ungated | All evidence in context | 18 | -5.6 [-16.7, +0.0] | 1.000 | 0 / 1 |
| LS-ungated | Evidence sessions in context | 18 | +2.5 [+0.0, +6.4] | 0.492 | 2 / 0 |
| LS-ungated | MRR (top 50) | 18 | -0.026 [-0.136, +0.088] | 0.618 | 3 / 5 |
| LS-ungated | Hit@10 | 18 | -5.6 [-16.7, +0.0] | 1.000 | 0 / 1 |

## Evidence turns in context by qtype (%)

| System | contradiction_resolution | event_ordering | information_extraction | instruction_following | knowledge_update | multi_session_reasoning | preference_following | summarization | temporal_reasoning |
|---|---|---|---|---|---|---|---|---|---|
| B4 | 100.0 (2) | 35.0 (2) | 100.0 (2) | 0.0 (2) | 100.0 (2) | 81.8 (2) | 83.3 (2) | 25.0 (2) | 100.0 (2) |
| B4+A | 100.0 (2) | 35.0 (2) | 100.0 (2) | 0.0 (2) | 100.0 (2) | 81.8 (2) | 83.3 (2) | 25.0 (2) | 100.0 (2) |
| L+ | 100.0 (2) | 26.7 (2) | 100.0 (2) | 50.0 (2) | 83.3 (2) | 90.9 (2) | 83.3 (2) | 44.0 (2) | 100.0 (2) |
| L+A | 100.0 (2) | 26.7 (2) | 100.0 (2) | 50.0 (2) | 83.3 (2) | 90.9 (2) | 83.3 (2) | 44.0 (2) | 100.0 (2) |
| LS | 100.0 (2) | 45.0 (2) | 100.0 (2) | 50.0 (2) | 83.3 (2) | 86.4 (2) | 83.3 (2) | 47.6 (2) | 100.0 (2) |
| LS-noA | 100.0 (2) | 45.0 (2) | 100.0 (2) | 50.0 (2) | 83.3 (2) | 86.4 (2) | 83.3 (2) | 47.6 (2) | 100.0 (2) |
| LS-hard | 100.0 (2) | 45.0 (2) | 100.0 (2) | 50.0 (2) | 83.3 (2) | 86.4 (2) | 83.3 (2) | 47.6 (2) | 100.0 (2) |
| LS-ict | 100.0 (2) | 45.0 (2) | 100.0 (2) | 50.0 (2) | 83.3 (2) | 86.4 (2) | 83.3 (2) | 47.6 (2) | 100.0 (2) |
| LS-ungated | 100.0 (2) | 45.0 (2) | 100.0 (2) | 0.0 (2) | 83.3 (2) | 86.4 (2) | 66.7 (2) | 56.0 (2) | 100.0 (2) |

## Evidence turns in context by other person (%)

| System | no | yes |
|---|---|---|
| B4 | 71.0 (16) | 56.8 (2) |
| B4+A | 71.0 (16) | 56.8 (2) |
| L+ | 77.6 (16) | 57.6 (2) |
| L+A | 77.6 (16) | 57.6 (2) |
| LS | 79.3 (16) | 61.4 (2) |
| LS-noA | 79.3 (16) | 61.4 (2) |
| LS-hard | 79.3 (16) | 61.4 (2) |
| LS-ict | 79.3 (16) | 61.4 (2) |
| LS-ungated | 72.0 (16) | 61.4 (2) |

## Evidence turns in context by ability (%)

| System | contradiction_resolution | event_ordering | information_extraction | instruction_following | knowledge_update | multi_session_reasoning | preference_following | summarization | temporal_reasoning |
|---|---|---|---|---|---|---|---|---|---|
| B4 | 100.0 (2) | 35.0 (2) | 100.0 (2) | 0.0 (2) | 100.0 (2) | 81.8 (2) | 83.3 (2) | 25.0 (2) | 100.0 (2) |
| B4+A | 100.0 (2) | 35.0 (2) | 100.0 (2) | 0.0 (2) | 100.0 (2) | 81.8 (2) | 83.3 (2) | 25.0 (2) | 100.0 (2) |
| L+ | 100.0 (2) | 26.7 (2) | 100.0 (2) | 50.0 (2) | 83.3 (2) | 90.9 (2) | 83.3 (2) | 44.0 (2) | 100.0 (2) |
| L+A | 100.0 (2) | 26.7 (2) | 100.0 (2) | 50.0 (2) | 83.3 (2) | 90.9 (2) | 83.3 (2) | 44.0 (2) | 100.0 (2) |
| LS | 100.0 (2) | 45.0 (2) | 100.0 (2) | 50.0 (2) | 83.3 (2) | 86.4 (2) | 83.3 (2) | 47.6 (2) | 100.0 (2) |
| LS-noA | 100.0 (2) | 45.0 (2) | 100.0 (2) | 50.0 (2) | 83.3 (2) | 86.4 (2) | 83.3 (2) | 47.6 (2) | 100.0 (2) |
| LS-hard | 100.0 (2) | 45.0 (2) | 100.0 (2) | 50.0 (2) | 83.3 (2) | 86.4 (2) | 83.3 (2) | 47.6 (2) | 100.0 (2) |
| LS-ict | 100.0 (2) | 45.0 (2) | 100.0 (2) | 50.0 (2) | 83.3 (2) | 86.4 (2) | 83.3 (2) | 47.6 (2) | 100.0 (2) |
| LS-ungated | 100.0 (2) | 45.0 (2) | 100.0 (2) | 0.0 (2) | 83.3 (2) | 86.4 (2) | 66.7 (2) | 56.0 (2) | 100.0 (2) |

## Sleep

| Projection | Sleeps | Slots | One-value slots | Updates | Corrections | Outside claims | Said of someone else | Unresolved | Vetoed links | Tests | Held-out MRR before | after | Kept % | Regressions | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| hard | 1 | 319 | 8 | 53 | 0 | 6 | 0 | 5 | 2 | 319 | 0.776 | 0.751 | 0 | 2 | 1 |
| ict | 1 | 319 | 8 | 53 | 0 | 6 | 0 | 5 | 2 | 319 | 0.776 | 0.738 | 0 | 10 | 1 |
| main | 1 | 319 | 8 | 53 | 0 | 6 | 0 | 5 | 2 | 319 | 0.776 | 0.751 | 0 | 3 | 9 |
| noA | 1 | 319 | 8 | 53 | 0 | 6 | 0 | 5 | 2 | 319 | 0.776 | – | – | 0 | 0 |
| ungated | 1 | 319 | 8 | 53 | 0 | 6 | 0 | 5 | 2 | 319 | 0.776 | 0.775 | 100 | 5 | 1 |

Held-out MRR is the sleep's own exam (questions made from the graph, scored against the turns each fact came from), before and after the adapter it trained; an adapter is kept only when the gate passes.

