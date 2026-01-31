"""
MT5 Connection Manager - Manages all MT5 connections centrally

NOTE: MT5 library may have limitations with multiple simultaneous connections.
Each client gets their own connection attempt. If issues arise with multiple
clients, consider using connection pooling or sequential connection management.

NOTE: MetaTrader5 Python package is Windows-only. On Mac, the import fails;
we set mt5 = None so the app can start for testing (auth, DB, dashboards).
MT5-dependent features will report "not available".
"""
try:
    import MetaTrader5 as mt5
except ImportError:
    mt5 = None  # e.g. on Mac - app can still run for non-MT5 testing

import threading
import time
from datetime import datetime, timezone
from typing import Dict, Optional
from server.utils.database import SessionLocal
from server.models.config import TradingConfig
from server.models.system_log import SystemLog

class MT5Connection:
    """Represents a single MT5 connection"""
    def __init__(self, user_id: int, config: TradingConfig):
        self.user_id = user_id
        self.config = config
        self.connected = False
        self.last_heartbeat = None
        self.lock = threading.Lock()
        self._connection_id = None
    
    def connect(self) -> bool:
        """Connect to MT5"""
        if mt5 is None:
            self._log_error("MetaTrader5 package not available (e.g. on Mac). Use Windows for full MT5 testing.")
            return False

        with self.lock:
            if self.connected:
                return True
            
            try:
                # Check if already logged in (manual terminal session)
                if mt5.account_info() is not None:
                    account_info = mt5.account_info()
                    # Verify it's the right account
                    if account_info.login == self.config.mt5_account:
                        self.connected = True
                        self.last_heartbeat = datetime.now(timezone.utc)
                        mt5.symbol_select(self.config.symbol, True)
                        self._log_info(f"Using existing MT5 login: account {account_info.login}")
                        return True
                
                # Try to initialize MT5 connection
                if not mt5.initialize(
                    login=self.config.mt5_account,
                    server=self.config.mt5_server,
                    password=self.config.mt5_password
                ):
                    code, msg = mt5.last_error()
                    self._log_error(f"MT5 init failed: Code {code}: {msg}")
                    return False
                
                # Verify connection
                account_info = mt5.account_info()
                if not account_info:
                    mt5.shutdown()
                    self._log_error("MT5 init succeeded but account info unavailable")
                    return False
                
                # Select symbol
                if not mt5.symbol_select(self.config.symbol, True):
                    self._log_error(f"Failed to select symbol {self.config.symbol}")
                
                self.connected = True
                self.last_heartbeat = datetime.now(timezone.utc)
                self._log_info(f"MT5 connected: account {account_info.login}, server {self.config.mt5_server}")
                return True
            except Exception as e:
                self._log_error(f"MT5 connection exception: {e}")
                return False
    
    def disconnect(self):
        """Disconnect from MT5
        
        NOTE: mt5.shutdown() closes ALL MT5 connections, not just this one.
        In a multi-client setup, we should avoid calling shutdown() unless
        we're sure this is the last connection. For now, we mark as disconnected
        but don't call shutdown() to avoid affecting other clients.
        """
        with self.lock:
            if self.connected:
                # Mark as disconnected but don't call shutdown() to avoid
                # closing other client connections
                # Only call shutdown() if manager confirms this is the last connection
                self.connected = False
                self._log_info("MT5 connection marked as disconnected")
    
    def is_connected(self) -> bool:
        """Check if connected"""
        if mt5 is None:
            return False
        with self.lock:
            if not self.connected:
                return False
            
            # Verify connection is still alive
            try:
                account_info = mt5.account_info()
                if account_info is None:
                    self.connected = False
                    return False
                # Verify it's still the right account
                if account_info.login != self.config.mt5_account:
                    self.connected = False
                    return False
                self.last_heartbeat = datetime.now(timezone.utc)
                return True
            except:
                self.connected = False
                return False
    
    def get_account_info(self):
        """Get account info"""
        if not self.is_connected():
            return None
        return mt5.account_info()
    
    def get_positions(self):
        """Get open positions"""
        if not self.is_connected():
            return []
        positions = mt5.positions_get(symbol=self.config.symbol)
        return positions if positions else []
    
    def get_rates(self, timeframe_str: str, count: int):
        """Get market rates"""
        if not self.is_connected():
            return None
        timeframe = mt5.TIMEFRAME_M1 if timeframe_str == "M1" else mt5.TIMEFRAME_M5
        return mt5.copy_rates_from_pos(self.config.symbol, timeframe, 0, count)
    
    def place_order(self, action: str, sl_pips: int, tp_pips: int, base_balance: float, base_lot_size: float):
        """Place order"""
        if not self.is_connected():
            return {'success': False, 'reason': 'Not connected'}
        
        try:
            account_info = mt5.account_info()
            if not account_info:
                return {'success': False, 'reason': 'Account info unavailable'}
            
            # Calculate lot size
            current_balance = account_info.balance
            lot_size = round((current_balance / base_balance) * base_lot_size, 2)
            
            symbol_info = mt5.symbol_info(self.config.symbol)
            if not symbol_info:
                return {'success': False, 'reason': 'Symbol info unavailable'}
            
            min_lot = symbol_info.volume_min
            lot_size = max(lot_size, min_lot)
            
            # Calculate SL/TP
            point = symbol_info.point
            digits = symbol_info.digits
            if point == 0:
                return {'success': False, 'reason': 'Point value unavailable'}
            
            pip_size = point * (10 ** (digits - 2))
            sl_offset = sl_pips * pip_size
            tp_offset = tp_pips * pip_size
            
            # Get current price
            tick = mt5.symbol_info_tick(self.config.symbol)
            if not tick:
                return {'success': False, 'reason': 'Tick info unavailable'}
            
            price = tick.ask if action == "BUY" else tick.bid
            sl = price - sl_offset if action == "BUY" else price + sl_offset
            tp = price + tp_offset if action == "BUY" else price - tp_offset
            
            # Check for opposite direction positions
            positions = mt5.positions_get(symbol=self.config.symbol)
            if positions:
                has_buy = any(pos.type == mt5.ORDER_TYPE_BUY for pos in positions)
                has_sell = any(pos.type == mt5.ORDER_TYPE_SELL for pos in positions)
                if action == "BUY" and has_sell:
                    return {'success': False, 'reason': 'Opposite direction blocked'}
                if action == "SELL" and has_buy:
                    return {'success': False, 'reason': 'Opposite direction blocked'}
            
            # Place order
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": self.config.symbol,
                "volume": lot_size,
                "type": mt5.ORDER_TYPE_BUY if action == "BUY" else mt5.ORDER_TYPE_SELL,
                "price": price,
                "sl": sl,
                "tp": tp,
                "deviation": 20,
                "magic": 234000,
                "comment": "TFT Trade",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            result = mt5.order_send(request)
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                return {'success': False, 'reason': result.comment}
            
            return {
                'success': True,
                'lot_size': lot_size,
                'entry_price': price,
                'ticket': result.order
            }
        except Exception as e:
            return {'success': False, 'reason': str(e)}
    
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

class MT5ConnectionManager:
    """Manages all MT5 connections
    
    NOTE: MT5 library limitations may require careful connection management.
    Each client connection is managed separately, but MT5 may not support
    true multi-connection. Consider connection pooling or sequential management
    if issues arise with multiple simultaneous clients.
    """
    def __init__(self):
        self.connections: Dict[int, MT5Connection] = {}
        self.lock = threading.Lock()
    
    def get_connection(self, user_id: int) -> Optional[MT5Connection]:
        """Get or create MT5 connection for user"""
        with self.lock:
            if user_id in self.connections:
                conn = self.connections[user_id]
                if conn.is_connected():
                    return conn
                else:
                    # Reconnect
                    conn.disconnect()
            
            # Create new connection
            db = SessionLocal()
            try:
                config = db.query(TradingConfig).filter(TradingConfig.user_id == user_id).first()
                if not config:
                    return None
                
                conn = MT5Connection(user_id, config)
                if conn.connect():
                    self.connections[user_id] = conn
                    return conn
                return None
            finally:
                db.close()
    
    def disconnect(self, user_id: int):
        """Disconnect user's MT5 connection"""
        with self.lock:
            if user_id in self.connections:
                self.connections[user_id].connected = False
                del self.connections[user_id]
                # Only shutdown if this was the last connection
                if len(self.connections) == 0 and mt5 is not None:
                    try:
                        mt5.shutdown()
                    except Exception:
                        pass
    
    def disconnect_all(self):
        """Disconnect all connections"""
        with self.lock:
            self.connections.clear()
            if mt5 is not None:
                try:
                    mt5.shutdown()
                except Exception:
                    pass
    
    def health_check(self):
        """Health check all connections"""
        with self.lock:
            disconnected = []
            for user_id, conn in self.connections.items():
                if not conn.is_connected():
                    disconnected.append(user_id)
            
            for user_id in disconnected:
                del self.connections[user_id]

# Global connection manager instance
_connection_manager = None

def get_connection_manager() -> MT5ConnectionManager:
    """Get global connection manager"""
    global _connection_manager
    if _connection_manager is None:
        _connection_manager = MT5ConnectionManager()
    return _connection_manager
