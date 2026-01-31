"""
Lightweight MT5 Agent for Client VPS
Connects to central server and executes trading commands
"""
import time
import json
import requests
import socket
import sys
from datetime import datetime, timezone
import MetaTrader5 as mt5
import pandas as pd

class TradingAgent:
    def __init__(self, server_url, agent_key, agent_name='MT5-Agent'):
        self.server_url = server_url.rstrip('/')
        self.agent_key = agent_key
        self.agent_name = agent_name
        self.mt5_connected = False
        self.config = None
        self.session_state = None
        self.running = False
        
    def connect_mt5(self, account, password, server, symbol):
        """Connect to MT5 terminal"""
        if mt5.account_info() is not None:
            # Already logged in manually
            self.mt5_connected = True
            mt5.symbol_select(symbol, True)
            return True
        
        # Try auto-login
        if not mt5.initialize(login=account, server=server, password=password):
            code, msg = mt5.last_error()
            print(f"MT5 init failed: Code {code}: {msg}")
            return False
        
        if mt5.account_info() is None:
            mt5.shutdown()
            return False
        
        self.mt5_connected = True
        mt5.symbol_select(symbol, True)
        return True
    
    def register(self):
        """Register agent with server"""
        # This would typically require user_id - for now, we'll use a registration endpoint
        # In production, this should be done through the web interface
        try:
            response = requests.post(
                f"{self.server_url}/api/v1/agent/register",
                json={
                    'name': self.agent_name,
                    'user_id': 1  # This should come from config or registration
                },
                timeout=10
            )
            if response.status_code == 201:
                data = response.json()
                self.agent_key = data.get('agent_key', self.agent_key)
                print(f"Agent registered: {data.get('agent_id')}")
                return True
            elif response.status_code == 200:
                # Already registered
                data = response.json()
                self.agent_key = data.get('agent_key', self.agent_key)
                return True
            else:
                print(f"Registration failed: {response.text}")
                return False
        except Exception as e:
            print(f"Registration error: {e}")
            return False
    
    def heartbeat(self):
        """Send heartbeat to server"""
        try:
            headers = {'X-Agent-Key': self.agent_key}
            headers['X-Hostname'] = socket.gethostname()
            
            response = requests.post(
                f"{self.server_url}/api/v1/agent/heartbeat",
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                self.config = data.get('config')
                self.session_state = data.get('session_state')
                
                # Connect to MT5 if config available
                if self.config and not self.mt5_connected:
                    self.connect_mt5(
                        self.config['MT5_ACCOUNT'],
                        self.config['MT5_PASSWORD'],
                        self.config['MT5_SERVER'],
                        self.config['SYMBOL']
                    )
                
                return data.get('session_active', False)
            else:
                print(f"Heartbeat failed: {response.text}")
                return False
        except Exception as e:
            print(f"Heartbeat error: {e}")
            return False
    
    def get_account_info(self):
        """Get MT5 account info"""
        if not self.mt5_connected:
            return None
        
        info = mt5.account_info()
        if not info:
            return None
        
        return {
            'balance': info.balance,
            'equity': info.equity,
            'margin': info.margin,
            'margin_free': info.margin_free,
            'leverage': info.leverage
        }
    
    def get_positions(self):
        """Get open positions"""
        if not self.mt5_connected or not self.config:
            return []
        
        positions = mt5.positions_get(symbol=self.config['SYMBOL'])
        if not positions:
            return []
        
        return [{
            'ticket': pos.ticket,
            'type': 'BUY' if pos.type == mt5.ORDER_TYPE_BUY else 'SELL',
            'volume': pos.volume,
            'entry_price': pos.price_open,
            'current_price': pos.price_current,
            'profit': pos.profit,
            'time': pos.time,
            'symbol': pos.symbol,
            'stop_loss': pos.sl,
            'take_profit': pos.tp
        } for pos in positions]
    
    def place_order(self, action, symbol, sl_pips, tp_pips, base_balance, base_lot_size):
        """Place order via MT5"""
        if not self.mt5_connected:
            return {'success': False, 'reason': 'MT5 not connected'}
        
        try:
            account_info = mt5.account_info()
            if not account_info:
                return {'success': False, 'reason': 'Account info unavailable'}
            
            # Calculate lot size
            current_balance = account_info.balance
            lot_size = round((current_balance / base_balance) * base_lot_size, 2)
            
            symbol_info = mt5.symbol_info(symbol)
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
            tick = mt5.symbol_info_tick(symbol)
            if not tick:
                return {'success': False, 'reason': 'Tick info unavailable'}
            
            price = tick.ask if action == "BUY" else tick.bid
            sl = price - sl_offset if action == "BUY" else price + sl_offset
            tp = price + tp_offset if action == "BUY" else price - tp_offset
            
            # Place order
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": symbol,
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
    
    def fetch_market_data(self, symbol, timeframe_str, bars_count):
        """Fetch market data from MT5"""
        if not self.mt5_connected:
            return None
        
        timeframe = mt5.TIMEFRAME_M1 if timeframe_str == "M1" else mt5.TIMEFRAME_M5
        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, bars_count)
        
        if rates is None:
            return None
        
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
        
        return df
    
    def send_market_data(self, df):
        """Send market data to server for prediction"""
        try:
            # Convert DataFrame to JSON
            data = df.reset_index()
            data['timestamp'] = data['timestamp'].astype(str)
            market_data = data.to_dict('records')
            
            # This would be a new endpoint on the server
            # For now, we'll just log it
            print(f"Sending {len(market_data)} bars to server")
            return True
        except Exception as e:
            print(f"Error sending market data: {e}")
            return False
    
    def update_positions(self):
        """Update positions on server"""
        try:
            positions = self.get_positions()
            headers = {'X-Agent-Key': self.agent_key}
            
            response = requests.post(
                f"{self.server_url}/api/v1/agent/positions",
                headers=headers,
                json={'positions': positions},
                timeout=10
            )
            
            return response.status_code == 200
        except Exception as e:
            print(f"Error updating positions: {e}")
            return False
    
    def update_account_info(self):
        """Update account info on server"""
        try:
            account_info = self.get_account_info()
            if not account_info:
                return False
            
            headers = {'X-Agent-Key': self.agent_key}
            response = requests.post(
                f"{self.server_url}/api/v1/agent/account",
                headers=headers,
                json=account_info,
                timeout=10
            )
            
            return response.status_code == 200
        except Exception as e:
            print(f"Error updating account info: {e}")
            return False
    
    def run(self):
        """Main agent loop"""
        print(f"Starting agent: {self.agent_name}")
        self.running = True
        
        # Register agent
        if not self.register():
            print("Failed to register agent")
            return
        
        loop_count = 0
        while self.running:
            try:
                loop_count += 1
                
                # Send heartbeat
                session_active = self.heartbeat()
                
                if not session_active:
                    time.sleep(10)  # Wait if no active session
                    continue
                
                if not self.config:
                    time.sleep(5)
                    continue
                
                # Update account info and positions
                self.update_account_info()
                self.update_positions()
                
                # Fetch market data
                df = self.fetch_market_data(
                    self.config['SYMBOL'],
                    self.config['TIMEFRAME'],
                    self.config['BARS_TO_FETCH']
                )
                
                if df is not None and len(df) > 0:
                    # Send market data to server for prediction
                    # Server will determine action and send back via command queue
                    self.send_market_data(df)
                
                # Poll for commands (simplified - in production, use WebSocket or queue)
                # For now, server determines action and we execute immediately
                
                # Sleep for loop interval
                interval = self.config.get('LOOP_INTERVAL_SECONDS', 60)
                time.sleep(interval)
                
            except KeyboardInterrupt:
                print("Agent stopped by user")
                self.running = False
                break
            except Exception as e:
                print(f"Agent loop error: {e}")
                time.sleep(5)
        
        # Cleanup
        if self.mt5_connected:
            mt5.shutdown()
        print("Agent stopped")

def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description='MT5 Trading Agent')
    parser.add_argument('--server', required=True, help='Central server URL')
    parser.add_argument('--key', required=True, help='Agent API key')
    parser.add_argument('--name', default='MT5-Agent', help='Agent name')
    
    args = parser.parse_args()
    
    agent = TradingAgent(args.server, args.key, args.name)
    agent.run()

if __name__ == '__main__':
    main()





