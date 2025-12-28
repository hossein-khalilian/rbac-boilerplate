"""
Organization-level routes for managing organization resources.
These routes require organization-level permissions.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Form, Header
from pydantic import EmailStr
from typing import Optional

from app.utils.auth import get_current_user
from app.utils.authorization import (
    require_org_permission,
    require_org_membership,
    get_org_id_from_header
)
from app.utils.organization_service import (
    get_organization_by_id,
    get_org_members,
    add_org_member,
    remove_org_member,
    update_org_member_role,
    get_user_organizations,
    get_user_org_role
)
from app.utils.casbin_enforcer import check_org_permission

router = APIRouter(prefix="/org", tags=["organization"])


# ==================== Organization Info ====================

@router.get("/organizations", status_code=status.HTTP_200_OK)
async def list_my_organizations(
    current_user: dict = Depends(get_current_user)
):
    """
    Get all organizations the current user belongs to.
    """
    user_email = current_user["email"]
    orgs = get_user_organizations(user_email)
    return {
        "organizations": orgs,
        "count": len(orgs)
    }


@router.get("/organizations/{org_id}", status_code=status.HTTP_200_OK)
async def get_organization(
    org_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Get organization details. Requires organization membership.
    """
    # Check membership
    await require_org_membership(org_id, current_user)
    
    org = get_organization_by_id(org_id)
    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found"
        )
    
    # Add owner_email for display purposes
    from app.utils.user_service import get_users_collection
    from bson import ObjectId
    owner_id = org.get("owner_id")
    if owner_id:
        try:
            users_collection = get_users_collection()
            owner_user = users_collection.find_one({"_id": ObjectId(owner_id)})
            if owner_user:
                org["owner_email"] = owner_user.get("email", "")
        except:
            org["owner_email"] = ""
    
    # Add user's role in the organization
    user_email = current_user["email"]
    role = get_user_org_role(user_email, org_id)
    org["user_role"] = role
    
    return org


# ==================== Member Management ====================

@router.post("/organizations/{org_id}/members", status_code=status.HTTP_201_CREATED)
async def add_member(
    org_id: str,
    user_email: EmailStr = Form(...),
    role: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """
    Add a member to an organization. Requires permission to create members.
    """
    # Check permission
    await require_org_permission(org_id, "members", "create", current_user)
    
    try:
        membership = add_org_member(org_id, user_email, role)
        return {
            "org_id": org_id,
            "user_email": user_email,
            "role": role,
            "message": "Member added successfully"
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/organizations/{org_id}/members", status_code=status.HTTP_200_OK)
async def list_members(
    org_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    List all members of an organization. Requires permission to read members.
    """
    # Check permission
    await require_org_permission(org_id, "members", "read", current_user)
    
    members = get_org_members(org_id)
    return {
        "org_id": org_id,
        "members": members,
        "count": len(members)
    }


@router.put("/organizations/{org_id}/members/{user_email}", status_code=status.HTTP_200_OK)
async def update_member_role(
    org_id: str,
    user_email: EmailStr,
    new_role: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """
    Update a member's role in an organization. Requires permission to update members.
    """
    # Check permission
    await require_org_permission(org_id, "members", "update", current_user)
    
    try:
        membership = update_org_member_role(org_id, user_email, new_role)
        return {
            "org_id": org_id,
            "user_email": user_email,
            "role": new_role,
            "message": "Member role updated successfully"
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.delete("/organizations/{org_id}/members/{user_email}", status_code=status.HTTP_200_OK)
async def remove_member(
    org_id: str,
    user_email: EmailStr,
    current_user: dict = Depends(get_current_user)
):
    """
    Remove a member from an organization. Requires permission to delete members.
    """
    # Check permission
    await require_org_permission(org_id, "members", "delete", current_user)
    
    try:
        remove_org_member(org_id, user_email)
        return {
            "org_id": org_id,
            "user_email": user_email,
            "message": "Member removed successfully"
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ==================== Permission Checks ====================

@router.get("/organizations/{org_id}/permissions", status_code=status.HTTP_200_OK)
async def get_my_org_permissions(
    org_id: str,
    current_user: dict = Depends(require_org_membership)
):
    """
    Get current user's permissions in an organization.
    """
    user_email = current_user["email"]
    
    # Check organization permissions
    permissions = {
        "org_id": org_id,
        "user_role": get_user_org_role(user_email, org_id),
        "permissions": {}
    }
    
    resources = ["members", "projects", "org_settings"]
    actions = ["create", "read", "update", "delete"]
    
    for resource in resources:
        permissions["permissions"][resource] = {}
        for action in actions:
            permissions["permissions"][resource][action] = check_org_permission(
                user_email, org_id, resource, action
            )
    
    return permissions


# ==================== Example Resource Routes ====================
# These demonstrate how to use org-level permissions for actual resources

@router.post("/organizations/{org_id}/projects", status_code=status.HTTP_201_CREATED)
async def create_project(
    org_id: str,
    name: str = Form(...),
    description: str = Form(""),
    current_user: dict = Depends(get_current_user)
):
    """
    Create a project in an organization. Requires permission to create projects.
    This is an example endpoint - you would implement actual project creation logic.
    """
    # Check permission
    await require_org_permission(org_id, "projects", "create", current_user)
    
    # In a real implementation, you would create the project in a projects collection
    return {
        "org_id": org_id,
        "name": name,
        "description": description,
        "message": "Project created successfully (example endpoint)"
    }


@router.get("/organizations/{org_id}/projects", status_code=status.HTTP_200_OK)
async def list_projects(
    org_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    List projects in an organization. Requires permission to read projects.
    This is an example endpoint - you would implement actual project listing logic.
    """
    # Check permission
    await require_org_permission(org_id, "projects", "read", current_user)
    
    # In a real implementation, you would query a projects collection
    return {
        "org_id": org_id,
        "projects": [],
        "count": 0,
        "message": "Example endpoint - implement project listing logic"
    }

