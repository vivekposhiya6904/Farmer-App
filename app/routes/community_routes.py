# app/routes/community_routes.py
import os
import shutil
import tempfile
import logging
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, File, UploadFile, Form, Depends, HTTPException, status, Query
from fastapi import Request

from app.utils.auth_middleware import JWTBearer, get_current_user
from app.services.youtube_service import youtube_service
from app.utils.youtube_helpers import build_youtube_thumbnail_url, build_youtube_video_url
from app.repositories.community_repository import community_repository
from app.models.community_video import VideoUploadResponse, VideoMetadataSchema
from app.models.community_post import PostCreateSchema, PostResponseSchema, FeedResponseSchema
from app.models.community_comment import (
    CommentCreateSchema,
    CommentResponseSchema,
    CommentListResponseSchema,
    LikeResponseSchema
)
from app.models.community_profile import (
    ProfileUpdateSchema,
    ProfileResponseSchema,
    UserPostsResponseSchema
)
from app.models.community_search import (
    SearchPostsResponseSchema,
    SearchFarmersResponseSchema,
    SearchSuggestionsResponseSchema,
    TrendingResponseSchema
)
from app.models.community_notification import (
    NotificationListResponseSchema,
    UnreadCountResponseSchema
)
from app.models.community_moderation import (
    ReportPostRequestSchema,
    ReportCommentRequestSchema,
    ReportResponseSchema,
    BlockUserResponseSchema,
    BlockedUserListResponseSchema
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/community", tags=["Community"])

def get_optional_user_id(request: Request) -> Optional[str]:
    """Helper to extract user ID from Authorization header if present"""
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None
    token = auth_header.split(" ")[1]
    from app.utils.security import security
    payload = security.decode_token(token)
    if payload and "sub" in payload:
        return payload["sub"]
    return None

@router.get(
    "/feed",
    response_model=FeedResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Get paginated community feed",
    description="Retrieve community feed posts sorted by date descending with optional crop tag filter"
)
async def get_community_feed(
    request: Request,
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(10, ge=1, le=50, description="Items per page"),
    crop_tag: Optional[str] = Query(None, description="Optional crop filter tag")
):
    """Get paginated community feed posts"""
    try:
        user_id = get_optional_user_id(request)
        feed_data = community_repository.get_feed(page=page, limit=limit, crop_tag=crop_tag, current_user_id=user_id)
        return FeedResponseSchema(
            success=True,
            message="Community feed retrieved successfully",
            data=feed_data
        )
    except Exception as e:
        logger.error(f"Error in get_community_feed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve community feed"
        )

@router.post(
    "/posts",
    status_code=status.HTTP_201_CREATED,
    summary="Create a new community post",
    description="Create a new post in the community feed. Requires authentication.",
    dependencies=[Depends(JWTBearer())]
)
async def create_community_post(
    post_in: PostCreateSchema,
    current_user: dict = Depends(get_current_user)
):
    """Create a community feed post"""
    try:
        user_id = str(current_user.get("_id") or current_user.get("id"))
        full_name = current_user.get("full_name") or "Farmer User"
        mobile = current_user.get("mobile", "")
        
        # User location calculation
        location_str = post_in.location or "Gujarat, India"
        
        # Construct post dict
        post_data = {
            "author_id": user_id,
            "author_name": full_name,
            "author_role": "Farmer",
            "author_avatar": None,
            "location": location_str,
            "crop_tag": post_in.crop_tag if post_in.crop_tag else "General",
            "content": post_in.content,
            "image_url": post_in.image_url,
            "video_url": post_in.video_url,
            "youtube_video_id": post_in.youtube_video_id,
            "thumbnail_url": build_youtube_thumbnail_url(post_in.youtube_video_id) if post_in.youtube_video_id else None,
            "likes_count": 0,
            "comments_count": 0
        }
        
        doc_id = community_repository.create_post(post_data)
        saved_post = community_repository.get_post_by_id(doc_id)
        
        if not saved_post:
            raise HTTPException(status_code=500, detail="Failed to retrieve created post")
            
        return {
            "success": True,
            "message": "Community post created successfully",
            "data": saved_post
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating community post: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create community post: {str(e)}"
        )

@router.post(
    "/image/upload",
    status_code=status.HTTP_201_CREATED,
    summary="Upload an image for community post",
    description="Upload an image photo (JPEG/PNG/WEBP). Returns public image URL. Requires authentication.",
    dependencies=[Depends(JWTBearer())]
)
async def upload_community_image(
    request: Request,
    file: UploadFile = File(...)
):
    """Upload photo/image for community post"""
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must be a valid image (e.g. image/jpeg, image/png, image/webp)."
        )

    allowed_extensions = {".jpg", ".jpeg", ".png", ".webp"}
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file extension must be .jpg, .jpeg, .png, or .webp."
        )

    upload_dir = "uploads/images"
    os.makedirs(upload_dir, exist_ok=True)
    
    timestamp = int(datetime.utcnow().timestamp())
    safe_name = f"img_{timestamp}_{os.path.basename(file.filename or 'photo.jpg')}"
    file_path = os.path.join(upload_dir, safe_name)

    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        logger.error(f"Failed to save image file: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save image on server: {e}"
        )

    base_url = str(request.base_url).rstrip("/")
    image_url = f"{base_url}/uploads/images/{safe_name}"

    return {
        "success": True,
        "message": "Image uploaded successfully",
        "data": {
            "image_url": image_url,
            "filename": safe_name
        }
    }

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

    allowed_video_exts = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in allowed_video_exts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded video file extension must be .mp4, .mov, .avi, .mkv, or .webm."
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
            "thumbnailUrl": thumbnail_url,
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
            
            youtubeVideoId=saved_doc["youtubeVideoId"],
            thumbnailUrl=saved_doc["thumbnailUrl"],
            createdAt=created_at_str,
            
            videoId=saved_doc["youtubeVideoId"],
            uploadedBy=saved_doc.get("uploadedBy"),
            communityId=saved_doc.get("communityId"),
            updatedAt=updated_at_str,
            duration=saved_doc.get("duration"),
            privacyStatus=saved_doc.get("privacyStatus"),
            processingStatus=saved_doc.get("processingStatus"),
            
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
        if os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
                logger.info(f"Temporary file deleted successfully: {temp_file_path}")
            except Exception as cleanup_err:
                logger.error(f"Failed to remove temporary file {temp_file_path}: {cleanup_err}")

# --- LIKES & COMMENTS ENDPOINTS ---

@router.post(
    "/posts/{post_id}/like",
    response_model=LikeResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Toggle like/unlike on a post",
    dependencies=[Depends(JWTBearer())]
)
async def toggle_like_post(
    post_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Toggle like or unlike on a community post"""
    try:
        user_id = str(current_user.get("_id") or current_user.get("id"))
        result = community_repository.toggle_like(post_id=post_id, user_id=user_id)
        msg = "Post liked successfully" if result["liked"] else "Post unliked successfully"
        return LikeResponseSchema(
            success=True,
            message=msg,
            data=result
        )
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(val_err))
    except Exception as e:
        logger.error(f"Error toggling like: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to toggle post like")

@router.post(
    "/posts/{post_id}/comments",
    response_model=CommentResponseSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Add a comment to a post",
    dependencies=[Depends(JWTBearer())]
)
async def add_post_comment(
    post_id: str,
    comment_data: CommentCreateSchema,
    current_user: dict = Depends(get_current_user)
):
    """Add a new comment to a community post"""
    try:
        user_id = str(current_user.get("_id") or current_user.get("id"))
        author_name = current_user.get("full_name", "Farmer")
        comment_doc = community_repository.create_comment(
            post_id=post_id,
            author_id=user_id,
            author_name=author_name,
            content=comment_data.content
        )
        return CommentResponseSchema(
            success=True,
            message="Comment posted successfully",
            data=comment_doc
        )
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(val_err))
    except Exception as e:
        logger.error(f"Error adding comment: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to post comment")

@router.get(
    "/posts/{post_id}/comments",
    response_model=CommentListResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Get comments for a post"
)
async def get_post_comments(
    post_id: str
):
    """Retrieve top-level comments and 1-level replies for a post"""
    try:
        comments = community_repository.get_post_comments(post_id=post_id)
        return CommentListResponseSchema(
            success=True,
            message="Comments retrieved successfully",
            data=comments
        )
    except Exception as e:
        logger.error(f"Error getting comments for post {post_id}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to retrieve comments")

@router.post(
    "/comments/{comment_id}/reply",
    response_model=CommentResponseSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Reply to a comment",
    dependencies=[Depends(JWTBearer())]
)
async def reply_to_comment(
    comment_id: str,
    comment_data: CommentCreateSchema,
    current_user: dict = Depends(get_current_user)
):
    """Add a 1-level reply to an existing comment"""
    try:
        user_id = str(current_user.get("_id") or current_user.get("id"))
        author_name = current_user.get("full_name", "Farmer")
        reply_doc = community_repository.create_reply(
            comment_id=comment_id,
            author_id=user_id,
            author_name=author_name,
            content=comment_data.content
        )
        return CommentResponseSchema(
            success=True,
            message="Reply posted successfully",
            data=reply_doc
        )
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(val_err))
    except Exception as e:
        logger.error(f"Error replying to comment: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to post reply")

@router.delete(
    "/comments/{comment_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete own comment",
    dependencies=[Depends(JWTBearer())]
)
async def delete_comment(
    comment_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Delete own comment and its replies"""
    try:
        user_id = str(current_user.get("_id") or current_user.get("id"))
        community_repository.delete_comment(comment_id=comment_id, user_id=user_id)
        return {"success": True, "message": "Comment deleted successfully"}
    except PermissionError as perm_err:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(perm_err))
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(val_err))
    except Exception as e:
        logger.error(f"Error deleting comment {comment_id}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to delete comment")

# --- PROFILE & MY POSTS ENDPOINTS ---

@router.get(
    "/profile/me",
    response_model=ProfileResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Get authenticated farmer profile",
    dependencies=[Depends(JWTBearer())]
)
async def get_my_profile(
    current_user: dict = Depends(get_current_user)
):
    """Retrieve current farmer profile and stats"""
    user_id = str(current_user.get("_id") or current_user.get("id"))
    profile = community_repository.get_full_profile(user_id)
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")
    return ProfileResponseSchema(success=True, message="Profile retrieved", data=profile)

@router.get(
    "/profile/me/posts",
    response_model=UserPostsResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Get authenticated farmer posts",
    dependencies=[Depends(JWTBearer())]
)
async def get_my_posts(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    current_user: dict = Depends(get_current_user)
):
    """Retrieve posts published by current farmer"""
    user_id = str(current_user.get("_id") or current_user.get("id"))
    data = community_repository.get_user_posts(user_id=user_id, page=page, limit=limit, current_user_id=user_id)
    return UserPostsResponseSchema(success=True, message="User posts retrieved", data=data)

@router.get(
    "/profile/{user_id}",
    response_model=ProfileResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Get public farmer profile"
)
async def get_farmer_profile(
    user_id: str
):
    """Retrieve public profile and stats for another farmer"""
    profile = community_repository.get_full_profile(user_id)
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Farmer profile not found")
    return ProfileResponseSchema(success=True, message="Farmer profile retrieved", data=profile)

@router.get(
    "/profile/{user_id}/posts",
    response_model=UserPostsResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Get public farmer posts"
)
async def get_farmer_posts(
    user_id: str,
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50)
):
    """Retrieve posts published by another farmer"""
    current_user_id = get_optional_user_id(request)
    data = community_repository.get_user_posts(user_id=user_id, page=page, limit=limit, current_user_id=current_user_id)
    return UserPostsResponseSchema(success=True, message="Farmer posts retrieved", data=data)

@router.put(
    "/profile",
    response_model=ProfileResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Update farmer profile",
    dependencies=[Depends(JWTBearer())]
)
async def update_farmer_profile(
    profile_in: ProfileUpdateSchema,
    current_user: dict = Depends(get_current_user)
):
    """Update profile bio, location, profile avatar image, and cover photo"""
    user_id = str(current_user.get("_id") or current_user.get("id"))
    update_data = profile_in.model_dump(exclude_unset=True)
    community_repository.update_profile(user_id, update_data)
    updated_profile = community_repository.get_full_profile(user_id)
    return ProfileResponseSchema(success=True, message="Profile updated successfully", data=updated_profile)

@router.delete(
    "/posts/{post_id}",
    status_code=status.HTTP_200_OK,
    summary="Soft delete own post",
    dependencies=[Depends(JWTBearer())]
)
async def delete_community_post(
    post_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Soft delete post owned by current user"""
    try:
        user_id = str(current_user.get("_id") or current_user.get("id"))
        community_repository.soft_delete_post(post_id=post_id, user_id=user_id)
        return {"success": True, "message": "Post deleted successfully"}
    except PermissionError as perm_err:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(perm_err))
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(val_err))
    except Exception as e:
        logger.error(f"Error soft deleting post {post_id}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to delete post")

# --- SEARCH & DISCOVERY ENDPOINTS ---

@router.get(
    "/search/posts",
    response_model=SearchPostsResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Search community posts",
    description="Search posts by caption, crop tag, author name, or location with advanced filters and pagination"
)
async def search_community_posts(
    request: Request,
    q: Optional[str] = Query(None, description="Search query string"),
    crop_tag: Optional[str] = Query(None, description="Crop filter tag"),
    district: Optional[str] = Query(None, description="District filter"),
    village: Optional[str] = Query(None, description="Village filter"),
    date_filter: Optional[str] = Query(None, description="Date filter (today, week, month)"),
    media_type: Optional[str] = Query(None, description="Media type (all, text, image, video)"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50)
):
    """Search posts with advanced filters"""
    try:
        user_id = get_optional_user_id(request)
        res = community_repository.search_posts(
            query_str=q,
            crop_tag=crop_tag,
            district=district,
            village=village,
            date_filter=date_filter,
            media_type=media_type,
            page=page,
            limit=limit,
            current_user_id=user_id
        )
        return SearchPostsResponseSchema(
            success=True,
            message="Search posts retrieved successfully",
            data=res
        )
    except Exception as e:
        logger.error(f"Error in search_community_posts: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to search posts")

@router.get(
    "/search/farmers",
    response_model=SearchFarmersResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Search farmer profiles",
    description="Search farmers by name, village, or district with pagination"
)
async def search_farmers(
    q: Optional[str] = Query(None, description="Search query string"),
    village: Optional[str] = Query(None, description="Village filter"),
    district: Optional[str] = Query(None, description="District filter"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50)
):
    """Search farmer profiles"""
    try:
        res = community_repository.search_farmers(
            query_str=q,
            village=village,
            district=district,
            page=page,
            limit=limit
        )
        return SearchFarmersResponseSchema(
            success=True,
            message="Search farmers retrieved successfully",
            data=res
        )
    except Exception as e:
        logger.error(f"Error in search_farmers: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to search farmers")

@router.get(
    "/search/suggestions",
    response_model=SearchSuggestionsResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Get search suggestions",
    description="Get auto-complete suggestions for query string"
)
async def get_search_suggestions(
    q: str = Query(..., description="Query prefix")
):
    """Get auto-complete search suggestions"""
    try:
        res = community_repository.get_search_suggestions(query_str=q)
        return SearchSuggestionsResponseSchema(
            success=True,
            message="Suggestions retrieved successfully",
            data=res
        )
    except Exception as e:
        logger.error(f"Error in get_search_suggestions: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch suggestions")

@router.get(
    "/trending",
    response_model=TrendingResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Get trending tags, active farmers, and recent posts"
)
async def get_trending_community_data(
    request: Request
):
    """Get trending section data"""
    try:
        user_id = get_optional_user_id(request)
        res = community_repository.get_trending_data(current_user_id=user_id)
        return TrendingResponseSchema(
            success=True,
            message="Trending data retrieved successfully",
            data=res
        )
    except Exception as e:
        logger.error(f"Error in get_trending_community_data: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch trending data")

# --- NOTIFICATION ENDPOINTS ---

@router.get(
    "/notifications",
    response_model=NotificationListResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Get paginated notifications for current farmer",
    dependencies=[Depends(JWTBearer())]
)
async def get_user_notifications(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    unread_only: bool = Query(False),
    current_user: dict = Depends(get_current_user)
):
    """Retrieve notifications list for authenticated user"""
    try:
        user_id = str(current_user.get("_id") or current_user.get("id"))
        res = community_repository.get_user_notifications(user_id=user_id, page=page, limit=limit, unread_only=unread_only)
        return NotificationListResponseSchema(
            success=True,
            message="Notifications retrieved successfully",
            data=res
        )
    except Exception as e:
        logger.error(f"Error getting notifications: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch notifications")

@router.get(
    "/notifications/unread-count",
    response_model=UnreadCountResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Get unread notification count for current farmer",
    dependencies=[Depends(JWTBearer())]
)
async def get_unread_notification_count(
    current_user: dict = Depends(get_current_user)
):
    """Retrieve count of unread notifications for badge counter"""
    try:
        user_id = str(current_user.get("_id") or current_user.get("id"))
        count = community_repository.get_unread_notification_count(user_id=user_id)
        return UnreadCountResponseSchema(
            success=True,
            message="Unread count retrieved",
            unread_count=count
        )
    except Exception as e:
        logger.error(f"Error getting unread count: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch unread count")

@router.post(
    "/notifications/read/{notification_id}",
    status_code=status.HTTP_200_OK,
    summary="Mark single notification as read",
    dependencies=[Depends(JWTBearer())]
)
async def mark_notification_read(
    notification_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Mark a notification as read"""
    try:
        user_id = str(current_user.get("_id") or current_user.get("id"))
        community_repository.mark_notification_as_read(notification_id=notification_id, user_id=user_id)
        return {"success": True, "message": "Notification marked as read"}
    except Exception as e:
        logger.error(f"Error marking notification read: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to mark notification read")

@router.post(
    "/notifications/read-all",
    status_code=status.HTTP_200_OK,
    summary="Mark all user notifications as read",
    dependencies=[Depends(JWTBearer())]
)
async def mark_all_notifications_read(
    current_user: dict = Depends(get_current_user)
):
    """Mark all notifications as read for current user"""
    try:
        user_id = str(current_user.get("_id") or current_user.get("id"))
        modified = community_repository.mark_all_notifications_as_read(user_id=user_id)
        return {"success": True, "message": f"{modified} notifications marked as read"}
    except Exception as e:
        logger.error(f"Error marking all notifications read: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to mark all notifications read")

@router.delete(
    "/notifications/{notification_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a notification",
    dependencies=[Depends(JWTBearer())]
)
async def delete_notification(
    notification_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Delete single notification"""
    try:
        user_id = str(current_user.get("_id") or current_user.get("id"))
        community_repository.delete_notification(notification_id=notification_id, user_id=user_id)
        return {"success": True, "message": "Notification deleted successfully"}
    except Exception as e:
        logger.error(f"Error deleting notification: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to delete notification")

# --- MODERATION ENDPOINTS ---

@router.post(
    "/posts/{post_id}/report",
    response_model=ReportResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Report a post for moderation",
    dependencies=[Depends(JWTBearer())]
)
async def report_community_post(
    post_id: str,
    payload: ReportPostRequestSchema,
    current_user: dict = Depends(get_current_user)
):
    """Report a post for inappropriate content, spam, harassment, etc."""
    try:
        reporter_id = str(current_user.get("_id") or current_user.get("id"))
        report_id = community_repository.report_post(
            post_id=post_id,
            reporter_id=reporter_id,
            reason=payload.reason,
            description=payload.description
        )
        return ReportResponseSchema(
            success=True,
            message="Thank you. The post has been reported for review.",
            report_id=report_id
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        logger.error(f"Error reporting post {post_id}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to report post")

@router.post(
    "/comments/{comment_id}/report",
    response_model=ReportResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Report a comment for moderation",
    dependencies=[Depends(JWTBearer())]
)
async def report_community_comment(
    comment_id: str,
    payload: ReportCommentRequestSchema,
    current_user: dict = Depends(get_current_user)
):
    """Report a comment for inappropriate content"""
    try:
        reporter_id = str(current_user.get("_id") or current_user.get("id"))
        report_id = community_repository.report_comment(
            comment_id=comment_id,
            reporter_id=reporter_id,
            reason=payload.reason,
            description=payload.description
        )
        return ReportResponseSchema(
            success=True,
            message="Thank you. The comment has been reported for review.",
            report_id=report_id
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        logger.error(f"Error reporting comment {comment_id}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to report comment")

@router.post(
    "/users/{user_id}/block",
    response_model=BlockUserResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Block a user",
    dependencies=[Depends(JWTBearer())]
)
async def block_community_user(
    user_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Block a user so their posts and comments no longer appear"""
    try:
        blocker_id = str(current_user.get("_id") or current_user.get("id"))
        community_repository.block_user(blocker_id=blocker_id, blocked_id=user_id)
        return BlockUserResponseSchema(
            success=True,
            message="User blocked successfully"
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        logger.error(f"Error blocking user {user_id}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to block user")

@router.delete(
    "/users/{user_id}/block",
    response_model=BlockUserResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Unblock a user",
    dependencies=[Depends(JWTBearer())]
)
async def unblock_community_user(
    user_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Unblock a user"""
    try:
        blocker_id = str(current_user.get("_id") or current_user.get("id"))
        community_repository.unblock_user(blocker_id=blocker_id, blocked_id=user_id)
        return BlockUserResponseSchema(
            success=True,
            message="User unblocked successfully"
        )
    except Exception as e:
        logger.error(f"Error unblocking user {user_id}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to unblock user")

@router.get(
    "/users/blocked",
    response_model=BlockedUserListResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Get list of blocked users for current farmer",
    dependencies=[Depends(JWTBearer())]
)
async def get_blocked_users(
    current_user: dict = Depends(get_current_user)
):
    """Retrieve list of blocked users"""
    try:
        user_id = str(current_user.get("_id") or current_user.get("id"))
        blocked_users = community_repository.get_blocked_users(user_id=user_id)
        return BlockedUserListResponseSchema(
            success=True,
            message="Blocked users retrieved",
            blocked_users=blocked_users
        )
    except Exception as e:
        logger.error(f"Error getting blocked users: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to fetch blocked users")





