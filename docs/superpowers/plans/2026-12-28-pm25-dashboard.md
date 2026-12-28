# PM2.5 Dashboard Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Vercel-deployable Next.js/Tailwind dashboard and a reproducible Python/Spark/PyTorch hourly batch pipeline that exports clearly sourced JSON results.

**Architecture:** One repository contains `web/` and `pipeline/`. GitHub Actions runs hourly data ingestion, Spark preparation, and inference with the latest scheduled PyTorch model; a separate weekly/manual workflow trains/evaluates and stores a bounded model artifact. The hourly workflow publishes a compact versioned JSON result in the repository, triggering Vercel Git integration to rebuild. No Spark/PyTorch execution occurs in Vercel Functions.

**Tech Stack:** Next.js App Router, TypeScript, Tailwind CSS, Python 3.11, PySpark, PyTorch, pytest, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-28-pm25-monitor-design.md`

## Global Constraints

- Frontend uses Next.js and Tailwind and is deployable on Vercel.
- Pipeline uses Python, Spark local mode, and PyTorch; batch cadence is hourly and may be delayed by GitHub Actions.
- UI must label demo/fixture data and must never present missing values as zero or fixture values as observations.
- Forecast target is PM2.5 at hour t+1 per eligible station; use temporal train/validation/test separation.
- Do not commit large raw datasets, secrets, or model binaries.
- Do not claim a verified Hanoi station count or model accuracy before a real data run.

## Review Focus

- Empty/malformed result JSON → show explicit unavailable/error state, never fabricated values; test schema validation.
- Missing/null measurements or timestamps → exclude/report missing data, never coerce to zero; test pipeline cleaning.
- Temporal gaps and unsorted samples → feature windows and splits must not leak future values; test chronological split and t+1 alignment.
- No eligible real Hanoi data/API credentials → workflow fails or emits a truthful unavailable state, not demo as production; test source adapter failure.
- Hourly workflow overlap or failure → don't publish partial/stale output as fresh; test validation and workflow concurrency.

---

### Task 1: Web foundation and dashboard states

**Files:**
- Create: `web/package.json`, `web/tsconfig.json`, `web/next.config.ts`, `web/postcss.config.mjs`, `web/eslint.config.mjs`
- Create: `web/app/layout.tsx`, `web/app/page.tsx`, `web/app/globals.css`
- Create: `web/components/dashboard.tsx`, `web/components/pm25-chart.tsx`, `web/lib/results.ts`, `web/lib/results.test.ts`
- Create: `web/public/results/latest.json`

**Interfaces:** `latest.json` follows `schemaVersion: 1`, with `status`, `generatedAt`, `source`, optional `forecast`, `history`, and `metrics`. The dashboard consumes `loadResults()` from `web/lib/results.ts`; use a clearly labeled unavailable/demo state until valid real results exist.

- [ ] Add a fixture for unavailable data and unit tests asserting null values remain null and invalid schema is rejected.
- [ ] Run the test and confirm it fails because the results loader/schema is absent.
- [ ] Implement typed schema validation and loader; render a premium, responsive dashboard with forecast summary, history chart, model metrics, source/update metadata, and clear unavailable state.
- [ ] Run `cd web && npm test` and `npm run build`; expect tests/build to pass.

### Task 2: Python pipeline contracts and safe data preparation

**Files:**
- Create: `pipeline/pyproject.toml`, `pipeline/README.md`
- Create: `pipeline/pm25_pipeline/__init__.py`, `pipeline/pm25_pipeline/schema.py`, `pipeline/pm25_pipeline/features.py`, `pipeline/pm25_pipeline/sources/openaq.py`, `pipeline/pm25_pipeline/run.py`
- Create: `pipeline/tests/test_schema.py`, `pipeline/tests/test_features.py`, `pipeline/tests/test_split.py`

**Interfaces:** `build_result(payload: dict) -> dict` validates/normalizes result JSON; `make_hourly_features(frame) -> frame` creates only past-derived features; `chronological_split(frame, ...)` separates timestamps without shuffling; source adapter exposes `fetch_observations(...)` and returns normalized timestamp, station, PM2.5, coordinates, units, source fields.

- [ ] Write tests for result schema, missing measurements, t+1 target alignment, temporal gaps, and non-overlapping chronological splits.
- [ ] Run `cd pipeline && python -m pytest`; confirm expected failures before implementation.
- [ ] Implement validation, OpenAQ adapter boundary and feature/target construction; do not invent records or silently fill missing values.
- [ ] Run `cd pipeline && python -m pytest`; expect all tests to pass.

### Task 3: Spark processing and PyTorch evaluation

**Files:**
- Create: `pipeline/pm25_pipeline/spark_job.py`, `pipeline/pm25_pipeline/models.py`
- Create: `pipeline/tests/test_spark_job.py`, `pipeline/tests/test_models.py`

**Interfaces:** `process_observations(spark, observations)` returns a cleaned/aggregated Spark DataFrame; `evaluate_models(frame, ...)` compares last-value baseline, Spark GBT, and PyTorch LSTM only when enough continuous training windows exist, returning metrics and eligible forecast rows. Use MAE and RMSE and record sample counts/time range.

- [ ] Write small local Spark tests for aggregation/counts and tests that LSTM is skipped with an explicit reason when windows are insufficient.
- [ ] Run focused tests and confirm failure before implementation.
- [ ] Implement Spark local processing and time-ordered evaluation; train LSTM only on valid contiguous windows and make artifacts optional/ephemeral.
- [ ] Run all Python tests, including local Spark tests; expect them to pass.

### Task 4: JSON publication and hourly workflow

**Files:**
- Create: `.github/workflows/hourly-pipeline.yml`
- Create: `pipeline/pm25_pipeline/publish.py`
- Modify: `pipeline/README.md`, `web/lib/results.ts`

**Interfaces:** Pipeline CLI writes a schema-versioned compact JSON atomically to `web/public/results/latest.json`; failed source/pipeline/validation must not replace the last known-good result or claim a fresh timestamp.

- [ ] Test atomic output and invalid-payload rejection using a temporary directory.
- [ ] Implement hourly cron plus `workflow_dispatch`, Python setup/dependency caching, concurrency cancellation, run pipeline, validate output, and commit/publish only a changed valid JSON result using workflow permissions.
- [ ] Run local pipeline checks and inspect workflow YAML for expected cron, dispatch, concurrency, and least-privilege write permission.

### Task 5: Deployment and reproducibility documentation

**Files:**
- Modify: root `README.md`
- Create: `.gitignore`, `.env.example`

- [ ] Document repository structure, local web/pipeline commands, prerequisites including Java for Spark, Vercel project root `web`, GitHub Actions schedule limitations, source credentials if confirmed required, and truthful demo/data limitations.
- [ ] Run the complete web test/build and Python test suite; verify no secrets or large artifacts are tracked.
- [ ] Confirm `git status` contains only intended project files and summarize any execution limitations accurately.
