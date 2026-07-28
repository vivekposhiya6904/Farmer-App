# app/repositories/weather_repository.py
from datetime import datetime
from typing import List, Dict, Any, Optional
from pymongo.errors import DuplicateKeyError
from pymongo import UpdateOne
import logging
from app.database.mongodb import get_db

logger = logging.getLogger(__name__)


class WeatherRepository:
    """Repository for weather data operations - LAZY LOADING"""

    def __init__(self):
        self.db = None
        self.forecast_collection = None
        self.notification_collection = None
        self.recommendations_collection = None
        self.advisories_collection = None
        self.prepared_notifications_collection = None
        self.analytics_collection = None
        self.preferences_collection = None
        self.locations_collection = None
        self.queue_collection = None
        self.history_collection = None
        self.summaries_collection = None
        self.user_crops_collection = None
        self.crop_advisories_collection = None
        self.crop_rules_collection = None
        # DO NOT call _ensure_connection here - lazy loading
    
    def _ensure_connection(self):
        """Ensure database connection is established (lazy loading)"""
        try:
            if self.db is None:
                self.db = get_db()
                self.forecast_collection = self.db["weather_forecasts"]
                self.notification_collection = self.db["weather_notifications"]
                self.recommendations_collection = self.db["weather_recommendations"]
                self.advisories_collection = self.db["weather_advisories"]
                self.prepared_notifications_collection = self.db["prepared_notifications"]
                self.analytics_collection = self.db["weather_analytics"]
                self.preferences_collection = self.db["weather_preferences"]
                self.locations_collection = self.db["user_saved_locations"]
                self.queue_collection = self.db["weather_notification_queue"]
                self.history_collection = self.db["weather_notification_history"]
                self.summaries_collection = self.db["weather_summaries"]
                self.user_crops_collection = self.db["user_crops"]
                self.crop_advisories_collection = self.db["crop_advisories"]
                self.crop_rules_collection = self.db["crop_rules"]
            return True
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            return False
    
    # ... rest of your methods (each should call self._ensure_connection() first)
    
    def save_forecast(self, location: str, forecast_data: List[Dict[str, Any]]) -> int:
        """
        Save forecast data to MongoDB (upsert via bulk write)
        
        Returns:
            Number of records saved
        """
        if not self._ensure_connection():
            logger.error(f"Cannot save forecast: database not connected")
            return 0
            
        try:
            operations = []
            now = datetime.utcnow()
            for day_data in forecast_data:
                day_data["updated_at"] = now
                operations.append(UpdateOne(
                    {
                        "location": location,
                        "forecast_date": day_data["forecast_date"]
                    },
                    {"$set": day_data},
                    upsert=True
                ))
            
            if operations:
                result = self.forecast_collection.bulk_write(operations, ordered=False)
                saved_count = (result.modified_count or 0) + (result.upserted_count or 0) + (result.matched_count or 0)
                logger.info(f"Bulk saved/updated {saved_count} forecast records for {location}")
                return len(forecast_data)
            return 0
            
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

    def get_notifications_by_location(self, location: str) -> List[Dict[str, Any]]:
        """Get alerts/notifications for a specific location"""
        self._ensure_connection()
        try:
            location_normalized = location.strip().title()
            cursor = self.notification_collection.find(
                {
                    "location": location_normalized,
                    "$or": [
                        {"expires_at": {"$gte": datetime.utcnow()}},
                        {"is_active": True},
                        {"sent": False}
                    ]
                }
            ).sort("created_at", -1)
            
            notifications = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                # Map legacy fields just in case
                if "alert_id" not in doc:
                    doc["alert_id"] = doc["_id"]
                notifications.append(doc)
            return notifications
        except Exception as e:
            logger.error(f"Error getting notifications for location {location}: {e}")
            return []

    def save_alert(self, alert_data: Dict[str, Any]) -> bool:
        """Save a weather alert, updating it if an active alert already exists for the same location, date, and type."""
        self._ensure_connection()
        try:
            location = alert_data["location"]
            forecast_date = alert_data["forecast_date"]
            alert_type = alert_data["alert_type"]
            
            # Check for existing active alert
            existing = self.notification_collection.find_one({
                "location": location,
                "forecast_date": forecast_date,
                "alert_type": alert_type,
                "is_active": True,
                "expires_at": {"$gte": datetime.utcnow()}
            })
            
            if existing:
                # Update the existing alert
                self.notification_collection.update_one(
                    {"_id": existing["_id"]},
                    {"$set": alert_data}
                )
                logger.info(f"Updated existing active alert for {location} ({alert_type}) on {forecast_date}")
            else:
                # Insert new alert
                self.notification_collection.insert_one(alert_data)
                logger.info(f"Created new alert for {location} ({alert_type}) on {forecast_date}")
            return True
        except Exception as e:
            logger.error(f"Error saving alert: {e}")
            return False

    def save_alerts_bulk(self, alerts_list: List[Dict[str, Any]]) -> int:
        """Save a list of weather alerts using bulk write to avoid duplicate network trips."""
        self._ensure_connection()
        if not alerts_list:
            return 0
        try:
            operations = []
            for alert in alerts_list:
                operations.append(UpdateOne(
                    {
                        "location": alert["location"],
                        "forecast_date": alert["forecast_date"],
                        "alert_type": alert["alert_type"],
                        "is_active": True
                    },
                    {"$set": alert},
                    upsert=True
                ))
            if operations:
                self.notification_collection.bulk_write(operations, ordered=False)
                return len(alerts_list)
            return 0
        except Exception as e:
            logger.error(f"Error bulk saving alerts: {e}")
            return 0

    def save_recommendation(self, rec_data: Dict[str, Any]) -> bool:
        """Save a farming recommendation (upsert to avoid duplicates)."""
        self._ensure_connection()
        try:
            location = rec_data["location"]
            crop_type = rec_data["crop_type"]
            category = rec_data["category"]
            forecast_date = rec_data["forecast_date"]
            
            self.recommendations_collection.update_one(
                {
                    "location": location,
                    "crop_type": crop_type,
                    "category": category,
                    "forecast_date": forecast_date
                },
                {"$set": rec_data},
                upsert=True
            )
            return True
        except Exception as e:
            logger.error(f"Error saving recommendation: {e}")
            return False

    def save_recommendations_bulk(self, rec_list: List[Dict[str, Any]]) -> int:
        """Save a list of farming recommendations using bulk write."""
        self._ensure_connection()
        if not rec_list:
            return 0
        try:
            operations = []
            for rec in rec_list:
                operations.append(UpdateOne(
                    {
                        "location": rec["location"],
                        "crop_type": rec["crop_type"],
                        "category": rec["category"],
                        "forecast_date": rec["forecast_date"]
                    },
                    {"$set": rec},
                    upsert=True
                ))
            if operations:
                self.recommendations_collection.bulk_write(operations, ordered=False)
                return len(rec_list)
            return 0
        except Exception as e:
            logger.error(f"Error bulk saving recommendations: {e}")
            return 0

    def get_recommendations(self, location: str, crop_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get active farming recommendations for a location, optionally filtered by crop type."""
        self._ensure_connection()
        try:
            location_normalized = location.strip().title()
            query = {
                "location": location_normalized,
                "expires_at": {"$gte": datetime.utcnow()}
            }
            if crop_type:
                query["crop_type"] = crop_type.strip().lower()
                
            cursor = self.recommendations_collection.find(query).sort("generated_at", -1)
            
            recommendations = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                doc["recommendation_id"] = doc["_id"]
                recommendations.append(doc)
            return recommendations
        except Exception as e:
            logger.error(f"Error getting recommendations for location {location}: {e}")
            return []

    def delete_old_recommendations(self, days_to_keep: int = 7) -> int:
        """Delete recommendations older than specified days."""
        self._ensure_connection()
        try:
            cutoff_date = datetime.utcnow().date()
            result = self.recommendations_collection.delete_many(
                {"forecast_date": {"$lt": cutoff_date.isoformat()}}
            )
            logger.info(f"Deleted {result.deleted_count} old recommendation records")
            return result.deleted_count
        except Exception as e:
            logger.error(f"Error deleting old recommendations: {e}")
            return 0

    def save_advisory(self, advisory_data: Dict[str, Any]) -> bool:
        """Save a farming advisory (upsert to avoid duplicates)."""
        self._ensure_connection()
        try:
            location = advisory_data["location"]
            weather_condition = advisory_data["weather_condition"]
            forecast_date = advisory_data.get("forecast_date")
            
            query = {
                "location": location,
                "weather_condition": weather_condition
            }
            if forecast_date:
                query["forecast_date"] = forecast_date
                
            self.advisories_collection.update_one(
                query,
                {"$set": advisory_data},
                upsert=True
            )
            return True
        except Exception as e:
            logger.error(f"Error saving advisory: {e}")
            return False

    def save_advisories_bulk(self, advisories_list: List[Dict[str, Any]]) -> int:
        """Save multiple advisories in bulk."""
        self._ensure_connection()
        if not advisories_list:
            return 0
        try:
            operations = []
            for advisory in advisories_list:
                query = {
                    "location": advisory["location"],
                    "weather_condition": advisory["weather_condition"]
                }
                if advisory.get("forecast_date"):
                    query["forecast_date"] = advisory["forecast_date"]
                operations.append(UpdateOne(
                    query,
                    {"$set": advisory},
                    upsert=True
                ))
            if operations:
                self.advisories_collection.bulk_write(operations, ordered=False)
                return len(advisories_list)
            return 0
        except Exception as e:
            logger.error(f"Error bulk saving advisories: {e}")
            return 0

    def get_advisories(self, location: str) -> List[Dict[str, Any]]:
        """Get active farming advisories for a location."""
        self._ensure_connection()
        try:
            location_normalized = location.strip().title()
            cursor = self.advisories_collection.find({
                "location": location_normalized,
                "expiry": {"$gte": datetime.utcnow()}
            }).sort("timestamp", -1)
            
            advisories = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                if "advisory_id" not in doc:
                    doc["advisory_id"] = doc["_id"]
                advisories.append(doc)
            return advisories
        except Exception as e:
            logger.error(f"Error getting advisories for location {location}: {e}")
            return []

    def delete_old_advisories(self, days_to_keep: int = 7) -> int:
        """Delete advisories older than specified days."""
        self._ensure_connection()
        try:
            cutoff_date = datetime.utcnow().date()
            result = self.advisories_collection.delete_many(
                {"forecast_date": {"$lt": cutoff_date.isoformat()}}
            )
            logger.info(f"Deleted {result.deleted_count} old advisory records")
            return result.deleted_count
        except Exception as e:
            logger.error(f"Error deleting old advisories: {e}")
            return 0

    def save_prepared_notification(self, notification_data: Dict[str, Any]) -> bool:
        """Save a prepared notification payload."""
        self._ensure_connection()
        try:
            today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            existing = self.prepared_notifications_collection.find_one({
                "target": notification_data["target"],
                "title": notification_data["title"],
                "created_time": {"$gte": today_start}
            })
            if existing:
                return False
            
            self.prepared_notifications_collection.insert_one(notification_data)
            return True
        except Exception as e:
            logger.error(f"Error saving prepared notification: {e}")
            return False

    def save_prepared_notifications_bulk(self, notifications_list: List[Dict[str, Any]]) -> int:
        """Save multiple prepared notification payloads in bulk."""
        self._ensure_connection()
        if not notifications_list:
            return 0
        try:
            inserted = 0
            for notif in notifications_list:
                if self.save_prepared_notification(notif):
                    inserted += 1
            return inserted
        except Exception as e:
            logger.error(f"Error bulk saving prepared notifications: {e}")
            return 0

    def get_prepared_notifications(self, target: Optional[str] = None, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieve prepared notifications."""
        self._ensure_connection()
        try:
            query = {}
            if target:
                query["target"] = target.strip().title()
            if status:
                query["status"] = status
                
            cursor = self.prepared_notifications_collection.find(query).sort("created_time", -1)
            notifications = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                notifications.append(doc)
            return notifications
        except Exception as e:
            logger.error(f"Error getting prepared notifications: {e}")
            return []

    def save_analytics(self, analytics_data: Dict[str, Any]) -> bool:
        """Save or update weather analytics for a location."""
        self._ensure_connection()
        try:
            location = analytics_data["location"]
            self.analytics_collection.update_one(
                {"location": location},
                {"$set": analytics_data},
                upsert=True
            )
            return True
        except Exception as e:
            logger.error(f"Error saving weather analytics: {e}")
            return False

    def get_analytics(self, location: str) -> Optional[Dict[str, Any]]:
        """Get weather analytics for a location."""
        self._ensure_connection()
        try:
            location_normalized = location.strip().title()
            doc = self.analytics_collection.find_one({"location": location_normalized})
            if doc:
                doc["_id"] = str(doc["_id"])
                return doc
            return None
        except Exception as e:
            logger.error(f"Error getting weather analytics for location {location}: {e}")
            return None

    # Weather Preferences methods
    def save_preferences(self, user_id: str, prefs_data: Dict[str, Any]) -> bool:
        """Create or update user weather preferences."""
        self._ensure_connection()
        try:
            prefs_data["user_id"] = user_id
            prefs_data["updated_at"] = datetime.utcnow()
            
            # Filter out _id to avoid immutability error
            prefs_data_copy = {k: v for k, v in prefs_data.items() if k != "_id"}
            
            self.preferences_collection.update_one(
                {"user_id": user_id},
                {"$set": prefs_data_copy},
                upsert=True
            )
            return True
        except Exception as e:
            logger.error(f"Error saving weather preferences for user {user_id}: {e}")
            return False

    def get_preferences(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user weather preferences."""
        self._ensure_connection()
        try:
            doc = self.preferences_collection.find_one({"user_id": user_id})
            if doc:
                doc["_id"] = str(doc["_id"])
                return doc
            return None
        except Exception as e:
            logger.error(f"Error getting weather preferences for user {user_id}: {e}")
            return None

    # User Saved Locations methods
    def add_saved_location(self, user_id: str, location_data: Dict[str, Any]) -> bool:
        """Add a saved location for a user."""
        self._ensure_connection()
        try:
            location_data["user_id"] = user_id
            location_data["created_time"] = datetime.utcnow()
            
            # If set to default, reset other defaults first
            if location_data.get("is_default", False):
                self.locations_collection.update_many(
                    {"user_id": user_id},
                    {"$set": {"is_default": False}}
                )
                
            self.locations_collection.insert_one(location_data)
            if "_id" in location_data:
                location_data["_id"] = str(location_data["_id"])
            
            # Sync with weather preferences if this is default
            if location_data.get("is_default", False):
                coords = {
                    "latitude": location_data.get("latitude"),
                    "longitude": location_data.get("longitude")
                }
                prefs_update = {
                    "default_location": location_data.get("location_name"),
                    "district": location_data.get("district"),
                    "gps_coordinates": coords
                }
                self.preferences_collection.update_one(
                    {"user_id": user_id},
                    {"$set": prefs_update},
                    upsert=True
                )
            return True
        except Exception as e:
            logger.error(f"Error adding saved location for user {user_id}: {e}")
            return False

    def get_saved_locations(self, user_id: str) -> List[Dict[str, Any]]:
        """Get all saved locations for a user."""
        self._ensure_connection()
        try:
            cursor = self.locations_collection.find({"user_id": user_id}).sort("created_time", -1)
            locs = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                locs.append(doc)
            return locs
        except Exception as e:
            logger.error(f"Error getting saved locations for user {user_id}: {e}")
            return []

    def get_saved_location(self, user_id: str, location_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific saved location by user_id and location_id."""
        self._ensure_connection()
        try:
            doc = self.locations_collection.find_one({"user_id": user_id, "location_id": location_id})
            if doc:
                doc["_id"] = str(doc["_id"])
                return doc
            return None
        except Exception as e:
            logger.error(f"Error getting saved location {location_id} for user {user_id}: {e}")
            return None

    def delete_saved_location(self, user_id: str, location_id: str) -> bool:
        """Delete a user's saved location."""
        self._ensure_connection()
        try:
            res = self.locations_collection.delete_one({"user_id": user_id, "location_id": location_id})
            return res.deleted_count > 0
        except Exception as e:
            logger.error(f"Error deleting saved location {location_id} for user {user_id}: {e}")
            return False

    def update_saved_location(self, user_id: str, location_id: str, update_data: Dict[str, Any]) -> bool:
        """Update a user's saved location."""
        self._ensure_connection()
        try:
            if update_data.get("is_default", False):
                self.locations_collection.update_many(
                    {"user_id": user_id},
                    {"$set": {"is_default": False}}
                )
                
            # Filter out _id to avoid immutability error
            update_data_copy = {k: v for k, v in update_data.items() if k != "_id"}
            
            res = self.locations_collection.update_one(
                {"user_id": user_id, "location_id": location_id},
                {"$set": update_data_copy}
            )
            
            # Sync with weather preferences if this is default
            if update_data.get("is_default", False):
                loc_doc = self.locations_collection.find_one({"user_id": user_id, "location_id": location_id})
                if loc_doc:
                    coords = {
                        "latitude": loc_doc.get("latitude"),
                        "longitude": loc_doc.get("longitude")
                    }
                    prefs_update = {
                        "default_location": loc_doc.get("location_name"),
                        "district": loc_doc.get("district"),
                        "gps_coordinates": coords
                    }
                    self.preferences_collection.update_one(
                        {"user_id": user_id},
                        {"$set": prefs_update},
                        upsert=True
                    )
            return res.matched_count > 0
        except Exception as e:
            logger.error(f"Error updating saved location {location_id} for user {user_id}: {e}")
            return False

    def set_default_location(self, user_id: str, location_id: str) -> bool:
        """Sets a saved location as the default, resetting others for this user."""
        self._ensure_connection()
        try:
            self.locations_collection.update_many(
                {"user_id": user_id},
                {"$set": {"is_default": False}}
            )
            result = self.locations_collection.update_one(
                {"user_id": user_id, "location_id": location_id},
                {"$set": {"is_default": True}}
            )
            
            loc_doc = self.locations_collection.find_one({"user_id": user_id, "location_id": location_id})
            if loc_doc:
                coords = {
                    "latitude": loc_doc.get("latitude"),
                    "longitude": loc_doc.get("longitude")
                }
                prefs_update = {
                    "default_location": loc_doc.get("location_name"),
                    "district": loc_doc.get("district"),
                    "gps_coordinates": coords
                }
                self.preferences_collection.update_one(
                    {"user_id": user_id},
                    {"$set": prefs_update},
                    upsert=True
                )
            return result.matched_count > 0
        except Exception as e:
            logger.error(f"Error setting default location: {e}")
            return False

    # Notification Queue methods
    def queue_notification(self, notif_data: Dict[str, Any]) -> bool:
        """Add a notification payload to queue."""
        self._ensure_connection()
        try:
            notif_data["created_time"] = datetime.utcnow()
            self.queue_collection.insert_one(notif_data)
            if "_id" in notif_data:
                notif_data["_id"] = str(notif_data["_id"])
            return True
        except Exception as e:
            logger.error(f"Error queuing notification: {e}")
            return False

    def queue_notifications_bulk(self, list_data: List[Dict[str, Any]]) -> int:
        """Bulk insert notifications into queue."""
        self._ensure_connection()
        if not list_data:
            return 0
        try:
            now = datetime.utcnow()
            for notif in list_data:
                notif["created_time"] = now
            res = self.queue_collection.insert_many(list_data)
            return len(res.inserted_ids)
        except Exception as e:
            logger.error(f"Error bulk queuing notifications: {e}")
            return 0

    def get_pending_notifications(self) -> List[Dict[str, Any]]:
        """Get pending scheduled notifications ready for processing."""
        self._ensure_connection()
        try:
            now = datetime.utcnow()
            cursor = self.queue_collection.find({
                "status": "pending",
                "scheduled_time": {"$lte": now}
            })
            list_notif = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                list_notif.append(doc)
            return list_notif
        except Exception as e:
            logger.error(f"Error fetching pending notifications: {e}")
            return []

    def update_queue_status(self, notification_id: str, status: str, sent_time: Optional[datetime] = None, retries: int = 0) -> bool:
        """Update status of a queued notification."""
        self._ensure_connection()
        try:
            from bson.objectid import ObjectId
            update_fields = {"status": status, "retries": retries}
            if sent_time:
                update_fields["sent_time"] = sent_time
                
            res = self.queue_collection.update_one(
                {"_id": ObjectId(notification_id)},
                {"$set": update_fields}
            )
            return res.modified_count > 0
        except Exception as e:
            logger.error(f"Error updating queue status for {notification_id}: {e}")
            return False

    # Notification History methods
    def save_notification_history(self, history_data: Dict[str, Any]) -> bool:
        """Save a notification to history."""
        self._ensure_connection()
        try:
            self.history_collection.insert_one(history_data)
            if "_id" in history_data:
                history_data["_id"] = str(history_data["_id"])
            return True
        except Exception as e:
            logger.error(f"Error saving notification history: {e}")
            return False

    def get_notification_history(self, user_id: str) -> List[Dict[str, Any]]:
        """Get notification history for a specific user."""
        self._ensure_connection()
        try:
            cursor = self.history_collection.find({"user_id": user_id}).sort("created_time", -1)
            history = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                if "notification_id" not in doc:
                    doc["notification_id"] = doc["_id"]
                history.append(doc)
            return history
        except Exception as e:
            logger.error(f"Error getting notification history for user {user_id}: {e}")
            return []

    def get_notification_by_id(self, user_id: str, notification_id: str) -> Optional[Dict[str, Any]]:
        """Get single notification from user's history."""
        self._ensure_connection()
        try:
            from bson.objectid import ObjectId
            doc = self.history_collection.find_one({
                "user_id": user_id,
                "$or": [{"_id": ObjectId(notification_id) if ObjectId.is_valid(notification_id) else None}, {"notification_id": notification_id}]
            })
            if doc:
                doc["_id"] = str(doc["_id"])
                doc["notification_id"] = doc["_id"]
                return doc
            return None
        except Exception as e:
            logger.error(f"Error getting notification {notification_id} for user {user_id}: {e}")
            return None

    def delete_notification_history_item(self, user_id: str, notification_id: str) -> bool:
        """Delete single notification from user's history."""
        self._ensure_connection()
        try:
            from bson.objectid import ObjectId
            res = self.history_collection.delete_one({
                "user_id": user_id,
                "$or": [{"_id": ObjectId(notification_id) if ObjectId.is_valid(notification_id) else None}, {"notification_id": notification_id}]
            })
            return res.deleted_count > 0
        except Exception as e:
            logger.error(f"Error deleting notification {notification_id} for user {user_id}: {e}")
            return False

    # Weather Summaries methods
    def save_daily_summary(self, summary_data: Dict[str, Any]) -> bool:
        """Save a daily weather summary for historical reference."""
        self._ensure_connection()
        try:
            location = summary_data["location"]
            forecast_date = summary_data["forecast_date"]
            self.summaries_collection.update_one(
                {"location": location, "forecast_date": forecast_date},
                {"$set": summary_data},
                upsert=True
            )
            return True
        except Exception as e:
            logger.error(f"Error saving weather summary: {e}")
            return False

    def get_daily_summary(self, location: str, date: str) -> Optional[Dict[str, Any]]:
        """Get a daily weather summary."""
        self._ensure_connection()
        try:
            location_normalized = location.strip().title()
            doc = self.summaries_collection.find_one({
                "location": location_normalized,
                "forecast_date": date
            })
            if doc:
                doc["_id"] = str(doc["_id"])
                return doc
            return None
        except Exception as e:
            logger.error(f"Error getting daily summary for location {location} on {date}: {e}")
            return None

    # User Crops methods
    def add_user_crop(self, user_id: str, crop_data: Dict[str, Any]) -> bool:
        """Add a saved crop to user's crop profile."""
        self._ensure_connection()
        try:
            crop_data["user_id"] = user_id
            crop_data["created_time"] = datetime.utcnow()
            self.user_crops_collection.insert_one(crop_data)
            if "_id" in crop_data:
                crop_data["_id"] = str(crop_data["_id"])
            return True
        except Exception as e:
            logger.error(f"Error adding user crop for user {user_id}: {e}")
            return False

    def get_user_crops(self, user_id: str) -> List[Dict[str, Any]]:
        """List all crops saved in user's profile."""
        self._ensure_connection()
        try:
            cursor = self.user_crops_collection.find({"user_id": user_id}).sort("created_time", -1)
            crops = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                crops.append(doc)
            return crops
        except Exception as e:
            logger.error(f"Error getting user crops for user {user_id}: {e}")
            return []

    def get_user_crop_by_id(self, user_id: str, crop_id: str) -> Optional[Dict[str, Any]]:
        """Get details of a specific user crop by ID."""
        self._ensure_connection()
        try:
            doc = self.user_crops_collection.find_one({"user_id": user_id, "crop_id": crop_id})
            if doc:
                doc["_id"] = str(doc["_id"])
                return doc
            return None
        except Exception as e:
            logger.error(f"Error getting user crop {crop_id} for user {user_id}: {e}")
            return None

    def update_user_crop(self, user_id: str, crop_id: str, update_data: Dict[str, Any]) -> bool:
        """Update a saved crop in user's profile."""
        self._ensure_connection()
        try:
            # Filter out _id to avoid immutability error
            update_copy = {k: v for k, v in update_data.items() if k != "_id"}
            res = self.user_crops_collection.update_one(
                {"user_id": user_id, "crop_id": crop_id},
                {"$set": update_copy}
            )
            return res.matched_count > 0
        except Exception as e:
            logger.error(f"Error updating user crop {crop_id} for user {user_id}: {e}")
            return False

    def delete_user_crop(self, user_id: str, crop_id: str) -> bool:
        """Delete a saved crop from user's profile."""
        self._ensure_connection()
        try:
            res = self.user_crops_collection.delete_one({"user_id": user_id, "crop_id": crop_id})
            return res.deleted_count > 0
        except Exception as e:
            logger.error(f"Error deleting user crop {crop_id} for user {user_id}: {e}")
            return False

    # Crop Advisories methods
    def save_crop_advisories_bulk(self, advisories: List[Dict[str, Any]]) -> int:
        """Upsert a list of crop advisories in bulk."""
        self._ensure_connection()
        if not advisories:
            return 0
        try:
            from pymongo import UpdateOne
            operations = []
            for adv in advisories:
                location = adv["location"]
                crop_type = adv["crop_type"]
                forecast_date = adv["forecast_date"]
                rule_id = adv["rule_id"]
                
                # Filter out _id to avoid immutability error
                adv_copy = {k: v for k, v in adv.items() if k != "_id"}
                adv_copy["generated_time"] = datetime.utcnow()
                
                operations.append(
                    UpdateOne(
                        {
                            "location": location,
                            "crop_type": crop_type,
                            "forecast_date": forecast_date,
                            "rule_id": rule_id
                        },
                        {"$set": adv_copy},
                        upsert=True
                    )
                )
                
            res = self.crop_advisories_collection.bulk_write(operations)
            return res.upserted_count + res.modified_count
        except Exception as e:
            logger.error(f"Error saving crop advisories bulk: {e}")
            return 0

    def get_crop_advisories_by_location(self, location: str, crop_types: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """Get active crop advisories for a location, optionally filtered by crop type."""
        self._ensure_connection()
        try:
            location_normalized = location.strip().title()
            query = {"location": location_normalized, "expiry": {"$gte": datetime.utcnow()}}
            
            if crop_types:
                # Standardize to lower case for comparison
                crop_types_lower = [c.strip().lower() for c in crop_types]
                query["crop_type"] = {"$in": crop_types_lower}
                
            cursor = self.crop_advisories_collection.find(query).sort("forecast_date", 1)
            advisories = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                advisories.append(doc)
            return advisories
        except Exception as e:
            logger.error(f"Error getting crop advisories for {location}: {e}")
            return []

    def delete_old_crop_advisories(self, days_to_keep: int) -> int:
        """Delete crop advisories older than days_to_keep."""
        self._ensure_connection()
        try:
            from datetime import timedelta
            cutoff = datetime.utcnow() - timedelta(days=days_to_keep)
            res = self.crop_advisories_collection.delete_many({"expiry": {"$lt": cutoff}})
            return res.deleted_count
        except Exception as e:
            logger.error(f"Error cleaning old crop advisories: {e}")
            return 0

    # Crop Rules methods
    def get_all_crop_rules(self) -> List[Dict[str, Any]]:
        """Get all configurable crop rules."""
        self._ensure_connection()
        try:
            cursor = self.crop_rules_collection.find({})
            rules = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                rules.append(doc)
            return rules
        except Exception as e:
            logger.error(f"Error getting crop rules: {e}")
            return []

    def insert_crop_rule(self, rule_data: Dict[str, Any]) -> bool:
        """Insert a new configurable crop rule."""
        self._ensure_connection()
        try:
            # Filter out _id to avoid immutability error
            rule_copy = {k: v for k, v in rule_data.items() if k != "_id"}
            self.crop_rules_collection.update_one(
                {"rule_id": rule_data["rule_id"]},
                {"$set": rule_copy},
                upsert=True
            )
            return True
        except Exception as e:
            logger.error(f"Error inserting crop rule: {e}")
            return False


# Singleton instance - will connect only when first used
weather_repository = WeatherRepository()