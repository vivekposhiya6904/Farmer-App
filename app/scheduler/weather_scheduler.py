# app/scheduler/weather_scheduler.py
import logging
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
import asyncio
from typing import Dict, Any
from app.config.settings import settings
from app.services.weather_service import weather_service
from app.repositories.weather_repository import weather_repository


logger = logging.getLogger(__name__)

# Create global scheduler
scheduler = BackgroundScheduler()


def run_weather_update():
    """
    Synchronously run the weather update task for tracked locations only.
    Dynamic locations are handled by TTL cache (24 hours auto-delete).
    """
    try:
        logger.info("="*60)
        logger.info("🕐 SCHEDULED WEATHER UPDATE STARTED")
        logger.info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info("="*60)
        logger.info(f"📍 Updating tracked locations ({len(settings.TRACKED_LOCATIONS)} cities):")
        for i, location in enumerate(settings.TRACKED_LOCATIONS, 1):
            logger.info(f"   {i}. {location}")
        logger.info("💡 Dynamic locations are handled by 24h TTL cache")
        logger.info("="*60)
        
        # Run async function in sync context
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            # Update only tracked locations (permanent storage)
            results = loop.run_until_complete(weather_service.update_all_forecasts())
            
            logger.info("="*60)
            logger.info("📊 UPDATE RESULTS:")
            logger.info(f"   Locations updated: {results.get('locations_updated', 0)}")
            logger.info(f"   Total records saved: {results.get('total_records_saved', 0)}")
            logger.info(f"   Old records deleted: {results.get('old_records_deleted', 0)}")
            
            # Log details for each location
            details = results.get('details', {})
            for location, saved_count in details.items():
                logger.info(f"   ✓ {location}: {saved_count} days updated")
            
            logger.info("="*60)
            logger.info("✅ WEATHER UPDATE COMPLETED SUCCESSFULLY")
            logger.info("💡 Cache TTL will automatically expire dynamic location forecasts after 24 hours")
            logger.info("="*60)
            
        except Exception as e:
            logger.error(f"❌ Error during weather update execution: {e}", exc_info=True)
            
        finally:
            loop.close()
        
    except Exception as e:
        logger.error(f"❌ Error in weather update: {e}", exc_info=True)


def run_forecast_cleanup():
    """
    Cleanup old forecast data (keep only latest 7 days for each tracked location)
    """
    try:
        logger.info("🔄 Running forecast cleanup...")
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            # Delete forecasts older than 7 days
            deleted_count = weather_repository.delete_old_forecasts(days_to_keep=7)
            logger.info(f"✅ Cleanup completed: {deleted_count} old forecast records deleted")
            
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"❌ Error in forecast cleanup: {e}", exc_info=True)


def start_weather_scheduler():
    """Start the weather scheduler with optimized schedule"""
    try:
        # Check if scheduler is already running
        if scheduler.running:
            logger.info("Weather scheduler is already running")
            return
        
        # Check if API key is available
        if not settings.WEATHER_API_KEY:
            logger.warning("⚠️ WEATHER_API_KEY not set. Weather scheduler will use mock data.")
            logger.warning("⚠️ Get free API key from: https://www.weatherapi.com/signup.aspx")
        
        # Schedule main weather update every 6 hours
        interval_hours = settings.WEATHER_UPDATE_HOURS
        
        scheduler.add_job(
            run_weather_update,
            trigger=IntervalTrigger(hours=interval_hours),
            id='weather_update',
            name=f'Weather Forecast Update (every {interval_hours} hours)',
            replace_existing=True,
            max_instances=1
        )
        
        logger.info(f"📅 Scheduled: Weather forecast update every {interval_hours} hours")
        
        # Schedule daily cleanup at 1:00 AM
        scheduler.add_job(
            run_forecast_cleanup,
            trigger=CronTrigger(hour=1, minute=0),
            id='weather_cleanup',
            name='Weather Forecast Cleanup (daily at 1:00 AM)',
            replace_existing=True,
            max_instances=1
        )
        
        logger.info("📅 Scheduled: Weather forecast cleanup daily at 1:00 AM")
        
        # Start the scheduler
        scheduler.start()
        
        logger.info("="*60)
        logger.info("✅ WEATHER SCHEDULER STARTED SUCCESSFULLY")
        logger.info(f"📅 Main update schedule: Every {interval_hours} hours")
        logger.info(f"📅 Cleanup schedule: Daily at 1:00 AM")
        logger.info(f"📍 Tracked locations: {len(settings.TRACKED_LOCATIONS)} cities")
        logger.info(f"💾 Storage: Permanent (tracked) + TTL Cache (dynamic)")
        logger.info(f"⏰ Cache TTL: {settings.CACHE_TTL_HOURS} hours")
        logger.info("="*60)
        
        # Run initial update after 10 seconds
        from threading import Timer
        Timer(10, run_weather_update).start()
        logger.info("⏳ Initial weather update will run in 10 seconds...")
        
    except Exception as e:
        logger.error(f"❌ Failed to start weather scheduler: {e}", exc_info=True)


def stop_weather_scheduler():
    """Stop the weather scheduler gracefully"""
    try:
        if scheduler.running:
            scheduler.shutdown(wait=True)
            logger.info("🛑 Weather scheduler stopped gracefully")
    except Exception as e:
        logger.error(f"Error stopping weather scheduler: {e}")


def get_scheduler_status() -> Dict[str, Any]:
    """Get current scheduler status for monitoring"""
    try:
        jobs = []
        for job in scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run_time": str(job.next_run_time) if job.next_run_time else None,
                "trigger": str(job.trigger)
            })
        
        return {
            "running": scheduler.running,
            "jobs": jobs,
            "tracked_locations": settings.TRACKED_LOCATIONS,
            "tracked_locations_count": len(settings.TRACKED_LOCATIONS),
            "update_interval_hours": settings.WEATHER_UPDATE_HOURS,
            "cache_ttl_hours": settings.CACHE_TTL_HOURS
        }
    except Exception as e:
        logger.error(f"Error getting scheduler status: {e}")
        return {
            "running": False,
            "error": str(e)
        }