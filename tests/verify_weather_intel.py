# tests/verify_weather_intel.py
import sys
import os
import asyncio
from datetime import datetime

# Add Backend root to python path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(backend_root)

from app.database.mongodb import connect_to_mongo, get_db
from app.services.weather_service import weather_service
from app.repositories.weather_repository import weather_repository
from app.config.settings import settings

async def main():
    print("=" * 60)
    print("WEATHER INTELLIGENCE ENGINE - VERIFICATION SCRIPT")
    print("=" * 60)
    
    # 1. Connect to MongoDB
    print("Connecting to MongoDB...")
    try:
        db = connect_to_mongo()
        print("[OK] Connected to MongoDB.")
    except Exception as e:
        print(f"[ERROR] Connection failed: {e}")
        return
        
    test_location = "Junagadh"
    print(f"\nClearing previous test data for: {test_location}")
    
    # Clean previous test entries
    db["weather_forecasts"].delete_many({"location": test_location})
    db["weather_notifications"].delete_many({"location": test_location})
    db["weather_recommendations"].delete_many({"location": test_location})
    
    # 2. Trigger weather save forecast
    print(f"\nTriggering forecast fetch and save for {test_location}...")
    saved_count = await weather_service.save_forecast(test_location, 7)
    print(f"[OK] Saved {saved_count} forecast days.")
    
    # 3. Verify forecast documents in DB
    forecasts = list(db["weather_forecasts"].find({"location": test_location}))
    print(f"\nChecking weather_forecasts collection:")
    print(f"Found {len(forecasts)} forecasts.")
    if forecasts:
        print(f"Example forecast keys: {list(forecasts[0].keys())}")
        if "uv_index" in forecasts[0]:
            print(f"[OK] uv_index is populated: {forecasts[0]['uv_index']}")
        else:
            print("[ERROR] uv_index field missing in forecast record.")
            
    # 4. Verify weather alerts in DB
    alerts = list(db["weather_notifications"].find({"location": test_location}))
    print(f"\nChecking weather_notifications collection:")
    print(f"Found {len(alerts)} alerts.")
    for alert in alerts:
        print(f" - Alert: {alert.get('alert_type')} ({alert.get('severity')}) - {alert.get('title')}")
        print(f"   Description: {alert.get('description')}")
        print(f"   Recommendation: {alert.get('recommendation')}")
        print(f"   Legacy message: {alert.get('message')}")
        print(f"   Legacy notification_type: {alert.get('notification_type')}")
        print(f"   Legacy sent: {alert.get('sent')}")
        print(f"   is_active: {alert.get('is_active')}, expires_at: {alert.get('expires_at')}")
        
    # 5. Verify farming recommendations in DB
    recs = list(db["weather_recommendations"].find({"location": test_location}))
    print(f"\nChecking weather_recommendations collection:")
    print(f"Found {len(recs)} recommendations.")
    for rec in recs:
        print(f" - Recommendation [{rec.get('crop_type')}]: {rec.get('category')} - {rec.get('title')}")
        print(f"   Description: {rec.get('description')}")
        print(f"   Advice: {rec.get('recommendation')}")
        print(f"   Expires: {rec.get('expires_at')}")
        
    # 6. Verify forecast route integration
    print(f"\nTesting get_forecast_with_cache integration...")
    result = await weather_service.get_forecast_with_cache(test_location, 7)
    
    # Retrieve alerts and recommendations via repositories as routes would
    fetched_alerts = weather_repository.get_notifications_by_location(test_location)
    fetched_recs = weather_repository.get_recommendations(test_location)
    
    print(f"Route forecast items count: {len(result.get('forecast', []))}")
    print(f"Route alerts count: {len(fetched_alerts)}")
    print(f"Route recommendations count: {len(fetched_recs)}")
    
    if len(fetched_alerts) > 0 and len(fetched_recs) > 0:
        print("\nSUCCESS! Weather Intelligence Engine fully verified.")
    else:
        print("\nWARNING: Verification complete. Check mock forecast values if no rules were matched.")

if __name__ == "__main__":
    asyncio.run(main())
