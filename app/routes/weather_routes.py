# app/routes/weather_routes.py
from fastapi import APIRouter, HTTPException, status, Path, Query
from typing import Optional
import logging
from datetime import datetime
from app.services.weather_service import weather_service
from app.repositories.weather_repository import weather_repository
from app.repositories.cache_repository import cache_repository
from app.scheduler.weather_scheduler import get_scheduler_status
from app.config.settings import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/weather", tags=["Weather"])


@router.get("/live/{location}", status_code=status.HTTP_200_OK)
async def get_current_weather(
    location: str = Path(..., description="Location name", min_length=2, max_length=100)
):
    """Get real-time current weather for any location"""
    try:
        weather_data = await weather_service.get_current_weather(location)
        
        if not weather_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Weather data not found for location: {location}"
            )
        
        return {
            "success": True,
            "message": "Current weather retrieved successfully",
            "data": weather_data,
            "meta": {
                "location": location,
                "timestamp": datetime.utcnow().isoformat(),
                "source": "weather_api_live"
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in get_current_weather for {location}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve weather data: {str(e)}"
        )


@router.get("/forecast/{location}", status_code=status.HTTP_200_OK)
async def get_forecast(
    location: str = Path(..., description="Location name", min_length=2, max_length=100),
    days: int = Query(7, ge=1, le=7, description="Number of forecast days (1-7)"),
    force_refresh: bool = Query(False, description="Force refresh cache for dynamic locations")
):
    """
    Get weather forecast with intelligent caching:
    - Tracked locations: Permanent storage, updated by scheduler
    - Dynamic locations: 24-hour TTL cache, auto-deleted
    """
    try:
        location = location.strip().title()
        
        # Handle force refresh for dynamic locations
        if force_refresh and location not in settings.TRACKED_LOCATIONS:
            logger.info(f"Force refreshing cache for {location}")
            saved_count = await weather_service.refresh_cache_for_location(location)
            
            if saved_count > 0:
                return {
                    "success": True,
                    "message": f"Cache refreshed successfully for {location}",
                    "data": {
                        "location": location,
                        "records_refreshed": saved_count,
                        "ttl_hours": settings.CACHE_TTL_HOURS,
                        "is_tracked": False
                    },
                    "meta": {
                        "timestamp": datetime.utcnow().isoformat(),
                        "source": "api_fresh"
                    }
                }
        
        # Get forecast with caching strategy
        result = await weather_service.get_forecast_with_cache(location, days)
        
        if result.get("source") == "error":
            return {
                "success": False,
                "message": f"Failed to retrieve forecast for {location}",
                "data": result
            }
        
        response_data = {
            "location": location,
            "forecast": result.get("forecast", []),
            "is_tracked": location in settings.TRACKED_LOCATIONS
        }
        
        if result.get("source") == "permanent_storage":
            response_data["last_updated"] = result.get("last_updated")
            response_data["source_type"] = "permanent_storage"
            response_data["update_frequency"] = "every 6 hours (scheduler)"
        elif result.get("source") == "cache":
            response_data["cached_at"] = result.get("cached_at")
            response_data["ttl_hours"] = settings.CACHE_TTL_HOURS
            response_data["source_type"] = "ttl_cache"
        elif result.get("source") == "api_fresh":
            response_data["cached_at"] = result.get("cached_at")
            response_data["ttl_hours"] = settings.CACHE_TTL_HOURS
            response_data["source_type"] = "api_fresh"
        elif result.get("source") == "api_fallback":
            response_data["last_updated"] = result.get("last_updated")
            response_data["source_type"] = "api_fallback"
        
        return {
            "success": True,
            "message": "Forecast retrieved successfully",
            "data": response_data,
            "meta": {
                "timestamp": datetime.utcnow().isoformat(),
                "source": result.get("source"),
                "days_requested": days,
                "days_returned": len(result.get("forecast", []))
            }
        }
        
    except Exception as e:
        logger.error(f"Error in get_forecast for {location}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve forecast: {str(e)}"
        )


@router.post("/refresh/{location}", status_code=status.HTTP_200_OK)
async def refresh_forecast(
    location: str = Path(..., description="Location name", min_length=2, max_length=100)
):
    """Force refresh forecast for a location from WeatherAPI"""
    try:
        location = location.strip().title()
        
        if location in settings.TRACKED_LOCATIONS:
            saved_count = await weather_service.save_forecast(location, 7)
            if saved_count > 0:
                return {
                    "success": True,
                    "message": f"Permanent forecast refreshed for {location}",
                    "data": {
                        "location": location,
                        "days_updated": saved_count,
                        "is_tracked": True,
                        "storage": "permanent"
                    }
                }
        else:
            saved_count = await weather_service.refresh_cache_for_location(location)
            if saved_count > 0:
                return {
                    "success": True,
                    "message": f"Cache refreshed for {location}",
                    "data": {
                        "location": location,
                        "days_updated": saved_count,
                        "is_tracked": False,
                        "storage": "ttl_cache",
                        "ttl_hours": settings.CACHE_TTL_HOURS
                    }
                }
        
        return {
            "success": False,
            "message": f"Failed to refresh forecast for {location}",
            "data": {"location": location, "days_updated": 0}
        }
        
    except Exception as e:
        logger.error(f"Error in refresh_forecast for {location}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to refresh forecast: {str(e)}"
        )


@router.get("/alerts/{location}", status_code=status.HTTP_200_OK)
async def get_weather_alerts(
    location: str = Path(..., description="Location name", min_length=2, max_length=100),
    limit: int = Query(10, ge=1, le=50, description="Maximum number of alerts")
):
    """Get pending weather alerts for a location"""
    try:
        location = location.strip().title()
        notifications = weather_repository.get_notifications_by_location(location)
        
        if len(notifications) > limit:
            notifications = notifications[:limit]
        
        return {
            "success": True,
            "message": "Alerts retrieved successfully",
            "data": {
                "location": location,
                "alerts": notifications,
                "count": len(notifications),
                "has_pending": any(not n.get("sent", False) for n in notifications)
            }
        }
        
    except Exception as e:
        logger.error(f"Error in get_weather_alerts for {location}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve alerts: {str(e)}"
        )


@router.get("/locations/tracked", status_code=status.HTTP_200_OK)
async def get_tracked_locations():
    """Get list of locations that are automatically updated by scheduler"""
    return {
        "success": True,
        "message": "Tracked locations retrieved successfully",
        "data": {
            "locations": settings.TRACKED_LOCATIONS,
            "count": len(settings.TRACKED_LOCATIONS),
            "update_interval_hours": settings.WEATHER_UPDATE_HOURS,
            "storage_type": "permanent",
            "description": "These locations are updated automatically by scheduler every 6 hours"
        }
    }


@router.get("/cache/stats", status_code=status.HTTP_200_OK)
async def get_cache_stats():
    """Get cache statistics for monitoring"""
    try:
        stats = cache_repository.get_cache_stats()
        
        return {
            "success": True,
            "message": "Cache statistics retrieved successfully",
            "data": {
                **stats,
                "ttl_hours": settings.CACHE_TTL_HOURS,
                "ttl_seconds": settings.CACHE_TTL_HOURS * 3600,
                "tracked_locations_count": len(settings.TRACKED_LOCATIONS),
                "tracked_locations": settings.TRACKED_LOCATIONS,
                "cache_collection": "weather_cache",
                "permanent_collection": "weather_forecasts"
            },
            "meta": {
                "timestamp": datetime.utcnow().isoformat(),
                "note": "Cache entries auto-delete after TTL expires"
            }
        }
        
    except Exception as e:
        logger.error(f"Error getting cache stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve cache stats: {str(e)}"
        )


@router.delete("/cache/{location}", status_code=status.HTTP_200_OK)
async def clear_cache(
    location: str = Path(..., description="Location name", min_length=2, max_length=100)
):
    """Manually clear cached forecast for a dynamic location"""
    try:
        location = location.strip().title()
        
        if location in settings.TRACKED_LOCATIONS:
            return {
                "success": False,
                "message": f"Cannot clear cache for tracked location: {location}",
                "data": {
                    "location": location,
                    "is_tracked": True,
                    "suggestion": "Use POST /api/weather/refresh endpoint instead"
                }
            }
        
        deleted_count = cache_repository.delete_cached_forecast(location)
        
        return {
            "success": True,
            "message": f"Cache cleared for {location}",
            "data": {
                "location": location,
                "records_deleted": deleted_count,
                "is_tracked": False,
                "ttl_hours": settings.CACHE_TTL_HOURS
            },
            "meta": {
                "timestamp": datetime.utcnow().isoformat(),
                "note": "Next request will fetch fresh data from WeatherAPI"
            }
        }
        
    except Exception as e:
        logger.error(f"Error clearing cache for {location}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to clear cache: {str(e)}"
        )


@router.get("/scheduler/status", status_code=status.HTTP_200_OK)
async def get_scheduler_status_endpoint():
    """Get current weather scheduler status for monitoring"""
    try:
        status = get_scheduler_status()
        
        return {
            "success": True,
            "message": "Scheduler status retrieved successfully",
            "data": status,
            "meta": {
                "timestamp": datetime.utcnow().isoformat(),
                "cache_ttl_hours": settings.CACHE_TTL_HOURS
            }
        }
        
    except Exception as e:
        logger.error(f"Error getting scheduler status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve scheduler status: {str(e)}"
        )


@router.get("/health", status_code=status.HTTP_200_OK)
async def weather_health_check():
    """Weather module health check"""
    try:
        from app.database.mongodb import get_db
        db = get_db()
        
        has_api_key = bool(settings.WEATHER_API_KEY and settings.WEATHER_API_KEY != "")
        
        collections_status = {
            "weather_forecasts": "weather_forecasts" in db.list_collection_names(),
            "weather_cache": "weather_cache" in db.list_collection_names(),
            "weather_notifications": "weather_notifications" in db.list_collection_names()
        }
        
        forecast_count = weather_repository.forecast_collection.count_documents({}) if weather_repository.forecast_collection else 0
        cache_count = cache_repository.cache_collection.count_documents({}) if cache_repository.cache_collection else 0
        
        return {
            "success": True,
            "status": "healthy",
            "data": {
                "api_key_configured": has_api_key,
                "collections": collections_status,
                "statistics": {
                    "permanent_forecast_count": forecast_count,
                    "cache_entries": cache_count,
                    "tracked_locations": len(settings.TRACKED_LOCATIONS)
                },
                "scheduler": get_scheduler_status()
            },
            "meta": {
                "timestamp": datetime.utcnow().isoformat(),
                "mode": "production" if has_api_key else "development_mock"
            }
        }
        
    except Exception as e:
        logger.error(f"Error in weather health check: {e}")
        return {
            "success": False,
            "status": "unhealthy",
            "error": str(e),
            "meta": {"timestamp": datetime.utcnow().isoformat()}
        }