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
