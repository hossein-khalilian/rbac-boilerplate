from fastapi import APIRouter, Depends

from app.utils.auth import get_current_user

router = APIRouter(tags=["main"])


@router.get("/")
async def root():
    """Root endpoint"""
    return {"message": "Welcome to RBAC Quick Start API"}


@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}


@router.get("/protected")
async def protected_route(current_user: dict = Depends(get_current_user)):
    """
    Example protected route that requires authentication.
    Requires Bearer token in Authorization header.
    """
    return {
        "message": "This is a protected route",
        "user": current_user["username"],
        "info": "You have successfully authenticated with JWT token"
    }


