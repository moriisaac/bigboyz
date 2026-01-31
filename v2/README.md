# Version 2: Scalable Multi-Tenant Trading Platform

## Architecture

Version 2 transforms the single-instance trading system into a fully centralized SaaS platform with:
- **Centralized server** managing all clients and MT5 connections
- **No client installation** - clients access via web dashboard only
- Multi-tenant database
- Admin and client dashboards
- Automated log management
- All trading logic runs on server

See [CENTRALIZED_ARCHITECTURE.md](CENTRALIZED_ARCHITECTURE.md) for details.

## Setup

### Prerequisites

- PostgreSQL 15+
- Python 3.10+
- Docker and Docker Compose (optional)

### Database Setup

1. Create PostgreSQL database:
```bash
createdb huggingtrade
```

2. Initialize database:
```bash
cd v2
python scripts/setup_db.py
```

### Server Setup

**Important**: Server must have MT5 terminal installed!

1. Install MetaTrader 5 terminal on server
   - Can run headless (no GUI needed)
   - One terminal can handle multiple accounts from same broker

2. Install Python dependencies:
```bash
cd v2/server
pip install -r requirements.txt
```

3. Set environment variables:
```bash
export DATABASE_URL=postgresql://user:password@localhost:5432/huggingtrade
export SECRET_KEY=your-secret-key-here
```

4. Copy model files:
```bash
cp ../cpu_model.pth .
cp ../dataset_params.pt .
```

5. Run server:
```bash
python -m server.app
```

### Docker Setup

1. Build and run:
```bash
cd v2/docker
docker-compose up -d
```

2. Initialize database:
```bash
docker-compose exec server python scripts/setup_db.py
```

### Client Setup (Web Dashboard Only)

**No installation required!** Clients simply:

1. Open web browser
2. Navigate to server URL
3. Sign up / Login
4. Configure MT5 credentials in dashboard
5. Configure trading parameters
6. Click "Start Trading"

All MT5 connections and trading logic run on the server.

## Log Cleanup

Set up cronjob for automated log cleanup:

```bash
# Edit crontab
crontab -e

# Add daily cleanup at 2 AM
0 2 * * * /path/to/v2/scripts/cleanup_logs.py --archive-days 30 --delete-days 90
```

## API Endpoints

### Authentication
- `POST /api/v1/auth/login` - Login
- `POST /api/v1/auth/register` - Register (admin only)

### Trading
- `GET /api/v1/trading/status` - Get trading status
- `POST /api/v1/trading/start` - Start trading
- `POST /api/v1/trading/stop` - Stop trading
- `GET /api/v1/trading/config` - Get config
- `PUT /api/v1/trading/config` - Update config

### Client
- `GET /api/v1/trades` - Get trade history
- `GET /api/v1/predictions` - Get predictions
- `GET /api/v1/logs` - Get logs
- `GET /api/v1/stats` - Get statistics

### MT5
- `GET /api/v1/mt5/account` - Get account info
- `GET /api/v1/mt5/positions` - Get open positions

### Admin
- `GET /api/v1/admin/clients` - List clients
- `GET /api/v1/admin/stats` - System statistics
- `GET /api/v1/admin/clients/<id>/config` - Get client config
- `POST /api/v1/admin/clients/<id>/config` - Update client config
- `DELETE /api/v1/admin/clients/<id>` - Deactivate client
- `GET /api/v1/admin/logs` - System logs

## Default Credentials

- Admin: `admin` / `admin123` (CHANGE IN PRODUCTION!)

## Notes

- Model files (`cpu_model.pth`, `dataset_params.pt`) must be in the server directory
- Agent requires MT5 terminal to be installed and logged in on client VPS
- All timestamps are in UTC
- Logs are archived after 30 days, deleted after 90 days





