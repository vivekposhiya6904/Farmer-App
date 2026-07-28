# app/routes/crop_advisory_routes.py
import logging
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, Query, Path

from app.utils.auth_middleware import JWTBearer, get_current_user
from app.repositories.weather_repository import weather_repository
from app.services.weather_service import weather_service
from app.services.weather_intelligence_service import WeatherRiskService
from app.services.crop_rule_engine import CropRuleEngine

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/weather", tags=["Crop Advisory & Profile"])

# --- Pydantic Models ---

class UserCropCreate(BaseModel):
    crop_name: str = Field(..., description="Name of the crop (e.g., cotton, groundnut, rice, wheat, maize, bajra, vegetables)")
    season: str = Field(..., description="Crop growing season (e.g., Kharif, Rabi, Zaid)")
    area: float = Field(..., description="Crop area in acres or hectares")
    village: str = Field(..., description="Village where the crop is grown")
    district: str = Field(..., description="District where the crop is grown")
    growth_stage: str = Field("any", description="Optional growth stage framework (e.g. vegetative, flowering, maturity)")

class UserCropUpdate(BaseModel):
    crop_name: Optional[str] = None
    season: Optional[str] = None
    area: Optional[float] = None
    village: Optional[str] = None
    district: Optional[str] = None
    growth_stage: Optional[str] = None

# --- Feature 1: User Crop Profile Management ---

@router.post(
    "/crops",
    status_code=status.HTTP_201_CREATED,
    summary="Save a new crop to user profile",
    dependencies=[Depends(JWTBearer())]
)
async def add_user_crop(
    crop: UserCropCreate,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    logger.info(f"Crop Advisory Generation: User {user_id} adding crop {crop.crop_name}")
    
    # Check duplicate crop in same season
    existing = weather_repository.get_user_crops(user_id)
    if any(c.get("crop_name").lower() == crop.crop_name.lower() and c.get("season").lower() == crop.season.lower() for c in existing):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Crop '{crop.crop_name}' is already configured for the '{crop.season}' season."
        )
        
    crop_id = str(uuid.uuid4())
    crop_dict = crop.dict()
    crop_dict["crop_id"] = crop_id
    
    success = weather_repository.add_user_crop(user_id, crop_dict)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save crop profile details"
        )
        
    return {
        "success": True,
        "message": "Crop saved successfully to profile",
        "data": crop_dict
    }

@router.get(
    "/crops",
    status_code=status.HTTP_200_OK,
    summary="Get user saved crops",
    dependencies=[Depends(JWTBearer())]
)
async def list_user_crops(
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    crops = weather_repository.get_user_crops(user_id)
    return {
        "success": True,
        "message": "User crops retrieved successfully",
        "data": crops
    }

@router.put(
    "/crops/{crop_id}",
    status_code=status.HTTP_200_OK,
    summary="Update user saved crop details",
    dependencies=[Depends(JWTBearer())]
)
async def update_user_crop(
    crop_id: str,
    crop_update: UserCropUpdate,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    logger.info(f"Crop Advisory Generation: User {user_id} updating crop {crop_id}")
    
    existing = weather_repository.get_user_crop_by_id(user_id, crop_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved crop not found or access denied."
        )
        
    update_data = {k: v for k, v in crop_update.dict().items() if v is not None}
    success = weather_repository.update_user_crop(user_id, crop_id, update_data)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update crop details"
        )
        
    updated = weather_repository.get_user_crop_by_id(user_id, crop_id)
    return {
        "success": True,
        "message": "Crop profile details updated successfully",
        "data": updated
    }

@router.delete(
    "/crops/{crop_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete crop from profile",
    dependencies=[Depends(JWTBearer())]
)
async def delete_user_crop(
    crop_id: str,
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    logger.info(f"Crop Advisory Generation: User {user_id} deleting crop {crop_id}")
    
    existing = weather_repository.get_user_crop_by_id(user_id, crop_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved crop not found or access denied."
        )
        
    success = weather_repository.delete_user_crop(user_id, crop_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete crop details"
        )
        
    return {
        "success": True,
        "message": "Crop successfully deleted from profile"
    }

# --- Feature 4: Weather + Crop Insights API ---

@router.get(
    "/crop-insights",
    status_code=status.HTTP_200_OK,
    summary="Get combined weather and crop specific insights",
    dependencies=[Depends(JWTBearer())]
)
async def get_weather_crop_insights(
    current_user: dict = Depends(get_current_user)
):
    user_id = str(current_user.get("_id"))
    
    # 1. Resolve user location
    loc_doc = None
    saved_locs = weather_repository.get_saved_locations(user_id)
    for loc in saved_locs:
        if loc.get("is_default", False):
            loc_doc = loc
            break
    if not loc_doc and saved_locs:
        loc_doc = saved_locs[0]
    if not loc_doc:
        prefs = weather_repository.get_preferences(user_id)
        if prefs and prefs.get("default_location"):
            loc_doc = {
                "location_name": prefs.get("default_location"),
                "district": prefs.get("district")
            }
            
    if not loc_doc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No saved locations or weather preferences found. Please configure a default location first."
        )
        
    location_name = loc_doc["location_name"]
    
    # 2. Get user saved crops to filter crop-specific advisories
    user_crops = weather_repository.get_user_crops(user_id)
    crop_types = [c.get("crop_name").lower() for c in user_crops]
    user_crops_stages = {c.get("crop_name").lower(): c.get("growth_stage", "any") for c in user_crops}
    
    try:
        # Fetch current and forecast
        current = await weather_service.get_current_weather(location_name)
        forecast_res = await weather_service.get_forecast_with_cache(location_name, 7)
        if forecast_res.get("source") == "error" or not forecast_res.get("forecast"):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to fetch forecast for: {location_name}"
            )
            
        forecast_list = forecast_res.get("forecast")
        today_forecast = forecast_list[0]
        
        # Risk score today
        risk_data = WeatherRiskService.calculate_risk_score(today_forecast)
        
        # Alerts
        alerts = weather_repository.get_notifications_by_location(location_name)
        
        # Crop advisories (from CropRuleEngine collection)
        # Self-healing check: if collection contains nothing for this location, trigger rules pipeline inline
        advisories = weather_repository.get_crop_advisories_by_location(location_name, crop_types if crop_types else None)
        if not advisories and crop_types:
            logger.info("Crop-insights: Advisories empty in DB, triggering rules engine inline")
            CropRuleEngine.run_rules(location_name, forecast_list, user_crops_stages=user_crops_stages)
            advisories = weather_repository.get_crop_advisories_by_location(location_name, crop_types)
            
        # Recommended farming actions (generic recommendations from rule engine/crop framework)
        generic_recommendations = weather_repository.get_recommendations(location_name)
        
        # Best & Worst Farming Windows based on 7-day risk scores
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
                "condition": day.get("condition")
            }
            if day_score < min_score:
                min_score = day_score
                best_day = day_info
            if day_score > max_score:
                max_score = day_score
                worst_day = day_info
                
        return {
            "success": True,
            "message": "Weather and crop insights retrieved successfully",
            "data": {
                "location": location_name,
                "current_weather": current,
                "risk_score": risk_data,
                "crop_advisories": advisories,
                "alerts": alerts,
                "recommended_actions": generic_recommendations,
                "best_farming_time": best_day,
                "worst_farming_time": worst_day
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching weather crop insights for {location_name}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch crop insights: {str(e)}"
        )
