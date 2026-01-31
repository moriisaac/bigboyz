"""
Prediction log model
"""
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship
from server.models import Base
from datetime import datetime

class Prediction(Base):
    __tablename__ = 'predictions'
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    
    timestamp = Column(DateTime, nullable=False, index=True)
    median_return = Column(Float, nullable=False)
    bullish_signal = Column(Boolean, default=False)
    bearish_signal = Column(Boolean, default=False)
    open_trades = Column(Integer, default=0)
    action = Column(String(20))  # BUY, SELL, None
    flipped = Column(Boolean, default=False)
    executed = Column(Boolean, default=False)
    lot_size = Column(Float, default=0.0)
    entry_price = Column(Float, default=0.0)
    paused = Column(Boolean, default=False)
    flip_consecutive = Column(Integer, default=0)
    pause_flips = Column(Boolean, default=False)
    roc = Column(Float, default=0.0)
    
    # Additional data as JSON
    extra_data = Column(JSON, default={})
    
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="predictions")
    
    def to_dict(self):
        """Convert to dictionary"""
        return {
            'id': self.id,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'median_return': self.median_return,
            'bullish_signal': self.bullish_signal,
            'bearish_signal': self.bearish_signal,
            'open_trades': self.open_trades,
            'action': self.action,
            'flipped': self.flipped,
            'executed': self.executed,
            'lot_size': self.lot_size,
            'entry_price': self.entry_price,
            'paused': self.paused,
            'flip_consecutive': self.flip_consecutive,
            'pause_flips': self.pause_flips,
            'roc': self.roc,
            **self.extra_data
        }





