"""
Authentication API endpoints
"""
from flask import Blueprint, request, jsonify
from server.utils.database import get_db
from server.models.user import User, UserRole
from server.utils.auth import hash_password, verify_password, generate_jwt_token

auth_bp = Blueprint('auth', __name__, url_prefix='/api/v1/auth')

@auth_bp.route('/login', methods=['POST'])
def login():
    """Client/Admin login"""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'error': 'Username and password required'}), 400
    
    db = next(get_db())
    try:
        user = db.query(User).filter(User.username == username).first()
        if not user or not verify_password(password, user.password_hash):
            return jsonify({'error': 'Invalid credentials'}), 401
        
        if not user.is_active:
            return jsonify({'error': 'Account is inactive'}), 403
        
        token = generate_jwt_token(user.id, user.role)
        
        return jsonify({
            'token': token,
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'role': user.role.value
            }
        })
    finally:
        db.close()

@auth_bp.route('/register', methods=['POST'])
def register():
    """Register new client (admin only, but endpoint exists)"""
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    role = data.get('role', 'client')
    
    if not username or not email or not password:
        return jsonify({'error': 'Username, email, and password required'}), 400
    
    db = next(get_db())
    try:
        # Check if user exists
        if db.query(User).filter((User.username == username) | (User.email == email)).first():
            return jsonify({'error': 'Username or email already exists'}), 400
        
        user_role = UserRole.CLIENT if role == 'client' else UserRole.ADMIN
        user = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            role=user_role
        )
        
        db.add(user)
        db.commit()
        db.refresh(user)
        
        token = generate_jwt_token(user.id, user.role)
        
        return jsonify({
            'token': token,
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'role': user.role.value
            }
        }), 201
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        db.close()





