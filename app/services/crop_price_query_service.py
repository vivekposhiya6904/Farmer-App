# app/services/crop_price_query_service.py
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
import logging
from app.database.mongodb import get_db

logger = logging.getLogger(__name__)

class CropPriceQueryService:
    """Service class for querying crop price data"""
    
    def __init__(self):
        self.collection = None
    
    def _ensure_collection(self):
        """Ensure database connection and collection is available"""
        try:
            if self.collection is None:
                db = get_db()
                self.collection = db["crop_prices"]
            return True
        except Exception as e:
            logger.error(f"Failed to get collection: {e}")
            return False
    
    def get_all_districts(self) -> List[str]:
        """
        Get all distinct districts from Gujarat
        
        Returns:
            List of district names sorted alphabetically
        """
        try:
            if not self._ensure_collection():
                return []
            
            districts = self.collection.distinct("district", {"state": "Gujarat"})
            districts.sort()
            logger.info(f"Retrieved {len(districts)} districts")
            return districts
        except Exception as e:
            logger.error(f"Error getting districts: {e}")
            return []
    
    def get_all_commodities(self) -> List[str]:
        """
        Get all distinct commodities
        
        Returns:
            List of commodity names sorted alphabetically
        """
        try:
            if not self._ensure_collection():
                return []
            
            commodities = self.collection.distinct("commodity", {"state": "Gujarat"})
            commodities.sort()
            logger.info(f"Retrieved {len(commodities)} commodities")
            return commodities
        except Exception as e:
            logger.error(f"Error getting commodities: {e}")
            return []
    
    def get_markets_by_district(self, district: str) -> List[str]:
        """
        Get all distinct markets for a specific district
        
        Args:
            district: District name
            
        Returns:
            List of market names sorted alphabetically
        """
        try:
            if not self._ensure_collection():
                return []
            
            query = {"district": district, "state": "Gujarat"}
            markets = self.collection.distinct("market", query)
            markets.sort()
            logger.info(f"Retrieved {len(markets)} markets for district: {district}")
            return markets
        except Exception as e:
            logger.error(f"Error getting markets for district {district}: {e}")
            return []
    
    def get_all_varieties(self, commodity: str = None, district: str = None) -> List[str]:
        """
        Get all distinct varieties (with optional filters)
        
        Args:
            commodity: Optional commodity filter
            district: Optional district filter
            
        Returns:
            List of variety names sorted alphabetically
        """
        try:
            if not self._ensure_collection():
                return []
            
            query = {"state": "Gujarat"}
            if commodity:
                query["commodity"] = commodity
            if district:
                query["district"] = district
            
            varieties = self.collection.distinct("variety", query)
            varieties.sort()
            return varieties
        except Exception as e:
            logger.error(f"Error getting varieties: {e}")
            return []
    
    def search_crop_prices(
        self,
        district: Optional[str] = None,
        commodity: Optional[str] = None,
        market: Optional[str] = None,
        variety: Optional[str] = None,
        date: Optional[str] = None,
        page: int = 1,
        limit: int = 20
    ) -> Dict[str, Any]:
        """
        Search crop prices with dynamic filters and pagination
        
        Args:
            district: District name filter
            commodity: Commodity name filter
            market: Market name filter
            variety: Variety name filter
            date: Specific date filter (format: DD/MM/YYYY)
            page: Page number (1-indexed)
            limit: Items per page (max 100)
            
        Returns:
            Dictionary with total, page, limit, and data
        """
        try:
            if not self._ensure_collection():
                return {
                    "total": 0,
                    "page": page,
                    "limit": limit,
                    "data": []
                }
            
            # Build query
            query = {"state": "Gujarat"}
            
            if district:
                query["district"] = district
            if commodity:
                query["commodity"] = commodity
            if market:
                query["market"] = market
            if variety:
                query["variety"] = variety
            if date:
                query["arrival_date"] = date
            
            # Calculate skip
            skip = (page - 1) * limit
            
            # Get total count
            total = self.collection.count_documents(query)
            
            # Get paginated results
            cursor = self.collection.find(
                query,
                {
                    "_id": 0,
                    "arrival_date": 1,
                    "commodity": 1,
                    "district": 1,
                    "market": 1,
                    "min_price": 1,
                    "modal_price": 1,
                    "max_price": 1,
                    "variety": 1
                }
            ).sort("arrival_date", -1).skip(skip).limit(limit)
            
            data = list(cursor)
            
            logger.info(f"Search query returned {total} results (page: {page}, limit: {limit})")
            
            return {
                "total": total,
                "page": page,
                "limit": limit,
                "data": data
            }
            
        except Exception as e:
            logger.error(f"Error searching crop prices: {e}")
            return {
                "total": 0,
                "page": page,
                "limit": limit,
                "data": []
            }
    
    def get_price_history(
        self,
        district: str,
        commodity: str,
        days: int = 30
    ) -> List[Dict[str, Any]]:
        """
        Get price history for specific district and commodity
        
        Args:
            district: District name
            commodity: Commodity name
            days: Number of days to look back (default: 30)
            
        Returns:
            List of price history entries sorted by date ascending
        """
        try:
            if not self._ensure_collection():
                return []
            
            # Calculate date range
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)
            
            # Query for the specified district and commodity
            query = {
                "district": district,
                "commodity": commodity,
                "state": "Gujarat"
            }
            
            # Get all distinct dates for this query
            cursor = self.collection.find(
                query,
                {
                    "_id": 0,
                    "arrival_date": 1,
                    "modal_price": 1
                }
            ).sort("arrival_date", 1)  # Ascending order for history
            
            # Process results to get latest price per date
            price_map = {}
            for doc in cursor:
                date_str = doc.get("arrival_date")
                modal_price = doc.get("modal_price")
                if date_str and modal_price:
                    price_map[date_str] = modal_price
            
            # Convert to list and sort by date
            history = [
                {"date": date, "modal_price": price}
                for date, price in price_map.items()
            ]
            
            # Sort by date (oldest to newest for chart)
            history.sort(key=lambda x: datetime.strptime(x["date"], "%d/%m/%Y"))
            
            # Limit to last N days
            if len(history) > days:
                history = history[-days:]
            
            logger.info(f"Retrieved {len(history)} price history records for {commodity} in {district}")
            return history
            
        except Exception as e:
            logger.error(f"Error getting price history: {e}")
            return []
    
    def get_latest_crop_prices(
        self,
        district: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Get latest crop prices (most recent date)
        
        Args:
            district: Optional district filter
            limit: Maximum number of records to return
            
        Returns:
            List of latest crop prices
        """
        try:
            if not self._ensure_collection():
                return []
            
            # Get distinct dates and sort chronologically to find the latest
            dates = self.collection.distinct("arrival_date")
            if not dates:
                return []
                
            parsed_dates = []
            for d in dates:
                try:
                    parsed_dates.append((datetime.strptime(d, "%d/%m/%Y"), d))
                except ValueError:
                    continue
            
            if not parsed_dates:
                return []
                
            parsed_dates.sort(key=lambda x: x[0])
            latest_date = parsed_dates[-1][1]
            
            # Build query
            query = {
                "arrival_date": latest_date,
                "state": "Gujarat"
            }
            
            if district:
                query["district"] = district
            
            # Get latest prices
            cursor = self.collection.find(
                query,
                {
                    "_id": 0,
                    "arrival_date": 1,
                    "commodity": 1,
                    "district": 1,
                    "market": 1,
                    "min_price": 1,
                    "modal_price": 1,
                    "max_price": 1,
                    "variety": 1
                }
            ).limit(limit)
            
            data = list(cursor)
            logger.info(f"Retrieved {len(data)} latest crop prices for date: {latest_date}")
            
            return data
            
        except Exception as e:
            logger.error(f"Error getting latest crop prices: {e}")
            return []
    
    def get_filter_options(
        self,
        district: Optional[str] = None,
        commodity: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get filter options for cascading dropdowns
        
        Args:
            district: Selected district (for markets filter)
            commodity: Selected commodity (for varieties filter)
            
        Returns:
            Dictionary with markets and varieties
        """
        try:
            result = {}
            
            if district:
                result["markets"] = self.get_markets_by_district(district)
            
            if commodity:
                result["varieties"] = self.get_all_varieties(commodity=commodity, district=district)
            
            return result
            
        except Exception as e:
            logger.error(f"Error getting filter options: {e}")
            return {}

# Create lazy-loaded singleton instance (no database connection at startup)
crop_price_query_service = CropPriceQueryService()