from typing import Optional
from bson import ObjectId
from pymongo.errors import DuplicateKeyError
from app.utils.database import get_users_collection
from app.utils.password import hash_password, verify_password


def convert_objectid_to_str(doc: dict) -> dict:
    """
    Convert MongoDB ObjectId to string in a document.
    This is needed for JSON serialization.
    """
    if doc is None:
        return None
    if "_id" in doc and isinstance(doc["_id"], ObjectId):
        doc["_id"] = str(doc["_id"])
    return doc


def create_user(email: str, password: str, is_platform_owner: bool = False) -> dict:
    """
    Create a new user in MongoDB.
    Returns the created user document.
    Raises ValueError if user already exists.
    
    If this is the first user in the system, they will automatically be made platform owner.
    
    Args:
        email: User email
        password: User password
        is_platform_owner: Whether user is a platform owner (hard flag, bypasses Casbin)
    """
    users_collection = get_users_collection()
    
    # Check if user already exists
    if get_user_by_email(email):
        raise ValueError("Email already registered")
    
    # Check if this is the first user (no users exist)
    user_count = users_collection.count_documents({})
    if user_count == 0:
        is_platform_owner = True  # First user is always platform owner
    
    # Hash password
    password_hash = hash_password(password)
    
    # Create user document
    user_doc = {
        "email": email,
        "password_hash": password_hash,
        "is_platform_owner": is_platform_owner
    }
    
    try:
        result = users_collection.insert_one(user_doc)
        user_doc["_id"] = result.inserted_id
        return convert_objectid_to_str(user_doc)
    except DuplicateKeyError:
        raise ValueError("Email already registered")


def get_user_by_email(email: str) -> Optional[dict]:
    """
    Get user by email from MongoDB.
    Returns user document or None if not found.
    """
    users_collection = get_users_collection()
    user = users_collection.find_one({"email": email})
    return convert_objectid_to_str(user) if user else None


def get_user_id_from_email(email: str) -> Optional[str]:
    """
    Get user ID (_id) from email.
    Returns user ID as string or None if not found.
    """
    user = get_user_by_email(email)
    return user.get("_id") if user else None


def verify_user_credentials(email: str, password: str) -> Optional[dict]:
    """
    Verify user credentials.
    Returns user document if credentials are valid, None otherwise.
    """
    user = get_user_by_email(email)
    if not user:
        return None
    
    if not verify_password(password, user["password_hash"]):
        return None
    
    return user


def is_platform_owner(email: str) -> bool:
    """
    Check if a user is a platform owner.
    Platform owners have absolute authority and bypass all Casbin checks.
    This is a hard database flag, not a Casbin policy.
    
    Returns True if user is platform owner, False otherwise.
    """
    user = get_user_by_email(email)
    if not user:
        return False
    return user.get("is_platform_owner", False)


def set_platform_owner_status(email: str, is_platform_owner: bool) -> dict:
    """
    Set platform owner status for a user.
    Returns the updated user document.
    Raises ValueError if user not found.
    
    WARNING: Be very careful with this function. Platform owners bypass all authorization.
    """
    users_collection = get_users_collection()
    
    user = get_user_by_email(email)
    if not user:
        raise ValueError("User not found")
    
    result = users_collection.update_one(
        {"email": email},
        {"$set": {"is_platform_owner": is_platform_owner}}
    )
    
    if result.modified_count == 0:
        raise ValueError("Failed to update user platform owner status")
    
    # Return updated user
    updated_user = get_user_by_email(email)
    return convert_objectid_to_str(updated_user) if updated_user else None


def get_all_users() -> list:
    """
    Get all users from the database.
    Returns a list of user documents (without password hashes).
    """
    users_collection = get_users_collection()
    users = users_collection.find(
        {},
        {"password_hash": 0}  # Exclude password hash from results
    )
    # Convert ObjectId to string for JSON serialization
    return [convert_objectid_to_str(user) for user in users]


def delete_user(email: str):
    """
    Delete a user and clean up all associated data.
    
    This function:
    1. Removes all organization memberships
    2. Removes all Casbin policies (platform and org roles)
    3. Deletes the user from the database
    
    Args:
        email: User email
    
    Raises:
        ValueError: If user not found
    """
    users_collection = get_users_collection()
    
    # Check if user exists
    user = get_user_by_email(email)
    if not user:
        raise ValueError("User not found")
    
    # Remove all organization memberships
    from app.utils.organization_service import get_org_memberships_collection
    from app.utils.casbin_enforcer import get_org_enforcer
    memberships_collection = get_org_memberships_collection()
    memberships = list(memberships_collection.find({"user_email": email}))
    
    user_id = user["_id"]
    
    # Remove org roles from Casbin
    from app.utils.database import get_database
    from app.utils.casbin_adapter import MongoAdapter
    db = get_database()
    org_adapter = MongoAdapter(db.org_policies)
    
    org_enforcer = get_org_enforcer()
    # Get all org grouping policies for this user and remove them
    org_grouping_policies = org_enforcer.get_grouping_policy()
    for policy in org_grouping_policies:
        if len(policy) >= 3 and str(policy[0]) == str(user_id):
            # policy format: [user_id, role, org_id]
            org_enforcer.remove_grouping_policy("g", user_id, policy[1], policy[2])
            # Remove directly from MongoDB
            org_adapter.remove_policy("g", "g", [str(user_id), policy[1], policy[2]])
    
    # Delete all memberships
    memberships_collection.delete_many({"user_email": email})
    
    # Remove all platform roles from Casbin
    from app.utils.casbin_enforcer import get_platform_enforcer
    platform_adapter = MongoAdapter(db.platform_policies)
    platform_enforcer = get_platform_enforcer()
    # Remove all grouping policies for this user (platform roles)
    # Get all grouping policies for this user and remove them
    grouping_policies = platform_enforcer.get_grouping_policy()
    for policy in grouping_policies:
        if len(policy) >= 2 and str(policy[0]) == str(user_id):
            platform_enforcer.remove_grouping_policy("g", user_id, policy[1])
            # Remove directly from MongoDB
            platform_adapter.remove_policy("g", "g", [str(user_id), policy[1]])
    
    # Delete user from database
    result = users_collection.delete_one({"email": email})
    if result.deleted_count == 0:
        raise ValueError("Failed to delete user")


