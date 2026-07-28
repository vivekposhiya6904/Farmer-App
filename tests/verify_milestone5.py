# tests/verify_milestone5.py
import sys
import os
import time

# Add root folder to python path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(backend_root)

from fastapi.testclient import TestClient
from main import app
from app.database.mongodb import connect_to_mongo, get_db

def clean_database(user_id):
    """Purge test data for clean slate"""
    db = get_db()
    db["weather_preferences"].delete_many({"user_id": user_id})
    db["user_saved_locations"].delete_many({"user_id": user_id})
    db["weather_notification_queue"].delete_many({"user_id": user_id})
    db["weather_notification_history"].delete_many({"user_id": user_id})
    db["weather_summaries"].delete_many({"location": {"$in": ["Rajkot", "Junagadh"]}})

def main():
    print("=" * 65)
    print("WEATHER PERSONALIZATION SYSTEM (MILESTONE 5) - INTEGRATION TEST")
    print("=" * 65)
    
    # 1. Connect to MongoDB
    print("Connecting to MongoDB...")
    connect_to_mongo()
    
    client = TestClient(app)
    
    # Create a test user via auth endpoint or mock login
    # Let's register a unique user
    test_email = f"test_personalize_{int(time.time())}@farmer.com"
    test_mobile = f"998877{str(int(time.time()))[-4:]}"
    print(f"Registering test user: {test_email} / {test_mobile}")
    
    register_response = client.post("/api/auth/register", json={
        "full_name": "Test Farmer",
        "email": test_email,
        "mobile": test_mobile,
        "password": "SecurePassword123!",
        "confirm_password": "SecurePassword123!"
    })
    
    print(f"Register status: {register_response.status_code}")
    assert register_response.status_code == 201, f"User registration failed: {register_response.text}"
    
    auth_data = register_response.json()
    token = auth_data["access_token"]
    user_id = auth_data["user"]["id"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # Clean previous records if any
    clean_database(user_id)
    
    try:
        # --- TEST 1: Manage Weather Preferences ---
        print("\n[TEST 1] POST /api/weather/preferences")
        pref_payload = {
            "preferred_language": "gu",
            "default_location": "Junagadh",
            "district": "Junagadh",
            "village": "Bilkha",
            "gps_coordinates": {
                "latitude": 21.52,
                "longitude": 70.46
            },
            "temperature_unit": "C",
            "notification_enabled": True,
            "preferred_notification_time": "07:30"
        }
        res_post_prefs = client.post("/api/weather/preferences", json=pref_payload, headers=headers)
        print(f"POST status: {res_post_prefs.status_code}")
        assert res_post_prefs.status_code == 201
        
        print("\nGET /api/weather/preferences")
        res_get_prefs = client.get("/api/weather/preferences", headers=headers)
        print(f"GET status: {res_get_prefs.status_code}")
        assert res_get_prefs.status_code == 200
        get_data = res_get_prefs.json()["data"]
        assert get_data["preferred_language"] == "gu"
        assert get_data["preferred_notification_time"] == "07:30"
        
        print("\nPUT /api/weather/preferences")
        update_payload = {
            "preferred_language": "en",
            "preferred_notification_time": "08:15"
        }
        res_put_prefs = client.put("/api/weather/preferences", json=update_payload, headers=headers)
        print(f"PUT status: {res_put_prefs.status_code}")
        assert res_put_prefs.status_code == 200
        assert res_put_prefs.json()["data"]["preferred_language"] == "en"
        assert res_put_prefs.json()["data"]["preferred_notification_time"] == "08:15"
        
        # --- TEST 2: Multiple Saved Locations ---
        print("\n[TEST 2] Add Saved Locations")
        loc1 = {
            "location_name": "Rajkot",
            "latitude": 22.30,
            "longitude": 70.80,
            "district": "Rajkot",
            "state": "Gujarat",
            "country": "India",
            "nickname": "Farm Home",
            "is_default": False
        }
        loc2 = {
            "location_name": "Junagadh",
            "latitude": 21.52,
            "longitude": 70.46,
            "district": "Junagadh",
            "state": "Gujarat",
            "country": "India",
            "nickname": "Mango Orchard",
            "is_default": True
        }
        
        res_loc1 = client.post("/api/weather/locations", json=loc1, headers=headers)
        print(f"Add location 1 status: {res_loc1.status_code}")
        assert res_loc1.status_code == 201
        loc1_id = res_loc1.json()["data"]["location_id"]
        
        res_loc2 = client.post("/api/weather/locations", json=loc2, headers=headers)
        print(f"Add location 2 status: {res_loc2.status_code}")
        assert res_loc2.status_code == 201
        loc2_id = res_loc2.json()["data"]["location_id"]
        
        print("\nList Saved Locations")
        res_list = client.get("/api/weather/locations", headers=headers)
        print(f"List status: {res_list.status_code}")
        assert res_list.status_code == 200
        saved_list = res_list.json()["data"]
        print(f"Locations saved: {len(saved_list)}")
        assert len(saved_list) == 2
        
        # Verify Default Sync with Preferences
        res_prefs_sync = client.get("/api/weather/preferences", headers=headers)
        prefs_data = res_prefs_sync.json()["data"]
        print(f"Synced default location preference: {prefs_data.get('default_location')}")
        assert prefs_data.get("default_location") == "Junagadh"
        
        print("\nSet Location 1 as default")
        res_default = client.post(f"/api/weather/locations/{loc1_id}/default", headers=headers)
        print(f"Set default status: {res_default.status_code}")
        assert res_default.status_code == 200
        
        # Verify new default preference
        res_prefs_sync2 = client.get("/api/weather/preferences", headers=headers)
        assert res_prefs_sync2.json()["data"]["default_location"] == "Rajkot"
        print("Default location successfully synced to Rajkot.")
        
        # --- TEST 3: Personalized Dashboard ---
        print("\n[TEST 3] GET /api/weather/dashboard")
        res_dash = client.get("/api/weather/dashboard", headers=headers)
        print(f"Dashboard status: {res_dash.status_code}")
        assert res_dash.status_code == 200
        dash_data = res_dash.json()["data"]
        print(f"Dashboard Location Name: {dash_data['location_details']['location_name']}")
        print(f"Dashboard Location Nickname: {dash_data['location_details']['nickname']}")
        assert dash_data["location_details"]["location_name"] == "Rajkot"
        assert dash_data["location_details"]["nickname"] == "Farm Home"
        print(f"Dashboard Summary: {dash_data['weather_summary']}")
        print(f"Next Rain Time: {dash_data['next_rain_time']}")
        print(f"Sunrise: {dash_data['sunrise']} | Sunset: {dash_data['sunset']}")
        
        # --- TEST 4: Scheduler & Notification Queue pipeline ---
        print("\n[TEST 4] Triggering Weather Scheduler Personalization Pipeline...")
        from app.services.weather_personalization_service import weather_personalization_service
        import asyncio
        loop = asyncio.new_event_loop()
        pipeline_res = loop.run_until_complete(weather_personalization_service.run_personalization_pipeline())
        loop.close()
        
        print(f"Pipeline results: {pipeline_res}")
        assert pipeline_res["users_processed_successfully"] >= 1
        
        # --- TEST 5: Notification History ---
        print("\n[TEST 5] GET /api/weather/notifications")
        res_notif = client.get("/api/weather/notifications", headers=headers)
        print(f"Notification History status: {res_notif.status_code}")
        assert res_notif.status_code == 200
        notifications = res_notif.json()["data"]
        print(f"Notifications generated: {len(notifications)}")
        assert len(notifications) > 0
        
        # Print details of the first notification
        notif_sample = notifications[0]
        notif_id = notif_sample["notification_id"]
        print(f"Sample Notification Title: {notif_sample['title']}")
        print(f"Sample Notification Body: {notif_sample['body']}")
        print(f"Sample Notification Type: {notif_sample['type']}")
        
        print(f"\nGET /api/weather/notifications/{notif_id}")
        res_details = client.get(f"/api/weather/notifications/{notif_id}", headers=headers)
        print(f"Details status: {res_details.status_code}")
        assert res_details.status_code == 200
        assert res_details.json()["data"]["title"] == notif_sample["title"]
        
        print(f"\nDELETE /api/weather/notifications/{notif_id}")
        res_del_notif = client.delete(f"/api/weather/notifications/{notif_id}", headers=headers)
        print(f"Delete status: {res_del_notif.status_code}")
        assert res_del_notif.status_code == 200
        
        # Confirm deleted
        res_details_check = client.get(f"/api/weather/notifications/{notif_id}", headers=headers)
        assert res_details_check.status_code == 404
        print("Notification history item deleted successfully.")
        
        print("\n" + "=" * 65)
        print("SUCCESS! Weather Personalization System is fully verified.")
        print("=" * 65)
        
    finally:
        # Cleanup test user database entries
        clean_database(user_id)

if __name__ == "__main__":
    main()
