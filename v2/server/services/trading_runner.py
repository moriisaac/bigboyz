"""
Trading Loop Runner - Runs trading loops for each client on the server
"""
import threading
import time
import pandas as pd
from datetime import datetime, timezone, timedelta
from typing import Optional
from server.services.mt5_manager import get_connection_manager
from server.services.model_service import predict
from server.services.trading_engine import determine_trading_action
from server.utils.database import SessionLocal
from server.models.session import TradingSession
from server.models.config import TradingConfig
from server.models.prediction import Prediction
from server.models.trade import Trade, TradeType, TradeStatus
from server.models.system_log import SystemLog
try:
    import MetaTrader5 as mt5
except ImportError:
    mt5 = None  # e.g. on Mac - trading loop will not run MT5

class TradingRunner:
    """Runs trading loop for a single client"""
    def __init__(self, user_id: int):
        self.user_id = user_id
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self.stop_event = threading.Event()
        self.connection_manager = get_connection_manager()
    
    def start(self):
        """Start trading loop"""
        if self.running:
            return False
        
        self.running = True
        self.stop_event.clear()
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()
        return True
    
    def stop(self):
        """Stop trading loop"""
        self.running = False
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=5.0)
    
    def _run_loop(self):
        """Main trading loop"""
        db = SessionLocal()
        try:
            config = db.query(TradingConfig).filter(TradingConfig.user_id == self.user_id).first()
            if not config:
                self._log_error("Trading configuration not found")
                return
            
            session = db.query(TradingSession).filter(
                TradingSession.user_id == self.user_id
            ).first()
            if not session:
                session = TradingSession(user_id=self.user_id)
                db.add(session)
                db.commit()
            
            # Get MT5 connection
            conn = self.connection_manager.get_connection(self.user_id)
            if not conn:
                self._log_error("Failed to connect to MT5")
                return
            
            loop_count = 0
            last_date = datetime.now(timezone.utc).date()
            
            while self.running and not self.stop_event.is_set():
                try:
                    loop_count += 1
                    self._log_info(f"Trading loop iteration {loop_count}")
                    
                    # Check for new day
                    now_utc = datetime.now(timezone.utc)
                    current_date = now_utc.date()
                    if current_date > last_date:
                        last_date = current_date
                        self._log_info(f"New day {current_date} detected")
                    
                    # Reload config and session state
                    db.refresh(config)
                    db.refresh(session)
                    
                    # Check connection
                    if not conn.is_connected():
                        conn = self.connection_manager.get_connection(self.user_id)
                        if not conn:
                            self._log_error("MT5 connection lost, retrying...")
                            time.sleep(10)
                            continue
                    
                    # Fetch market data
                    rates = conn.get_rates(config.timeframe, config.bars_to_fetch)
                    if rates is None or len(rates) < (config.max_encoder_length + 50):
                        self._log_error(f"Insufficient market data: {len(rates) if rates else 0} bars")
                        time.sleep(5)
                        continue
                    
                    # Convert to DataFrame
                    df = pd.DataFrame(rates)
                    df['timestamp'] = pd.to_datetime(df['time'], unit='s', utc=True)
                    df = df.set_index('timestamp')
                    df = df.rename(columns={
                        'open': 'open',
                        'high': 'high',
                        'low': 'low',
                        'close': 'close',
                        'tick_volume': 'volume'
                    })
                    df = df.drop(columns=['spread', 'real_volume'], errors='ignore')
                    
                    # Get recent predictions for ROC calculation
                    recent_predictions = db.query(Prediction).filter(
                        Prediction.user_id == self.user_id
                    ).order_by(Prediction.timestamp.desc()).limit(config.roc_window).all()
                    recent_preds = [p.to_dict() for p in reversed(recent_predictions)]
                    
                    # Get session state
                    session_state = {
                        'flip_consecutive': session.flip_consecutive,
                        'pause_flips': session.pause_flips
                    }
                    
                    # Get open positions count first
                    positions = conn.get_positions()
                    open_trades_count = len(positions) if positions else 0
                    
                    # Generate prediction
                    try:
                        # Model paths relative to server directory
                        import os
                        server_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                        model_path = os.path.join(server_dir, 'cpu_model.pth')
                        params_path = os.path.join(server_dir, 'dataset_params.pt')
                        
                        prediction_result = predict(
                            df,
                            model_path=model_path,
                            params_path=params_path
                        )
                    except Exception as e:
                        self._log_error(f"Prediction error: {e}")
                        time.sleep(config.loop_interval_seconds)
                        continue
                    
                    # Determine action
                    action_result = determine_trading_action(
                        median_return=prediction_result['median_return'],
                        bullish_signal=prediction_result['bullish_signal'],
                        bearish_signal=prediction_result['bearish_signal'],
                        open_trades_count=open_trades_count,
                        config=config,
                        recent_predictions=recent_preds,
                        session_state=session_state
                    )
                    
                    # Execute trade if action determined
                    executed = False
                    lot_size = 0.0
                    entry_price = 0.0
                    
                    if action_result['action'] and open_trades_count < config.max_open_trades:
                        order_result = conn.place_order(
                            action_result['action'],
                            config.stop_loss_pips,
                            config.take_profit_pips,
                            config.base_balance,
                            config.base_lot_size
                        )
                        
                        if order_result.get('success'):
                            executed = True
                            lot_size = order_result.get('lot_size', 0.0)
                            entry_price = order_result.get('entry_price', 0.0)
                            
                            # Record trade
                            trade = Trade(
                                user_id=self.user_id,
                                ticket=order_result.get('ticket', 0),
                                trade_type=TradeType.BUY if action_result['action'] == 'BUY' else TradeType.SELL,
                                symbol=config.symbol,
                                volume=lot_size,
                                entry_price=entry_price,
                                status=TradeStatus.OPEN,
                                opened_at=datetime.now(timezone.utc)
                            )
                            db.add(trade)
                            
                            self._log_info(f"Trade executed: {action_result['action']} {lot_size} lots at {entry_price}")
                    
                    # Update session state
                    session.flip_consecutive = action_result['flip_consecutive']
                    session.pause_flips = action_result['pause_flips']
                    
                    # Save prediction
                    timestamp = datetime.now(timezone.utc)
                    prediction = Prediction(
                        user_id=self.user_id,
                        timestamp=timestamp,
                        median_return=prediction_result['median_return'],
                        bullish_signal=prediction_result['bullish_signal'],
                        bearish_signal=prediction_result['bearish_signal'],
                        open_trades=open_trades_count,
                        action=action_result['action'],
                        flipped=action_result['flipped'],
                        executed=executed,
                        lot_size=lot_size,
                        entry_price=entry_price,
                        paused=action_result['pause_flips'],
                        flip_consecutive=action_result['flip_consecutive'],
                        pause_flips=action_result['pause_flips'],
                        roc=action_result['roc']
                    )
                    db.add(prediction)
                    db.commit()
                    
                    # Sleep for loop interval
                    self.stop_event.wait(config.loop_interval_seconds)
                    
                except Exception as e:
                    self._log_error(f"Trading loop error: {e}")
                    time.sleep(5)
            
            # Update session
            session.is_running = False
            session.stopped_at = datetime.now(timezone.utc)
            db.commit()
            
        except Exception as e:
            self._log_error(f"Fatal trading loop error: {e}")
        finally:
            db.close()
            self.running = False
    
    def _log_info(self, message: str):
        """Log info message"""
        db = SessionLocal()
        try:
            log = SystemLog(user_id=self.user_id, message=message, level='INFO')
            db.add(log)
            db.commit()
        except:
            db.rollback()
        finally:
            db.close()
    
    def _log_error(self, message: str):
        """Log error message"""
        db = SessionLocal()
        try:
            log = SystemLog(user_id=self.user_id, message=message, level='ERROR')
            db.add(log)
            db.commit()
        except:
            db.rollback()
        finally:
            db.close()

# Global runners registry
_runners: dict[int, TradingRunner] = {}
_runners_lock = threading.Lock()

def get_runner(user_id: int) -> TradingRunner:
    """Get or create trading runner for user"""
    with _runners_lock:
        if user_id not in _runners:
            _runners[user_id] = TradingRunner(user_id)
        return _runners[user_id]

def stop_runner(user_id: int):
    """Stop trading runner for user"""
    with _runners_lock:
        if user_id in _runners:
            _runners[user_id].stop()
            del _runners[user_id]

