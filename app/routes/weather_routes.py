# app/routes/weather_routes.py
from fastapi import APIRouter, HTTPException, status, Path, Query, Header
from typing import Optional, List, Dict, Any
from app.utils.localization import localize_weather_response
import logging
from datetime import datetime
from app.services.weather_service import weather_service
from app.repositories.weather_repository import weather_repository
from app.repositories.cache_repository import cache_repository
from app.scheduler.weather_scheduler import get_scheduler_status
from app.config.settings import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/weather", tags=["Weather"])

def validate_location(location: str) -> None:
    """Validates weather location or coordinate inputs."""
    location = location.strip()
    if not location:
        raise HTTPException(status_code=400, detail="Location name cannot be empty")
        
    # Check if it is coordinate format "lat,lon"
    if "," in location:
        parts = location.split(",")
        if len(parts) != 2:
            raise HTTPException(status_code=400, detail="Invalid coordinates format. Expected 'latitude,longitude'")
        try:
            lat = float(parts[0].strip())
            lon = float(parts[1].strip())
            if not (-90 <= lat <= 90):
                raise HTTPException(status_code=400, detail="Latitude must be between -90 and 90 degrees")
            if not (-180 <= lon <= 180):
                raise HTTPException(status_code=400, detail="Longitude must be between -180 and 180 degrees")
        except ValueError:
            raise HTTPException(status_code=400, detail="Coordinates must be numeric decimal values")
    else:
        # Name length check
        if len(location) < 2 or len(location) > 100:
            raise HTTPException(status_code=400, detail="Location name must be between 2 and 100 characters")

@router.get("/live/{location}", status_code=status.HTTP_200_OK)
async def get_current_weather(
    location: str = Path(..., description="Location name", min_length=2, max_length=100),
    accept_language: Optional[str] = Header(None, alias="Accept-Language")
):
    """Get real-time current weather for any location"""
    try:
        validate_location(location)
        weather_data = await weather_service.get_current_weather(location)
        
        if not weather_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Weather data not found for location: {location}"
            )
        
        if accept_language and weather_data:
            weather_data = localize_weather_response(weather_data, accept_language)
            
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
    force_refresh: bool = Query(False, description="Force refresh cache for dynamic locations"),
    crop_type: Optional[str] = Query(None, description="Optional crop filter for farming recommendations"),
    accept_language: Optional[str] = Header(None, alias="Accept-Language")
):
    """
    Get weather forecast with intelligent caching:
    - Tracked locations: Permanent storage, updated by scheduler
    - Dynamic locations: 24-hour TTL cache, auto-deleted
    """
    try:
        validate_location(location)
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
        
        # Retrieve alerts and crop recommendations for the location
        alerts = weather_repository.get_notifications_by_location(location)
        recommendations = weather_repository.get_recommendations(location, crop_type=crop_type)
        
        # Format alerts to match BackendWeatherAlert model expected by the frontend
        formatted_alerts = []
        for alert in alerts:
            formatted_alerts.append({
                "id": alert.get("id") or alert.get("alert_id") or str(alert.get("_id")),
                "title": alert.get("title", ""),
                "description": alert.get("description", ""),
                "severity": alert.get("severity", "info"),
                "date": alert.get("date") or alert.get("forecast_date") or "Active"
            })
            
        # Get dynamic daily summary
        forecast_list = result.get("forecast", [])
        from app.services.weather_summary_engine import WeatherSummaryEngine
        today_forecast = forecast_list[0] if forecast_list else {}
        summary_text = WeatherSummaryEngine.get_or_create_daily_summary(location, today_forecast)
        
        response_data = {
            "location": location,
            "forecast": forecast_list,
            "is_tracked": location in settings.TRACKED_LOCATIONS,
            "alerts": formatted_alerts,
            "recommendations": recommendations,
            "weather_summary": summary_text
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
            
        if accept_language:
            response_data = localize_weather_response(response_data, accept_language)
        
        return {
            "success": True,
            "message": "Forecast retrieved successfully",
            "data": response_data,
            "meta": {
                "timestamp": datetime.utcnow().isoformat(),
                "source": result.get("source"),
                "days_requested": days,
                "days_returned": len(forecast_list)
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
        validate_location(location)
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
    limit: int = Query(10, ge=1, le=50, description="Maximum number of alerts"),
    accept_language: Optional[str] = Header(None, alias="Accept-Language")
):
    """Get pending weather alerts for a location"""
    try:
        validate_location(location)
        location = location.strip().title()
        notifications = weather_repository.get_notifications_by_location(location)
        
        if len(notifications) > limit:
            notifications = notifications[:limit]
            
        formatted_alerts = []
        for alert in notifications:
            formatted_alerts.append({
                "id": alert.get("id") or alert.get("alert_id") or str(alert.get("_id")),
                "title": alert.get("title", ""),
                "description": alert.get("description", ""),
                "severity": alert.get("severity", "info"),
                "date": alert.get("date") or alert.get("forecast_date") or "Active"
            })
            
        response_data = {
            "location": location,
            "alerts": formatted_alerts,
            "count": len(formatted_alerts),
            "has_pending": any(not n.get("sent", False) for n in notifications)
        }
        
        if accept_language:
            response_data = localize_weather_response(response_data, accept_language)
        
        return {
            "success": True,
            "message": "Alerts retrieved successfully",
            "data": response_data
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
        validate_location(location)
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


@router.get("/insights", status_code=status.HTTP_200_OK)
async def get_weather_insights(
    location: str = Query(..., description="Location name or coordinates"),
    accept_language: Optional[str] = Header(None, alias="Accept-Language")
):
    """
    Get aggregated weather insights, risk scores, active alerts,
    farming advisories, and optimal/worst farming windows.
    """
    try:
        validate_location(location)
        location_title = location.strip().title()
        
        # 1. Fetch current weather and forecast
        current = await weather_service.get_current_weather(location_title)
        forecast_res = await weather_service.get_forecast_with_cache(location_title, 7)
        
        if forecast_res.get("source") == "error":
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to retrieve weather forecast for insights calculation"
            )
            
        forecast_list = forecast_res.get("forecast", [])
        if not forecast_list:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No weather forecast data available to compute insights"
            )
            
        # 2. Risk Score calculation (today's forecast is the first element)
        from app.services.weather_intelligence_service import WeatherRiskService
        today_forecast = forecast_list[0]
        risk_data = WeatherRiskService.calculate_risk_score(today_forecast)
        
        # 3. Check alerts and general farmer advisories
        alerts = weather_repository.get_notifications_by_location(location_title)
        advisories = weather_repository.get_advisories(location_title)
        
        # Self-healing check: if both empty, trigger engines inline
        if not alerts and not advisories:
            try:
                weather_service.trigger_weather_intelligence(location_title, forecast_list)
                alerts = weather_repository.get_notifications_by_location(location_title)
                advisories = weather_repository.get_advisories(location_title)
            except Exception as trigger_err:
                logger.error(f"Failed to trigger intelligence inline for insights: {trigger_err}")
                
        # Format alerts
        formatted_alerts = []
        for alert in alerts:
            formatted_alerts.append({
                "id": alert.get("id") or alert.get("alert_id") or str(alert.get("_id")),
                "title": alert.get("title", ""),
                "description": alert.get("description", ""),
                "severity": alert.get("severity", "info"),
                "date": alert.get("date") or alert.get("forecast_date") or "Active"
            })
            
        # 4. Best & Worst Farming Windows (based on risk scores across 7-day forecast)
        best_day = None
        worst_day = None
        min_score = 101
        max_score = -1
        
        for day in forecast_list:
            day_risk = WeatherRiskService.calculate_risk_score(day)
            day_score = day_risk["risk_score"]
            
            day_info = {
                "date": day.get("forecast_date"),
                "risk_score": day_score,
                "risk_level": day_risk["risk_level"],
                "reasons": day_risk["reasons"],
                "condition": day.get("condition"),
                "max_temp_c": day.get("max_temp_c"),
                "min_temp_c": day.get("min_temp_c")
            }
            
            if day_score < min_score:
                min_score = day_score
                best_day = day_info
                
            if day_score > max_score:
                max_score = day_score
                worst_day = day_info
                
        # 5. Formulate Today's Summary
        today_summary = f"Today in {location_title}: {current.get('condition', 'Unknown')} with a temperature of {current.get('temperature', 0)}°C. " \
                        f"Farming risk level is {risk_data['risk_level']} (Score: {risk_data['risk_score']}/100) due to: {', '.join(risk_data['reasons']) if risk_data['reasons'] else 'pleasant conditions'}."
                        
        response_data = {
            "location": location_title,
            "today_summary": today_summary,
            "current_weather": current,
            "risk_score": risk_data,
            "alerts": formatted_alerts,
            "farmer_advisories": advisories,
            "best_farming_window": best_day,
            "worst_farming_window": worst_day
        }
        
        if accept_language:
            response_data = localize_weather_response(response_data, accept_language)
            
        return {
            "success": True,
            "message": "Smart weather insights retrieved successfully",
            "data": response_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting weather insights for {location}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve weather insights: {str(e)}"
        )


@router.get("/timeline", status_code=status.HTTP_200_OK)
async def get_weather_timeline(
    location: str = Query(..., description="Location name or coordinates"),
    accept_language: Optional[str] = Header(None, alias="Accept-Language")
):
    """
    Get chronological weather events (Morning, Afternoon, Evening, Night) for today.
    """
    try:
        validate_location(location)
        location_title = location.strip().title()
        
        # Fetch 1-day forecast (which will include today's hourly periods)
        forecast_res = await weather_service.get_forecast_with_cache(location_title, 1)
        if forecast_res.get("source") == "error" or not forecast_res.get("forecast"):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No forecast data found to extract timeline for: {location_title}"
            )
            
        today_forecast = forecast_res.get("forecast")[0]
        periods = today_forecast.get("periods")
        
        # Fallback if periods not present
        if not periods:
            periods = weather_service._generate_mock_periods(today_forecast)
            
        response_data = {
            "location": location_title,
            "forecast_date": today_forecast.get("forecast_date"),
            "timeline": periods
        }
        
        if accept_language:
            response_data = localize_weather_response(response_data, accept_language)
            
        return {
            "success": True,
            "message": "Chronological weather timeline retrieved successfully",
            "data": response_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting weather timeline for {location}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve weather timeline: {str(e)}"
        )


@router.get("/analytics/{location}", status_code=status.HTTP_200_OK)
async def get_weather_analytics(
    location: str = Path(..., description="Location name", min_length=2, max_length=100)
):
    """
    Get weather analytics statistics for a tracked location.
    """
    try:
        validate_location(location)
        location_title = location.strip().title()
        
        analytics = weather_repository.get_analytics(location_title)
        if not analytics:
            # Self-healing: if no analytics, trigger forecast cache fetch and calculate
            result = await weather_service.get_forecast_with_cache(location_title, 7)
            forecast = result.get("forecast", [])
            if forecast:
                from app.services.weather_intelligence_service import WeatherAnalyticsService
                WeatherAnalyticsService.calculate_and_save_analytics(location_title, forecast)
                analytics = weather_repository.get_analytics(location_title)
                
        if not analytics:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Analytics not yet calculated for location: {location_title}"
            )
            
        return {
            "success": True,
            "message": "Weather analytics retrieved successfully",
            "data": analytics
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting weather analytics for {location}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve weather analytics: {str(e)}"
        )


@router.get("/recommendations", status_code=status.HTTP_200_OK)
async def get_farming_recommendations(
    location: str = Query(..., description="Location name"),
    crop_type: Optional[str] = Query(None, description="Optional crop filter"),
    accept_language: Optional[str] = Header(None, alias="Accept-Language")
):
    """Get active farming recommendations for a location"""
    try:
        validate_location(location)
        location_title = location.strip().title()
        recommendations = weather_repository.get_recommendations(location_title, crop_type=crop_type)
        
        response_data = {
            "location": location_title,
            "recommendations": recommendations,
            "count": len(recommendations)
        }
        
        if accept_language:
            response_data = localize_weather_response(response_data, accept_language)
            
        return {
            "success": True,
            "message": "Farming recommendations retrieved successfully",
            "data": response_data
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in get_farming_recommendations for {location}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve recommendations: {str(e)}"
        )


@router.get("/health", status_code=status.HTTP_200_OK)
async def weather_health_check():
    """Weather module health check with detailed checks"""
    try:
        from app.database.mongodb import get_db
        db = get_db()
        
        # 1. Ping MongoDB
        db_status = "connected"
        try:
            db.client.admin.command('ping')
        except Exception as e:
            db_status = f"disconnected: {e}"
            
        # 2. Check WeatherAPI connectivity
        has_api_key = bool(settings.WEATHER_API_KEY and settings.WEATHER_API_KEY != "")
        api_status = "configured" if has_api_key else "not_configured_mock"
        
        collections_status = {
            "weather_forecasts": "weather_forecasts" in db.list_collection_names(),
            "weather_cache": "weather_cache" in db.list_collection_names(),
            "weather_notifications": "weather_notifications" in db.list_collection_names(),
            "weather_recommendations": "weather_recommendations" in db.list_collection_names()
        }
        
        forecast_count = weather_repository.forecast_collection.count_documents({}) if weather_repository.forecast_collection else 0
        cache_count = cache_repository.cache_collection.count_documents({}) if cache_repository.cache_collection else 0
        notification_count = weather_repository.notification_collection.count_documents({}) if weather_repository.notification_collection else 0
        rec_count = weather_repository.recommendations_collection.count_documents({}) if weather_repository.recommendations_collection else 0
        
        return {
            "success": True,
            "status": "healthy" if db_status == "connected" else "degraded",
            "data": {
                "mongodb": db_status,
                "weather_api": api_status,
                "collections": collections_status,
                "statistics": {
                    "permanent_forecast_count": forecast_count,
                    "cache_entries": cache_count,
                    "notifications_count": notification_count,
                    "recommendations_count": rec_count,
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