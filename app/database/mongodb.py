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
        users_collection.create_index([("full_name", 1), ("village", 1), ("district", 1)])
        logger.info("✅ Created search index on users (full_name, village, district)")

        # Community posts collection indexes
        community_posts_collection = db["community_posts"]
        community_posts_collection.create_index([("is_deleted", 1), ("created_at", -1)])
        community_posts_collection.create_index([("crop_tag", 1), ("is_deleted", 1), ("created_at", -1)])
        community_posts_collection.create_index([("author_id", 1), ("is_deleted", 1), ("created_at", -1)])
        community_posts_collection.create_index([("content", "text"), ("crop_tag", "text"), ("author_name", "text"), ("location", "text")])
        logger.info("✅ Created search and feed indexes for community_posts collection")

        # Community notifications collection indexes
        notifications_col = db["community_notifications"]
        notifications_col.create_index([("recipient_user_id", 1), ("created_at", -1)])
        notifications_col.create_index([("recipient_user_id", 1), ("is_read", 1)])
        logger.info("✅ Created indexes for community_notifications collection")

        # Community moderation collection indexes
        reports_col = db["community_reports"]
        reports_col.create_index([("reporter_id", 1), ("target_type", 1), ("target_id", 1)], unique=True)
        reports_col.create_index([("target_id", 1)])

        blocks_col = db["user_blocks"]
        blocks_col.create_index([("blocker_id", 1), ("blocked_id", 1)], unique=True)
        blocks_col.create_index([("blocker_id", 1)])
        logger.info("✅ Created unique indexes for community_reports and user_blocks collections")
        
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
        weather_notifications_collection.create_index([("location", 1), ("is_active", 1), ("expires_at", 1)])
        logger.info("✅ Created indexes for weather_notifications collection")

        # Weather recommendations collection indexes
        recommendations_collection = db["weather_recommendations"]
        recommendations_collection.create_index(
            [("location", 1), ("crop_type", 1), ("category", 1), ("forecast_date", 1)],
            unique=True
        )
        recommendations_collection.create_index("expires_at", expireAfterSeconds=0)
        recommendations_collection.create_index([("location", 1), ("crop_type", 1)])
        logger.info("✅ Created indexes for weather_recommendations collection")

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

        # Weather advisories collection indexes
        advisories_collection = db["weather_advisories"]
        advisories_collection.create_index([("location", 1), ("weather_condition", 1)])
        advisories_collection.create_index("expiry")
        advisories_collection.create_index("timestamp")
        logger.info("✅ Created indexes for weather_advisories collection")

        # Prepared notifications collection indexes
        prepared_notifications_collection = db["prepared_notifications"]
        prepared_notifications_collection.create_index([("target", 1), ("status", 1)])
        prepared_notifications_collection.create_index("created_time")
        logger.info("✅ Created indexes for prepared_notifications collection")

        # Weather analytics collection indexes
        weather_analytics_collection = db["weather_analytics"]
        weather_analytics_collection.create_index("location", unique=True)
        logger.info("✅ Created unique index for weather_analytics collection")

        # Weather preferences collection indexes
        weather_preferences_collection = db["weather_preferences"]
        weather_preferences_collection.create_index("user_id", unique=True)
        logger.info("✅ Created unique index on user_id in weather_preferences")

        # User saved locations collection indexes
        locations_collection = db["user_saved_locations"]
        locations_collection.create_index([("user_id", 1), ("nickname", 1)], unique=True)
        locations_collection.create_index([("user_id", 1), ("location_id", 1)], unique=True)
        locations_collection.create_index([("user_id", 1), ("is_default", 1)])
        logger.info("✅ Created indexes for user_saved_locations collection")

        # Weather notification queue collection indexes
        queue_collection = db["weather_notification_queue"]
        queue_collection.create_index([("user_id", 1), ("status", 1)])
        queue_collection.create_index("scheduled_time")
        queue_collection.create_index("created_time")
        logger.info("✅ Created indexes for weather_notification_queue collection")

        # Weather notification history collection indexes
        history_collection = db["weather_notification_history"]
        history_collection.create_index([("user_id", 1), ("created_time", -1)])
        logger.info("✅ Created indexes for weather_notification_history collection")

        # Weather summaries collection indexes
        summaries_collection = db["weather_summaries"]
        summaries_collection.create_index([("location", 1), ("forecast_date", 1)], unique=True)
        logger.info("✅ Created unique index on weather_summaries (location, forecast_date)")
        
        # User crops collection indexes
        user_crops_collection = db["user_crops"]
        user_crops_collection.create_index([("user_id", 1), ("crop_name", 1), ("season", 1)], unique=True)
        user_crops_collection.create_index("created_time")
        logger.info("✅ Created unique index on user_crops (user_id, crop_name, season)")

        # Crop advisories collection indexes
        crop_advisories_collection = db["crop_advisories"]
        crop_advisories_collection.create_index([("location", 1), ("crop_type", 1), ("forecast_date", 1), ("rule_id", 1)], unique=True)
        crop_advisories_collection.create_index("expiry")
        logger.info("✅ Created unique index on crop_advisories (location, crop_type, forecast_date, rule_id)")

        # Crop rules collection indexes
        crop_rules_collection = db["crop_rules"]
        crop_rules_collection.create_index("rule_id", unique=True)
        logger.info("✅ Created unique index on crop_rules (rule_id)")
        
        # Seed default crop rules
        seed_crop_rules(db)
        
        
        # Crop Subscriptions indexes
        crop_subscriptions_collection = db["crop_subscriptions"]
        crop_subscriptions_collection.create_index([
            ("user_id", 1),
            ("commodity", 1),
            ("market", 1),
            ("price_threshold", 1),
            ("condition", 1)
        ], unique=True)
        logger.info("✅ Created unique index on crop_subscriptions")

        # Favorite Crops indexes
        favorite_crops_collection = db["favorite_crops"]
        favorite_crops_collection.create_index([
            ("user_id", 1),
            ("commodity", 1)
        ], unique=True)
        logger.info("✅ Created unique index on favorite_crops")

        # Crop Alerts indexes
        crop_alerts_collection = db["crop_alerts"]
        crop_alerts_collection.create_index([
            ("user_id", 1),
            ("is_read", 1),
            ("created_at", -1)
        ])
        crop_alerts_collection.create_index([
            ("user_id", 1),
            ("commodity", 1),
            ("market", 1),
            ("threshold_price", 1),
            ("trigger_date", 1)
        ], unique=True)
        logger.info("✅ Created unique index on crop_alerts to prevent duplicate daily alerts")

        # Crop Intelligence Cache indexes
        crop_intel_collection = db["crop_intelligence_cache"]
        crop_intel_collection.create_index([
            ("commodity", 1),
            ("district", 1)
        ], unique=True)
        logger.info("✅ Created unique index on crop_intelligence_cache")
        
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


def seed_crop_rules(db):
    """Seed default crop advisory rules if crop_rules is empty"""
    rules_col = db["crop_rules"]
    if rules_col.count_documents({}) > 0:
        logger.info("ℹ️ Crop rules already seeded. Skipping.")
        return
        
    default_rules = [
        {
            "rule_id": "cotton_rain_spraying",
            "crop_type": "cotton",
            "growth_stage": "any",
            "conditions": [
                {"parameter": "chance_of_rain", "operator": ">", "value": 70}
            ],
            "severity": "critical",
            "title": "Delay pesticide spraying",
            "recommendation": "Delay all pesticide and chemical sprays to prevent wash-off.",
            "reason": "High rain probability ({chance_of_rain}%) predicted on {forecast_date} will wash away chemicals.",
            "weather_factor": "Rain"
        },
        {
            "rule_id": "cotton_strong_wind",
            "crop_type": "cotton",
            "growth_stage": "any",
            "conditions": [
                {"parameter": "wind_kph", "operator": ">=", "value": 25.0}
            ],
            "severity": "warning",
            "title": "Strong Wind: Provide Support",
            "recommendation": "Provide structural staking/support to tall plants. Avoid spraying.",
            "reason": "Strong winds of {wind_kph} kph may cause lodging of tall cotton stalks.",
            "weather_factor": "Wind"
        },
        {
            "rule_id": "groundnut_rain_irrigation",
            "crop_type": "groundnut",
            "growth_stage": "any",
            "conditions": [
                {"parameter": "chance_of_rain", "operator": ">=", "value": 60}
            ],
            "severity": "warning",
            "title": "Rain Looming: Delay Irrigation",
            "recommendation": "Postpone scheduled irrigation to utilize upcoming rain and save water.",
            "reason": "Significant rain chance ({chance_of_rain}%) makes artificial irrigation redundant.",
            "weather_factor": "Rain"
        },
        {
            "rule_id": "groundnut_heat_stress",
            "crop_type": "groundnut",
            "growth_stage": "any",
            "conditions": [
                {"parameter": "max_temp_c", "operator": ">=", "value": 38.0}
            ],
            "severity": "warning",
            "title": "Heat Stress: Light Irrigation Required",
            "recommendation": "Provide light irrigation during the morning or evening to keep soil moist.",
            "reason": "Maximum temperature of {max_temp_c}°C can cause moisture stress during pegging/flowering.",
            "weather_factor": "Temperature"
        },
        {
            "rule_id": "rice_heavy_rain",
            "crop_type": "rice",
            "growth_stage": "any",
            "conditions": [
                {"parameter": "chance_of_rain", "operator": ">=", "value": 70}
            ],
            "severity": "info",
            "title": "Heavy Rain: Favorable for Transplanting",
            "recommendation": "Prepare for nursery transplanting. Ensure fields have proper bunding to retain rainwater.",
            "reason": "Heavy rain ({chance_of_rain}%) is forecasted, which helps maintain water levels.",
            "weather_factor": "Rain"
        },
        {
            "rule_id": "wheat_terminal_heat",
            "crop_type": "wheat",
            "growth_stage": "any",
            "conditions": [
                {"parameter": "max_temp_c", "operator": ">=", "value": 30.0}
            ],
            "severity": "warning",
            "title": "Terminal Heat Warning",
            "recommendation": "Irrigate crop lightly to cool the soil surface and maintain grain weight.",
            "reason": "Warm temperatures ({max_temp_c}°C) during grain development can cause premature ripening.",
            "weather_factor": "Temperature"
        },
        {
            "rule_id": "vegetables_high_humidity",
            "crop_type": "vegetables",
            "growth_stage": "any",
            "conditions": [
                {"parameter": "humidity", "operator": ">=", "value": 80}
            ],
            "severity": "warning",
            "title": "High Humidity: Watch for Fungal Diseases",
            "recommendation": "Inspect vegetable crops (such as tomatoes, chilies, gourds) for powdery mildew and spray bio-fungicides.",
            "reason": "High relative humidity ({humidity}%) is expected, which promotes fungal pathogens.",
            "weather_factor": "Humidity"
        }
    ]
    try:
        rules_col.insert_many(default_rules)
        logger.info("✅ Seeded default crop rules successfully.")
    except Exception as e:
        logger.error(f"Failed to seed default crop rules: {e}")