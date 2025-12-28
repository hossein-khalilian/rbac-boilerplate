"""
MongoDB adapter for Casbin policy storage.
Separate adapters for platform and organization policies.
"""
from typing import List, Optional
from casbin import persist
from casbin.model import Model
from pymongo.collection import Collection
from bson import ObjectId


class MongoAdapter(persist.Adapter):
    """
    MongoDB adapter for Casbin.
    Stores policies in a MongoDB collection.
    """
    
    def __init__(self, collection: Collection):
        """
        Initialize MongoDB adapter with a collection.
        
        Args:
            collection: MongoDB collection to store policies
        """
        self.collection = collection
        # Ensure index on policy type for faster queries
        self.collection.create_index("ptype")
        self.collection.create_index([("ptype", 1), ("v0", 1)])
    
    def load_policy(self, model: Model):
        """
        Load all policy rules from MongoDB.
        """
        for doc in self.collection.find({}):
            ptype = doc.get("ptype")
            if not ptype:
                continue
            
            # Build rule array - start with ptype, then add v0, v1, etc.
            rule = [ptype]
            # Add all v0-v5 fields that exist (skip if value is empty or None)
            for i in range(6):
                key = f"v{i}"
                if key in doc and doc[key]:
                    # Skip if v0 equals ptype (redundant "g" or "p")
                    if i == 0 and doc[key] == ptype:
                        continue
                    rule.append(doc[key])
            
            if len(rule) > 1:  # Only add if we have more than just ptype
                persist.load_policy_line(" ".join(rule), model)
    
    def save_policy(self, model: Model):
        """
        Save all policy rules to MongoDB.
        """
        # Clear existing policies
        self.collection.delete_many({})
        
        # Save all policy rules
        for sec in ["p", "g"]:
            if sec not in model.model:
                continue
            for ptype, ast in model.model[sec].items():
                for rule in ast.policy:
                    self._save_policy_line(ptype, rule)
    
    def _save_policy_line(self, ptype: str, rule: List[str]):
        """
        Save a single policy line to MongoDB.
        """
        doc = {"ptype": ptype}
        # Skip first element if it matches ptype (redundant)
        start_idx = 1 if rule and len(rule) > 0 and rule[0] == ptype else 0
        for i, val in enumerate(rule[start_idx:], start=0):
            if val:  # Only save non-empty values
                doc[f"v{i}"] = val
        
        self.collection.insert_one(doc)
    
    def add_policy(self, sec: str, ptype: str, rule: List[str]) -> bool:
        """
        Add a policy rule.
        """
        doc = {"ptype": ptype}
        # Skip first element if it matches ptype (redundant)
        start_idx = 1 if rule and len(rule) > 0 and rule[0] == ptype else 0
        for i, val in enumerate(rule[start_idx:], start=0):
            if val:  # Only save non-empty values
                doc[f"v{i}"] = val
        
        # Check if policy already exists
        if self.collection.find_one(doc):
            return False
        
        self.collection.insert_one(doc)
        return True
    
    def remove_policy(self, sec: str, ptype: str, rule: List[str]) -> bool:
        """
        Remove a policy rule.
        """
        doc = {"ptype": ptype}
        # Skip first element if it matches ptype (redundant)
        start_idx = 1 if rule and len(rule) > 0 and rule[0] == ptype else 0
        for i, val in enumerate(rule[start_idx:], start=0):
            if val:  # Only save non-empty values
                doc[f"v{i}"] = val
        
        result = self.collection.delete_one(doc)
        return result.deleted_count > 0
    
    def remove_filtered_policy(self, sec: str, ptype: str, field_index: int, *field_values: str) -> bool:
        """
        Remove policies that match the filter.
        """
        doc = {"ptype": ptype}
        for i, val in enumerate(field_values):
            if val:
                doc[f"v{field_index + i}"] = val
        
        result = self.collection.delete_many(doc)
        return result.deleted_count > 0


