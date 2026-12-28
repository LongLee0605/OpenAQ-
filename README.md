# Hanoi PM2.5 hourly dashboard

A course project dashboard for hourly PM2.5 monitoring and next-hour forecasting in Hanoi. The frontend is Next.js + Tailwind and can be deployed to Vercel. Python uses Apache Spark local mode for processing and PyTorch for an LSTM model. GitHub Actions runs batch jobs; Spark/PyTorch do not run inside Vercel.

## Repository map

- `web/` — static-export Next.js dashboard; reads `web/public/results/latest.json`.
- `pipeline/` — OpenAQ adapter, Spark processing, baseline/GBT/LSTM evaluation, JSON publisher and Python tests.
- `.github/workflows/` — hourly inference and separate weekly/manual model training.
- `docs/superpowers/specs/` — approved design.
- `docs/superpowers/plans/` — implementation plan.

## Local setup

Requirements: Node.js 22.12+; Python 3.11; Java 17 for PySpark.

```bash
cd web
npm install
npm run dev
```

In another terminal from the repository root:

```bash
python -m pip install -e "./pipeline[test]"
python -m pytest pipeline/tests -q
```

To run model training or inference, set `OPENAQ_API_KEY` in your shell (never commit it):

```bash
python -m pm25_pipeline.run --train --artifact-dir artifacts --output web/public/results/latest.json
python -m pm25_pipeline.run --artifact-dir artifacts --output web/public/results/latest.json
```

The default JSON is an explicit unavailable state; no fabricated readings are included. Forecasting requires OpenAQ data and an existing trained artifact. LSTM inference requires 24 continuous hourly values at a station. A failed batch preserves the previous valid forecast and labels it stale.

## Deploy

1. Push the repository to GitHub.
2. In Vercel, import the repository and set the project root directory to `web`. Vercel builds the static Next.js export.
3. Create a free OpenAQ API key. In GitHub repository settings, add it as secret `OPENAQ_API_KEY`.
4. Create a Vercel Deploy Hook and add its URL as `VERCEL_DEPLOY_HOOK` in GitHub repository secrets.
5. Run the `Train PM2.5 model` workflow manually once. It needs sufficient contiguous observations to create `lstm.pt`; its model artifact is retained for 14 days.
6. Run `Hourly PM2.5 pipeline` manually to test the first inference. Then the hourly schedule updates the JSON and triggers a Vercel deployment.

GitHub Actions scheduled runs may be delayed, and free quotas/resources can change. OpenAQ API v3 needs an API key and rate limits requests. Its public S3 archive requires no AWS key but is delayed by about 72 hours and is not a substitute for hourly updates. Do not claim the system is reliably real-time. No actual station count, coverage, or model accuracy is asserted until a successful data run.

## Checks

```bash
npm run build --prefix web
npm run lint --prefix web
npm run test --prefix web
python -m pytest pipeline/tests -q
```
