# app.py (Unchanged: ROC sensitivities already supported; tra.py timestamp fix resolves invalid date parsing.)
from flask import Flask, render_template, redirect, url_for, jsonify, request, flash, g, get_flashed_messages, session, make_response
from flask_compress import Compress
from functools import wraps
from werkzeug.utils import secure_filename
import tra # Import your modified tra.py
import MetaTrader5 as mt5 # Import for validation
from collections import defaultdict
import time
import os
import atexit # New: For clean shutdown on app exit
from flask import send_from_directory
import hashlib # For ETag
import json # For json.dumps in ETag calculation
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'change-me-in-production')
Compress(app) # Auto-gzip HTML/JS/CSS for 70-80% size reduction & speed
# Updated: In-memory rate limiter (per IP, 60 reqs/min on /live for real-time)
@app.before_request
def rate_limit():
    if request.endpoint in ['live', 'history', 'logs', 'predictions']:
        ip = request.remote_addr
        if not hasattr(g, 'requests'):
            g.requests = defaultdict(list)
        recent = [t for t in g.requests[ip] if time.time() - t < 60]
        if len(recent) > 60: # Increased for polling (1s intervals)
            return jsonify({'error': 'Rate limited—try again in 1min'}), 429
        g.requests[ip].append(time.time())
# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('authenticated'):
            if request.endpoint in ['live', 'history', 'logs', 'predictions', 'config']:
                return jsonify({'error': 'Not authenticated. Please log in.'}), 401
            flash('Please log in to access the dashboard.', 'error')
            return redirect(url_for('login'))
        login_time = session.get('login_time', 0)
        if time.time() - login_time > 3600: # 1 hour
            session.pop('authenticated', None)
            session.pop('login_time', None)
            if request.endpoint in ['live', 'history', 'logs', 'predictions', 'config']:
                return jsonify({'error': 'Session expired. Please log in again.', 'traceback': ''}), 401
            flash('Session expired. Please log in again.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function
# Serve logo.jpg as favicon from root dir
@app.route('/logo.jpg')
def logo():
    if os.path.exists('logo.jpg'):
        return send_from_directory('.', 'logo.jpg', mimetype='image/jpeg')
    return '', 404
@app.route('/')
def index():
    return redirect(url_for('login'))
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        secret_code = request.form.get('secret_code', '').strip()
        if secret_code and secret_code == os.environ.get('LOGIN_SECRET', 'change-me-in-production'):
            session['authenticated'] = True
            session['login_time'] = time.time()
            flash('Access granted. Welcome to the dashboard.', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid secret code. Please try again.', 'error')
    # Render login with flashes
    flashed_messages = [{'message': msg[1], 'category': msg[0]} for msg in get_flashed_messages(with_categories=True)]
    return render_template('login.html', flashed_messages=flashed_messages)
@app.route('/logout')
def logout():
    session.pop('authenticated', None)
    session.pop('login_time', None)
    flash('Logged out successfully.', 'success')
    return redirect(url_for('login'))
# No caching—fetch fresh data each time for real-time updates
def get_account_info():
    return tra.get_account_info()
def get_open_trades():
    return tra.get_open_trades()
def get_closed_trades(page=1):
    return tra.get_closed_trades(page=page)
@app.route('/dashboard')
@login_required
def dashboard():
    # Initial data fetch (for any server-side render needs, though JS overrides)
    account = get_account_info()
    current_config = tra.load_config()
    status = "Running" if tra.is_running else "Stopped"
    open_trades = get_open_trades()
    closed_trades = get_closed_trades()
    # Pass flashes to template for JS display
    flashed_messages = [{'message': msg[1], 'category': msg[0]} for msg in get_flashed_messages(with_categories=True)]
    return render_template('dashboard.html', status=status, account=account, config=current_config,
                           open_trades=open_trades, closed_trades=closed_trades, flashed_messages=flashed_messages)
@app.route('/start')
@login_required
def start():
    tra.start_trading()
    flash("Trading started successfully!", "success")
    return redirect(url_for('dashboard'))
@app.route('/stop')
@login_required
def stop():
    open_trades = tra.get_open_trades()
    tra.stop_trading()
    if not open_trades.get('error') and len(open_trades.get('trades', [])) > 0:
        flash("Trading stopped. Open positions remain active for safety—manually close if needed.", "warning")
    else:
        flash("Trading stopped successfully!", "success")
    return redirect(url_for('dashboard'))
@app.route('/update_credentials', methods=['POST'])
@login_required
def update_credentials():
    current_config = tra.load_config()
    new_config = current_config.copy()
    errors = []
    # Log received form data (sanitized for security) - uses tra.captured_print for dashboard logs
    received = {k: v[:4] + '...' if k == 'password' else v for k, v in request.form.items() if v.strip()}
    tra.captured_print(f"Received update request: {received}")
    # Mapping: form_key -> (config_key, parser, default)
    fields = {
        'symbol': ('SYMBOL', str, current_config.get('SYMBOL', 'XAUUSDm')),
        'account': ('MT5_ACCOUNT', int, current_config.get('MT5_ACCOUNT', 0)),
        'password': ('MT5_PASSWORD', str, current_config.get('MT5_PASSWORD', '')),
        'server': ('MT5_SERVER', str, current_config.get('MT5_SERVER', ''))
    }
    updated_count = 0
    for form_key, (config_key, parser, default) in fields.items():
        val = request.form.get(form_key)
        if val and val.strip(): # Only update if provided and non-blank
            try:
                new_config[config_key] = parser(val)
                updated_count += 1
            except ValueError:
                errors.append(f"Invalid value for {config_key}: {val}")
    if errors:
        tra.captured_print(f"Update errors: {'; '.join(errors)}")
        flash("; ".join(errors) + ". Unchanged fields kept as-is.", "error")
    # Temporarily stop trading if running to avoid connection conflicts during update
    was_running = tra.is_running
    if was_running:
        tra.stop_trading()
        tra.captured_print("Temporarily stopped trading for credentials update")
    # Shutdown current connection for testing
    mt5.shutdown()
    success = False
    if updated_count > 0:
        # Test new credentials
        test_account = new_config['MT5_ACCOUNT']
        test_password = new_config['MT5_PASSWORD']
        test_server = new_config['MT5_SERVER']
        tra.captured_print(f"Testing MT5 init: Account={test_account}, Server={test_server} (password masked)")
        success = mt5.initialize(login=test_account, server=test_server, password=test_password)
        if success:
            # Quick balance check for 0-balance log
            info = mt5.account_info()
            balance = info.balance if info else 0.0
            mt5.shutdown() # Close test connection
            if balance == 0:
                tra.captured_print("Test successful, but account balance is 0. Trading may skip orders until funded.")
            else:
                tra.captured_print("Test successful - credentials valid.")
            tra.update_config(new_config)
            # Re-init main connection post-update
            tra.ensure_mt5_connection()
            if was_running:
                tra.start_trading()
                flash(f"Updated {updated_count} credentials successfully! Trading restarted with new account.", "success")
                tra.captured_print("Trading restarted after successful credentials update")
            else:
                flash(f"Updated {updated_count} credentials successfully! Connection validated.", "success")
        else:
            code, msg = mt5.last_error()
            tra.captured_print(f"Test failed: Code {code}, Msg: {msg}. Config unchanged.")
            # Re-init main connection after failed test (with old config)
            tra.ensure_mt5_connection()
            # Restart trading if it was running
            if was_running:
                tra.start_trading()
                tra.captured_print("Trading restarted after failed credentials update (old config)")
            flash(f"Invalid credentials. Connection failed. Code {code}: {msg}. Unchanged fields kept as-is.", "error")
    else:
        tra.captured_print("No changes detected in update request.")
        flash("No changes detected.", "warning")
        # Ensure connection and restart if needed
        tra.ensure_mt5_connection()
        if was_running:
            tra.start_trading()
    return redirect(url_for('dashboard'))
@app.route('/update_settings', methods=['POST'])
@login_required
def update_settings():
    current_config = tra.load_config()
    new_config = current_config.copy()
    errors = []
    # Mapping: form_key -> (config_key, parser, default) (updated for new ROC sensitivities)
    fields = {
        'base_balance': ('BASE_BALANCE', float, current_config.get('BASE_BALANCE', 1000)),
        'base_lot_size': ('BASE_LOT_SIZE', float, current_config.get('BASE_LOT_SIZE', 0.1)),
        'max_open_trades': ('MAX_OPEN_TRADES', int, current_config.get('MAX_OPEN_TRADES', 5)),
        'stop_loss_pips': ('STOP_LOSS_PIPS', int, current_config.get('STOP_LOSS_PIPS', 300)),
        'take_profit_pips': ('TAKE_PROFIT_PIPS', int, current_config.get('TAKE_PROFIT_PIPS', 600)),
        'timeframe': ('TIMEFRAME', str, current_config.get('TIMEFRAME', 'M1')), # str, no parse error
        'bars_to_fetch': ('BARS_TO_FETCH', int, current_config.get('BARS_TO_FETCH', 10000)),
        'normal_low_threshold': ('NORMAL_LOW_THRESHOLD', float, current_config.get('NORMAL_LOW_THRESHOLD', 0.000010)),
        'normal_high_threshold': ('NORMAL_HIGH_THRESHOLD', float, current_config.get('NORMAL_HIGH_THRESHOLD', 0.000014)),
        'flip_low_threshold': ('FLIP_LOW_THRESHOLD', float, current_config.get('FLIP_LOW_THRESHOLD', 0.000017)),
        'flip_high_threshold': ('FLIP_HIGH_THRESHOLD', float, current_config.get('FLIP_HIGH_THRESHOLD', 0.000022)),
        'flip_max_consecutive': ('FLIP_MAX_CONSECUTIVE', int, current_config.get('FLIP_MAX_CONSECUTIVE', 10)),
        'loop_interval_seconds': ('LOOP_INTERVAL_SECONDS', int, current_config.get('LOOP_INTERVAL_SECONDS', 60)),
        'max_encoder_length': ('MAX_ENCODER_LENGTH', int, current_config.get('MAX_ENCODER_LENGTH', 30)),
        'max_prediction_length': ('MAX_PREDICTION_LENGTH', int, current_config.get('MAX_PREDICTION_LENGTH', 10)),
        'roc_window': ('ROC_WINDOW', int, current_config.get('ROC_WINDOW', 4)), # New
        'normal_roc_sensitivity': ('NORMAL_ROC_SENSITIVITY', float, current_config.get('NORMAL_ROC_SENSITIVITY', 1.0)), # New
        'roc_trade_sensitivity': ('ROC_TRADE_SENSITIVITY', float, current_config.get('ROC_TRADE_SENSITIVITY', 1.0)) # New
    }
    updated_count = 0
    for form_key, (config_key, parser, default) in fields.items():
        val = request.form.get(form_key)
        if val and val.strip(): # Only update if provided and non-blank
            try:
                new_config[config_key] = parser(val)
                updated_count += 1
            except ValueError:
                errors.append(f"Invalid value for {config_key}: {val}")
    if errors:
        flash("; ".join(errors) + ". Unchanged fields kept as-is.", "error")
    if updated_count > 0:
        tra.update_config(new_config)
        flash(f"Updated {updated_count} settings successfully! Unchanged fields kept as-is.", "success")
    else:
        flash("No changes detected.", "warning")
    return redirect(url_for('dashboard'))
@app.route('/live')
@login_required
def live():
    try:
        data = {
            'running': tra.is_running,
            'account': get_account_info(),
            'open_trades': get_open_trades()
        }
        etag = hashlib.md5(json.dumps(data, sort_keys=True).encode('utf-8')).hexdigest()
        if request.headers.get('If-None-Match') == etag:
            return make_response('', 304)
        response = jsonify(data)
        response.set_etag(etag)
        return response
    except Exception as e:
        import traceback
        error_msg = traceback.format_exc()
        print(error_msg) # Log to server console
        return jsonify({'error': str(e), 'traceback': error_msg}), 500
@app.route('/history')
@login_required
def history():
    try:
        page = request.args.get('page', 1, type=int)
        data = get_closed_trades(page=page)
        etag = hashlib.md5(json.dumps(data, sort_keys=True).encode('utf-8')).hexdigest()
        if request.headers.get('If-None-Match') == etag:
            return make_response('', 304)
        response = jsonify(data)
        response.set_etag(etag)
        return response
    except Exception as e:
        import traceback
        error_msg = traceback.format_exc()
        print(error_msg) # Log to server console
        return jsonify({'error': str(e), 'traceback': error_msg}), 500
@app.route('/logs')
@login_required
def logs():
    try:
        with tra.lock:
            data = {'system_logs': tra.system_logs[-200:]}
        etag = hashlib.md5(json.dumps(data, sort_keys=True).encode('utf-8')).hexdigest()
        if request.headers.get('If-None-Match') == etag:
            return make_response('', 304)
        response = jsonify(data)
        response.set_etag(etag)
        return response
    except Exception as e:
        import traceback
        error_msg = traceback.format_exc()
        print(error_msg) # Log to server console
        return jsonify({'error': str(e), 'traceback': error_msg}), 500
@app.route('/predictions')
@login_required
def predictions():
    try:
        with tra.lock:
            data = {'prediction_logs': tra.prediction_logs[-200:]}
        etag = hashlib.md5(json.dumps(data, sort_keys=True).encode('utf-8')).hexdigest()
        if request.headers.get('If-None-Match') == etag:
            return make_response('', 304)
        response = jsonify(data)
        response.set_etag(etag)
        return response
    except Exception as e:
        import traceback
        error_msg = traceback.format_exc()
        print(error_msg) # Log to server console
        return jsonify({'error': str(e), 'traceback': error_msg}), 500
@app.route('/config')
@login_required
def config():
    try:
        data = tra.load_config()
        etag = hashlib.md5(json.dumps(data, sort_keys=True).encode('utf-8')).hexdigest()
        if request.headers.get('If-None-Match') == etag:
            return make_response('', 304)
        response = jsonify(data)
        response.set_etag(etag)
        return response
    except Exception as e:
        import traceback
        error_msg = traceback.format_exc()
        print(error_msg) # Log to server console
        return jsonify({'error': str(e), 'traceback': error_msg}), 500
@app.route('/diagnostics', methods=['POST'])
def diagnostics():
    error = request.json.get('error')
    tra.captured_print(f"Client error: {error}")
    return '', 204
# Cache static assets (JS/CSS) for 1hr
@app.after_request
def add_cache_control(response):
    if request.path.startswith('/static/') or 'text/css' in response.content_type or 'application/javascript' in response.content_type:
        response.headers['Cache-Control'] = 'public, max-age=3600' # 1hr cache
    return response
def init_mt5():
    tra.load_config() # Ensure config loaded
    if not tra.ensure_mt5_connection():
        print("Warning: MT5 init failed on startup - dashboard data may show errors/zeros until fixed.")
        return False
    print("MT5 initialized and connected successfully at startup.")
    return True
# New: Clean shutdown on app exit
def shutdown_mt5():
    mt5.shutdown()
    print("MT5 connection closed on app shutdown.")
atexit.register(shutdown_mt5)
if __name__ == '__main__':
    init_mt5() # Init persistent connection
    # For dev only; use 'waitress-serve --host=0.0.0.0 --port=5000 --threads=8 app:app' for prod
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)