# app/services/weather_service.py
import httpx
import logging
from datetime import datetime, time, timedelta
from typing import Dict, Any, List, Optional
from app.config.settings import settings
from app.repositories.weather_repository import weather_repository
from app.repositories.cache_repository import cache_repository
from app.services.weather_rule_engine import weather_rule_engine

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
        if hasattr(self, "client") and self.client:
            await self.client.aclose()

    async def _make_weather_request(self, url: str, params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Makes an HTTP GET request with retries and exponential backoff."""
        max_retries = settings.WEATHER_MAX_RETRIES
        retry_delay = settings.WEATHER_RETRY_DELAY
        timeout = settings.WEATHER_TIMEOUT
        
        # Track response times for metrics
        start_time = datetime.utcnow()
        
        for attempt in range(max_retries + 1):
            try:
                logger.info(f"WeatherAPI request (attempt {attempt + 1}/{max_retries + 1}) for params: {params.get('q')}")
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.get(url, params=params)
                    elapsed = (datetime.utcnow() - start_time).total_seconds()
                    logger.info(f"WeatherAPI response time: {elapsed:.2f}s (Attempt {attempt + 1})")
                    response.raise_for_status()
                    return response.json()
            except (httpx.HTTPStatusError, httpx.RequestError, httpx.TimeoutException) as e:
                logger.warning(f"WeatherAPI request attempt {attempt + 1} failed: {e}")
                if attempt < max_retries:
                    import asyncio
                    backoff = retry_delay * (2 ** attempt)
                    logger.info(f"Retrying WeatherAPI request in {backoff}s...")
                    await asyncio.sleep(backoff)
                else:
                    logger.error(f"WeatherAPI request failed after {max_retries + 1} attempts: {e}")
                    raise
            except Exception as e:
                logger.error(f"Unexpected error in _make_weather_request: {e}")
                raise
        return None
    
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
            "pressure_hpa": 1012.0,
            "visibility_km": 10.0,
            "is_mock": True
        }
    
    def _calculate_period_stats(self, hours: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Averages hourly data for a period and calculates period-specific risk."""
        if not hours:
            return {}
            
        temp_sum = 0.0
        rain_sum = 0
        wind_sum = 0.0
        humidity_sum = 0
        
        for h in hours:
            temp_sum += h.get("temp_c", 0.0)
            rain_sum += h.get("chance_of_rain", 0)
            wind_sum += h.get("wind_kph", 0.0)
            humidity_sum += h.get("humidity", 0)
            
        count = len(hours)
        avg_temp = round(temp_sum / count, 1) if count > 0 else 0.0
        avg_rain = round(rain_sum / count) if count > 0 else 0
        avg_wind = round(wind_sum / count, 1) if count > 0 else 0.0
        avg_humidity = round(humidity_sum / count) if count > 0 else 0
        
        mid_hour = hours[len(hours) // 2] if count > 0 else {}
        icon = mid_hour.get("condition", {}).get("icon", "")
        condition = mid_hour.get("condition", {}).get("text", "Unknown")
        uv = mid_hour.get("uv", 0.0)
        
        period_data = {
            "temperature": avg_temp,
            "rain": avg_rain,
            "wind": avg_wind,
            "humidity": avg_humidity,
            "icon": icon,
            "condition": condition,
            "uv_index": uv
        }
        
        from app.services.weather_intelligence_service import WeatherRiskService
        risk_res = WeatherRiskService.calculate_risk_score({
            "max_temp_c": avg_temp,
            "min_temp_c": avg_temp,
            "avg_temp_c": avg_temp,
            "chance_of_rain": avg_rain,
            "wind_kph": avg_wind,
            "humidity": avg_humidity,
            "uv_index": uv,
            "condition": condition
        })
        
        period_data["risk_score"] = risk_res["risk_score"]
        period_data["risk_level"] = risk_res["risk_level"]
        period_data["reasons"] = risk_res["reasons"]
        
        return period_data

    def _generate_mock_periods(self, day_data: Dict[str, Any]) -> Dict[str, Any]:
        min_temp = day_data["min_temp_c"]
        max_temp = day_data["max_temp_c"]
        avg_temp = day_data["avg_temp_c"]
        chance_of_rain = day_data["chance_of_rain"]
        humidity = day_data["humidity"]
        wind_kph = day_data["wind_kph"]
        icon = day_data["icon"]
        condition = day_data["condition"]
        uv_index = day_data.get("uv_index", 0.0)
        
        periods = {}
        morning_temp = round(min_temp + 0.3 * (max_temp - min_temp), 1)
        periods["morning"] = {
            "temperature": morning_temp,
            "rain": max(0, chance_of_rain - 10),
            "wind": round(wind_kph * 0.8, 1),
            "humidity": min(100, int(humidity * 1.1)),
            "icon": icon,
            "condition": condition
        }
        periods["afternoon"] = {
            "temperature": max_temp,
            "rain": chance_of_rain,
            "wind": wind_kph,
            "humidity": max(0, int(humidity * 0.8)),
            "icon": icon,
            "condition": condition
        }
        periods["evening"] = {
            "temperature": avg_temp,
            "rain": chance_of_rain,
            "wind": round(wind_kph * 0.9, 1),
            "humidity": humidity,
            "icon": icon,
            "condition": condition
        }
        periods["night"] = {
            "temperature": min_temp,
            "rain": max(0, chance_of_rain - 20),
            "wind": round(wind_kph * 0.6, 1),
            "humidity": min(100, int(humidity * 1.2)),
            "icon": icon,
            "condition": condition
        }
        
        from app.services.weather_intelligence_service import WeatherRiskService
        for name, p_data in periods.items():
            p_data["uv_index"] = uv_index if name == "afternoon" else max(0.0, uv_index - 4.0)
            risk_res = WeatherRiskService.calculate_risk_score({
                "max_temp_c": p_data["temperature"],
                "min_temp_c": p_data["temperature"],
                "avg_temp_c": p_data["temperature"],
                "chance_of_rain": p_data["rain"],
                "wind_kph": p_data["wind"],
                "humidity": p_data["humidity"],
                "uv_index": p_data["uv_index"],
                "condition": p_data["condition"]
            })
            p_data["risk_score"] = risk_res["risk_score"]
            p_data["risk_level"] = risk_res["risk_level"]
            p_data["reasons"] = risk_res["reasons"]
            
        return periods

    def _get_mock_forecast(self, location: str, days: int = 7) -> List[Dict[str, Any]]:
        """Return mock forecast data when API key is not available"""
        forecast = []
        today = datetime.utcnow()
        
        for i in range(days):
            forecast_date = (today + timedelta(days=i)).date().isoformat()
            day_data = {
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
                "uv_index": 5.0 + i,
                "sunrise": "06:00 AM",
                "sunset": "07:00 PM",
                "moon_phase": "Waxing Gibbous",
                "pressure_hpa": 1012.0,
                "visibility_km": 10.0,
                "is_mock": True
            }
            day_data["periods"] = self._generate_mock_periods(day_data)
            forecast.append(day_data)
        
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
            data = await self._make_weather_request(url, params)
            if not data:
                return self._get_mock_current_weather(location)
            
            current = data.get("current", {})
            location_data = data.get("location", {})
            resolved_name = location_data.get("name", location)
            
            if "," in location:
                logger.info(f"Received coordinates: {location}")
            logger.info(f"WeatherAPI returned city: {resolved_name} for query {location}")
            
            if resolved_name.lower() in ["satej", "ghuma", "bopal"]:
                logger.info(f"Mapping locality {resolved_name} to parent city Ahmedabad")
                resolved_name = "Ahmedabad"
            
            result = {
                "location": resolved_name,
                "temperature": current.get("temp_c", 0),
                "humidity": current.get("humidity", 0),
                "wind_kph": current.get("wind_kph", 0),
                "condition": current.get("condition", {}).get("text", "Unknown"),
                "icon": current.get("condition", {}).get("icon", ""),
                "feels_like": current.get("feelslike_c", 0),
                "uv_index": current.get("uv", 0),
                "pressure_hpa": current.get("pressure_mb", 1013.0),
                "visibility_km": current.get("vis_km", 10.0),
                "is_mock": False
            }
            
            logger.info(f"Current weather retrieved for {location}")
            
            # Trigger Rule Engine for current weather
            current_day = {
                "forecast_date": datetime.utcnow().strftime("%Y-%m-%d"),
                "max_temp_c": result.get("temperature", 0.0),
                "min_temp_c": result.get("temperature", 0.0),
                "avg_temp_c": result.get("temperature", 0.0),
                "chance_of_rain": 100 if "rain" in result.get("condition", "").lower() else 0,
                "humidity": result.get("humidity", 0),
                "wind_kph": result.get("wind_kph", 0.0),
                "condition": result.get("condition", "Unknown"),
                "uv_index": result.get("uv_index", 0.0)
            }
            try:
                weather_rule_engine.process_weather_rules(result["location"], [current_day])
            except Exception as re_err:
                logger.error(f"Failed to process rules on current weather: {re_err}")
                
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
            data = await self._make_weather_request(url, params)
            if not data:
                return self._get_mock_forecast(location, days)
            
            location_data = data.get("location", {})
            resolved_name = location_data.get("name", location)
            
            if "," in location:
                logger.info(f"Forecast received coordinates: {location}")
            logger.info(f"WeatherAPI returned forecast city: {resolved_name} for query {location}")
            
            if resolved_name.lower() in ["satej", "ghuma", "bopal"]:
                logger.info(f"Mapping locality {resolved_name} to parent city Ahmedabad")
                resolved_name = "Ahmedabad"
            
            forecast_data = []
            forecast_days = data.get("forecast", {}).get("forecastday", [])
            
            for day in forecast_days:
                hourly_list = day.get("hour", [])
                day_data = {
                    "location": resolved_name,
                    "forecast_date": day.get("date", ""),
                    "max_temp_c": day.get("day", {}).get("maxtemp_c", 0),
                    "min_temp_c": day.get("day", {}).get("mintemp_c", 0),
                    "avg_temp_c": day.get("day", {}).get("avgtemp_c", 0),
                    "chance_of_rain": day.get("day", {}).get("daily_chance_of_rain", 0),
                    "humidity": day.get("day", {}).get("avghumidity", 0),
                    "wind_kph": day.get("day", {}).get("maxwind_kph", 0),
                    "condition": day.get("day", {}).get("condition", {}).get("text", "Unknown"),
                    "icon": day.get("day", {}).get("condition", {}).get("icon", ""),
                    "uv_index": day.get("day", {}).get("uv", 0.0),
                    "sunrise": day.get("astro", {}).get("sunrise", "06:00 AM"),
                    "sunset": day.get("astro", {}).get("sunset", "07:00 PM"),
                    "moon_phase": day.get("astro", {}).get("moon_phase", "Waxing Gibbous"),
                    "pressure_hpa": hourly_list[12].get("pressure_mb", 1012.0) if len(hourly_list) > 12 else 1012.0,
                    "visibility_km": day.get("day", {}).get("avgvis_km", 10.0)
                }
                if hourly_list and len(hourly_list) >= 24:
                    day_data["periods"] = {
                        "morning": self._calculate_period_stats(hourly_list[6:12]),
                        "afternoon": self._calculate_period_stats(hourly_list[12:18]),
                        "evening": self._calculate_period_stats(hourly_list[18:24]),
                        "night": self._calculate_period_stats(hourly_list[0:6])
                    }
                else:
                    day_data["periods"] = self._generate_mock_periods(day_data)
                    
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
            if saved > 0:
                try:
                    weather_rule_engine.process_weather_rules(location, forecast_data)
                except Exception as re_err:
                    logger.error(f"Failed to process rules on saved forecast: {re_err}")
                try:
                    self.trigger_weather_intelligence(location, forecast_data)
                except Exception as intel_err:
                    logger.error(f"Failed to trigger weather intelligence on saved forecast: {intel_err}")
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
            saved_count = cache_repository.save_forecast_cache(location, forecast_data)
            if saved_count > 0:
                try:
                    weather_rule_engine.process_weather_rules(location, forecast_data)
                except Exception as re_err:
                    logger.error(f"Failed to process rules on cached forecast: {re_err}")
                try:
                    self.trigger_weather_intelligence(location, forecast_data)
                except Exception as intel_err:
                    logger.error(f"Failed to trigger weather intelligence on cached forecast: {intel_err}")
            return saved_count
        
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
            cached_at = cached_forecasts[0].get("cached_at")
            if isinstance(cached_at, str):
                try:
                    cached_at = datetime.fromisoformat(cached_at)
                except ValueError:
                    cached_at = None

            if isinstance(cached_at, datetime):
                age_seconds = (datetime.utcnow() - cached_at).total_seconds()
                if age_seconds < settings.CACHE_TTL_HOURS * 3600:
                    logger.info(f"Cache HIT for {location}. Age: {age_seconds / 3600:.2f} hours.")
                    return {
                        "source": "cache",
                        "location": location,
                        "forecast": cached_forecasts,
                        "cached_at": cached_forecasts[0].get("cached_at") if cached_forecasts else None,
                        "ttl_hours": settings.CACHE_TTL_HOURS
                    }
                else:
                    logger.info(f"Cache EXPIRED for {location}. Age: {age_seconds / 3600:.2f} hours. Purging cache.")
                    cache_repository.delete_cached_forecast(location)
        
        # Cache miss - fetch from API and cache
        logger.info(f"Cache miss or expired for {location}. Fetching from WeatherAPI.")
        forecast_data = await self.fetch_forecast_from_api(location, days)
        
        if forecast_data:
            cache_repository.save_forecast_cache(location, forecast_data)
            try:
                weather_rule_engine.process_weather_rules(location, forecast_data)
            except Exception as re_err:
                logger.error(f"Failed to process rules on fresh forecast: {re_err}")
            try:
                self.trigger_weather_intelligence(location, forecast_data)
            except Exception as intel_err:
                logger.error(f"Failed to trigger weather intelligence on fresh forecast: {intel_err}")
            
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
    
    def trigger_weather_intelligence(self, location: str, forecast_data: List[Dict[str, Any]]):
        """Triggers all weather intelligence engines on forecast updates."""
        logger.info(f"🧠 Running Smart Farming Weather Intelligence for {location}...")
        
        # 1. Smart Weather Alert Engine
        from app.services.weather_intelligence_service import SmartWeatherAlertEngine, FarmerAdvisoryEngine, WeatherAnalyticsService, NotificationPreparer
        alerts = SmartWeatherAlertEngine.generate_alerts(location, forecast_data)
        
        # 2. Farmer Advisory Engine
        FarmerAdvisoryEngine.generate_advisories(location, forecast_data)
        
        # 3. Crop Advisory Framework
        from app.services.crop_advisory_framework import crop_advisory_manager
        crop_recs = []
        for day in forecast_data:
            forecast_date_str = day.get("forecast_date")
            if not forecast_date_str:
                continue
            try:
                date_parsed = datetime.strptime(forecast_date_str, "%Y-%m-%d")
                expires_at = datetime.combine(date_parsed.date(), time(23, 59, 59))
            except Exception:
                expires_at = datetime.utcnow() + timedelta(days=1)
                
            day_recs = crop_advisory_manager.generate_all_advisories(location, day, expires_at)
            crop_recs.extend(day_recs)
            
        if crop_recs:
            weather_repository.save_recommendations_bulk(crop_recs)
            
        # 3.5. Configurable Crop Rule Engine
        try:
            from app.services.crop_rule_engine import CropRuleEngine
            CropRuleEngine.run_rules(location, forecast_data)
        except Exception as rule_err:
            logger.error(f"Failed to run Configurable Crop Rule Engine: {rule_err}")
            
        # 4. Weather Analytics Service
        WeatherAnalyticsService.calculate_and_save_analytics(location, forecast_data)
        
        # 5. Notification Preparation
        NotificationPreparer.prepare_notifications(location, alerts)
        
        logger.info(f"✅ Weather Intelligence completed for {location}.")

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