# Lab notebook

Dated notes on what was tried, what the numbers were, and what changed. Condensed into the
iteration log in DESIGN.md at the end.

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
    measured on dev with gpt-4o-mini (L vs L-A4) before freezing.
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
- Test day (frozen at dd896ce, 11:58 IST; first test run 12:12; gpt-4o reader experiment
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
- Checked the submission against the brief, line by line. Two fixes, neither touching the
  harness or any result: (1) the `mem` CLI built Ledger with the code defaults (query
  analysis and answer programs on), so the demo ran a configuration the evaluation had
  dropped; it now reads `configs/experiments/keep.yaml` like every test experiment (2 new
  tests). (2) DESIGN.md ran to 6 A4 pages at 11pt against the brief's 2-4; tightened to 4
  without dropping content; the architecture diagram now marks the two switched-off steps.
  EVAL.md now says why each baseline and metric was chosen, as the brief asks.
- Verified hard requirement 4 end to end: a clean checkout plus the hash-checked data,
  `make results` with LEDGER_OFFLINE=1, reproduces every committed table byte for byte.
- Reviewer pass (9 Nov), reading the submission as Sarvam would. Fixed: (1) `mem chat` skipped
  the verifier (an old latency shortcut), contradicting "citations are checked before the
  answer is returned"; chat now runs the same checks. (2) The verifier checks claims, but an
  answer's prose could name things no claim carries; answers now report such names
  (`uncited`, shown by `mem ask` and `mem trace`). Applied after the fact to the frozen test
  outputs: 130/140 Ledger answers have every name in a claim; 7 of the 10 others are advice
  answers naming new suggestions; hybrid RAG shows the same pattern, so it is the reader's
  writing, not memory. Neither change touches scored outputs. (3) Docs: why LongMemEval and
  not LoCoMo (LoCoMo histories fit in context), B6 is the Mem0 design not the product,
  related systems (Zep, Eywa, Mem0, MemGPT, Agent Zero Memory) in DESIGN, a no-key
  five-minute check in the README. Removed a Windows home path from one error log.

## v2: post-freeze changes (10 Nov), written before any v2 answer was scored

v1 stays as it was on 9 Nov (branch `submitted` = 87323e1, frozen test results unchanged). v2 is a
small set of changes chosen from the v1 failure analysis, tested on questions v1 never saw.

- **Questions.** 300 LongMemEval-S questions were unused by v1. `data/subset_v2_ids.json`
  (seed 2027, same stratification) splits them into dev2 (100), test2 (150) and 50 spare.
  Development uses the original dev 50 + dev2 100. test2 is run once, after v2 is frozen
  (local tag `v2-frozen`). The ideas came from reading v1's *test* failures, so v1's test is
  not a fair place to confirm them; test2 is.
- **Changes**, each a flag that is off by default (v1 replays from the cache at $0):
  1. `verify_drop: false`: a claim the model check rejects is kept and marked
     `unverified` (lower confidence) instead of dropped. Provenance failures still drop.
     Target: the 3 v1 test questions the hard drop cost.
  2. `assistant_memory_share: 0.1`: questions about what the assistant said give raw
     excerpts more of the budget. The question pattern was set on the design pool only
     (original dev + dev2 + spare; 23/23 assistant questions matched, 0/177 others). An
     earlier check printed question texts from a pool that also held test2 questions
     (question text only, no answers or labels); the final pattern was chosen from the
     design pool. Target: single-session-assistant.
  3. `time_offsets: true`: every date in the context carries its distance from the
     question date, computed in code ("34 days before the question"). Target: temporal.
  4. Indic keyword search: the index kept splitting Hindi (and other Indic) words at vowel
     signs, and the query builder dropped Indic words entirely. Both fixed for stores built
     from now on; Latin text tokenizes exactly as before. LongMemEval has no Indic text, so
     this is checked by unit tests, not the benchmark.
- **Keep rule (pre-registered).** On the 150 development questions, judged by
  gpt-4o-mini: keep an accuracy change if it gains at least 2 questions net (paired), its
  target group does not get worse, and no other question type loses more than 2.
  Then all kept changes together = v2, checked once on development, frozen, and run once on
  test2 with v1 (L), v2, hybrid retrieval (B4) and v2 minus each kept change. Losses are
  reported like wins.
- **Ingest of the new questions:** dev2 3,761 new sessions, 76 min, $4.72; test2 about
  5,000 new sessions. Our usage log runs about 5% above the billed amount ($28.36 logged vs
  $26.87 billed for v1); the cap (47) is checked against the log.
- **Development results (10 Nov, gpt-4o-mini judge, 150 questions).** v1 (L) 104/150, hybrid
  retrieval (B4) 111/150. On dev2 alone L 68 vs B4 77; re-judged by the gpt-4o judge, 72 vs 75,
  so most of that gap was the cheaper judge (several dev2 "losses" are answers with the same
  content as B4's, e.g. "5 tomato and 3 cucumber plants" for a gold answer of 8). The real
  misses are again counting across sessions (4 tanks for 3, 1 bike for 2). On the original
  dev L 36 vs B4 34.
- **Keep decisions** (`scripts/v2_keep.py`, `results/v2_keep.md`): verifier flagging net +0
  (on these questions the model check never dropped a claim, so it changes nothing): drop.
  Assistant routing net +1: drop. Date offsets net +6 (10 won, 4 lost; temporal +3, no type
  worse than -1): keep. All three together: also +6. **v2 = v1 + date offsets.**
  Latency in these dev runs is not comparable across variants: unchanged prompts come from
  the cache in milliseconds.
- **Frozen** before any test2 answer: branch `frozen-v2`, local tag `v2-frozen`. Next and
  last: `configs/experiments/v2_test2.yaml` (B4, L, V2 on test2, gpt-4o judge) and
  `v2_oldtest.yaml` (L, V2 on the original test, for comparison only).
- **Test2, the one run (10 Nov, gpt-4o judge):** Ledger v1 76.0, hybrid retrieval 66.0
  (+10.0 [+2.7, +17.3], p 0.014; Holm over the two comparisons 0.027). With the v1 test, 300
  held-out questions: +9.0 [+4.0, +14.0], p 0.0007. The kept change (date offsets) scored
  74.7 (4 won, 6 lost); on the original test 80.0 vs 78.7 (6 won, 4 lost). It helps
  multi-session and temporal questions and loses every abstention question it touches, so
  v1 stays the evaluated configuration and the offsets stay behind their flag. v1 on the
  original test reran from the cache: 118/150, identical. Total v2 spend $12.81 (log).
