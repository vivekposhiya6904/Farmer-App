# app/database/mongodb.py
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, DuplicateKeyError
import logging
from app.config.settings import settings

logger = logging.getLogger(__name__)

# Global database connection
client = None
db = None


def connect_to_mongo():
    """Establish MongoDB connection and create indexes"""
    global client, db
    
    try:
        # Connect to MongoDB
        client = MongoClient(settings.MONGODB_URL)
        
        # Test connection
        client.admin.command('ping')
        logger.info("✅ MongoDB Connected Successfully")
        
        # Get database
        db = client[settings.DATABASE_NAME]
        
        # Create indexes
        create_indexes()
        
        return db
        
    except ConnectionFailure as e:
        logger.error(f"❌ MongoDB Connection Failed: {e}")
        raise
    except Exception as e:
        logger.error(f"❌ Unexpected error: {e}")
        raise


def close_mongo_connection():
    """Close MongoDB connection"""
    global client, db
    if client:
        client.close()
        logger.info("MongoDB connection closed")
        db = None
        client = None


def create_indexes():
    """Create necessary indexes for all collections"""
    try:
        # Users collection indexes
        users_collection = db["users"]
        users_collection.create_index("email", unique=True)
        logger.info("✅ Created unique index on email")
        users_collection.create_index("mobile", unique=True)
        logger.info("✅ Created unique index on mobile")
        users_collection.create_index("is_active")
        logger.info("✅ Created index on is_active")
        
        # Crop prices collection indexes
        crop_prices_collection = db["crop_prices"]
        crop_prices_collection.create_index([("arrival_date", 1)])
        crop_prices_collection.create_index([("district", 1), ("commodity", 1)])
        logger.info("✅ Created indexes for crop_prices collection")
        
        # Weather forecasts collection indexes
        weather_forecasts_collection = db["weather_forecasts"]
        weather_forecasts_collection.create_index([("location", 1), ("forecast_date", 1)], unique=True)
        weather_forecasts_collection.create_index("updated_at")
        logger.info("✅ Created indexes for weather_forecasts collection")
        
        # Weather notifications collection indexes
        weather_notifications_collection = db["weather_notifications"]
        weather_notifications_collection.create_index([("location", 1), ("forecast_date", 1)])
        weather_notifications_collection.create_index("sent")
        weather_notifications_collection.create_index("created_at")
        logger.info("✅ Created indexes for weather_notifications collection")

        # Add after existing weather indexes:

        # Cache collection indexes with TTL
        cache_collection = db["weather_cache"]
        cache_collection.create_index([("location", 1), ("forecast_date", 1)], unique=True)
        logger.info("✅ Created unique index on weather_cache (location, forecast_date)")

        # TTL index for auto-deletion after 24 hours
        cache_collection.create_index(
            "cached_at", 
            expireAfterSeconds=86400  # 24 hours
        )
        logger.info("✅ Created TTL index on weather_cache.cached_at (expires after 24 hours)")

        # Additional index for location-based queries
        cache_collection.create_index([("location", 1), ("cached_at", -1)])
        logger.info("✅ Created compound index on weather_cache (location, cached_at)")
        
    except Exception as e:
        logger.error(f"❌ Error creating indexes: {e}")
        raise


def get_db():
    """Get database instance with connection check"""
    global db
    if db is None:
        raise Exception("Database not connected. Call connect_to_mongo() first.")
    return db


def ensure_connection():
    """Ensure MongoDB is connected, if not try to reconnect"""
    global db, client
    if db is None or client is None:
        logger.warning("MongoDB connection lost. Attempting to reconnect...")
        try:
            connect_to_mongo()
            return True
        except Exception as e:
            logger.error(f"Failed to reconnect to MongoDB: {e}")
            return False
    return True