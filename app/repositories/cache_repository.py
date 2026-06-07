# app/repositories/cache_repository.py
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import logging
from app.database.mongodb import get_db

logger = logging.getLogger(__name__)


class CacheRepository:
    """Repository for temporary weather cache (TTL-based auto-deletion)"""
    
    def __init__(self):
        self.db = None
        self.cache_collection = None
        self._ensure_connection()
    
    def _ensure_connection(self):
        """Ensure database connection is established"""
        try:
            if self.db is None:
                self.db = get_db()
                self.cache_collection = self.db["weather_cache"]
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
    
    def save_forecast_cache(self, location: str, forecast_data: List[Dict[str, Any]]) -> int:
        """
        Save forecast data to cache with TTL
        Each forecast day gets its own document for proper expiration
        """
        try:
            self._ensure_connection()
            saved_count = 0
            now = datetime.utcnow()
            
            for day_data in forecast_data:
                day_data["cached_at"] = now
                day_data["source"] = "weather_api"
                
                # Use upsert to avoid duplicates within cache window
                result = self.cache_collection.update_one(
                    {
                        "location": location,
                        "forecast_date": day_data["forecast_date"]
                    },
                    {"$set": day_data},
                    upsert=True
                )
                saved_count += 1
            
            logger.info(f"Cached {saved_count} forecast records for {location}")
            return saved_count
            
        except Exception as e:
            logger.error(f"Error saving cache for {location}: {e}")
            return 0
    
    def get_cached_forecast(self, location: str, days: int = 7) -> List[Dict[str, Any]]:
        """
        Get cached forecast for a location (only if not expired)
        MongoDB TTL automatically handles expiration
        """
        try:
            self._ensure_connection()
            
            today = datetime.utcnow().date()
            
            cursor = self.cache_collection.find(
                {
                    "location": location,
                    "forecast_date": {"$gte": today.isoformat()}
                },
                {"_id": 0}
            ).sort("forecast_date", 1).limit(days)
            
            cached_forecasts = list(cursor)
            
            if cached_forecasts:
                logger.info(f"Cache HIT: Retrieved {len(cached_forecasts)} records for {location}")
            else:
                logger.info(f"Cache MISS: No cached data for {location}")
            
            return cached_forecasts
            
        except Exception as e:
            logger.error(f"Error getting cached forecast for {location}: {e}")
            return []
    
    def delete_cached_forecast(self, location: str) -> int:
        """
        Manually delete cached forecast for a location
        Useful for forcing refresh
        """
        try:
            self._ensure_connection()
            result = self.cache_collection.delete_many({"location": location})
            logger.info(f"Manually deleted {result.deleted_count} cached records for {location}")
            return result.deleted_count
        except Exception as e:
            logger.error(f"Error deleting cache for {location}: {e}")
            return 0
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics for monitoring
        """
        try:
            self._ensure_connection()
            
            total_count = self.cache_collection.count_documents({})
            unique_locations = len(self.cache_collection.distinct("location"))
            
            # Get oldest and newest cache entries
            oldest = self.cache_collection.find_one({}, sort=[("cached_at", 1)])
            newest = self.cache_collection.find_one({}, sort=[("cached_at", -1)])
            
            # Calculate average age
            pipeline = [
                {"$group": {
                    "_id": None,
                    "avg_age_hours": {
                        "$avg": {
                            "$divide": [
                                {"$subtract": [datetime.utcnow(), "$cached_at"]},
                                3600000  # Convert milliseconds to hours
                            ]
                        }
                    }
                }}
            ]
            
            avg_result = list(self.cache_collection.aggregate(pipeline))
            avg_age_hours = avg_result[0]["avg_age_hours"] if avg_result else 0
            
            return {
                "total_cache_entries": total_count,
                "unique_locations": unique_locations,
                "oldest_cache": oldest.get("cached_at") if oldest else None,
                "newest_cache": newest.get("cached_at") if newest else None,
                "average_age_hours": round(avg_age_hours, 2)
            }
            
        except Exception as e:
            logger.error(f"Error getting cache stats: {e}")
            return {
                "total_cache_entries": 0,
                "unique_locations": 0,
                "oldest_cache": None,
                "newest_cache": None,
                "average_age_hours": 0,
                "error": str(e)
            }


# Singleton instance
cache_repository = CacheRepository()