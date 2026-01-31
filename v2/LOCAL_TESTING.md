# Local Testing Guide

## Do I need MT5 installed? Mac or Windows VPS?

**Yes — for real MT5 connection and trading you need MT5 on Windows.**  
The MetaTrader5 **Python package is Windows-only** (no Mac/Linux wheels on PyPI). The **MT5 terminal** also runs natively on Windows; on Mac it runs via Wine and is not supported by the Python library. So:

- **Local full test (with live MT5):** Use **Windows** (your PC or a Windows VPS). Install the MT5 terminal and Python there; run the app on the same machine.
- **Mac:** You can run the **app without MT5** (auth, DB, dashboards; MT5 features show "not connected"). For full MT5 testing from a Mac, use a **Windows VM** or a **Windows VPS** and open the app in your browser.

## Do I need MT5 installed? Mac vs Windows (details)

### Short answer

- **Full testing (including live MT5 and trading):** You need **Windows** (or a Windows VPS).  
  On that machine you need:
  1. **MetaTrader 5 terminal** installed and logged in to your broker.
  2. **Python** running on the same Windows machine (the official `MetaTrader5` package is Windows-only).

- **Mac:** The official **MetaTrader5 Python package is Windows-only**.  
  On Mac you can:
  - Test the **rest of the app** (Flask, DB, dashboards, auth) **without** MT5 (see “Testing on Mac without MT5” below), or
  - Use a **Windows VM** on your Mac and run the full stack inside the VM.

- **Production / VPS:** For a server that runs MT5 and your app together, use a **Windows VPS** (easiest).  
  Alternatively you can use a **Linux VPS** with a bridge (e.g. `mt5linux` / `pymt5linux`), but that’s more involved.

---

## Option A: Full local test (Windows)

Use this when you want to test **everything**, including MT5 connection and trading.

### Requirements

- **OS:** Windows (same machine for MT5 terminal and Python).
- **Installed:**
  - MetaTrader 5 terminal (from your broker or [metatrader5.com](https://www.metatrader5.com)).
  - Python 3.10+.
  - PostgreSQL.

### Steps

1. **Install and run MT5**
   - Install MetaTrader 5.
   - Log in with your broker account (or leave it logged in so the app can use it).

2. **PostgreSQL**
   ```bash
   # Create DB (adjust user/password as needed)
   createdb huggingtrade
   # Or: psql -U postgres -c "CREATE DATABASE huggingtrade;"
   ```

3. **Project and venv**
   ```bash
   cd path\to\BIGBOYZ\v2\server
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```

4. **Model files**
   ```bash
   # From v2\server
   copy ..\..\cpu_model.pth .
   copy ..\..\dataset_params.pt .
   ```

5. **Environment**
   ```bash
   set DATABASE_URL=postgresql://postgres:postgres@localhost:5432/huggingtrade
   set SECRET_KEY=your-secret-key-here
   set PORT=5000
   ```

6. **Init DB**
   ```bash
   cd path\to\BIGBOYZ\v2
   python scripts\setup_db.py
   ```

7. **Run server**
   ```bash
   cd path\to\BIGBOYZ\v2\server
   python -m server.app
   ```

8. **Test in browser**
   - Open: `http://localhost:5000`
   - Login: `admin` / `admin123`
   - Create a client (or use admin) and set **MT5 credentials** in config (account, password, server, symbol).
   - Start trading and confirm MT5 connects and runs.

---

## Option B: Testing on Mac (without MT5)

On **Mac**, `pip install MetaTrader5` is not supported (no Mac wheel). You can still run and test the **web app, database, and dashboards** by making MT5 optional.

### 1. Use a requirements file without MetaTrader5

Create `v2/server/requirements-mac-no-mt5.txt` (or install manually without `MetaTrader5`):

```text
# Same as requirements.txt but REMOVE or comment out: MetaTrader5
flask==2.3.3
flask-compress==1.14
flask-cors==4.0.0
sqlalchemy==2.0.23
psycopg2-binary==2.9.9
pyjwt==2.8.0
pandas==2.1.1
numpy==1.24.3
scipy==1.11.3
torch==2.1.0
pytorch-lightning==2.1.0
pytorch-forecasting==1.0.3
talib==0.4.28
python-dotenv==1.0.0
# MetaTrader5  # not on Mac - skip
```

Install:

```bash
cd v2/server
python3 -m venv venv
source venv/bin/activate
pip install -r requirements-mac-no-mt5.txt
```

### 2. Run the server

The app treats MT5 as optional: if `MetaTrader5` is not installed, imports are caught and `mt5` is set to `None`. The server still starts; MT5 features return "not connected". Same steps as Windows: set `DATABASE_URL`, run `python3 scripts/setup_db.py` from `v2`, then start the server from `v2/server` with `python3 -m server.app`.

### 3. What you can test on Mac

- Auth (login, JWT).
- DB (users, config, sessions).
- Client and admin dashboards.
- API endpoints that don’t call MT5.
- Config CRUD and “start/stop” (they will fail or no-op when MT5 is not actually there).

You **cannot** on Mac:

- Install the official `MetaTrader5` package.
- Connect to a real MT5 terminal or execute real trades from that Mac.

---

## Option C: Full test on Mac via Windows VM

If you want the **full** stack on your Mac:

1. Install a **Windows VM** (e.g. Parallels, VMware, UTM).
2. Inside the VM: install MT5 terminal, Python, PostgreSQL.
3. Follow **Option A** inside the Windows VM.
4. From your Mac browser, open `http://<VM-IP>:5000` (or use port forwarding) to use the app.

---

## Summary: where MT5 is needed

| Scenario              | MT5 terminal | MT5 Python package | Recommended OS        |
|-----------------------|--------------|--------------------|------------------------|
| Local full test       | Yes          | Yes                | **Windows**            |
| Mac – app only        | No           | No (optional import) | Mac                    |
| Mac – full (via VM)   | Yes (in VM)  | Yes (in VM)        | Windows inside VM      |
| Production / VPS      | Yes          | Yes                | **Windows VPS** (or Linux + mt5linux) |

So: **for full local testing with real MT5, you need MT5 (and the MetaTrader5 package) on Windows — either your laptop or a Windows VPS.** On Mac you can test everything except the real MT5/trading part, or run the full stack in a Windows VM.
