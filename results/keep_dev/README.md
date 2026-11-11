# Results: keep_dev

Split `dev` · 50 questions · profile `openai` · git `62698167` · frozen: False

## Main results

| System | Budget | n | Accuracy % [95% CI] | Task-avg % | Abstention % | Evidence session recall % | Citation coverage % | Gold citation precision % | Context tokens | Total tokens in | $/query | p50 latency s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L | 8k | 50 | 74.0 [62.0–86.0] | 74.7 | 33.3 | 100.0 | 100.0 | 94.2 | 7,989 | 10,488 | 0.0018 | 6.20 |
| L-programs | 8k | 50 | 74.0 [62.0–86.0] | 74.8 | 33.3 | 100.0 | 100.0 | 93.2 | 7,987 | 9,692 | 0.0016 | 5.63 |
| L-provenance | 8k | 50 | 70.0 [56.0–82.0] | 73.2 | 33.3 | 100.0 | 100.0 | 95.5 | 7,988 | 9,963 | 0.0017 | 3.76 |
| L-lexical | 8k | 50 | 74.0 [62.0–86.0] | 74.7 | 33.3 | 100.0 | 100.0 | 94.2 | 7,989 | 10,488 | 0.0018 | 0.12 |
| L-verifier | 8k | 50 | 74.0 [62.0–86.0] | 74.7 | 33.3 | 100.0 | 100.0 | 95.7 | 7,989 | 9,708 | 0.0016 | 0.12 |
| L-analysis | 8k | 50 | 80.0 [68.0–90.0] | 79.8 | 33.3 | 100.0 | 100.0 | 92.4 | 7,974 | 9,932 | 0.0016 | 4.42 |
| L-time | 8k | 50 | 70.0 [56.0–82.0] | 72.2 | 33.3 | 100.0 | 100.0 | 91.6 | 7,986 | 10,731 | 0.0018 | 4.41 |
| L-supersession | 8k | 50 | 74.0 [62.0–86.0] | 75.8 | 33.3 | 100.0 | 100.0 | 96.0 | 7,991 | 10,427 | 0.0018 | 4.09 |
| L-facts | 8k | 50 | 44.0 [30.0–58.0] | 50.1 | 33.3 | 99.3 | 100.0 | 93.1 | 7,990 | 10,365 | 0.0017 | 4.12 |
| L-notes | 8k | 50 | 64.0 [50.0–78.0] | 68.2 | 33.3 | 100.0 | 100.0 | 97.3 | 7,985 | 9,894 | 0.0016 | 2.98 |
| L-core | 8k | 50 | 74.0 [62.0–86.0] | 75.9 | 33.3 | 100.0 | 100.0 | 94.3 | 7,988 | 9,422 | 0.0016 | 4.24 |
| B4 | 8k | 50 | 68.0 [54.0–80.0] | 71.0 | 33.3 | 98.9 | 99.0 | 97.2 | 7,970 | 8,360 | 0.0014 | 2.93 |
| B4P | 8k | 50 | 62.0 [48.0–76.0] | 60.3 | 33.3 | 98.9 | 100.0 | 95.0 | 7,970 | 8,911 | 0.0014 | 2.61 |

## Accuracy by question type (%)

| System | Budget | single-session-user | single-session-assistant | single-session-preference | multi-session | knowledge-update | temporal-reasoning | abstention |
|---|---|---|---|---|---|---|---|---|
| L | 8k | 100.0 | 100.0 | 33.3 | 66.7 | 71.4 | 76.9 | 33.3 |
| L-programs | 8k | 100.0 | 100.0 | 33.3 | 75.0 | 71.4 | 69.2 | 33.3 |
| L-provenance | 8k | 100.0 | 100.0 | 33.3 | 58.3 | 85.7 | 61.5 | 33.3 |
| L-lexical | 8k | 100.0 | 100.0 | 33.3 | 66.7 | 71.4 | 76.9 | 33.3 |
| L-verifier | 8k | 100.0 | 100.0 | 33.3 | 66.7 | 71.4 | 76.9 | 33.3 |
| L-analysis | 8k | 100.0 | 100.0 | 33.3 | 75.0 | 85.7 | 84.6 | 33.3 |
| L-time | 8k | 100.0 | 100.0 | 33.3 | 66.7 | 71.4 | 61.5 | 33.3 |
| L-supersession | 8k | 100.0 | 100.0 | 33.3 | 66.7 | 85.7 | 69.2 | 33.3 |
| L-facts | 8k | 83.3 | 100.0 | 0.0 | 8.3 | 85.7 | 23.1 | 33.3 |
| L-notes | 8k | 100.0 | 100.0 | 33.3 | 58.3 | 71.4 | 46.2 | 33.3 |
| L-core | 8k | 100.0 | 100.0 | 33.3 | 75.0 | 85.7 | 61.5 | 33.3 |
| B4 | 8k | 100.0 | 100.0 | 33.3 | 75.0 | 71.4 | 46.2 | 33.3 |
| B4P | 8k | 100.0 | 83.3 | 0.0 | 75.0 | 57.1 | 46.2 | 33.3 |

## L@8k vs each system (paired, same questions)

| Compared with | n | Ledger right, other wrong | Other right, Ledger wrong | Accuracy difference, points [95% CI] | McNemar p | Holm-adjusted p |
|---|---|---|---|---|---|---|
| L-programs@8k | 50 | 1 | 1 | +0.0 [-6.0, +6.0] | 1 | 1 |
| L-provenance@8k | 50 | 3 | 1 | +4.0 [-4.0, +12.0] | 0.625 | 1 |
| L-lexical@8k | 50 | 0 | 0 | +0.0 [+0.0, +0.0] | 1 | 1 |
| L-verifier@8k | 50 | 0 | 0 | +0.0 [+0.0, +0.0] | 1 | 1 |
| L-analysis@8k | 50 | 0 | 3 | -6.0 [-14.0, +0.0] | 0.25 | 1 |
| L-time@8k | 50 | 2 | 0 | +4.0 [+0.0, +10.0] | 0.5 | 1 |
| L-supersession@8k | 50 | 2 | 2 | +0.0 [-8.0, +8.0] | 1 | 1 |
| L-facts@8k | 50 | 17 | 2 | +30.0 [+16.0, +46.0] | 0.000729 | 0.00874 |
| L-notes@8k | 50 | 6 | 1 | +10.0 [+0.0, +20.0] | 0.125 | 1 |
| L-core@8k | 50 | 2 | 2 | +0.0 [-8.0, +8.0] | 1 | 1 |
| B4@8k | 50 | 5 | 2 | +6.0 [-4.0, +16.0] | 0.453 | 1 |
| B4P@8k | 50 | 7 | 1 | +12.0 [+2.0, +24.0] | 0.0703 | 0.773 |

## Where the reference system fails

| Stage | Count | Question ids |
|---|---|---|
| reading: evidence present, answer wrong | 8 | 09d032c9, 2e6d26dc, 41698283, 618f13b2, 982b5123, a3838d2b, d01c6aa8, d682f1a2 |
| reading/verification: evidence present, claims dropped | 3 | 09ba9854, a89d7624, gpt4_a56e767c |
| answered an unanswerable question | 2 | a96c20ee_abs, gpt4_70e84552_abs |

## Selective answering (does verification confidence predict correctness?)

Accuracy among the most confident answers at each coverage; AURC lower is better (oracle and random orderings for scale).

| System | answered | acc @100% | @90% | @80% | @70% | @50% | AURC | oracle | random |
|---|---|---|---|---|---|---|---|---|---|
| L | 49 | 75.5 | 79.5 | 76.9 | 76.5 | 83.3 | 0.174 | 0.035 | 0.241 |
| L-programs | 49 | 75.5 | 77.3 | 76.9 | 79.4 | 87.5 | 0.151 | 0.035 | 0.245 |
| L-provenance | 50 | 70.0 | 73.3 | 72.5 | 77.1 | 84.0 | 0.188 | 0.053 | 0.295 |
| L-lexical | 49 | 75.5 | 79.5 | 76.9 | 76.5 | 83.3 | 0.170 | 0.035 | 0.244 |
| L-analysis | 48 | 81.2 | 81.4 | 78.9 | 82.4 | 87.5 | 0.120 | 0.021 | 0.186 |
| L-time | 50 | 70.0 | 75.6 | 72.5 | 71.4 | 80.0 | 0.198 | 0.053 | 0.300 |
| L-supersession | 49 | 75.5 | 75.0 | 71.8 | 76.5 | 79.2 | 0.193 | 0.035 | 0.243 |
| L-facts | 40 | 52.5 | 55.6 | 53.1 | 57.1 | 75.0 | 0.299 | 0.143 | 0.460 |
| L-notes | 49 | 65.3 | 65.9 | 66.7 | 73.5 | 75.0 | 0.225 | 0.072 | 0.350 |
| L-core | 49 | 75.5 | 77.3 | 76.9 | 79.4 | 87.5 | 0.136 | 0.035 | 0.244 |

![risk-coverage](risk_coverage.png)
