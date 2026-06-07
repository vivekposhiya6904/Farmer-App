# app/models/weather.py
from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class WeatherForecast(BaseModel):
    """MongoDB model for weather forecast"""
    location: str
    forecast_date: str  # Format: YYYY-MM-DD
    max_temp_c: float
    min_temp_c: float
    avg_temp_c: float
    chance_of_rain: int
    humidity: int
    wind_kph: float
    condition: str
    icon: str
    updated_at: datetime
    
    class Config:
        json_schema_extra = {
            "example": {
                "location": "Rajkot",
                "forecast_date": "2026-06-07",
                "max_temp_c": 38.0,
                "min_temp_c": 28.0,
                "avg_temp_c": 33.0,
                "chance_of_rain": 85,
                "humidity": 72,
                "wind_kph": 25.0,
                "condition": "Light rain",
                "icon": "//cdn.weatherapi.com/weather/64x64/day/176.png",
                "updated_at": "2026-06-07T06:00:00"
            }
        }


class WeatherNotification(BaseModel):
    """MongoDB model for weather notifications"""
    location: str
    forecast_date: str
    notification_type: str  # RAIN_ALERT, HEAT_WAVE, STORM_ALERT
    message: str
    chance_of_rain: Optional[int] = None
    sent: bool = False
    created_at: datetime
    
    class Config:
        json_schema_extra = {
            "example": {
                "location": "Rajkot",
                "forecast_date": "2026-06-07",
                "notification_type": "RAIN_ALERT",
                "message": "⚠️ Heavy rain expected tomorrow in Rajkot. Prepare crops and farming equipment.",
                "chance_of_rain": 85,
                "sent": False,
                "created_at": "2026-06-06T12:00:00"
            }
        }