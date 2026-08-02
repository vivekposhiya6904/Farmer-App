import logging
import os
from typing import Optional

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

logger = logging.getLogger(__name__)


class YouTubeService:
    """Service to interact with the YouTube API for video uploads"""

    def __init__(self):
        self.scopes = ["https://www.googleapis.com/auth/youtube.upload"]

    def get_authenticated_service(self):
        """Authenticate using Render Environment Variables."""

        client_id = os.getenv("YOUTUBE_CLIENT_ID")
        client_secret = os.getenv("YOUTUBE_CLIENT_SECRET")
        refresh_token = os.getenv("YOUTUBE_REFRESH_TOKEN")
        token_uri = os.getenv(
            "YOUTUBE_TOKEN_URI",
            "https://oauth2.googleapis.com/token"
        )

        if not client_id:
            raise ValueError("Missing environment variable: YOUTUBE_CLIENT_ID")

        if not client_secret:
            raise ValueError("Missing environment variable: YOUTUBE_CLIENT_SECRET")

        if not refresh_token:
            raise ValueError("Missing environment variable: YOUTUBE_REFRESH_TOKEN")

        creds = Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri=token_uri,
            client_id=client_id,
            client_secret=client_secret,
            scopes=self.scopes,
        )

        try:
            logger.info("Refreshing YouTube access token...")
            creds.refresh(Request())
        except Exception as e:
            logger.error(f"Failed to refresh YouTube token: {e}")
            raise ValueError(
                "Unable to authenticate with YouTube. "
                "Please verify your refresh token and OAuth credentials."
            )

        return build(
            "youtube",
            "v3",
            credentials=creds,
            cache_discovery=False
        )

    def upload_video(
        self,
        file_path: str,
        title: str,
        description: Optional[str] = None
    ) -> str:
        """
        Upload video to YouTube.

        Returns:
            YouTube Video ID
        """

        if not os.path.exists(file_path):
            raise FileNotFoundError(
                f"Video file not found: {file_path}"
            )

        youtube = self.get_authenticated_service()

        body = {
            "snippet": {
                "title": title,
                "description": description or "Uploaded via Farmer App Community",
                "tags": [
                    "Farmer",
                    "Agriculture",
                    "Community"
                ],
                "categoryId": "22"
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False
            }
        }

        media = MediaFileUpload(
            file_path,
            mimetype="video/*",
            resumable=True,
            chunksize=1024 * 1024
        )

        request = youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media
        )

        logger.info(f"Starting YouTube upload: {title}")

        response = None

        while response is None:
            status, response = request.next_chunk()

            if status:
                logger.info(
                    f"Upload progress: {int(status.progress() * 100)}%"
                )

        video_id = response.get("id")

        if not video_id:
            raise RuntimeError(
                "Upload completed but YouTube did not return a video ID."
            )

        logger.info(
            f"Video uploaded successfully. Video ID: {video_id}"
        )

        return video_id


youtube_service = YouTubeService()