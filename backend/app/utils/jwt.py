from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from app.utils.config import config


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token"""
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=config.get("jwt_access_token_expire_minutes", 30)
        )
    
    to_encode.update({"exp": expire})
    
    encoded_jwt = jwt.encode(
        to_encode,
        config.get("jwt_secret_key", "secret"),
        algorithm=config.get("jwt_algorithm", "HS256")
    )
    
    return encoded_jwt


def verify_token(token: str) -> Optional[dict]:
    """Verify and decode a JWT token"""
    try:
        payload = jwt.decode(
            token,
            config.get("jwt_secret_key", "secret"),
            algorithms=[config.get("jwt_algorithm", "HS256")]
        )
        return payload
    except JWTError:
        return None



