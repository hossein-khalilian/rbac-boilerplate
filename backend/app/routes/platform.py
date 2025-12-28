"""
Platform-level routes for managing the platform, organizations, and users.
These routes require platform-level permissions.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Form
from pydantic import EmailStr
from typing import Optional

from app.utils.auth import get_current_user
from app.utils.authorization import (
    require_platform_owner,
    require_platform_org_create,
    require_platform_org_read,
    require_platform_org_update,
    require_platform_org_delete,
    require_platform_user_create,
    require_platform_user_read,
    require_platform_user_update,
    require_platform_user_delete,
    require_platform_permission
)
from app.utils.user_service import (
    create_user,
    get_user_by_email,
    get_all_users,
    set_platform_owner_status,
    is_platform_owner,
    delete_user,
    get_user_id_from_email,
    get_users_collection
)
from app.utils.organization_service import (
    create_organization,
    get_all_organizations,
    get_organization_by_id,
    update_organization,
    delete_organization
)
from app.utils.casbin_enforcer import (
    assign_platform_role,
    remove_platform_role,
    check_platform_permission,
    get_user_platform_roles
)

router = APIRouter(prefix="/platform", tags=["platform"])


# ==================== Platform Owner Routes ====================

@router.post("/users/{user_email}/make-platform-owner", status_code=status.HTTP_200_OK)
async def make_platform_owner(
    user_email: EmailStr,
    current_user: dict = Depends(require_platform_owner)
):
    """
    Make a user a platform owner. Platform owner only.
    Platform owners bypass all authorization checks.
    """
    # Check if user exists
    user = get_user_by_email(user_email)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Check if user is already platform owner
    if is_platform_owner(user_email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is already a platform owner"
        )
    
    try:
        updated_user = set_platform_owner_status(user_email, is_platform_owner=True)
        return {
            "email": updated_user["email"],
            "is_platform_owner": True,
            "message": "User is now a platform owner"
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/users/{user_email}/remove-platform-owner", status_code=status.HTTP_200_OK)
async def remove_platform_owner(
    user_email: EmailStr,
    current_user: dict = Depends(require_platform_owner)
):
    """
    Remove platform owner status from a user. Platform owner only.
    Platform owners cannot remove their own platform owner status.
    """
    # Prevent removing own platform owner status
    if user_email == current_user["email"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot remove your own platform owner status"
        )
    
    # Check if user exists
    user = get_user_by_email(user_email)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Check if user is not a platform owner
    if not is_platform_owner(user_email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is not a platform owner"
        )
    
    try:
        updated_user = set_platform_owner_status(user_email, is_platform_owner=False)
        return {
            "email": updated_user["email"],
            "is_platform_owner": False,
            "message": "Platform owner status removed successfully"
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ==================== Platform Role Management ====================

@router.post("/users/{user_email}/assign-role", status_code=status.HTTP_200_OK)
async def assign_platform_role_to_user(
    user_email: EmailStr,
    role: str = Form(...),
    current_user: dict = Depends(require_platform_owner)
):
    """
    Assign a platform role to a user. Platform owner only.
    Valid roles: platform_admin, platform_support
    """
    valid_roles = ["platform_admin", "platform_support"]
    if role not in valid_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role. Must be one of: {', '.join(valid_roles)}"
        )
    
    # Check if user exists
    user = get_user_by_email(user_email)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Ensure user_id is a string (ObjectId gets converted to string)
    user_id = str(user["_id"]) if user.get("_id") else None
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User ID not found"
        )
    
    try:
        assign_platform_role(user_id, role)
        return {
            "email": user_email,
            "role": role,
            "message": f"Platform role {role} assigned successfully"
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to assign role: {str(e)}"
        )


@router.post("/users/{user_email}/remove-role", status_code=status.HTTP_200_OK)
async def remove_platform_role_from_user(
    user_email: EmailStr,
    role: str = Form(...),
    current_user: dict = Depends(require_platform_owner)
):
    """
    Remove a platform role from a user. Platform owner only.
    """
    # Check if user exists
    user = get_user_by_email(user_email)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Ensure user_id is a string (ObjectId gets converted to string)
    user_id = str(user["_id"]) if user.get("_id") else None
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User ID not found"
        )
    
    try:
        remove_platform_role(user_id, role)
        return {
            "email": user_email,
            "role": role,
            "message": f"Platform role {role} removed successfully"
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to remove role: {str(e)}"
        )


# ==================== Organization Management ====================

@router.post("/organizations", status_code=status.HTTP_201_CREATED)
async def create_org(
    name: str = Form(...),
    owner_id: str = Form(...),
    description: str = Form(""),
    current_user: dict = Depends(require_platform_org_create)
):
    """
    Create a new organization. Requires platform permission to create organizations.
    """
    try:
        org = create_organization(name, owner_id, description)
        return {
            "id": org["_id"],
            "name": org["name"],
            "description": org.get("description", ""),
            "owner_id": org["owner_id"],
            "message": "Organization created successfully"
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/organizations", status_code=status.HTTP_200_OK)
async def list_organizations(
    current_user: dict = Depends(require_platform_org_read)
):
    """
    List all organizations. Requires platform permission to read organizations.
    """
    from app.utils.user_service import get_user_by_email
    from bson import ObjectId
    
    orgs = get_all_organizations()
    # Add owner email to each organization for display purposes
    users_collection = get_users_collection()
    for org in orgs:
        owner_id = org.get("owner_id")
        if owner_id:
            try:
                owner_user = users_collection.find_one({"_id": ObjectId(owner_id)})
                if owner_user:
                    org["owner_email"] = owner_user.get("email", "")
            except:
                org["owner_email"] = ""
        else:
            org["owner_email"] = ""
    
    return {
        "organizations": orgs,
        "count": len(orgs)
    }


@router.get("/organizations/{org_id}", status_code=status.HTTP_200_OK)
async def get_org(
    org_id: str,
    current_user: dict = Depends(require_platform_org_read)
):
    """
    Get organization details. Requires platform permission to read organizations.
    """
    from bson import ObjectId
    
    org = get_organization_by_id(org_id)
    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found"
        )
    
    # Add owner_email for display purposes
    owner_id = org.get("owner_id")
    if owner_id:
        try:
            owner_user = users_collection.find_one({"_id": ObjectId(owner_id)})
            if owner_user:
                org["owner_email"] = owner_user.get("email", "")
        except:
            org["owner_email"] = ""
    
    return org


@router.put("/organizations/{org_id}", status_code=status.HTTP_200_OK)
async def update_org(
    org_id: str,
    name: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    current_user: dict = Depends(require_platform_org_update)
):
    """
    Update organization. Requires platform permission to update organizations.
    """
    try:
        org = update_organization(org_id, name=name, description=description)
        return {
            "id": org["_id"],
            "name": org["name"],
            "description": org.get("description", ""),
            "message": "Organization updated successfully"
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.delete("/organizations/{org_id}", status_code=status.HTTP_200_OK)
async def delete_org(
    org_id: str,
    current_user: dict = Depends(require_platform_org_delete)
):
    """
    Delete an organization. Requires platform permission to delete organizations.
    """
    try:
        delete_organization(org_id)
        return {
            "id": org_id,
            "message": "Organization deleted successfully"
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ==================== User Management ====================

@router.post("/users", status_code=status.HTTP_201_CREATED)
async def create_platform_user(
    email: EmailStr = Form(...),
    password: str = Form(..., min_length=6),
    current_user: dict = Depends(require_platform_user_create)
):
    """
    Create a new user. Requires platform permission to create users.
    """
    # Validate password length
    password_bytes = password.encode('utf-8')
    if len(password_bytes) > 72:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password cannot be longer than 72 bytes"
        )
    
    try:
        user = create_user(email, password)
        return {
            "email": user["email"],
            "is_platform_owner": user.get("is_platform_owner", False),
            "message": "User created successfully"
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/users", status_code=status.HTTP_200_OK)
async def list_users(
    current_user: dict = Depends(require_platform_user_read)
):
    """
    List all users with their platform roles. Requires platform permission to read users.
    """
    users = get_all_users()
    # Add platform roles to each user
    for user in users:
        user_id = user.get("_id")
        # Ensure user_id is a string for comparison with Casbin policies
        if user_id:
            user_id_str = str(user_id)
            roles = get_user_platform_roles(user_id_str)
            user["platform_roles"] = roles
        else:
            user["platform_roles"] = []
    
    return {
        "users": users,
        "count": len(users)
    }


@router.get("/users/{user_email}", status_code=status.HTTP_200_OK)
async def get_user(
    user_email: EmailStr,
    current_user: dict = Depends(require_platform_user_read)
):
    """
    Get user details including platform roles. Requires platform permission to read users.
    """
    user = get_user_by_email(user_email)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Remove password hash from response
    user.pop("password_hash", None)
    
    # Get user platform roles
    user_id = user.get("_id")
    if user_id:
        # Ensure user_id is a string for comparison with Casbin policies
        user_id_str = str(user_id)
        roles = get_user_platform_roles(user_id_str)
        user["platform_roles"] = roles
    else:
        user["platform_roles"] = []
    
    return user


@router.delete("/users/{user_email}", status_code=status.HTTP_200_OK)
async def delete_platform_user(
    user_email: EmailStr,
    current_user: dict = Depends(require_platform_user_delete)
):
    """
    Delete a user. Requires platform permission to delete users.
    Platform owners can delete other owners and other users, but cannot delete themselves.
    """
    # Prevent self-deletion
    if user_email == current_user["email"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete yourself"
        )
    
    # Check if user exists
    user = get_user_by_email(user_email)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    try:
        delete_user(user_email)
        return {
            "email": user_email,
            "message": "User deleted successfully"
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/me/permissions", status_code=status.HTTP_200_OK)
async def get_my_permissions(
    current_user: dict = Depends(get_current_user)
):
    """
    Get current user's platform permissions and roles.
    """
    user_email = current_user["email"]
    user_id = current_user.get("user_id")
    
    is_owner = is_platform_owner(user_email)
    
    # Check platform permissions
    permissions = {
        "is_platform_owner": is_owner,
        "platform_permissions": {}
    }
    
    if not is_owner:
        # Check various platform permissions
        resources = ["organizations", "users", "platform_config"]
        actions = ["create", "read", "update", "delete"]
        
        # Use user_id if available, fallback to email for backward compatibility
        user_identifier = user_id if user_id else user_email
        
        for resource in resources:
            permissions["platform_permissions"][resource] = {}
            for action in actions:
                permissions["platform_permissions"][resource][action] = check_platform_permission(
                    user_identifier, resource, action
                )
    
    return permissions


