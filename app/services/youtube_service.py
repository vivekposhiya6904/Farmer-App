# app/services/youtube_service.py
import os
import logging
from typing import Optional
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from app.config.settings import settings

logger = logging.getLogger(__name__)

class YouTubeService:
    """Service to interact with the YouTube API for video uploads"""
    
    def __init__(self):
        self.scopes = ['https://www.googleapis.com/auth/youtube.upload']

    def get_authenticated_service(self):
        """Build and return an authenticated YouTube service object."""
        if not os.path.exists(settings.TOKEN_FILE):
            raise FileNotFoundError(
                f"YouTube OAuth credentials file not found at '{settings.TOKEN_FILE}'. "
                "Please run 'python scripts/auth_youtube.py' first."
            )

        try:
            creds = Credentials.from_authorized_user_file(settings.TOKEN_FILE, self.scopes)
        except Exception as e:
            logger.error(f"Failed to load credentials from token file: {e}")
            raise ValueError(f"Invalid credentials file format: {e}. Please run the auth script again.")
        
        # Refresh the access token if it's expired
        if creds and creds.expired and creds.refresh_token:
            try:
                logger.info("Refreshing expired YouTube access token...")
                creds.refresh(Request())
                with open(settings.TOKEN_FILE, 'w') as token_file:
                    token_file.write(creds.to_json())
            except Exception as e:
                logger.error(f"Error refreshing access token: {e}")
                raise ValueError("YouTube access token expired and refresh failed. Please run auth script again.")

        return build('youtube', 'v3', credentials=creds)

    def upload_video(self, file_path: str, title: str, description: Optional[str] = None) -> str:
        """
        Uploads a local video file to YouTube.
        Returns:
            str: YouTube Video ID
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Local video file not found at: {file_path}")

        youtube = self.get_authenticated_service()

        body = {
            'snippet': {
                'title': title,
                'description': description or 'Uploaded via Farmer App Community',
                'tags': ['Farmer', 'Agriculture', 'Community'],
                'categoryId': '22'  # People & Blogs
            },
            'status': {
                'privacyStatus': 'public',  # Can be public, private, or unlisted
                'selfDeclaredMadeForKids': False
            }
        }

        # Resumable multipart chunked upload (256 KB chunk size minimum is required by YouTube API)
        media = MediaFileUpload(
            file_path, 
            chunksize=1024*1024, # 1MB chunks
            mimetype='video/*',
            resumable=True
        )

        request = youtube.videos().insert(
            part=','.join(body.keys()),
            body=body,
            media_body=media
        )

        logger.info(f"Starting chunked upload to YouTube for: {title}")
        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                logger.info(f"Upload progress: {int(status.progress() * 100)}% completed.")

        video_id = response.get('id')
        if not video_id:
            raise RuntimeError("YouTube upload succeeded but no video ID was returned.")

        logger.info(f"Video uploaded successfully to YouTube. ID: {video_id}")
        return video_id

# Singleton instance
youtube_service = YouTubeService()
