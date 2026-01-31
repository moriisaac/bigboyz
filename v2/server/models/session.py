"""
Trading session model
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from server.models import Base
from datetime import datetime

class TradingSession(Base):
    __tablename__ = 'trading_sessions'
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False, index=True)
    agent_id = Column(Integer, ForeignKey('agents.id'), nullable=True)
    
    is_running = Column(Boolean, default=False, nullable=False)
    started_at = Column(DateTime)
    stopped_at = Column(DateTime)
    
    # Session state
    flip_consecutive = Column(Integer, default=0)
    pause_flips = Column(Boolean, default=False)
    
    # Additional state as JSON
    state = Column(JSON, default={})
    
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="sessions")
    
    def __repr__(self):
        return f"<TradingSession(id={self.id}, user_id={self.user_id}, is_running={self.is_running})>"





