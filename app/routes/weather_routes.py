# app/routes/weather_routes.py
from fastapi import APIRouter, HTTPException, status, Path, Query
from typing import Optional
import logging
from app.services.weather_service import weather_service
from app.repositories.weather_repository import weather_repository
from app.config.settings import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/weather", tags=["Weather"])


@router.get(
    "/live/{location}",
    status_code=status.HTTP_200_OK,
    summary="Get current weather",
    description="Get real-time current weather for any location (city or village)"
)
async def get_current_weather(
    location: str = Path(..., description="Location name (e.g., Rajkot, Balagam, Keshod)", min_length=2, max_length=100)
):
    """
    Get current weather:
    - **location**: Any valid location (city or village)
    
    Returns real-time weather data directly from WeatherAPI.
    """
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
            "data": weather_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in get_current_weather for {location}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve weather data: {str(e)}"
        )


@router.get(
    "/forecast/{location}",
    status_code=status.HTTP_200_OK,
    summary="Get weather forecast",
    description="Get 7-day weather forecast from database (no API call)"
)
async def get_forecast(
    location: str = Path(..., description="Location name", min_length=2, max_length=100),
    days: int = Query(7, ge=1, le=7, description="Number of forecast days (1-7)")
):
    """
    Get weather forecast:
    - **location**: Any valid location
    - **days**: Number of days (default: 7, max: 7)
    
    Returns forecast data from MongoDB. No external API call is made.
    """
    try:
        forecast_data = await weather_service.get_forecast_from_db(location, days)
        
        if not forecast_data:
            return {
                "success": True,
                "message": f"No forecast data available for {location}. Forecast will be generated soon.",
                "data": {
                    "location": location,
                    "forecast": [],
                    "last_updated": None
                }
            }
        
        # Get last updated time
        last_updated = None
        if forecast_data:
            last_updated = forecast_data[0].get("updated_at")
        
        return {
            "success": True,
            "message": "Forecast retrieved successfully",
            "data": {
                "location": location,
                "forecast": forecast_data,
                "last_updated": last_updated
            }
        }
        
    except Exception as e:
        logger.error(f"Error in get_forecast for {location}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve forecast: {str(e)}"
        )


@router.post(
    "/refresh/{location}",
    status_code=status.HTTP_200_OK,
    summary="Refresh forecast",
    description="Force refresh forecast for a location from WeatherAPI"
)
async def refresh_forecast(
    location: str = Path(..., description="Location name", min_length=2, max_length=100)
):
    """
    Refresh forecast:
    - **location**: Any valid location
    
    Fetches latest forecast from WeatherAPI and updates MongoDB.
    """
    try:
        saved_count = await weather_service.refresh_forecast(location)
        
        if saved_count == 0:
            return {
                "success": False,
                "message": f"Failed to refresh forecast for {location}. Please check the location name.",
                "data": {
                    "location": location,
                    "days_updated": 0
                }
            }
        
        return {
            "success": True,
            "message": f"Forecast refreshed successfully for {location}",
            "data": {
                "location": location,
                "days_updated": saved_count
            }
        }
        
    except Exception as e:
        logger.error(f"Error in refresh_forecast for {location}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to refresh forecast: {str(e)}"
        )


@router.get(
    "/alerts/{location}",
    status_code=status.HTTP_200_OK,
    summary="Get weather alerts",
    description="Get pending weather alerts for a location"
)
async def get_weather_alerts(
    location: str = Path(..., description="Location name", min_length=2, max_length=100)
):
    """
    Get weather alerts:
    - **location**: Location name
    
    Returns pending alerts (rain alerts) for the specified location.
    """
    try:
        alerts = weather_repository.get_unsent_notifications()
        location_alerts = [alert for alert in alerts if alert.get("location") == location]
        
        return {
            "success": True,
            "message": "Alerts retrieved successfully",
            "data": {
                "location": location,
                "alerts": location_alerts,
                "count": len(location_alerts)
            }
        }
        
    except Exception as e:
        logger.error(f"Error in get_weather_alerts for {location}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve alerts: {str(e)}"
        )


@router.get(
    "/locations/tracked",
    status_code=status.HTTP_200_OK,
    summary="Get tracked locations",
    description="Get list of locations that are automatically updated by scheduler"
)
async def get_tracked_locations():
    """
    Get tracked locations:
    Returns list of locations that the scheduler updates automatically.
    """
    return {
        "success": True,
        "message": "Tracked locations retrieved successfully",
        "data": {
            "locations": settings.TRACKED_LOCATIONS,
            "count": len(settings.TRACKED_LOCATIONS),
            "update_interval_hours": settings.WEATHER_UPDATE_HOURS
        }
    }