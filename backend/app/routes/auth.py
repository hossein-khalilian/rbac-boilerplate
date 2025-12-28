from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status, Form
from pydantic import EmailStr

from app.models import Token, UserInfo, UserRegister
from app.utils.auth import get_current_user
from app.utils.jwt import create_access_token
from app.utils.config import config
from app.utils.user_service import create_user, verify_user_credentials

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRegister, status_code=status.HTTP_201_CREATED)
async def register(
    email: EmailStr = Form(...),
    password: str = Form(..., min_length=6)
):
    """
    Register a new user with email and password.
    Send email and password in form data.
    Returns confirmation message.
    
    Note: Passwords longer than 72 bytes will be truncated automatically.
    """
    # Validate password length (bcrypt limit is 72 bytes)
    password_bytes = password.encode('utf-8')
    if len(password_bytes) > 72:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password cannot be longer than 72 bytes. Please use a shorter password."
        )
    
    try:
        create_user(email, password)
        return {
            "email": email,
            "message": "User registered successfully"
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/login", response_model=Token)
async def login(
    email: EmailStr = Form(...),
    password: str = Form(...)
):
    """
    Login endpoint to get JWT token.
    Send email and password in form data.
    Returns JWT token that should be used in Bearer header.
    """
    # Verify user credentials
    user = verify_user_credentials(email, password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Create access token
    access_token_expires = timedelta(
        minutes=config.get("jwt_access_token_expire_minutes", 30)
    )
    access_token = create_access_token(
        data={"sub": email},
        expires_delta=access_token_expires
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


@router.get("/me", response_model=UserInfo)
async def get_current_user_info(current_user: dict = Depends(get_current_user)):
    """
    Get current authenticated user information.
    Requires Bearer token in Authorization header.
    """
    return UserInfo(
        username=current_user["username"],
        payload=current_user["payload"]
    )

