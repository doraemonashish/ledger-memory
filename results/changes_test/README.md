# Results: changes_test

Split `test` · 150 questions · profile `openai` · git `09ab4377` · frozen: True

## Main results

| System | Budget | n | Accuracy % [95% CI] | Task-avg % | Abstention % | Evidence session recall % | Citation coverage % | Gold citation precision % | Context tokens | Total tokens in | $/query | p50 latency s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L | 8k | 150 | 78.7 [72.0–84.7] | 81.3 | 55.6 | 99.8 | 100.0 | 93.5 | 7,974 | 9,222 | 0.0015 | 0.48 |
| L+dates | 8k | 150 | 80.0 [73.3–86.0] | 83.6 | 33.3 | 99.6 | 100.0 | 94.0 | 8,032 | 9,323 | 0.0016 | 6.76 |

## Accuracy by question type (%)

| System | Budget | single-session-user | single-session-assistant | single-session-preference | multi-session | knowledge-update | temporal-reasoning | abstention |
|---|---|---|---|---|---|---|---|---|
| L | 8k | 100.0 | 82.4 | 66.7 | 69.4 | 95.5 | 73.7 | 55.6 |
| L+dates | 8k | 100.0 | 88.2 | 66.7 | 77.8 | 95.5 | 73.7 | 33.3 |

## L@8k vs each system (paired, same questions)

| Compared with | n | Ledger right, other wrong | Other right, Ledger wrong | Accuracy difference, points [95% CI] | McNemar p | Holm-adjusted p |
|---|---|---|---|---|---|---|
| L+dates@8k | 150 | 4 | 6 | -1.3 [-5.3, +2.7] | 0.754 | 0.754 |

## Where the reference system fails

| Stage | Count | Question ids |
|---|---|---|
| reading: evidence present, answer wrong | 20 | 08f4fc43, 1903aded, 1c0ddc50, 60159905, 67e0d0f2, 6a1eabeb, 7024f17c, 73d42213, 9d25d4e0, 9ee3ecd6, b46e15ee, gpt4_194be4b3 … |
| abstained although evidence was in context | 5 | 157a136e, 75832dbd, 8752c811, 89527b6b, gpt4_f420262d |
| answered an unanswerable question | 4 | ba358f49_abs, bc8a6e93_abs, f4f1d8a4_abs, f685340e_abs |
| reading/verification: evidence present, claims dropped | 2 | afdc33df, gpt4_d6585ce8 |
| partial retrieval: some gold sessions missing | 1 | gpt4_e061b84f |

## Selective answering (does verification confidence predict correctness?)

Accuracy among the most confident answers at each coverage; AURC lower is better (oracle and random orderings for scale).

| System | answered | acc @100% | @90% | @80% | @70% | @50% | AURC | oracle | random |
|---|---|---|---|---|---|---|---|---|---|
| L | 140 | 81.4 | 85.7 | 85.7 | 86.7 | 84.3 | 0.141 | 0.019 | 0.186 |
| L+dates | 140 | 82.9 | 85.7 | 89.3 | 87.8 | 85.7 | 0.105 | 0.016 | 0.167 |

![risk-coverage](risk_coverage.png)
