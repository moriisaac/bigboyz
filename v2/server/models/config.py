"""
Trading configuration model
"""
from sqlalchemy import Column, Integer, String, Float, ForeignKey, JSON, DateTime
from sqlalchemy.orm import relationship
from server.models import Base
from datetime import datetime

class TradingConfig(Base):
    __tablename__ = 'trading_configs'
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), unique=True, nullable=False)
    
    # MT5 Connection
    symbol = Column(String(50), default='XAUUSDm', nullable=False)
    mt5_account = Column(Integer, nullable=False)
    mt5_password = Column(String(255), nullable=False)
    mt5_server = Column(String(255), nullable=False)
    
    # Trading Parameters
    base_balance = Column(Float, default=1000.0, nullable=False)
    base_lot_size = Column(Float, default=0.1, nullable=False)
    max_open_trades = Column(Integer, default=4, nullable=False)
    stop_loss_pips = Column(Integer, default=300, nullable=False)
    take_profit_pips = Column(Integer, default=600, nullable=False)
    timeframe = Column(String(10), default='M1', nullable=False)
    bars_to_fetch = Column(Integer, default=10000, nullable=False)
    
    # Thresholds
    normal_low_threshold = Column(Float, default=1e-05, nullable=False)
    normal_high_threshold = Column(Float, default=1.25e-05, nullable=False)
    flip_low_threshold = Column(Float, default=1.55e-05, nullable=False)
    flip_high_threshold = Column(Float, default=2.2e-05, nullable=False)
    flip_max_consecutive = Column(Integer, default=10, nullable=False)
    
    # Timing
    loop_interval_seconds = Column(Integer, default=60, nullable=False)
    
    # Model Parameters
    max_encoder_length = Column(Integer, default=30, nullable=False)
    max_prediction_length = Column(Integer, default=10, nullable=False)
    
    # ROC Parameters
    roc_window = Column(Integer, default=4, nullable=False)
    roc_sensitivity = Column(Float, default=1.0, nullable=False)
    normal_roc_sensitivity = Column(Float, default=0.6, nullable=False)
    roc_trade_sensitivity = Column(Float, default=0.85, nullable=False)
    
    # Additional config as JSON
    extra_config = Column(JSON, default={})
    
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="trading_config")
    
    def to_dict(self):
        """Convert config to dictionary"""
        return {
            'SYMBOL': self.symbol,
            'MT5_ACCOUNT': self.mt5_account,
            'MT5_PASSWORD': self.mt5_password,
            'MT5_SERVER': self.mt5_server,
            'BASE_BALANCE': self.base_balance,
            'BASE_LOT_SIZE': self.base_lot_size,
            'MAX_OPEN_TRADES': self.max_open_trades,
            'STOP_LOSS_PIPS': self.stop_loss_pips,
            'TAKE_PROFIT_PIPS': self.take_profit_pips,
            'TIMEFRAME': self.timeframe,
            'BARS_TO_FETCH': self.bars_to_fetch,
            'NORMAL_LOW_THRESHOLD': self.normal_low_threshold,
            'NORMAL_HIGH_THRESHOLD': self.normal_high_threshold,
            'FLIP_LOW_THRESHOLD': self.flip_low_threshold,
            'FLIP_HIGH_THRESHOLD': self.flip_high_threshold,
            'FLIP_MAX_CONSECUTIVE': self.flip_max_consecutive,
            'LOOP_INTERVAL_SECONDS': self.loop_interval_seconds,
            'MAX_ENCODER_LENGTH': self.max_encoder_length,
            'MAX_PREDICTION_LENGTH': self.max_prediction_length,
            'ROC_WINDOW': self.roc_window,
            'ROC_SENSITIVITY': self.roc_sensitivity,
            'NORMAL_ROC_SENSITIVITY': self.normal_roc_sensitivity,
            'ROC_TRADE_SENSITIVITY': self.roc_trade_sensitivity,
            **self.extra_config
        }





