"""
Organization service for managing organizations and organization memberships.
"""
from typing import Optional, List
from bson import ObjectId
from pymongo.errors import DuplicateKeyError
from app.utils.database import get_database
from app.utils.casbin_enforcer import (
    assign_org_role,
    remove_org_role,
    add_org_role_policy,
    remove_org_role_policy
)
from app.utils.user_service import get_user_id_from_email


def convert_objectid_to_str(doc: dict) -> dict:
    """
    Convert MongoDB ObjectId to string in a document.
    """
    if doc is None:
        return None
    if "_id" in doc and isinstance(doc["_id"], ObjectId):
        doc["_id"] = str(doc["_id"])
    return doc


def get_organizations_collection():
    """Get organizations collection"""
    return get_database().organizations


def get_org_memberships_collection():
    """Get organization memberships collection"""
    return get_database().org_memberships


def create_organization(name: str, owner_id: str, description: str = "") -> dict:
    """
    Create a new organization.
    
    Args:
        name: Organization name
        owner_id: User ID of the organization owner
        description: Optional description
    
    Returns:
        Created organization document
    
    Raises:
        ValueError: If organization name already exists or owner not found
    """
    from app.utils.user_service import get_user_by_email
    from bson import ObjectId
    
    orgs_collection = get_organizations_collection()
    
    # Check if organization name already exists
    if get_organization_by_name(name):
        raise ValueError("Organization name already exists")
    
    # Validate owner exists by checking if user with this ID exists
    try:
        # Try to find user by ID
        users_collection = get_database().users
        owner_user = users_collection.find_one({"_id": ObjectId(owner_id)})
        if not owner_user:
            raise ValueError(f"Owner user not found with ID: {owner_id}")
    except Exception as e:
        if isinstance(e, ValueError):
            raise
        raise ValueError(f"Invalid owner ID format: {owner_id}")
    
    # Create organization document
    org_doc = {
        "name": name,
        "description": description,
        "owner_id": owner_id,  # Store only owner ID
        "created_at": None  # Will be set by MongoDB
    }
    
    try:
        result = orgs_collection.insert_one(org_doc)
        org_id = str(result.inserted_id)
        org_doc["_id"] = result.inserted_id
        
        # Get owner email for membership record
        owner_email = owner_user.get("email")
        if not owner_email:
            raise ValueError("Owner user email not found")
        
        # Create membership record for the owner
        memberships_collection = get_org_memberships_collection()
        membership_doc = {
            "org_id": org_id,
            "user_email": owner_email,
            "role": "org_owner"
        }
        memberships_collection.insert_one(membership_doc)
        
        # Assign org_owner role to the owner in Casbin
        assign_org_role(owner_id, org_id, "org_owner")
        
        # Initialize default org role policies if not already done
        _initialize_org_role_policies(org_id)
        
        return convert_objectid_to_str(org_doc)
    except DuplicateKeyError:
        raise ValueError("Organization name already exists")


def get_organization_by_id(org_id: str) -> Optional[dict]:
    """
    Get organization by ID.
    
    Args:
        org_id: Organization ID
    
    Returns:
        Organization document or None if not found
    """
    orgs_collection = get_organizations_collection()
    try:
        org = orgs_collection.find_one({"_id": ObjectId(org_id)})
        return convert_objectid_to_str(org) if org else None
    except Exception:
        return None


def get_organization_by_name(name: str) -> Optional[dict]:
    """
    Get organization by name.
    
    Args:
        name: Organization name
    
    Returns:
        Organization document or None if not found
    """
    orgs_collection = get_organizations_collection()
    org = orgs_collection.find_one({"name": name})
    return convert_objectid_to_str(org) if org else None


def get_all_organizations() -> List[dict]:
    """
    Get all organizations.
    
    Returns:
        List of organization documents
    """
    orgs_collection = get_organizations_collection()
    orgs = orgs_collection.find({})
    return [convert_objectid_to_str(org) for org in orgs]


def update_organization(org_id: str, name: Optional[str] = None, description: Optional[str] = None) -> dict:
    """
    Update organization details.
    
    Args:
        org_id: Organization ID
        name: New name (optional)
        description: New description (optional)
    
    Returns:
        Updated organization document
    
    Raises:
        ValueError: If organization not found or name already exists
    """
    orgs_collection = get_organizations_collection()
    
    org = get_organization_by_id(org_id)
    if not org:
        raise ValueError("Organization not found")
    
    update_doc = {}
    if name is not None:
        # Check if new name conflicts with existing organization
        existing = get_organization_by_name(name)
        if existing and existing["_id"] != org_id:
            raise ValueError("Organization name already exists")
        update_doc["name"] = name
    
    if description is not None:
        update_doc["description"] = description
    
    if not update_doc:
        return org
    
    result = orgs_collection.update_one(
        {"_id": ObjectId(org_id)},
        {"$set": update_doc}
    )
    
    if result.modified_count == 0:
        raise ValueError("Failed to update organization")
    
    return get_organization_by_id(org_id)


def delete_organization(org_id: str):
    """
    Delete an organization and all its memberships.
    
    Args:
        org_id: Organization ID
    
    Raises:
        ValueError: If organization not found
    """
    orgs_collection = get_organizations_collection()
    memberships_collection = get_org_memberships_collection()
    
    org = get_organization_by_id(org_id)
    if not org:
        raise ValueError("Organization not found")
    
    # Delete all memberships
    memberships_collection.delete_many({"org_id": org_id})
    
    # Delete organization
    orgs_collection.delete_one({"_id": ObjectId(org_id)})
    
    # Remove all org policies from Casbin
    from app.utils.casbin_enforcer import get_org_enforcer
    from app.utils.database import get_database
    from app.utils.casbin_adapter import MongoAdapter
    
    db = get_database()
    org_adapter = MongoAdapter(db.org_policies)
    org_enforcer = get_org_enforcer()
    
    # Remove from enforcer memory
    org_enforcer.remove_filtered_policy("p", "", 1, org_id)  # Remove all policies for this org
    org_enforcer.remove_filtered_policy("g", "", 2, org_id)  # Remove all role assignments for this org
    
    # Remove directly from MongoDB without clearing collection
    org_adapter.remove_filtered_policy("p", "p", 1, org_id)  # Remove all policies for this org
    org_adapter.remove_filtered_policy("g", "g", 2, org_id)  # Remove all role assignments for this org


def add_org_member(org_id: str, user_email: str, role: str) -> dict:
    """
    Add a member to an organization with a specific role.
    
    Args:
        org_id: Organization ID
        user_email: User email
        role: Role name (org_owner, org_admin, org_member, org_viewer)
    
    Returns:
        Membership document
    
    Raises:
        ValueError: If organization not found, invalid role, or user already member
    """
    org = get_organization_by_id(org_id)
    if not org:
        raise ValueError("Organization not found")
    
    valid_roles = ["org_owner", "org_admin", "org_member", "org_viewer"]
    if role not in valid_roles:
        raise ValueError(f"Invalid role. Must be one of: {', '.join(valid_roles)}")
    
    memberships_collection = get_org_memberships_collection()
    
    # Check if user is already a member
    existing = memberships_collection.find_one({
        "org_id": org_id,
        "user_email": user_email
    })
    if existing:
        raise ValueError("User is already a member of this organization")
    
    # Create membership document
    membership_doc = {
        "org_id": org_id,
        "user_email": user_email,
        "role": role
    }
    
    result = memberships_collection.insert_one(membership_doc)
    membership_doc["_id"] = result.inserted_id
    
    # Assign role in Casbin
    user_id = get_user_id_from_email(user_email)
    if user_id:
        assign_org_role(user_id, org_id, role)
    
    return convert_objectid_to_str(membership_doc)


def remove_org_member(org_id: str, user_email: str):
    """
    Remove a member from an organization.
    
    Args:
        org_id: Organization ID
        user_email: User email
    
    Raises:
        ValueError: If membership not found
    """
    memberships_collection = get_org_memberships_collection()
    
    membership = memberships_collection.find_one({
        "org_id": org_id,
        "user_email": user_email
    })
    
    if not membership:
        raise ValueError("User is not a member of this organization")
    
    # Remove from Casbin
    # Get the role first
    role = membership.get("role")
    if role:
        user_id = get_user_id_from_email(user_email)
        if user_id:
            remove_org_role(user_id, org_id, role)
    
    # Remove membership
    memberships_collection.delete_one({
        "org_id": org_id,
        "user_email": user_email
    })


def update_org_member_role(org_id: str, user_email: str, new_role: str) -> dict:
    """
    Update a member's role in an organization.
    
    Args:
        org_id: Organization ID
        user_email: User email
        new_role: New role name
    
    Returns:
        Updated membership document
    
    Raises:
        ValueError: If membership not found or invalid role
    """
    valid_roles = ["org_owner", "org_admin", "org_member", "org_viewer"]
    if new_role not in valid_roles:
        raise ValueError(f"Invalid role. Must be one of: {', '.join(valid_roles)}")
    
    memberships_collection = get_org_memberships_collection()
    
    membership = memberships_collection.find_one({
        "org_id": org_id,
        "user_email": user_email
    })
    
    if not membership:
        raise ValueError("User is not a member of this organization")
    
    old_role = membership.get("role")
    
    # Update in database
    result = memberships_collection.update_one(
        {"org_id": org_id, "user_email": user_email},
        {"$set": {"role": new_role}}
    )
    
    if result.modified_count == 0:
        raise ValueError("Failed to update member role")
    
    # Update in Casbin
    user_id = get_user_id_from_email(user_email)
    if user_id:
        if old_role:
            remove_org_role(user_id, org_id, old_role)
        assign_org_role(user_id, org_id, new_role)
    
    return convert_objectid_to_str(memberships_collection.find_one({
        "org_id": org_id,
        "user_email": user_email
    }))


def get_org_members(org_id: str) -> List[dict]:
    """
    Get all members of an organization.
    
    Args:
        org_id: Organization ID
    
    Returns:
        List of membership documents
    """
    memberships_collection = get_org_memberships_collection()
    memberships = memberships_collection.find({"org_id": org_id})
    return [convert_objectid_to_str(m) for m in memberships]


def get_user_organizations(user_email: str) -> List[dict]:
    """
    Get all organizations a user belongs to.
    This includes:
    1. Organizations where the user has a membership record
    2. Organizations where the user is the owner (even if no membership record exists)
    
    Args:
        user_email: User email
    
    Returns:
        List of organization documents with membership info
    """
    from app.utils.user_service import get_user_by_email
    
    # Get user ID from email
    user = get_user_by_email(user_email)
    if not user:
        return []
    
    user_id = str(user["_id"])
    
    # Get organizations from membership records
    memberships_collection = get_org_memberships_collection()
    memberships = memberships_collection.find({"user_email": user_email})
    
    orgs_dict = {}  # Use dict to avoid duplicates (keyed by org_id)
    
    # Add organizations from membership records
    for membership in memberships:
        org_id = membership["org_id"]
        org = get_organization_by_id(org_id)
        if org:
            org["user_role"] = membership.get("role")
            orgs_dict[org_id] = org
    
    # Also check organizations where user is the owner (even if no membership record)
    # Handle both string and ObjectId formats for owner_id
    orgs_collection = get_organizations_collection()
    try:
        # Try querying with ObjectId first (in case owner_id is stored as ObjectId)
        owned_orgs = orgs_collection.find({
            "$or": [
                {"owner_id": user_id},  # String format
                {"owner_id": ObjectId(user_id)}  # ObjectId format
            ]
        })
    except Exception:
        # If ObjectId conversion fails, just query with string
        owned_orgs = orgs_collection.find({"owner_id": user_id})
    
    for org in owned_orgs:
        org_id = str(org["_id"])
        # Only add if not already in the list (from membership)
        if org_id not in orgs_dict:
            org = convert_objectid_to_str(org)
            org["user_role"] = "org_owner"  # Owner role
            orgs_dict[org_id] = org
    
    return list(orgs_dict.values())


def get_user_org_role(user_email: str, org_id: str) -> Optional[str]:
    """
    Get a user's role in a specific organization.
    Checks both membership records and ownership.
    
    Args:
        user_email: User email
        org_id: Organization ID
    
    Returns:
        Role name or None if user is not a member or owner
    """
    # First check membership records
    memberships_collection = get_org_memberships_collection()
    membership = memberships_collection.find_one({
        "org_id": org_id,
        "user_email": user_email
    })
    
    if membership:
        return membership.get("role")
    
    # If no membership record, check if user is the owner
    from app.utils.user_service import get_user_by_email
    user = get_user_by_email(user_email)
    if not user:
        return None
    
    user_id = str(user["_id"])
    org = get_organization_by_id(org_id)
    if org:
        # Check if user is the owner (handle both string and ObjectId formats)
        owner_id = org.get("owner_id")
        if owner_id:
            if str(owner_id) == user_id:
                return "org_owner"
    
    return None


def _initialize_org_role_policies(org_id: str):
    """
    Initialize default policies for organization roles.
    This is called when an organization is created.
    Policies are only added if they don't already exist (idempotent).
    
    Args:
        org_id: Organization ID
    """
    # org_owner - full access
    org_owner_policies = [
        ("members", "create"), ("members", "read"), ("members", "update"), ("members", "delete"),
        ("projects", "create"), ("projects", "read"), ("projects", "update"), ("projects", "delete"),
        ("org_settings", "read"), ("org_settings", "update"), ("org_settings", "delete"),
    ]
    
    for resource, action in org_owner_policies:
        add_org_role_policy(org_id, "org_owner", resource, action)
    
    # org_admin - manage members and resources
    org_admin_policies = [
        ("members", "create"), ("members", "read"), ("members", "update"), ("members", "delete"),
        ("projects", "create"), ("projects", "read"), ("projects", "update"), ("projects", "delete"),
        ("org_settings", "read"), ("org_settings", "update"),
    ]
    
    for resource, action in org_admin_policies:
        add_org_role_policy(org_id, "org_admin", resource, action)
    
    # org_member - can create/edit resources
    org_member_policies = [
        ("projects", "create"), ("projects", "read"), ("projects", "update"),
        ("members", "read"),
    ]
    
    for resource, action in org_member_policies:
        add_org_role_policy(org_id, "org_member", resource, action)
    
    # org_viewer - read-only
    org_viewer_policies = [
        ("projects", "read"),
        ("members", "read"),
        ("org_settings", "read"),
    ]
    
    for resource, action in org_viewer_policies:
        add_org_role_policy(org_id, "org_viewer", resource, action)

