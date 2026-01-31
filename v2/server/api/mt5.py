"""
MT5 API endpoints - Account info, positions, etc.
"""
from flask import Blueprint, request, jsonify, g
from server.utils.database import get_db
from server.utils.auth import require_auth
from server.services.mt5_manager import get_connection_manager
from server.models.trade import Trade, TradeStatus
from datetime import datetime, timedelta, timezone
try:
    import MetaTrader5 as mt5
except ImportError:
    mt5 = None  # e.g. on Mac - MT5 endpoints will return not connected

mt5_bp = Blueprint('mt5', __name__, url_prefix='/api/v1/mt5')

# Order type constants (in case mt5 is None, e.g. on Mac)
ORDER_TYPE_BUY = 0
ORDER_TYPE_SELL = 1

@mt5_bp.route('/account', methods=['GET'])
@require_auth
def get_account_info():
    """Get MT5 account info"""
    conn_manager = get_connection_manager()
    conn = conn_manager.get_connection(g.user_id)
    
    if not conn or not conn.is_connected():
        return jsonify({
            'error': 'MT5 not connected',
            'balance': 0.0,
            'equity': 0.0,
            'leverage': 0,
            'margin': 0.0,
            'margin_free': 0.0
        })
    
    try:
        info = conn.get_account_info()
        if not info:
            return jsonify({'error': 'Failed to get account info'}), 500
        
        # Calculate profits from database
        db = next(get_db())
        try:
            now_utc = datetime.now(timezone.utc)
            
            # Daily profit
            start_of_day = now_utc.replace(hour=0, minute=0, second=0, microsecond=0)
            daily_trades = db.query(Trade).filter(
                Trade.user_id == g.user_id,
                Trade.status == TradeStatus.CLOSED,
                Trade.closed_at >= start_of_day
            ).all()
            daily_profit = sum(t.profit for t in daily_trades)
            
            # Weekly profit
            start_of_week = start_of_day - timedelta(days=now_utc.weekday())
            weekly_trades = db.query(Trade).filter(
                Trade.user_id == g.user_id,
                Trade.status == TradeStatus.CLOSED,
                Trade.closed_at >= start_of_week
            ).all()
            weekly_profit = sum(t.profit for t in weekly_trades)
            
            # Monthly profit
            start_of_month = now_utc.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            monthly_trades = db.query(Trade).filter(
                Trade.user_id == g.user_id,
                Trade.status == TradeStatus.CLOSED,
                Trade.closed_at >= start_of_month
            ).all()
            monthly_profit = sum(t.profit for t in monthly_trades)
        finally:
            db.close()
        
        return jsonify({
            'balance': round(info.balance, 2),
            'equity': round(info.equity, 2),
            'leverage': info.leverage,
            'margin': round(info.margin, 2),
            'margin_free': round(info.margin_free, 2),
            'daily_profit': round(daily_profit, 2),
            'weekly_profit': round(weekly_profit, 2),
            'monthly_profit': round(monthly_profit, 2)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@mt5_bp.route('/positions', methods=['GET'])
@require_auth
def get_positions():
    """Get open positions"""
    conn_manager = get_connection_manager()
    conn = conn_manager.get_connection(g.user_id)
    
    if not conn or not conn.is_connected():
        return jsonify({'error': 'MT5 not connected', 'trades': [], 'total_profit': 0.0})
    
    try:
        positions = conn.get_positions()
        trades = []
        total_profit = 0.0
        
        for pos in positions:
            trade = {
                'ticket': pos.ticket,
                'type': 'BUY' if pos.type == (mt5.ORDER_TYPE_BUY if mt5 else ORDER_TYPE_BUY) else 'SELL',
                'volume': pos.volume,
                'entry_price': pos.price_open,
                'current_price': pos.price_current,
                'profit': pos.profit,
                'time': pos.time,
                'symbol': pos.symbol,
                'stop_loss': pos.sl,
                'take_profit': pos.tp
            }
            trades.append(trade)
            total_profit += pos.profit
        
        return jsonify({
            'trades': trades,
            'total_profit': round(total_profit, 2)
        })
    except Exception as e:
        return jsonify({'error': str(e), 'trades': [], 'total_profit': 0.0}), 500

