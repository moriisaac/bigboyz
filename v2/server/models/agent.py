"""
Agent model for client VPS agents
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from server.models import Base
from datetime import datetime

class Agent(Base):
    __tablename__ = 'agents'
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    agent_key = Column(String(255), unique=True, index=True, nullable=False)  # API key for agent
    name = Column(String(100), nullable=False)
    hostname = Column(String(255))
    ip_address = Column(String(50))
    is_active = Column(Boolean, default=True, nullable=False)
    last_heartbeat = Column(DateTime)
    version = Column(String(50), default='1.0.0')
    status = Column(String(50), default='offline')  # online, offline, error
    error_message = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="agents")
    
    def __repr__(self):
        return f"<Agent(id={self.id}, name={self.name}, status={self.status})>"





