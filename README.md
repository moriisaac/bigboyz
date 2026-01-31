# HuggingTrade

Algorithmic trading system for MetaTrader 5 (MT5) with ML predictions (Temporal Fusion Transformer).

- **Version 1** (root): Single-instance app — `app.py`, `tra.py`, etc. Do not modify.
- **Version 2** (`v2/`): Scalable multi-tenant SaaS — centralized server, web dashboards, no client installation.

## Quick start (Windows full testing – v2)

1. Clone this repo on **Windows** (MT5 Python package is Windows-only).
2. Install **MetaTrader 5** terminal and log in to your broker.
3. Install **PostgreSQL**, create database `huggingtrade`.
4. Copy model files into `v2/server/` (not in repo):
   - `cpu_model.pth`
   - `dataset_params.pt`
   (Generate these with v1 training, or use your existing files.)
5. See **v2/README.md** and **v2/LOCAL_TESTING.md** for full setup and run instructions.

## Model files (not in Git)

`cpu_model.pth` and `dataset_params.pt` are excluded from the repo (size/sensitivity). After cloning on Windows, copy them into `v2/server/` from your training output or backup.

## Docs

- **v2/README.md** — v2 setup and architecture
- **v2/LOCAL_TESTING.md** — Local testing (Mac vs Windows, MT5 requirements)
- **v2/QUICKSTART.md** — Quick setup
- **v2/DEPLOYMENT_GUIDE.md** — Production deployment
