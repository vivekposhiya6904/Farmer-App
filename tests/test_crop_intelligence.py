# tests/test_crop_intelligence.py
import sys
import os
import unittest
from datetime import datetime
from unittest.mock import patch, MagicMock

# Add root folder to python path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(backend_root)

from app.services.crop_intelligence_service import crop_intelligence_service
from fastapi import HTTPException
from fastapi.testclient import TestClient
from main import app
from app.utils.auth_middleware import get_current_user, JWTBearer

class TestCropIntelligenceUnit(unittest.TestCase):
    """Unit tests for CropIntelligenceService calculations"""

    def setUp(self):
        self.service = crop_intelligence_service

    def test_calculate_price_stability(self):
        # Stable prices (no variance) -> stability should be 1.0
        prices_stable = [7000.0, 7000.0, 7000.0]
        self.assertEqual(self.service.calculate_price_stability(prices_stable), 1.0)

        # Varied prices -> stability should be less than 1.0 but greater than 0.0
        prices_varied = [6000.0, 7000.0, 8000.0]
        stability = self.service.calculate_price_stability(prices_varied)
        self.assertTrue(0.0 < stability < 1.0)

        # Volatile prices -> stability should be lower
        prices_volatile = [4000.0, 8000.0, 2000.0]
        stability_vol = self.service.calculate_price_stability(prices_volatile)
        self.assertTrue(stability_vol < stability)

    def test_calculate_price_stability_empty(self):
        self.assertEqual(self.service.calculate_price_stability([]), 1.0)
        self.assertEqual(self.service.calculate_price_stability([7000.0]), 1.0)


class TestCropAPIRoutes(unittest.TestCase):
    """Integration/Route tests utilizing TestClient and dependency overrides"""

    def setUp(self):
        self.client = TestClient(app)
        
        # Override get_current_user dependency
        app.dependency_overrides[get_current_user] = lambda: {"id": "test_user_id", "email": "test@example.com"}
        
        # Mock auth_service.get_current_user to bypass db validation of JWTBearer
        self.auth_patcher = patch('app.services.auth_service.auth_service.get_current_user')
        self.mock_auth = self.auth_patcher.start()
        self.mock_auth.return_value = (True, {"id": "test_user_id", "email": "test@example.com"}, None)

    def tearDown(self):
        app.dependency_overrides.clear()
        self.auth_patcher.stop()

    @patch('app.services.crop_intelligence_service.crop_intelligence_service.get_top_markets')
    def test_get_top_markets_success(self, mock_top):
        mock_top.return_value = [
            {
                "rank": 1,
                "market": "Rajkot APMC",
                "district": "Rajkot",
                "current_price": 7250.0,
                "average_price": 7210.0,
                "trend_direction": "Increasing",
                "percentage_change": 2.5,
                "stability_score": 0.95,
                "score": 92.4,
                "recommendation": "Good Time To Sell"
            }
        ]

        response = self.client.get("/api/crops/top-markets", params={"commodity": "Groundnut", "district": "Rajkot"})
        self.assertEqual(response.status_code, 200)
        json_data = response.json()
        self.assertTrue(json_data["success"])
        self.assertEqual(json_data["data"]["commodity"], "Groundnut")
        self.assertEqual(len(json_data["data"]["markets"]), 1)
        self.assertEqual(json_data["data"]["markets"][0]["market"], "Rajkot APMC")

    @patch('app.services.crop_intelligence_service.crop_intelligence_service.get_insights')
    def test_get_crop_insights_success(self, mock_insights):
        mock_insights.return_value = {
            "commodity": "Groundnut",
            "district": "Rajkot",
            "last_updated": datetime.utcnow().isoformat(),
            "trends": {
                "daily": {"difference": 50.0, "percentage_change": 0.7, "direction": "Increasing"},
                "weekly": {"difference": 250.0, "percentage_change": 3.5, "direction": "Increasing"},
                "monthly": {"difference": 400.0, "percentage_change": 5.8, "direction": "Increasing"},
                "moving_averages": {"ma_7": 7200.0, "ma_30": 7100.0},
                "statistics_30_days": {"average_price": 7150.0, "minimum_price": 6800.0, "maximum_price": 7400.0, "stability_score": 0.96}
            },
            "best_market": {
                "market": "Rajkot APMC",
                "modal_price": 7250.0,
                "reason": "Highest price score and stable weekly trend."
            },
            "selling_recommendation": {
                "decision": "Good Time To Sell",
                "reasons": ["Price rose 3.5% this week.", "Price is above the 7-day MA."]
            },
            "insights_summary": "Groundnut prices rose 3.5% this week. Rajkot is the best market."
        }

        response = self.client.get("/api/crops/insights", params={"commodity": "Groundnut", "district": "Rajkot"})
        self.assertEqual(response.status_code, 200)
        json_data = response.json()
        self.assertTrue(json_data["success"])
        self.assertEqual(json_data["data"]["commodity"], "Groundnut")
        self.assertEqual(json_data["data"]["selling_recommendation"]["decision"], "Good Time To Sell")

    @patch('app.services.crop_intelligence_service.crop_intelligence_service.add_subscription')
    def test_create_subscription_success(self, mock_add):
        mock_add.return_value = {
            "id": "mock_sub_id",
            "user_id": "test_user_id",
            "commodity": "Cotton",
            "market": "Rajkot APMC",
            "price_threshold": 7000.0,
            "condition": "greater_than",
            "is_active": True
        }

        req_body = {
            "commodity": "Cotton",
            "price_threshold": 7000.0,
            "condition": "greater_than",
            "market": "Rajkot APMC"
        }

        headers = {"Authorization": "Bearer mock_token"}
        response = self.client.post("/api/crops/subscriptions", json=req_body, headers=headers)
        self.assertEqual(response.status_code, 201)
        json_data = response.json()
        self.assertTrue(json_data["success"])
        self.assertEqual(json_data["data"]["commodity"], "Cotton")
        self.assertEqual(json_data["data"]["price_threshold"], 7000.0)

    @patch('app.services.crop_intelligence_service.crop_intelligence_service.get_subscriptions')
    def test_get_subscriptions_success(self, mock_get):
        mock_get.return_value = [
            {
                "id": "mock_sub_id",
                "commodity": "Cotton",
                "price_threshold": 7000.0,
                "condition": "greater_than",
                "market": "Rajkot APMC"
            }
        ]

        headers = {"Authorization": "Bearer mock_token"}
        response = self.client.get("/api/crops/subscriptions", headers=headers)
        self.assertEqual(response.status_code, 200)
        json_data = response.json()
        self.assertTrue(json_data["success"])
        self.assertEqual(len(json_data["data"]), 1)
        self.assertEqual(json_data["data"][0]["commodity"], "Cotton")

    @patch('app.services.crop_intelligence_service.crop_intelligence_service.add_favorite')
    def test_add_favorite_success(self, mock_fav):
        mock_fav.return_value = {
            "id": "mock_fav_id",
            "user_id": "test_user_id",
            "commodity": "Cotton"
        }

        headers = {"Authorization": "Bearer mock_token"}
        response = self.client.post("/api/crops/favorites", json={"commodity": "Cotton"}, headers=headers)
        self.assertEqual(response.status_code, 201)
        json_data = response.json()
        self.assertTrue(json_data["success"])
        self.assertEqual(json_data["data"]["commodity"], "Cotton")


if __name__ == "__main__":
    unittest.main()
