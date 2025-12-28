"""
Casbin enforcer initialization and management.
Two separate enforcers: platform and organization.
"""
import os
from casbin import Enforcer
from casbin.persist.adapters import FileAdapter
from app.utils.database import get_database
from app.utils.casbin_adapter import MongoAdapter


# Platform enforcer - handles platform-level RBAC
_platform_enforcer: Enforcer = None

# Organization enforcer - handles organization-level RBAC with domain support
_org_enforcer: Enforcer = None


def get_platform_enforcer() -> Enforcer:
    """
    Get or create the platform enforcer.
    Platform enforcer uses simple RBAC (no domains).
    """
    global _platform_enforcer
    
    if _platform_enforcer is None:
        # Get the path to the model file
        model_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "casbin_models",
            "platform_rbac_model.conf"
        )
        
        # Create model file if it doesn't exist
        os.makedirs(os.path.dirname(model_path), exist_ok=True)
        if not os.path.exists(model_path):
            _create_platform_model_file(model_path)
        
        # Use MongoDB adapter for platform policies
        db = get_database()
        platform_policies_collection = db.platform_policies
        adapter = MongoAdapter(platform_policies_collection)
        
        _platform_enforcer = Enforcer(model_path, adapter)
        _platform_enforcer.load_policy()
    
    return _platform_enforcer


def get_org_enforcer() -> Enforcer:
    """
    Get or create the organization enforcer.
    Organization enforcer uses RBAC with domain support (org_id as domain).
    """
    global _org_enforcer
    
    if _org_enforcer is None:
        # Get the path to the model file
        model_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "casbin_models",
            "org_rbac_model.conf"
        )
        
        # Create model file if it doesn't exist
        os.makedirs(os.path.dirname(model_path), exist_ok=True)
        if not os.path.exists(model_path):
            _create_org_model_file(model_path)
        
        # Use MongoDB adapter for organization policies
        db = get_database()
        org_policies_collection = db.org_policies
        adapter = MongoAdapter(org_policies_collection)
        
        _org_enforcer = Enforcer(model_path, adapter)
        _org_enforcer.load_policy()
    
    return _org_enforcer


def _create_platform_model_file(model_path: str):
    """
    Create the platform RBAC model file.
    Simple RBAC without domains.
    """
    model_content = """[request_definition]
r = sub, obj, act

[policy_definition]
p = sub, obj, act

[role_definition]
g = _, _

[policy_effect]
e = some(where (p.eft == allow))

[matchers]
m = g(r.sub, p.sub) && r.obj == p.obj && r.act == p.act
"""
    with open(model_path, "w") as f:
        f.write(model_content)


def _create_org_model_file(model_path: str):
    """
    Create the organization RBAC model file.
    RBAC with domain support (org_id as domain).
    """
    model_content = """[request_definition]
r = sub, dom, obj, act

[policy_definition]
p = sub, dom, obj, act

[role_definition]
g = _, _, _

[policy_effect]
e = some(where (p.eft == allow))

[matchers]
m = g(r.sub, p.sub, r.dom) && r.dom == p.dom && r.obj == p.obj && r.act == p.act
"""
    with open(model_path, "w") as f:
        f.write(model_content)


def init_default_policies():
    """
    Initialize default policies for platform and organization enforcers.
    This should be called on application startup.
    Policies are only added if they don't already exist (idempotent).
    
    IMPORTANT: This function uses the adapter's add_policy() method directly
    to avoid calling save_policy() which would clear all existing policies
    including user role assignments.
    """
    # Get the database and collections directly
    db = get_database()
    platform_policies_collection = db.platform_policies
    platform_adapter = MongoAdapter(platform_policies_collection)
    
    # Platform roles and permissions
    # platform_owner - absolute authority (but we bypass Casbin for them)
    # platform_admin - manages orgs and users
    # platform_support - read-only / support access
    
    # Platform admin permissions (only add if not exists)
    platform_policies = [
        ("platform_admin", "organizations", "create"),
        ("platform_admin", "organizations", "read"),
        ("platform_admin", "organizations", "update"),
        ("platform_admin", "organizations", "delete"),
        ("platform_admin", "users", "create"),
        ("platform_admin", "users", "read"),
        ("platform_admin", "users", "update"),
        ("platform_admin", "users", "delete"),
        ("platform_admin", "platform_config", "read"),
        ("platform_admin", "platform_config", "update"),
    ]
    
    # Use adapter's add_policy directly to persist without clearing collection
    for role, resource, action in platform_policies:
        platform_adapter.add_policy("p", "p", [role, resource, action])
    
    # Platform support permissions (read-only)
    support_policies = [
        ("platform_support", "organizations", "read"),
        ("platform_support", "users", "read"),
        ("platform_support", "platform_config", "read"),
    ]
    
    for role, resource, action in support_policies:
        platform_adapter.add_policy("p", "p", [role, resource, action])
    
    # Reset and reload the platform enforcer to include newly added policies
    global _platform_enforcer
    _platform_enforcer = None
    platform_enforcer = get_platform_enforcer()
    # Policies are already loaded by get_platform_enforcer()
    
    # Initialize organization policies
    org_policies_collection = db.org_policies
    org_adapter = MongoAdapter(org_policies_collection)
    
    # Organization roles and permissions (these are templates, actual policies are per-org)
    # org_owner - absolute authority in org
    # org_admin - manages org members and resources
    # org_member - can create/edit resources
    # org_viewer - read-only access
    
    # Note: We don't add default org policies here because they're org-specific
    # Policies will be added when roles are assigned to users in organizations
    
    # Reset and reload the org enforcer
    global _org_enforcer
    _org_enforcer = None
    org_enforcer = get_org_enforcer()
    # Policies are already loaded by get_org_enforcer()


def add_org_role_policy(org_id: str, role: str, resource: str, action: str):
    """
    Add a policy for an organization role.
    Only adds if it doesn't already exist (idempotent).
    
    Args:
        org_id: Organization ID
        role: Role name (e.g., org_admin, org_member)
        resource: Resource name (e.g., projects, members)
        action: Action (e.g., read, write, create, delete)
    """
    org_enforcer = get_org_enforcer()
    # Add to enforcer memory for immediate use
    org_enforcer.add_policy("p", role, org_id, resource, action)
    
    # Persist directly to MongoDB without clearing collection
    db = get_database()
    org_adapter = MongoAdapter(db.org_policies)
    org_adapter.add_policy("p", "p", [role, org_id, resource, action])


def remove_org_role_policy(org_id: str, role: str, resource: str, action: str):
    """
    Remove a policy for an organization role.
    """
    org_enforcer = get_org_enforcer()
    # Remove from enforcer memory
    org_enforcer.remove_policy("p", role, org_id, resource, action)
    
    # Remove directly from MongoDB without clearing collection
    db = get_database()
    org_adapter = MongoAdapter(db.org_policies)
    org_adapter.remove_policy("p", "p", [role, org_id, resource, action])


def assign_platform_role(user_id: str, role: str):
    """
    Assign a platform role to a user.
    
    Args:
        user_id: User ID (MongoDB _id as string)
        role: Role name (e.g., platform_admin, platform_support)
    """
    platform_enforcer = get_platform_enforcer()
    # Add to enforcer memory for immediate use
    platform_enforcer.add_grouping_policy("g", user_id, role)
    
    # Persist directly to MongoDB without clearing collection
    db = get_database()
    platform_adapter = MongoAdapter(db.platform_policies)
    platform_adapter.add_policy("g", "g", [user_id, role])


def remove_platform_role(user_id: str, role: str):
    """
    Remove a platform role from a user.
    
    Args:
        user_id: User ID (MongoDB _id as string)
        role: Role name
    """
    platform_enforcer = get_platform_enforcer()
    # Remove from enforcer memory
    platform_enforcer.remove_grouping_policy("g", user_id, role)
    
    # Remove directly from MongoDB without clearing collection
    db = get_database()
    platform_adapter = MongoAdapter(db.platform_policies)
    platform_adapter.remove_policy("g", "g", [user_id, role])


def get_user_platform_roles(user_id: str) -> list:
    """
    Get all platform roles for a user.
    
    Args:
        user_id: User ID (MongoDB _id as string)
    
    Returns:
        List of role names
    """
    # Ensure user_id is a string for comparison
    user_id_str = str(user_id).strip() if user_id else None
    if not user_id_str:
        return []
    
    # Query MongoDB directly to get the most up-to-date roles
    # This ensures we get roles even if the enforcer's in-memory model is stale
    db = get_database()
    platform_policies_collection = db.platform_policies
    
    # Find all grouping policies (ptype="g") for this user
    # Grouping policy format: {"ptype": "g", "v0": user_id, "v1": role}
    policies = platform_policies_collection.find({
        "ptype": "g",
        "v0": user_id_str
    })
    
    roles = []
    for policy in policies:
        role = policy.get("v1")
        if role:
            roles.append(role)
    
    return roles


def assign_org_role(user_id: str, org_id: str, role: str):
    """
    Assign an organization role to a user.
    
    Args:
        user_id: User ID (MongoDB _id as string)
        org_id: Organization ID
        role: Role name (e.g., org_admin, org_member, org_viewer)
    """
    org_enforcer = get_org_enforcer()
    # Add to enforcer memory for immediate use
    org_enforcer.add_grouping_policy("g", user_id, role, org_id)
    
    # Persist directly to MongoDB without clearing collection
    db = get_database()
    org_adapter = MongoAdapter(db.org_policies)
    org_adapter.add_policy("g", "g", [user_id, role, org_id])


def remove_org_role(user_id: str, org_id: str, role: str):
    """
    Remove an organization role from a user.
    
    Args:
        user_id: User ID (MongoDB _id as string)
        org_id: Organization ID
        role: Role name
    """
    org_enforcer = get_org_enforcer()
    # Remove from enforcer memory
    org_enforcer.remove_grouping_policy("g", user_id, role, org_id)
    
    # Remove directly from MongoDB without clearing collection
    db = get_database()
    org_adapter = MongoAdapter(db.org_policies)
    org_adapter.remove_policy("g", "g", [user_id, role, org_id])


def check_platform_permission(user_id: str, resource: str, action: str) -> bool:
    """
    Check if a user has a platform permission.
    
    Args:
        user_id: User ID (MongoDB _id as string)
        resource: Resource name
        action: Action name
    
    Returns:
        True if user has permission, False otherwise
    """
    platform_enforcer = get_platform_enforcer()
    return platform_enforcer.enforce(user_id, resource, action)


def check_org_permission(user_id: str, org_id: str, resource: str, action: str) -> bool:
    """
    Check if a user has an organization permission.
    
    Args:
        user_id: User ID (MongoDB _id as string)
        org_id: Organization ID
        resource: Resource name
        action: Action name
    
    Returns:
        True if user has permission, False otherwise
    """
    org_enforcer = get_org_enforcer()
    return org_enforcer.enforce(user_id, org_id, resource, action)

