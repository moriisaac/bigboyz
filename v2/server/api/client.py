"""
Client API endpoints
"""
from flask import Blueprint, request, jsonify, g
from server.utils.database import get_db
from server.utils.auth import require_auth
from server.models.trade import Trade, TradeStatus
from server.models.prediction import Prediction
from server.models.system_log import SystemLog
from datetime import datetime, timedelta, timezone
from sqlalchemy import func
try:
    import MetaTrader5 as mt5
except ImportError:
    mt5 = None  # e.g. on Mac

# Order type constants when mt5 is not available
ORDER_TYPE_BUY = 0
ORDER_TYPE_SELL = 1

client_bp = Blueprint('client', __name__, url_prefix='/api/v1')

@client_bp.route('/trades', methods=['GET'])
@require_auth
def get_trades():
    """Get trade history for current user"""
    db = next(get_db())
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        status = request.args.get('status')  # open, closed, all
        
        # Get open positions from MT5
        from server.services.mt5_manager import get_connection_manager
        conn_manager = get_connection_manager()
        conn = conn_manager.get_connection(g.user_id)
        
        open_positions = []
        if conn and conn.is_connected():
            positions = conn.get_positions()
            for pos in positions:
                open_positions.append({
                    'ticket': pos.ticket,
                    'type': 'BUY' if pos.type == (mt5.ORDER_TYPE_BUY if mt5 else ORDER_TYPE_BUY) else 'SELL',
                    'symbol': pos.symbol,
                    'volume': pos.volume,
                    'entry_price': pos.price_open,
                    'current_price': pos.price_current,
                    'stop_loss': pos.sl,
                    'take_profit': pos.tp,
                    'profit': pos.profit,
                    'status': 'open',
                    'opened_at': datetime.fromtimestamp(pos.time, tz=timezone.utc).isoformat() if pos.time else None,
                    'closed_at': None
                })
        
        # Get closed trades from database
        query = db.query(Trade).filter(
            Trade.user_id == g.user_id,
            Trade.status == TradeStatus.CLOSED
        )
        
        total_closed = query.count()
        closed_trades = query.order_by(Trade.closed_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
        
        closed_trades_list = [{
            'id': t.id,
            'ticket': t.ticket,
            'type': t.trade_type.value,
            'symbol': t.symbol,
            'volume': t.volume,
            'entry_price': t.entry_price,
            'current_price': t.current_price,
            'stop_loss': t.stop_loss,
            'take_profit': t.take_profit,
            'profit': t.profit,
            'status': t.status.value,
            'opened_at': t.opened_at.isoformat() if t.opened_at else None,
            'closed_at': t.closed_at.isoformat() if t.closed_at else None
        } for t in closed_trades]
        
        # Combine based on status filter
        if status == 'open':
            all_trades = open_positions
            total = len(open_positions)
        elif status == 'closed':
            all_trades = closed_trades_list
            total = total_closed
        else:
            all_trades = open_positions + closed_trades_list
            total = len(open_positions) + total_closed
        
        return jsonify({
            'trades': all_trades,
            'total': total,
            'page': page,
            'per_page': per_page
        })
    finally:
        db.close()

@client_bp.route('/predictions', methods=['GET'])
@require_auth
def get_predictions():
    """Get prediction history for current user"""
    db = next(get_db())
    try:
        limit = request.args.get('limit', 200, type=int)
        predictions = db.query(Prediction).filter(
            Prediction.user_id == g.user_id
        ).order_by(Prediction.timestamp.desc()).limit(limit).all()
        
        return jsonify({
            'predictions': [p.to_dict() for p in predictions]
        })
    finally:
        db.close()

@client_bp.route('/logs', methods=['GET'])
@require_auth
def get_logs():
    """Get system logs for current user"""
    db = next(get_db())
    try:
        limit = request.args.get('limit', 200, type=int)
        logs = db.query(SystemLog).filter(
            SystemLog.user_id == g.user_id
        ).order_by(SystemLog.created_at.desc()).limit(limit).all()
        
        return jsonify({
            'logs': [{
                'id': l.id,
                'message': l.message,
                'level': l.level,
                'created_at': l.created_at.isoformat()
            } for l in logs]
        })
    finally:
        db.close()

@client_bp.route('/stats', methods=['GET'])
@require_auth
def get_stats():
    """Get trading statistics for current user"""
    db = next(get_db())
    try:
        # Get open trades from MT5
        from server.services.mt5_manager import get_connection_manager
        conn_manager = get_connection_manager()
        conn = conn_manager.get_connection(g.user_id)
        open_trades = 0
        if conn and conn.is_connected():
            positions = conn.get_positions()
            open_trades = len(positions) if positions else 0
        
        # Total trades from database
        total_trades = db.query(Trade).filter(Trade.user_id == g.user_id).count()
        closed_trades = db.query(Trade).filter(
            Trade.user_id == g.user_id,
            Trade.status == TradeStatus.CLOSED
        ).count()
        total_trades = open_trades + closed_trades
        
        # Profit stats
        total_profit = db.query(func.sum(Trade.profit)).filter(
            Trade.user_id == g.user_id,
            Trade.status == TradeStatus.CLOSED
        ).scalar() or 0.0
        
        profitable_trades = db.query(func.count(Trade.id)).filter(
            Trade.user_id == g.user_id,
            Trade.status == TradeStatus.CLOSED,
            Trade.profit > 0
        ).scalar() or 0
        
        win_rate = (profitable_trades / closed_trades * 100) if closed_trades > 0 else 0
        
        # Time-based stats
        now = datetime.now(timezone.utc)
        start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start_of_week = start_of_day - timedelta(days=now.weekday())
        start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        
        daily_profit = db.query(func.sum(Trade.profit)).filter(
            Trade.user_id == g.user_id,
            Trade.status == TradeStatus.CLOSED,
            Trade.closed_at >= start_of_day
        ).scalar() or 0.0
        
        weekly_profit = db.query(func.sum(Trade.profit)).filter(
            Trade.user_id == g.user_id,
            Trade.status == TradeStatus.CLOSED,
            Trade.closed_at >= start_of_week
        ).scalar() or 0.0
        
        monthly_profit = db.query(func.sum(Trade.profit)).filter(
            Trade.user_id == g.user_id,
            Trade.status == TradeStatus.CLOSED,
            Trade.closed_at >= start_of_month
        ).scalar() or 0.0
        
        return jsonify({
            'total_trades': total_trades,
            'open_trades': open_trades,
            'closed_trades': closed_trades,
            'total_profit': float(total_profit),
            'win_rate': round(win_rate, 2),
            'daily_profit': float(daily_profit),
            'weekly_profit': float(weekly_profit),
            'monthly_profit': float(monthly_profit)
        })
    finally:
        db.close()





