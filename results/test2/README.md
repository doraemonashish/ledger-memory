# Results: test2

Split `test2` · 150 questions · profile `openai` · git `685423bb` · frozen: True

## Main results

| System | Budget | n | Accuracy % [95% CI] | Task-avg % | Abstention % | Evidence session recall % | Citation coverage % | Gold citation precision % | Context tokens | Total tokens in | $/query | p50 latency s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 8k | 150 | 66.0 [58.0–73.3] | 70.2 | 44.4 | 97.0 | 95.1 | 94.7 | 7,970 | 8,359 | 0.0014 | 5.71 |
| L | 8k | 150 | 76.0 [69.3–82.7] | 80.3 | 55.6 | 98.9 | 100.0 | 92.5 | 7,977 | 9,344 | 0.0016 | 7.05 |
| L+dates | 8k | 150 | 74.7 [67.3–81.3] | 76.1 | 33.3 | 98.6 | 100.0 | 93.5 | 8,033 | 9,330 | 0.0016 | 7.38 |

## Accuracy by question type (%)

| System | Budget | single-session-user | single-session-assistant | single-session-preference | multi-session | knowledge-update | temporal-reasoning | abstention |
|---|---|---|---|---|---|---|---|---|
| B4 | 8k | 94.7 | 81.2 | 55.6 | 59.5 | 77.3 | 52.6 | 44.4 |
| L | 8k | 100.0 | 93.8 | 66.7 | 67.6 | 90.9 | 63.2 | 55.6 |
| L+dates | 8k | 100.0 | 93.8 | 33.3 | 73.0 | 90.9 | 65.8 | 33.3 |

## L@8k vs each system (paired, same questions)

| Compared with | n | Ledger right, other wrong | Other right, Ledger wrong | Accuracy difference, points [95% CI] | McNemar p | Holm-adjusted p |
|---|---|---|---|---|---|---|
| B4@8k | 150 | 24 | 9 | +10.0 [+2.7, +17.3] | 0.0135 | 0.0271 |
| L+dates@8k | 150 | 6 | 4 | +1.3 [-2.7, +5.3] | 0.754 | 0.754 |

## Where the reference system fails

| Stage | Count | Question ids |
|---|---|---|
| reading: evidence present, answer wrong | 25 | 06f04340, 0bc8ad92, 0bc8ad93, 1a8a66a6, 1da05512, 37f165cf, 59524333, 88432d0a, a08a253f, b46e15ed, b5ef892d, caf03d32 … |
| answered an unanswerable question | 4 | 031748ae_abs, 2133c1b5_abs, c8090214_abs, gpt4_fe651585_abs |
| partial retrieval: some gold sessions missing | 4 | eac54add, gpt4_4929293b, gpt4_7abb270c, gpt4_7f6b06db |
| abstained although evidence was in context | 3 | 0bb5a684, 7a8d0b71, edced276 |

## Selective answering (does verification confidence predict correctness?)

Accuracy among the most confident answers at each coverage; AURC lower is better (oracle and random orderings for scale).

| System | answered | acc @100% | @90% | @80% | @70% | @50% | AURC | oracle | random |
|---|---|---|---|---|---|---|---|---|---|
| L | 142 | 76.8 | 78.9 | 81.6 | 82.8 | 84.5 | 0.217 | 0.030 | 0.230 |
| L+dates | 142 | 77.5 | 79.7 | 82.5 | 83.8 | 84.5 | 0.197 | 0.028 | 0.223 |

![risk-coverage](risk_coverage.png)
