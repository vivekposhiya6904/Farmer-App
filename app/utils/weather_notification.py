# app/utils/weather_notification.py
import logging
from typing import Dict, Any, List
from app.repositories.weather_repository import weather_repository
from app.config.settings import settings

logger = logging.getLogger(__name__)


class WeatherNotifier:
    """Utility class for preparing weather notifications"""
    
    @staticmethod
    def check_and_create_rain_alert(forecast_data: Dict[str, Any]) -> bool:
        """
        Check rain chance and create notification if threshold is met
        
        Args:
            forecast_data: Forecast data for a specific day
            
        Returns:
            True if notification was created
        """
        try:
            location = forecast_data.get("location")
            chance_of_rain = forecast_data.get("chance_of_rain", 0)
            forecast_date = forecast_data.get("forecast_date")
            
            # Check if rain chance exceeds threshold
            if chance_of_rain >= settings.RAIN_ALERT_THRESHOLD:
                # Create alert message
                message = (
                    f"⚠️ Heavy rain expected in {location} on {forecast_date}. "
                    f"Chance of rain: {chance_of_rain}%. "
                    f"Please prepare your crops and secure farming equipment."
                )
                
                notification_data = {
                    "location": location,
                    "forecast_date": forecast_date,
                    "notification_type": "RAIN_ALERT",
                    "message": message,
                    "chance_of_rain": chance_of_rain,
                    "sent": False
                }
                
                # Save notification to database
                created = weather_repository.create_notification(notification_data)
                
                if created:
                    logger.info(f"Rain alert created for {location} on {forecast_date} ({chance_of_rain}%)")
                    return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error creating rain alert: {e}")
            return False
    
    @staticmethod
    def process_all_forecasts_for_alerts(forecasts: List[Dict[str, Any]]) -> int:
        """
        Process all forecasts and create alerts where needed
        
        Args:
            forecasts: List of forecast records
            
        Returns:
            Number of alerts created
        """
        try:
            alert_count = 0
            
            for forecast in forecasts:
                if WeatherNotifier.check_and_create_rain_alert(forecast):
                    alert_count += 1
            
            if alert_count > 0:
                logger.info(f"Created {alert_count} rain alerts from {len(forecasts)} forecasts")
            
            return alert_count
            
        except Exception as e:
            logger.error(f"Error processing alerts: {e}")
            return 0
    
    @staticmethod
    def get_pending_alerts() -> List[Dict[str, Any]]:
        """
        Get all pending alerts that haven't been sent
        
        Returns:
            List of pending alerts
        """
        try:
            return weather_repository.get_unsent_notifications()
        except Exception as e:
            logger.error(f"Error getting pending alerts: {e}")
            return []
    
    @staticmethod
    def get_alerts_for_location(location: str) -> List[Dict[str, Any]]:
        """
        Get alerts for a specific location
        
        Args:
            location: Location name
            
        Returns:
            List of alerts for the location
        """
        try:
            alerts = weather_repository.get_unsent_notifications()
            return [alert for alert in alerts if alert.get("location") == location]
        except Exception as e:
            logger.error(f"Error getting alerts for {location}: {e}")
            return []