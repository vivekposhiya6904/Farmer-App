# tests/verify_milestone4.py
import sys
import os

# Add root folder to python path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(backend_root)

from fastapi.testclient import TestClient
from main import app
from app.database.mongodb import connect_to_mongo

def main():
    print("=" * 60)
    print("WEATHER INTEL MILESTONE 4 - INTEGRATION TEST")
    print("=" * 60)
    
    # 1. Connect to MongoDB
    print("Connecting to MongoDB...")
    connect_to_mongo()
    
    client = TestClient(app)
    test_location = "Junagadh"
    
    # 2. Test insights endpoint
    print(f"\n[TEST 1] GET /api/weather/insights?location={test_location}")
    response = client.get("/api/weather/insights", params={"location": test_location})
    print(f"Status Code: {response.status_code}")
    assert response.status_code == 200, "Insights request failed"
    res_data = response.json()
    assert res_data["success"] is True, "Insights success flag is False"
    
    data = res_data["data"]
    print("Today's Summary:")
    print(f" - {data['today_summary']}")
    print(f"Risk Score: {data['risk_score']['risk_score']} ({data['risk_score']['risk_level']})")
    print(f"Reasons: {data['risk_score']['reasons']}")
    print(f"Alerts Count: {len(data['alerts'])}")
    print(f"Farmer Advisories Count: {len(data['farmer_advisories'])}")
    
    best_fw = data["best_farming_window"]
    worst_fw = data["worst_farming_window"]
    print(f"Best Farming Window: {best_fw['date']} with score {best_fw['risk_score']} ({best_fw['risk_level']})")
    print(f"Worst Farming Window: {worst_fw['date']} with score {worst_fw['risk_score']} ({worst_fw['risk_level']})")
    
    # 3. Test timeline endpoint
    print(f"\n[TEST 2] GET /api/weather/timeline?location={test_location}")
    response = client.get("/api/weather/timeline", params={"location": test_location})
    print(f"Status Code: {response.status_code}")
    assert response.status_code == 200, "Timeline request failed"
    timeline_data = response.json()["data"]["timeline"]
    print("Timeline periods keys found:", list(timeline_data.keys()))
    for period in ["morning", "afternoon", "evening", "night"]:
        p = timeline_data[period]
        print(f" - {period.capitalize()}: Temp={p['temperature']}°C, Humidity={p['humidity']}%, Rain={p['rain']}%, Wind={p['wind']} kph, Risk={p['risk_score']} ({p['risk_level']})")
        
    # 4. Test analytics endpoint
    print(f"\n[TEST 3] GET /api/weather/analytics/{test_location}")
    response = client.get(f"/api/weather/analytics/{test_location}")
    print(f"Status Code: {response.status_code}")
    assert response.status_code == 200, "Analytics request failed"
    analytics_data = response.json()["data"]
    print(f"Rain Days count in 7-day outlook: {analytics_data['rain_days']}")
    print(f"Sunny Days count in 7-day outlook: {analytics_data['sunny_days']}")
    print(f"Daily Summary: {analytics_data['daily_summary']}")
    print(f"Monthly Summary: {analytics_data['monthly_summary']}")
    
    print("\n" + "=" * 60)
    print("SUCCESS! All new Milestone 4 endpoints are fully functional and verified.")
    print("=" * 60)

if __name__ == "__main__":
    main()
