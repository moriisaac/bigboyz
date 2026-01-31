"""
Main Flask application for Version 2
"""
from flask import Flask, render_template, redirect, url_for, request, session, jsonify
from flask_compress import Compress
from flask_cors import CORS
from server.utils.database import init_db, get_db
from server.api import auth, trading, client, admin, mt5
from server.models.user import User, UserRole
from server.utils.auth import hash_password
import os

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'change-me-in-production-' + os.urandom(32).hex())

# Enable compression and CORS
Compress(app)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# Register blueprints
app.register_blueprint(auth.auth_bp)
app.register_blueprint(trading.trading_bp)
app.register_blueprint(mt5.mt5_bp)
app.register_blueprint(client.client_bp)
app.register_blueprint(admin.admin_bp)

def init_app_data():
    """Initialize app data (database, default admin)"""
    init_db()
    # Create default admin user if not exists
    db = next(get_db())
    try:
        admin_user = db.query(User).filter(User.username == 'admin').first()
        if not admin_user:
            admin_user = User(
                username='admin',
                email='admin@huggingtrade.com',
                password_hash=hash_password('admin123'),  # Change in production!
                role=UserRole.ADMIN
            )
            db.add(admin_user)
            db.commit()
            print("Default admin user created: admin/admin123")
    finally:
        db.close()

@app.route('/')
def index():
    """Redirect to login"""
    return redirect(url_for('login'))

@app.route('/login')
def login():
    """Login page"""
    return render_template('client/login.html')

@app.route('/admin')
def admin_dashboard():
    """Admin dashboard"""
    return render_template('admin/dashboard.html')

@app.route('/dashboard')
def client_dashboard():
    """Client dashboard"""
    return render_template('client/dashboard.html')

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    # Initialize database and default admin
    init_app_data()
    
    # Run app
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('DEBUG', 'False').lower() == 'true'
    app.run(host='0.0.0.0', port=port, debug=debug)

