# Validation sets and choosing questions: what the existing runs say

Recomputed from the committed raw outputs in `runs/` by `scripts/valset_study.py`; no model calls. Accuracy is at the 8k budget (B1 and O unbudgeted).

## 1. How much of the test set still separates good systems

22 system variants were scored on the same 150 test questions. 17 of them reach 59% or more (B6 and up). **56 questions (37%) are answered right by every one of these 17**, and 3 by none of them, so 91 questions carry all the information about how strong systems differ.

| Question type | Right for all | Split | Right for none |
|---|---|---|---|
| abstention | 2 | 7 | 0 |
| knowledge-update | 17 | 5 | 0 |
| multi-session | 3 | 31 | 2 |
| single-session-assistant | 10 | 7 | 0 |
| single-session-preference | 2 | 6 | 1 |
| single-session-user | 14 | 5 | 0 |
| temporal-reasoning | 8 | 30 | 0 |

Ledger and hybrid retrieval (B4), the two best systems with an 8k budget, give different verdicts on only **28 of 150** questions (Ledger right 20, B4 right 8); the paired test reads nothing else.

## 2. Did decisions taken on development questions hold on test?

Each Ledger component was switched off in turn, first on the 50 development questions (gpt-4o-mini judge), later on the 150 test questions (gpt-4o judge). Effect = accuracy without the component minus full Ledger, in points.

| Switched off | Dev (50) | Test (150) | Same sign |
|---|---|---|---|
| L-analysis | +6.0 | +0.0 | no |
| L-facts | -30.0 | -11.3 | yes |
| L-lexical | +0.0 | +0.0 | yes |
| L-notes | -10.0 | -2.0 | yes |
| L-programs | +0.0 | +0.0 | yes |
| L-provenance | -4.0 | +2.0 | no |
| L-supersession | +0.0 | +2.0 | no |
| L-time | -4.0 | -0.7 | yes |
| L-verifier | +0.0 | +2.0 | no |

The signs agree for 5 of 9 components. The correlation is 0.92, but it comes from the one large effect (facts): without it, 0.41. Only effects of about ten points or more were visible on 50 questions; everything smaller was noise there.

The later change kept on development (dates shown with their distance from the question date, `L+dates`), checked on two test sets:

| Questions | n | L+dates right, L wrong | L right, L+dates wrong | Net, points | p |
|---|---|---|---|---|---|
| development pool (dev + dev2) | 150 | 10 | 4 | +4.0 | 0.18 |
| test2 (frozen, run once) | 150 | 4 | 6 | -1.3 | 0.75 |
| first test set | 150 | 6 | 4 | +1.3 | 0.75 |

A gain that looked real on development (p = 0.18) did not reproduce. Small changes need far more questions than a 50- or 100-question development set has (section 5).

## 3. Does the development judge change the conclusion?

The same dev2 answers (100 questions, L and B4) were scored by both judges. They agree on 97% of verdicts, yet the gap between the two systems moves from -9.0 points (gpt-4o-mini) to -3.0 (gpt-4o). A cheaper judge on the validation set is a different measuring instrument, not a noisier copy of the test judge.

## 4. Can a subset chosen from earlier results stand in for the test set?

The 17 strong systems were scored on all 150 questions. Hide some systems; choose k questions using only the visible ones; estimate each hidden system's full accuracy from its score on those k, through a line fitted on the visible systems (subset score to full score). Two ways of hiding: one system at a time (the others include near-copies of it), or a whole family at a time (all Ledger variants, or all the other systems), which is closer to meeting a new kind of system. "Chosen" = the k questions with the largest spread of results among the visible systems; "random" = stratified by question type, averaged over 30 draws. Errors are mean absolute errors in points; "order kept" = share of hidden-system pairs at least 3 points apart whose order the estimates get right.

| Hidden | k | Chosen | Random | Chosen, raw score | Order kept, chosen | Order kept, random |
|---|---|---|---|---|---|---|
| one system | 20 | 3.5 | 3.7 | 22.4 | 94% | 85% |
| one system | 30 | 2.2 | 3.1 | 23.4 | 98% | 90% |
| one system | 50 | 1.6 | 2.5 | 15.9 | 94% | 94% |
| one system | 80 | 1.0 | 1.7 | 12.3 | 96% | 99% |
| one family | 20 | 3.4 | 4.7 | 12.4 | 89% | 75% |
| one family | 30 | 3.4 | 4.4 | 12.5 | 84% | 80% |
| one family | 50 | 1.9 | 3.2 | 14.4 | 94% | 94% |
| one family | 80 | 1.3 | 2.9 | 9.8 | 99% | 96% |

Choosing questions from earlier results does help, under one condition: the subset's score has to be mapped back through systems that were scored on the full set. With that mapping, 50 chosen questions estimate a hidden family's accuracy to 1.9 points against 3.2 for a random stratified 50. Read raw, the same questions are 14 points off, because they are the hard ones. So a chosen subset is a good *validation* instrument (cheap, calibrated against the full set) and a poor *test* (its raw score means little on its own).

Two limits. All these systems share one reader model and one retrieval stack, so "a new family" here is still close kin; and the subset can only reflect failures the earlier systems already showed. Failure modes nobody has hit yet need questions designed for them, which is what the stress tests are.

## 5. How many questions a difference needs

For a paired comparison with the discordance seen between L and B4 (0.19 of questions), the number of questions for 80% power at a two-sided 5% level (McNemar, normal approximation):

| Difference, points | Questions needed |
|---|---|
| 3 | 1,624 |
| 5 | 584 |
| 8 | 227 |
| 10 | 144 |
| 15 | 63 |

LongMemEval-S has 500 questions and 450 of them are already used by the two splits here. A three-point difference cannot be settled on it at all.

## What the new evaluation does with this

- **Build set, then a frozen test, per benchmark.** Build sets (`*_build` configs) are for reading items and checking adapters; nothing is tuned on them. Test configs refuse to run until the tag `hard-frozen` exists.
- **Chosen subsets are calibrated, never read raw.** For the external benchmarks no earlier results exist to choose from, so their subsets are chosen by design (one BEAM conversation per subject category) and checked against the rest of the pool, scored cheaply with retrieval only.
- **New failure modes get designed questions.** Stress tests vary one factor at a time on the same history (paired levels), so a level effect is measured within a history and needs far fewer questions than a between-question comparison.
- **Predictions written before the run** sit in each test config, and the report states which held.
- **The benchmark's own judge** is used for BEAM (as in its released code), and most stress answers are scored by rule, so the judge's influence is reported (`Scored by rule %`).
