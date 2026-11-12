# Results: lme_dev2_plus

Split `dev2` · 100 questions · profile `openai` · git `ef355318` · frozen: True

## Main results

| System | Budget | n | Accuracy % [95% CI] | Task-avg % | Abstention % | Evidence session recall % | Citation coverage % | Gold citation precision % | Context tokens | Total tokens in | $/query | p50 latency s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L | 8k | 100 | 68.0 [59.0–77.0] | 66.5 | 66.7 | 100.0 | 100.0 | 97.0 | 7,973 | 9,209 | 0.0015 | 0.73 |
| L+ | 8k | 100 | 67.0 [58.0–76.0] | 65.9 | 66.7 | 100.0 | 100.0 | 96.9 | 7,973 | 9,208 | 0.0015 | 0.25 |

## Accuracy by question type (%)

| System | Budget | single-session-user | single-session-assistant | single-session-preference | multi-session | knowledge-update | temporal-reasoning | abstention |
|---|---|---|---|---|---|---|---|---|
| L | 8k | 100.0 | 81.8 | 16.7 | 50.0 | 86.7 | 64.0 | 66.7 |
| L+ | 8k | 100.0 | 81.8 | 16.7 | 50.0 | 86.7 | 60.0 | 66.7 |

## L@8k vs each system (paired, same questions)

| Compared with | n | Ledger right, other wrong | Other right, Ledger wrong | Accuracy difference, points [95% CI] | McNemar p | Holm-adjusted p |
|---|---|---|---|---|---|---|
| L+@8k | 100 | 1 | 0 | +1.0 [+0.0, +3.0] | 1 | 1 |

## Where the reference system fails

| Stage | Count | Question ids |
|---|---|---|
| reading: evidence present, answer wrong | 27 | 07b6f563, 0a995998, 10d9b85a, 1568498a, 2788b940, 2ce6a0f2, 370a8ff4, 46a3abf7, 4f54b7c9, 54026fce, 6456829e, 6e984301 … |
| abstained although evidence was in context | 3 | 0edc2aef, 35a27287, gpt4_59149c78 |
| answered an unanswerable question | 2 | 09ba9854_abs, gpt4_93159ced_abs |

## Selective answering (does verification confidence predict correctness?)

Accuracy among the most confident answers at each coverage; AURC lower is better (oracle and random orderings for scale).

| System | answered | acc @100% | @90% | @80% | @70% | @50% | AURC | oracle | random |
|---|---|---|---|---|---|---|---|---|---|
| L | 94 | 69.1 | 70.6 | 72.0 | 69.7 | 68.1 | 0.320 | 0.055 | 0.312 |
| L+ | 94 | 68.1 | 70.6 | 72.0 | 71.2 | 68.1 | 0.330 | 0.059 | 0.316 |

![risk-coverage](risk_coverage.png)
