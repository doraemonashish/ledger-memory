# Keep-or-drop decisions (keep_dev)

Dev questions with every variant judged; budget 8000; profile openai; git 62698167. Rule: see scripts/keep_plan.py.

| Component | Rule | L acc % | without % | helped (b) | hurt (c) | net | diff, points [95% CI] | McNemar p | target types net | scenarios | $/query change | Decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| programs | new | 74.0 | 74.0 | 1 | 1 | +0 | +0.0 [-6.0, +6.0] | 1 | +0 (25 q) | L 5/5, L-programs 5/5 | +0.00013 | **drop**: no clear gain: simpler system wins |
| provenance | safety | 74.0 | 70.0 | 3 | 1 | +2 | +4.0 [-4.0, +12.0] | 0.625 | - | L 3/3, L-provenance 0/3 | +0.00010 | **keep**: safety feature that also gains 2 question(s) |
| lexical | cost | 74.0 | 74.0 | 0 | 0 | +0 | +0.0 [+0.0, +0.0] | 1 | - | L 27/27, L-lexical 4/4 | +0.00000 | **keep**: no accuracy loss (its cost effect is in the $/query column) |
| verifier | core | 74.0 | 74.0 | 0 | 0 | +0 | +0.0 [+0.0, +0.0] | 1 | - | not run | +0.00014 | **keep**: core component, no clear harm |
| analysis | core | 74.0 | 80.0 | 0 | 3 | -3 | -6.0 [-14.0, +0.0] | 0.25 | - | not run | +0.00013 | **drop**: removing it gains 3 questions |
| time | core | 74.0 | 70.0 | 2 | 0 | +2 | +4.0 [+0.0, +10.0] | 0.5 | +2 (13 q) | not run | -0.00004 | **keep**: core component, no clear harm |
| supersession | core | 74.0 | 74.0 | 2 | 2 | +0 | +0.0 [-8.0, +8.0] | 1 | -1 (7 q) | L 6/6, L-supersession 6/6 | +0.00000 | **keep**: core component, no clear harm |
| facts | core | 74.0 | 44.0 | 17 | 2 | +15 | +30.0 [+16.0, +46.0] | 0.000729 | - | not run | +0.00006 | **keep**: core component, no clear harm |
| notes | core | 74.0 | 64.0 | 6 | 1 | +5 | +10.0 [+0.0, +20.0] | 0.125 | - | not run | +0.00016 | **keep**: core component, no clear harm |

All three new components together (L vs L-core): helped 2, hurt 2, net +0, McNemar p = 1.
Answer programs on the baseline reader (B4P vs B4): helped 0, hurt 3, net -3. Ledger's gain over B4P is the part that comes from memory rather than arithmetic.

## Result

Ledger settings for test-split runs (configs/experiments/keep.yaml):

```yaml
ledger:
  use_facts: true
  use_time: true
  use_supersession: true
  use_verifier: true
  verify_lexical: true
  use_query_analysis: false
  use_programs: false
  use_provenance: true
  reader_mode: cn
```

Confirm the kept combination on dev before freezing (L-kept should not be worse than L):

```
uv run python -m memeval.run configs/experiments/dev.yaml --systems L
```
