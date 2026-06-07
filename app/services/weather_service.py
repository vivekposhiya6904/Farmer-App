# Add these imports at the top
from app.repositories.cache_repository import cache_repository
from app.core.config import settings

# Add this method to WeatherService class
async def get_forecast_with_cache(self, location: str, days: int = 7) -> Dict[str, Any]:
    """
    Get forecast with two-tier caching:
    1. Tracked locations -> weather_forecasts (permanent)
    2. Dynamic locations -> weather_cache (24h TTL)
    """
    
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
            # Fallback: fetch from API and cache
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
            "ttl_hours": 24
        }
    
    # Cache miss - fetch from API and cache
    logger.info(f"Cache miss for {location}. Fetching from WeatherAPI.")
    forecast_data = await self.fetch_forecast_from_api(location, days)
    
    if forecast_data:
        # Save to cache with TTL
        cache_repository.save_forecast_cache(location, forecast_data)
        
        return {
            "source": "api_fresh",
            "location": location,
            "forecast": forecast_data,
            "cached_at": datetime.utcnow(),
            "ttl_hours": 24
        }
    
    return {
        "source": "error",
        "location": location,
        "forecast": [],
        "error": "Failed to fetch forecast"
    }

# Add this method to refresh cache manually
async def refresh_cache_for_location(self, location: str) -> int:
    """
    Manually refresh cache for a dynamic location
    """
    logger.info(f"Manually refreshing cache for {location}")
    
    # Delete existing cache
    cache_repository.delete_cached_forecast(location)
    
    # Fetch fresh data
    forecast_data = await self.fetch_forecast_from_api(location, 7)
    
    if forecast_data:
        return cache_repository.save_forecast_cache(location, forecast_data)
    
    return 0

# Update update_all_forecasts method to only update tracked locations
async def update_all_forecasts(self) -> Dict[str, Any]:
    """
    Update forecasts ONLY for tracked locations (permanent storage)
    Dynamic locations are handled by cache TTL
    """
    results = {}
    total_saved = 0
    
    for location in settings.TRACKED_LOCATIONS:
        logger.info(f"Updating permanent forecast for {location}")
        
        # Delete old forecasts for this location (clean replace)
        weather_repository.delete_forecasts_by_location(location)
        
        # Fetch and save new forecasts
        saved = await self.save_forecast(location, 7)
        results[location] = saved
        total_saved += saved
    
    return {
        "locations_updated": len(settings.TRACKED_LOCATIONS),
        "total_records_saved": total_saved,
        "details": results,
        "note": "Only tracked locations updated. Dynamic locations use TTL cache."
    }