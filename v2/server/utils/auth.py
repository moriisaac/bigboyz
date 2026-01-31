"""
Authentication and authorization utilities
"""
import jwt
import secrets
import hashlib
from datetime import datetime, timedelta
from functools import wraps
from flask import request, jsonify, g
from server.models.user import UserRole

# JWT Configuration
JWT_SECRET = secrets.token_urlsafe(32)  # In production, use env variable
JWT_ALGORITHM = 'HS256'
JWT_EXPIRATION_HOURS = 24

def hash_password(password: str) -> str:
    """Hash password using SHA256"""
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password: str, password_hash: str) -> bool:
    """Verify password against hash"""
    return hash_password(password) == password_hash

def generate_jwt_token(user_id: int, role: UserRole) -> str:
    """Generate JWT token for user"""
    payload = {
        'user_id': user_id,
        'role': role.value,
        'exp': datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS),
        'iat': datetime.utcnow()
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def verify_jwt_token(token: str) -> dict:
    """Verify and decode JWT token"""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

def generate_agent_key() -> str:
    """Generate secure API key for agent"""
    return secrets.token_urlsafe(32)

def require_auth(f):
    """Decorator to require authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = request.headers.get('Authorization')
        if not token:
            return jsonify({'error': 'Authorization token required'}), 401
        
        # Remove 'Bearer ' prefix if present
        if token.startswith('Bearer '):
            token = token[7:]
        
        payload = verify_jwt_token(token)
        if not payload:
            return jsonify({'error': 'Invalid or expired token'}), 401
        
        g.user_id = payload['user_id']
        g.user_role = payload['role']
        return f(*args, **kwargs)
    return decorated_function

def require_role(*allowed_roles):
    """Decorator to require specific role(s)"""
    def decorator(f):
        @wraps(f)
        @require_auth
        def decorated_function(*args, **kwargs):
            if g.user_role not in [r.value for r in allowed_roles]:
                return jsonify({'error': 'Insufficient permissions'}), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def require_agent_auth(f):
    """Decorator for agent authentication using API key"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        from server.utils.database import get_db
        from server.models.agent import Agent
        
        api_key = request.headers.get('X-Agent-Key')
        if not api_key:
            return jsonify({'error': 'Agent API key required'}), 401
        
        db = next(get_db())
        agent = db.query(Agent).filter(Agent.agent_key == api_key).first()
        if not agent or not agent.is_active:
            db.close()
            return jsonify({'error': 'Invalid or inactive agent key'}), 401
        
        g.agent_id = agent.id
        g.user_id = agent.user_id
        g.agent = agent
        db.close()
        return f(*args, **kwargs)
    return decorated_function





