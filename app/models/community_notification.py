# app/models/community_notification.py
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

class NotificationResponseSchema(BaseModel):
    id: str = Field(..., alias="_id", description="Notification ID")
    recipient_user_id: str = Field(..., description="Recipient user ID")
    actor_user_id: str = Field(..., description="Actor user ID who triggered notification")
    actor_name: str = Field(..., description="Actor user name")
    actor_avatar: Optional[str] = Field(None, description="Actor avatar URL")
    notification_type: str = Field(..., description="Type: like, comment, reply, post_deleted, system")
    post_id: Optional[str] = Field(None, description="Target post ID")
    comment_id: Optional[str] = Field(None, description="Target comment ID")
    message: str = Field(..., description="Notification message text")
    is_read: bool = Field(False, description="Read status")
    created_at: str = Field(..., description="ISO creation timestamp")

    class Config:
        populate_by_name = True

class NotificationListResponseData(BaseModel):
    notifications: List[NotificationResponseSchema]
    page: int
    limit: int
    total_count: int
    has_more: bool
    unread_count: int

class NotificationListResponseSchema(BaseModel):
    success: bool = True
    message: str = "Notifications retrieved successfully"
    data: NotificationListResponseData

class UnreadCountResponseSchema(BaseModel):
    success: bool = True
    message: str = "Unread count retrieved successfully"
    unread_count: int
