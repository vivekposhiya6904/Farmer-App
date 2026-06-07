# backend/services/crop_price_service.py
"""
Crop Price Service - Production Ready
Handles fetching, storing, and managing crop price data from Government API
Maintains exactly 90 days of Gujarat crop price data
"""

from datetime import datetime, timedelta
import requests
import time
import logging
from typing import List, Dict, Optional, Set, Tuple, Any
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from threading import Lock
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants
API_KEY = "579b464db66ec23bdd00000190b9bb7840764e0d694dc78cfd640239"
BASE_URL = "https://api.data.gov.in/resource/35985678-0d79-46b4-9ed6-6f13308a1d24"
TARGET_DAYS = 90
MAX_RETRIES = 3
REQUEST_TIMEOUT = 45
PAGE_LIMIT = 500

# Thread lock for database operations
db_lock = Lock()


class DatabaseManager:
    """Manages MongoDB connection with automatic reconnection"""
    
    def __init__(self):
        self._db = None
        self._client = None
        self._is_connected = False
        
    def get_collection(self):
        """Get crop_prices collection with automatic reconnection"""
        from app.database.mongodb import db as mongo_db
        
        # If database is already connected, use it
        if mongo_db is not None:
            try:
                return mongo_db["crop_prices"]
            except Exception as e:
                logger.error(f"Error accessing collection: {e}")
                
        # Try to establish new connection
        return self._reconnect()
    
    def _reconnect(self):
        """Attempt to reconnect to MongoDB"""
        try:
            from app.database.mongodb import connect_to_mongo, db as mongo_db
            
            with db_lock:
                if mongo_db is not None:
                    return mongo_db["crop_prices"]
                
                logger.warning("MongoDB not connected. Attempting to reconnect...")
                connect_to_mongo()
                
                from app.database.mongodb import db as mongo_db_reconnected
                if mongo_db_reconnected is not None:
                    logger.info("MongoDB reconnected successfully")
                    return mongo_db_reconnected["crop_prices"]
                else:
                    raise Exception("Failed to reconnect to MongoDB")
                    
        except Exception as e:
            logger.error(f"Failed to reconnect to MongoDB: {e}")
            raise Exception("Database not available. Please check MongoDB connection.")
    
    def is_connected(self) -> bool:
        """Check if database is connected"""
        from app.database.mongodb import db as mongo_db
        return mongo_db is not None


class APIClient:
    """Handles API requests with retry logic and session management"""
    
    def __init__(self):
        self.session = self._create_session()
    
    def _create_session(self) -> requests.Session:
        """Create requests session with retry strategy"""
        session = requests.Session()
        
        retry_strategy = Retry(
            total=MAX_RETRIES,
            backoff_factor=2,
            status_forcelist=[408, 429, 500, 502, 503, 504],
            allowed_methods=["GET"]
        )
        
        adapter = HTTPAdapter(
            max_retries=retry_strategy,
            pool_connections=10,
            pool_maxsize=20
        )
        
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        # Browser headers to avoid blocking
        session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
            "Cache-Control": "no-cache"
        })
        
        return session
    
    def get_latest_api_date(self) -> Optional[str]:
        """Get the latest available date from API (any state)"""
        params = {
            "api-key": API_KEY,
            "format": "json",
            "limit": 1,
            "sort[Arrival_Date]": "desc"
        }
        
        for attempt in range(MAX_RETRIES):
            try:
                logger.info(f"Fetching latest API date (attempt {attempt + 1}/{MAX_RETRIES})")
                response = self.session.get(BASE_URL, params=params, timeout=30)
                
                if response.status_code == 200:
                    data = response.json()
                    records = data.get("records", [])
                    if records:
                        latest_date = records[0].get("Arrival_Date")
                        logger.info(f"Latest date in API: {latest_date}")
                        return latest_date
                else:
                    logger.warning(f"API returned status {response.status_code}")
                    
            except requests.exceptions.Timeout:
                logger.warning(f"Timeout on attempt {attempt + 1}")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(3)
            except Exception as e:
                logger.error(f"Error fetching latest API date: {e}")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(3)
        
        logger.error("Failed to fetch latest API date after all retries")
        return None
    
    def get_latest_gujarat_date(self) -> Optional[str]:
        """Get the latest date that actually has Gujarat data"""
        params = {
            "api-key": API_KEY,
            "format": "json",
            "limit": 1,
            "filters[State]": "Gujarat",
            "sort[Arrival_Date]": "desc"
        }
        
        for attempt in range(MAX_RETRIES):
            try:
                logger.info(f"Fetching latest Gujarat date (attempt {attempt + 1}/{MAX_RETRIES})")
                response = self.session.get(BASE_URL, params=params, timeout=30)
                
                if response.status_code == 200:
                    data = response.json()
                    records = data.get("records", [])
                    if records:
                        latest_date = records[0].get("Arrival_Date")
                        logger.info(f"Latest Gujarat date: {latest_date}")
                        return latest_date
                else:
                    logger.warning(f"API returned status {response.status_code}")
                    
            except requests.exceptions.Timeout:
                logger.warning(f"Timeout on attempt {attempt + 1}")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(3)
            except Exception as e:
                logger.error(f"Error fetching latest Gujarat date: {e}")
                if attempt < MAX_RETRIES - 1:
                    time.sleep(3)
        
        logger.error("Failed to fetch latest Gujarat date after all retries")
        return None
    
    def fetch_data_by_date(self, date_str: str) -> List[Dict]:
        """Fetch all Gujarat data for a specific date with pagination"""
        all_records = []
        offset = 0
        
        while True:
            params = {
                "api-key": API_KEY,
                "format": "json",
                "limit": PAGE_LIMIT,
                "offset": offset,
                "filters[State]": "Gujarat",
                "filters[Arrival_Date]": date_str
            }
            
            try:
                logger.debug(f"Fetching {date_str} - offset {offset}")
                response = self.session.get(BASE_URL, params=params, timeout=REQUEST_TIMEOUT)
                
                if response.status_code != 200:
                    logger.warning(f"API returned {response.status_code} for {date_str}")
                    return [] if not all_records else all_records
                
                data = response.json()
                records = data.get("records", [])
                
                if not records:
                    break
                
                all_records.extend(records)
                logger.debug(f"Fetched {len(records)} records (total: {len(all_records)})")
                
                total_records = data.get("total", 0)
                if len(all_records) >= total_records:
                    break
                
                offset += PAGE_LIMIT
                time.sleep(0.5)  # Rate limiting
                
            except requests.exceptions.Timeout:
                logger.warning(f"Timeout for {date_str}, returning {len(all_records)} records")
                return all_records
            except Exception as e:
                logger.error(f"Error fetching {date_str}: {e}")
                return all_records
        
        logger.info(f"Total records for {date_str}: {len(all_records)}")
        return all_records


class CropPriceService:
    """Main service class for crop price management"""
    
    def __init__(self):
        self.db_manager = DatabaseManager()
        self.api_client = APIClient()
        self._initialized = False
    
    def _ensure_db_connection(self) -> bool:
        """Ensure database connection is available"""
        try:
            self.db_manager.get_collection()
            return True
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            return False
    
    def get_collection(self):
        """Get database collection with error handling"""
        return self.db_manager.get_collection()
    
    def insert_records(self, records: List[Dict]) -> int:
        """Insert records with duplicate prevention"""
        if not records:
            return 0
        
        try:
            collection = self.get_collection()
        except Exception as e:
            logger.error(f"Cannot access database: {e}")
            return 0
        
        docs = []
        duplicates = 0
        
        for item in records:
            try:
                # Check for duplicate
                existing = collection.find_one({
                    "arrival_date": item.get("Arrival_Date"),
                    "commodity": item.get("Commodity"),
                    "district": item.get("District"),
                    "market": item.get("Market"),
                    "variety": item.get("Variety")
                })
                
                if existing:
                    duplicates += 1
                    continue
                
                docs.append({
                    "arrival_date": item.get("Arrival_Date"),
                    "commodity": item.get("Commodity"),
                    "district": item.get("District"),
                    "market": item.get("Market"),
                    "min_price": item.get("Min_Price"),
                    "modal_price": item.get("Modal_Price"),
                    "max_price": item.get("Max_Price"),
                    "state": item.get("State"),
                    "variety": item.get("Variety"),
                    "created_at": datetime.utcnow()
                })
                
            except Exception as e:
                logger.error(f"Error processing record: {e}")
                continue
        
        if docs:
            try:
                with db_lock:
                    result = collection.insert_many(docs, ordered=False)
                    logger.info(f"Inserted {len(docs)} new records (skipped {duplicates} duplicates)")
                    return len(result.inserted_ids)
            except Exception as e:
                logger.error(f"Bulk insert error: {e}")
                # Try inserting one by one on failure
                inserted = 0
                for doc in docs:
                    try:
                        collection.insert_one(doc)
                        inserted += 1
                    except Exception:
                        continue
                logger.info(f"Inserted {inserted} records one by one")
                return inserted
        
        logger.info(f"No new records to insert (all {duplicates} were duplicates)")
        return 0
    
    def unique_dates(self) -> List[str]:
        """Get all unique dates from MongoDB"""
        try:
            collection = self.get_collection()
            dates = collection.distinct("arrival_date")
            logger.debug(f"Found {len(dates)} unique dates in database")
            return dates
        except Exception as e:
            logger.error(f"Error getting unique dates: {e}")
            return []
    
    def date_exists(self, date_str: str) -> bool:
        """Check if date exists in database"""
        try:
            collection = self.get_collection()
            count = collection.count_documents({"arrival_date": date_str})
            return count > 0
        except Exception as e:
            logger.error(f"Error checking date existence: {e}")
            return False
    
    def get_date_count(self) -> int:
        """Get total number of unique dates"""
        return len(self.unique_dates())
    
    def delete_oldest_dates(self) -> int:
        """Delete oldest dates to maintain exactly 90 days"""
        try:
            collection = self.get_collection()
            all_dates = self.unique_dates()
            
            if not all_dates:
                return 0
            
            all_dates.sort(key=lambda x: datetime.strptime(x, "%d/%m/%Y"))
            
            if len(all_dates) <= TARGET_DAYS:
                return 0
            
            to_delete = len(all_dates) - TARGET_DAYS
            deleted_total = 0
            
            logger.info(f"Maintaining {TARGET_DAYS}-day limit. Deleting {to_delete} oldest date(s)")
            
            with db_lock:
                for i in range(to_delete):
                    delete_date = all_dates[i]
                    result = collection.delete_many({"arrival_date": delete_date})
                    deleted_total += result.deleted_count
                    logger.info(f"Deleted {result.deleted_count} records for {delete_date}")
            
            logger.info(f"Total deleted: {deleted_total} records from {to_delete} dates")
            return deleted_total
            
        except Exception as e:
            logger.error(f"Error deleting oldest dates: {e}")
            return 0
    
    def daily_update(self) -> bool:
        """Find the most recent date with Gujarat data and add it"""
        logger.info("="*50)
        logger.info("DAILY UPDATE CHECK STARTED")
        logger.info("="*50)
        
        try:
            # Ensure database connection
            if not self._ensure_db_connection():
                logger.error("Cannot proceed: Database not connected")
                return False
            
            current_count = self.get_date_count()
            logger.info(f"Current unique dates in DB: {current_count}/{TARGET_DAYS}")
            
            # Get current date range
            stored_dates = self.unique_dates()
            if not stored_dates:
                logger.info("No data found in database. Running initial load...")
                return self.initial_load()
            
            stored_dates.sort(key=lambda x: datetime.strptime(x, "%d/%m/%Y"))
            latest_stored = stored_dates[-1]
            oldest_stored = stored_dates[0]
            logger.info(f"Current date range: {oldest_stored} → {latest_stored}")
            
            # Get latest Gujarat date from API
            logger.info("Checking API for latest Gujarat data...")
            latest_api_date = self.api_client.get_latest_gujarat_date()
            
            if not latest_api_date:
                logger.error("Failed to get latest date from API")
                return False
            
            # Check if we already have the latest date
            if self.date_exists(latest_api_date):
                logger.info(f"No new data available. Latest in DB: {latest_stored}, Latest in API: {latest_api_date}")
                return False
            
            # Verify it's actually newer
            latest_api_obj = datetime.strptime(latest_api_date, "%d/%m/%Y")
            latest_stored_obj = datetime.strptime(latest_stored, "%d/%m/%Y")
            
            if latest_api_obj <= latest_stored_obj:
                logger.warning(f"API date {latest_api_date} is not newer than stored {latest_stored}")
                return False
            
            logger.info(f"New date found in API: {latest_api_date}")
            
            # Fetch and insert the new date
            logger.info(f"Fetching data for {latest_api_date}...")
            records = self.api_client.fetch_data_by_date(latest_api_date)
            
            if not records:
                logger.error(f"No records found for {latest_api_date}")
                return False
            
            inserted = self.insert_records(records)
            if inserted == 0:
                logger.warning(f"No records inserted for {latest_api_date}")
                return False
            
            logger.info(f"Successfully added {latest_api_date}")
            
            # Maintain exactly 90 days
            deleted = self.delete_oldest_dates()
            
            # Final status
            final_dates = self.unique_dates()
            if final_dates:
                final_dates.sort(key=lambda x: datetime.strptime(x, "%d/%m/%Y"))
                logger.info("="*50)
                logger.info("✅ UPDATE SUCCESSFUL!")
                logger.info(f"📅 Added: {latest_api_date}")
                logger.info(f"📊 Records added: {inserted}")
                logger.info(f"🗑 Records deleted: {deleted}")
                logger.info(f"📅 New range: {final_dates[0]} → {final_dates[-1]}")
                logger.info(f"📊 Total dates: {len(final_dates)}/{TARGET_DAYS}")
                logger.info("="*50)
            
            return True
            
        except Exception as e:
            logger.error(f"Unexpected error in daily_update: {e}", exc_info=True)
            return False
    
    def initial_load(self) -> bool:
        """Load 90 days of historical data"""
        logger.info("="*50)
        logger.info("INITIAL LOAD STARTED")
        logger.info("="*50)
        
        try:
            # Ensure database connection
            if not self._ensure_db_connection():
                logger.error("Cannot proceed: Database not connected")
                return False
            
            # Get the latest date with Gujarat data
            logger.info("Finding most recent date with Gujarat data...")
            start_date = self.api_client.get_latest_gujarat_date()
            
            if not start_date:
                logger.error("Cannot find any Gujarat data in API")
                return False
            
            logger.info(f"Starting from: {start_date}")
            
            # Load 90 days backwards
            current_date = datetime.strptime(start_date, "%d/%m/%Y")
            loaded = 0
            attempts = 0
            failed_dates = []
            max_attempts = 120  # Safety limit
            
            logger.info(f"Target: Load {TARGET_DAYS} days of data")
            
            while loaded < TARGET_DAYS and attempts < max_attempts:
                date_str = current_date.strftime("%d/%m/%Y")
                
                if not self.date_exists(date_str):
                    logger.info(f"Loading {loaded + 1}/{TARGET_DAYS}: {date_str}")
                    records = self.api_client.fetch_data_by_date(date_str)
                    
                    if records:
                        inserted = self.insert_records(records)
                        if inserted > 0:
                            loaded += 1
                            logger.info(f"✓ Successfully loaded {date_str} ({loaded}/{TARGET_DAYS})")
                        else:
                            logger.warning(f"⚠ No records inserted for {date_str}")
                            failed_dates.append(date_str)
                    else:
                        logger.warning(f"✗ No records found for {date_str}")
                        failed_dates.append(date_str)
                else:
                    logger.debug(f"Date {date_str} already exists, skipping...")
                
                current_date -= timedelta(days=1)
                attempts += 1
                
                if loaded % 10 == 0 and loaded > 0:
                    logger.info(f"Progress: {loaded}/{TARGET_DAYS} days loaded")
            
            # Final status
            final_count = self.get_date_count()
            final_dates = self.unique_dates()
            
            if final_dates:
                final_dates.sort(key=lambda x: datetime.strptime(x, "%d/%m/%Y"))
                logger.info("="*50)
                logger.info("✅ INITIAL LOAD COMPLETE!")
                logger.info(f"✅ Successfully loaded: {loaded} days")
                logger.info(f"❌ Failed to load: {len(failed_dates)} days")
                logger.info(f"📅 Date range: {final_dates[0]} → {final_dates[-1]}")
                logger.info(f"📊 Total dates: {final_count}/{TARGET_DAYS}")
                logger.info("="*50)
                
                if failed_dates:
                    logger.warning(f"Failed dates: {', '.join(failed_dates[:10])}")
                    if len(failed_dates) > 10:
                        logger.warning(f"... and {len(failed_dates) - 10} more")
            
            return loaded >= TARGET_DAYS
            
        except Exception as e:
            logger.error(f"Unexpected error in initial_load: {e}", exc_info=True)
            return False
    
    def get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        try:
            if not self._ensure_db_connection():
                return {
                    "total_dates": 0,
                    "total_records": 0,
                    "oldest_date": "None",
                    "newest_date": "None",
                    "target_dates": TARGET_DAYS,
                    "completion": "0%",
                    "error": "Database not connected"
                }
            
            total_dates = self.get_date_count()
            collection = self.get_collection()
            total_records = collection.count_documents({})
            
            dates_list = self.unique_dates()
            if dates_list:
                dates_list.sort(key=lambda x: datetime.strptime(x, "%d/%m/%Y"))
                oldest = dates_list[0]
                newest = dates_list[-1]
            else:
                oldest = newest = "None"
            
            return {
                "total_dates": total_dates,
                "total_records": total_records,
                "oldest_date": oldest,
                "newest_date": newest,
                "target_dates": TARGET_DAYS,
                "completion": f"{(total_dates/TARGET_DAYS)*100:.1f}%"
            }
        except Exception as e:
            logger.error(f"Error getting database stats: {e}")
            return {
                "total_dates": 0,
                "total_records": 0,
                "oldest_date": "None",
                "newest_date": "None",
                "target_dates": TARGET_DAYS,
                "completion": "0%",
                "error": str(e)
            }
    
    def get_stored_dates(self) -> List[str]:
        """Get all stored dates (for external use)"""
        return self.unique_dates()
    
    def run_scheduled_update(self):
        """Wrapper for scheduled updates with error handling"""
        try:
            logger.info("Running scheduled crop price update...")
            result = self.daily_update()
            if result:
                logger.info("Scheduled update completed successfully")
            else:
                logger.info("Scheduled update found no new data")
        except Exception as e:
            logger.error(f"Scheduled update failed: {e}", exc_info=True)


# Create singleton instance
crop_price_service = CropPriceService()


# Function exports for backward compatibility
def get_collection():
    return crop_price_service.get_collection()


def fetch_data_by_date(date_str, retry_count=0):
    return crop_price_service.api_client.fetch_data_by_date(date_str)


def insert_records(records):
    return crop_price_service.insert_records(records)


def unique_dates():
    return crop_price_service.unique_dates()


def date_exists(date_str):
    return crop_price_service.date_exists(date_str)


def get_date_count():
    return crop_price_service.get_date_count()


def daily_update():
    return crop_price_service.daily_update()


def initial_load():
    return crop_price_service.initial_load()


def get_database_stats():
    return crop_price_service.get_database_stats()


def get_stored_dates():
    return crop_price_service.get_stored_dates()


if __name__ == "__main__":
    print("🌾 Farmer Project - Crop Price Data Loader")
    print("="*50)
    
    try:
        stats = crop_price_service.get_database_stats()
        print(f"\n📊 Current Database Status:")
        print(f"   Unique Dates: {stats['total_dates']}/{stats['target_dates']} ({stats['completion']})")
        print(f"   Total Records: {stats['total_records']}")
        print(f"   Date Range: {stats['oldest_date']} → {stats['newest_date']}")
        
        if stats['total_dates'] < TARGET_DAYS:
            print(f"\n⚠ Need {TARGET_DAYS - stats['total_dates']} more dates")
            crop_price_service.initial_load()
        else:
            print(f"\n✓ Database full. Checking for updates...")
            crop_price_service.daily_update()
        
        # Final stats
        final_stats = crop_price_service.get_database_stats()
        print(f"\n📊 Final Database Status:")
        print(f"   Unique Dates: {final_stats['total_dates']}/{final_stats['target_dates']}")
        print(f"   Total Records: {final_stats['total_records']}")
        print(f"   Date Range: {final_stats['oldest_date']} → {final_stats['newest_date']}")
        
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        print(f"\n❌ Application error: {e}")