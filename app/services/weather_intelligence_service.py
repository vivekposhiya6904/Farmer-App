# app/services/weather_intelligence_service.py
import logging
import uuid
from datetime import datetime, timedelta, time
from typing import Dict, Any, List, Optional
from app.repositories.weather_repository import weather_repository

logger = logging.getLogger(__name__)


class WeatherRiskService:
    """Calculates farming risk score based on various weather factors."""
    
    @staticmethod
    def calculate_risk_score(forecast: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculates a farming risk score from 0 to 100.
        Factors: Temperature, Rain Probability, Wind Speed, Humidity, UV Index, Storm
        Returns:
            {
                "risk_score": int,
                "risk_level": str,
                "reasons": List[str]
            }
        """
        score = 0
        reasons = []
        
        # 1. Temperature
        max_temp = forecast.get("max_temp_c", 0.0)
        min_temp = forecast.get("min_temp_c", 0.0)
        
        if max_temp >= 40.0:
            score += 30
            reasons.append(f"Extreme Heatwave risk (temperature reaching {max_temp}°C)")
        elif max_temp >= 35.0:
            score += 15
            reasons.append(f"High temperature ({max_temp}°C) may cause crops to wilt")
            
        if min_temp <= 2.0:
            score += 30
            reasons.append(f"Frost danger (temperature dropping to {min_temp}°C)")
        elif min_temp <= 12.0:
            score += 15
            reasons.append(f"Cold wave warning (temperature dropping to {min_temp}°C)")
            
        # 2. Rain Probability
        chance_of_rain = forecast.get("chance_of_rain", 0)
        if chance_of_rain >= 80:
            score += 25
            reasons.append(f"Very high probability of heavy rain ({chance_of_rain}%)")
        elif chance_of_rain >= 50:
            score += 15
            reasons.append(f"High chance of rain ({chance_of_rain}%)")
            
        # 3. Wind Speed
        wind_kph = forecast.get("wind_kph", 0.0)
        if wind_kph >= 30.0:
            score += 25
            reasons.append(f"Strong winds ({wind_kph} kph) may damage tall crops/structures")
        elif wind_kph >= 15.0:
            score += 10
            reasons.append(f"Moderate winds ({wind_kph} kph)")
            
        # 4. Humidity
        humidity = forecast.get("humidity", 0)
        if humidity >= 85:
            score += 15
            reasons.append(f"Extremely high humidity ({humidity}%) increases fungal disease risk")
        elif humidity <= 30:
            score += 15
            reasons.append(f"Low humidity ({humidity}%) increases moisture loss and crop wilting")
            
        # 5. UV Index
        uv_index = forecast.get("uv_index", forecast.get("uv", 0.0))
        if uv_index >= 8.0:
            score += 15
            reasons.append(f"Very high solar UV Index ({uv_index}) - restrict midday field activities")
        elif uv_index >= 6.0:
            score += 8
            reasons.append(f"High UV index ({uv_index})")
            
        # 6. Storm
        condition = str(forecast.get("condition", "")).lower()
        if "thunder" in condition or "storm" in condition or "hail" in condition or "sleet" in condition:
            score += 30
            reasons.append(f"Severe storm conditions predicted: {condition}")
            
        # Clamp score to 100
        score = min(score, 100)
        
        # Determine risk level
        if score <= 20:
            level = "Very Low"
        elif score <= 40:
            level = "Low"
        elif score <= 60:
            level = "Medium"
        elif score <= 80:
            level = "High"
        else:
            level = "Critical"
            
        return {
            "risk_score": score,
            "risk_level": level,
            "reasons": reasons
        }


class SmartWeatherAlertEngine:
    """Analyzes forecast data to generate and store smart weather alerts."""
    
    @staticmethod
    def generate_alerts(location: str, forecast_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Generates alerts for: Heavy Rain, Thunderstorm, Strong Wind, Heat Wave, Cold Wave,
        Frost, Dense Fog, High UV, High Humidity, Low Humidity, Hailstorm.
        """
        logger.info(f"🚨 Alert Engine: Checking alerts for {location}")
        alerts = []
        
        for day in forecast_data:
            forecast_date_str = day.get("forecast_date")
            if not forecast_date_str:
                continue
                
            try:
                date_parsed = datetime.strptime(forecast_date_str, "%Y-%m-%d")
                expires_at = datetime.combine(date_parsed.date(), time(23, 59, 59))
            except Exception:
                expires_at = datetime.utcnow() + timedelta(days=1)
                
            # Extract weather properties
            max_temp = day.get("max_temp_c", 0.0)
            min_temp = day.get("min_temp_c", 0.0)
            avg_temp = day.get("avg_temp_c", 0.0)
            chance_of_rain = day.get("chance_of_rain", 0)
            humidity = day.get("humidity", 0)
            wind_kph = day.get("wind_kph", 0.0)
            condition = day.get("condition", "Unknown")
            condition_lower = condition.lower()
            uv_index = day.get("uv_index", day.get("uv", 0.0))
            
            # Helper to build alert dict
            def build_alert(alert_type: str, severity: str, title: str, description: str, action: str) -> Dict[str, Any]:
                alert_id = str(uuid.uuid4())
                return {
                    "alert_id": alert_id,
                    "alert_type": alert_type,
                    "severity": severity,
                    "title": title,
                    "description": description,
                    "recommended_action": action,
                    "district": location.strip().title(),  # Default district to location
                    "location": location.strip().title(),
                    "generated_time": datetime.utcnow(),
                    "expiry_time": expires_at,
                    "status": "active",
                    
                    # Backward compatibility fields for weather_notifications collection
                    "forecast_date": forecast_date_str,
                    "is_active": True,
                    "notification_type": alert_type,
                    "message": description,
                    "recommendation": action,
                    "chance_of_rain": chance_of_rain,
                    "created_at": datetime.utcnow(),
                    "sent": False
                }

            # 1. Heavy Rain
            if chance_of_rain >= 80 or "heavy rain" in condition_lower:
                alerts.append(build_alert(
                    "Heavy Rain", "critical", "Heavy Rain Alert",
                    f"Heavy rain is expected with a {chance_of_rain}% probability.",
                    "Prepare proper field drainage channels. Halt irrigation, fertilizer, and pesticide applications."
                ))
            elif chance_of_rain >= 40:
                alerts.append(build_alert(
                    "Moderate Rain", "warning", "Moderate Rain Warning",
                    f"Moderate rain is expected with a {chance_of_rain}% chance.",
                    "Postpone any scheduled irrigation or liquid pesticide spraying."
                ))
                
            # 2. Thunderstorm
            if "thunder" in condition_lower or "storm" in condition_lower:
                alerts.append(build_alert(
                    "Thunderstorm", "critical", "Thunderstorm Warning",
                    f"Thunderstorms are forecasted with status: '{condition}'.",
                    "Ensure all livestock are sheltered indoors. Avoid open fields and metallic equipment."
                ))
                
            # 3. Strong Wind
            if wind_kph >= 30.0:
                alerts.append(build_alert(
                    "Strong Wind", "warning", "Strong Wind Alert",
                    f"Strong winds up to {wind_kph} kph are expected.",
                    "Provide support to tall plants/crops. Avoid spraying fertilizers or pesticides."
                ))
                
            # 4. Heat Wave
            if max_temp >= 40.0:
                alerts.append(build_alert(
                    "Heat Wave", "critical", "Extreme Heat Wave Warning",
                    f"Extreme temperatures reaching {max_temp}°C are forecasted.",
                    "Provide light, frequent irrigation during early morning or late evening. Protect livestock from heat stress."
                ))
                
            # 5. Cold Wave
            if min_temp <= 12.0 and min_temp > 2.0:
                alerts.append(build_alert(
                    "Cold Wave", "warning", "Cold Wave Warning",
                    f"Temperatures expected to drop to {min_temp}°C.",
                    "Provide light evening irrigation to maintain soil temperature. Cover sensitive nurseries."
                ))
                
            # 6. Frost
            if min_temp <= 2.0:
                alerts.append(build_alert(
                    "Frost", "critical", "Critical Frost Warning",
                    f"Near freezing temperatures reaching {min_temp}°C are expected, which causes frost damage.",
                    "Apply evening irrigation to create a warming microclimate. Cover delicate crops with mulch or shelter."
                ))
                
            # 7. Dense Fog
            if "fog" in condition_lower or "dense fog" in condition_lower or "mist" in condition_lower:
                alerts.append(build_alert(
                    "Dense Fog", "info", "Fog & Mist Alert",
                    "Dense fog or mist is expected, lowering visibility.",
                    "Exercise caution during transportation of farm produce. Watch for blight disease in vegetable crops."
                ))
                
            # 8. High UV
            if uv_index >= 6.0:
                alerts.append(build_alert(
                    "High UV", "warning", "High UV Index Warning",
                    f"High solar UV index of {uv_index} is forecasted.",
                    "Minimize field operations during peak sunlight hours (11:00 AM - 3:00 PM). Ensure cattle have shaded areas."
                ))
                
            # 9. High Humidity
            if humidity >= 85:
                alerts.append(build_alert(
                    "High Humidity", "info", "High Humidity Alert",
                    f"Relative humidity levels are high at {humidity}%.",
                    "Monitor crops for signs of fungal or bacterial diseases due to high moisture."
                ))
                
            # 10. Low Humidity
            if humidity <= 30:
                alerts.append(build_alert(
                    "Low Humidity", "info", "Low Humidity Alert",
                    f"Relative humidity levels are low at {humidity}%.",
                    "Monitor crops for wilting and check soil moisture. Irrigate if necessary."
                ))
                
            # 11. Hailstorm
            if "hail" in condition_lower or "ice" in condition_lower or "sleet" in condition_lower:
                alerts.append(build_alert(
                    "Hailstorm", "critical", "Hailstorm Alert",
                    f"Hail is predicted with status '{condition}' on {forecast_date_str}.",
                    "Cover sensitive greenhouse structures. Move vehicles and livestock under solid roofing immediately."
                ))
                
        # Save generated alerts to weather_notifications
        saved_count = 0
        for alert in alerts:
            try:
                success = weather_repository.save_alert(alert)
                if success:
                    saved_count += 1
            except Exception as e:
                logger.error(f"Error saving alert for {location}: {e}")
                
        logger.info(f"Saved {saved_count} alerts for {location}")
        return alerts


class FarmerAdvisoryEngine:
    """Builds farming advisories converting weather factors to recommendations."""
    
    @staticmethod
    def generate_advisories(location: str, forecast_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        logger.info(f"🌾 Advisory Engine: Processing general farmer advisories for {location}")
        advisories = []
        
        for day in forecast_data:
            forecast_date_str = day.get("forecast_date")
            if not forecast_date_str:
                continue
                
            try:
                date_parsed = datetime.strptime(forecast_date_str, "%Y-%m-%d")
                expires_at = datetime.combine(date_parsed.date(), time(23, 59, 59))
            except Exception:
                expires_at = datetime.utcnow() + timedelta(days=1)
                
            chance_of_rain = day.get("chance_of_rain", 0)
            wind_kph = day.get("wind_kph", 0.0)
            humidity = day.get("humidity", 0)
            min_temp = day.get("min_temp_c", 0.0)
            uv_index = day.get("uv_index", day.get("uv", 0.0))
            
            # Helper to build advisory
            def build_advisory(cond_name: str, title: str, desc: str, action: str, severity: str) -> Dict[str, Any]:
                advisory_id = str(uuid.uuid4())
                return {
                    "advisory_id": advisory_id,
                    "location": location.strip().title(),
                    "weather_condition": cond_name,
                    "title": title,
                    "description": desc,
                    "recommended_action": action,
                    "severity": severity,
                    "timestamp": datetime.utcnow(),
                    "expiry": expires_at,
                    "forecast_date": forecast_date_str
                }
                
            # Heavy Rain
            if chance_of_rain >= 80:
                advisories.append(build_advisory(
                    "Heavy Rain", "Delay Irrigation",
                    f"Heavy rain ({chance_of_rain}%) is forecasted, which saturates soil natural fields.",
                    "Halt all planned irrigation and soil water management.",
                    "critical"
                ))
            elif chance_of_rain >= 40:
                advisories.append(build_advisory(
                    "Moderate Rain", "Postpone Liquid Application",
                    f"Moderate rain ({chance_of_rain}%) predicted.",
                    "Postpone immediate spraying of liquid pesticides/fertilizers.",
                    "warning"
                ))
                
            # Strong Wind
            if wind_kph >= 25.0:
                advisories.append(build_advisory(
                    "Strong Wind", "Avoid Pesticide Spraying",
                    f"Winds up to {wind_kph} kph are predicted.",
                    "Do NOT spray pesticides or liquid chemicals to avoid spray drift and chemical waste.",
                    "warning"
                ))
                
            # High UV
            if uv_index >= 6.0:
                advisories.append(build_advisory(
                    "High UV", "Irrigate in Early Morning",
                    f"UV index is high ({uv_index}), causing severe water evaporation.",
                    "Irrigate fields in early morning or late evening. Restrict midday operations to minimize heat stress.",
                    "warning"
                ))
                
            # High Humidity
            if humidity >= 80:
                advisories.append(build_advisory(
                    "High Humidity", "Monitor Fungal Diseases",
                    f"Moisture levels are extremely high ({humidity}%).",
                    "Regularly inspect crop foliage for symptoms of blight, mildew or leaf spots.",
                    "info"
                ))
                
            # Low Temperature
            if min_temp <= 12.0:
                advisories.append(build_advisory(
                    "Low Temperature", "Protect Young Crops",
                    f"Temperatures dropping to {min_temp}°C can stress tender seedlings.",
                    "Cover sensitive beds or apply a light late-afternoon watering to insulate soil roots.",
                    "warning"
                ))
                
        # Save advisories to database
        saved_count = 0
        for adv in advisories:
            try:
                success = weather_repository.save_advisory(adv)
                if success:
                    saved_count += 1
            except Exception as e:
                logger.error(f"Error saving general advisory: {e}")
                
        logger.info(f"Saved {saved_count} general advisories for {location}")
        return advisories


class NotificationPreparer:
    """Prepares and stores notification payloads based on generated weather alerts."""
    
    @staticmethod
    def prepare_notifications(location: str, alerts: List[Dict[str, Any]]) -> int:
        logger.info(f"🔔 Notification Preparer: Generating payloads for {location}")
        notifications = []
        
        for alert in alerts:
            severity = alert.get("severity", "info")
            priority = "high" if severity == "critical" else "normal"
            
            payload = {
                "title": f"⚠️ {alert.get('title')}",
                "body": f"{alert.get('description')} Rec: {alert.get('recommended_action')}",
                "priority": priority,
                "type": "weather_alert",
                "target": location.strip().title(),
                "created_time": datetime.utcnow(),
                "status": "pending",
                "alert_id": alert.get("alert_id")
            }
            notifications.append(payload)
            
        saved_count = 0
        for notif in notifications:
            try:
                success = weather_repository.save_prepared_notification(notif)
                if success:
                    saved_count += 1
            except Exception as e:
                logger.error(f"Error saving prepared notification payload: {e}")
                
        logger.info(f"Prepared and saved {saved_count} notification payloads for {location}")
        return saved_count


class WeatherAnalyticsService:
    """Aggregates forecasts to generate statistics and saves to weather_analytics."""
    
    @staticmethod
    def calculate_and_save_analytics(location: str, forecast_data: List[Dict[str, Any]]) -> bool:
        logger.info(f"📊 Analytics Service: Processing statistics for {location}")
        if not forecast_data:
            return False
            
        rain_days = 0
        sunny_days = 0
        heat_wave_days = 0
        humidity_sum = 0
        wind_sum = 0
        
        for day in forecast_data:
            chance_of_rain = day.get("chance_of_rain", 0)
            max_temp = day.get("max_temp_c", 0.0)
            humidity = day.get("humidity", 0)
            wind_kph = day.get("wind_kph", 0.0)
            condition = str(day.get("condition", "")).lower()
            
            if chance_of_rain >= 50 or "rain" in condition or "shower" in condition:
                rain_days += 1
            if "sunny" in condition or "clear" in condition or (chance_of_rain < 20 and "cloud" not in condition):
                sunny_days += 1
            if max_temp >= 40.0:
                heat_wave_days += 1
                
            humidity_sum += humidity
            wind_sum += wind_kph
            
        total_days = len(forecast_data)
        avg_humidity = round(humidity_sum / total_days, 1) if total_days > 0 else 0.0
        avg_wind = round(wind_sum / total_days, 1) if total_days > 0 else 0.0
        
        # Get alert counts from repository
        alerts = weather_repository.get_notifications_by_location(location)
        active_alerts_count = len([a for a in alerts if a.get("is_active")])
        
        # Build trend lists
        humidity_trends = [day.get("humidity", 0) for day in forecast_data]
        wind_trends = [day.get("wind_kph", 0.0) for day in forecast_data]
        
        # Formulate daily/monthly summary templates
        daily_summary = f"Expect average temperatures of {forecast_data[0].get('avg_temp_c', 0.0)}°C today. " \
                        f"Rain probability is {forecast_data[0].get('chance_of_rain', 0)}% with wind speeds up to {forecast_data[0].get('wind_kph', 0.0)} kph."
        
        monthly_summary = f"7-day outlook aggregates: {rain_days} rain days, {sunny_days} sunny days. " \
                          f"Average humidity sits at {avg_humidity}% and wind averages {avg_wind} kph. " \
                          f"There are currently {active_alerts_count} active weather alerts."
                          
        analytics_data = {
            "location": location.strip().title(),
            "rain_days": rain_days,
            "sunny_days": sunny_days,
            "alert_count": active_alerts_count,
            "heat_wave_count": heat_wave_days,
            "humidity_trends": humidity_trends,
            "wind_trends": wind_trends,
            "average_humidity": avg_humidity,
            "average_wind_speed": avg_wind,
            "daily_summary": daily_summary,
            "monthly_summary": monthly_summary,
            "updated_at": datetime.utcnow()
        }
        
        return weather_repository.save_analytics(analytics_data)
