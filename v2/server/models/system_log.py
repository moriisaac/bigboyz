"""
System log model with retention policy
"""
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Index
from sqlalchemy.orm import relationship
from server.models import Base
from datetime import datetime

class SystemLog(Base):
    __tablename__ = 'system_logs'
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=True, index=True)  # Null for system-wide logs
    message = Column(Text, nullable=False)
    level = Column(String(20), default='INFO')  # INFO, WARNING, ERROR, DEBUG
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    
    # Index for efficient cleanup queries
    __table_args__ = (
        Index('idx_system_logs_created_at', 'created_at'),
    )
    
    # Relationships
    user = relationship("User", foreign_keys=[user_id])
    
    def __repr__(self):
        return f"<SystemLog(id={self.id}, level={self.level}, created_at={self.created_at})>"





