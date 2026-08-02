# app/models/community_profile.py
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from app.models.community_post import PostResponseSchema

class ProfileStatsSchema(BaseModel):
    """Farmer community statistics"""
    total_posts: int = 0
    total_likes_received: int = 0
    total_comments_received: int = 0

class UserProfileSchema(BaseModel):
    """Public & private user profile schema"""
    id: str = Field(..., alias="_id")
    full_name: str
    email: Optional[str] = None
    mobile: Optional[str] = None
    role: str = "Farmer"
    bio: Optional[str] = "Passionate about sustainable farming and crop health."
    village: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = "Gujarat"
    profile_image: Optional[str] = None
    cover_image: Optional[str] = None
    created_at: str
    stats: ProfileStatsSchema = ProfileStatsSchema()

    class Config:
        populate_by_name = True

class ProfileUpdateSchema(BaseModel):
    """Schema for updating profile info"""
    bio: Optional[str] = Field(None, max_length=500)
    village: Optional[str] = Field(None, max_length=100)
    district: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    profile_image: Optional[str] = Field(None, description="Profile avatar URL")
    cover_image: Optional[str] = Field(None, description="Cover banner photo URL")

class ProfileResponseSchema(BaseModel):
    """Response wrapper for profile data"""
    success: bool = True
    message: str = "Profile retrieved successfully"
    data: Optional[UserProfileSchema] = None

class UserPostsDataSchema(BaseModel):
    posts: List[PostResponseSchema]
    page: int
    limit: int
    total_count: int
    has_more: bool

class UserPostsResponseSchema(BaseModel):
    success: bool = True
    message: str = "User posts retrieved successfully"
    data: UserPostsDataSchema
