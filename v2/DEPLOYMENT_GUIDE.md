# Deployment Guide - Fully Centralized SaaS

## Server Requirements

### Hardware
- CPU: 4+ cores recommended
- RAM: 8GB+ recommended (more for 300+ clients)
- Storage: 50GB+ for logs and archives
- Network: Stable connection to MT5 broker servers

### Software
- Linux (Ubuntu 20.04+ recommended)
- Python 3.10+
- PostgreSQL 15+
- MetaTrader 5 Terminal (installed on server)

## Step-by-Step Deployment

### 1. Install MT5 Terminal

```bash
# Download MT5 terminal for Linux
wget https://download.mql5.com/cdn/web/metaquotes.software.corp/mt5/mt5setup.sh
chmod +x mt5setup.sh
./mt5setup.sh

# Or install via package manager if available
# Note: MT5 terminal must be running (can be headless)
```

### 2. Install PostgreSQL

```bash
sudo apt update
sudo apt install postgresql postgresql-contrib
sudo systemctl start postgresql
sudo systemctl enable postgresql

# Create database
sudo -u postgres createdb huggingtrade
sudo -u postgres createuser huggingtrade_user
sudo -u postgres psql -c "ALTER USER huggingtrade_user WITH PASSWORD 'your_password';"
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE huggingtrade TO huggingtrade_user;"
```

### 3. Install Python Dependencies

```bash
cd /path/to/v2/server
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
# Create .env file
cat > .env << EOF
DATABASE_URL=postgresql://huggingtrade_user:your_password@localhost:5432/huggingtrade
SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')
PORT=5000
DEBUG=False
EOF
```

### 5. Copy Model Files

```bash
cp /path/to/cpu_model.pth /path/to/v2/server/
cp /path/to/dataset_params.pt /path/to/v2/server/
```

### 6. Initialize Database

```bash
cd /path/to/v2
python3 scripts/setup_db.py
```

### 7. Set Up Log Cleanup Cronjob

```bash
# Edit crontab
crontab -e

# Add this line (runs daily at 2 AM)
0 2 * * * cd /path/to/v2 && /path/to/venv/bin/python scripts/cleanup_logs.py --archive-days 30 --delete-days 90
```

### 8. Create Systemd Service

```bash
sudo nano /etc/systemd/system/huggingtrade.service
```

```ini
[Unit]
Description=HuggingTrade Server
After=network.target postgresql.service

[Service]
Type=simple
User=your-user
WorkingDirectory=/path/to/v2/server
Environment="PATH=/path/to/v2/server/venv/bin"
ExecStart=/path/to/v2/server/venv/bin/python -m server.app
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable huggingtrade
sudo systemctl start huggingtrade
sudo systemctl status huggingtrade
```

### 9. Set Up Reverse Proxy (Nginx)

```bash
sudo apt install nginx
sudo nano /etc/nginx/sites-available/huggingtrade
```

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/huggingtrade /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

### 10. Set Up SSL (Let's Encrypt)

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

## Client Onboarding

### For Clients

1. **Sign Up**
   - Go to `https://your-domain.com`
   - Click "Sign Up"
   - Enter email, username, password

2. **Configure MT5 Credentials**
   - Login to dashboard
   - Go to Settings
   - Enter MT5 account, password, server
   - System validates credentials automatically

3. **Configure Trading Parameters**
   - Set lot sizes, stop loss, take profit
   - Configure thresholds and sensitivities
   - Save configuration

4. **Start Trading**
   - Click "Start Trading" button
   - System connects to MT5 and starts trading loop
   - Monitor via dashboard

### For Admins

1. **Access Admin Dashboard**
   - Login with admin credentials
   - Go to `/admin`

2. **Manage Clients**
   - View all clients
   - Monitor trading activity
   - Update client configurations
   - Deactivate clients if needed

## Monitoring

### Check Server Status

```bash
# Check service
sudo systemctl status huggingtrade

# Check logs
sudo journalctl -u huggingtrade -f

# Check database
sudo -u postgres psql -d huggingtrade -c "SELECT COUNT(*) FROM users;"
```

### Check MT5 Connections

```bash
# Check if MT5 terminal is running
ps aux | grep terminal64

# Check connections in application logs
tail -f /var/log/huggingtrade/app.log | grep "MT5"
```

## Scaling for 300+ Clients

### Database Optimization

```sql
-- Add indexes for performance
CREATE INDEX idx_trades_user_id ON trades(user_id);
CREATE INDEX idx_predictions_user_id ON predictions(user_id);
CREATE INDEX idx_system_logs_user_id ON system_logs(user_id);
CREATE INDEX idx_trades_opened_at ON trades(opened_at);
```

### Resource Management

- **MT5 Connections**: One MT5 terminal can handle multiple accounts from same broker
- **Threading**: Each client gets own trading thread (manage with thread pool if needed)
- **Database**: Use connection pooling, consider read replicas
- **Logs**: Regular cleanup prevents disk exhaustion

### Horizontal Scaling (Future)

- Run multiple server instances behind load balancer
- Use Redis for session management
- Use message queue for trading commands
- Separate MT5 connection servers

## Troubleshooting

### MT5 Connection Issues

```bash
# Check MT5 terminal is running
ps aux | grep terminal64

# Check MT5 logs
tail -f ~/.wine/drive_c/Program\ Files/MetaTrader\ 5/logs/*.log

# Restart MT5 terminal
pkill terminal64
# Then restart via your method
```

### Database Issues

```bash
# Check PostgreSQL status
sudo systemctl status postgresql

# Check connections
sudo -u postgres psql -d huggingtrade -c "SELECT count(*) FROM pg_stat_activity;"

# Vacuum database
sudo -u postgres psql -d huggingtrade -c "VACUUM ANALYZE;"
```

### Application Issues

```bash
# Check application logs
sudo journalctl -u huggingtrade -n 100

# Restart service
sudo systemctl restart huggingtrade

# Check Python processes
ps aux | grep python
```

## Security Checklist

- [ ] Change default admin password
- [ ] Use strong SECRET_KEY
- [ ] Enable HTTPS (SSL)
- [ ] Set up firewall rules
- [ ] Encrypt database connections
- [ ] Use environment variables for secrets
- [ ] Regular security updates
- [ ] Monitor for suspicious activity
- [ ] Backup database regularly
- [ ] Secure MT5 credentials storage

## Backup Strategy

```bash
# Database backup script
#!/bin/bash
DATE=$(date +%Y%m%d_%H%M%S)
pg_dump -U huggingtrade_user huggingtrade > /backups/huggingtrade_$DATE.sql
gzip /backups/huggingtrade_$DATE.sql

# Keep last 30 days
find /backups -name "huggingtrade_*.sql.gz" -mtime +30 -delete
```

## Performance Tuning

- Adjust PostgreSQL `shared_buffers` and `work_mem`
- Use connection pooling (SQLAlchemy pool)
- Monitor slow queries
- Optimize database indexes
- Use caching for frequently accessed data
- Consider Redis for session storage

