# app/models/crop_price_model.py
from pydantic import BaseModel, Field
from typing import List, Optional, Any
from datetime import datetime

class DistrictResponse(BaseModel):
    """Response model for districts list"""
    success: bool = True
    message: str = "Districts retrieved successfully"
    data: dict = Field(..., example={"districts": ["Ahmedabad", "Rajkot"]})
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Districts retrieved successfully",
                "data": {
                    "districts": ["Ahmedabad", "Anand", "Rajkot", "Surat", "Vadodara"]
                }
            }
        }

class CommodityResponse(BaseModel):
    """Response model for commodities list"""
    success: bool = True
    message: str = "Commodities retrieved successfully"
    data: dict = Field(..., example={"commodities": ["Cotton", "Groundnut"]})
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Commodities retrieved successfully",
                "data": {
                    "commodities": ["Cotton", "Groundnut", "Wheat", "Rice", "Tomato"]
                }
            }
        }

class MarketResponse(BaseModel):
    """Response model for markets list"""
    success: bool = True
    message: str = "Markets retrieved successfully"
    data: dict = Field(..., example={"markets": ["Rajkot APMC", "Gondal"]})
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Markets retrieved successfully",
                "data": {
                    "markets": ["Rajkot APMC", "Gondal", "Jetpur", "Jamnagar"]
                }
            }
        }

class CropPriceItem(BaseModel):
    """Individual crop price item"""
    arrival_date: str
    commodity: str
    district: str
    market: str
    min_price: float
    modal_price: float
    max_price: float
    variety: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "arrival_date": "04/06/2026",
                "commodity": "Groundnut",
                "district": "Rajkot",
                "market": "Rajkot APMC",
                "min_price": 6400,
                "modal_price": 7250,
                "max_price": 7875,
                "variety": "FAQ"
            }
        }

class CropPriceResponse(BaseModel):
    """Response model for crop prices list"""
    success: bool = True
    message: str = "Crop prices retrieved successfully"
    data: dict = Field(..., example={
        "total": 100,
        "page": 1,
        "limit": 20,
        "data": []
    })
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Crop prices retrieved successfully",
                "data": {
                    "total": 100,
                    "page": 1,
                    "limit": 20,
                    "data": [
                        {
                            "arrival_date": "04/06/2026",
                            "commodity": "Groundnut",
                            "district": "Rajkot",
                            "market": "Rajkot APMC",
                            "min_price": 6400,
                            "modal_price": 7250,
                            "max_price": 7875,
                            "variety": "FAQ"
                        }
                    ]
                }
            }
        }

class PriceHistoryItem(BaseModel):
    """Price history item for chart"""
    date: str
    modal_price: float
    
    class Config:
        json_schema_extra = {
            "example": {
                "date": "04/06/2026",
                "modal_price": 7250
            }
        }

class PriceHistoryResponse(BaseModel):
    """Response model for price history"""
    success: bool = True
    message: str = "Price history retrieved successfully"
    data: dict = Field(..., example={
        "commodity": "Groundnut",
        "district": "Rajkot",
        "history": []
    })
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Price history retrieved successfully",
                "data": {
                    "commodity": "Groundnut",
                    "district": "Rajkot",
                    "history": [
                        {"date": "01/06/2026", "modal_price": 7200},
                        {"date": "02/06/2026", "modal_price": 7225},
                        {"date": "03/06/2026", "modal_price": 7250}
                    ]
                }
            }
        }

class LatestPriceResponse(BaseModel):
    """Response model for latest prices"""
    success: bool = True
    message: str = "Latest prices retrieved successfully"
    data: dict = Field(..., example={"prices": []})
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Latest prices retrieved successfully",
                "data": {
                    "prices": [
                        {
                            "arrival_date": "04/06/2026",
                            "commodity": "Groundnut",
                            "district": "Rajkot",
                            "market": "Rajkot APMC",
                            "min_price": 6400,
                            "modal_price": 7250,
                            "max_price": 7875,
                            "variety": "FAQ"
                        }
                    ]
                }
            }
        }