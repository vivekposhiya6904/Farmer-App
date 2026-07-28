# app/config/settings.py
import os
from typing import Optional, List
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # MongoDB settings
    MONGODB_URL: str = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
    DATABASE_NAME: str = os.getenv("DATABASE_NAME", "farmer_project")
    
    # JWT settings
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
    
    # API settings (Crop Price)
    API_KEY: str = os.getenv("API_KEY", "")
    BASE_URL: str = "https://api.data.gov.in"
    
    # Weather API settings
    WEATHER_API_KEY: str = os.getenv("WEATHER_API_KEY", "")
    WEATHER_BASE_URL: str = os.getenv("WEATHER_BASE_URL", "https://api.weatherapi.com/v1")
    
    # Weather Scheduler settings
    WEATHER_UPDATE_HOURS: int = int(os.getenv("WEATHER_UPDATE_HOURS", "6"))
    RAIN_ALERT_THRESHOLD: int = int(os.getenv("RAIN_ALERT_THRESHOLD", "80"))

    # Cache settings
    CACHE_TTL_HOURS: int = int(os.getenv("CACHE_TTL_HOURS", "24"))
    
    # Weather Reliability settings
    WEATHER_MAX_RETRIES: int = int(os.getenv("WEATHER_MAX_RETRIES", "3"))
    WEATHER_RETRY_DELAY: int = int(os.getenv("WEATHER_RETRY_DELAY", "2"))
    WEATHER_TIMEOUT: int = int(os.getenv("WEATHER_TIMEOUT", "10"))
    WEATHER_CLEANUP_DAYS_TO_KEEP: int = int(os.getenv("WEATHER_CLEANUP_DAYS_TO_KEEP", "7"))
    LOGGING_LEVEL: str = os.getenv("LOGGING_LEVEL", "INFO")

    
    # Tracked locations for weather
    TRACKED_LOCATIONS: List[str] = [
        "Rajkot",
        "Junagadh",
        "Ahmedabad",
        "Surat",
        "Vadodara",
        "Bhavnagar",
        "Jamnagar",
        "Keshod",
        "Balagam"
    ]
    
    # Application settings
    DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
    
    # Password validation
    PASSWORD_MIN_LENGTH: int = 8
    
    # YouTube OAuth settings
    CLIENT_SECRET_FILE: str = os.getenv("CLIENT_SECRET_FILE", "client_secret.json")
    TOKEN_FILE: str = os.getenv("TOKEN_FILE", "token.json")

    def validate(self):
        """Validate required settings"""
        if not self.JWT_SECRET_KEY:
            raise ValueError("JWT_SECRET_KEY must be set in environment variables")
        if not self.API_KEY:
            raise ValueError("API_KEY must be set in environment variables")
        # Weather API key is optional - system will work without it (returns mock data)
        if not self.WEATHER_API_KEY:
            print("⚠️ WEATHER_API_KEY not set. Weather features will use mock data.")


settings = Settings()