# backend/run_scheduler.py
"""
Run this script to start the automatic crop price updater.
It will run continuously and update at 12:00 AM and 12:00 PM daily.
"""
import sys
import os
import time
import logging

# Add the backend directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.scheduler.crop_scheduler import start_scheduler, stop_scheduler
from app.database.mongodb import close_mongo_connection

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scheduler_daemon.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

def main():
    """Main function to run the scheduler"""
    print("="*60)
    print("🌾 FARMER PROJECT - CROP PRICE AUTOMATIC UPDATER")
    print("="*60)
    print("📅 Schedule: Every day at 12:00 AM and 12:00 PM")
    print("💡 Press Ctrl+C to stop")
    print("="*60)
    
    try:
        # Start the scheduler
        start_scheduler()
        
        # Keep the script alive
        while True:
            time.sleep(10)  # Check every 10 seconds
            
    except KeyboardInterrupt:
        print("\n\n⚠️ Received shutdown signal...")
        logger.info("Shutting down scheduler...")
        stop_scheduler()
        close_mongo_connection()
        print("✅ Scheduler stopped successfully")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        stop_scheduler()
        close_mongo_connection()
        sys.exit(1)

if __name__ == "__main__":
    main()