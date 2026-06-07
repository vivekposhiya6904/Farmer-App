# app/scheduler/weather_scheduler.py
import logging
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
import asyncio
from app.config.settings import settings
from app.services.weather_service import weather_service
from app.utils.weather_notification import WeatherNotifier

logger = logging.getLogger(__name__)

# Create global scheduler
scheduler = BackgroundScheduler()


def run_weather_update():
    """Synchronously run the weather update task"""
    try:
        logger.info("="*50)
        logger.info("🕐 SCHEDULED WEATHER UPDATE STARTED")
        logger.info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info("="*50)
        
        # Run async function in sync context
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            # Update all forecasts
            results = loop.run_until_complete(weather_service.update_all_forecasts())
            logger.info(f"Weather update completed: {results}")
            
            # Get forecasts for alert processing
            for location in settings.TRACKED_LOCATIONS:
                forecasts = loop.run_until_complete(weather_service.get_forecast_from_db(location, 7))
                WeatherNotifier.process_all_forecasts_for_alerts(forecasts)
            
        finally:
            loop.close()
        
        logger.info("="*50)
        logger.info("✅ WEATHER UPDATE COMPLETED SUCCESSFULLY")
        logger.info("="*50)
        
    except Exception as e:
        logger.error(f"❌ Error in weather update: {e}", exc_info=True)


def start_weather_scheduler():
    """Start the weather scheduler"""
    try:
        # Check if scheduler is already running
        if scheduler.running:
            logger.info("Weather scheduler is already running")
            return
        
        # Check if API key is available
        if not settings.WEATHER_API_KEY:
            logger.warning("⚠️ WEATHER_API_KEY not set. Weather scheduler will run but use mock data.")
        
        # Schedule job at interval
        interval_hours = settings.WEATHER_UPDATE_HOURS
        
        scheduler.add_job(
            run_weather_update,
            trigger=IntervalTrigger(hours=interval_hours),
            id='weather_update',
            name=f'Weather Forecast Update (every {interval_hours} hours)',
            replace_existing=True
        )
        
        logger.info(f"📅 Scheduled: Weather forecast update every {interval_hours} hours")
        
        # Start the scheduler
        scheduler.start()
        
        logger.info("="*50)
        logger.info("✅ WEATHER SCHEDULER STARTED SUCCESSFULLY")
        logger.info(f"📅 Schedule: Every {interval_hours} hours")
        logger.info(f"📍 Locations: {', '.join(settings.TRACKED_LOCATIONS[:5])}{'...' if len(settings.TRACKED_LOCATIONS) > 5 else ''}")
        logger.info("="*50)
        
        # Run initial update after 15 seconds (allow app to fully start)
        from threading import Timer
        Timer(15, run_weather_update).start()
        logger.info("Initial weather update will run in 15 seconds...")
        
    except Exception as e:
        logger.error(f"❌ Failed to start weather scheduler: {e}", exc_info=True)


def stop_weather_scheduler():
    """Stop the weather scheduler"""
    try:
        if scheduler.running:
            scheduler.shutdown()
            logger.info("🛑 Weather scheduler stopped")
    except Exception as e:
        logger.error(f"Error stopping weather scheduler: {e}")