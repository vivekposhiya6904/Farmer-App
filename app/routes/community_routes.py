# app/routes/community_routes.py
import os
import shutil
import tempfile
import logging
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, File, UploadFile, Form, Depends, HTTPException, status
from fastapi import Request

from app.utils.auth_middleware import JWTBearer, get_current_user
from app.services.youtube_service import youtube_service
from app.utils.youtube_helpers import build_youtube_thumbnail_url, build_youtube_video_url
from app.repositories.community_repository import community_repository
from app.models.community_video import VideoUploadResponse, VideoMetadataSchema

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/community", tags=["Community"])

@router.post(
    "/video/upload",
    response_model=VideoUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a video to the community",
    description="Upload a video to YouTube and save metadata locally. Requires user authentication.",
    dependencies=[Depends(JWTBearer())]
)
async def upload_video(
    request: Request,
    title: str = Form(...),
    description: Optional[str] = Form(None),
    communityId: Optional[str] = Form(None),
    community_id: Optional[str] = Form(None),
    file: UploadFile = File(...),
):
    """
    Upload a video to the community channel:
    - **title**: Video title (3 to 100 characters)
    - **description**: Optional video description
    - **communityId**: Optional community identifier
    - **file**: Multipart video file
    """
    # Log: Upload Started
    logger.info(f"Upload Started for video: '{title}', file: {file.filename or 'unknown'}")

    # Validate file type
    if not file.content_type or not file.content_type.startswith("video/"):
        logger.error(f"Upload API Failure: Invalid file type: {file.content_type}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must be a valid video (e.g. video/mp4, video/mkv)."
        )

    # Save file temporarily to disk
    temp_dir = tempfile.gettempdir()
    safe_filename = os.path.basename(file.filename) if file.filename else "temp_video.mp4"
    temp_file_path = os.path.join(temp_dir, f"upload_{int(datetime.utcnow().timestamp())}_{safe_filename}")

    try:
        with open(temp_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        logger.error(f"Upload API Failure: Failed to write uploaded file to temp disk: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process video file on server: {e}"
        )

    try:
        # Upload to YouTube via the service
        youtube_video_id = youtube_service.upload_video(
            file_path=temp_file_path,
            title=title,
            description=description
        )
        
        # Log: Upload Successful & Video ID Received
        logger.info(f"Upload Successful to YouTube. Video ID: {youtube_video_id}")
        logger.info(f"Video ID Received: {youtube_video_id}")

        # Local URL Generation
        youtube_url = build_youtube_video_url(youtube_video_id)
        thumbnail_url = build_youtube_thumbnail_url(youtube_video_id)
        
        # Log: Thumbnail URL Generated
        logger.info(f"Thumbnail URL Generated: {thumbnail_url}")

        # Get current user for uploaderBy / uploaded_by
        current_user = await get_current_user(request)
        uploader_id = current_user.get("email") or current_user.get("mobile") or current_user.get("id") or "unknown"
        
        actual_community_id = communityId or community_id

        # Prepare MongoDB document
        video_data = {
            # Core metadata fields
            "youtubeVideoId": youtube_video_id,
            "youtubeUrl": youtube_url,
            "thumbnailUrl": thumbnail_url, # Wait, Pydantic/MongoDB fields
            "title": title,
            "description": description,
            "uploadedBy": uploader_id,
            "communityId": actual_community_id,
            "status": "uploaded",
            
            # Legacy/Compatibility fields
            "youtube_url": youtube_url,
            "youtube_video_id": youtube_video_id,
            "uploaded_by": uploader_id,
            "file_name": safe_filename
        }
        # Correct key names matching MongoDB specification in Step 2:
        video_data["thumbnailUrl"] = thumbnail_url

        # Save to MongoDB
        try:
            doc_id = community_repository.save_video_metadata(video_data)
            logger.info(f"MongoDB Save Successful for video ID: {youtube_video_id}, Document ID: {doc_id}")
        except Exception as db_err:
            logger.error(f"Upload API Failure: Failed to save video metadata to MongoDB: {db_err}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Video uploaded to YouTube (ID: {youtube_video_id}) but database save failed: {db_err}"
            )
        
        # Retrieve the updated document to return accurate DB values
        saved_doc = community_repository.get_video_metadata(doc_id)
        if not saved_doc:
            logger.error("Upload API Failure: Metadata saved successfully but document retrieval failed.")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Metadata saved successfully but document retrieval failed."
            )

        # Prepare ISO datetimes for response
        created_at_val = saved_doc.get("createdAt")
        created_at_str = created_at_val.isoformat() if isinstance(created_at_val, datetime) else str(created_at_val)
        
        updated_at_val = saved_doc.get("updatedAt")
        updated_at_str = updated_at_val.isoformat() if isinstance(updated_at_val, datetime) else str(updated_at_val) if updated_at_val else None

        uploaded_at_val = saved_doc.get("uploaded_at")
        uploaded_at_str = uploaded_at_val.isoformat() if isinstance(uploaded_at_val, datetime) else str(uploaded_at_val) if uploaded_at_val else None

        metadata_schema = VideoMetadataSchema(
            id=saved_doc["_id"],
            title=saved_doc["title"],
            description=saved_doc["description"],
            youtubeUrl=saved_doc["youtubeUrl"],
            status=saved_doc["status"],
            
            # Simplified / camelCase production fields (required by Step 4/Step 2)
            youtubeVideoId=saved_doc["youtubeVideoId"],
            thumbnailUrl=saved_doc["thumbnailUrl"],
            createdAt=created_at_str,
            
            # Optional production / additional fields
            videoId=saved_doc["youtubeVideoId"],
            uploadedBy=saved_doc.get("uploadedBy"),
            communityId=saved_doc.get("communityId"),
            updatedAt=updated_at_str,
            duration=saved_doc.get("duration"),
            privacyStatus=saved_doc.get("privacyStatus"),
            processingStatus=saved_doc.get("processingStatus"),
            
            # Legacy fields (for backward compatibility)
            youtube_url=saved_doc.get("youtube_url"),
            youtube_video_id=saved_doc.get("youtube_video_id"),
            uploaded_by=saved_doc.get("uploaded_by"),
            uploaded_at=uploaded_at_str,
            file_name=saved_doc.get("file_name")
        )

        logger.info(f"Response Returned for video ID: {youtube_video_id}")

        return VideoUploadResponse(
            success=True,
            message="Video uploaded successfully.",
            data=metadata_schema
        )

    except HTTPException:
        # Re-raise HTTPExceptions as-is since they have already been formatted and logged
        raise
    except FileNotFoundError as e:
        logger.error(f"Upload API Failure: YouTube auth or file error: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except ValueError as e:
        logger.error(f"Upload API Failure: YouTube token error: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Upload API Failure: Unexpected error during video upload sequence: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Community video upload pipeline failed: {e}"
        )
    finally:
        # Guarantee cleanup of local temporary file
        if os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
                logger.info(f"Temporary file deleted successfully: {temp_file_path}")
            except Exception as cleanup_err:
                logger.error(f"Failed to remove temporary file {temp_file_path}: {cleanup_err}")
