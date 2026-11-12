# Results: beam_build

20 questions · scorer `nugget` · profile `openai` · git `d6330f88` · frozen (build set, no freeze): True

BEAM asks 20 questions per conversation, two for each of ten memory abilities. Each question has a rubric; a judge model gives every rubric item 1, 0.5 or 0 and the score is the mean. Event-ordering questions are scored by the order of the listed items (Kendall tau-b, rescaled to 0..1), as in BEAM's code. A session here is one thread of the conversation: a main question and its follow-ups.

## Main results

| System | n | Rubric score % [95% CI] | Full credit % | Abstained % | Evidence in context % | Citation coverage % | Citations on gold turns % | Context tokens | $/query | Scored by rule % |
|---|---|---|---|---|---|---|---|---|---|---|
| B2 | 20 | 29.8 [15.2–46.7] | 15.0 | 25.0 | 0.0 | 67.5 | 0.0 | 8,017 | 0.0015 | 0 |
| B4 | 20 | 55.5 [37.7–73.1] | 40.0 | 5.0 | 69.5 | 91.1 | 30.4 | 7,967 | 0.0015 | 0 |
| L | 20 | 47.3 [29.0–66.0] | 35.0 | 5.0 | 75.4 | 100.0 | 23.4 | 7,952 | 0.0019 | 0 |

## Rubric score by ability (%)

| System | abstention | contradiction_resolution | event_ordering | information_extraction | instruction_following | knowledge_update | multi_session_reasoning | preference_following | summarization | temporal_reasoning |
|---|---|---|---|---|---|---|---|---|---|---|
| B2 | 100.0 (2) | 25.0 (2) | 14.3 (2) | 16.7 (2) | 50.0 (2) | 0.0 (2) | 37.5 (2) | 50.0 (2) | 5.0 (2) | 0.0 (2) |
| B4 | 100.0 (2) | 50.0 (2) | 25.5 (2) | 75.0 (2) | 100.0 (2) | 0.0 (2) | 75.0 (2) | 100.0 (2) | 5.0 (2) | 25.0 (2) |
| L | 50.0 (2) | 87.5 (2) | 14.3 (2) | 66.7 (2) | 100.0 (2) | 0.0 (2) | 75.0 (2) | 75.0 (2) | 5.0 (2) | 0.0 (2) |

## Rubric score by category (%)

| System | Writing Assistant & Learning |
|---|---|
| B2 | 29.8 (20) |
| B4 | 55.5 (20) |
| L | 47.3 (20) |

## Rubric score by ability and category (%)

| ability | category | n | B2 | B4 | L |
|---|---|---|---|---|---|
| abstention | Writing Assistant & Learning | 2 | 100.0 | 100.0 | 50.0 |
| contradiction_resolution | Writing Assistant & Learning | 2 | 25.0 | 50.0 | 87.5 |
| event_ordering | Writing Assistant & Learning | 2 | 14.3 | 25.5 | 14.3 |
| information_extraction | Writing Assistant & Learning | 2 | 16.7 | 75.0 | 66.7 |
| instruction_following | Writing Assistant & Learning | 2 | 50.0 | 100.0 | 100.0 |
| knowledge_update | Writing Assistant & Learning | 2 | 0.0 | 0.0 | 0.0 |
| multi_session_reasoning | Writing Assistant & Learning | 2 | 37.5 | 75.0 | 75.0 |
| preference_following | Writing Assistant & Learning | 2 | 50.0 | 100.0 | 75.0 |
| summarization | Writing Assistant & Learning | 2 | 5.0 | 5.0 | 5.0 |
| temporal_reasoning | Writing Assistant & Learning | 2 | 0.0 | 25.0 | 0.0 |

## L against each system (same questions)

| Compared with | n | L higher | L lower | Difference, points [95% CI] | p |
|---|---|---|---|---|---|
| B2 | 20 | 7 | 1 | +17.5 [-1.3, +36.2] | 0.122 |
| B4 | 20 | 1 | 5 | -8.2 [-23.1, +5.5] | 0.347 |

These questions come from 1 history; the intervals resample questions and say nothing about other histories.

## Where L loses credit

| Stage | Count |
|---|---|
| Retrieval: no gold evidence reached the context | 0 |
| Retrieval: only part of the gold evidence reached the context | 6 |
| Reading: all gold evidence was in the context | 6 |
| No evidence labels for the question | 1 |
