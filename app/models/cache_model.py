# app/models/cache_model.py
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class WeatherCache(BaseModel):
    """Model for temporary weather cache (auto-deleted after 24 hours)"""
    location: str
    forecast_date: str
    max_temp_c: float
    min_temp_c: float
    avg_temp_c: float
    chance_of_rain: int
    humidity: int
    wind_kph: float
    condition: str
    icon: str
    cached_at: datetime = Field(default_factory=datetime.utcnow)
    source: str = "weather_api"  # weather_api or scheduler
    
    class Config:
        json_schema_extra = {
            "example": {
                "location": "Gondal",
                "forecast_date": "2026-06-07",
                "max_temp_c": 38.0,
                "min_temp_c": 28.0,
                "avg_temp_c": 33.0,
                "chance_of_rain": 25,
                "humidity": 65,
                "wind_kph": 15.0,
                "condition": "Sunny",
                "icon": "//cdn.weatherapi.com/weather/64x64/day/113.png",
                "cached_at": "2026-06-07T10:00:00",
                "source": "weather_api"
            }
        }


class CacheStats(BaseModel):
    """Cache statistics model"""
    total_cache_entries: int
    unique_locations: int
    oldest_cache: Optional[datetime]
    newest_cache: Optional[datetime]
    average_age_hours: float