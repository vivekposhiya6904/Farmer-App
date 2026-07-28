# app/models/community_video.py
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field

class CommunityVideoModel:
    """CommunityVideo model for MongoDB operations"""
    
    def __init__(self, db):
        self.collection = db["community_videos"]
        
    def save_video_metadata(self, video_data: Dict[str, Any]) -> str:
        """Save video metadata to MongoDB"""
        now = datetime.utcnow()
        if "createdAt" not in video_data:
            video_data["createdAt"] = now
        if "updatedAt" not in video_data:
            video_data["updatedAt"] = now
        # Maintain legacy field for compatibility
        if "uploaded_at" not in video_data:
            video_data["uploaded_at"] = now
        if "status" not in video_data:
            video_data["status"] = "uploaded"
            
        result = self.collection.insert_one(video_data)
        return str(result.inserted_id)

    def get_video_by_id(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Get video metadata by MongoDB ID"""
        from bson import ObjectId
        try:
            video = self.collection.find_one({"_id": ObjectId(video_id)})
            if video:
                video["_id"] = str(video["_id"])
            return video
        except Exception:
            return None

class VideoMetadataSchema(BaseModel):
    """Schema for video details"""
    id: str = Field(..., description="MongoDB Document ID")
    title: str = Field(..., description="Title of the video")
    description: Optional[str] = Field(None, description="Description of the video")
    status: str = Field(..., description="Upload status")
    
    # Fields required by the simplified pipeline
    youtubeVideoId: str = Field(..., description="YouTube Video ID")
    youtubeUrl: str = Field(..., description="Constructed YouTube URL")
    thumbnailUrl: str = Field(..., description="Constructed YouTube Thumbnail URL")
    createdAt: str = Field(..., description="MongoDB Document Creation ISO datetime string")
    
    # Optional production / additional fields (for legacy or flexibility)
    videoId: Optional[str] = Field(None, description="YouTube Video ID (legacy alias)")
    publishedAt: Optional[str] = Field(None, description="YouTube Video Published At ISO datetime string")
    uploadedBy: Optional[str] = Field(None, description="Uploader user ID")
    communityId: Optional[str] = Field(None, description="Community ID")
    updatedAt: Optional[str] = Field(None, description="MongoDB Document Update ISO datetime string")
    duration: Optional[str] = Field(None, description="Video duration")
    privacyStatus: Optional[str] = Field(None, description="Video privacy status")
    processingStatus: Optional[str] = Field(None, description="Video processing status")

    # Legacy fields (for backward compatibility)
    youtube_url: Optional[str] = Field(None, description="Constructed YouTube URL (legacy snake_case)")
    youtube_video_id: Optional[str] = Field(None, description="YouTube Video ID (legacy snake_case)")
    uploaded_by: Optional[str] = Field(None, description="Uploader user ID (legacy)")
    uploaded_at: Optional[str] = Field(None, description="ISO datetime string (legacy)")
    file_name: Optional[str] = Field(None, description="Original name of the uploaded file")

class VideoUploadResponse(BaseModel):
    """Response structure for video upload"""
    success: bool = True
    message: str = "Video uploaded successfully"
    data: VideoMetadataSchema
