# app/models/community_search.py
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from app.models.community_post import PostResponseSchema

class FarmerSearchItem(BaseModel):
    id: str = Field(..., alias="_id", description="Farmer User ID")
    full_name: str = Field(..., description="Farmer full name")
    profile_image: Optional[str] = Field(None, description="Profile avatar URL")
    village: Optional[str] = Field(None, description="Village name")
    district: Optional[str] = Field(None, description="District name")
    state: Optional[str] = Field(None, description="State name")
    bio: Optional[str] = Field(None, description="Short bio")
    total_posts: int = Field(0, description="Total posts count")
    total_likes_received: int = Field(0, description="Total likes received across posts")

    class Config:
        populate_by_name = True

class SearchPostsResponseData(BaseModel):
    posts: List[PostResponseSchema]
    page: int
    limit: int
    total_count: int
    has_more: bool

class SearchPostsResponseSchema(BaseModel):
    success: bool = True
    message: str = "Search posts retrieved successfully"
    data: SearchPostsResponseData

class SearchFarmersResponseData(BaseModel):
    farmers: List[FarmerSearchItem]
    page: int
    limit: int
    total_count: int
    has_more: bool

class SearchFarmersResponseSchema(BaseModel):
    success: bool = True
    message: str = "Search farmers retrieved successfully"
    data: SearchFarmersResponseData

class SearchSuggestionsData(BaseModel):
    suggestions: List[str]
    crop_tags: List[str]
    locations: List[str]

class SearchSuggestionsResponseSchema(BaseModel):
    success: bool = True
    message: str = "Suggestions retrieved successfully"
    data: SearchSuggestionsData

class TrendingCropTag(BaseModel):
    tag: str
    post_count: int

class TrendingActiveFarmer(BaseModel):
    user_id: str
    full_name: str
    village: Optional[str] = None
    district: Optional[str] = None
    profile_image: Optional[str] = None
    posts_count: int = 0
    likes_count: int = 0

class TrendingData(BaseModel):
    trending_tags: List[TrendingCropTag]
    active_farmers: List[TrendingActiveFarmer]
    recent_posts: List[PostResponseSchema]

class TrendingResponseSchema(BaseModel):
    success: bool = True
    message: str = "Trending data retrieved successfully"
    data: TrendingData
