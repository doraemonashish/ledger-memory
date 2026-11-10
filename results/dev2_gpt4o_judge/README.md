# Results: dev2_gpt4o_judge

Split `dev2` · 100 questions · profile `openai` · git `d2877b9b` · frozen: True

## Main results

| System | Budget | n | Accuracy % [95% CI] | Task-avg % | Abstention % | Evidence session recall % | Citation coverage % | Gold citation precision % | Context tokens | Total tokens in | $/query | p50 latency s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 8k | 100 | 75.0 [66.0–83.0] | 72.7 | 66.7 | 98.7 | 98.0 | 96.0 | 7,975 | 8,364 | 0.0014 | 0.26 |
| L | 8k | 100 | 72.0 [63.0–80.0] | 71.3 | 66.7 | 100.0 | 100.0 | 97.0 | 7,973 | 9,209 | 0.0015 | 0.86 |

## Accuracy by question type (%)

| System | Budget | single-session-user | single-session-assistant | single-session-preference | multi-session | knowledge-update | temporal-reasoning | abstention |
|---|---|---|---|---|---|---|---|---|
| B4 | 8k | 100.0 | 90.9 | 16.7 | 75.0 | 93.3 | 60.0 | 66.7 |
| L | 8k | 100.0 | 81.8 | 33.3 | 54.2 | 86.7 | 72.0 | 66.7 |

## L@8k vs each system (paired, same questions)

| Compared with | n | Ledger right, other wrong | Other right, Ledger wrong | Accuracy difference, points [95% CI] | McNemar p | Holm-adjusted p |
|---|---|---|---|---|---|---|
| B4@8k | 100 | 6 | 9 | -3.0 [-11.0, +5.0] | 0.607 | 0.607 |

## Where the reference system fails

| Stage | Count | Question ids |
|---|---|---|
| reading: evidence present, answer wrong | 23 | 07b6f563, 0a995998, 10d9b85a, 1568498a, 2788b940, 2ce6a0f2, 370a8ff4, 46a3abf7, 4f54b7c9, 54026fce, 6e984301, 778164c6 … |
| abstained although evidence was in context | 3 | 0edc2aef, 35a27287, gpt4_59149c78 |
| answered an unanswerable question | 2 | 09ba9854_abs, gpt4_93159ced_abs |

## Selective answering (does verification confidence predict correctness?)

Accuracy among the most confident answers at each coverage; AURC lower is better (oracle and random orderings for scale).

| System | answered | acc @100% | @90% | @80% | @70% | @50% | AURC | oracle | random |
|---|---|---|---|---|---|---|---|---|---|
| L | 94 | 73.4 | 75.3 | 77.3 | 74.2 | 72.3 | 0.280 | 0.040 | 0.272 |

![risk-coverage](risk_coverage.png)
