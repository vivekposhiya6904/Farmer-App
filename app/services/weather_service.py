# app/services/weather_service.py
import httpx
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from app.config.settings import settings
from app.repositories.weather_repository import weather_repository
from app.repositories.cache_repository import cache_repository

logger = logging.getLogger(__name__)


class WeatherService:
    """Service for fetching and managing weather data"""
    
    def __init__(self):
        self.api_key = settings.WEATHER_API_KEY
        self.base_url = settings.WEATHER_BASE_URL
        self.has_api_key = bool(self.api_key and self.api_key != "")
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.client.aclose()
    
    def _get_mock_current_weather(self, location: str) -> Dict[str, Any]:
        """Return mock weather data when API key is not available"""
        return {
            "location": location,
            "temperature": 30.5,
            "humidity": 65,
            "wind_kph": 15.0,
            "condition": "Partly cloudy",
            "icon": "//cdn.weatherapi.com/weather/64x64/day/116.png",
            "feels_like": 32.0,
            "uv_index": 7.0,
            "is_mock": True
        }
    
    def _get_mock_forecast(self, location: str, days: int = 7) -> List[Dict[str, Any]]:
        """Return mock forecast data when API key is not available"""
        forecast = []
        today = datetime.utcnow()
        
        for i in range(days):
            forecast_date = today.date().isoformat()
            forecast.append({
                "location": location,
                "forecast_date": forecast_date,
                "max_temp_c": 35.0 - i,
                "min_temp_c": 25.0 - i,
                "avg_temp_c": 30.0 - i,
                "chance_of_rain": 20 + (i * 10),
                "humidity": 60 + i,
                "wind_kph": 15.0 + i,
                "condition": "Sunny" if i % 2 == 0 else "Partly cloudy",
                "icon": "//cdn.weatherapi.com/weather/64x64/day/113.png",
                "is_mock": True
            })
            today = today.replace(day=today.day + 1)
        
        return forecast
    
    async def get_current_weather(self, location: str) -> Optional[Dict[str, Any]]:
        """Fetch current weather from WeatherAPI or return mock data"""
        if not self.has_api_key:
            logger.warning(f"Weather API key not configured. Returning mock data for {location}")
            return self._get_mock_current_weather(location)
        
        try:
            url = f"{self.base_url}/current.json"
            params = {
                "key": self.api_key,
                "q": location
            }
            
            logger.info(f"Fetching current weather for {location}")
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            
            current = data.get("current", {})
            location_data = data.get("location", {})
            
            result = {
                "location": location_data.get("name", location),
                "temperature": current.get("temp_c", 0),
                "humidity": current.get("humidity", 0),
                "wind_kph": current.get("wind_kph", 0),
                "condition": current.get("condition", {}).get("text", "Unknown"),
                "icon": current.get("condition", {}).get("icon", ""),
                "feels_like": current.get("feelslike_c", 0),
                "uv_index": current.get("uv", 0),
                "is_mock": False
            }
            
            logger.info(f"Current weather retrieved for {location}")
            return result
            
        except httpx.TimeoutException:
            logger.error(f"Timeout fetching current weather for {location}")
            return self._get_mock_current_weather(location) if not self.has_api_key else None
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error fetching current weather for {location}: {e}")
            return self._get_mock_current_weather(location) if not self.has_api_key else None
        except Exception as e:
            logger.error(f"Error fetching current weather for {location}: {e}")
            return self._get_mock_current_weather(location) if not self.has_api_key else None
    
    async def fetch_forecast_from_api(self, location: str, days: int = 7) -> Optional[List[Dict[str, Any]]]:
        """Fetch forecast from WeatherAPI"""
        if not self.has_api_key:
            logger.warning(f"Weather API key not configured. Returning mock forecast for {location}")
            return self._get_mock_forecast(location, days)
        
        try:
            url = f"{self.base_url}/forecast.json"
            params = {
                "key": self.api_key,
                "q": location,
                "days": days
            }
            
            logger.info(f"Fetching {days}-day forecast for {location}")
            response = await self.client.get(url, params=params)
            response.raise_for_status()
            
            data = response.json()
            forecast_data = []
            
            forecast_days = data.get("forecast", {}).get("forecastday", [])
            
            for day in forecast_days:
                day_data = {
                    "location": location,
                    "forecast_date": day.get("date", ""),
                    "max_temp_c": day.get("day", {}).get("maxtemp_c", 0),
                    "min_temp_c": day.get("day", {}).get("mintemp_c", 0),
                    "avg_temp_c": day.get("day", {}).get("avgtemp_c", 0),
                    "chance_of_rain": day.get("day", {}).get("daily_chance_of_rain", 0),
                    "humidity": day.get("day", {}).get("avghumidity", 0),
                    "wind_kph": day.get("day", {}).get("maxwind_kph", 0),
                    "condition": day.get("day", {}).get("condition", {}).get("text", "Unknown"),
                    "icon": day.get("day", {}).get("condition", {}).get("icon", "")
                }
                forecast_data.append(day_data)
            
            logger.info(f"Fetched {len(forecast_data)} forecast days for {location}")
            return forecast_data
            
        except Exception as e:
            logger.error(f"Error fetching forecast for {location}: {e}")
            return self._get_mock_forecast(location, days) if not self.has_api_key else None
    
    async def save_forecast(self, location: str, days: int = 7) -> int:
        """Fetch and save forecast for a location"""
        try:
            forecast_data = await self.fetch_forecast_from_api(location, days)
            
            if not forecast_data:
                logger.warning(f"No forecast data received for {location}")
                return 0
            
            saved = weather_repository.save_forecast(location, forecast_data)
            return saved
            
        except Exception as e:
            logger.error(f"Error saving forecast for {location}: {e}")
            return 0
    
    async def refresh_cache_for_location(self, location: str) -> int:
        """Manually refresh cache for a dynamic location"""
        logger.info(f"Manually refreshing cache for {location}")
        
        # Delete existing cache
        cache_repository.delete_cached_forecast(location)
        
        # Fetch fresh data
        forecast_data = await self.fetch_forecast_from_api(location, 7)
        
        if forecast_data:
            return cache_repository.save_forecast_cache(location, forecast_data)
        
        return 0
    
    async def get_forecast_with_cache(self, location: str, days: int = 7) -> Dict[str, Any]:
        """Get forecast with two-tier caching"""
        # Check if location is tracked (permanent storage)
        if location in settings.TRACKED_LOCATIONS:
            logger.info(f"Location {location} is tracked. Using permanent storage.")
            forecasts = await self.get_forecast_from_db(location, days)
            
            if forecasts:
                return {
                    "source": "permanent_storage",
                    "location": location,
                    "forecast": forecasts,
                    "last_updated": forecasts[0].get("updated_at") if forecasts else None
                }
            else:
                logger.info(f"No permanent data for {location}, fetching from API")
                await self.save_forecast(location, days)
                forecasts = await self.get_forecast_from_db(location, days)
                return {
                    "source": "api_fallback",
                    "location": location,
                    "forecast": forecasts,
                    "last_updated": forecasts[0].get("updated_at") if forecasts else None
                }
        
        # Dynamic location - check cache first
        logger.info(f"Location {location} is dynamic. Checking cache.")
        cached_forecasts = cache_repository.get_cached_forecast(location, days)
        
        if cached_forecasts:
            return {
                "source": "cache",
                "location": location,
                "forecast": cached_forecasts,
                "cached_at": cached_forecasts[0].get("cached_at") if cached_forecasts else None,
                "ttl_hours": settings.CACHE_TTL_HOURS
            }
        
        # Cache miss - fetch from API and cache
        logger.info(f"Cache miss for {location}. Fetching from WeatherAPI.")
        forecast_data = await self.fetch_forecast_from_api(location, days)
        
        if forecast_data:
            cache_repository.save_forecast_cache(location, forecast_data)
            
            return {
                "source": "api_fresh",
                "location": location,
                "forecast": forecast_data,
                "cached_at": datetime.utcnow(),
                "ttl_hours": settings.CACHE_TTL_HOURS
            }
        
        return {
            "source": "error",
            "location": location,
            "forecast": [],
            "error": "Failed to fetch forecast"
        }
    
    async def get_forecast_from_db(self, location: str, days: int = 7) -> List[Dict[str, Any]]:
        """Get forecast from database (no API call)"""
        try:
            forecasts = weather_repository.get_forecast(location, days)
            
            if not forecasts and self.has_api_key:
                logger.info(f"No forecast in DB for {location}, fetching from API")
                await self.save_forecast(location, days)
                forecasts = weather_repository.get_forecast(location, days)
            
            return forecasts
            
        except Exception as e:
            logger.error(f"Error getting forecast from DB for {location}: {e}")
            return []
    
    async def update_all_forecasts(self) -> Dict[str, Any]:
        """Update forecasts ONLY for tracked locations"""
        results = {}
        total_saved = 0
        
        for location in settings.TRACKED_LOCATIONS:
            logger.info(f"Updating permanent forecast for {location}")
            
            # Delete old and insert new (clean replace)
            weather_repository.delete_forecasts_by_location(location)
            
            # Fetch and save new forecasts
            saved = await self.save_forecast(location, 7)
            results[location] = saved
            total_saved += saved
        
        # Clean up old forecasts (older than 7 days)
        deleted = weather_repository.delete_old_forecasts(7)
        
        return {
            "locations_updated": len(settings.TRACKED_LOCATIONS),
            "total_records_saved": total_saved,
            "old_records_deleted": deleted,
            "details": results,
            "note": "Only tracked locations updated. Dynamic locations use TTL cache."
        }


# Singleton instance
weather_service = WeatherService()