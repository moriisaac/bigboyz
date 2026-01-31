"""
Admin API endpoints
"""
from flask import Blueprint, request, jsonify, g
from server.utils.database import get_db
from server.utils.auth import require_auth, require_role
from server.models.user import User, UserRole
from server.models.trade import Trade
from server.models.trading_session import TradingSession
from server.models.config import TradingConfig
from server.services.log_manager import get_log_stats
from server.services.mt5_manager import get_connection_manager
from datetime import datetime, timezone

admin_bp = Blueprint('admin', __name__, url_prefix='/api/v1/admin')

@admin_bp.route('/clients', methods=['GET'])
@require_auth
@require_role(UserRole.ADMIN)
def list_clients():
    """List all clients"""
    db = next(get_db())
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        
        query = db.query(User).filter(User.role == UserRole.CLIENT)
        total = query.count()
        users = query.offset((page - 1) * per_page).limit(per_page).all()
        
        return jsonify({
            'clients': [{
                'id': u.id,
                'username': u.username,
                'email': u.email,
                'is_active': u.is_active,
                'created_at': u.created_at.isoformat()
            } for u in users],
            'total': total,
            'page': page,
            'per_page': per_page
        })
    finally:
        db.close()

@admin_bp.route('/stats', methods=['GET'])
@require_auth
@require_role(UserRole.ADMIN)
def get_system_stats():
    """Get system-wide statistics"""
    db = next(get_db())
    try:
        total_clients = db.query(User).filter(User.role == UserRole.CLIENT).count()
        active_clients = db.query(User).filter(
            User.role == UserRole.CLIENT,
            User.is_active == True
        ).count()
        
        active_sessions = db.query(TradingSession).filter(
            TradingSession.is_running == True
        ).count()
        
        total_trades = db.query(Trade).count()
        
        # Get MT5 connection stats
        conn_manager = get_connection_manager()
        mt5_connections = len(conn_manager.connections)
        mt5_connected = sum(1 for conn in conn_manager.connections.values() if conn.is_connected())
        
        log_stats = get_log_stats()
        
        return jsonify({
            'clients': {
                'total': total_clients,
                'active': active_clients
            },
            'mt5_connections': {
                'total': mt5_connections,
                'connected': mt5_connected
            },
            'trading_sessions': {
                'active': active_sessions
            },
            'trades': {
                'total': total_trades
            },
            'logs': log_stats
        })
    finally:
        db.close()

@admin_bp.route('/clients/<int:client_id>/config', methods=['GET'])
@require_auth
@require_role(UserRole.ADMIN)
def get_client_config(client_id):
    """Get client configuration"""
    db = next(get_db())
    try:
        config = db.query(TradingConfig).filter(TradingConfig.user_id == client_id).first()
        if not config:
            return jsonify({'error': 'Configuration not found'}), 404
        
        config_dict = config.to_dict()
        config_dict['MT5_PASSWORD'] = '***'
        
        return jsonify(config_dict)
    finally:
        db.close()

@admin_bp.route('/clients/<int:client_id>/config', methods=['POST'])
@require_auth
@require_role(UserRole.ADMIN)
def update_client_config(client_id):
    """Update client configuration"""
    data = request.get_json()
    db = next(get_db())
    try:
        config = db.query(TradingConfig).filter(TradingConfig.user_id == client_id).first()
        if not config:
            return jsonify({'error': 'Configuration not found'}), 404
        
        # Update all provided fields
        for key, value in data.items():
            if hasattr(config, key) and key != 'id' and key != 'user_id':
                setattr(config, key, value)
        
        db.commit()
        
        config_dict = config.to_dict()
        config_dict['MT5_PASSWORD'] = '***'
        
        return jsonify(config_dict)
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@admin_bp.route('/clients/<int:client_id>', methods=['DELETE'])
@require_auth
@require_role(UserRole.ADMIN)
def deactivate_client(client_id):
    """Deactivate a client"""
    db = next(get_db())
    try:
        user = db.query(User).filter(User.id == client_id).first()
        if not user:
            return jsonify({'error': 'Client not found'}), 404
        
        user.is_active = False
        db.commit()
        
        return jsonify({'message': 'Client deactivated'})
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@admin_bp.route('/logs', methods=['GET'])
@require_auth
@require_role(UserRole.ADMIN)
def get_system_logs():
    """Get system-wide logs"""
    db = next(get_db())
    try:
        limit = request.args.get('limit', 500, type=int)
        user_id = request.args.get('user_id', type=int)
        
        query = db.query(SystemLog)
        if user_id:
            query = query.filter(SystemLog.user_id == user_id)
        
        logs = query.order_by(SystemLog.created_at.desc()).limit(limit).all()
        
        return jsonify({
            'logs': [{
                'id': l.id,
                'user_id': l.user_id,
                'message': l.message,
                'level': l.level,
                'created_at': l.created_at.isoformat()
            } for l in logs]
        })
    finally:
        db.close()





