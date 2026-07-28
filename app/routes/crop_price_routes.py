# app/routes/crop_price_routes.py
from fastapi import APIRouter, HTTPException, status, Query, Depends, Path
from typing import Optional, List
from pydantic import BaseModel, Field
from app.services.crop_price_query_service import crop_price_query_service
from app.services.crop_intelligence_service import crop_intelligence_service
from app.utils.auth_middleware import get_current_user, JWTBearer
from app.models.crop_price_model import (
    DistrictResponse,
    CommodityResponse,
    MarketResponse,
    CropPriceResponse,
    PriceHistoryResponse,
    LatestPriceResponse,
    CropPriceItem,
    PriceHistoryItem
)
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/crops", tags=["Crop Prices"])

@router.get(
    "/districts",
    response_model=DistrictResponse,
    status_code=status.HTTP_200_OK,
    summary="Get all districts",
    description="Returns list of all districts in Gujarat with crop price data"
)
async def get_districts():
    """
    Get all districts:
    - Returns alphabetically sorted list of districts
    - Only districts with available data are included
    """
    try:
        districts = crop_price_query_service.get_all_districts()
        
        return DistrictResponse(
            success=True,
            message="Districts retrieved successfully",
            data={"districts": districts}
        )
    except Exception as e:
        logger.error(f"Error in get_districts: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve districts"
        )

@router.get(
    "/commodities",
    response_model=CommodityResponse,
    status_code=status.HTTP_200_OK,
    summary="Get all commodities",
    description="Returns list of all commodities available in Gujarat"
)
async def get_commodities():
    """
    Get all commodities:
    - Returns alphabetically sorted list of commodities
    - Only commodities with available data are included
    """
    try:
        commodities = crop_price_query_service.get_all_commodities()
        
        return CommodityResponse(
            success=True,
            message="Commodities retrieved successfully",
            data={"commodities": commodities}
        )
    except Exception as e:
        logger.error(f"Error in get_commodities: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve commodities"
        )

@router.get(
    "/markets/{district}",
    response_model=MarketResponse,
    status_code=status.HTTP_200_OK,
    summary="Get markets by district",
    description="Returns list of markets for a specific district"
)
async def get_markets_by_district(
    district: str,
    commodity: Optional[str] = Query(None, description="Filter markets by commodity")
):
    """
    Get markets for a district:
    - **district**: District name (required)
    - **commodity**: Optional commodity filter
    """
    try:
        markets = crop_price_query_service.get_markets_by_district(district)
        
        # If commodity is provided, further filter markets
        if commodity and markets:
            # Get all records for this district and commodity
            result = crop_price_query_service.search_crop_prices(
                district=district,
                commodity=commodity,
                limit=1000
            )
            # Extract unique markets from results
            filtered_markets = list(set([item.get("market") for item in result.get("data", []) if item.get("market")]))
            filtered_markets.sort()
            markets = filtered_markets if filtered_markets else markets
        
        return MarketResponse(
            success=True,
            message="Markets retrieved successfully",
            data={"markets": markets}
        )
    except Exception as e:
        logger.error(f"Error in get_markets_by_district: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve markets"
        )

@router.get(
    "/search",
    response_model=CropPriceResponse,
    status_code=status.HTTP_200_OK,
    summary="Search crop prices",
    description="Search crop prices with dynamic filters and pagination"
)
async def search_crop_prices(
    district: Optional[str] = Query(None, description="Filter by district"),
    commodity: Optional[str] = Query(None, description="Filter by commodity"),
    market: Optional[str] = Query(None, description="Filter by market"),
    variety: Optional[str] = Query(None, description="Filter by variety"),
    date: Optional[str] = Query(None, description="Filter by specific date (DD/MM/YYYY)"),
    page: int = Query(1, ge=1, description="Page number (starts from 1)"),
    limit: int = Query(20, ge=1, le=100, description="Items per page (max 100)")
):
    """
    Search crop prices with filters:
    - **district**: Filter by district name
    - **commodity**: Filter by commodity name
    - **market**: Filter by market name
    - **variety**: Filter by variety name
    - **date**: Filter by specific date (format: DD/MM/YYYY)
    - **page**: Page number for pagination
    - **limit**: Number of items per page (max 100)
    
    Supports single or multiple filters in any combination.
    """
    try:
        result = crop_price_query_service.search_crop_prices(
            district=district,
            commodity=commodity,
            market=market,
            variety=variety,
            date=date,
            page=page,
            limit=limit
        )
        
        return CropPriceResponse(
            success=True,
            message="Crop prices retrieved successfully",
            data=result
        )
    except Exception as e:
        logger.error(f"Error in search_crop_prices: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to search crop prices"
        )

@router.get(
    "/history",
    response_model=PriceHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get price history",
    description="Get historical price trend for a commodity in a district"
)
async def get_price_history(
    district: str = Query(..., description="District name (required)"),
    commodity: str = Query(..., description="Commodity name (required)"),
    days: int = Query(30, ge=1, le=365, description="Number of days to look back (1-365)")
):
    """
    Get price history for chart:
    - **district**: District name (required)
    - **commodity**: Commodity name (required)
    - **days**: Number of days of history (default: 30, max: 365)
    
    Returns historical modal prices sorted by date for plotting graphs.
    """
    try:
        history = crop_price_query_service.get_price_history(
            district=district,
            commodity=commodity,
            days=days
        )
        
        return PriceHistoryResponse(
            success=True,
            message="Price history retrieved successfully",
            data={
                "commodity": commodity,
                "district": district,
                "history": history
            }
        )
    except Exception as e:
        logger.error(f"Error in get_price_history: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve price history"
        )

@router.get(
    "/latest",
    response_model=LatestPriceResponse,
    status_code=status.HTTP_200_OK,
    summary="Get latest prices",
    description="Get latest available crop prices (most recent date)"
)
async def get_latest_prices(
    district: Optional[str] = Query(None, description="Filter by district"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of records to return")
):
    """
    Get latest crop prices:
    - **district**: Optional district filter
    - **limit**: Maximum records to return (default: 50, max: 200)
    
    Returns prices from the most recent date in the database.
    """
    try:
        latest_prices = crop_price_query_service.get_latest_crop_prices(
            district=district,
            limit=limit
        )
        
        return LatestPriceResponse(
            success=True,
            message="Latest prices retrieved successfully",
            data={"prices": latest_prices}
        )
    except Exception as e:
        logger.error(f"Error in get_latest_prices: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve latest prices"
        )

@router.get(
    "/filter-options",
    response_model=dict,
    status_code=status.HTTP_200_OK,
    summary="Get filter options",
    description="Get markets and varieties for cascading dropdowns"
)
async def get_filter_options(
    district: Optional[str] = Query(None, description="District for markets filter"),
    commodity: Optional[str] = Query(None, description="Commodity for varieties filter")
):
    """
    Get filter options for cascading dropdowns:
    - **district**: Get markets for this district
    - **commodity**: Get varieties for this commodity (optionally with district)
    """
    try:
        options = crop_price_query_service.get_filter_options(
            district=district,
            commodity=commodity
        )
        
        return {
            "success": True,
            "message": "Filter options retrieved successfully",
            "data": options
        }
    except Exception as e:
        logger.error(f"Error in get_filter_options: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve filter options"
        )

@router.get(
    "/varieties",
    response_model=dict,
    status_code=status.HTTP_200_OK,
    summary="Get varieties",
    description="Get varieties with optional filters"
)
async def get_varieties(
    commodity: Optional[str] = Query(None, description="Filter by commodity"),
    district: Optional[str] = Query(None, description="Filter by district")
):
    """
    Get varieties:
    - **commodity**: Optional commodity filter
    - **district**: Optional district filter
    """
    try:
        varieties = crop_price_query_service.get_all_varieties(
            commodity=commodity,
            district=district
        )
        
        return {
            "success": True,
            "message": "Varieties retrieved successfully",
            "data": {"varieties": varieties}
        }
    except Exception as e:
        logger.error(f"Error in get_varieties: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve varieties"
        )


@router.get("/top-markets", status_code=status.HTTP_200_OK)
async def get_top_markets(
    commodity: str = Query(..., description="Crop / Commodity name"),
    district: Optional[str] = Query(None, description="Optional District name filter")
):
    """Rank markets for a commodity based on pricing, trend stability, and arrival competition"""
    try:
        commodity = commodity.strip().title()
        if district:
            district = district.strip().title()
        
        markets = crop_intelligence_service.get_top_markets(commodity, district)
        return {
            "success": True,
            "message": f"Top markets for {commodity} retrieved successfully",
            "data": {
                "commodity": commodity,
                "district": district,
                "markets": markets
            }
        }
    except Exception as e:
        logger.error(f"Error in get_top_markets: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve top markets"
        )


@router.get("/insights", status_code=status.HTTP_200_OK)
async def get_crop_insights(
    commodity: str = Query(..., description="Crop / Commodity name"),
    district: str = Query(..., description="District name")
):
    """Get crop price trends, market stability metrics, best market choice, and selling recommendations"""
    try:
        commodity = commodity.strip().title()
        district = district.strip().title()
        
        insights = crop_intelligence_service.get_insights(commodity, district)
        return {
            "success": True,
            "message": f"Crop intelligence insights for {commodity} in {district} retrieved successfully",
            "data": insights
        }
    except Exception as e:
        logger.error(f"Error in get_crop_insights: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve crop insights"
        )


class SubscriptionRequest(BaseModel):
    commodity: str = Field(..., min_length=2, max_length=100)
    price_threshold: float = Field(..., gt=0.0)
    condition: str = Field(..., pattern="^(greater_than|less_than)$")
    market: Optional[str] = Field(None, min_length=2, max_length=100)


@router.post("/subscriptions", status_code=status.HTTP_201_CREATED, dependencies=[Depends(JWTBearer())])
async def create_subscription(
    sub_data: SubscriptionRequest,
    current_user: dict = Depends(get_current_user)
):
    """Subscribe to a price threshold alert for a commodity"""
    try:
        user_id = str(current_user.get("id") or current_user.get("_id"))
        subscription = crop_intelligence_service.add_subscription(
            user_id=user_id,
            commodity=sub_data.commodity,
            price_threshold=sub_data.price_threshold,
            condition=sub_data.condition,
            market=sub_data.market
        )
        return {
            "success": True,
            "message": "Alert subscription created successfully",
            "data": subscription
        }
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))
    except Exception as e:
        logger.error(f"Error in create_subscription: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create alert subscription"
        )


@router.get("/subscriptions", status_code=status.HTTP_200_OK, dependencies=[Depends(JWTBearer())])
async def get_subscriptions(
    current_user: dict = Depends(get_current_user)
):
    """Retrieve active alert subscriptions for the authenticated user"""
    try:
        user_id = str(current_user.get("id") or current_user.get("_id"))
        subs = crop_intelligence_service.get_subscriptions(user_id)
        return {
            "success": True,
            "message": "Alert subscriptions retrieved successfully",
            "data": subs
        }
    except Exception as e:
        logger.error(f"Error in get_subscriptions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve subscriptions"
        )


@router.delete("/subscriptions/{sub_id}", status_code=status.HTTP_200_OK, dependencies=[Depends(JWTBearer())])
async def delete_subscription(
    sub_id: str = Path(..., description="Alert Subscription ID"),
    current_user: dict = Depends(get_current_user)
):
    """Delete a user alert subscription"""
    try:
        user_id = str(current_user.get("id") or current_user.get("_id"))
        success = crop_intelligence_service.delete_subscription(user_id, sub_id)
        if not success:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found")
        return {
            "success": True,
            "message": "Alert subscription deleted successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in delete_subscription: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete subscription"
        )


class FavoriteRequest(BaseModel):
    commodity: str = Field(..., min_length=2, max_length=100)


@router.post("/favorites", status_code=status.HTTP_201_CREATED, dependencies=[Depends(JWTBearer())])
async def add_favorite(
    fav_data: FavoriteRequest,
    current_user: dict = Depends(get_current_user)
):
    """Save crop to user's favorites list"""
    try:
        user_id = str(current_user.get("id") or current_user.get("_id"))
        favorite = crop_intelligence_service.add_favorite(user_id, fav_data.commodity)
        return {
            "success": True,
            "message": f"Added {fav_data.commodity} to favorites",
            "data": favorite
        }
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err))
    except Exception as e:
        logger.error(f"Error in add_favorite: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to add favorite crop"
        )


@router.get("/favorites", status_code=status.HTTP_200_OK, dependencies=[Depends(JWTBearer())])
async def get_favorites(
    current_user: dict = Depends(get_current_user)
):
    """Retrieve favorite crops list for the user"""
    try:
        user_id = str(current_user.get("id") or current_user.get("_id"))
        favorites = crop_intelligence_service.get_favorites(user_id)
        return {
            "success": True,
            "message": "Favorite crops retrieved successfully",
            "data": favorites
        }
    except Exception as e:
        logger.error(f"Error in get_favorites: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve favorite crops"
        )


@router.delete("/favorites/{commodity}", status_code=status.HTTP_200_OK, dependencies=[Depends(JWTBearer())])
async def delete_favorite(
    commodity: str = Path(..., description="Crop / Commodity name"),
    current_user: dict = Depends(get_current_user)
):
    """Remove crop from user's favorites list"""
    try:
        user_id = str(current_user.get("id") or current_user.get("_id"))
        success = crop_intelligence_service.delete_favorite(user_id, commodity)
        if not success:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Favorite crop not found")
        return {
            "success": True,
            "message": f"Removed {commodity} from favorites"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in delete_favorite: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to remove favorite crop"
        )


@router.get("/alerts", status_code=status.HTTP_200_OK, dependencies=[Depends(JWTBearer())])
async def get_alerts(
    limit: int = Query(20, ge=1, le=100, description="Max alerts to return"),
    is_read: Optional[bool] = Query(None, description="Filter by read/unread status"),
    current_user: dict = Depends(get_current_user)
):
    """Get crop price threshold alerts generated for the user"""
    try:
        user_id = str(current_user.get("id") or current_user.get("_id"))
        alerts = crop_intelligence_service.get_alerts(user_id, limit, is_read)
        return {
            "success": True,
            "message": "Crop alerts retrieved successfully",
            "data": alerts
        }
    except Exception as e:
        logger.error(f"Error in get_alerts: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve alerts"
        )


@router.post("/alerts/{alert_id}/read", status_code=status.HTTP_200_OK, dependencies=[Depends(JWTBearer())])
async def mark_alert_read(
    alert_id: str = Path(..., description="Crop Alert ID"),
    current_user: dict = Depends(get_current_user)
):
    """Mark crop price alert as read"""
    try:
        user_id = str(current_user.get("id") or current_user.get("_id"))
        success = crop_intelligence_service.mark_alert_read(user_id, alert_id)
        if not success:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found or already read")
        return {
            "success": True,
            "message": "Alert marked as read successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in mark_alert_read: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to mark alert as read"
        )