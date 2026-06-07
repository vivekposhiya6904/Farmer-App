# app/routes/crop_price_routes.py
from fastapi import APIRouter, HTTPException, status, Query, Depends
from typing import Optional, List
from app.services.crop_price_query_service import crop_price_query_service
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