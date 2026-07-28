# app/services/weather_personalization_service.py
import logging
import uuid
from datetime import datetime, timedelta, time
from typing import Dict, Any, List, Optional
from app.repositories.weather_repository import weather_repository
from app.services.weather_service import weather_service
from app.services.weather_intelligence_service import WeatherRiskService, SmartWeatherAlertEngine
from app.services.weather_summary_engine import WeatherSummaryEngine

logger = logging.getLogger(__name__)

class WeatherPersonalizationService:
    """Manages personalized alerts, summaries, and notification queues for users."""
    
    @staticmethod
    def calculate_scheduled_time(pref_time_str: str) -> datetime:
        """Calculate scheduled time based on preference string HH:MM"""
        if not pref_time_str:
            return datetime.utcnow()
        try:
            parts = pref_time_str.split(":")
            hour = int(parts[0])
            minute = int(parts[1])
            now = datetime.utcnow()
            scheduled = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if scheduled < now:
                scheduled += timedelta(days=1)
            return scheduled
        except Exception as e:
            logger.warning(f"Error parsing preferred time {pref_time_str}: {e}")
            return datetime.utcnow()

    async def process_user_weather_pipeline(self, user_id: str) -> Dict[str, Any]:
        """
        Runs the personalized pipeline for a single user:
        1. Fetch preferences and saved locations.
        2. Generate personalized alerts for their saved locations.
        3. Generate daily weather summaries.
        4. Queue notifications for alerts & summaries.
        """
        logger.info(f"👤 Personalization: Running weather pipeline for user {user_id}")
        
        prefs = weather_repository.get_preferences(user_id)
        if not prefs:
            logger.info(f"Personalization: No preferences configured for user {user_id}. Skipping.")
            return {"status": "skipped", "reason": "No preferences"}
            
        saved_locations = weather_repository.get_saved_locations(user_id)
        if not saved_locations:
            logger.info(f"Personalization: No saved locations for user {user_id}. Skipping.")
            return {"status": "skipped", "reason": "No saved locations"}
            
        # Get notification preferences
        notifications_enabled = prefs.get("notification_enabled", True)
        preferred_time_str = prefs.get("preferred_notification_time", "08:00")
        
        alerts_queued = 0
        summaries_queued = 0
        
        # Iterate over saved locations
        for loc in saved_locations:
            location_name = loc.get("location_name")
            nickname = loc.get("nickname", location_name)
            is_default = loc.get("is_default", False)
            
            # Fetch forecast for this location
            forecast_res = await weather_service.get_forecast_with_cache(location_name, 7)
            if forecast_res.get("source") == "error":
                logger.error(f"Personalization: Failed to get forecast for {location_name}")
                continue
                
            forecast_list = forecast_res.get("forecast", [])
            if not forecast_list:
                continue
                
            # 1. Evaluate Alerts for this saved location
            standard_alerts = SmartWeatherAlertEngine.generate_alerts(location_name, forecast_list)
            
            # Create personalized alerts and queue them immediately
            for alert in standard_alerts:
                forecast_date = alert.get("forecast_date")
                # Only check today's or tomorrow's alerts to avoid flooding
                today_str = datetime.utcnow().strftime("%Y-%m-%d")
                if forecast_date != today_str:
                    continue
                    
                alert_type = alert.get("alert_type")
                severity = alert.get("severity", "info")
                action = alert.get("recommended_action")
                
                # Customize body text based on examples
                body = alert.get("description")
                if "heavy rain" in alert_type.lower():
                    body = f"Heavy Rain expected in your village [{nickname}]."
                elif "high uv" in alert_type.lower():
                    body = f"High UV today in [{nickname}]."
                elif "strong wind" in alert_type.lower():
                    body = f"Strong wind after 3 PM in [{nickname}]."
                elif "high humidity" in alert_type.lower():
                    body = f"High humidity tonight in [{nickname}]."
                    
                title = f"⚠️ Alert: {alert_type} in {nickname}"
                
                # Check if this alert was already queued today to prevent duplicates
                existing_queue = weather_repository.queue_collection.find_one({
                    "user_id": user_id,
                    "title": title,
                    "created_time": {"$gte": datetime.utcnow().replace(hour=0, minute=0, second=0)}
                })
                
                if not existing_queue and notifications_enabled:
                    # Save to Queue
                    queue_id = str(uuid.uuid4())
                    queue_doc = {
                        "notification_id": queue_id,
                        "user_id": user_id,
                        "title": title,
                        "body": body,
                        "priority": "high" if severity == "critical" else "normal",
                        "type": "personalized_alert",
                        "status": "pending",
                        "scheduled_time": datetime.utcnow(),
                        "sent_time": None,
                        "retries": 0,
                        "location": location_name,
                        "nickname": nickname,
                        "severity": severity,
                        "recommended_action": action,
                        "expiry": alert.get("expiry_time"),
                        "timestamp": datetime.utcnow()
                    }
                    weather_repository.queue_notification(queue_doc)
                    
                    # Also write to History
                    history_doc = {
                        "notification_id": queue_id,
                        "user_id": user_id,
                        "title": title,
                        "body": body,
                        "priority": queue_doc["priority"],
                        "type": "personalized_alert",
                        "status": "unread",
                        "created_time": datetime.utcnow(),
                        "location": location_name,
                        "nickname": nickname,
                        "severity": severity,
                        "recommended_action": action,
                        "expiry": alert.get("expiry_time")
                    }
                    weather_repository.save_notification_history(history_doc)
                    alerts_queued += 1
            
            # 2. Daily summary generation (only for default saved location)
            if is_default:
                today_forecast = forecast_list[0]
                summary_text = WeatherSummaryEngine.get_or_create_daily_summary(location_name, today_forecast)
                
                # Queue the daily summary for preferred notification time
                title = f"Daily Weather Summary for {nickname}"
                
                existing_summary_queue = weather_repository.queue_collection.find_one({
                    "user_id": user_id,
                    "title": title,
                    "created_time": {"$gte": datetime.utcnow().replace(hour=0, minute=0, second=0)}
                })
                
                if not existing_summary_queue and notifications_enabled:
                    queue_id = str(uuid.uuid4())
                    scheduled_time = self.calculate_scheduled_time(preferred_time_str)
                    
                    queue_doc = {
                        "notification_id": queue_id,
                        "user_id": user_id,
                        "title": title,
                        "body": summary_text,
                        "priority": "normal",
                        "type": "daily_summary",
                        "status": "pending",
                        "scheduled_time": scheduled_time,
                        "sent_time": None,
                        "retries": 0,
                        "location": location_name,
                        "nickname": nickname,
                        "timestamp": datetime.utcnow()
                    }
                    weather_repository.queue_notification(queue_doc)
                    
                    history_doc = {
                        "notification_id": queue_id,
                        "user_id": user_id,
                        "title": title,
                        "body": summary_text,
                        "priority": "normal",
                        "type": "daily_summary",
                        "status": "unread",
                        "created_time": datetime.utcnow(),
                        "location": location_name,
                        "nickname": nickname
                    }
                    weather_repository.save_notification_history(history_doc)
                    summaries_queued += 1
                    
        return {
            "status": "success",
            "alerts_queued": alerts_queued,
            "summaries_queued": summaries_queued
        }

    async def run_personalization_pipeline(self) -> Dict[str, Any]:
        """
        Runs weather intelligence calculations and personalization pipelines
        for all users who have registered preferences.
        """
        logger.info("⚙️ Personalization: Running full personalization pipeline for all users")
        
        # Get all unique users from preferences
        self._ensure_connection()
        cursor = weather_repository.preferences_collection.find({}, {"user_id": 1})
        user_ids = [doc["user_id"] for doc in cursor]
        
        processed_count = 0
        details = {}
        
        for user_id in user_ids:
            try:
                res = await self.process_user_weather_pipeline(user_id)
                details[user_id] = res
                if res.get("status") == "success":
                    processed_count += 1
            except Exception as e:
                logger.error(f"Personalization: Error running weather pipeline for user {user_id}: {e}", exc_info=True)
                
        # Cleanup Expired Queue items (older than 7 days)
        try:
            cutoff = datetime.utcnow() - timedelta(days=7)
            res_delete = weather_repository.queue_collection.delete_many({
                "created_time": {"$lt": cutoff},
                "status": {"$in": ["sent", "failed"]}
            })
            logger.info(f"Personalization: Cleaned up {res_delete.deleted_count} expired queued notifications")
        except Exception as cleanup_err:
            logger.error(f"Personalization: Error during expired queue cleanup: {cleanup_err}")
            
        return {
            "total_users_checked": len(user_ids),
            "users_processed_successfully": processed_count,
            "details": details
        }
        
    def _ensure_connection(self):
        """Helper to ensure DB is connected before query"""
        weather_repository._ensure_connection()

# Singleton instance
weather_personalization_service = WeatherPersonalizationService()
