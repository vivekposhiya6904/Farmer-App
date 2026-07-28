# backend/app/scheduler/crop_scheduler.py
import logging
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
import sys
import os

# Add parent directory to path to import services
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.crop_price_service import daily_update, get_database_stats
from app.services.crop_intelligence_service import crop_intelligence_service

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create global scheduler
scheduler = BackgroundScheduler()

def run_crop_update():
    """Function to run crop price update and trigger intelligence calculations"""
    try:
        logger.info("="*50)
        logger.info("🕐 SCHEDULED CROP PRICE UPDATE STARTED")
        logger.info(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        logger.info("="*50)
        
        # Get current stats before update
        before_stats = get_database_stats()
        logger.info(f"Before update - Dates: {before_stats.get('total_dates', 0)}/90")
        logger.info(f"Before update - Range: {before_stats.get('oldest_date', 'None')} → {before_stats.get('newest_date', 'None')}")
        
        # Run the update
        result = daily_update()
        
        # Get stats after update
        after_stats = get_database_stats()
        
        if result:
            logger.info("✅ Crop price update completed successfully")
            logger.info(f"After update - Dates: {after_stats.get('total_dates', 0)}/90")
            logger.info(f"After update - Range: {after_stats.get('oldest_date', 'None')} → {after_stats.get('newest_date', 'None')}")
        else:
            logger.info("ℹ️ No new crop price data available")

        # Automatically update crop intelligence insights cache and alerts matching
        logger.info("🔄 Running Crop Intelligence System processing...")
        insights_count = crop_intelligence_service.precalculate_all_insights()
        alerts_count = crop_intelligence_service.process_pending_alerts()
        logger.info(f"✅ Crop Intelligence System processed: {insights_count} cached insights, {alerts_count} alerts triggered.")
        
        logger.info("="*50)
        
    except Exception as e:
        logger.error(f"❌ Error in crop price update / intelligence: {e}", exc_info=True)

def start_scheduler():
    """Start the background scheduler when FastAPI starts"""
    try:
        # Check if scheduler is already running
        if scheduler.running:
            logger.info("Scheduler is already running")
            return
        
        # Schedule job at 12:00 AM (midnight)
        scheduler.add_job(
            run_crop_update,
            trigger=CronTrigger(hour=0, minute=0),
            id='crop_update_midnight',
            name='Crop Price Update at 12:00 AM',
            replace_existing=True
        )
        logger.info("📅 Scheduled: Crop price update at 12:00 AM daily")
        
        # Schedule job at 12:00 PM (noon)
        scheduler.add_job(
            run_crop_update,
            trigger=CronTrigger(hour=12, minute=0),
            id='crop_update_noon',
            name='Crop Price Update at 12:00 PM',
            replace_existing=True
        )
        logger.info("📅 Scheduled: Crop price update at 12:00 PM daily")
        
        # Start the scheduler
        scheduler.start()
        logger.info("="*50)
        logger.info("✅ CROP PRICE SCHEDULER STARTED SUCCESSFULLY")
        logger.info("📅 Schedule: Every day at 12:00 AM and 12:00 PM")
        logger.info("="*50)
        
        # Run once immediately on startup (optional, can be commented out)
        # Run after a short delay to allow app to fully start
        from threading import Timer
        Timer(5, run_crop_update).start()
        logger.info("Initial update will run in 5 seconds...")
        
    except Exception as e:
        logger.error(f"❌ Failed to start scheduler: {e}", exc_info=True)

def stop_scheduler():
    """Stop the background scheduler when FastAPI shuts down"""
    try:
        if scheduler.running:
            scheduler.shutdown()
            logger.info("🛑 Crop price scheduler stopped")
    except Exception as e:
        logger.error(f"Error stopping scheduler: {e}")