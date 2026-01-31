# Quick Start Guide - Version 2

## Prerequisites

1. **PostgreSQL** installed and running
2. **MT5 Terminal** installed on server (for MT5 connections)
3. **Python 3.10+**
4. Model files: `cpu_model.pth` and `dataset_params.pt`

## Setup Steps

### 1. Database Setup

```bash
# Create database
createdb huggingtrade

# Or with PostgreSQL user
sudo -u postgres createdb huggingtrade
```

### 2. Copy Model Files

```bash
cd v2/server
cp ../../cpu_model.pth .
cp ../../dataset_params.pt .
```

### 3. Install Dependencies

```bash
cd v2/server
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
export DATABASE_URL=postgresql://user:password@localhost:5432/huggingtrade
export SECRET_KEY=your-secret-key-here
export PORT=5000
```

### 5. Initialize Database

```bash
cd v2
python3 scripts/setup_db.py
```

### 6. Start Server

```bash
cd v2
./start_server.sh

# Or manually:
cd v2/server
python3 -m server.app
```

## Client Onboarding

1. Open browser: `http://your-server:5000`
2. Click "Sign Up" (or use admin/admin123 for admin)
3. Login
4. Go to Settings/Config
5. Enter MT5 credentials:
   - MT5 Account
   - MT5 Password
   - MT5 Server
   - Symbol (e.g., XAUUSDm)
6. Configure trading parameters
7. Click "Start Trading"

## Admin Access

- URL: `http://your-server:5000/admin`
- Default: `admin` / `admin123` (CHANGE IN PRODUCTION!)

## API Usage

### Login
```bash
curl -X POST http://localhost:5000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'
```

### Get Trading Status
```bash
curl http://localhost:5000/api/v1/trading/status \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Start Trading
```bash
curl -X POST http://localhost:5000/api/v1/trading/start \
  -H "Authorization: Bearer YOUR_TOKEN"
```

## Troubleshooting

### MT5 Connection Issues
- Ensure MT5 terminal is installed and can connect to broker
- Check MT5 credentials are correct
- Verify symbol is available on broker

### Database Issues
- Check PostgreSQL is running: `sudo systemctl status postgresql`
- Verify database exists: `psql -l | grep huggingtrade`
- Check connection string in DATABASE_URL

### Model File Issues
- Ensure `cpu_model.pth` and `dataset_params.pt` are in `v2/server/` directory
- Check file permissions

### Import Errors
- Ensure you're running from correct directory
- Check PYTHONPATH includes server directory
- Verify all dependencies installed

## Next Steps

1. Set up log cleanup cronjob (see DEPLOYMENT_GUIDE.md)
2. Configure HTTPS with Nginx
3. Set up systemd service for auto-start
4. Change default admin password
5. Configure firewall rules

