from passlib.context import CryptContext

# Create password context for hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Bcrypt has a 72-byte limit for passwords
BCRYPT_MAX_PASSWORD_LENGTH = 72


def validate_password_length(password: str) -> str:
    """
    Validate and truncate password to bcrypt's 72-byte limit.
    Returns the password (truncated if necessary).
    """
    password_bytes = password.encode('utf-8')
    if len(password_bytes) > BCRYPT_MAX_PASSWORD_LENGTH:
        # Truncate to 72 bytes
        truncated = password_bytes[:BCRYPT_MAX_PASSWORD_LENGTH].decode('utf-8', errors='ignore')
        return truncated
    return password


def hash_password(password: str) -> str:
    """
    Hash a password using bcrypt.
    Passwords longer than 72 bytes will be truncated.
    """
    # Ensure password doesn't exceed bcrypt's 72-byte limit
    password = validate_password_length(password)
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a password against a hash.
    Passwords longer than 72 bytes will be truncated before verification.
    """
    # Truncate password to match what was stored (if it was truncated)
    plain_password = validate_password_length(plain_password)
    return pwd_context.verify(plain_password, hashed_password)


