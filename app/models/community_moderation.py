# app/models/community_moderation.py
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field

class ReportPostRequestSchema(BaseModel):
    reason: str = Field(..., description="Report reason: Spam, Fake Information, Offensive Content, Harassment, Violence, Adult Content, Other")
    description: Optional[str] = Field(None, description="Optional extra details")

class ReportCommentRequestSchema(BaseModel):
    reason: str = Field(..., description="Report reason: Spam, Fake Information, Offensive Content, Harassment, Violence, Adult Content, Other")
    description: Optional[str] = Field(None, description="Optional extra details")

class ReportResponseSchema(BaseModel):
    success: bool = True
    message: str = "Report submitted successfully"
    report_id: Optional[str] = Field(None, description="Created report ID")

class BlockUserResponseSchema(BaseModel):
    success: bool = True
    message: str = "User blocked successfully"

class BlockedUserItemSchema(BaseModel):
    user_id: str
    full_name: str
    village: Optional[str] = None
    district: Optional[str] = None
    profile_image: Optional[str] = None
    blocked_at: str

class BlockedUserListResponseSchema(BaseModel):
    success: bool = True
    message: str = "Blocked users retrieved successfully"
    blocked_users: List[BlockedUserItemSchema]
