# Results: main_test

Split `test` · 150 questions · profile `openai` · git `214cb63c` · frozen: True

## Main results

| System | Budget | n | Accuracy % [95% CI] | Task-avg % | Abstention % | Evidence session recall % | Citation coverage % | Gold citation precision % | Context tokens | Total tokens in | $/query | p50 latency s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B0 | 8k | 150 | 6.0 [2.7–10.0] | 0.0 | 100.0 | 0.0 | – | – | 7.0 | 395 | 0.0001 | 0.95 |
| B1 | full | 150 | 56.0 [48.0–64.0] | 59.9 | 44.4 | 100.0 | 98.0 | 81.2 | 106,224 | 106,612 | 0.0161 | 9.50 |
| B1t | 8k | 150 | 15.3 [10.0–21.3] | 11.5 | 88.9 | 12.1 | 100.0 | 57.2 | 7,807 | 8,196 | 0.0013 | 3.56 |
| B2 | 8k | 150 | 14.0 [8.7–20.0] | 10.0 | 100.0 | 9.3 | 98.6 | 50.4 | 7,830 | 8,219 | 0.0013 | 2.98 |
| B3 | 8k | 150 | 69.3 [62.0–76.7] | 71.7 | 77.8 | 96.2 | 98.3 | 96.0 | 7,960 | 8,348 | 0.0014 | 3.76 |
| B4 | 8k | 150 | 70.7 [63.3–78.0] | 75.2 | 55.6 | 97.3 | 99.0 | 95.0 | 7,972 | 8,360 | 0.0014 | 3.37 |
| B4P | 8k | 150 | 67.3 [59.3–74.7] | 71.0 | 55.6 | 97.3 | 99.0 | 94.2 | 7,972 | 8,911 | 0.0014 | 3.12 |
| B5 | 8k | 150 | 28.7 [21.3–36.0] | 28.6 | 77.8 | 0.0 | 0.0 | – | 3,351 | 3,739 | 0.0006 | 2.44 |
| B6 | 8k | 150 | 59.3 [51.3–67.3] | 60.3 | 77.8 | 99.0 | 99.0 | 94.4 | 2,567 | 2,955 | 0.0006 | 3.10 |
| L | 8k | 150 | 78.7 [72.0–84.7] | 81.3 | 55.6 | 99.8 | 100.0 | 93.5 | 7,974 | 9,222 | 0.0015 | 5.73 |
| O | full | 150 | 80.0 [73.3–86.0] | 83.7 | 55.6 | 100.0 | 99.7 | 100.0 | 5,918 | 6,306 | 0.0010 | 3.01 |

## Accuracy by question type (%)

| System | Budget | single-session-user | single-session-assistant | single-session-preference | multi-session | knowledge-update | temporal-reasoning | abstention |
|---|---|---|---|---|---|---|---|---|
| B0 | 8k | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 |
| B1 | full | 100.0 | 82.4 | 22.2 | 38.9 | 81.8 | 34.2 | 44.4 |
| B1t | 8k | 15.8 | 5.9 | 11.1 | 2.8 | 22.7 | 10.5 | 88.9 |
| B2 | 8k | 15.8 | 11.8 | 11.1 | 0.0 | 13.6 | 7.9 | 100.0 |
| B3 | 8k | 100.0 | 94.1 | 44.4 | 52.8 | 86.4 | 52.6 | 77.8 |
| B4 | 8k | 100.0 | 94.1 | 55.6 | 52.8 | 90.9 | 57.9 | 55.6 |
| B4P | 8k | 100.0 | 88.2 | 44.4 | 50.0 | 90.9 | 52.6 | 55.6 |
| B5 | 8k | 21.1 | 23.5 | 44.4 | 5.6 | 45.5 | 31.6 | 77.8 |
| B6 | 8k | 73.7 | 64.7 | 44.4 | 25.0 | 90.9 | 63.2 | 77.8 |
| L | 8k | 100.0 | 82.4 | 66.7 | 69.4 | 95.5 | 73.7 | 55.6 |
| O | full | 100.0 | 100.0 | 66.7 | 66.7 | 95.5 | 73.7 | 55.6 |

## L@8k vs each system (paired, same questions)

| Compared with | n | Ledger right, other wrong | Other right, Ledger wrong | Accuracy difference, points [95% CI] | McNemar p | Holm-adjusted p |
|---|---|---|---|---|---|---|
| B0@8k | 150 | 113 | 4 | +72.7 [+64.0, +80.7] | 9.25e-29 | 8.32e-28 |
| B1@full | 150 | 43 | 9 | +22.7 [+14.0, +31.3] | 2.04e-06 | 1.02e-05 |
| B1t@8k | 150 | 99 | 4 | +63.3 [+54.7, +72.0] | 9.08e-25 | 7.26e-24 |
| B2@8k | 150 | 102 | 5 | +64.7 [+56.0, +73.3] | 1.38e-24 | 9.64e-24 |
| B3@8k | 150 | 27 | 13 | +9.3 [+1.3, +17.3] | 0.0385 | 0.0714 |
| B4@8k | 150 | 20 | 8 | +8.0 [+1.3, +15.3] | 0.0357 | 0.0714 |
| B4P@8k | 150 | 25 | 8 | +11.3 [+4.0, +18.7] | 0.00455 | 0.0137 |
| B5@8k | 150 | 82 | 7 | +50.0 [+40.7, +59.3] | 2.43e-17 | 1.46e-16 |
| B6@8k | 150 | 39 | 10 | +19.3 [+10.7, +28.0] | 3.85e-05 | 0.000154 |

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
| L | 140 | 81.4 | 85.7 | 85.7 | 86.7 | 85.7 | 0.139 | 0.019 | 0.188 |

![risk-coverage](risk_coverage.png)
