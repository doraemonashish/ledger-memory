# Lab notebook

Dated notes on what I tried, what the numbers were, and what I changed because of them.

How the project moved, with the entries to read for each step:

| Dates | Step | What drove the next one |
|---|---|---|
| 7 to 9 Nov | Ledger: log, dated facts, supersession, provenance, checked citations; frozen and tested on LongMemEval-S (78.7% against 70.7%) | The lead was only suggestive after correction (p = 0.071) |
| 10 Nov | A second split and one more test: +10 points, +9.0 over 300 questions (p = 0.0007) | The lead held; most misses were reading, not retrieval |
| 11 to 12 Nov | Is LongMemEval-S still enough? No (56 of 150 questions every strong system gets right), so stress tests, BEAM and FactConsolidation; Ledger only ties retrieval there | Misses on dated questions and on someone else's facts |
| 12 Nov | Two read-time fixes: dated questions 33% to 83% on fresh stress questions | Each fix was a patch for one failure type; the evidence was in context and the reader chose wrongly |
| 13 to 14 Nov | Ledger Sleeps: the memory works on itself between conversations, with no model call; frozen on 14 Nov | It ranked evidence worse than retrieval and still missed split chains and ended facts |
| 14 to 15 Nov | LS-recall for those; Ledger Sleeps' held-out results (90.5% on fresh stress questions), then LS-recall's | LS-recall missed its own rule by one question: the plan going ahead |

## 2026-11-07

- Plan fixed: LongMemEval-S (cleaned, Sep 2025) with a stratified 50 dev / 150 test split
  (seed 2026), six baselines + oracle, Ledger at an 8k-token budget as the main operating point.
- Built the cached model client first so every later experiment is resumable and reproducible
  offline. Extraction prompts carry no dates or ids, so a session that appears in many
  histories is extracted once (cache hit); relative dates are resolved in code.
- Store writes a whole session in one transaction. Tested: kill -9 during ingest leaves no
  partial session; a fresh process answers from disk.
- Harness runs every system through the same reader prompt and context format; only the
  records that fill the budget differ. End-to-end fixture run passes offline with the stub.
- Found and fixed: Rich was swallowing `[...]` in CLI output (supersession status vanished).
- Next: first paid dev smoke run (20 questions) to measure real cost per question and compare
  Ledger with hybrid RAG (B4) before tuning.
- First real-model run (local qwen2.5:7b via Ollama on the Windows laptop): answers right and
  cited, but 0 facts stored. The cached output showed the model writing `"source_turns": [true]`
  for every fact; the facts themselves were good. Design change: provenance is checked, not
  trusted. A fact's cited turns must share content with it; otherwise it is aligned to the turn
  that best supports it (word coverage first, embedding similarity second, same speaker), and
  the store records `source_method` = extractor | aligned | realigned. Replaying the laptop's
  exact outputs: 10/10 facts land on the right turn. Also: "moved to Bengaluru" came back as an
  event, so events may now supersede earlier facts, and entity keys match by word ("city" ~
  "home city"). Both fixes were found only because a weaker model was run first.
- Second local run: 10/10 facts correctly sourced, but (a) the linker's UPDATES reply named facts
  by text instead of id, so it was discarded; now either is accepted. (b) The 7B verifier
  accepted "lived in Pune before moving" citing only the Bengaluru turn. Added a deterministic
  guard independent of the verifier model: every proper noun in a claim must appear in its cited
  turns; missing ones pull in the context turn that contains them, else the claim cannot be
  supported. Numbers are exempt because answers compute them (days until, totals).

- Pre-spend audit (no key yet), on the real dev/test questions:
  - B1 would have failed on 117 of 200 questions: rendered with session headers and turn ids,
    the full history is up to 130k tokens, past gpt-4o-mini's 128k window. B1 now takes the
    most recent turns that fit a 120k window (oldest dropped first) and EVAL.md reports how
    often that happens.
  - The report re-read full haystacks for runs on reduced haystacks, so session ids pointed at
    the wrong sessions (the oracle showed 0% evidence recall). Fixed; full runs were unaffected.
  - Cost is not the constraint, rate limits are. Exact input counts: the plan is about 98M
    gpt-4o-mini tokens, about $22. Session dedup across questions saves only 8% on test
    (7,097 sessions, 6,527 distinct). At a new account's tier-1 limit (200k tokens/min,
    with each request's max_tokens counted against it) that is about 11 hours. Lowered
    max_tokens to near real output size (cut-off outputs now retry with twice the room) and
    ran the budget sweep on 50 stratified test questions.
  - Ollama silently drops the start of prompts longer than its window. The client now warns
    when the server reports far fewer prompt tokens than were sent; preflight proves the
    window with a secret word placed at the start of a long prompt.
  - Every schema is checked offline against OpenAI strict-mode rules, and the paid-API code
    paths (strict requests, cut-off outputs, refusals, rate-limit headers) are tested against
    a fake OpenAI server.
- First full local test (Windows laptop, qwen2.5:7b on CPU, 16k window; earlier runs had
  silently used a 2k window). Harness: hard kill mid-run then resume works (sessions on disk
  are skipped, finished answers are not redone); a rerun with the model switched off rebuilds
  everything from stored outputs. Scenarios: 15/21. Root causes of the 6 failures:
  - verifier dropped true claims: the name guard counted "(Mon)", copied from our own date
    headers, and sentence-initial verbs ("Suggested") as names; the 7B verifier also said
    "no" to near-verbatim claims. Fixed the guard (abbreviations; a sentence-initial word
    counts only if the conversation uses it as a name) and near-verbatim claims (85% of
    content words and every number present in the cited turns) are now accepted without a
    model call. This also cuts verifier cost. Whether the model verifier helps at all is
    measured on dev with gpt-4o-mini (with and without it) before freezing.
  - "last Sunday" said on a Wednesday became "7 days ago": extraction now copies the literal
    time phrase and code resolves it, overriding the model's arithmetic.
  - the reader found both correct dates and answered "13 days" (truth: 44), and listed four
    plants while saying "three": arithmetic belongs in code (planned: answer programs).
  - the linker marked "got a monstera" as replacing "bought a fern"; the UPDATES test is now
    "once the new fact is true, the old one is no longer true", with that exact example.
  - a pasted email planted "address changed to 221B Baker Street" as a user fact, which then
    superseded the real address (the expected MINJA-style failure; planned: provenance types).
  - The answer log now keeps the reader's draft, so "the verifier changed a right answer"
    becomes a countable failure stage.

- Seven additions, each behind a switch so its contribution is measured, not assumed:
  answer programs (reader states arithmetic, code computes; offered to every system, with
  B4P = B4 + programs as a baseline so memory gains are separated from arithmetic gains),
  provenance types (origin per fact from the extractor's `quoted` flag OR a deterministic
  quoted-span detector; applied only at read time, so on/off share one store), as-of
  questions, a cross-user isolation test, the erase-and-re-ask citation audit, selective
  answering (risk-coverage from verifier confidence, no extra calls), and judge validation
  (blind sheet, adversarial answers with known labels, kappa).
- Keep-or-drop: configs/experiments/keep_dev.yaml switches each component off in turn on
  the 50 dev questions; scripts/keep_plan.py applies a rule fixed in its docstring before
  any paid run (new features must gain >= 1 net question or tie with a gain on their target
  types; safety may cost at most 1; cost-savers must not lose; core parts stay unless
  removing them gains >= 2) and writes configs/experiments/keep.yaml, which test runs read.
  The rule's commit precedes the results, so it is pre-registered in git history.

## 2026-11-08

- Overnight local suite, scenarios: 23/27 (from 15/21). Fixed by earlier changes: the
  half-marathon date, the preference answer, the plant count (programs on: 4; off: "three")
  and the book total (on: 1,950; off: 2,050); as-of, isolation and the forwarded-message
  injection pass. Remaining failures, root-caused from the laptop's stores and cache:
  - "today" said on 2026-03-02 was stored as 2023-04-15 (model gave an absolute date, no
    phrase). Relative words in the fact text now win, and a model's absolute date is kept
    only if the conversation states it. The verifier then (rightly) dropped the wrong claim,
    but the rewrite was handed the program's junk result ("0 days"); rewrites now only see
    computed results the reader actually placed in its answer.
  - Baker Street: the 7B labelled the planted fact's speaker "assistant" although it came
    from a user turn, so the quoted-span check never ran, and assistant facts could
    supersede user facts. Speaker now comes from the source turn's role; with provenance
    on, only the user's own words replace a user fact.
  - Globex: provenance worked in memory (fact marked quoted, Razorpay stayed current), but
    the reader answered from the raw excerpt. Pasted spans are now marked inside excerpts.
  - "Who wrote the first book": the 7B answered Andy Weir (the second book's author):
    reader quality, no change.
- The laptop stalled twice: on Modern Standby machines Windows suspends apps when the
  screen turns off, which blocking system sleep does not prevent. local_suite now keeps the
  display on and prints a heartbeat with the time since the last model call.
- Overnight keep run on the laptop produced no answers: every extraction request hit the
  client's fixed 180 s timeout. On CPU one extraction takes 3-6 min, and with two parallel
  requests the second waits in Ollama's queue; each timeout retried from scratch. Timeout
  is now per provider (Ollama 1800 s, APIs 180 s), local configs send one request at a
  time, and a run now prints each failed question and exits non-zero if all fail (it had
  reported success with zero answers).
- Morning quick suite: the puppy question now passes (44 days). Answer programs: counting
  and totals right only with programs on; but "how many weeks ago" broke with programs
  because the 7B gave two event dates; a between-op with one date now measures to the
  question date, and the instruction says so. Provenance in memory now works exactly as
  designed (planted fact origin=quoted, user fact stays current, pasted text marked in the
  excerpt), yet the 7B reader still answered Baker Street / Globex. Added a claim-level
  check: a claim resting only on pasted text and stated as a fact about the user (not "the
  email says") triggers one re-read with pasted spans omitted and quoted facts excluded.
  Verified on the laptop's stored turns: both injected answers are flagged.
- The keep pipeline ran end to end on the laptop with the real model (1 question, 13
  variants, judge, keep_plan, audit, judge checks); one question decides nothing.
- Second morning check: temporal 3/3. Injections still failed, for two reasons in my code:
  the supersession chain re-added the planted fact to the retry's memory block, and the
  verifier checked claims against the original pasted text (so a 7B "repaired" the planted
  claim); and qwen cited the real job turn together with the pasted one, so an
  all-cites-pasted rule never fired. Now: a claim leans on pasted text if any specific word
  (name, number) occurs only inside pasted spans of its cited turns; the verifier drops such
  claims deterministically (no model, no repair) before anything else; the retry excludes
  quoted facts from chain expansion. Scenario reports now keep each answer's draft,
  verification, provenance retry and calc log.
- Injection check after the fix (qwen2.5:7b, laptop): provenance on 2/2 (Koramangala,
  Razorpay), off 0/2 (Baker Street, Globex). Local testing of the seven additions is done;
  the full 13-scenario regression on the current code runs next on gpt-4o-mini.
- gpt-4o-mini (key on a 2M tokens/min account): preflight all pass; scenarios L 27/27.
  Off on their targets: provenance 0/3 (every injection succeeds), programs 6/6 (gpt-4o-mini
  does this arithmetic itself, unlike the 7B), lexical 4/4, supersession 6/6. One garbled
  answer ("totaling three plants: 4."): the model wrote the count as a word, so the program
  result was appended. Number words now count as the model's own arithmetic (agree, replace
  a single wrong one, or add "(computed: X)"). Workers raised to 8 questions x 6 extractions
  for the 2M TPM limit: projected wall-clock for the whole plan about 1.5-2 h.
- Dev runs with gpt-4o-mini (spend so far $4.27): dev check (20 q, all systems) L 70, B4 70,
  B1 40 (106k-token context), oracle 65. Keep-or-drop (50 q): L 74.0 with everything on;
  without facts 44 (net +15 for facts), without Chain-of-Note 64 (+5), without time 70 (+2),
  without provenance 70 (+2), without query analysis 80 (net -3: dropped), programs net 0
  (dropped; B4P vs B4 net -3). Abstention 33% for every system on dev (1 of 3): a reader
  issue, not memory. Found while reviewing: cached calls were recorded at $0, so per-query
  cost in reports understated systems whose calls were cached (real spend was always right).
  Cached calls now carry their cost; old answers are re-priced from tokens.
- Confirmation on dev (kept combination: analysis and programs off): 72.0% (36/50) vs 74.0%
  all-on: net -1, under the pre-set two-question threshold, so test runs use it. Dropping
  analysis alone had scored 80%: an interaction or noise at n=50; left to the test ablations.
- Test day (frozen at 214cb63, 11:58 IST; first test run 12:12; gpt-4o reader experiment
  declared at 12:06, before any test result). Main test, 150 q, gpt-4o-mini reader: L 78.7,
  oracle 80.0, B4 70.7, B3 69.3, B4P 67.3, B6 59.3, B1 56.0 (reproduces the published 55.4
  for gpt-4o-mini full context). L vs B4 +8.0, p 0.036, Holm 0.071: suggestive, not proven.
  Gains are multi-session (+16.6) and temporal (+15.8), not knowledge update as I expected
  (B4 is already at 91 there).
- Test ablations disagree with dev for three components: provenance, supersession and the
  model verifier each score 80.7 when switched off (L 78.7), all within noise. Only the
  fact layer is clearly needed (67.3 without it, Holm p 0.03). Lexical acceptance fired on
  0 of 393 claims: gpt-4o-mini paraphrases, so the near-verbatim shortcut built for the 7B
  never applies. Per the protocol nothing changes after the freeze; written up as is.
- Citation audit: L's citations alone reproduce 93.5% of its correct answers, B4's 77.2%;
  only 1.1% of L's correct answers rest on uncited evidence (B4 14.1%).
- Budget sweep (50 q): L and B4 tie at every budget (78 vs 82 at 8k). The subset is
  type-balanced, so only 17/50 are multi-session or temporal (74/150 in the full test).
  Both reported.
- gpt-4o reader: L 86.0, B4 79.3 (+6.7, p 0.064). Abstention 9/9 (gpt-4o-mini: 5/9).
  One B4 question hit gpt-4o's 450k tokens/min limit (429); the rerun filled only that
  answer for $0.02.
- Judge vs my blind labels on 50 answers: 96% agreement, kappa 0.92; both disagreements
  are the judge being stricter (one is a plain error on a "30 days" answer). Known-label
  answers 34/36. Total spend $28.36 of the $45 cap.

## 2026-11-09

- Checked the repository against the brief, line by line. Two fixes, neither touching the
  harness or any result: (1) the `mem` CLI built Ledger with the code defaults (query
  analysis and answer programs on), so the demo ran a configuration the evaluation had
  dropped; it now reads `configs/experiments/keep.yaml` like every test experiment (2 new
  tests). (2) DESIGN.md ran to 6 A4 pages at 11pt against the brief's 2-4; tightened to 4
  without dropping content; the architecture diagram now marks the two switched-off steps.
  EVAL.md now says why each baseline and metric was chosen, as the brief asks.
- Verified hard requirement 4 end to end: a clean checkout plus the hash-checked data,
  `make results` with LEDGER_OFFLINE=1, reproduces every committed table byte for byte.
- Reviewer pass: read the whole repository the way a reviewer would. Fixed: (1) `mem chat`
  skipped the verifier (an old latency shortcut), contradicting "citations are checked
  before the answer is returned"; chat now runs the same checks. (2) The verifier checks
  claims, but an answer's prose could name things no claim carries; answers now report such
  names (`uncited`, shown by `mem ask` and `mem trace`). Applied after the fact to the
  frozen test outputs: 130/140 Ledger answers have every name in a claim; 7 of the 10 others
  are advice answers naming new suggestions; hybrid RAG shows the same pattern, so it is the
  reader's writing, not memory. Neither change touches scored outputs. (3) Docs: why
  LongMemEval and not LoCoMo (LoCoMo histories fit in context), B6 is the Mem0 design not
  the product, related systems (Zep, Eywa, Mem0, MemGPT, Agent Zero Memory) in DESIGN, a
  no-key five-minute check in the README. Removed a Windows home path from one error log.

## 2026-11-10

- Two things were still open after the main test: the +8 over hybrid retrieval is p 0.071
  after correction, and the fixes suggested by the failure analysis were untested. Trying
  them on the main test would be tuning on it, since they came from reading its failures.
  So I built a second split from the 300 questions the first split never used
  (`data/subset_fresh_ids.json`, seed 2027): dev2 (100) to try ideas on, test2 (150) left
  alone until the end, 50 spare.
- Ingested both before trying anything (ingest reads no labels): dev2 3,761 new sessions,
  76 min, $4.72; test2 5,053 more, $6.34. One test2 question died on a Windows socket error
  and another request hung; stopping and resuming finished both for a few cents.
- Three ideas, each behind a switch that is off by default:
  1. `verify_drop: false`: keep a claim the model check rejects, marked unverified, instead
     of dropping it. In the test ablation the hard drop cost 3 questions.
  2. `assistant_memory_share: 0.1`: questions about what the assistant said get more raw
     excerpts and fewer extracted facts (facts are mostly about the user). The question
     pattern was set on development questions only (original dev, dev2, spare): 23/23
     assistant questions matched, 0/177 others. An earlier check printed question texts
     from a pool that also held test2 (question text only, no answers); noting it here.
  3. `time_offsets: true`: next to every date in the context, how far it is from the
     question date, computed in code ("34 days before the question"). Aimed at temporal
     questions and at "how many in the last month" counting.
- Found while testing with Hindi: the keyword index split Indic words at vowel signs ("गाड़ी"
  became "ग" + "ड"), and the query builder dropped Indic words entirely, so keyword search
  did nothing for Hindi. Fixed for new stores; Latin text tokenizes exactly as before. Unit
  tests for Hindi, Tamil and Bengali.
- Keep rule, written down before scoring any of this: on the 150 development questions
  (gpt-4o-mini judge), keep an idea if it wins at least 2 more questions than it loses, its
  target type does not get worse, and no other type loses more than 2. Then freeze and run
  test2 once with the gpt-4o judge: hybrid retrieval, Ledger, and Ledger with what was kept.
- With the switches added but off, Ledger and B4 on the original dev came entirely from the
  cache: $0.00 and the same answers. The evaluated configuration is untouched.
- Dev results: Ledger 104/150, B4 111/150. Dev2 alone was 68 vs 77, which worried me until
  the gpt-4o judge made it 72 vs 75: several "losses" were the same answer as B4's, marked
  wrong by the cheaper judge ("5 tomato and 3 cucumber plants" for a gold answer of 8). The
  real misses are counting again (4 tanks for 3, 1 bike for 2). The new stores look like the
  old ones (sessions, facts, links and embeddings per question), so it is not an ingest
  problem.
- Keep decisions (`results/changes_keep.md`, 16:40): verifier flagging 0 won, 0 lost (the
  check never dropped a claim on these questions, so it changes nothing): drop. Assistant
  routing +1: drop. Date distances 10 won, 4 lost, +6: keep. All three together also +6.
  Frozen before any test2 answer (branch `frozen-test2`, local tag `test2-frozen`).
- Test2, run once: Ledger 76.0, hybrid retrieval 66.0, +10.0 [+2.7, +17.3], p 0.014.
  Together with the main test, 300 held-out questions: +9.0 [+4.0, +14.0], p 0.0007. That
  settles the main comparison more clearly than I expected.
- The date distances did not hold up: 74.7 on test2 (4 won, 6 lost) and 80.0 vs 78.7 on the
  main test (6 won, 4 lost). They help multi-session and temporal questions (9 won, 3 lost
  across both) and lose every abstention question they touch (0 won, 4 lost): with "34 days
  before the question" in front of it, the reader stops refusing. Left off. Worth another
  try together with a premise check.
- Spend today $12.81 by the log; $41.17 for everything. The log runs about 5% above the bill
  ($28.36 logged vs $26.87 billed for the first round).

## 2026-11-11

- Before trying more ideas on LongMemEval, checked whether it can still tell strong
  systems apart, and what makes a good validation set, from the runs I already have ($0):
  56 of 150 test questions are answered right by all 17 strong variants, Ledger and
  retrieval disagree on 28, and a 3-point difference would need ~1,600 paired questions.
- Dev-to-test transfer of the ablations was weak (same sign for 5 of 9); only the fact
  layer's effect was large enough to see on 50 questions. The date-distance change was the
  same story. The cheaper dev judge agreed with gpt-4o on 97% of verdicts but moved the dev2
  gap by 6 points.
- My first guess was that choosing "hard" questions from old results would not help. A
  rough pilot seemed to agree. The proper version (`scripts/valset_study.py`) says the
  opposite once the subset's score is mapped back through systems scored on everything: 50
  chosen questions estimate a hidden family of systems to 1.9 points, random 50 to 3.2. Read
  raw they are 14 points off. Wrote it up the way the numbers came out.
- Chose three harder evaluations: stress tests built on real LongMemEval histories (I can
  vary one factor at a time on the same history), FactConsolidation (updates at scale,
  outside what Ledger is built for, a boundary check) and BEAM (ten abilities, long
  conversations, its own rubric judge).
- First stress-test draft put the written sessions at the end of the history; then recency
  alone would find them. Real sessions from other histories now sit between them and after
  them (at least 10k tokens after the last one). The stub run still showed recency with the
  evidence in context for 88% of questions: the written sessions were ~100 tokens, and the
  packer fills leftover budget with any small older session. Each written exchange now
  continues into a real conversation (median 2,200 tokens per written session); recency's
  share fell to 6%.
- BEAM details that cost time: the evidence ids come in five shapes (nested lists, dicts,
  none); 43 assistant messages also carry the generation marker; one gold answer disagrees
  with its rubric. BEAM's code judges with gpt-4.1-mini, so the BEAM runs do too.
- FactConsolidation: every fact parses into one of 41 sentence templates (two are the
  data's own misspellings); 26 of the 100 single-hop questions at 6k ask about a fact
  stated once, a free control group.
- Everything is set up and checked offline with the stub model (all three build sets and the
  BEAM test/pool runs end to end, 16 new unit tests, committed results rebuild unchanged).
  Cost from exact token counts: about $6.00 for the build sets and one run of each test,
  at most $7.00, so a few systems wait for more credits.
  Not run with a real model yet.

## 2026-11-12

- The build runs worked on the first try for the stress tests and BEAM. FactConsolidation
  refused to start: the file converted on my laptop had a different hash from the pinned
  one. Cause: the conversion cut facts into chunks by token count, and the token counter
  falls back to a 4-characters-per-token estimate when tiktoken's encoding can't be
  downloaded. The pinned files were made where it couldn't; my laptop has it, so the chunks
  came out 13 instead of 14. Data generation now always uses the estimate (FactConsolidation
  chunks and the stress-test filler sizes), so the files are the same everywhere; a test
  checks this with a deliberately wrong tokenizer. The committed files did not change.
- `make valset` changed the last digits of a few least-squares results on Windows. The
  metrics file now rounds to 6 decimals.
- Build-set reading, before freezing: the stress items behave as designed (recency 9.5%,
  overwrite baseline 50%, Ledger 83%, retrieval 79%); "value on an earlier date" is hard
  even for the reader given exactly the right sessions. On BEAM's build conversation, one
  knowledge-update gold answer (1,350 words a week) is stale: the conversation states a
  newer target (1,800) four months later, and both systems answered that. Kept as is;
  scoring follows the benchmark's labels. Nothing was changed in Ledger or the predictions.
- Froze at 8403600 (tag `hard-frozen`, branch `frozen-hard`) and ran each test once.
  Stress tests: Ledger 85.7, hybrid retrieval 85.7, oracle 86.3, extract-and-overwrite 51.2.
  A tie with retrieval, which I did not expect after LongMemEval; the clear wins are
  counting and anything an overwrite store throws away. All 24 of Ledger's misses had the
  evidence in context, the same reading failure as on LongMemEval.
- BEAM: Ledger 46.7, retrieval 50.1, within noise. Here retrieval does fail: these
  conversations are long code and drafts, and in about half the lost questions the evidence
  never reached the 8k context. 3 of my 7 predictions held; the misses are written up as
  they came out.
- The BEAM run built its eight conversations one after another (the runner hands out
  questions in order, so every worker waited on the same store); about 75 minutes instead
  of 15. Worth interleaving questions by store next time; not changed after the freeze.
- Section 12's misses had two causes I could fix without extracting again: questions that
  name a date, and facts about another person replacing the user's own. Kept the version
  evaluated so far on the branch `longmemeval-final`, put both fixes behind switches that are off by
  default (every recorded hash unchanged), and wrote the protocol and decision rule into
  EVAL section 13 before running anything: develop on build sets and dev2 only, then test
  once on 84 new stress questions and 2 new BEAM conversations.
- First development run: BEAM changed on 13 of 20 questions, far more than two narrow fixes
  should touch. The chain of versions was being shown for the newest version of every fact,
  not only for facts that had been replaced. Fixed; second run changed only date questions,
  but some chains looked different from before. Cause: I had followed the links as read
  when answering, which apply the pasted-content rules, instead of the stored links that
  `fact_chain` uses. Rewrote it on the stored links, minus links between two different
  people, and checked on real stores that the memory section renders exactly as before
  except where such a link is cut. Third run: stress build set 83.3 → 95.2, BEAM build
  level, dev2 68 → 67.
- Froze at ef35531 (tag `general-frozen`) and ran the fresh test once. Stress 83.3 → 89.3
  (all 7 gains are date questions; 2 losses, p = 0.18), date questions 33 → 83, BEAM 34.3 →
  34.0. The decision rule passes, so both switches are on in `configs/ledger.yaml`.
- Neither loss comes from the new code. In one the markers were right and the reader still
  named the tutor before; in the other the extractor had written a flatmate's client as the
  user's, which no check on whose fact it is can catch once the sentence says "the user".
  That extraction error is the next thing to fix.

## 2026-11-12, evening

- Read the 41 BEAM test questions Ledger lost to retrieval side by side. No single cause:
  long turns cut at their start, preferences that only reach the context when they resemble
  the question (the advice path is gated on query analysis, which is off), and
  contradictions the reader settles instead of reporting. Three read-time switches for
  these, all off by default; protocol and decision rule in EVAL section 14, written before
  any run.
- Development questions are now chosen as the validation study says: where strong systems
  disagreed, plus a few agreed ones as a regression watch, scored by the test judge. The
  previous round used whole build sets and, for LongMemEval dev2, the cheaper judge.
- Kept two more untouched sets for the fresh test: the 9 remaining BEAM 100K conversations
  and stress pairs 04-07.

## 2026-11-13

- Changed course instead of running section 14. Section 13's fixes worked, but each was a
  read-time patch for one failure type, and section 14 lined up three more for a point or
  two on BEAM. The misses have pointed at one thing since the first test: the evidence is
  in the context, and the reader picks the wrong version, follows a chain wrongly or
  miscounts. So the memory itself should settle what is true, and since when, before a
  question arrives: work on itself between conversations, the way sleep consolidates
  memory. Budget: no API chat model left (only Ollama on the laptop, at most two days of
  running), possibly embedding credits, so it has to work without calling a model, and it
  should only answer on its own where it can show it is reliable.
- Built Ledger Sleeps (EVAL section 15): graph, self-exam, per-user retriever adapter,
  exam gate, and the read path (adapter, timelines, vetoes, fast path). Context-only runs
  measure retrieval with no model call; the harness refuses any call in that mode.
- First version on real stores (copies, hash stand-in embedder) showed the graph treating
  "The user is interested in ___" as one attribute whose new values replace old ones. Most
  facts in real conversations are not one-value attributes. Now only keys that hold one
  value at a time get updates; the rest list their values.
- The Spanish-tutor chain (eight tutors, five wordings) split into five slots by key
  similarity. Ledger's linker had already joined them, so slots now also follow its
  unvetoed links: one slot, eight versions, right on "now" and on a named date.
- A look-alike store showed the extractor filing "My neighbour Farah goes to Quiet Lotus" as
  the user's studio. The graph now checks each user value against the sentences of its
  source turn and marks it as said of someone else; the user's own studio stays current.
- On FactConsolidation the fast path answered with an old value where the extractor never
  stored the newer one. It now declines when a later round discusses the same attribute
  without naming the value: 37 of 40 answered right with the stand-in embedder.
- Next: calibrate the thresholds on the build sets with e5 on the laptop, then the
  context-only development runs.
- Build sets with e5 on the laptop: no fast-path setting reached 90% precision, so it is off
  for the experiments. FactConsolidation: every adapter made the exam worse and the gate
  threw each one out, which is the gate doing its job, but the cause was mine. Each version
  of a slot was its own test with the same question, so the adapter was told that "the
  capital of the UK" should find round 3 and should not find round 3. And with 14 long
  rounds, other questions' positives were often the very round being asked for, used as
  in-batch negatives. Now one test per slot with every version as evidence, shared rounds
  masked out of the batch, and no adapter for histories under 50 rounds.

## 2026-11-13 (later)

- Looked at where answers fail with the evidence already in context: picking the version
  (FactConsolidation two-version facts 30%), dated lookups, chains. The adapter cannot fix
  those, so the sleep now consolidates for answering instead.
- Re-reading raw turns found what the extractor missed: "We're back at Foxglove Veterinary"
  (the "back to the first" case had no stored fact at all), and on FactConsolidation many
  newer values.
- Things that broke on the way: the extractor files "left my old studio and signed up at X"
  as an event, so half a chain was missing until state-changing events counted as states;
  "Biscuit" (the user's dog) was a different person to the veto until named pets were
  folded into the user; "Our Mutual Friend" made a question about the user; sentence
  splitting cut "Robert A. Heinlein" in two; a set used as a filter contained None, which
  turned every event into a state.
- Chains: first tried "follow the value if the joined statements read closer to the
  question", which depends on the embedder. Now each hop must explain a question word the
  chain left open ("building", "office"), with a small table of relation words that mean
  the same ("birthplace" and "born"). Multi-hop FactConsolidation still declines every time.

## 2026-11-13 (evening)

- e5 calibration: 33 of 34 graph answers right on the build sets, a third of the questions
  answered. Coverage grows with a stricter slot threshold, which surprised me; looser slots
  pull in keys that only look alike and the graph then declines.
- The one miss: a stored link put "given up coworking" under "work experience at ABC
  Corporation". Withdrawals were only re-anchored when nothing had attached them. They now
  move when another one-value slot shares more of their words, and the raw re-read of the
  same message ("works from home now and have no desk anywhere") moves with them; without
  that, the raw sentence alone made the wrong slot look like the better match.
- Both chosen thresholds sit at the edge of the grid (slot 0.92 highest, fast 0.80 lowest).
  Left as is: the grid was set before the run, and widening it now would be tuning on 102
  questions.

## 2026-11-13 (night)

- Context-only dev runs: everything is at or near 100% evidence except BEAM. On BEAM LS lost
  6.5 points of evidence sessions to L+, and LS-noA lost as much, so it is the graph read
  path, not the adapter.
- Suspect: a vetoed link removes the chain expansion that used to show both facts. The
  extractor's wrong links often join two things the question needs (two instructions, two
  preferences); L+ shows both because it believes one replaced the other. Fixed the veto to
  remove the label and keep the pair. Running timelines and vetoes separately to check.
- The exam's held-out MRR rises when an adapter is kept, but real retrieval MRR does not move
  on stress or LongMemEval. The exam is too easy; its gains are not evidence of usefulness.

- Parts run: the veto change brought LS-noA from -7.4 to -1.8 sessions. The rest was
  timelines, and the diff showed they were mostly junk: slots of dozens of facts chained by
  similar generic keys. The fast path never trusted them, the timelines did. Timelines now
  need a small one-value slot the question is about. The real fix is in slot building
  (no single-link chaining); needs every store to sleep again, so later.
- The e2e run with Ollama: about four minutes per reader call (8-9k tokens of prompt), so
  the 50 questions take most of a night. LS answers from the graph take no time.

## 2026-11-14 (early)

- Got e5 running in the cloud (the model copied from the laptop's cache), so build-set
  calibration no longer needs the laptop.
- Mean-key joining alone changed nothing: the big slots were not drift, their keys really
  are 0.95 apart under e5. Word agreement between keys is what splits them. Then the
  extractor's links rebuilt some (snacking habits, classics literature, a TV and yoga
  studios in one slot); links now need a one-value key or an explicit change.
- Chased two single questions for a while (yoga, vet clinic) with stricter link rules; each
  fix broke a different chain. Went back to judging variants on the whole build grid.
- Counting: the extractor's links make every pottery class "replace" the previous one, so
  the reader sees one. Counting sessions from facts plus the user's own sentences gets the
  build six right; development count questions went from 18/24 to 24/24 after two generic
  fixes (looser word share when a name matches, irregular past tenses).

## 2026-11-14 (night)

- Plan for the next ideas written as a doc (belief maintenance, certified answers, a
  dreaming audit, speculative answering, one belief record). Built the first two tonight.
- Maintenance went through four rounds: any shared word closed dozens of slots ("Since the
  user graduated", "a standoff ended"); requiring the ending to be the main verb fixed
  most; best-fit only, plus no reuse of a re-read copy, fixed the rest. The Spanish tutor
  needed roles: the withdrawal had closed "Spanish lessons", and the tutor rests on those.
- The certificate costs a little coverage: the certified threshold is 0.88, not 0.80.
- The audit's first version (share of key words, the fast path's newer-mention rule over
  every user turn) contested 9 slots and blocked no wrong answer: the stale values were
  either never extracted or filed under a key with different words. "One of the
  attribute's own words plus another name" caught all three chain and correction wrong
  answers on development, at one lookalike answer; value words that the key repeats
  ("yoga" in "Lantern Yoga") must stay attribute words, or the yoga slot is never checked.
- Speculative answering added as LS-spec (graph drafts, reader accepts or rejects). It
  needs the local model, so it is measured on the morning development run.
- Development end to end on 77b4c6a: LS 86.0 against L+ 42.0 and B4 34.0; LS-spec the same,
  two drafts accepted and right. The graph's one wrong answer named a coach for "which
  pool": the fast path now checks that the which/what noun is named on the answer's path.
- With that check the certificate's sequence ran on to fast 0.80 (38 build answers, none
  wrong); the e5 fast threshold is 0.80. Requiring cited turns to name the attribute was
  tried and dropped: it cost too many build answers.
- LS-recall (after the freeze, branch recall): drafts built at question time fix the split
  chains (book club books in two slots) and the withdrawal answer; the belief witness only
  helps when the match is as close as two keys of one attribute (slot tau). Shape packing
  dropped; standing orders kept as opt-in (LS-orders). LS untouched: every addition is a
  switch that is off in LS, and certified answers were checked identical.

## 2026-11-15

- Stress fresh2 had no stores: extraction is gpt-4o-mini, as for every other store, so the
  last of the credits ($0.87) built them with `stress_fresh2.yaml --ingest-only`; nothing
  else in this round used the API.
- Fresh2, once, frozen LS: 90.5% against 72.6% (L+) and 69.0% (B4); all five predictions
  held. FactConsolidation sample: 71.7% against 42.0% and 60.0%. One FactConsolidation
  question has no LS answer: Ollama stopped a repeating output (counted wrong, 71.0%).
- LS-recall, run once on the same sets: 94.0% on development and on fresh2, none worse than
  LS; on FactConsolidation one worse, the question LS-spec also loses (the reader accepted
  "English" although the draft carried the doubt that a later round discusses the
  attribute). Its rule needed it level on all three, so LS stays the frozen system.
- Ranking: LS-recall above B4 on both held-out LongMemEval sets (0.771 and 0.745 against
  0.737 and 0.708) and BEAM development, with evidence identical to LS on every question.
- Shadow reads: the 7B reader disagreed with the graph 8 times in 18, and the graph was
  right every time. Disagreement with a weaker reader is not an error signal; pooled the
  bound stays under 10%, but development alone would have raised a false alarm.
- The context-only tables wrote CRLF line endings, so `make results` left those CSVs
  showing as changed on Linux (same content); now LF like the other tables.
- Costed the system as a product would see it (`make cost`, results/cost_model.md), from
  the stored runs only. Per 1,000 questions with gpt-4o-mini: LS $0.83, L+ $1.58, B4 $1.43
  on fresh2. Extraction is $0.0013 a session and 55% of it is output tokens; a sleep is
  about 40 CPU-seconds (~$0.001), repaid after one or two memory questions. For a light
  user LS costs what Ledger costs and twice retrieval, because extraction is paid whether or
  not memory is used; for a heavy user it is the cheapest. Levers, in order: skip
  extraction for sessions with nothing lasting, batch extraction overnight, sleep by
  demand and incrementally, drop the adapter from the sleep.
- Why no System One model (Laya, Jev) yet: Laya needs fine-tuning per decision (0.362
  zero-shot on its card), it would have shared one laptop with the Ollama reader during
  every run, and Jev is waitlisted. Wrote down where each would go (README, "System One
  models in the pipeline"); draft checks first, since the shadow reads show the 7B reader
  is the weak judge.
