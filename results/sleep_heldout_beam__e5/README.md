# Context results: sleep_heldout_beam__e5

180 questions · context only (no reader, no judge) · profile `openai` · git `2872e528` · frozen (sleep-frozen): True

BEAM asks 20 questions per conversation, two for each of ten memory abilities. Each question has a rubric; a judge model gives every rubric item 1, 0.5 or 0 and the score is the mean. Event-ordering questions are scored by the order of the listed items (Kendall tau-b, rescaled to 0..1), as in BEAM's code. A session here is one thread of the conversation: a main question and its follow-ups.

## Main results

| System | n | Evidence turns in context % [95% CI] | All evidence % | Evidence sessions % | MRR | Hit@10 % | Context tokens | Adapter used % |
|---|---|---|---|---|---|---|---|---|
| B4 | 159 | 64.9 [58.6–71.1] | 51.6 | 67.8 | 0.538 | 80.5 | 7,962 | 0 |
| B4+A | 159 | 65.2 [59.0–71.4] | 51.6 | 68.3 | 0.522 | 79.2 | 7,966 | 55 |

## Against B4 (same questions, paired)

| System | Metric | n | Difference [95% CI] | p | Better / worse |
|---|---|---|---|---|---|
| B4+A | Evidence turns in context | 159 | +0.3 [-1.0, +1.7] | 0.666 | 7 / 5 |
| B4+A | All evidence in context | 159 | +0.0 [-1.9, +1.9] | 1.000 | 1 / 1 |
| B4+A | Evidence sessions in context | 159 | +0.5 [-0.9, +2.3] | 0.630 | 4 / 4 |
| B4+A | MRR (top 50) | 159 | -0.016 [-0.038, +0.003] | 0.117 | 18 / 23 |
| B4+A | Hit@10 | 159 | -1.3 [-3.8, +1.3] | 0.625 | 1 / 3 |

## Evidence turns in context by qtype (%)

| System | contradiction_resolution | event_ordering | information_extraction | instruction_following | knowledge_update | multi_session_reasoning | preference_following | summarization | temporal_reasoning |
|---|---|---|---|---|---|---|---|---|---|
| B4 | 80.2 (18) | 26.3 (18) | 77.8 (18) | 61.1 (18) | 94.4 (18) | 65.6 (18) | 64.7 (17) | 20.2 (16) | 88.9 (18) |
| B4+A | 83.0 (18) | 25.0 (18) | 77.8 (18) | 61.1 (18) | 94.4 (18) | 64.9 (18) | 67.6 (17) | 22.7 (16) | 86.1 (18) |

## Evidence turns in context by other person (%)

| System | no | yes |
|---|---|---|
| B4 | 62.8 (141) | 81.9 (18) |
| B4+A | 63.3 (141) | 80.2 (18) |

## Evidence turns in context by ability (%)

| System | contradiction_resolution | event_ordering | information_extraction | instruction_following | knowledge_update | multi_session_reasoning | preference_following | summarization | temporal_reasoning |
|---|---|---|---|---|---|---|---|---|---|
| B4 | 80.2 (18) | 26.3 (18) | 77.8 (18) | 61.1 (18) | 94.4 (18) | 65.6 (18) | 64.7 (17) | 20.2 (16) | 88.9 (18) |
| B4+A | 83.0 (18) | 25.0 (18) | 77.8 (18) | 61.1 (18) | 94.4 (18) | 64.9 (18) | 67.6 (17) | 22.7 (16) | 86.1 (18) |

## Evidence turns in context by category (%)

| System | Asking Recommendation | Coding | Legal and Administrative | Lifestyle | Math | Philosophical or Ethical Discussion | Writing Assistant & Learning |
|---|---|---|---|---|---|---|---|
| B4 | 62.6 (18) | 71.7 (36) | 57.3 (16) | 65.9 (18) | 54.8 (18) | 56.6 (18) | 71.6 (35) |
| B4+A | 65.8 (18) | 71.7 (36) | 60.4 (16) | 67.0 (18) | 54.8 (18) | 54.2 (18) | 70.6 (35) |

## Predictions written down before the run

| Prediction | Observed | n | Held |
|---|---|---|---|
| B4+A at least level with B4 on evidence turns in context | +0.3 points | 159 | yes |
| B4+A at least level with B4 on MRR | -1.6 points | 159 | no |

## Sleep

| Projection | Sleeps | Slots | One-value slots | Updates | Corrections | Outside claims | Said of someone else | Unresolved | Vetoed links | Tests | Held-out MRR before | after | Kept % | Regressions | Seconds |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| main | 9 | 6 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 6 | – | – | 56 | 0 | 462 |

Held-out MRR is the sleep's own exam (questions made from the graph, scored against the turns each fact came from), before and after the adapter it trained; an adapter is kept only when the gate passes.

