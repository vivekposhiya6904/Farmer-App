# app/models/user_model.py
from datetime import datetime
from typing import Optional, Dict, Any
from bson import ObjectId

class UserModel:
    """User model for MongoDB operations"""
    
    def __init__(self, db):
        self.collection = db["users"]
    
    def create_user(self, user_data: Dict[str, Any]) -> str:
        """Create a new user"""
        user_data["created_at"] = datetime.utcnow()
        user_data["updated_at"] = datetime.utcnow()
        user_data["is_active"] = True
        
        result = self.collection.insert_one(user_data)
        return str(result.inserted_id)
    
    def find_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Find user by email"""
        user = self.collection.find_one({"email": email})
        if user:
            user["_id"] = str(user["_id"])
        return user
    
    def find_by_mobile(self, mobile: str) -> Optional[Dict[str, Any]]:
        """Find user by mobile number"""
        user = self.collection.find_one({"mobile": mobile})
        if user:
            user["_id"] = str(user["_id"])
        return user
    
    def find_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Find user by ID"""
        try:
            from bson import ObjectId
            user = self.collection.find_one({"_id": ObjectId(user_id)})
            if user:
                user["_id"] = str(user["_id"])
            return user
        except:
            return None
    
    def update_last_login(self, user_id: str) -> None:
        """Update user's last login time"""
        from bson import ObjectId
        self.collection.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"updated_at": datetime.utcnow()}}
        )
    
    def deactivate_user(self, user_id: str) -> bool:
        """Deactivate user account"""
        from bson import ObjectId
        result = self.collection.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"is_active": False, "updated_at": datetime.utcnow()}}
        )
        return result.modified_count > 0
    
    def get_user_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user profile without sensitive data"""
        user = self.find_by_id(user_id)
        if user:
            # Remove sensitive fields
            user.pop("password_hash", None)
        return user

    def update_user_profile(self, user_id: str, profile_data: Dict[str, Any]) -> bool:
        """Update farmer profile details (bio, location, images)"""
        from bson import ObjectId
        profile_data["updated_at"] = datetime.utcnow()
        result = self.collection.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": profile_data}
        )
        return result.modified_count > 0