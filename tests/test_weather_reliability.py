# tests/test_weather_reliability.py
import sys
import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock

# Add root folder to python path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(backend_root)

from app.routes.weather_routes import validate_location
from fastapi import HTTPException
from fastapi.testclient import TestClient
from main import app

class TestWeatherValidation(unittest.TestCase):
    """Unit tests for weather inputs and coordinate validations"""

    def test_valid_locations(self):
        # Should execute without raising HTTPExceptions
        try:
            validate_location("Rajkot")
            validate_location("Ahmedabad")
            validate_location("Junagadh")
            validate_location("21.52,70.46") # Valid coordinates representation
            validate_location(" 0.0 , 0.0 ")
        except HTTPException:
            self.fail("validate_location raised HTTPException on valid input")

    def test_invalid_location_names(self):
        # Empty or too short
        with self.assertRaises(HTTPException) as ctx:
            validate_location("")
        self.assertEqual(ctx.exception.status_code, 400)

        with self.assertRaises(HTTPException) as ctx:
            validate_location("a")
        self.assertEqual(ctx.exception.status_code, 400)

    def test_invalid_coordinates(self):
        # Latitude out of bounds
        with self.assertRaises(HTTPException) as ctx:
            validate_location("95.0,70.46")
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("Latitude", ctx.exception.detail)

        # Longitude out of bounds
        with self.assertRaises(HTTPException) as ctx:
            validate_location("21.52,-185.0")
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("Longitude", ctx.exception.detail)

        # Non-numeric coordinate values
        with self.assertRaises(HTTPException) as ctx:
            validate_location("abc,70.46")
        self.assertEqual(ctx.exception.status_code, 400)


class TestWeatherRuleEngineUnit(unittest.TestCase):
    """Unit tests for the WeatherRuleEngine logic"""

    def setUp(self):
        from app.services.weather_rule_engine import weather_rule_engine
        self.engine = weather_rule_engine

    def test_evaluate_condition_gte(self):
        forecast = {"chance_of_rain": 85}
        cond = {"field": "chance_of_rain", "operator": "gte", "value": 80}
        self.assertTrue(self.engine.evaluate_condition(forecast, cond))

        forecast = {"chance_of_rain": 70}
        self.assertFalse(self.engine.evaluate_condition(forecast, cond))

    def test_evaluate_condition_contains(self):
        forecast = {"condition": "Light rain shower with thunder"}
        cond = {"field": "condition", "operator": "contains", "value": "thunder"}
        self.assertTrue(self.engine.evaluate_condition(forecast, cond))

        forecast = {"condition": "Clear sunny day"}
        self.assertFalse(self.engine.evaluate_condition(forecast, cond))


class TestWeatherAPIRoutes(unittest.TestCase):
    """Integration/Route tests utilizing TestClient"""

    def setUp(self):
        self.client = TestClient(app)

    @patch('app.services.weather_service.weather_service.get_current_weather')
    def test_get_live_weather_success(self, mock_get):
        mock_get.return_value = {
            "location": "Rajkot",
            "temperature": 32.5,
            "humidity": 60,
            "wind_kph": 12.0,
            "condition": "Sunny",
            "icon": "//icon.png",
            "uv_index": 5.0,
            "is_mock": False
        }

        response = self.client.get("/api/weather/live/Rajkot")
        self.assertEqual(response.status_code, 200)
        json_data = response.json()
        self.assertTrue(json_data["success"])
        self.assertEqual(json_data["data"]["location"], "Rajkot")

    def test_get_live_weather_invalid_location(self):
        # Too short location (length 1) triggers FastAPI's Path validation (422)
        response = self.client.get("/api/weather/live/1")
        self.assertEqual(response.status_code, 422)
        
        # Valid length but empty spaces triggers our validate_location (400)
        response_spaces = self.client.get("/api/weather/live/   ")
        self.assertEqual(response_spaces.status_code, 400)

    def test_get_live_weather_invalid_coords(self):
        response = self.client.get("/api/weather/live/105.2,70.46") # lat out of bounds
        self.assertEqual(response.status_code, 400)
        self.assertIn("Latitude must be between -90 and 90", response.json()["detail"])

    @patch('app.repositories.weather_repository.weather_repository.get_recommendations')
    def test_get_recommendations_route(self, mock_get_recs):
        mock_get_recs.return_value = [
            {
                "recommendation_id": "mock_rec_id",
                "location": "Rajkot",
                "crop_type": "groundnut",
                "category": "Irrigation",
                "priority": "medium",
                "title": "Avoid Irrigation Today",
                "description": "Rain tomorrow",
                "recommendation": "Avoid irrigating fields.",
                "forecast_date": "2026-07-06"
            }
        ]

        response = self.client.get("/api/weather/recommendations", params={"location": "Rajkot", "crop_type": "groundnut"})
        self.assertEqual(response.status_code, 200)
        json_data = response.json()
        self.assertTrue(json_data["success"])
        self.assertEqual(len(json_data["data"]["recommendations"]), 1)
        self.assertEqual(json_data["data"]["recommendations"][0]["crop_type"], "groundnut")


if __name__ == "__main__":
    unittest.main()
