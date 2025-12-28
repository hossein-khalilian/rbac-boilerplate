"""
Authorization dependencies for platform and organization level access control.
Implements the two-layer authorization system with platform ownership bypass.
"""
from fastapi import Depends, HTTPException, status, Header
from typing import Optional
from app.utils.auth import get_current_user
from app.utils.user_service import is_platform_owner
from app.utils.casbin_enforcer import check_platform_permission, check_org_permission
from app.utils.organization_service import get_organization_by_id, get_user_org_role


async def require_platform_permission(
    resource: str,
    action: str,
    current_user: dict = Depends(get_current_user)
) -> dict:
    """
    Dependency to require a platform-level permission.
    
    Flow:
    1. Check if user is platform owner → allow (bypass Casbin)
    2. Check platform RBAC via Casbin
    3. Deny if not explicitly allowed
    
    Args:
        resource: Resource name (e.g., "organizations", "users")
        action: Action name (e.g., "create", "read", "update", "delete")
        current_user: Current authenticated user (from get_current_user)
    
    Returns:
        Current user dict if authorized
    
    Raises:
        HTTPException: 403 if user doesn't have permission
    """
    user_email = current_user["email"]
    user_id = current_user.get("user_id")
    
    # Platform owners bypass all checks
    if is_platform_owner(user_email):
        return current_user
    
    # Check platform RBAC (use user_id if available, fallback to email for backward compatibility)
    if user_id:
        if not check_platform_permission(user_id, resource, action):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Platform permission required: {action} on {resource}"
            )
    else:
        # Fallback to email for backward compatibility with existing policies
        if not check_platform_permission(user_email, resource, action):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Platform permission required: {action} on {resource}"
            )
    
    return current_user


async def require_platform_owner(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """
    Dependency to require platform owner status.
    Platform owners bypass all authorization checks.
    
    Returns:
        Current user dict if authorized
    
    Raises:
        HTTPException: 403 if user is not platform owner
    """
    user_email = current_user["email"]
    
    if not is_platform_owner(user_email):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform owner access required"
        )
    
    return current_user


async def require_org_permission(
    org_id: str,
    resource: str,
    action: str,
    current_user: dict = Depends(get_current_user)
) -> dict:
    """
    Dependency to require an organization-level permission.
    
    Flow:
    1. Verify organization exists
    2. Check org RBAC via Casbin using org_id as domain
    3. Deny if not explicitly allowed
    
    Note: Platform roles do NOT grant organization permissions.
    Platform owners must still have org roles to access org resources.
    
    Args:
        org_id: Organization ID
        resource: Resource name (e.g., "projects", "members")
        action: Action name (e.g., "read", "write", "create", "delete")
        current_user: Current authenticated user
    
    Returns:
        Current user dict if authorized
    
    Raises:
        HTTPException: 404 if org not found, 403 if user doesn't have permission
    """
    user_email = current_user["email"]
    
    # Verify organization exists
    org = get_organization_by_id(org_id)
    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found"
        )
    
    # Check organization RBAC
    # Platform owners do NOT bypass org checks - they need org roles too
    user_id = current_user.get("user_id")
    if user_id:
        if not check_org_permission(user_id, org_id, resource, action):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Organization permission required: {action} on {resource} in organization {org_id}"
            )
    else:
        # Fallback to email for backward compatibility with existing policies
        if not check_org_permission(user_email, org_id, resource, action):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Organization permission required: {action} on {resource} in organization {org_id}"
            )
    
    return current_user


async def get_org_id_from_header(
    x_org_id: Optional[str] = Header(None, alias="X-Org-ID")
) -> Optional[str]:
    """
    Extract organization ID from X-Org-ID header.
    
    Returns:
        Organization ID or None if not provided
    """
    return x_org_id


async def require_org_membership(
    org_id: str,
    current_user: dict = Depends(get_current_user)
) -> dict:
    """
    Dependency to require that user is a member of the organization.
    This is a lighter check than require_org_permission - just checks membership.
    
    Args:
        org_id: Organization ID
        current_user: Current authenticated user
    
    Returns:
        Current user dict if authorized
    
    Raises:
        HTTPException: 404 if org not found, 403 if user is not a member
    """
    user_email = current_user["email"]
    
    # Verify organization exists
    org = get_organization_by_id(org_id)
    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found"
        )
    
    # Check if user is a member (has any role)
    role = get_user_org_role(user_email, org_id)
    if not role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this organization"
        )
    
    return current_user


# Convenience dependencies for common platform permissions
async def require_platform_org_create(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """Require permission to create organizations"""
    return await require_platform_permission("organizations", "create", current_user)


async def require_platform_org_read(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """Require permission to read organizations"""
    return await require_platform_permission("organizations", "read", current_user)


async def require_platform_org_update(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """Require permission to update organizations"""
    return await require_platform_permission("organizations", "update", current_user)


async def require_platform_org_delete(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """Require permission to delete organizations"""
    return await require_platform_permission("organizations", "delete", current_user)


async def require_platform_user_create(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """Require permission to create users"""
    return await require_platform_permission("users", "create", current_user)


async def require_platform_user_read(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """Require permission to read users"""
    return await require_platform_permission("users", "read", current_user)


async def require_platform_user_update(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """Require permission to update users"""
    return await require_platform_permission("users", "update", current_user)


async def require_platform_user_delete(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """Require permission to delete users"""
    return await require_platform_permission("users", "delete", current_user)


def require_org_permission_dep(org_id: str, resource: str, action: str):
    """
    Factory function to create a dependency for organization permission checks.
    Use this in route parameters when org_id is a path parameter.
    
    Example:
        @router.post("/organizations/{org_id}/projects")
        async def create_project(
            org_id: str,
            current_user: dict = Depends(require_org_permission_dep(org_id, "projects", "create"))
        ):
    """
    async def _check_permission(current_user: dict = Depends(get_current_user)):
        return await require_org_permission(org_id, resource, action, current_user)
    
    return _check_permission

