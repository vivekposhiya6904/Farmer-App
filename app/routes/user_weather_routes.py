# app/routes/user_weather_routes.py
import logging
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, Query, Path, Request, Header
from app.utils.localization import localize_weather_response
from app.utils.auth_middleware import JWTBearer, get_current_user
from app.repositories.weather_repository import weather_repository
from app.services.weather_service import weather_service
from app.services.weather_intelligence_service import WeatherRiskService
from app.services.weather_summary_engine import WeatherSummaryEngine

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/weather", tags=["User Weather Personalization"])

# --- Pydantic Models ---

class GPSCoordinates(BaseModel):
    latitude: float = Field(..., description="Latitude of the location")
    longitude: float = Field(..., description="Longitude of the location")

class WeatherPreferencesCreate(BaseModel):
    preferred_language: str = Field("en", description="Preferred language (en/hi/gu)")
    default_location: str = Field(..., description="Default location name")
    district: str = Field(..., description="Default location district")
    village: Optional[str] = Field(None, description="Default location village")
    gps_coordinates: GPSCoordinates = Field(..., description="GPS coordinates")
    temperature_unit: str = Field("C", description="Temperature unit (C/F)")
    notification_enabled: bool = Field(True, description="Enable notifications")
    preferred_notification_time: str = Field("08:00", description="Preferred notification time in HH:MM format")

class WeatherPreferencesUpdate(BaseModel):
    preferred_language: Optional[str] = None
    default_location: Optional[str] = None
    district: Optional[str] = None
    village: Optional[str] = None
    gps_coordinates: Optional[GPSCoordinates] = None
    temperature_unit: Optional[str] = None
    notification_enabled: Optional[bool] = None
    preferred_notification_time: Optional[str] = None

class SavedLocationCreate(BaseModel):
    location_name: str = Field(..., description="Name of the location")
    latitude: float = Field(..., description="Latitude coordinate")
    longitude: float = Field(..., description="Longitude coordinate")
    district: str = Field(..., description="District name")
    state: str = Field(..., description="State name")
    country: str = Field("India", description="Country name")
    nickname: str = Field(..., description="Custom name for the location (e.g. Home, Farm)")
    is_default: bool = Field(False, description="Set this location as the default")

class SavedLocationUpdate(BaseModel):
    location_name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    district: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    nickname: Optional[str] = None
    is_default: Optional[bool] = None

# --- Helper functions ---

def calculate_next_rain_time(forecast_list: List[Dict[str, Any]]) -> str:
    """Finds the first hour/period with rain expected in the forecast list."""
    if not forecast_list:
        return "No rain expected in the next 7 days"
        
    for day in forecast_list:
        date_str = day.get("forecast_date")
        periods = day.get("periods", {})
        
        for period_name in ["morning", "afternoon", "evening", "night"]:
            p_data = periods.get(period_name, {})
            rain_chance = p_data.get("rain", 0)
            cond = str(p_data.get("condition", "")).lower()
            if rain_chance >= 50 or "rain" in cond or "shower" in cond:
                return f"Expected on {date_str} during the {period_name}"
                
    return "No rain expected in the next 7 days"

# --- Feature 1: Weather Preferences ---

@router.post(
    "/preferences",
    status_code=status.HTTP_201_CREATED,
    summary="Create weather preferences",
    dependencies=[Depends(JWTBearer())]
)
async def create_weather_preferences(
    prefs: WeatherPreferencesCreate,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    logger.info(f"Preference Update: Creating weather preferences for user {user_id}")
    
    prefs_dict = prefs.dict()
    # Format coordinates
    prefs_dict["gps_coordinates"] = prefs.gps_coordinates.dict()
    
    success = weather_repository.save_preferences(user_id, prefs_dict)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save weather preferences"
        )
        
    return {
        "success": True,
        "message": "Weather preferences created successfully",
        "data": prefs_dict
    }

@router.get(
    "/preferences",
    status_code=status.HTTP_200_OK,
    summary="Get weather preferences",
    dependencies=[Depends(JWTBearer())]
)
async def get_weather_preferences(
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    prefs = weather_repository.get_preferences(user_id)
    if not prefs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Weather preferences not found. Please create preferences first."
        )
        
    return {
        "success": True,
        "message": "Weather preferences retrieved successfully",
        "data": prefs
    }

@router.put(
    "/preferences",
    status_code=status.HTTP_200_OK,
    summary="Update weather preferences",
    dependencies=[Depends(JWTBearer())]
)
async def update_weather_preferences(
    prefs: WeatherPreferencesUpdate,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    logger.info(f"Preference Update: Updating weather preferences for user {user_id}")
    
    existing = weather_repository.get_preferences(user_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Weather preferences not found. Please create preferences first."
        )
        
    update_data = {}
    for k, v in prefs.dict().items():
        if v is not None:
            if k == "gps_coordinates":
                update_data[k] = v.dict()
            else:
                update_data[k] = v
                
    success = weather_repository.save_preferences(user_id, {**existing, **update_data})
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update weather preferences"
        )
        
    updated_prefs = weather_repository.get_preferences(user_id)
    return {
        "success": True,
        "message": "Weather preferences updated successfully",
        "data": updated_prefs
    }

# --- Feature 2: Multiple Saved Locations ---

@router.post(
    "/locations",
    status_code=status.HTTP_201_CREATED,
    summary="Save a new location",
    dependencies=[Depends(JWTBearer())]
)
async def add_saved_location(
    loc: SavedLocationCreate,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    logger.info(f"Location Changes: User {user_id} adding location {loc.location_name}")
    
    # Check nickname collision
    existing = weather_repository.get_saved_locations(user_id)
    if any(l.get("nickname").lower() == loc.nickname.lower() for l in existing):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A saved location with nickname '{loc.nickname}' already exists."
        )
        
    location_id = str(uuid.uuid4())
    loc_dict = loc.dict()
    loc_dict["location_id"] = location_id
    
    success = weather_repository.add_saved_location(user_id, loc_dict)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save location"
        )
        
    return {
        "success": True,
        "message": "Location saved successfully",
        "data": loc_dict
    }

@router.get(
    "/locations",
    status_code=status.HTTP_200_OK,
    summary="Get saved locations",
    dependencies=[Depends(JWTBearer())]
)
async def list_saved_locations(
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    locs = weather_repository.get_saved_locations(user_id)
    return {
        "success": True,
        "message": "Saved locations retrieved successfully",
        "data": locs
    }

@router.put(
    "/locations/{location_id}",
    status_code=status.HTTP_200_OK,
    summary="Update a saved location",
    dependencies=[Depends(JWTBearer())]
)
async def update_saved_location(
    location_id: str,
    loc: SavedLocationUpdate,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    logger.info(f"Location Changes: User {user_id} updating location {location_id}")
    
    existing = weather_repository.get_saved_location(user_id, location_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved location not found or access denied."
        )
        
    update_data = {k: v for k, v in loc.dict().items() if v is not None}
    success = weather_repository.update_saved_location(user_id, location_id, update_data)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update saved location"
        )
        
    updated = weather_repository.get_saved_location(user_id, location_id)
    return {
        "success": True,
        "message": "Saved location updated successfully",
        "data": updated
    }

@router.delete(
    "/locations/{location_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a saved location",
    dependencies=[Depends(JWTBearer())]
)
async def delete_saved_location(
    location_id: str,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    logger.info(f"Location Changes: User {user_id} deleting location {location_id}")
    
    existing = weather_repository.get_saved_location(user_id, location_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved location not found or access denied."
        )
        
    success = weather_repository.delete_saved_location(user_id, location_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete saved location"
        )
        
    return {
        "success": True,
        "message": "Saved location deleted successfully"
    }

@router.post(
    "/locations/{location_id}/default",
    status_code=status.HTTP_200_OK,
    summary="Set location as default",
    dependencies=[Depends(JWTBearer())]
)
async def set_default_location(
    location_id: str,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    logger.info(f"Location Changes: User {user_id} setting location {location_id} as default")
    
    existing = weather_repository.get_saved_location(user_id, location_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved location not found or access denied."
        )
        
    success = weather_repository.set_default_location(user_id, location_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to set location as default"
        )
        
    return {
        "success": True,
        "message": "Default location set successfully"
    }

# --- Feature 3: Personalized Weather Dashboard ---

@router.get(
    "/dashboard",
    status_code=status.HTTP_200_OK,
    summary="Get personalized weather dashboard",
    dependencies=[Depends(JWTBearer())]
)
async def get_personalized_dashboard(
    current_user: dict = Depends(get_current_user),
    accept_language: Optional[str] = Header(None, alias="Accept-Language")
):
    user_id = str(current_user.get("_id"))
    
    # Get user preferences for preferred language fallback
    prefs = weather_repository.get_preferences(user_id)
    lang = "en"
    if accept_language:
        lang = accept_language
    elif prefs and prefs.get("preferred_language"):
        lang = prefs.get("preferred_language")
        
    # Get user default location
    loc_doc = None
    saved_locs = weather_repository.get_saved_locations(user_id)
    for loc in saved_locs:
        if loc.get("is_default", False):
            loc_doc = loc
            break
            
    if not loc_doc and saved_locs:
        loc_doc = saved_locs[0]
        
    if not loc_doc:
        # Check preferences
        if prefs and prefs.get("default_location"):
            loc_doc = {
                "location_name": prefs.get("default_location"),
                "district": prefs.get("district"),
                "latitude": prefs.get("gps_coordinates", {}).get("latitude", 0.0),
                "longitude": prefs.get("gps_coordinates", {}).get("longitude", 0.0),
                "nickname": "Default Preferences Location"
            }
            
    if not loc_doc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No saved locations or weather preferences found. Please configure them first."
        )
        
    location_name = loc_doc["location_name"]
    nickname = loc_doc.get("nickname", location_name)
    
    try:
        # Fetch current and forecast
        current = await weather_service.get_current_weather(location_name)
        forecast_res = await weather_service.get_forecast_with_cache(location_name, 7)
        if forecast_res.get("source") == "error":
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to fetch forecast for location: {location_name}"
            )
            
        forecast_list = forecast_res.get("forecast", [])
        if not forecast_list:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No forecast data returned for location: {location_name}"
            )
            
        today_forecast = forecast_list[0]
        
        # Risk score calculation
        risk_data = WeatherRiskService.calculate_risk_score(today_forecast)
        
        # Today's alerts and advisories
        alerts = weather_repository.get_notifications_by_location(location_name)
        advisories = weather_repository.get_advisories(location_name)
        
        # Self-healing inline generator if empty
        if not alerts and not advisories:
            try:
                weather_service.trigger_weather_intelligence(location_name, forecast_list)
                alerts = weather_repository.get_notifications_by_location(location_name)
                advisories = weather_repository.get_advisories(location_name)
            except Exception as e_intel:
                logger.error(f"Failed to trigger weather intelligence inline: {e_intel}")
                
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
            
        # Astronomy
        sunrise = today_forecast.get("sunrise", "06:00 AM")
        sunset = today_forecast.get("sunset", "07:00 PM")
        
        # Summary
        summary_text = WeatherSummaryEngine.get_or_create_daily_summary(location_name, today_forecast)
        
        # Next rain time
        next_rain = calculate_next_rain_time(forecast_list)
        
        response_data = {
            "current_weather": current,
            "forecast": forecast_list,
            "today_alerts": formatted_alerts,
            "today_advisories": advisories,
            "risk_score": risk_data,
            "weather_summary": summary_text,
            "next_rain_time": next_rain,
            "sunrise": sunrise,
            "sunset": sunset,
            "location_details": {
                "location_name": location_name,
                "nickname": nickname,
                "district": loc_doc.get("district"),
                "state": loc_doc.get("state", "Gujarat"),
                "country": loc_doc.get("country", "India"),
                "latitude": loc_doc.get("latitude"),
                "longitude": loc_doc.get("longitude")
            }
        }
        
        if lang != "en":
            response_data = localize_weather_response(response_data, lang)
            
        return {
            "success": True,
            "message": "Personalized weather dashboard retrieved successfully",
            "data": response_data
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error compiling weather dashboard for {location_name}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compile dashboard: {str(e)}"
        )

# --- Feature 6: Notification History ---

@router.get(
    "/notifications",
    status_code=status.HTTP_200_OK,
    summary="Get notification history",
    dependencies=[Depends(JWTBearer())]
)
async def get_notification_history(
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    history = weather_repository.get_notification_history(user_id)
    return {
        "success": True,
        "message": "Notification history retrieved successfully",
        "data": history
    }

@router.get(
    "/notifications/{notification_id}",
    status_code=status.HTTP_200_OK,
    summary="Get notification details",
    dependencies=[Depends(JWTBearer())]
)
async def get_notification_details(
    notification_id: str,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    notif = weather_repository.get_notification_by_id(user_id, notification_id)
    if not notif:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found or access denied."
        )
        
    return {
        "success": True,
        "message": "Notification details retrieved successfully",
        "data": notif
    }

@router.delete(
    "/notifications/{notification_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a notification history item",
    dependencies=[Depends(JWTBearer())]
)
async def delete_notification(
    notification_id: str,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    logger.info(f"Notification Creation: User {user_id} deleting notification {notification_id} from history")
    
    existing = weather_repository.get_notification_by_id(user_id, notification_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found or access denied."
        )
        
    success = weather_repository.delete_notification_history_item(user_id, notification_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete notification history item"
        )
        
    return {
        "success": True,
        "message": "Notification deleted successfully"
    }
