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
