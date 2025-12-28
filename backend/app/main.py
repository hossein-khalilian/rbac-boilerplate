from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import auth, main, organization, platform
from app.utils.casbin_enforcer import init_default_policies
from app.utils.database import close_mongo_connection, connect_to_mongo

app = FastAPI(
    title="RBAC Quick Start API",
    description="A simple FastAPI application for RBAC",
    version="1.0.0",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    """Initialize MongoDB connection and Casbin policies on startup"""
    connect_to_mongo()
    # Initialize default Casbin policies for platform and organization RBAC
    init_default_policies()


@app.on_event("shutdown")
async def shutdown_event():
    """Close MongoDB connection on shutdown"""
    close_mongo_connection()


# Include routers
app.include_router(main.router)
app.include_router(auth.router)
app.include_router(platform.router)
app.include_router(organization.router)
