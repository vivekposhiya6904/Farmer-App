# app/services/crop_rule_engine.py
import logging
from datetime import datetime, time, timedelta
from typing import Dict, Any, List, Optional
from app.repositories.weather_repository import weather_repository

logger = logging.getLogger(__name__)

class CropRuleEngine:
    """Configurable and extensible agricultural rule engine for crop-specific advisories."""
    
    @staticmethod
    def evaluate_condition(forecast_day: Dict[str, Any], condition: Dict[str, Any]) -> bool:
        """
        Evaluates a single condition against forecast day parameters.
        Example condition: {"parameter": "chance_of_rain", "operator": ">", "value": 70}
        """
        param = condition.get("parameter")
        operator = condition.get("operator")
        value = condition.get("value")
        
        if param not in forecast_day:
            return False
            
        actual_val = forecast_day[param]
        
        try:
            # Type casting to match float/int comparison
            if isinstance(value, (int, float)) and isinstance(actual_val, (int, float)):
                actual_val = float(actual_val)
                value = float(value)
            else:
                actual_val = str(actual_val)
                value = str(value)
                
            if operator == ">":
                return actual_val > value
            elif operator == "<":
                return actual_val < value
            elif operator == ">=":
                return actual_val >= value
            elif operator == "<=":
                return actual_val <= value
            elif operator == "==":
                return actual_val == value
            else:
                logger.warning(f"CropRuleEngine: Unknown operator '{operator}'")
                return False
        except Exception as e:
            logger.error(f"CropRuleEngine: Error evaluating condition {condition}: {e}")
            return False

    @classmethod
    def evaluate_rule(cls, forecast_day: Dict[str, Any], rule: Dict[str, Any], growth_stage: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Evaluates a full rule against forecast day parameters.
        If conditions are met, returns the compiled advisory dict.
        """
        rule_crop = rule.get("crop_type", "").lower()
        rule_stage = rule.get("growth_stage", "any").lower()
        
        # Check growth stage if rule restricts it
        if rule_stage != "any" and growth_stage:
            if rule_stage != growth_stage.lower():
                return None
                
        # Evaluate conditions list
        conditions = rule.get("conditions", [])
        if not conditions:
            return None
            
        for cond in conditions:
            if not cls.evaluate_condition(forecast_day, cond):
                return None
                
        # If all conditions pass, build the advisory
        forecast_date_str = forecast_day.get("forecast_date")
        
        # Calculate expiry: end of that forecast day
        try:
            date_parsed = datetime.strptime(forecast_date_str, "%Y-%m-%d")
            expiry = datetime.combine(date_parsed.date(), time(23, 59, 59))
        except Exception:
            expiry = datetime.utcnow() + timedelta(days=1)
            
        # Safely format strings
        reason_template = rule.get("reason", "")
        rec_template = rule.get("recommendation", "")
        
        # Context for formatting
        format_context = {
            "forecast_date": forecast_date_str,
            "max_temp_c": forecast_day.get("max_temp_c", 0.0),
            "min_temp_c": forecast_day.get("min_temp_c", 0.0),
            "avg_temp_c": forecast_day.get("avg_temp_c", 0.0),
            "chance_of_rain": forecast_day.get("chance_of_rain", 0),
            "humidity": forecast_day.get("humidity", 0),
            "wind_kph": forecast_day.get("wind_kph", 0.0),
            "condition": forecast_day.get("condition", "Unknown")
        }
        
        try:
            reason = reason_template.format(**format_context)
            recommendation = rec_template.format(**format_context)
        except Exception as format_err:
            logger.warning(f"CropRuleEngine: Formatting error in rule {rule.get('rule_id')}: {format_err}")
            reason = reason_template
            recommendation = rec_template
            
        return {
            "location": forecast_day.get("location"),
            "crop_type": rule_crop,
            "rule_id": rule.get("rule_id"),
            "severity": rule.get("severity", "info"),
            "title": rule.get("title", "Advisory"),
            "recommendation": recommendation,
            "reason": reason,
            "weather_factor": rule.get("weather_factor", "General"),
            "forecast_date": forecast_date_str,
            "generated_time": datetime.utcnow(),
            "expiry": expiry
        }

    @classmethod
    def run_rules(cls, location: str, forecast_data: List[Dict[str, Any]], user_crops_stages: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
        """
        Runs all registered rules in crop_rules collection against 7-day forecast.
        Optional user_crops_stages is a mapping of {"crop_name": "growth_stage"}.
        """
        logger.info(f"🌿 CropRuleEngine: Evaluating rules for location: {location}...")
        rules = weather_repository.get_all_crop_rules()
        
        if not rules:
            logger.warning("CropRuleEngine: No crop rules found in DB. Skipping.")
            return []
            
        generated_advisories = []
        
        for day in forecast_data:
            # Set target day location
            day["location"] = location
            
            for rule in rules:
                crop = rule.get("crop_type", "").lower()
                
                # Check user specific growth stage if available
                stage = None
                if user_crops_stages:
                    stage = user_crops_stages.get(crop)
                    
                advisory = cls.evaluate_rule(day, rule, growth_stage=stage)
                if advisory:
                    generated_advisories.append(advisory)
                    
        if generated_advisories:
            saved = weather_repository.save_crop_advisories_bulk(generated_advisories)
            logger.info(f"CropRuleEngine: Generated and saved {saved} crop advisories for {location}.")
            
        return generated_advisories
