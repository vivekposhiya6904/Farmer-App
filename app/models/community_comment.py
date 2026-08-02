# app/models/community_comment.py
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

class CommentModel(BaseModel):
    """MongoDB model representation for community comment"""
    id: Optional[str] = Field(None, alias="_id")
    post_id: str
    parent_comment_id: Optional[str] = None  # None for top-level comments; comment_id for 1-level reply
    author_id: str
    author_name: str
    author_avatar: Optional[str] = None
    content: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

class CommentCreateSchema(BaseModel):
    """Schema for creating a new comment or reply"""
    content: str = Field(..., min_length=1, max_length=1000, description="Comment text content")

class CommentItemSchema(BaseModel):
    """Schema for single comment item returned in API responses"""
    id: str = Field(..., alias="_id")
    post_id: str
    parent_comment_id: Optional[str] = None
    author_id: str
    author_name: str
    author_avatar: Optional[str] = None
    content: str
    created_at: str
    replies: List['CommentItemSchema'] = []

class CommentListResponseSchema(BaseModel):
    """Paginated list response schema for post comments"""
    success: bool = True
    message: str = "Comments retrieved successfully"
    data: List[CommentItemSchema] = []

class CommentResponseSchema(BaseModel):
    """Single comment response schema"""
    success: bool = True
    message: str = "Comment processed successfully"
    data: Optional[CommentItemSchema] = None

class LikeResponseSchema(BaseModel):
    """Response schema for toggling like on a post"""
    success: bool = True
    message: str
    data: dict  # {"liked": bool, "likes_count": int}
