# Ledger Sleeps: agent memory that works on itself between conversations

Ledger Sleeps gives a chat agent a memory of past conversations that keeps track of what
is still true. Between conversations the memory sleeps. With no language-model call, it
builds a graph of which value each part of the user's life held when, ends beliefs whose
support ended, audits every belief against the raw conversation, and certifies with a
statistical test when the graph may answer on its own. Every answer cites the exact turns
it rests on.

It is built on Ledger, a provenance-first memory: one SQLite database with each user kept
separate, an append-only log of every turn, dated facts extracted from it, and citations
checked before an answer goes out. Ledger beat the best retrieval baseline by 9 points on
300 held-out LongMemEval questions ([below](#the-foundation-ledger)). The `memeval` harness
in this repo runs every comparison: Ledger against nine baselines and an oracle, Ledger
Sleeps against Ledger and the strongest of those baselines.

Design: [DESIGN.md](DESIGN.md) · Evaluation: [EVAL.md](EVAL.md) · Lab notebook:
[NOTES.md](NOTES.md) · Cost model: [below](#what-it-would-cost-to-run)

## How the project developed

Each step came out of what the one before it measured. [NOTES.md](NOTES.md) has the
day-by-day record, and EVAL.md the protocol and numbers for each step.

1. **Ledger (EVAL.md sections 1 to 10).** I started from provenance: keep every
   turn, extract dated facts, link newer facts to the ones they replace, and check every
   citation before an answer goes out. A keep-or-drop rule on development questions dropped
   query rewriting and answer programs. Frozen, then tested once: 78.7% on 150 LongMemEval-S
   questions against 70.7% for hybrid retrieval.
2. **Checking the lead (section 11).** After correcting for nine comparisons the lead
   was only suggestive (p = 0.071), so I drew 150 more questions and tested once more: +10
   points, +9.0 over all 300 (p = 0.0007). Of three ideas from the failures, the one that
   passed development (date distances) did not hold up on test and stayed off.
3. **Finding where it breaks (section 12).** My own runs showed LongMemEval-S
   no longer separates strong systems: 56 of 150 test questions are answered right by every
   strong variant, and a 3-point difference would need about 1,600 paired questions. So I
   built stress tests on real 115k-token histories and added BEAM and FactConsolidation.
   There Ledger only tied retrieval. Its misses were questions about an earlier date and
   facts about someone else taken as the user's.
4. **Two fixes (section 13).** Date markers computed in code, and a rule that
   another person's fact cannot replace the user's, took dated questions from 33% to 83% on
   fresh stress questions.
5. **Why Ledger Sleeps (section 15).** Those fixes worked, but each was a patch at
   question time for one failure type, and the next round I had planned (section 14) was
   three more of the same. The misses had pointed at one thing since the first test: the
   evidence was in the context, and the reader picked the wrong version, followed a chain
   wrongly or miscounted. So I changed where the work happens: the memory should settle
   what is true, and since when, between conversations, before a question arrives. With
   the API budget nearly spent, it had to do that without a language model, and it should
   answer on its own only where it can show it is reliable.
6. **Building it (section 15.1).** My first version leaned on learning: the
   sleep trained a per-user retrieval adapter on its own exam. The build sets showed that
   retrieval was not where answers were lost, so the sleep was turned toward
   answering: the belief graph, then belief maintenance, the dreaming audit, the
   certificate and speculative answering. On the way, generic keys chained dozens of facts
   into one slot, vetoed links cost BEAM evidence, and linked "updates" made a count read
   as one; each was fixed on build and development data. Then frozen and run once.
7. **LS-recall (section 16).** The held-out context runs and the last
   development misses showed what Ledger Sleeps still lacked: it ranked evidence worse than
   retrieval, a chain split across two slots went to a full read, the reader could still
   name a fact the sleep had ended, and some two-hop chains went wrong. LS-recall addresses
   those. It gains on every stress set and ranks above retrieval, but loses one
   FactConsolidation question, so by its own rule it is the plan going ahead rather than
   the system this repository reports.

## Results

Ledger Sleeps was frozen (tag `sleep-frozen`), then run once on two held-out tests, end to
end, with the same local 7B reader (qwen2.5:7b) for every system (EVAL.md section 15). The
API budget had gone to Ledger's evaluation, so the reader is local; the only cost was $0.87
for gpt-4o-mini to extract the fresh2 stores.

| Held-out test (questions) | Ledger Sleeps | Ledger | Hybrid retrieval |
|---|---|---|---|
| Stress fresh2: 24 histories no run had used (84) | **90.5%** | 72.6% | 69.0% |
| of which chains of updates (24) | **83.3%** | 45.8% | 50.0% |
| of which counting across sessions (12) | **100%** | 50.0% | 50.0% |
| FactConsolidation, 32k, single-hop (100)\* | **71.7%** | 42.0% | 60.0% |
| of which facts that changed (63) | **60.3%** | 17.5% | 44.4% |

Stress questions add a few written sessions (a fact that changes up to seven times, a
look-alike fact about someone else, a pasted claim, occasions to count, a two-hop chain) to
real 115k-token LongMemEval histories, so the right answer and the typical wrong ones are
known and scored by rule (EVAL.md section 12; the six or seven answers per system that the
rule cannot decide go to the 7B judge, which credited the baselines slightly more often
than Ledger Sleeps). fresh2's 84 questions (`data/stress/fresh2.json`) were
committed before work on Ledger Sleeps began, as the git history shows.

\*One 32k history whose questions section 12 had used, never used to develop Ledger
Sleeps: a boundary check rather than a fresh test, and its intervals say nothing about other
histories. The local reader stopped on a repeating output for one question, so Ledger
Sleeps' score (and LS-recall's below) is over 99 (71.0% with that question counted wrong).

Ledger Sleeps is ahead of Ledger by 17.9 points on fresh2 [+8.3, +27.4] (by history, +14.6
[+2.8, +27.8]) and 30.3 on FactConsolidation [+20.2, +40.4], and ahead of hybrid retrieval
by 21.4 [+11.9, +31.0] and 12.1 [+2.0, +22.2]. Every prediction written before these two
runs held. The graph answered about half the questions alone, and the reader read about
half as many tokens (430k against 810k for Ledger on fresh2). Ledger here is Ledger as the
`mem` CLI runs it, with the two fixes described [below](#the-foundation-ledger); hybrid
retrieval (BM25 and e5 embeddings over question-answer rounds, fused) is the strongest
baseline from Ledger's own evaluation.

### How it works

Facts are extracted at ingestion by gpt-4o-mini, as in Ledger. The sleep itself makes no
model call: it runs between conversations on a CPU (median 40 seconds for a 115k-token
LongMemEval history, two and a half minutes at most) and changes nothing the user said:

1. **A temporal belief graph.** Every stored fact becomes a fill-in-the-blank slot ("The
   user's Spanish tutor is ___") with a dated timeline of values, ordered down to the
   sentence. The raw turns are re-read for values the extractor missed, and a value the
   turn says of someone else is marked as not the user's.
2. **Belief maintenance.** A belief ends when what it rests on ends, without being
   contradicted: "Daniel is the property manager for my flat" stops when the user moves
   out of the flat (truth maintenance, with event-calculus style endings).
3. **A dreaming audit.** Each current belief is checked against the raw conversation: its
   cited turns must name its value, and no later sentence may name the attribute with a
   different value. From the date it is disputed, a contested belief no longer answers
   alone.
4. **A certificate.** Learn-then-Test on the build sets fixes when the graph may answer
   alone: 38 build answers, none wrong, error under 10% with 95% confidence.

At question time there are three paths. A certified belief answers alone, with its
citation, and so does a count of occasions across sessions, computed in code. A belief the
graph cannot certify becomes a draft that the reader accepts or rejects on a few hundred
tokens. Everything else goes to a full read, with the graph's timelines in the context.

Each piece has a precedent (truth maintenance, the event calculus, Learn-then-Test); what is
new is putting them together into a sleep pass with no model call whose answers carry a
certificate (DESIGN.md section 4, with sources at its end).

### Where the gain comes from, and where it is not better

All of the gain is on the questions the graph answers itself. On fresh2 it answered 40
alone, all right, where Ledger got 25 of the same 40; on the other 44, which go to the
reader, Ledger Sleeps and Ledger both get 36. On FactConsolidation the graph's 45 answers
are 42 right (Ledger 16, hybrid retrieval 25), and on the 54 read questions hybrid
retrieval does better than Ledger Sleeps (34 against 29). So the graph wins where a reader
must pick the right version among many, and adds nothing where it hands over to the
reader. Its limits:

- **A stronger reader was not tried.** Every Ledger Sleeps run used the 7B reader, because
  the API budget had gone to Ledger's evaluation. With gpt-4o-mini, Ledger itself scored
  89.3% on section 13's fresh stress questions (a different set of the same kind), about
  where Ledger Sleeps is with the 7B reader. On the 50 development stress questions,
  gpt-4o-mini scored 62% as Ledger and 64% given exactly the evidence sessions, against 92%
  for Ledger Sleeps with the 7B reader, which suggests the graph would still add something
  with a stronger reader. But that Ledger lacked section 13's date markers and these are
  development questions, so it is a hint, not a result.
- **Rules developed on one generator.** The graph is built by hand-written English rules
  (cloze keys, change cues, endings), developed on the stress build and development sets.
  fresh2 has new histories but comes from the same generator and question families.
  FactConsolidation, written by others, is the check that the rules carry over.
- **The certificate's scope.** "Error under 10% with 95% confidence" holds for questions
  drawn like the build sets. Held out, the graph's own answers were right 40 of 40 on
  fresh2 and 42 of 45 on FactConsolidation.
- **Ranking.** On LongMemEval (held out, context only) it finds as much evidence as Ledger
  (97.7% of evidence turns against 97.6%) but ranks it worse than hybrid retrieval (MRR
  0.66 against 0.74); LS-recall, below, fixes this.
- **The adapter and the cost.** The per-user retrieval adapter the sleep also trains did
  not measurably help. And the memory costs more to build than plain retrieval: extraction
  at ingestion (gpt-4o-mini, as for Ledger), then the sleep pass on the CPU.

## What comes next: LS-recall

LS-recall is the next version, built after the freeze to go after the ranking weakness and
the remaining misses (EVAL.md section 16). It adds four parts to Ledger Sleeps, each behind
a switch that is off in the frozen system, and was itself frozen (tag `recall-frozen`)
before its runs:

- **Drafts built at question time.** The question names its attribute, so every slot that
  holds it and the later sentences that change it go on one dated line: a chain the sleep
  split into two slots is rebuilt, and a belief that ended is drafted as "none now".
- **The stepping-stone rule.** A chain answers alone only if its first step names its
  attribute, because errors compound along a chain.
- **Belief-routed ranking.** Three witnesses rank the same rounds (the raw text, Ledger's
  order, the rounds the question's beliefs cite), and the strength of the belief match
  decides which leads. The context is still packed from Ledger's order, so the evidence in
  context cannot change.
- **Shadow reads.** A fixed tenth of the graph's own answers is read in full too, with a
  bound on disagreement that stays valid however often it is checked.

First results, run once:

| Test (questions) | Ledger Sleeps | LS-recall | Hybrid retrieval |
|---|---|---|---|
| Stress fresh2 (84) | 90.5% | **94.0%** | 69.0% |
| FactConsolidation (100)\* | **71.7%** | 70.7% | 60.0% |
| LongMemEval test, ranking (MRR, 141) | 0.664 | **0.771** | 0.737 |
| LongMemEval test2, ranking (MRR, 141) | 0.657 | **0.745** | 0.708 |

On the stress questions it gains three questions on fresh2 and one on development (94.0%
against 92.0%) and loses none. Belief-routed ranking removes the ranking weakness: over the
282 LongMemEval questions it ranks above hybrid retrieval by +0.036 MRR [+0.010, +0.063]
(BEAM development 0.598 against 0.565), with exactly Ledger Sleeps' evidence in context.
Those LongMemEval sets had been looked at after the freeze, so this is a second look, not a
fresh test. On FactConsolidation it loses one question, the one speculative answering also
loses: the reader accepted an old value the graph had flagged as possibly replaced. The
rule written before its runs needed it level with Ledger Sleeps on all three end-to-end
sets, so it fails by that one question, and Ledger Sleeps stays the system this repository
reports. Shadow reads also showed that a 7B reader is a poor check on the graph: it
disagreed 8 times in 18, and the graph was right all 8 times.

**The plan from here:**

1. Send any draft that a later round doubts to the full read: that doubt was overruled in
   the one FactConsolidation loss.
2. Judge shadow reads by rule or with a stronger reader before they may move a threshold.
3. Test LS-recall once more on questions no run has used, end to end, with gpt-4o-mini as
   the reader as well as the 7B one, and with LongMemEval and BEAM judged by a strong model
   when credits allow. It becomes the default if it is level with Ledger Sleeps there and
   ranks at least as well as hybrid retrieval.
4. Then build what is designed but not built: a personal vocabulary for ranking, and timed
   or distinct counts as drafts.

### System One models in the pipeline

Several steps in Ledger and Ledger Sleeps are typed decisions, not writing: is this sentence
a change to a stored fact, is it about the user or someone else, are two keys the same
attribute, does a later sentence contradict a belief, does this draft hold on that date,
does this question need memory at all. Today hand-written English rules make them, or the
7B reader answers a yes-or-no prompt. System One decision models are built for exactly this:
given a state and typed questions, they return calibrated probabilities over a fixed set of
answers in one forward pass, with no text to parse. [Laya](https://aiweekly.co/alerts/convai-ships-laya-a-421m-modernbert-decision-model-apache-20)
(Convai Innovations; open weights, 33 to 40 ms a decision on a T4 GPU, a multilingual
checkpoint for 100+ languages) and [Jev](https://infoq.com/news/2026/10/typesafe-ai-jev-released)
(TypeSafe AI; hosted) are two. Where they would go, most valuable first:

1. **Checking drafts.** The one FactConsolidation loss and the shadow reads (the 7B reader
   disagreed with the graph 8 times in 18, and the graph was right all 8) both say the
   reader is the weak judge. A calibrated probability that the cited turns support the draft
   on the asked date, thresholded with the same Learn-then-Test procedure as the graph,
   would accept a draft only where the error bound holds and send the rest to a full read.
2. **Change cues and whose fact it is.** One typed decision per sentence (new fact, update,
   correction, withdrawal, someone else's, hypothetical) in place of the hand-written rules,
   which were developed on one generator. A multilingual checkpoint would also cover
   Hindi, Tamil or code-mixed Hinglish conversations, where English rules simply miss.
3. **Joining split chains.** "Is 'the book club is reading' the same attribute as 'book club
   pick'?" decides whether a chain is split across two slots, which today rests on one
   embedding-similarity threshold.
4. **What a belief rests on.** Belief maintenance needs "does the property manager depend
   on the flat?"; a typed decision can propose such dependencies for the audit to check.
5. **Triage for cost.** Whether a session holds anything lasting decides whether it is
   extracted at all, the largest cost line, and whether a question needs memory decides
   whether retrieval runs. Each is a decision in tens of milliseconds instead of a model
   call.

Why not in this version: Laya is a fast base to fine-tune rather than a zero-shot judge
(its card reports 0.362 zero-shot against 0.766 fine-tuned on a typed-decision benchmark),
so each decision needs a few hundred labels; running it next to the Ollama reader on one
laptop would have slowed every evaluation run I could afford; and Jev is hosted behind a
waitlist. The labels already exist: the stress build sets know, by construction, which
written sentences change a fact and whose fact each one is, and the certificate code
already turns scores into thresholds with an error bound. The first experiment is to
fine-tune Laya on those labels for change cues and owners, compare it with the rules on
development data, and keep it only if it holds on fresh questions. Counts stay in code:
TypeSafe [lists counting](https://www.sanity.io/glossary/jev-typesafe-ai-model) as a
weakness of Jev.

### Further directions

- **Nightmares.** The dreaming audit replays the conversation as it was; a nightmare pass
  replays it as it might have been: two updates swapped, a fact handed to a look-alike
  person, a change cue reworded. A belief that flips under a small perturbation loses its
  certificate. This is metamorphic testing applied to one user's memory, and it needs no
  labels. First test: does a belief's fragility predict the graph's held-out errors (3 of
  45 on FactConsolidation)?
- **Beliefs with half-lives.** Some facts expire without being contradicted: the book a
  club is reading lasts weeks, a job lasts years. Survival curves per kind of attribute,
  fitted to the timelines the graph already holds, would let a belief say "probably still
  true, last said nine months ago", and let the assistant ask to reconfirm instead of
  answering stale. Pooled across users, only counts need to leave a device.
- **What did the assistant believe, and when.** Each value already carries two dates: when
  it was true and when it was said. A third, when the memory believed it, makes the memory
  bitemporal: "why did you tell me X last month?" gets an answer, and a correction can
  trigger a retroactive notice ("on 3 July I named Daniel as your property manager; that
  had ended on 22 June").
- **Belief pull requests.** Every sleep produces a diff: new, changed, ended and contested
  beliefs, each with its citation. Shown to the user as a change list to accept or reject,
  it makes the memory inspectable and correctable, and every decision becomes a label for
  the System One models and the certificate.
- **Sleep as an economic decision.** When to sleep, how much of the graph to re-check, and
  where to spend shadow reads should follow expected demand and the cost model above:
  minimise CPU plus reader tokens plus the expected cost of wrong answers, user by user.
- **Provenance as a trust boundary.** Beliefs carry who said them: the user, the
  assistant, a pasted page, a tool. A pasted page cannot overwrite the user's own
  statement, and the audit flags a belief whose only support is low-trust text, so the
  memory resists injected claims by construction (the stress tests' pasted-claim family
  is the start).
- **Forgetting with a receipt.** `mem forget` deletes everything derived from a user's
  turns. A stronger promise for a single turn: rerun the sleep without it and check that no
  remaining belief, count or timeline still depends on it, a replay diff that serves as a
  machine-checkable receipt for the erasure.
- **The sleep on the phone.** The sleep needs no language model and the graph is a few
  megabytes, so it can run on the user's device overnight. With a small on-device extractor,
  or a System One model for the typed parts, the memory never leaves the device and the
  server pays only for the questions that need a full read.

## The foundation: Ledger

Ledger Sleeps runs on Ledger's stores and read path. This is how Ledger itself did (EVAL.md
sections 1 to 13), with gpt-4o-mini as the reader.

LongMemEval-S, 150 held-out test questions. Every system uses the same reader
(gpt-4o-mini) and the same 8k-token context, except where noted.

| System | Accuracy [95% CI] | Cites labelled evidence\* |
|---|---|---|
| **Ledger** | **78.7% [72.0–84.7]** | **98.9%** |
| Hybrid retrieval (BM25 + e5, fused), best baseline | 70.7% [63.3–78.0] | 73.9% |
| Extract-and-overwrite memory (Mem0-style) | 59.3% | – |
| Whole history in context (~106k tokens) | 56.0% | – |
| Oracle: only the sessions that hold the answer | 80.0% | – |
| Ledger, gpt-4o reader | 86.0% [80.0–91.3] | – |
| Hybrid retrieval, gpt-4o reader | 79.3% [72.7–85.3] | – |

\*Share of correct answers whose citations include a turn the benchmark labels as evidence
(EVAL.md section 7).

Ledger is 8.0 points ahead of hybrid retrieval on this test (p = 0.036, or 0.071 after
correcting for nine comparisons), which on 150 questions is suggestive rather than settled.
So I drew 150 more questions the system had never seen and ran it once more: 76.0% against
66.0%, a 10-point lead (p = 0.014). Over all 300 held-out questions the gap is 9.0 points
[+4.0, +14.0], p = 0.0007. Dense retrieval alone (69.3%) is about as close as hybrid; every
other baseline is behind by a margin that survives the correction.

**Beyond LongMemEval-S** (EVAL.md section 12). LongMemEval-S is close to saturated for
strong systems, so I added three harder tests, each frozen before it was run once:

| Test (questions) | Ledger | Hybrid retrieval | Other reference points |
|---|---|---|---|
| Stress tests on real 115k-token histories (168) | 85.7% | 85.7% | extract-and-overwrite 51.2%, oracle 86.3% |
| BEAM, 8 conversations, 10 abilities (160) | 46.7 | 50.1 | rubric score, BEAM's own judge |
| FactConsolidation, 32k (200) | 26.0% | 28.5% | not what Ledger was built for: 2,310 contradicting synthetic facts |

Ledger's lead does not carry over as a lead: it ties retrieval on the stress tests and is
3.4 points behind on BEAM and 2.5 on FactConsolidation, all within noise. It does beat
extract-and-overwrite memory by 34.5 points, and it wins clearly on counting across
sessions (83% against 58%). Where it loses is attribution (a look-alike fact about someone
else, a message pasted for someone else) and, on BEAM, details buried in long code and
drafts that never reach the 8k context. These failures, facts that change many times above
all, are what Ledger Sleeps was built for.

**Two fixes from those failures** (EVAL.md section 13). Over half of Ledger's stress-test
misses were questions about an earlier date ("who was my tutor on 11 May?"), so a date named
in the question now marks each changing fact as in force, already replaced or not yet stated
on that day, computed in code from the stored history. And a fact about another person can no
longer replace the user's own. Developed on build sets only, then tested once on questions
nothing had touched:

| Fresh test (questions) | Before | After |
|---|---|---|
| Stress tests, 24 new histories (84) | 83.3% | **89.3%** |
| of which value on an earlier date (12) | 33.3% | **83.3%** |
| BEAM, 2 new conversations (40) | 34.3 | 34.0 |
| LongMemEval-S dev2 (100) | 68.0% | 67.0% |

Both are on by default now (`configs/ledger.yaml`), and Ledger Sleeps' comparisons use
Ledger with them. The version evaluated in EVAL.md sections 4 to 12 is
`configs/experiments/keep.yaml`, and the branch `longmemeval-final` keeps the code as it
was before the fixes.

## What worked and what didn't

Ledger Sleeps and LS-recall (EVAL.md sections 15 and 16):

| Tried | Result |
|---|---|
| The graph's read path: certified answers, timelines, belief maintenance, the audit, counting sessions in code | Carries Ledger Sleeps' gains: stress counting questions 100% (Ledger 50%), chains of updates 83.3% (45.8%) |
| A certificate (Learn-then-Test) instead of a hand-set threshold | 38 build answers, none wrong; held out, the graph's own answers were right 40 of 40 on fresh2 and 42 of 45 on FactConsolidation |
| Belief maintenance and the dreaming audit | Closed 9 of 10 ended beliefs on development and blocked three stale answers the graph gave there, at the cost of one look-alike answer |
| A per-user retrieval adapter trained on the graph's own exam | No measurable gain on held-out evidence or ranking; the exam was easier than real questions |
| Speculative answering (the reader accepts or rejects a graph draft on a short prompt) | Level with Ledger Sleeps on fresh2, one question down on FactConsolidation: the reader accepted a stale draft |
| LS-recall: drafts built at question time and the stepping-stone rule | Four more stress questions right, none lost; two-hop answers alone go from 12 (2 wrong) to 10 (none wrong) |
| LS-recall: belief-routed ranking | Ranks above hybrid retrieval on LongMemEval (MRR 0.771 and 0.745 against 0.737 and 0.708), same evidence in context |
| LS-recall: shadow reads judged by the 7B reader | A poor alarm: every disagreement was the reader's mistake |
| Packing the context by question shape | No gain on BEAM development; dropped |

Ledger (EVAL.md sections 4 to 13):

| Tried | Result |
|---|---|
| Extracting typed, dated facts from each session and retrieving them next to the raw turns | Carries the whole gain: without it Ledger drops to 67.3%, level with plain retrieval |
| Hybrid keyword + embedding retrieval over whole question-answer rounds | Finds the evidence 99.8% of the time; reading it is now the weak step |
| Chain-of-Note reading (notes on each excerpt before answering) | Small gain (+2), but the reader refuses less often when it should |
| Provenance (pasted text is never treated as the user's own words) | No accuracy gain on LongMemEval (2 points higher without it, not significant); it is the only thing that stops the injection scenarios (3/3 vs 0/3) |
| Supersession links and a citation verifier | No accuracy gain (each 2 points higher switched off, not significant); they buy fact history and checked citations |
| Query rewriting, and answer programs (the model states arithmetic, code computes it) | Rewriting cost 3 dev questions and programs gained none, so both were dropped before the test |
| Later: keep claims the verifier rejects, flagged, instead of dropping them | No effect on 150 dev questions; the verifier never dropped a claim there |
| Later: more raw text for questions about what the assistant said | +1 question on dev, dropped |
| Later: show each date's distance from the question date, computed in code | +6 on dev, but no gain on test (2 questions down on the fresh test2, 2 up on the main test): it helps counting and date questions, but the reader stops refusing questions it can't answer |
| Keyword search for Hindi and other Indic scripts | Was broken (words split at vowel signs, Indic query words dropped); fixed |

What I would try next, beyond LS-recall's plan above: check that a question's premise
exists in memory before answering, and extract each fact's subject as its own field,
checked against the turn. Counting in code, the other idea from the LongMemEval failures,
is now done by the sleep's graph. Details in [EVAL.md](EVAL.md), sections 5, 8, 11 and 16.

## Quickstart

Needs [uv](https://docs.astral.sh/uv/) and Python 3.10+.

```bash
git clone -b recall https://github.com/doraemonashish/ledger-memory && cd ledger-memory
cp .env.example .env            # add OPENAI_API_KEY (or: uv run python scripts/set_key.py, input hidden)
make setup                      # pinned deps + local e5 embeddings, downloads and hash-checks LongMemEval
make test                       # offline tests (stub model and a fake OpenAI server)
make demo                       # cross-session demo with restarts, then a sleep (gpt-4o-mini)
```

Without an API key everything also runs locally with [Ollama](https://ollama.com):

```bash
ollama pull qwen2.5:7b-instruct
make demo PROFILE=ollama
```

Ollama's default context window is small and it cuts long prompts without warning. For
anything beyond the demo, raise it before starting Ollama (Windows: `setx
OLLAMA_CONTEXT_LENGTH 16384` and restart the app; macOS/Linux: `OLLAMA_CONTEXT_LENGTH=16384
ollama serve`). Local mode is for trying things out; the reported results use the API models.

Before spending anything, these run locally (Ollama) and again with the key:

```bash
uv run python scripts/preflight.py --profile ollama     # key, schemas, live calls, context window
uv run python scripts/scenario_check.py --profile ollama --variants all   # 13 behaviour scenarios
uv run python -m memeval.run configs/experiments/local_dev.yaml           # 7 real questions, every system
uv run python scripts/estimate_cost.py                  # projected $ and hours for the paid plan
```

## Checking it in a few minutes, without an API key

```bash
make setup                        # pinned deps + hash-checked LongMemEval download
make test                         # offline tests: persistence, provenance, supersession, dates
make demo PROFILE=stub            # the same demo with a deterministic stub model
LEDGER_OFFLINE=1 make results     # rebuilds every table in results/ from the raw outputs in runs/
```

The last command reproduces the committed tables exactly: from a clean checkout, `git
status` shows nothing changed afterwards. The stub model only exercises the mechanics; for
real answers use `make demo`.

Ledger Sleeps needs real stores, which are not committed: a stress store is a copy of a
LongMemEval history's store with the written sessions extracted on top by gpt-4o-mini (the
ingest lines under "Runtime and cost"), and the end-to-end runs need Ollama with
qwen2.5:7b. Without either, `demo/sleep_walkthrough.txt` is the output of `make
sleep-demo` on four stress histories, and every answer, judgement and sleep report of every
run is in `runs/` (one JSON line per question and system). `scripts/show_answer.py` prints
any of them, with the path each Ledger Sleeps answer took:

```bash
uv run python scripts/show_answer.py sleep_fresh_stress__e5 large-ch04-chain-k2-asof
```

## Using the memory

Each `mem` command is a new process, so whatever it remembers came from disk. With
`--sleep`, `ask` and `chat` run Ledger Sleeps exactly as evaluated: the store sleeps first
if anything new arrived, then the graph's certified answers, timelines and vetoes are used.
Without it, they run Ledger. The CLI reads `configs/ledger.yaml` (Ledger's evaluated
configuration plus the two fixes of EVAL.md section 13); point `LEDGER_CONFIG` at
`configs/ls_recall.yaml` to try LS-recall, or at `configs/experiments/keep.yaml` to run
exactly the Ledger evaluated in sections 4 to 12.

```bash
uv run mem ingest demo/asha_s1.json demo/asha_s2.json --user asha   # past sessions (JSON)

# Ledger Sleeps (EVAL.md section 15; the sleep makes no model call)
uv run mem sleep --user asha                 # graph, maintenance, audit, exam; prints the report
uv run mem graph --user asha                 # each attribute's versions and how they changed
uv run mem exam --user asha                  # the self-exam and the tests that still fail
uv run mem ask "Where do I live now?" --user asha --sleep   # answer with Ledger Sleeps
uv run mem chat --user asha --sleep          # chat; sleeps again after the session is saved
LEDGER_CONFIG=configs/ls_recall.yaml uv run mem ask "Where do I live now?" --user asha --sleep
uv run python scripts/demo_sleep.py          # walkthrough: four stress questions, what one sleep
                                             # builds and how each is answered (--reader: Ollama;
                                             # needs the stress stores, see its message)

# Ledger, and tools for any answer
uv run mem chat --user asha                  # chat; the session is saved on /exit
uv run mem ask "Where do I live now?" --user asha --budget 8000
uv run mem trace last --user asha --html out/trace.html   # claims -> cited turns -> verdicts
uv run mem facts --user asha --all           # extracted facts, current and superseded
uv run mem history s1:f0 --user asha         # every version of one fact
uv run mem stats --user asha
uv run mem forget --user asha                # erase everything stored for a user (sleeps too)
```

A session file is `{"date": "2026-10-03T19:10", "turns": [{"role": "user", "content": "..."}, ...]}`
(or a list of them). Memory lives in `~/.ledger/ledger.db` (override with `LEDGER_HOME` or
`--db`). The trace also lists any names the answer mentions that none of its claims back.

From Python, reading the same memory with the same settings as the CLI:

```python
from pathlib import Path

from ledger.cli import cli_config          # the default settings (configs/ledger.yaml)
from ledger.config import load_profile
from ledger.llm import LLMClient
from ledger.memory import Ledger
from ledger.store import Store

home = Path.home() / ".ledger"
llm = LLMClient(load_profile("openai"), home / "llm_cache.db")
led = Ledger(Store(home / "ledger.db"), llm, cli_config())
ans = led.answer("asha", "Which shoes did you recommend?", "2026-11-07T10:00", budget=8000)
print(ans.text, [(c.text, c.cites, c.verdict) for c in ans.claims])
```

## Running the evaluation

Steps 1 to 11 are Ledger's evaluation, in the order it was run. Step 12 is Ledger Sleeps
and LS-recall, which need no API call apart from building the fresh2 stores.

| Step | Command | What it does |
|---|---|---|
| 1 | `make subset` | Builds `data/subset_ids.json`: 50 dev + 150 test questions, stratified, seed 2026 |
| 2 | `make eval-dev-smoke` | 20 dev questions, every system, cheap judge. The first paid run |
| 3 | `make eval-dev` | All 50 dev questions, for tuning |
| 4 | `make freeze` | Tags `v-frozen`; the harness refuses the test split before this tag exists (published as branch `frozen`, because the remote rejects tag pushes) |
| 5 | `make eval` | **The one command**: main test run, ablations, budget sweep, citation audits, judge checks, then every table |
| 6 | `make results` | Rebuilds every table and plot from `runs/` with the network off (`LEDGER_OFFLINE=1`) |
| 7 | `make subset-fresh`, `make ingest-fresh`, `make changes`, `make test2` | The second split from the 300 unused questions (dev2 100, test2 150), the later changes and the one test2 run (EVAL.md section 11). test2 is refused before the local tag `test2-frozen` (published as branch `frozen-test2`) |
| 8 | `make valset` | What the existing runs say about validation sets and choosing questions (`results/valset/`, no model calls) |
| 9 | `make hard-setup`, `make hard-cost`, `make hard-build`, `make hard-freeze`, `make hard-test` | The evaluations beyond LongMemEval-S (EVAL.md section 12): download and convert FactConsolidation and BEAM, check the stress tests, show the cost, run the build sets, freeze, run each test once. `make hard-more` runs the rest when more credits are available |
| 10 | `make general-dev`, `git tag general-frozen`, `make general-test` | The two fixes of EVAL.md section 13: development on build sets and LongMemEval-S dev2, then the fresh test once |
| 11 | `make next-dev`, `git tag next-frozen`, `make next-test` | Read-time changes for BEAM (EVAL.md section 14): written down but not run; its two untouched sets went to step 12 instead |
| 12 | `make sleep-calibrate`, `make sleep-build`, `make sleep-dev`, `make sleep-dev-e2e`, `make sleep-freeze`, `make sleep-heldout`, `make sleep-fresh` | Ledger Sleeps and LS-recall (EVAL.md sections 15 and 16): thresholds and the certificate from the build sets, development runs, the freezes (tags `sleep-frozen` and `recall-frozen`, published as branches `frozen-sleep` and `frozen-recall`), then the held-out context runs and the end-to-end runs with the local reader (Ollama). The fresh2 stores are built once beforehand with `stress_fresh2.yaml --ingest-only` ($0.87). `make sleep-demo` shows four stress questions answered |
| 13 | `make cost` | The cost model: tokens, calls, CPU time and money per question, per session and per sleep, from the stored runs (also run by `make results`) |

Each run writes raw outputs to `runs/<name>/` (`answers.jsonl`, `judge.jsonl`,
`ingest.jsonl`, `usage.jsonl`, `run.json`) and tables to `results/<name>/README.md`, plus
LongMemEval-format hypothesis files in `results/<name>/hyp/` for the official scorer. Runs
resume where they stopped. Every model call is cached in `cache/llm_cache.db`, so a rerun
with the same cache costs nothing and works offline.

Model choices live in `configs/models.yaml` (profiles `openai`, `openai_4o_reader`, `ollama`,
`ollama_small`, `sarvam_reader`, `stub`) and experiments in `configs/experiments/`. A
spending guard stops paid calls at `spend_cap_usd` ($49 in `configs/models.yaml`; set
`LEDGER_SPEND_CAP` in `.env` to use another cap without editing the file). A run stopped by
the guard keeps its finished answers and resumes when run again. `make check-judge` checks
the judge prompts against the official LongMemEval and BEAM code.

## Runtime and cost

### What it would cost to run

In a product the cost per user decides as much as accuracy does, so I costed Ledger Sleeps
from the stored runs. `make cost` (scripts/cost_model.py) recomputes every number here with
no model call and writes [results/cost_model.md](results/cost_model.md). Token counts come
from the held-out end-to-end runs; those used the local 7B reader, and the prompts would be
the same for gpt-4o-mini, so the counts carry over. Prices are gpt-4o-mini's ($0.15 in,
$0.60 out per million tokens) unless stated.

**Reading, per question** (stress fresh2, 84 questions):

| System | Tokens in | Model calls | Answered with no model call | Per 1,000 questions, gpt-4o-mini | With gpt-4o as the reader |
|---|---|---|---|---|---|
| Hybrid retrieval | 8,773 | 1.00 | 0% | $1.43 | $23.79 |
| Ledger | 9,642 | 2.36 | 0% | $1.58 | $26.29 |
| **Ledger Sleeps** | **5,120** | **1.25** | **48%** | **$0.83** | **$13.80** |
| LS-recall | 3,547 | 1.23 | 48% | $0.57 | $9.57 |

On FactConsolidation the same rows cost $1.56, $1.92, $1.01 and $1.04 per 1,000.

**Writing and sleeping.** Extraction at ingest costs $0.0013 per LongMemEval session
(3,809 tokens in and 1,169 out, over the 7,093 sessions of the main test), about $0.06 for
a 47-session history; output is 55% of it. Ledger pays this too; hybrid retrieval does not.
The sleep makes no model call: a median 40 seconds of CPU per 115k-token history (148 s at
most, over 300 held-out histories), about $0.001 if it occupies a 2-vCPU on-demand cloud
machine ($0.0892 an hour for a c7i.large). A store takes a median 10 MB per 115k-token
history, about 16 times the raw text in the one I broke down: full-text indexes are 41% of
it and embeddings 31%.

**When the sleep pays for itself.** The reader tokens it saves cover one sleep after 1.1
to 1.8 memory questions with gpt-4o-mini as the reader, and after a tenth of a question
with gpt-4o. A month per user, under assumed usage:

| User (sessions, memory questions, sleeps a month) | Hybrid retrieval | Ledger | Ledger Sleeps |
|---|---|---|---|
| light (8, 10, 8) | $0.014 | $0.026 | $0.026 |
| regular (30, 60, 30) | $0.086 | $0.13 | $0.12 |
| heavy (60, 300, 30) | $0.43 | $0.55 | $0.35 |

So for a light user Ledger Sleeps costs what Ledger costs and about twice plain retrieval,
because extraction is paid on every session whether or not memory is ever asked about; for
a heavy user it is the cheapest of the three as well as the most accurate.

**What drives the cost, and what I would change first:**

- **Writes are paid up front, reads on demand.** The ratio of memory questions to
  sessions decides which system is cheapest, so it is the first number to measure in a
  real product. Output tokens are 55% of extraction, so a tighter fact schema, extracting
  only what changed, and skipping sessions with nothing lasting (a cheap typed decision,
  see [System One models](#system-one-models-in-the-pipeline)) cut the largest line.
  Extraction can also wait for the nightly sleep, since the raw turns stay searchable
  until then, which makes it eligible for OpenAI's Batch API at half price. And OpenAI
  bills a repeated prompt prefix at half the input price, so the extraction prompt's fixed
  instructions belong at its start (the model above prices every token at the full rate).
- **Sleep by demand, not by session.** A sleep pays for itself only if a question
  follows, so sleep a user when new sessions have arrived and a question is likely
  (nightly, or on the first question), not after every session. The sleep also rebuilds
  the whole graph each time, so its cost grows with the history; re-checking only the slots
  that new sessions touched is the scaling fix. The graph itself (build, raw re-read and
  audit) took 11 to 12 seconds per stress history on the laptop in the walkthrough demo,
  against the 40-second median of the full sleep, which also runs the self-exam and trains
  the retrieval adapter. The adapter did not measurably help, so it is the first thing to
  cut, once both are timed on one machine.
- **Answers without a model call save time as well as money.** About half the questions
  never reach the reader: milliseconds instead of seconds, and fewer tokens against the
  account's tokens-per-minute limit, which is what set wall-clock time in this project.
- **Drafts are not free.** A rejected draft pays for the check and then the full read: on
  FactConsolidation LS-recall read more tokens per question than Ledger Sleeps (6,520
  against 6,334) because 7 of its 12 drafts were rejected. A draft is worth sending only
  when it is likely to be accepted.
- **The reader multiplies everything.** With gpt-4o instead of gpt-4o-mini, reading costs
  17 times more and every answer the graph gives alone is worth 17 times more. With a
  local 7B reader tokens are free but GPU time is not (a full read took one to four
  minutes on the laptop), and the graph saves those minutes instead.
- **Monitoring has a price.** Shadow reads (LS-recall reads a tenth of the graph's own
  answers in full) add about a tenth of a full read for every graph answer: a known,
  budgetable cost for knowing the error rate.
- **Storage is the cost that never stops.** Per-question costs end when a user goes quiet;
  storage grows with every session. One full-text index instead of four and 8-bit
  embeddings would roughly halve the 10 MB, and cold histories can be compressed.
- **Changing models re-bills the past.** The raw turns are kept, so a better extractor can
  be applied later, but that means paying ingest again (about $0.06 per 47-session
  history). Config hashes make it explicit which stores need it, so it can be done lazily,
  user by user.
- **A wrong answer has a cost too.** The certificate trades coverage for error. Its
  thresholds were set for an error bound of 10%; in a product they should come from what a
  confident wrong memory costs against the price of one more full read.

### What this project cost

Sections 1 to 11 of EVAL.md cost **$41.17** by the usage log (the log runs about 5% above
what OpenAI bills):

| Item | Cost |
|---|---|
| Dev runs | $4.33 |
| Main test (incl. the one-off ingest of 7,093 sessions, $9.03) | $12.59 |
| Citation audits and judge checks | $1.22 |
| Ablations | $1.24 |
| Budget sweep | $1.95 |
| gpt-4o reader | $7.03 |
| Second split: ingest of 8,814 new sessions | $11.06 |
| Second split: the later changes, the gpt-4o re-judge, test2 | $1.75 |

Per question, Ledger costs $0.0015 to answer with gpt-4o-mini, plus about $0.06 per
47-session history at ingest. The whole-history baseline costs $0.0161 per question.

On a laptop with an OpenAI account allowed 2M gpt-4o-mini tokens a minute, the main test run
(11 systems × 150 questions, including ingest) took 1 h 37 min with 8 question workers and 6
extraction workers. Ledger's median answer takes 5.7 s. Wall-clock time is set by the rate
limit, not by money: `scripts/preflight.py --profile openai` reads your real limits, and
`estimate_cost.py --limits out/preflight_openai.json` plans with them. At a new account's
200k tokens a minute, plan on about 11 hours.

The evaluations beyond LongMemEval-S (EVAL.md section 12) cost $5.08 in all: build sets
$0.96, stress test $1.43, BEAM $1.92, FactConsolidation $0.77. `make hard-cost` prints the
estimate from exact token counts before anything is spent; the remaining systems and the
larger sets would cost about $17 more. The two fixes in section 13 cost about $1.3 to
develop and test; section 14 was not run. Ledger Sleeps and LS-recall (sections 15 and 16)
cost $0.87, for gpt-4o-mini to extract the fresh2 stores; everything else ran on a laptop
(e5 embeddings on the CPU, qwen2.5:7b through Ollama). In all, about $48.4.

Runtime for Ledger Sleeps on that laptop's CPU: a sleep takes a median 40 seconds per
115k-token history (two and a half minutes at most); a full read by qwen2.5:7b takes one to four
minutes, while the graph's own answers take no reader time, so each end-to-end set (five
systems on 50 to 100 questions) ran overnight. Context-only runs take minutes.

## Repository map

```text
src/ledger/     the memory. Ledger Sleeps: graph.py (graph, maintenance, audit, drafts),
                sleep.py, exam.py, adapter.py, bounds.py; Ledger: store, ingest, retrieval,
                reader, verifier, memory.py (the read path for both), CLI
src/memeval/    the harness: data, systems (B0-B6, oracle, Ledger, Ledger Sleeps), judge,
                metrics, stats, report
configs/        model profiles, the CLI's configs (ledger.yaml, ls_recall.yaml), experiments
                (Ledger Sleeps: sleep_*.yaml, systems in sleep_systems.yaml)
scripts/        data download, splits, preflight, cost estimate, scenario checks, keep-or-drop
                rules, citation audit, judge validation, the unattended local suite, and for
                section 12: benchmark download and conversion, stress-test generation,
                validation-set study, subset check; for Ledger Sleeps: threshold
                calibration and certificate, context diffs, the walkthrough demo,
                show_answer.py (any recorded answer, offline), cost_model.py (what it would
                cost to run)
data/           split ids, pinned hashes, benchmark sources and subsets, stress tests
tests/          unit, persistence, provenance, regression and end-to-end harness tests,
                and a fake OpenAI server for the paid code paths
demo/           the Asha sessions, 13 behaviour scenarios, the Ledger Sleeps walkthrough output
DESIGN.md       architecture and decisions        EVAL.md   protocol and results
NOTES.md        lab notebook: what I tried, what failed, what changed
runs/ results/  raw outputs and generated tables (committed)
```
