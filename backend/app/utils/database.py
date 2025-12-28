import logging
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import OperationFailure
from app.utils.config import config

logger = logging.getLogger(__name__)

# Global MongoDB client
_client: MongoClient = None
_database: Database = None


def get_database() -> Database:
    """Get MongoDB database instance"""
    global _database
    if _database is None:
        connect_to_mongo()
    return _database


def connect_to_mongo():
    """Connect to MongoDB"""
    global _client, _database
    
    mongo_uri = config.get("mongo_uri")
    db_name = config.get("mongo_db_name")
    
    _client = MongoClient(mongo_uri)
    _database = _client[db_name]
    
    # Initialize database indexes (non-blocking)
    init_indexes()


def close_mongo_connection():
    """Close MongoDB connection"""
    global _client
    if _client:
        _client.close()


def init_indexes():
    """Initialize database indexes"""
    try:
        db = get_database()
        
        # Users collection indexes
        existing_user_indexes = db.users.list_indexes()
        user_index_names = [idx["name"] for idx in existing_user_indexes]
        
        if "email_1" not in user_index_names:
            db.users.create_index("email", unique=True)
            logger.info("Created unique index on users.email field")
        else:
            logger.info("Index on users.email field already exists")
        
        # Organizations collection indexes
        try:
            existing_org_indexes = db.organizations.list_indexes()
            org_index_names = [idx["name"] for idx in existing_org_indexes]
            
            if "name_1" not in org_index_names:
                db.organizations.create_index("name", unique=True)
                logger.info("Created unique index on organizations.name field")
            
            if "owner_id_1" not in org_index_names:
                db.organizations.create_index("owner_id")
                logger.info("Created index on organizations.owner_id field")
        except Exception as e:
            logger.warning(f"Could not create indexes on organizations collection: {e}")
        
        # Organization memberships collection indexes
        try:
            existing_membership_indexes = db.org_memberships.list_indexes()
            membership_index_names = [idx["name"] for idx in existing_membership_indexes]
            
            if "org_id_1_user_email_1" not in membership_index_names:
                db.org_memberships.create_index([("org_id", 1), ("user_email", 1)], unique=True)
                logger.info("Created unique compound index on org_memberships (org_id, user_email)")
            
            if "user_email_1" not in membership_index_names:
                db.org_memberships.create_index("user_email")
                logger.info("Created index on org_memberships.user_email field")
            
            if "org_id_1" not in membership_index_names:
                db.org_memberships.create_index("org_id")
                logger.info("Created index on org_memberships.org_id field")
        except Exception as e:
            logger.warning(f"Could not create indexes on org_memberships collection: {e}")
            
    except OperationFailure as e:
        # Log the error but don't fail startup
        logger.warning(f"Could not create indexes: {e}. "
                      f"The application will continue, but you may need to create the indexes manually "
                      f"or grant proper permissions to the MongoDB user.")
    except Exception as e:
        # Catch any other unexpected errors
        logger.warning(f"Unexpected error while creating indexes: {e}")


def get_users_collection():
    """Get users collection"""
    return get_database().users


