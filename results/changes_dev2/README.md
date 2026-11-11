# Results: changes_dev2

Split `dev2` · 100 questions · profile `openai` · git `75cd602e` · frozen: True

## Main results

| System | Budget | n | Accuracy % [95% CI] | Task-avg % | Abstention % | Evidence session recall % | Citation coverage % | Gold citation precision % | Context tokens | Total tokens in | $/query | p50 latency s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 8k | 100 | 77.0 [68.0–85.0] | 73.3 | 83.3 | 98.7 | 98.0 | 96.0 | 7,975 | 8,364 | 0.0014 | 0.09 |
| L | 8k | 100 | 68.0 [59.0–77.0] | 66.5 | 66.7 | 100.0 | 100.0 | 97.0 | 7,973 | 9,209 | 0.0015 | 0.14 |
| L+flag | 8k | 100 | 68.0 [59.0–77.0] | 66.5 | 66.7 | 100.0 | 100.0 | 97.0 | 7,973 | 9,209 | 0.0015 | 0.12 |
| L+assist | 8k | 100 | 69.0 [60.0–78.0] | 68.0 | 66.7 | 100.0 | 100.0 | 96.9 | 7,973 | 9,207 | 0.0015 | 0.14 |
| L+dates | 8k | 100 | 73.0 [64.0–82.0] | 71.1 | 50.0 | 100.0 | 100.0 | 96.1 | 8,028 | 9,267 | 0.0015 | 12.10 |
| L+all3 | 8k | 100 | 72.0 [63.0–81.0] | 69.9 | 50.0 | 100.0 | 100.0 | 96.3 | 8,030 | 9,274 | 0.0015 | 0.12 |

## Accuracy by question type (%)

| System | Budget | single-session-user | single-session-assistant | single-session-preference | multi-session | knowledge-update | temporal-reasoning | abstention |
|---|---|---|---|---|---|---|---|---|
| B4 | 8k | 100.0 | 90.9 | 16.7 | 75.0 | 93.3 | 64.0 | 83.3 |
| L | 8k | 100.0 | 81.8 | 16.7 | 50.0 | 86.7 | 64.0 | 66.7 |
| L+flag | 8k | 100.0 | 81.8 | 16.7 | 50.0 | 86.7 | 64.0 | 66.7 |
| L+assist | 8k | 100.0 | 90.9 | 16.7 | 50.0 | 86.7 | 64.0 | 66.7 |
| L+dates | 8k | 100.0 | 81.8 | 16.7 | 62.5 | 93.3 | 72.0 | 50.0 |
| L+all3 | 8k | 100.0 | 81.8 | 16.7 | 62.5 | 86.7 | 72.0 | 50.0 |

## L@8k vs each system (paired, same questions)

| Compared with | n | Ledger right, other wrong | Other right, Ledger wrong | Accuracy difference, points [95% CI] | McNemar p | Holm-adjusted p |
|---|---|---|---|---|---|---|
| B4@8k | 100 | 4 | 13 | -9.0 [-17.0, -1.0] | 0.049 | 0.245 |
| L+flag@8k | 100 | 0 | 0 | +0.0 [+0.0, +0.0] | 1 | 1 |
| L+assist@8k | 100 | 0 | 1 | -1.0 [-3.0, +0.0] | 1 | 1 |
| L+dates@8k | 100 | 3 | 8 | -5.0 [-12.0, +1.0] | 0.227 | 0.906 |
| L+all3@8k | 100 | 3 | 7 | -4.0 [-10.0, +2.0] | 0.344 | 1 |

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
| L | 94 | 69.1 | 70.6 | 72.0 | 69.7 | 68.1 | 0.327 | 0.055 | 0.310 |
| L+flag | 94 | 69.1 | 70.6 | 72.0 | 69.7 | 68.1 | 0.326 | 0.055 | 0.308 |
| L+assist | 94 | 70.2 | 71.8 | 73.3 | 71.2 | 72.3 | 0.304 | 0.051 | 0.299 |
| L+dates | 94 | 75.5 | 74.1 | 77.3 | 77.3 | 74.5 | 0.242 | 0.034 | 0.244 |
| L+all3 | 94 | 74.5 | 72.9 | 76.0 | 75.8 | 72.3 | 0.252 | 0.037 | 0.253 |

![risk-coverage](risk_coverage.png)
