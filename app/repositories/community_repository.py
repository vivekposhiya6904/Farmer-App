# app/repositories/community_repository.py
import logging
from typing import Dict, Any, Optional
from app.database.mongodb import get_db
from app.models.community_video import CommunityVideoModel

logger = logging.getLogger(__name__)

class CommunityRepository:
    """Repository for community video database operations - LAZY LOADING"""

    def __init__(self):
        self.db = None
        self.model = None

    def _ensure_connection(self):
        """Ensure database connection is established (lazy loading)"""
        try:
            if self.db is None:
                self.db = get_db()
                self.model = CommunityVideoModel(self.db)
        except Exception as e:
            logger.error(f"Failed to connect to MongoDB in CommunityRepository: {e}")
            raise

    def save_video_metadata(self, video_data: Dict[str, Any]) -> str:
        """Save video upload metadata"""
        self._ensure_connection()
        try:
            return self.model.save_video_metadata(video_data)
        except Exception as e:
            logger.error(f"Error saving video metadata: {e}")
            raise

    def get_video_metadata(self, video_id: str) -> Optional[Dict[str, Any]]:
        """Get video metadata by ID"""
        self._ensure_connection()
        try:
            return self.model.get_video_by_id(video_id)
        except Exception as e:
            logger.error(f"Error getting video metadata for {video_id}: {e}")
            return None

# Singleton instance
community_repository = CommunityRepository()
