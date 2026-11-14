# Context results: sleep_dev_beam_parts__e5

160 questions · context only (no reader, no judge) · profile `openai` · git `b45a87f5` · frozen (build set, no freeze): True

BEAM asks 20 questions per conversation, two for each of ten memory abilities. Each question has a rubric; a judge model gives every rubric item 1, 0.5 or 0 and the score is the mean. Event-ordering questions are scored by the order of the listed items (Kendall tau-b, rescaled to 0..1), as in BEAM's code. A session here is one thread of the conversation: a main question and its follow-ups.

## Main results

| System | n | Evidence turns in context % [95% CI] | All evidence % | Evidence sessions % | MRR | Hit@10 % | Context tokens | Adapter used % |
|---|---|---|---|---|---|---|---|---|
| L+ | 142 | 71.8 [65.9–77.5] | 55.6 | 84.7 | 0.526 | 80.3 | 7,957 | 0 |
| LS-tl | 142 | 71.8 [65.9–77.5] | 55.6 | 84.7 | 0.526 | 80.3 | 7,956 | 0 |
| LS-veto | 142 | 71.7 [65.6–77.6] | 55.6 | 84.8 | 0.526 | 80.3 | 7,957 | 0 |
| LS-noA | 142 | 71.7 [65.7–77.6] | 55.6 | 84.8 | 0.526 | 80.3 | 7,957 | 0 |

## Against L+ (same questions, paired)

| System | Metric | n | Difference [95% CI] | p | Better / worse |
|---|---|---|---|---|---|
| LS-tl | Evidence turns in context | 142 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-tl | All evidence in context | 142 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-tl | Evidence sessions in context | 142 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-tl | MRR (top 50) | 142 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-tl | Hit@10 | 142 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-veto | Evidence turns in context | 142 | -0.1 [-1.9, +1.3] | 1.000 | 2 / 1 |
| LS-veto | All evidence in context | 142 | +0.0 [-2.1, +2.1] | 1.000 | 1 / 1 |
| LS-veto | Evidence sessions in context | 142 | +0.1 [-1.9, +1.5] | 1.000 | 3 / 1 |
| LS-veto | MRR (top 50) | 142 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-veto | Hit@10 | 142 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |
| LS-noA | Evidence turns in context | 142 | -0.1 [-1.9, +1.3] | 1.000 | 2 / 1 |
| LS-noA | All evidence in context | 142 | +0.0 [-2.1, +2.1] | 1.000 | 1 / 1 |
| LS-noA | Evidence sessions in context | 142 | +0.1 [-1.9, +1.5] | 1.000 | 3 / 1 |
| LS-noA | MRR (top 50) | 142 | +0.000 [+0.000, +0.000] | 1.000 | 0 / 0 |
| LS-noA | Hit@10 | 142 | +0.0 [+0.0, +0.0] | 1.000 | 0 / 0 |

## Evidence turns in context by qtype (%)

| System | contradiction_resolution | event_ordering | information_extraction | instruction_following | knowledge_update | multi_session_reasoning | preference_following | summarization | temporal_reasoning |
|---|---|---|---|---|---|---|---|---|---|
| L+ | 86.2 (16) | 42.2 (16) | 70.8 (16) | 55.2 (16) | 91.7 (16) | 81.8 (16) | 77.1 (16) | 36.5 (14) | 100.0 (16) |
| LS-tl | 86.2 (16) | 42.2 (16) | 70.8 (16) | 55.2 (16) | 91.7 (16) | 81.8 (16) | 77.1 (16) | 36.5 (14) | 100.0 (16) |
| LS-veto | 89.4 (16) | 42.2 (16) | 70.8 (16) | 49.0 (16) | 91.7 (16) | 83.9 (16) | 77.1 (16) | 36.5 (14) | 100.0 (16) |
| LS-noA | 89.4 (16) | 42.2 (16) | 70.8 (16) | 49.0 (16) | 91.7 (16) | 83.9 (16) | 77.1 (16) | 36.5 (14) | 100.0 (16) |

## Evidence turns in context by other person (%)

| System | no | yes |
|---|---|---|
| L+ | 71.1 (121) | 75.8 (21) |
| LS-tl | 71.1 (121) | 75.8 (21) |
| LS-veto | 70.9 (121) | 75.8 (21) |
| LS-noA | 70.9 (121) | 75.8 (21) |

## Evidence turns in context by ability (%)

| System | contradiction_resolution | event_ordering | information_extraction | instruction_following | knowledge_update | multi_session_reasoning | preference_following | summarization | temporal_reasoning |
|---|---|---|---|---|---|---|---|---|---|
| L+ | 86.2 (16) | 42.2 (16) | 70.8 (16) | 55.2 (16) | 91.7 (16) | 81.8 (16) | 77.1 (16) | 36.5 (14) | 100.0 (16) |
| LS-tl | 86.2 (16) | 42.2 (16) | 70.8 (16) | 55.2 (16) | 91.7 (16) | 81.8 (16) | 77.1 (16) | 36.5 (14) | 100.0 (16) |
| LS-veto | 89.4 (16) | 42.2 (16) | 70.8 (16) | 49.0 (16) | 91.7 (16) | 83.9 (16) | 77.1 (16) | 36.5 (14) | 100.0 (16) |
| LS-noA | 89.4 (16) | 42.2 (16) | 70.8 (16) | 49.0 (16) | 91.7 (16) | 83.9 (16) | 77.1 (16) | 36.5 (14) | 100.0 (16) |

## Evidence turns in context by category (%)

| System | Asking Recommendation | Coding | Legal and Administrative | Lifestyle | Math | Philosophical or Ethical Discussion | Therapy and Emotional Support | Writing Assistant & Learning |
|---|---|---|---|---|---|---|---|---|
| L+ | 64.1 (18) | 77.7 (18) | 72.8 (18) | 66.9 (18) | 72.5 (18) | 61.3 (18) | 82.8 (16) | 77.2 (18) |
| LS-tl | 64.1 (18) | 77.7 (18) | 72.8 (18) | 66.9 (18) | 72.5 (18) | 61.3 (18) | 82.8 (16) | 77.2 (18) |
| LS-veto | 64.1 (18) | 77.7 (18) | 77.4 (18) | 66.9 (18) | 72.5 (18) | 61.3 (18) | 76.6 (16) | 77.2 (18) |
| LS-noA | 64.1 (18) | 77.7 (18) | 77.4 (18) | 66.9 (18) | 72.5 (18) | 61.3 (18) | 76.6 (16) | 77.2 (18) |
