# app/models/community_post.py
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

class CommunityPostModel:
    """CommunityPost model for MongoDB operations on 'community_posts' collection"""
    
    def __init__(self, db):
        self.collection = db["community_posts"]
        
    def create_post(self, post_data: Dict[str, Any]) -> str:
        """Create a new community post document"""
        now = datetime.utcnow()
        if "created_at" not in post_data:
            post_data["created_at"] = now
        if "updated_at" not in post_data:
            post_data["updated_at"] = now
        if "likes_count" not in post_data:
            post_data["likes_count"] = 0
        if "likes" not in post_data:
            post_data["likes"] = []
        if "comments_count" not in post_data:
            post_data["comments_count"] = 0
        if "crop_tag" not in post_data or not post_data["crop_tag"]:
            post_data["crop_tag"] = "General"
            
        result = self.collection.insert_one(post_data)
        return str(result.inserted_id)

    def get_post_by_id(self, post_id: str) -> Optional[Dict[str, Any]]:
        """Get post document by MongoDB ObjectId string"""
        from bson import ObjectId
        try:
            post = self.collection.find_one({"_id": ObjectId(post_id)})
            if post:
                post["_id"] = str(post["_id"])
            return post
        except Exception:
            return None

    def get_feed(self, page: int = 1, limit: int = 10, crop_tag: Optional[str] = None, current_user_id: Optional[str] = None) -> Dict[str, Any]:
        """Get paginated posts sorted by created_at descending"""
        query = {}
        if crop_tag and crop_tag.strip().lower() != "all":
            query["crop_tag"] = {"$regex": f"^{crop_tag.strip()}$", "$options": "i"}
            
        total_count = self.collection.count_documents(query)
        skip = (page - 1) * limit
        
        cursor = self.collection.find(query).sort("created_at", -1).skip(skip).limit(limit)
        
        posts = []
        for doc in cursor:
            doc["_id"] = str(doc["_id"])
            likes_list = doc.get("likes", [])
            doc["is_liked_by_me"] = (current_user_id in likes_list) if current_user_id else False

            # Format datetime strings if datetime object
            if isinstance(doc.get("created_at"), datetime):
                doc["created_at"] = doc["created_at"].isoformat()
            if isinstance(doc.get("updated_at"), datetime):
                doc["updated_at"] = doc["updated_at"].isoformat()
            posts.append(doc)
            
        has_more = (skip + len(posts)) < total_count
        
        return {
            "posts": posts,
            "page": page,
            "limit": limit,
            "total_count": total_count,
            "has_more": has_more
        }

# --- Pydantic Schemas ---

class PostCreateSchema(BaseModel):
    content: str = Field(..., min_length=3, max_length=2000, description="Post text content")
    crop_tag: Optional[str] = Field("General", description="Crop tag (e.g. Cotton, Wheat, Groundnut, General)")
    location: Optional[str] = Field(None, description="Location name or district")
    image_url: Optional[str] = Field(None, description="Optional image URL")
    video_url: Optional[str] = Field(None, description="Optional video stream URL")
    youtube_video_id: Optional[str] = Field(None, description="Optional YouTube video ID")

class PostResponseSchema(BaseModel):
    id: str = Field(..., alias="_id", description="MongoDB Post ID")
    author_id: str = Field(..., description="User ID of author")
    author_name: str = Field(..., description="Author full name")
    author_role: Optional[str] = Field("Farmer", description="Farmer role tag")
    author_avatar: Optional[str] = Field(None, description="Author profile avatar URL")
    location: Optional[str] = Field(None, description="Farmer location")
    crop_tag: str = Field("General", description="Crop category tag")
    content: str = Field(..., description="Post text content")
    image_url: Optional[str] = Field(None, description="Image URL")
    video_url: Optional[str] = Field(None, description="Video URL")
    youtube_video_id: Optional[str] = Field(None, description="YouTube Video ID")
    thumbnail_url: Optional[str] = Field(None, description="Video Thumbnail URL")
    likes_count: int = Field(0, description="Number of likes")
    comments_count: int = Field(0, description="Number of comments")
    is_liked_by_me: bool = Field(False, description="Whether current user liked this post")
    created_at: str = Field(..., description="ISO creation timestamp")
    updated_at: Optional[str] = Field(None, description="ISO update timestamp")

    class Config:
        populate_by_name = True

class FeedDataSchema(BaseModel):
    posts: List[PostResponseSchema]
    page: int
    limit: int
    total_count: int
    has_more: bool

class FeedResponseSchema(BaseModel):
    success: bool = True
    message: str = "Community feed retrieved successfully"
    data: FeedDataSchema
