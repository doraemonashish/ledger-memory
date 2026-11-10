# v2 keep decisions (development pool: runs/v2_dev, runs/v2_devold)

| Change | n | b (X right, L wrong) | c (L right, X wrong) | net | target type net | worst other type | keep |
|---|---|---|---|---|---|---|---|
| Lflag | 150 | 0 | 0 | +0 | all: +0 | +0 | drop |
| Lasst | 150 | 1 | 0 | +1 | single-session-assistant: +1 | +0 | drop |
| Ltime | 150 | 10 | 4 | +6 | temporal-reasoning: +3 | -1 | **keep** |

All three together (V2all) vs L on 150 questions: b=9, c=3, net +6 (reported, not used by the rule).
L: 104/150 on the development pool.
B4: 111/150 on the development pool.

v2 = v1 + Ltime -> overrides {'time_offsets': True}
Decided 2026-11-10 16:40.
