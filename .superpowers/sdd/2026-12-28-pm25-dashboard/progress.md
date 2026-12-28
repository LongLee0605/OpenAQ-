# SDD ledger — plan: docs/superpowers/plans/2026-12-28-pm25-dashboard.md
Ruling: Execute in current non-Git folder — user explicitly chose direct work and no repository initialization — cost if wrong: no branch isolation or commit history.
Ruling: Build weekly/manual training separate from hourly inference — user chose training on separate schedule; keep artifact loading explicit and fail unavailable if no artifact — cost if wrong: hourly forecast remains unavailable until first training run.
Ruling: Use OpenAQ v3 API for hourly updates — user accepted API key in GitHub Secrets; maintain S3 archive as non-realtime historical fallback only — cost if wrong: source coverage/quotas may prevent hourly updates.
Ruling: SDD task-start helper unavailable — helper requires a Git worktree, which conflicts with the user-selected non-Git workspace — execute the same plan manually with TDD and record verification here — cost if wrong: no automated task-range bookkeeping.
Ruling: Use Node's built-in test runner instead of Vitest — user explicitly chose it after reproducible Vitest initialization failure — cost if wrong: less convenient TS/React integration testing, though schema modules can run directly.
Task 1: complete (no Git commit; web schema tests 3/3, Next static build passed, ESLint passed)
Task 2: complete (Python schema/features/source tests passed; full suite later 15/15)
Task 3: complete (Spark local and PyTorch artifact tests passed; full suite 15/15)
Task 4: complete (atomic publish/stale behavior tests passed; workflow YAML parsed with BaseLoader)
Task 5: complete (README and pipeline setup docs added; initial implementation verification completed)
Ruling: Keep generated result unavailable until live OpenAQ API key and model artifact are supplied — no data credentials/artifacts exist in workspace — cost if wrong: online page will show no forecast until user setup.
Final review fixes (first reviewer): validated/recovered corrupt prior output; purged adjacent temporal windows and kept equal timestamps in a single split; rejected invalid IANA timezones; standardized Spark/OpenAQ timestamps to UTC; caught pipeline failures and preserved valid forecasts as stale; added artifact hash/provenance and scaler validation; recorded train/test metric ranges in results and dashboard.
Latest verification: Python suite 30 passed (one external pytest deprecation warning); web Node tests 7 passed, ESLint clean, Next static build passed.
Final review: second independent reviewer confirmed previously fixed issues (schema validation bypass, stale recovery, LSTM window overlap, timezone validation); no new important finding remains.
Final: minor (deferred): chart still draws a continuous segment across null/missing-hour observations — chart path generation filters nulls and does not break at temporal gaps; the current initial empty-state dataset has no plotted readings, and this visualization polish was kept out of the correctness fix pass.
