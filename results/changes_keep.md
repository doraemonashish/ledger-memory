# Keep decisions for the later changes (development questions: runs/changes_dev2, runs/changes_dev)

| Change | n | b (X right, L wrong) | c (L right, X wrong) | net | target type net | worst other type | keep |
|---|---|---|---|---|---|---|---|
| L+flag | 150 | 0 | 0 | +0 | all: +0 | +0 | drop |
| L+assist | 150 | 1 | 0 | +1 | single-session-assistant: +1 | +0 | drop |
| L+dates | 150 | 10 | 4 | +6 | temporal-reasoning: +3 | -1 | **keep** |

All three together (L+all3) vs L on 150 questions: b=9, c=3, net +6 (reported, not used by the rule).
L: 104/150 on the development pool.
B4: 111/150 on the development pool.

Kept: L+dates -> overrides {'time_offsets': True}
Decided 2026-11-10 16:40 IST.
