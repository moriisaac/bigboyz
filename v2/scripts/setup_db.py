#!/usr/bin/env python3
"""
Database setup script
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from server.utils.database import init_db
from server.models.user import User, UserRole
from server.utils.auth import hash_password

def create_default_admin():
    """Create default admin user"""
    from server.utils.database import SessionLocal
    
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.username == 'admin').first()
        if not admin:
            admin = User(
                username='admin',
                email='admin@huggingtrade.com',
                password_hash=hash_password('admin123'),
                role=UserRole.ADMIN
            )
            db.add(admin)
            db.commit()
            print("Default admin created: admin/admin123")
        else:
            print("Admin user already exists")
    finally:
        db.close()

if __name__ == '__main__':
    print("Initializing database...")
    init_db()
    print("Database initialized")
    
    print("Creating default admin user...")
    create_default_admin()
    print("Setup complete!")





