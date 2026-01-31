# Fully Centralized SaaS Architecture

## Overview

This architecture eliminates the need for client-side installation. All MT5 connections and trading logic run on the central server. Clients only need to:
1. Sign up via web dashboard
2. Configure their MT5 credentials
3. Start trading

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Central Server                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐    │
│  │  Flask API   │  │   Database   │  │  Model       │    │
│  │  (REST)      │  │  (PostgreSQL)│  │  Inference   │    │
│  └──────────────┘  └──────────────┘  └──────────────┘    │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐    │
│  │  MT5         │  │  Trading    │  │  Admin/      │    │
│  │  Manager     │  │  Runners    │  │  Client      │    │
│  │  (Per User)  │  │  (Per User) │  │  Dashboards  │    │
│  └──────────────┘  └──────────────┘  └──────────────┘    │
└─────────────────────────────────────────────────────────────┘
                          ↕ HTTPS
┌─────────────────────────────────────────────────────────────┐
│                    Client Browser                            │
│  ┌──────────────┐                                           │
│  │  Web         │                                           │
│  │  Dashboard   │                                           │
│  └──────────────┘                                           │
└─────────────────────────────────────────────────────────────┘
```

## Key Components

### 1. MT5 Connection Manager (`services/mt5_manager.py`)
- Manages all MT5 connections centrally
- One connection per client
- Auto-reconnect on failure
- Thread-safe connection pooling

### 2. Trading Runner (`services/trading_runner.py`)
- Runs trading loop for each client
- Separate thread per client
- Uses centralized MT5 connections
- Handles all trading logic

### 3. No Client Installation Required
- Clients access via web browser only
- All MT5 connections on server
- All trading logic on server
- Simple signup and configuration

## Setup Requirements

### Server Requirements

1. **MT5 Terminal Installation**
   - Install MetaTrader 5 terminal on server
   - Can run headless (no GUI needed)
   - One terminal can handle multiple accounts (same broker)

2. **For Multiple Brokers**
   - Option A: Install multiple MT5 terminals (one per broker)
   - Option B: Use MT5 WebAPI if available
   - Option C: Run MT5 terminals on separate servers

### Client Onboarding

1. Client signs up via web dashboard
2. Client enters MT5 credentials (account, password, server)
3. System validates credentials
4. Client configures trading parameters
5. Client clicks "Start Trading"
6. System manages everything automatically

## Benefits

✅ **Zero Client Installation** - Just web browser access
✅ **Centralized Management** - All clients in one place
✅ **Easy Updates** - Update server, all clients benefit
✅ **Better Security** - Credentials stored securely on server
✅ **Scalable** - Can handle 300+ clients
✅ **Monitoring** - Admin sees all activity
✅ **Resource Efficient** - Shared infrastructure

## Limitations

⚠️ **MT5 Terminal Required** - Server must have MT5 terminal installed
⚠️ **Broker Limitations** - Some brokers may limit concurrent connections
⚠️ **Network Dependency** - Server must have stable connection to MT5 servers

## Migration from Agent-Based

If you have existing clients using agents:
1. They can continue using agents (backward compatible)
2. Or migrate to centralized (remove agent, use web dashboard)
3. Both approaches can coexist

## Deployment

### Server Setup

1. Install MT5 terminal on server
2. Install Python dependencies
3. Set up PostgreSQL database
4. Configure environment variables
5. Start server

### Client Setup

1. Open web browser
2. Go to server URL
3. Sign up / Login
4. Configure MT5 credentials
5. Start trading

That's it! No installation needed.

