# Results: ablations

Split `test` · 150 questions · profile `openai` · git `214cb63c` · frozen: True

## Main results

| System | Budget | n | Accuracy % [95% CI] | Task-avg % | Abstention % | Evidence session recall % | Citation coverage % | Gold citation precision % | Context tokens | Total tokens in | $/query | p50 latency s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L | 8k | 150 | 78.7 [72.0–84.7] | 81.3 | 55.6 | 99.8 | 100.0 | 93.5 | 7,974 | 9,222 | 0.0015 | 0.10 |
| L-programs | 8k | 150 | 78.7 [72.0–84.7] | 81.3 | 55.6 | 99.8 | 100.0 | 93.5 | 7,974 | 9,222 | 0.0015 | 0.06 |
| L-provenance | 8k | 150 | 80.7 [74.0–86.7] | 80.9 | 66.7 | 99.8 | 100.0 | 93.9 | 7,971 | 9,074 | 0.0015 | 4.42 |
| L-lexical | 8k | 150 | 78.7 [72.0–84.7] | 81.3 | 55.6 | 99.8 | 100.0 | 93.5 | 7,974 | 9,222 | 0.0015 | 0.06 |
| L-verifier | 8k | 150 | 80.7 [74.0–86.7] | 83.7 | 55.6 | 99.8 | 99.5 | 94.9 | 7,974 | 8,492 | 0.0014 | 0.05 |
| L-analysis | 8k | 150 | 78.7 [72.0–84.7] | 81.3 | 55.6 | 99.8 | 100.0 | 93.5 | 7,974 | 9,222 | 0.0015 | 0.06 |
| L-time | 8k | 150 | 78.0 [71.3–84.7] | 81.8 | 33.3 | 99.8 | 100.0 | 93.9 | 7,975 | 9,288 | 0.0015 | 3.98 |
| L-supersession | 8k | 150 | 80.7 [74.0–86.7] | 81.3 | 66.7 | 99.8 | 100.0 | 93.1 | 7,972 | 9,264 | 0.0015 | 5.02 |
| L-facts | 8k | 150 | 67.3 [60.0–74.7] | 70.6 | 44.4 | 97.6 | 100.0 | 95.0 | 7,967 | 9,190 | 0.0015 | 4.65 |
| L-notes | 8k | 150 | 76.7 [69.3–83.3] | 77.3 | 88.9 | 99.8 | 100.0 | 95.3 | 7,974 | 8,952 | 0.0014 | 3.10 |

## Accuracy by question type (%)

| System | Budget | single-session-user | single-session-assistant | single-session-preference | multi-session | knowledge-update | temporal-reasoning | abstention |
|---|---|---|---|---|---|---|---|---|
| L | 8k | 100.0 | 82.4 | 66.7 | 69.4 | 95.5 | 73.7 | 55.6 |
| L-programs | 8k | 100.0 | 82.4 | 66.7 | 69.4 | 95.5 | 73.7 | 55.6 |
| L-provenance | 8k | 94.7 | 88.2 | 55.6 | 77.8 | 95.5 | 73.7 | 66.7 |
| L-lexical | 8k | 100.0 | 82.4 | 66.7 | 69.4 | 95.5 | 73.7 | 55.6 |
| L-verifier | 8k | 100.0 | 94.1 | 66.7 | 69.4 | 95.5 | 76.3 | 55.6 |
| L-analysis | 8k | 100.0 | 82.4 | 66.7 | 69.4 | 95.5 | 73.7 | 55.6 |
| L-time | 8k | 100.0 | 82.4 | 66.7 | 75.0 | 95.5 | 71.1 | 33.3 |
| L-supersession | 8k | 100.0 | 88.2 | 55.6 | 77.8 | 95.5 | 71.1 | 66.7 |
| L-facts | 8k | 100.0 | 82.4 | 44.4 | 52.8 | 86.4 | 57.9 | 44.4 |
| L-notes | 8k | 94.7 | 88.2 | 55.6 | 63.9 | 95.5 | 65.8 | 88.9 |

## L@8k vs each system (paired, same questions)

| Compared with | n | Ledger right, other wrong | Other right, Ledger wrong | Accuracy difference, points [95% CI] | McNemar p | Holm-adjusted p |
|---|---|---|---|---|---|---|
| L-programs@8k | 150 | 0 | 0 | +0.0 [+0.0, +0.0] | 1 | 1 |
| L-provenance@8k | 150 | 4 | 7 | -2.0 [-6.7, +2.0] | 0.549 | 1 |
| L-lexical@8k | 150 | 0 | 0 | +0.0 [+0.0, +0.0] | 1 | 1 |
| L-verifier@8k | 150 | 0 | 3 | -2.0 [-4.7, +0.0] | 0.25 | 1 |
| L-analysis@8k | 150 | 0 | 0 | +0.0 [+0.0, +0.0] | 1 | 1 |
| L-time@8k | 150 | 5 | 4 | +0.7 [-3.3, +4.7] | 1 | 1 |
| L-supersession@8k | 150 | 4 | 7 | -2.0 [-6.7, +2.0] | 0.549 | 1 |
| L-facts@8k | 150 | 24 | 7 | +11.3 [+4.7, +18.7] | 0.00333 | 0.0299 |
| L-notes@8k | 150 | 13 | 10 | +2.0 [-4.0, +8.0] | 0.678 | 1 |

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
| L | 140 | 81.4 | 85.7 | 85.7 | 86.7 | 85.7 | 0.143 | 0.019 | 0.184 |
| L-programs | 140 | 81.4 | 85.7 | 85.7 | 86.7 | 85.7 | 0.152 | 0.019 | 0.184 |
| L-provenance | 137 | 83.9 | 87.0 | 87.3 | 87.5 | 86.8 | 0.131 | 0.014 | 0.161 |
| L-lexical | 140 | 81.4 | 85.7 | 85.7 | 86.7 | 85.7 | 0.150 | 0.019 | 0.186 |
| L-analysis | 140 | 81.4 | 85.7 | 85.7 | 86.7 | 85.7 | 0.150 | 0.019 | 0.186 |
| L-time | 142 | 81.0 | 85.9 | 86.8 | 86.9 | 87.3 | 0.137 | 0.020 | 0.190 |
| L-supersession | 140 | 82.1 | 86.5 | 87.5 | 88.8 | 90.0 | 0.121 | 0.018 | 0.182 |
| L-facts | 140 | 69.3 | 73.0 | 74.1 | 77.6 | 77.1 | 0.241 | 0.054 | 0.307 |
| L-notes | 134 | 79.1 | 82.6 | 83.2 | 86.2 | 83.6 | 0.156 | 0.024 | 0.210 |

![risk-coverage](risk_coverage.png)
