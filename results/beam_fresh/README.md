# Results: beam_fresh

40 questions · scorer `nugget` · profile `openai` · git `ef355318` · frozen (general-frozen): True

BEAM asks 20 questions per conversation, two for each of ten memory abilities. Each question has a rubric; a judge model gives every rubric item 1, 0.5 or 0 and the score is the mean. Event-ordering questions are scored by the order of the listed items (Kendall tau-b, rescaled to 0..1), as in BEAM's code. A session here is one thread of the conversation: a main question and its follow-ups.

## Main results

| System | n | Rubric score % [95% CI] | Full credit % | Abstained % | Evidence in context % | Citation coverage % | Citations on gold turns % | Context tokens | $/query | Scored by rule % |
|---|---|---|---|---|---|---|---|---|---|---|
| L | 40 | 34.3 [23.3–46.2] | 15.0 | 0.0 | 66.2 | 100.0 | 25.2 | 7,972 | 0.0021 | 0 |
| L+ | 40 | 34.0 [23.0–45.7] | 15.0 | 0.0 | 66.2 | 100.0 | 26.1 | 7,968 | 0.0020 | 0 |

## Rubric score by ability (%)

| System | abstention | contradiction_resolution | event_ordering | information_extraction | instruction_following | knowledge_update | multi_session_reasoning | preference_following | summarization | temporal_reasoning |
|---|---|---|---|---|---|---|---|---|---|---|
| L | 0.0 (4) | 37.5 (4) | 29.9 (4) | 66.7 (4) | 18.8 (4) | 25.0 (4) | 45.4 (4) | 56.2 (4) | 13.2 (4) | 50.0 (4) |
| L+ | 0.0 (4) | 37.5 (4) | 27.1 (4) | 66.7 (4) | 18.8 (4) | 25.0 (4) | 45.4 (4) | 56.2 (4) | 13.2 (4) | 50.0 (4) |

## Rubric score by category (%)

| System | Asking Recommendation | Writing Assistant & Learning |
|---|---|---|
| L | 25.5 (20) | 43.1 (20) |
| L+ | 24.9 (20) | 43.1 (20) |

## Rubric score by ability and category (%)

| ability | category | n | L | L+ |
|---|---|---|---|---|
| abstention | Asking Recommendation | 2 | 0.0 | 0.0 |
| abstention | Writing Assistant & Learning | 2 | 0.0 | 0.0 |
| contradiction_resolution | Asking Recommendation | 2 | 50.0 | 50.0 |
| contradiction_resolution | Writing Assistant & Learning | 2 | 25.0 | 25.0 |
| event_ordering | Asking Recommendation | 2 | 38.3 | 32.7 |
| event_ordering | Writing Assistant & Learning | 2 | 21.6 | 21.6 |
| information_extraction | Asking Recommendation | 2 | 50.0 | 50.0 |
| information_extraction | Writing Assistant & Learning | 2 | 83.3 | 83.3 |
| instruction_following | Asking Recommendation | 2 | 0.0 | 0.0 |
| instruction_following | Writing Assistant & Learning | 2 | 37.5 | 37.5 |
| knowledge_update | Asking Recommendation | 2 | 0.0 | 0.0 |
| knowledge_update | Writing Assistant & Learning | 2 | 50.0 | 50.0 |
| multi_session_reasoning | Asking Recommendation | 2 | 33.3 | 33.3 |
| multi_session_reasoning | Writing Assistant & Learning | 2 | 57.5 | 57.5 |
| preference_following | Asking Recommendation | 2 | 50.0 | 50.0 |
| preference_following | Writing Assistant & Learning | 2 | 62.5 | 62.5 |
| summarization | Asking Recommendation | 2 | 8.3 | 8.3 |
| summarization | Writing Assistant & Learning | 2 | 18.1 | 18.1 |
| temporal_reasoning | Asking Recommendation | 2 | 25.0 | 25.0 |
| temporal_reasoning | Writing Assistant & Learning | 2 | 75.0 | 75.0 |

## L against each system (same questions)

| Compared with | n | L higher | L lower | Difference, points [95% CI] | p |
|---|---|---|---|---|---|
| L+ | 40 | 1 | 0 | +0.3 [+0.0, +0.8] | 1 |

These questions come from 2 histories; the intervals resample questions and say nothing about other histories.

## Where L loses credit

| Stage | Count |
|---|---|
| Retrieval: no gold evidence reached the context | 5 |
| Retrieval: only part of the gold evidence reached the context | 13 |
| Reading: all gold evidence was in the context | 12 |
| No evidence labels for the question | 4 |

## Predictions written before the run

| Prediction | Observed (score or difference, points) | n | Held |
|---|---|---|---|
| L+ is not more than 3 points behind L | -0.3 | 40 | yes |
