# main.py
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import logging
from contextlib import asynccontextmanager

from app.config.settings import settings
from app.database.mongodb import connect_to_mongo, close_mongo_connection
from app.routes import auth_routes
from app.routes import crop_price_routes
from app.routes import community_routes

# Try to import crop price scheduler and service
try:
    from app.scheduler.crop_scheduler import start_scheduler as start_crop_scheduler, stop_scheduler as stop_crop_scheduler
    from app.services.crop_price_service import get_database_stats
    CROP_SCHEDULER_AVAILABLE = True
except ImportError as e:
    logging.warning(f"Crop scheduler not available: {e}")
    CROP_SCHEDULER_AVAILABLE = False
    
    def start_crop_scheduler():
        logging.info("Crop scheduler not available")
    
    def stop_crop_scheduler():
        logging.info("Crop scheduler not available")

# Try to import weather scheduler and service
try:
    from app.scheduler.weather_scheduler import start_weather_scheduler, stop_weather_scheduler
    from app.routes.weather_routes import router as weather_router
    from app.routes.user_weather_routes import router as user_weather_router
    from app.routes.crop_advisory_routes import router as crop_advisory_router
    WEATHER_AVAILABLE = True
except ImportError as e:
    logging.warning(f"Weather module not available: {e}")
    WEATHER_AVAILABLE = False
    
    def start_weather_scheduler():
        logging.info("Weather scheduler not available")
    
    def stop_weather_scheduler():
        logging.info("Weather scheduler not available")
    
    weather_router = None
    user_weather_router = None
    crop_advisory_router = None

# Configure logging
logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle startup and shutdown events"""
    # Startup
    logger.info("="*50)
    logger.info("🌾 FARMER PROJECT API STARTING...")
    logger.info("="*50)
    
    # Validate settings
    try:
        settings.validate()
        logger.info("✅ Settings validated successfully")
    except ValueError as e:
        logger.error(f"❌ Settings validation failed: {e}")
        raise
    
    # Connect to MongoDB
    try:
        connect_to_mongo()
        logger.info("✅ Connected to MongoDB")
    except Exception as e:
        logger.error(f"❌ MongoDB connection failed: {e}")
        raise
    
    # Run initial crop price data load if needed
    if CROP_SCHEDULER_AVAILABLE:
        try:
            from app.services.crop_price_service import crop_price_service
            stored_dates = crop_price_service.get_stored_dates()
            if len(stored_dates) < 90:
                logger.info(f"📊 Only {len(stored_dates)} dates found. Running initial load...")
                import threading
                threading.Thread(target=crop_price_service.initial_load, daemon=True).start()
            else:
                logger.info(f"📊 Already have {len(stored_dates)} dates of crop price data")
        except Exception as e:
            logger.error(f"❌ Error during initial crop price load: {e}")
    else:
        logger.warning("⚠️ Crop price service not available")
    
    # Start the crop price scheduler
    try:
        start_crop_scheduler()
        logger.info("✅ Crop price scheduler started (runs at 12:00 AM and 12:00 PM)")
    except Exception as e:
        logger.error(f"❌ Failed to start crop scheduler: {e}")
    
    # Start the weather scheduler
    try:
        start_weather_scheduler()
        logger.info("✅ Weather scheduler started")
    except Exception as e:
        logger.error(f"❌ Failed to start weather scheduler: {e}")
    
    logger.info("="*50)
    logger.info("🚀 API IS READY TO ACCEPT REQUESTS")
    logger.info("="*50)
    
    yield
    
    # Shutdown
    logger.info("="*50)
    logger.info("🛑 SHUTTING DOWN API...")
    logger.info("="*50)
    
    # Stop schedulers
    try:
        stop_crop_scheduler()
        stop_weather_scheduler()
        logger.info("✅ Schedulers stopped")
    except Exception as e:
        logger.error(f"Error stopping schedulers: {e}")
    
    # Close database connection
    try:
        close_mongo_connection()
        logger.info("✅ MongoDB connection closed")
    except Exception as e:
        logger.error(f"Error closing MongoDB: {e}")


import os
from fastapi.staticfiles import StaticFiles

# Ensure uploads directory exists
os.makedirs("uploads/images", exist_ok=True)

# Create FastAPI application
app = FastAPI(
    title="Farmer Assistance API",
    description="Backend API for Farmer Assistance Application with Authentication, Crop Price, and Weather Management",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static uploads directory
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Include routers
app.include_router(auth_routes.router, prefix="/api")
app.include_router(crop_price_routes.router)
app.include_router(community_routes.router)

# Include weather router if available
if WEATHER_AVAILABLE and weather_router:
    app.include_router(weather_router)
    app.include_router(user_weather_router)
    app.include_router(crop_advisory_router)
    logger.info("✅ Weather routes registered")


# Exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "status_code": exc.status_code}
    )


@app.get("/")
async def root():
    """Root endpoint"""
    endpoints = {
        "authentication": "/api/auth",
        "crop_prices": "/api/crops",
        "documentation": "/api/docs"
    }
    
    if WEATHER_AVAILABLE:
        endpoints["weather"] = "/api/weather"
    
    return {
        "message": "Farmer Assistance API",
        "version": "2.0.0",
        "status": "running",
        "endpoints": endpoints
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    health_status = {
        "status": "healthy",
        "service": "farmer-api",
        "version": "2.0.0",
        "mongodb": "connected"
    }
    
    # Add crop price stats if available
    if CROP_SCHEDULER_AVAILABLE:
        try:
            stats = get_database_stats()
            health_status["crop_prices"] = {
                "total_dates": stats.get("total_dates", 0),
                "total_records": stats.get("total_records", 0),
                "date_range": f"{stats.get('oldest_date', 'None')} to {stats.get('newest_date', 'None')}",
                "completion": stats.get("completion", "0%")
            }
        except Exception as e:
            health_status["crop_prices"] = f"unavailable: {str(e)}"
    else:
        health_status["crop_prices"] = "not configured"
    
    # Add weather status
    health_status["weather"] = "available" if WEATHER_AVAILABLE else "not configured"
    
    return health_status


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level="info"
    )