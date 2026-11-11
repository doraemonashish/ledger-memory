# Results: reader_gpt4o

Split `test` · 150 questions · profile `openai_4o_reader` · git `bf33d77a` · frozen: True

## Main results

| System | Budget | n | Accuracy % [95% CI] | Task-avg % | Abstention % | Evidence session recall % | Citation coverage % | Gold citation precision % | Context tokens | Total tokens in | $/query | p50 latency s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B4 | 8k | 150 | 79.3 [72.7–85.3] | 81.3 | 66.7 | 97.3 | 100.0 | 97.6 | 7,972 | 8,360 | 0.0222 | 3.33 |
| L | 8k | 150 | 86.0 [80.0–91.3] | 85.4 | 100.0 | 99.8 | 100.0 | 96.2 | 7,974 | 8,966 | 0.0241 | 3.60 |

## Accuracy by question type (%)

| System | Budget | single-session-user | single-session-assistant | single-session-preference | multi-session | knowledge-update | temporal-reasoning | abstention |
|---|---|---|---|---|---|---|---|---|
| B4 | 8k | 94.7 | 100.0 | 55.6 | 63.9 | 100.0 | 73.7 | 66.7 |
| L | 8k | 94.7 | 94.1 | 66.7 | 80.6 | 100.0 | 76.3 | 100.0 |

## L@8k vs each system (paired, same questions)

| Compared with | n | Ledger right, other wrong | Other right, Ledger wrong | Accuracy difference, points [95% CI] | McNemar p | Holm-adjusted p |
|---|---|---|---|---|---|---|
| B4@8k | 150 | 17 | 7 | +6.7 [+0.0, +13.3] | 0.0639 | 0.0639 |

## Where the reference system fails

| Stage | Count | Question ids |
|---|---|---|
| reading: evidence present, answer wrong | 12 | 08f4fc43, 1c0ddc50, 58ef2f1c, 73d42213, 9d25d4e0, 9ee3ecd6, afdc33df, gpt4_194be4b3, gpt4_8279ba03, gpt4_ab202e7f, gpt4_d6585ce9, gpt4_e05b82a6 |
| abstained although evidence was in context | 8 | 157a136e, 75832dbd, 8752c811, gpt4_2d58bcd6, gpt4_468eb063, gpt4_74aed68e, gpt4_d6585ce8, gpt4_f420262d |
| partial retrieval: some gold sessions missing | 1 | gpt4_e061b84f |

## Selective answering (does verification confidence predict correctness?)

Accuracy among the most confident answers at each coverage; AURC lower is better (oracle and random orderings for scale).

| System | answered | acc @100% | @90% | @80% | @70% | @50% | AURC | oracle | random |
|---|---|---|---|---|---|---|---|---|---|
| L | 134 | 90.3 | 92.6 | 93.5 | 92.6 | 91.0 | 0.072 | 0.005 | 0.096 |

![risk-coverage](risk_coverage.png)
