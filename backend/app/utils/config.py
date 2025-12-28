import os

from dotenv import load_dotenv

load_dotenv()


config = {
    # MongoDB
    "MONGO_URI": os.environ.get("MONGO_URI") or "mongodb://localhost:27017",
    "MONGO_DB_NAME": os.environ.get("MONGO_DB_NAME"),
    # JWT
    "JWT_SECRET_KEY": os.environ.get("JWT_SECRET_KEY")
    or "your-secret-key-change-in-production",
    "JWT_ACCESS_TOKEN_EXPIRE_MINUTES": int(
        os.environ.get("JWT_ACCESS_TOKEN_EXPIRE_MINUTES") or 30
    ),
    "JWT_ALGORITHM": os.environ.get("JWT_ALGORITHM") or "HS256",
}

# Normalize keys to lowercase for easier access (existing behavior)
config = {key.lower(): value for key, value in config.items()}
