# app/scheduler/weather_scheduler.py
import logging
from datetime import datetime
import threading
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

# Lock to prevent overlapping job executions
update_lock = threading.Lock()

# Execution statistics tracking (in-memory default, synchronized with DB)
scheduler_stats = {
    "last_execution": None,
    "next_execution": None,
    "success_count": 0,
    "failure_count": 0,
    "average_execution_time": 0.0,
    "total_execution_time": 0.0,
    "last_status": "never_run",
    "last_error": None
}

def _save_stats():
    """Persist scheduler stats to MongoDB for reliability across restarts"""
    try:
        from app.database.mongodb import get_db
        db = get_db()
        db["scheduler_stats"].update_one(
            {"_id": "weather_scheduler"},
            {"$set": scheduler_stats},
            upsert=True
        )
    except Exception as e:
        logger.error(f"Failed to save scheduler stats to MongoDB: {e}")

def _load_stats():
    """Load scheduler stats from MongoDB"""
    try:
        from app.database.mongodb import get_db
        db = get_db()
        saved = db["scheduler_stats"].find_one({"_id": "weather_scheduler"})
        if saved:
            scheduler_stats.update({k: v for k, v in saved.items() if k != "_id"})
    except Exception as e:
        logger.warning(f"Failed to load scheduler stats from MongoDB: {e}")

def run_weather_update():
    """
    Synchronously run the weather update task for tracked locations only.
    Includes locks, stats tracking, and retry behavior.
    """
    if not update_lock.acquire(blocking=False):
        logger.warning("Scheduled weather update is already running. Overlapping run prevented.")
        return
        
    _load_stats()
    start_time = datetime.utcnow()
    
    logger.info("="*60)
    logger.info("🕐 SCHEDULED WEATHER UPDATE STARTED")
    logger.info(f"Time: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("="*60)
    
    max_retries = settings.WEATHER_MAX_RETRIES
    retry_delay = settings.WEATHER_RETRY_DELAY
    success = False
    error_msg = None
    results = {}
    
    for attempt in range(max_retries + 1):
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                results = loop.run_until_complete(weather_service.update_all_forecasts())
                
                # Run weather personalization and notification pipeline
                from app.services.weather_personalization_service import weather_personalization_service
                loop.run_until_complete(weather_personalization_service.run_personalization_pipeline())
                
                success = True
                break
            finally:
                loop.close()
        except Exception as e:
            logger.error(f"Weather update attempt {attempt + 1}/{max_retries + 1} failed: {e}")
            error_msg = str(e)
            if attempt < max_retries:
                import time
                time.sleep(retry_delay)
                
    duration = (datetime.utcnow() - start_time).total_seconds()
    
    # Update execution stats
    scheduler_stats["last_execution"] = start_time.isoformat()
    next_job = scheduler.get_job('weather_update')
    if next_job and next_job.next_run_time:
        scheduler_stats["next_execution"] = str(next_job.next_run_time)
        
    if success:
        scheduler_stats["success_count"] += 1
        scheduler_stats["last_status"] = "success"
        scheduler_stats["last_error"] = None
        
        logger.info("="*60)
        logger.info("📊 UPDATE RESULTS:")
        logger.info(f"   Locations updated: {results.get('locations_updated', 0)}")
        logger.info(f"   Total records saved: {results.get('total_records_saved', 0)}")
        logger.info(f"   Old records deleted: {results.get('old_records_deleted', 0)}")
        logger.info("✅ WEATHER UPDATE COMPLETED SUCCESSFULLY")
        logger.info("="*60)
    else:
        scheduler_stats["failure_count"] += 1
        scheduler_stats["last_status"] = "failed"
        scheduler_stats["last_error"] = error_msg
        logger.error(f"❌ SCHEDULED WEATHER UPDATE FAILED: {error_msg}")
        
    total_runs = scheduler_stats["success_count"] + scheduler_stats["failure_count"]
    scheduler_stats["total_execution_time"] += duration
    scheduler_stats["average_execution_time"] = round(scheduler_stats["total_execution_time"] / total_runs, 2)
    
    _save_stats()
    update_lock.release()

def run_forecast_cleanup():
    """
    Cleanup old forecast data and recommendations (keep only configurable days)
    """
    try:
        logger.info("🔄 Running forecast and recommendation cleanup...")
        days_to_keep = settings.WEATHER_CLEANUP_DAYS_TO_KEEP
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            # Delete forecasts older than days_to_keep
            deleted_forecasts = weather_repository.delete_old_forecasts(days_to_keep=days_to_keep)
            
            # Delete recommendations older than days_to_keep
            deleted_recs = weather_repository.delete_old_recommendations(days_to_keep=days_to_keep)
            
            # Delete crop advisories older than days_to_keep
            deleted_crop_adv = weather_repository.delete_old_crop_advisories(days_to_keep=days_to_keep)
            
            logger.info(f"✅ Cleanup completed: {deleted_forecasts} old forecasts, {deleted_recs} old recommendations, and {deleted_crop_adv} old crop advisories deleted")
            
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"❌ Error in weather/recommendation/crop advisory cleanup: {e}", exc_info=True)

def start_weather_scheduler():
    """Start the weather scheduler with optimized schedule"""
    try:
        if scheduler.running:
            logger.info("Weather scheduler is already running")
            return
        
        if not settings.WEATHER_API_KEY:
            logger.warning("⚠️ WEATHER_API_KEY not set. Weather scheduler will use mock data.")
        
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
        logger.info("="*60)
        
        # Run initial update after 10 seconds asynchronously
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
        _load_stats()
        jobs = []
        for job in scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run_time": str(job.next_run_time) if job.next_run_time else None,
                "trigger": str(job.trigger)
            })
            
        next_job = scheduler.get_job('weather_update')
        if next_job and next_job.next_run_time:
            scheduler_stats["next_execution"] = str(next_job.next_run_time)
        
        return {
            "running": scheduler.running,
            "jobs": jobs,
            "statistics": scheduler_stats,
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