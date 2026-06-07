# app/repositories/weather_repository.py
from datetime import datetime
from typing import List, Dict, Any, Optional
from pymongo.errors import DuplicateKeyError
import logging
from app.database.mongodb import get_db

logger = logging.getLogger(__name__)


class WeatherRepository:
    """Repository for weather data operations - LAZY LOADING"""

    def __init__(self):
        self.db = None
        self.forecast_collection = None
        self.notification_collection = None
        # DO NOT call _ensure_connection here - lazy loading
    
    def _ensure_connection(self):
        """Ensure database connection is established (lazy loading)"""
        try:
            if self.db is None:
                self.db = get_db()
                self.forecast_collection = self.db["weather_forecasts"]
                self.notification_collection = self.db["weather_notifications"]
            return True
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            return False
    
    # ... rest of your methods (each should call self._ensure_connection() first)
    
    def save_forecast(self, location: str, forecast_data: List[Dict[str, Any]]) -> int:
        """
        Save forecast data to MongoDB (upsert)
        
        Returns:
            Number of records saved
        """
        if not self._ensure_connection():
            logger.error(f"Cannot save forecast: database not connected")
            return 0
            
        try:
            saved_count = 0
            
            for day_data in forecast_data:
                day_data["updated_at"] = datetime.utcnow()
                
                try:
                    # Upsert: update if exists, insert if not
                    result = self.forecast_collection.update_one(
                        {
                            "location": location,
                            "forecast_date": day_data["forecast_date"]
                        },
                        {"$set": day_data},
                        upsert=True
                    )
                    saved_count += 1
                    
                except DuplicateKeyError:
                    logger.warning(f"Duplicate forecast for {location} on {day_data['forecast_date']}")
                    continue
            
            logger.info(f"Saved {saved_count} forecast records for {location}")
            return saved_count
            
        except Exception as e:
            logger.error(f"Error saving forecast for {location}: {e}")
            return 0
    
    def get_forecast(self, location: str, days: int = 7) -> List[Dict[str, Any]]:
        """
        Get forecast for a location from database
        
        Args:
            location: Location name
            days: Number of days to retrieve
            
        Returns:
            List of forecast records sorted by date
        """
        if not self._ensure_connection():
            logger.error(f"Cannot get forecast: database not connected")
            return []
            
        try:
            today = datetime.utcnow().date()
            
            cursor = self.forecast_collection.find(
                {
                    "location": location,
                    "forecast_date": {"$gte": today.isoformat()}
                },
                {"_id": 0}
            ).sort("forecast_date", 1).limit(days)
            
            forecasts = list(cursor)
            logger.info(f"Retrieved {len(forecasts)} forecast records for {location}")
            return forecasts
            
        except Exception as e:
            logger.error(f"Error getting forecast for {location}: {e}")
            return []
    
    def delete_old_forecasts(self, days_to_keep: int = 7) -> int:
        """
        Delete forecasts older than specified days
        
        Returns:
            Number of records deleted
        """
        if not self._ensure_connection():
            logger.error(f"Cannot delete old forecasts: database not connected")
            return 0
            
        try:
            cutoff_date = datetime.utcnow().date()
            
            result = self.forecast_collection.delete_many(
                {"forecast_date": {"$lt": cutoff_date.isoformat()}}
            )
            
            logger.info(f"Deleted {result.deleted_count} old forecast records")
            return result.deleted_count
            
        except Exception as e:
            logger.error(f"Error deleting old forecasts: {e}")
            return 0
    
    def create_notification(self, notification_data: Dict[str, Any]) -> bool:
        """
        Create a weather notification (prevent duplicates)
        
        Returns:
            True if created successfully
        """
        if not self._ensure_connection():
            logger.error(f"Cannot create notification: database not connected")
            return False
            
        try:
            # Check if notification already exists
            existing = self.notification_collection.find_one({
                "location": notification_data["location"],
                "forecast_date": notification_data["forecast_date"],
                "notification_type": notification_data["notification_type"]
            })
            
            if existing:
                logger.info(f"Notification already exists for {notification_data['location']}")
                return False
            
            notification_data["created_at"] = datetime.utcnow()
            notification_data["sent"] = False
            
            result = self.notification_collection.insert_one(notification_data)
            logger.info(f"Created notification for {notification_data['location']}")
            return True
            
        except Exception as e:
            logger.error(f"Error creating notification: {e}")
            return False
    
    def get_unsent_notifications(self) -> List[Dict[str, Any]]:
        """
        Get all unsent notifications
        
        Returns:
            List of unsent notifications
        """
        if not self._ensure_connection():
            logger.error(f"Cannot get unsent notifications: database not connected")
            return []
            
        try:
            cursor = self.notification_collection.find(
                {"sent": False},
                {"_id": 0}
            ).sort("created_at", 1)
            
            notifications = list(cursor)
            logger.info(f"Found {len(notifications)} unsent notifications")
            return notifications
            
        except Exception as e:
            logger.error(f"Error getting unsent notifications: {e}")
            return []
        
    # Add this method to WeatherRepository class

    def delete_forecasts_by_location(self, location: str) -> int:
        """
        Delete all forecasts for a specific location (used for clean refresh)
        """
        try:
            self._ensure_connection()
            result = self.forecast_collection.delete_many({"location": location})
            logger.info(f"Deleted {result.deleted_count} forecast records for {location}")
            return result.deleted_count
        except Exception as e:
            logger.error(f"Error deleting forecasts for {location}: {e}")
            return 0


# Singleton instance - will connect only when first used
weather_repository = WeatherRepository()