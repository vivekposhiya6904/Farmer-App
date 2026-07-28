# app/services/weather_summary_engine.py
import logging
from datetime import datetime
from typing import Dict, Any, List
from app.repositories.weather_repository import weather_repository

logger = logging.getLogger(__name__)

class WeatherSummaryEngine:
    """Generates and stores intelligent daily farming weather summaries."""
    
    @staticmethod
    def generate_daily_summary(location: str, forecast_day: Dict[str, Any]) -> str:
        """
        Generates a personalized daily summary based on weather forecast conditions.
        """
        condition = forecast_day.get("condition", "Unknown").lower()
        max_temp = forecast_day.get("max_temp_c", 0.0)
        min_temp = forecast_day.get("min_temp_c", 0.0)
        chance_of_rain = forecast_day.get("chance_of_rain", 0)
        humidity = forecast_day.get("humidity", 0)
        wind_kph = forecast_day.get("wind_kph", 0.0)
        
        # 1. Salutation
        parts = ["Good Morning."]
        
        # 2. General Weather condition
        parts.append(f"Today's weather is {condition}.")
        
        # 3. Rain forecast details
        periods = forecast_day.get("periods", {})
        rain_time_found = False
        
        # Check periods for rain
        for period_name in ["morning", "afternoon", "evening", "night"]:
            p = periods.get(period_name, {})
            p_rain = p.get("rain", 0)
            p_cond = str(p.get("condition", "")).lower()
            if p_rain >= 50 or "rain" in p_cond or "shower" in p_cond:
                time_str = "morning"
                if period_name == "afternoon":
                    time_str = "afternoon"
                elif period_name == "evening":
                    time_str = "after 5 PM"
                elif period_name == "night":
                    time_str = "tonight"
                    
                parts.append(f"Heavy rain is expected {time_str}.")
                rain_time_found = True
                break
                
        if not rain_time_found:
            if chance_of_rain >= 70:
                parts.append(f"Significant rainfall ({chance_of_rain}% chance) is expected today.")
            elif chance_of_rain >= 40:
                parts.append("Light rain showers are possible during the day.")
            else:
                parts.append("No significant rain is expected today.")
                
        # 4. Actionable farming recommendations
        # Strong wind
        if wind_kph >= 25.0:
            parts.append("Avoid pesticide spraying today due to high wind speed.")
        elif chance_of_rain >= 60:
            parts.append("Avoid liquid chemical spraying to prevent product runoff.")
            
        # Irrigation recommendations
        if chance_of_rain >= 75:
            parts.append("Halt irrigation activities and let natural rainfall water fields.")
        elif chance_of_rain < 30:
            # Check optimal periods for irrigation (usually morning/evening is cooler with lower evaporation)
            morning_p = periods.get("morning", {})
            morning_temp = morning_p.get("temperature", min_temp)
            if morning_temp < 32.0 and morning_p.get("wind", 0.0) < 15.0:
                parts.append("Morning is suitable for irrigation.")
            else:
                parts.append("Evening is recommended for irrigation to avoid evaporation.")
                
        # Fungal warning
        if humidity >= 80:
            parts.append("Monitor crops for potential fungal infections due to high humidity.")
            
        # Cold/frost warning
        if min_temp <= 4.0:
            parts.append("Frost danger detected. Provide light evening irrigation to raise soil temperature.")
            
        summary_text = " ".join(parts)
        return summary_text

    @classmethod
    def get_or_create_daily_summary(cls, location: str, forecast_day: Dict[str, Any]) -> str:
        """
        Retrieves summary from DB, or generates and stores it if missing.
        """
        location_normalized = location.strip().title()
        forecast_date = forecast_day.get("forecast_date")
        if not forecast_date:
            forecast_date = datetime.utcnow().strftime("%Y-%m-%d")
            
        # Check database
        existing = weather_repository.get_daily_summary(location_normalized, forecast_date)
        if existing:
            return existing["summary_text"]
            
        # Generate summary
        summary_text = cls.generate_daily_summary(location_normalized, forecast_day)
        
        # Save to database
        summary_doc = {
            "location": location_normalized,
            "forecast_date": forecast_date,
            "summary_text": summary_text,
            "created_at": datetime.utcnow()
        }
        weather_repository.save_daily_summary(summary_doc)
        
        return summary_text
