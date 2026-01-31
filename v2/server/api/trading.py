"""
Trading control API endpoints
"""
from flask import Blueprint, request, jsonify, g
from server.utils.database import get_db
from server.utils.auth import require_auth
from server.models.session import TradingSession
from server.models.config import TradingConfig
from server.services.mt5_manager import get_connection_manager
from server.services.trading_runner import get_runner, stop_runner
from datetime import datetime, timezone

trading_bp = Blueprint('trading', __name__, url_prefix='/api/v1/trading')

@trading_bp.route('/status', methods=['GET'])
@require_auth
def get_status():
    """Get trading status for current user"""
    db = next(get_db())
    try:
        session = db.query(TradingSession).filter(
            TradingSession.user_id == g.user_id,
            TradingSession.is_running == True
        ).first()
        
        config = db.query(TradingConfig).filter(TradingConfig.user_id == g.user_id).first()
        
        # Check MT5 connection
        conn_manager = get_connection_manager()
        conn = conn_manager.get_connection(g.user_id)
        mt5_connected = conn is not None and conn.is_connected() if conn else False
        
        return jsonify({
            'is_running': session.is_running if session else False,
            'mt5_connected': mt5_connected,
            'config_exists': config is not None
        })
    finally:
        db.close()

@trading_bp.route('/start', methods=['POST'])
@require_auth
def start_trading():
    """Start trading for current user"""
    db = next(get_db())
    try:
        # Check if already running
        existing_session = db.query(TradingSession).filter(
            TradingSession.user_id == g.user_id,
            TradingSession.is_running == True
        ).first()
        
        if existing_session:
            return jsonify({'error': 'Trading already running'}), 400
        
        # Check for config
        config = db.query(TradingConfig).filter(TradingConfig.user_id == g.user_id).first()
        if not config:
            return jsonify({'error': 'Trading configuration not found. Please configure your trading settings first.'}), 400
        
        # Verify MT5 connection
        conn_manager = get_connection_manager()
        conn = conn_manager.get_connection(g.user_id)
        if not conn or not conn.is_connected():
            return jsonify({'error': 'MT5 connection failed. Please check your MT5 credentials.'}), 400
        
        # Create or update session
        session = db.query(TradingSession).filter(TradingSession.user_id == g.user_id).first()
        if not session:
            session = TradingSession(user_id=g.user_id)
            db.add(session)
        
        session.is_running = True
        session.started_at = datetime.now(timezone.utc)
        session.stopped_at = None
        session.flip_consecutive = 0
        session.pause_flips = False
        
        db.commit()
        
        # Start trading runner
        runner = get_runner(g.user_id)
        if not runner.start():
            return jsonify({'error': 'Failed to start trading runner'}), 500
        
        return jsonify({
            'message': 'Trading started',
            'session_id': session.id
        })
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@trading_bp.route('/stop', methods=['POST'])
@require_auth
def stop_trading():
    """Stop trading for current user"""
    db = next(get_db())
    try:
        session = db.query(TradingSession).filter(
            TradingSession.user_id == g.user_id,
            TradingSession.is_running == True
        ).first()
        
        if not session:
            return jsonify({'error': 'No active trading session'}), 400
        
        # Stop trading runner
        stop_runner(g.user_id)
        
        session.is_running = False
        session.stopped_at = datetime.now(timezone.utc)
        
        db.commit()
        
        return jsonify({
            'message': 'Trading stopped',
            'session_id': session.id
        })
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@trading_bp.route('/config', methods=['GET'])
@require_auth
def get_config():
    """Get trading configuration"""
    db = next(get_db())
    try:
        config = db.query(TradingConfig).filter(TradingConfig.user_id == g.user_id).first()
        if not config:
            # Return default config structure
            return jsonify({
                'error': 'Configuration not found',
                'has_config': False
            }), 404
        
        # Don't expose password
        config_dict = config.to_dict()
        config_dict['MT5_PASSWORD'] = '***'  # Mask password
        config_dict['has_config'] = True
        
        return jsonify(config_dict)
    finally:
        db.close()

@trading_bp.route('/config', methods=['PUT', 'POST'])
@require_auth
def update_config():
    """Update or create trading configuration"""
    data = request.get_json()
    db = next(get_db())
    try:
        config = db.query(TradingConfig).filter(TradingConfig.user_id == g.user_id).first()
        
        if not config:
            # Create new config
            config = TradingConfig(user_id=g.user_id)
            db.add(config)
        
        # Update fields (exclude password if not provided)
        updatable_fields = [
            'symbol', 'mt5_account', 'mt5_server', 'base_balance', 'base_lot_size',
            'max_open_trades', 'stop_loss_pips', 'take_profit_pips', 'timeframe',
            'bars_to_fetch', 'normal_low_threshold', 'normal_high_threshold',
            'flip_low_threshold', 'flip_high_threshold', 'flip_max_consecutive',
            'loop_interval_seconds', 'max_encoder_length', 'max_prediction_length',
            'roc_window', 'roc_sensitivity', 'normal_roc_sensitivity', 'roc_trade_sensitivity'
        ]
        
        for field in updatable_fields:
            if field in data:
                setattr(config, field, data[field])
        
        # Handle password separately (only update if provided)
        if 'mt5_password' in data and data['mt5_password']:
            config.mt5_password = data['mt5_password']
        
        # Validate required fields
        if not config.mt5_account or not config.mt5_server or not config.mt5_password:
            return jsonify({'error': 'MT5 account, server, and password are required'}), 400
        
        db.commit()
        
        # Test MT5 connection
        from server.services.mt5_manager import get_connection_manager
        conn_manager = get_connection_manager()
        # Clear any existing connection for this user to force reconnection
        conn_manager.disconnect(g.user_id)
        conn = conn_manager.get_connection(g.user_id)
        
        if not conn or not conn.is_connected():
            return jsonify({
                'error': 'MT5 connection test failed. Please check your credentials.',
                'config': config.to_dict() if config else None
            }), 400
        
        config_dict = config.to_dict()
        config_dict['MT5_PASSWORD'] = '***'
        config_dict['mt5_connected'] = True
        
        return jsonify(config_dict)
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

