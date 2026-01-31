# Push to GitHub (for Windows testing)

Initial commit is done. To push so you can clone and run on Windows:

1. **Create a new repo on GitHub**
   - Go to https://github.com/new
   - Name it (e.g. `BIGBOYZ` or `mt5-trading-v2`)
   - Leave "Add a README" **unchecked** (you already have one)
   - Create repository

2. **Add remote and push** (replace `YOUR_USERNAME` and `YOUR_REPO` with your GitHub username and repo name):

   ```bash
   cd /path/to/BIGBOYZ
   git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
   git push -u origin main
   ```

   If your repo uses SSH:
   ```bash
   git remote add origin git@github.com:YOUR_USERNAME/YOUR_REPO.git
   git push -u origin main
   ```

3. **On Windows**
   - Clone: `git clone https://github.com/YOUR_USERNAME/YOUR_REPO.git`
   - Follow `v2/QUICKSTART.md` and `v2/LOCAL_TESTING.md` for full MT5 testing (Python + MetaTrader5 on Windows).
