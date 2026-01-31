# Secrets incident – 2026-01-31

**What was detected:** A "Generic Password" (MT5 and app secrets) was found in the repo.

**What was fixed in the codebase:**
- **`config.py`** – MT5 password and server replaced with placeholders (`YOUR_MT5_PASSWORD`, `YourBroker-Server`, account `0`).
- **`tra.py`** – Default config fallback: same placeholders (no real MT5 credentials).
- **`app.py`** – `SECRET_KEY` and login secret now read from environment variables (`SECRET_KEY`, `LOGIN_SECRET`) with safe defaults for production.

**What you should do:**

1. **Rotate the exposed MT5 password**
   - In MetaTrader 5 / your broker: change the account password.
   - Update your local `config.json` (or env) with the new password.  
   `config.json` is in `.gitignore` and is not pushed to GitHub.

2. **Set environment variables (v1 app, optional but recommended)**
   - `SECRET_KEY` – e.g. `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`
   - `LOGIN_SECRET` – your dashboard login secret (replace the previous hardcoded value).

3. **If you already pushed to GitHub**
   - The old password may exist in history. Rotating the MT5 password (step 1) makes that history harmless.
   - To remove it from history you would need to rewrite history (e.g. `git filter-branch` or BFG); only do that if you understand the impact and coordinate with anyone who has cloned the repo.

**Going forward:** Keep real credentials only in `config.json` (local, gitignored) or environment variables, not in committed files.
