# Results: beam_test

160 questions · scorer `nugget` · profile `openai` · git `8403600b` · frozen (hard-frozen): True

BEAM asks 20 questions per conversation, two for each of ten memory abilities. Each question has a rubric; a judge model gives every rubric item 1, 0.5 or 0 and the score is the mean. Event-ordering questions are scored by the order of the listed items (Kendall tau-b, rescaled to 0..1), as in BEAM's code. A session here is one thread of the conversation: a main question and its follow-ups.

## Main results

| System | n | Rubric score % [95% CI] | Full credit % | Abstained % | Evidence in context % | Citation coverage % | Citations on gold turns % | Context tokens | $/query | Scored by rule % |
|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 160 | 50.1 [43.8–56.5] | 33.1 | 4.4 | 66.6 | 93.2 | 21.2 | 7,973 | 0.0015 | 0 |
| L | 160 | 46.7 [40.6–52.9] | 28.7 | 2.5 | 71.8 | 100.0 | 27.2 | 7,955 | 0.0020 | 0 |

## Rubric score by ability (%)

| System | abstention | contradiction_resolution | event_ordering | information_extraction | instruction_following | knowledge_update | multi_session_reasoning | preference_following | summarization | temporal_reasoning |
|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 40.6 (16) | 31.2 (16) | 21.5 (16) | 78.9 (16) | 39.1 (16) | 57.8 (16) | 76.2 (16) | 79.7 (16) | 27.8 (16) | 48.4 (16) |
| L | 37.5 (16) | 32.8 (16) | 20.6 (16) | 59.9 (16) | 35.9 (16) | 62.5 (16) | 71.4 (16) | 64.1 (16) | 26.4 (16) | 56.2 (16) |

## Rubric score by category (%)

| System | Asking Recommendation | Coding | Legal and Administrative | Lifestyle | Math | Philosophical or Ethical Discussion | Therapy and Emotional Support | Writing Assistant & Learning |
|---|---|---|---|---|---|---|---|---|
| B4 | 45.8 (20) | 63.2 (20) | 55.1 (20) | 42.9 (20) | 52.2 (20) | 52.1 (20) | 53.3 (20) | 36.3 (20) |
| L | 47.3 (20) | 63.7 (20) | 42.3 (20) | 38.4 (20) | 47.0 (20) | 36.6 (20) | 59.8 (20) | 38.8 (20) |

## Rubric score by ability and category (%)

| ability | category | n | B4 | L |
|---|---|---|---|---|
| abstention | Asking Recommendation | 2 | 100.0 | 100.0 |
| abstention | Coding | 2 | 100.0 | 50.0 |
| abstention | Legal and Administrative | 2 | 75.0 | 50.0 |
| abstention | Lifestyle | 2 | 0.0 | 0.0 |
| abstention | Math | 2 | 0.0 | 0.0 |
| abstention | Philosophical or Ethical Discussion | 2 | 50.0 | 0.0 |
| abstention | Therapy and Emotional Support | 2 | 0.0 | 50.0 |
| abstention | Writing Assistant & Learning | 2 | 0.0 | 50.0 |
| contradiction_resolution | Asking Recommendation | 2 | 25.0 | 37.5 |
| contradiction_resolution | Coding | 2 | 12.5 | 50.0 |
| contradiction_resolution | Legal and Administrative | 2 | 50.0 | 25.0 |
| contradiction_resolution | Lifestyle | 2 | 37.5 | 25.0 |
| contradiction_resolution | Math | 2 | 12.5 | 12.5 |
| contradiction_resolution | Philosophical or Ethical Discussion | 2 | 25.0 | 37.5 |
| contradiction_resolution | Therapy and Emotional Support | 2 | 50.0 | 37.5 |
| contradiction_resolution | Writing Assistant & Learning | 2 | 37.5 | 37.5 |
| event_ordering | Asking Recommendation | 2 | 20.7 | 20.7 |
| event_ordering | Coding | 2 | 23.3 | 30.3 |
| event_ordering | Legal and Administrative | 2 | 26.5 | 18.5 |
| event_ordering | Lifestyle | 2 | 24.2 | 14.5 |
| event_ordering | Math | 2 | 19.1 | 14.6 |
| event_ordering | Philosophical or Ethical Discussion | 2 | 14.9 | 14.9 |
| event_ordering | Therapy and Emotional Support | 2 | 20.9 | 37.4 |
| event_ordering | Writing Assistant & Learning | 2 | 22.1 | 14.3 |
| information_extraction | Asking Recommendation | 2 | 75.0 | 50.0 |
| information_extraction | Coding | 2 | 83.3 | 91.7 |
| information_extraction | Legal and Administrative | 2 | 100.0 | 50.0 |
| information_extraction | Lifestyle | 2 | 87.5 | 87.5 |
| information_extraction | Math | 2 | 83.3 | 50.0 |
| information_extraction | Philosophical or Ethical Discussion | 2 | 68.8 | 25.0 |
| information_extraction | Therapy and Emotional Support | 2 | 75.0 | 50.0 |
| information_extraction | Writing Assistant & Learning | 2 | 58.3 | 75.0 |
| instruction_following | Asking Recommendation | 2 | 0.0 | 0.0 |
| instruction_following | Coding | 2 | 100.0 | 100.0 |
| instruction_following | Legal and Administrative | 2 | 0.0 | 0.0 |
| instruction_following | Lifestyle | 2 | 0.0 | 0.0 |
| instruction_following | Math | 2 | 87.5 | 75.0 |
| instruction_following | Philosophical or Ethical Discussion | 2 | 50.0 | 12.5 |
| instruction_following | Therapy and Emotional Support | 2 | 50.0 | 100.0 |
| instruction_following | Writing Assistant & Learning | 2 | 25.0 | 0.0 |
| knowledge_update | Asking Recommendation | 2 | 0.0 | 50.0 |
| knowledge_update | Coding | 2 | 100.0 | 50.0 |
| knowledge_update | Legal and Administrative | 2 | 50.0 | 50.0 |
| knowledge_update | Lifestyle | 2 | 100.0 | 50.0 |
| knowledge_update | Math | 2 | 62.5 | 100.0 |
| knowledge_update | Philosophical or Ethical Discussion | 2 | 50.0 | 50.0 |
| knowledge_update | Therapy and Emotional Support | 2 | 50.0 | 50.0 |
| knowledge_update | Writing Assistant & Learning | 2 | 50.0 | 100.0 |
| multi_session_reasoning | Asking Recommendation | 2 | 87.5 | 75.0 |
| multi_session_reasoning | Coding | 2 | 50.0 | 50.0 |
| multi_session_reasoning | Legal and Administrative | 2 | 64.3 | 71.4 |
| multi_session_reasoning | Lifestyle | 2 | 75.0 | 100.0 |
| multi_session_reasoning | Math | 2 | 100.0 | 50.0 |
| multi_session_reasoning | Philosophical or Ethical Discussion | 2 | 87.5 | 70.0 |
| multi_session_reasoning | Therapy and Emotional Support | 2 | 100.0 | 100.0 |
| multi_session_reasoning | Writing Assistant & Learning | 2 | 45.0 | 55.0 |
| preference_following | Asking Recommendation | 2 | 50.0 | 50.0 |
| preference_following | Coding | 2 | 100.0 | 75.0 |
| preference_following | Legal and Administrative | 2 | 75.0 | 75.0 |
| preference_following | Lifestyle | 2 | 50.0 | 37.5 |
| preference_following | Math | 2 | 87.5 | 87.5 |
| preference_following | Philosophical or Ethical Discussion | 2 | 75.0 | 62.5 |
| preference_following | Therapy and Emotional Support | 2 | 100.0 | 100.0 |
| preference_following | Writing Assistant & Learning | 2 | 100.0 | 25.0 |
| summarization | Asking Recommendation | 2 | 37.5 | 14.6 |
| summarization | Coding | 2 | 37.5 | 39.6 |
| summarization | Legal and Administrative | 2 | 10.4 | 8.3 |
| summarization | Lifestyle | 2 | 30.0 | 45.0 |
| summarization | Math | 2 | 20.0 | 30.0 |
| summarization | Philosophical or Ethical Discussion | 2 | 25.0 | 18.8 |
| summarization | Therapy and Emotional Support | 2 | 36.7 | 23.3 |
| summarization | Writing Assistant & Learning | 2 | 25.0 | 31.2 |
| temporal_reasoning | Asking Recommendation | 2 | 62.5 | 75.0 |
| temporal_reasoning | Coding | 2 | 25.0 | 100.0 |
| temporal_reasoning | Legal and Administrative | 2 | 100.0 | 75.0 |
| temporal_reasoning | Lifestyle | 2 | 25.0 | 25.0 |
| temporal_reasoning | Math | 2 | 50.0 | 50.0 |
| temporal_reasoning | Philosophical or Ethical Discussion | 2 | 75.0 | 75.0 |
| temporal_reasoning | Therapy and Emotional Support | 2 | 50.0 | 50.0 |
| temporal_reasoning | Writing Assistant & Learning | 2 | 0.0 | 0.0 |

## L against each system (same questions)

| Compared with | n | L higher | L lower | Difference, points [95% CI] | p |
|---|---|---|---|---|---|
| B4 | 160 | 28 | 41 | -3.4 [-9.0, +2.2] | 0.235 |

### The same comparison by history (8 histories)

| Compared with | Histories where L is higher | lower | equal | Difference, points [95% CI over histories] |
|---|---|---|---|---|
| B4 | 4 | 4 | 0 | -3.4 [-8.5, +1.3] |

## Where L loses credit

| Stage | Count |
|---|---|
| Retrieval: no gold evidence reached the context | 12 |
| Retrieval: only part of the gold evidence reached the context | 48 |
| Reading: all gold evidence was in the context | 42 |
| No evidence labels for the question | 12 |

## Predictions written before the run

| Prediction | Observed (score or difference, points) | n | Held |
|---|---|---|---|
| Ledger is at least level with hybrid retrieval overall | -3.4 | 160 | no |
| Knowledge update: Ledger is 5 points or more above hybrid retrieval | +4.7 | 16 | no |
| Abstention: Ledger scores 50 or more | 37.5 | 16 | no |
| Instruction following stays below 40 for Ledger (the question does not name the instruction) | 35.9 | 16 | yes |
| Preference following stays below 40 for Ledger | 64.1 | 16 | no |
| Event ordering stays below 40 for Ledger | 20.6 | 16 | yes |
| Summarization stays below 40 for Ledger (8k of context cannot cover a 100K conversation) | 26.4 | 16 | yes |
