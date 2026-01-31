"""
Trade history model
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Enum, BigInteger
from sqlalchemy.orm import relationship
from server.models import Base
import enum
from datetime import datetime

class TradeType(enum.Enum):
    BUY = "BUY"
    SELL = "SELL"

class TradeStatus(enum.Enum):
    OPEN = "open"
    CLOSED = "closed"
    CANCELLED = "cancelled"

class Trade(Base):
    __tablename__ = 'trades'
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    agent_id = Column(Integer, ForeignKey('agents.id'), nullable=True)
    
    # MT5 Trade Info
    ticket = Column(BigInteger, unique=True, index=True, nullable=False)
    trade_type = Column(Enum(TradeType), nullable=False)
    symbol = Column(String(50), nullable=False)
    volume = Column(Float, nullable=False)
    entry_price = Column(Float, nullable=False)
    current_price = Column(Float)
    stop_loss = Column(Float)
    take_profit = Column(Float)
    
    # Trade Status
    status = Column(Enum(TradeStatus), default=TradeStatus.OPEN, nullable=False)
    profit = Column(Float, default=0.0)
    
    # Timestamps
    opened_at = Column(DateTime, nullable=False, index=True)
    closed_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="trades")
    
    def __repr__(self):
        return f"<Trade(ticket={self.ticket}, type={self.trade_type}, status={self.status})>"





