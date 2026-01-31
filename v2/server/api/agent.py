"""
Agent API endpoints for agent-server communication
"""
from flask import Blueprint, request, jsonify, g
from server.utils.database import get_db
from server.utils.auth import require_agent_auth, generate_agent_key
from server.models.agent import Agent
from server.models.trading_session import TradingSession
from server.models.config import TradingConfig
from server.models.trade import Trade, TradeType, TradeStatus
from datetime import datetime, timezone
import socket

agent_bp = Blueprint('agent', __name__, url_prefix='/api/v1/agent')

@agent_bp.route('/register', methods=['POST'])
def register_agent():
    """Register a new agent"""
    data = request.get_json()
    name = data.get('name')
    user_id = data.get('user_id')  # In production, this should come from auth
    
    if not name or not user_id:
        return jsonify({'error': 'Name and user_id required'}), 400
    
    db = next(get_db())
    try:
        # Check if agent already exists for this user
        existing = db.query(Agent).filter(Agent.user_id == user_id, Agent.name == name).first()
        if existing:
            return jsonify({
                'agent_key': existing.agent_key,
                'agent_id': existing.id
            })
        
        agent = Agent(
            user_id=user_id,
            agent_key=generate_agent_key(),
            name=name,
            hostname=socket.gethostname(),
            ip_address=request.remote_addr,
            status='online'
        )
        
        db.add(agent)
        db.commit()
        db.refresh(agent)
        
        return jsonify({
            'agent_key': agent.agent_key,
            'agent_id': agent.id
        }), 201
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@agent_bp.route('/heartbeat', methods=['POST'])
@require_agent_auth
def heartbeat():
    """Agent health check"""
    db = next(get_db())
    try:
        agent = g.agent
        agent.last_heartbeat = datetime.now(timezone.utc)
        agent.status = 'online'
        agent.hostname = request.headers.get('X-Hostname', agent.hostname)
        agent.ip_address = request.remote_addr
        
        db.commit()
        
        # Check for active session and get commands
        session = db.query(TradingSession).filter(
            TradingSession.user_id == g.user_id,
            TradingSession.is_running == True
        ).first()
        
        config = None
        if session:
            config_obj = db.query(TradingConfig).filter(TradingConfig.user_id == g.user_id).first()
            if config_obj:
                config = config_obj.to_dict()
                config['MT5_PASSWORD'] = config_obj.mt5_password  # Include password for agent
        
        return jsonify({
            'status': 'ok',
            'session_active': session is not None,
            'config': config,
            'session_state': {
                'flip_consecutive': session.flip_consecutive if session else 0,
                'pause_flips': session.pause_flips if session else False
            } if session else None
        })
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@agent_bp.route('/commands', methods=['GET'])
@require_agent_auth
def get_commands():
    """Poll for trading commands"""
    db = next(get_db())
    try:
        session = db.query(TradingSession).filter(
            TradingSession.user_id == g.user_id,
            TradingSession.is_running == True
        ).first()
        
        if not session:
            return jsonify({'command': None})
        
        # In a real implementation, commands would be queued
        # For now, return session status
        return jsonify({
            'command': 'continue' if session.is_running else 'stop',
            'session_id': session.id
        })
    finally:
        db.close()

@agent_bp.route('/execute', methods=['POST'])
@require_agent_auth
def execute_command():
    """Report command execution result"""
    data = request.get_json()
    command_type = data.get('type')  # 'trade', 'status', etc.
    
    db = next(get_db())
    try:
        if command_type == 'trade':
            # Record trade execution
            trade_data = data.get('trade', {})
            trade = Trade(
                user_id=g.user_id,
                agent_id=g.agent_id,
                ticket=trade_data.get('ticket'),
                trade_type=TradeType.BUY if trade_data.get('type') == 'BUY' else TradeType.SELL,
                symbol=trade_data.get('symbol'),
                volume=trade_data.get('volume'),
                entry_price=trade_data.get('entry_price'),
                stop_loss=trade_data.get('stop_loss'),
                take_profit=trade_data.get('take_profit'),
                status=TradeStatus.OPEN,
                opened_at=datetime.now(timezone.utc)
            )
            db.add(trade)
            db.commit()
            
            return jsonify({'message': 'Trade recorded', 'trade_id': trade.id})
        
        return jsonify({'message': 'Command executed'})
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()

@agent_bp.route('/account', methods=['POST'])
@require_agent_auth
def update_account_info():
    """Update account info from agent"""
    data = request.get_json()
    # Store account info in session state or separate table
    # For now, just acknowledge
    return jsonify({'message': 'Account info updated'})

@agent_bp.route('/positions', methods=['POST'])
@require_agent_auth
def update_positions():
    """Update open positions from agent"""
    data = request.get_json()
    positions = data.get('positions', [])
    
    db = next(get_db())
    try:
        # Update or create trade records for open positions
        for pos in positions:
            trade = db.query(Trade).filter(Trade.ticket == pos.get('ticket')).first()
            if not trade:
                trade = Trade(
                    user_id=g.user_id,
                    agent_id=g.agent_id,
                    ticket=pos.get('ticket'),
                    trade_type=TradeType.BUY if pos.get('type') == 'BUY' else TradeType.SELL,
                    symbol=pos.get('symbol'),
                    volume=pos.get('volume'),
                    entry_price=pos.get('entry_price'),
                    current_price=pos.get('current_price'),
                    stop_loss=pos.get('stop_loss'),
                    take_profit=pos.get('take_profit'),
                    status=TradeStatus.OPEN,
                    profit=pos.get('profit', 0.0),
                    opened_at=datetime.fromtimestamp(pos.get('time', 0), tz=timezone.utc) if pos.get('time') else datetime.now(timezone.utc)
                )
                db.add(trade)
            else:
                trade.current_price = pos.get('current_price')
                trade.profit = pos.get('profit', 0.0)
        
        db.commit()
        return jsonify({'message': 'Positions updated'})
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()





