"""
Security utilities and middleware for LinkedIn Agent
"""
import functools
import hashlib
import hmac
import time
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Callable
import jwt
from flask import request, jsonify, g
from werkzeug.security import generate_password_hash, check_password_hash

from .config import config
from .logging_config import get_logger

logger = get_logger(__name__)

class SecurityError(Exception):
    """Security-related error"""
    pass

class RateLimitExceeded(SecurityError):
    """Rate limit exceeded error"""
    pass

class AuthenticationError(SecurityError):
    """Authentication error"""
    pass

class ValidationError(SecurityError):
    """Input validation error"""
    pass

# JWT token management
def generate_jwt_token(user_id: str, expires_in: int = 3600) -> str:
    """Generate JWT token for user"""
    payload = {
        "user_id": user_id,
        "exp": datetime.utcnow() + timedelta(seconds=expires_in),
        "iat": datetime.utcnow(),
        "iss": "linkedin-agent"
    }
    
    return jwt.encode(payload, config.security.jwt_secret, algorithm="HS256")

def verify_jwt_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify JWT token and return payload"""
    try:
        payload = jwt.decode(
            token, 
            config.security.jwt_secret, 
            algorithms=["HS256"],
            issuer="linkedin-agent"
        )
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("JWT token expired")
        return None
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid JWT token: {e}")
        return None

# Password utilities
def hash_password(password: str) -> str:
    """Hash password using werkzeug"""
    return generate_password_hash(password)

def verify_password(password: str, password_hash: str) -> bool:
    """Verify password against hash"""
    return check_password_hash(password_hash, password)

# Input validation
def validate_required_fields(data: Dict[str, Any], required_fields: list[str]) -> None:
    """Validate required fields in request data"""
    missing_fields = [field for field in required_fields if field not in data or not data[field]]
    
    if missing_fields:
        raise ValidationError(f"Missing required fields: {', '.join(missing_fields)}")

def validate_string_length(value: str, field_name: str, min_length: int = 0, max_length: int = 10000) -> None:
    """Validate string length"""
    if len(value) < min_length:
        raise ValidationError(f"{field_name} must be at least {min_length} characters")
    
    if len(value) > max_length:
        raise ValidationError(f"{field_name} must be at most {max_length} characters")

def validate_email(email: str) -> None:
    """Basic email validation"""
    import re
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(pattern, email):
        raise ValidationError("Invalid email format")

def sanitize_string(value: str) -> str:
    """Sanitize string input"""
    # Remove potentially dangerous characters
    import re
    # Allow letters, numbers, spaces, basic punctuation
    sanitized = re.sub(r'[^\w\s\-.,!?@#$%&*()+=:;\'"/<>]', '', value)
    return sanitized.strip()

# Rate limiting (simple in-memory implementation)
_rate_limit_store: Dict[str, list[float]] = {}

def check_rate_limit(identifier: str, limit: str = None) -> bool:
    """Check if request is within rate limit"""
    if not limit:
        limit = config.security.rate_limit
    
    # Parse limit (e.g., "100/hour", "10/minute")
    try:
        count, period = limit.split("/")
        count = int(count)
        
        if period == "minute":
            window = 60
        elif period == "hour":
            window = 3600
        elif period == "day":
            window = 86400
        else:
            window = 3600  # Default to hour
    except ValueError:
        logger.error(f"Invalid rate limit format: {limit}")
        return True  # Allow request if config is invalid
    
    now = time.time()
    
    # Clean old entries and check current count
    if identifier in _rate_limit_store:
        _rate_limit_store[identifier] = [
            timestamp for timestamp in _rate_limit_store[identifier]
            if now - timestamp < window
        ]
        
        if len(_rate_limit_store[identifier]) >= count:
            return False
    else:
        _rate_limit_store[identifier] = []
    
    # Add current request
    _rate_limit_store[identifier].append(now)
    return True

# Authentication decorators
def require_auth(f: Callable) -> Callable:
    """Decorator to require authentication"""
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
        # Check for JWT token in Authorization header
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            logger.warning(f"Missing or invalid authorization header from {request.remote_addr}")
            return jsonify({"error": "Authentication required"}), 401
        
        token = auth_header.split(" ")[1]
        payload = verify_jwt_token(token)
        
        if not payload:
            logger.warning(f"Invalid JWT token from {request.remote_addr}")
            return jsonify({"error": "Invalid or expired token"}), 401
        
        # Store user info in request context
        g.current_user_id = payload["user_id"]
        g.token_payload = payload
        
        return f(*args, **kwargs)
    
    return decorated_function

def require_rate_limit(limit: str = None) -> Callable:
    """Decorator to enforce rate limiting"""
    def decorator(f: Callable) -> Callable:
        @functools.wraps(f)
        def decorated_function(*args, **kwargs):
            # Use IP address as identifier (could be enhanced with user ID)
            identifier = request.remote_addr
            
            # Use user ID if authenticated
            if hasattr(g, 'current_user_id'):
                identifier = f"user:{g.current_user_id}"
            
            if not check_rate_limit(identifier, limit):
                logger.warning(f"Rate limit exceeded for {identifier}")
                return jsonify({"error": "Rate limit exceeded"}), 429
            
            return f(*args, **kwargs)
        
        return decorated_function
    return decorator

# Request validation
def validate_request_data(schema: Dict[str, Any]) -> Callable:
    """Decorator to validate request JSON data against schema"""
    def decorator(f: Callable) -> Callable:
        @functools.wraps(f)
        def decorated_function(*args, **kwargs):
            if not request.is_json:
                return jsonify({"error": "Content-Type must be application/json"}), 400
            
            data = request.get_json()
            if not data:
                return jsonify({"error": "Request body is required"}), 400
            
            try:
                # Validate required fields
                if "required" in schema:
                    validate_required_fields(data, schema["required"])
                
                # Validate field types and constraints
                if "fields" in schema:
                    for field_name, field_config in schema["fields"].items():
                        if field_name in data:
                            value = data[field_name]
                            
                            # Type validation
                            if "type" in field_config:
                                expected_type = field_config["type"]
                                if expected_type == "string" and not isinstance(value, str):
                                    raise ValidationError(f"{field_name} must be a string")
                                elif expected_type == "integer" and not isinstance(value, int):
                                    raise ValidationError(f"{field_name} must be an integer")
                                elif expected_type == "boolean" and not isinstance(value, bool):
                                    raise ValidationError(f"{field_name} must be a boolean")
                            
                            # String length validation
                            if isinstance(value, str) and "length" in field_config:
                                length_config = field_config["length"]
                                min_len = length_config.get("min", 0)
                                max_len = length_config.get("max", 10000)
                                validate_string_length(value, field_name, min_len, max_len)
                
                # Store validated data
                g.validated_data = data
                
            except ValidationError as e:
                logger.warning(f"Validation error: {e}")
                return jsonify({"error": str(e)}), 400
            
            return f(*args, **kwargs)
        
        return decorated_function
    return decorator

# CSRF protection
def generate_csrf_token() -> str:
    """Generate CSRF token"""
    import secrets
    return secrets.token_urlsafe(32)

def verify_csrf_token(token: str, expected_token: str) -> bool:
    """Verify CSRF token"""
    return hmac.compare_digest(token, expected_token)

# Content Security Policy
def get_csp_header() -> str:
    """Get Content Security Policy header"""
    csp_directives = [
        "default-src 'self'",
        "script-src 'self' 'unsafe-inline' cdn.jsdelivr.net",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: https:",
        "font-src 'self' data:",
        "connect-src 'self'",
        "frame-ancestors 'none'",
        "base-uri 'self'",
        "form-action 'self'"
    ]
    
    return "; ".join(csp_directives)

# Security headers middleware
def add_security_headers(response):
    """Add security headers to response"""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = get_csp_header()
    
    if config.environment == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    
    return response
