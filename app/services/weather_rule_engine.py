# app/services/weather_rule_engine.py
import logging
from datetime import datetime, time
from typing import Dict, Any, List, Optional
from app.config.weather_rules import GENERAL_RULES, CROP_RULES
from app.repositories.weather_repository import weather_repository

logger = logging.getLogger(__name__)

class WeatherRuleEngine:
    """
    Intelligent Weather Rule Engine for evaluating forecast conditions
    and generating agronomic alerts and recommendations.
    """

    @staticmethod
    def evaluate_condition(forecast: Dict[str, Any], condition: Dict[str, Any]) -> bool:
        """
        Evaluate a single weather condition against forecast values.
        """
        field = condition.get("field")
        operator = condition.get("operator")
        target_value = condition.get("value")

        if field not in forecast:
            return False

        value = forecast[field]
        if value is None:
            return False

        try:
            if operator == "gte":
                return float(value) >= float(target_value)
            elif operator == "gt":
                return float(value) > float(target_value)
            elif operator == "lte":
                return float(value) <= float(target_value)
            elif operator == "lt":
                return float(value) < float(target_value)
            elif operator == "eq":
                if isinstance(value, str):
                    return str(value).lower() == str(target_value).lower()
                return float(value) == float(target_value)
            elif operator == "contains":
                return str(target_value).lower() in str(value).lower()
        except (ValueError, TypeError) as e:
            logger.warning(f"Error casting value in condition evaluation: {field}={value}, target={target_value}: {e}")
            return False

        return False

    @staticmethod
    def evaluate_rule_conditions(forecast: Dict[str, Any], conditions: List[Dict[str, Any]]) -> bool:
        """
        Evaluate a list of conditions (logical AND).
        """
        if not conditions:
            return False
        return all(WeatherRuleEngine.evaluate_condition(forecast, cond) for cond in conditions)

    def process_weather_rules(self, location: str, forecast_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Process weather rules on forecast data and save alerts/recommendations.
        """
        logger.info(f"🧠 Rule Engine: Processing weather rules for location: {location}")
        
        alerts_generated = 0
        recommendations_generated = 0
        
        for day in forecast_data:
            forecast_date_str = day.get("forecast_date")
            if not forecast_date_str:
                logger.warning(f"Rule Engine: Skipping day with missing forecast_date for {location}")
                continue

            try:
                # Parse date to compute expiration (end of the forecast day)
                date_parsed = datetime.strptime(forecast_date_str, "%Y-%m-%d")
                expires_at = datetime.combine(date_parsed.date(), time(23, 59, 59))
            except Exception as e:
                logger.error(f"Rule Engine: Error parsing date {forecast_date_str}: {e}")
                expires_at = datetime.utcnow()

            # Ensure all values are present/safe (Features 10: Validation)
            normalized_day = {
                "location": location,
                "forecast_date": forecast_date_str,
                "max_temp_c": day.get("max_temp_c", 0.0),
                "min_temp_c": day.get("min_temp_c", 0.0),
                "avg_temp_c": day.get("avg_temp_c", 0.0),
                "chance_of_rain": day.get("chance_of_rain", 0),
                "humidity": day.get("humidity", 0),
                "wind_kph": day.get("wind_kph", 0.0),
                "condition": day.get("condition", "Unknown"),
                "uv_index": day.get("uv_index", day.get("uv", 0.0))  # support uv alias
            }

            # 1. Evaluate General Alert Rules
            for rule in GENERAL_RULES:
                if self.evaluate_rule_conditions(normalized_day, rule["conditions"]):
                    try:
                        desc = rule["description_template"].format(**normalized_day)
                        rec = rule["recommendation_template"].format(**normalized_day)
                    except KeyError as e:
                        logger.warning(f"Formatting failed for alert rule {rule['id']}: {e}")
                        desc = rule["description_template"]
                        rec = rule["recommendation_template"]

                    alert_doc = {
                        "location": location,
                        "forecast_date": forecast_date_str,
                        "alert_type": rule["alert_type"],
                        "severity": rule["severity"],
                        "title": rule["title"],
                        "description": desc,
                        "recommendation": rec,
                        "generated_at": datetime.utcnow(),
                        "expires_at": expires_at,
                        "is_active": True,
                        
                        # Legacy fields for backward compatibility
                        "notification_type": rule["alert_type"],
                        "message": desc,
                        "chance_of_rain": normalized_day["chance_of_rain"],
                        "created_at": datetime.utcnow(),
                        "sent": False
                    }
                    
                    try:
                        saved = weather_repository.save_alert(alert_doc)
                        if saved:
                            alerts_generated += 1
                    except Exception as e:
                        logger.error(f"Rule Engine: Failed to save alert for {location} on {forecast_date_str}: {e}")

            # 2. Evaluate Crop-Specific Rules
            for crop_type, rules in CROP_RULES.items():
                for rule in rules:
                    if self.evaluate_rule_conditions(normalized_day, rule["conditions"]):
                        try:
                            desc = rule["description_template"].format(**normalized_day)
                        except KeyError as e:
                            logger.warning(f"Formatting failed for crop rule {rule['id']}: {e}")
                            desc = rule["description_template"]

                        rec_doc = {
                            "location": location,
                            "crop_type": crop_type,
                            "category": rule["category"],
                            "forecast_date": forecast_date_str,
                            "priority": rule["priority"],
                            "title": rule["title"],
                            "description": desc,
                            "recommendation": rule["recommendation"],
                            "generated_at": datetime.utcnow(),
                            "expires_at": expires_at
                        }
                        
                        try:
                            saved = weather_repository.save_recommendation(rec_doc)
                            if saved:
                                recommendations_generated += 1
                        except Exception as e:
                            logger.error(f"Rule Engine: Failed to save recommendation for {location} on {forecast_date_str}: {e}")

        logger.info(f"✅ Rule Engine: Completed processing for {location}. Generated {alerts_generated} alerts and {recommendations_generated} recommendations.")
        return {
            "location": location,
            "alerts_generated": alerts_generated,
            "recommendations_generated": recommendations_generated
        }

# Singleton instance
weather_rule_engine = WeatherRuleEngine()
