# app/services/crop_advisory_framework.py
import logging
from datetime import datetime
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

class BaseCropAdvisoryStrategy:
    """Base strategy class for generating crop-specific weather advisories."""
    
    def get_crop_type(self) -> str:
        """Returns the identifier of the crop (e.g. 'cotton', 'rice')."""
        raise NotImplementedError
        
    def generate_advisory(self, location: str, forecast_day: Dict[str, Any], expires_at: datetime) -> List[Dict[str, Any]]:
        """Generates advisories for a single forecast day."""
        raise NotImplementedError


class CottonAdvisoryStrategy(BaseCropAdvisoryStrategy):
    def get_crop_type(self) -> str:
        return "cotton"
        
    def generate_advisory(self, location: str, forecast_day: Dict[str, Any], expires_at: datetime) -> List[Dict[str, Any]]:
        advisories = []
        chance_of_rain = forecast_day.get("chance_of_rain", 0)
        wind_kph = forecast_day.get("wind_kph", 0.0)
        humidity = forecast_day.get("humidity", 0)
        avg_temp = forecast_day.get("avg_temp_c", 0.0)
        forecast_date = forecast_day.get("forecast_date")
        
        if chance_of_rain >= 75:
            advisories.append({
                "location": location,
                "crop_type": "cotton",
                "category": "Pesticide & Harvesting",
                "forecast_date": forecast_date,
                "priority": "high",
                "title": "Heavy Rain: Delay Spraying and Sowing",
                "description": f"Heavy rain ({chance_of_rain}%) predicted on {forecast_date} will wash away chemicals and waterlog soil.",
                "recommendation": "Delay all pesticide, fertilizer sprays and pickings. Ensure proper drainage in cotton beds.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        if wind_kph >= 25:
            advisories.append({
                "location": location,
                "crop_type": "cotton",
                "category": "Plant Protection",
                "forecast_date": forecast_date,
                "priority": "medium",
                "title": "Strong Wind: Provide Support",
                "description": f"Strong winds of {wind_kph} kph may cause lodging of tall cotton stalks.",
                "recommendation": "Provide structural staking/support to tall plants. Avoid spraying pesticides or fertilizers.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        if humidity >= 80 and 25 <= avg_temp <= 35:
            advisories.append({
                "location": location,
                "crop_type": "cotton",
                "category": "Disease Management",
                "forecast_date": forecast_date,
                "priority": "medium",
                "title": "High Humidity: Boll Rot Risk",
                "description": f"Warm temperatures ({avg_temp}°C) and high humidity ({humidity}%) favor boll rot pathogens.",
                "recommendation": "Inspect crops for signs of fungal infections or boll rot. Ensure good aeration in the crop canopy.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        return advisories


class GroundnutAdvisoryStrategy(BaseCropAdvisoryStrategy):
    def get_crop_type(self) -> str:
        return "groundnut"
        
    def generate_advisory(self, location: str, forecast_day: Dict[str, Any], expires_at: datetime) -> List[Dict[str, Any]]:
        advisories = []
        chance_of_rain = forecast_day.get("chance_of_rain", 0)
        humidity = forecast_day.get("humidity", 0)
        max_temp = forecast_day.get("max_temp_c", 0.0)
        forecast_date = forecast_day.get("forecast_date")
        
        if chance_of_rain >= 60:
            advisories.append({
                "location": location,
                "crop_type": "groundnut",
                "category": "Irrigation",
                "forecast_date": forecast_date,
                "priority": "medium",
                "title": "Rain Looming: Delay Irrigation",
                "description": f"Significant rain chance ({chance_of_rain}%) makes artificial irrigation redundant.",
                "recommendation": "Postpone scheduled irrigation to utilize upcoming rain and save water.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        if humidity >= 80:
            advisories.append({
                "location": location,
                "crop_type": "groundnut",
                "category": "Disease Management",
                "forecast_date": forecast_date,
                "priority": "high",
                "title": "High Humidity: Tikka Leaf Spot Risk",
                "description": f"Elevated humidity ({humidity}%) promotes Cercospora leaf spot disease.",
                "recommendation": "Monitor groundnut leaves for small dark brown circular spots (Tikka disease). Spray bio-fungicides if detected.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        if max_temp >= 38:
            advisories.append({
                "location": location,
                "crop_type": "groundnut",
                "category": "Irrigation & Soil",
                "forecast_date": forecast_date,
                "priority": "medium",
                "title": "Heat Stress: Light Irrigation Required",
                "description": f"Maximum temperature of {max_temp}°C can cause moisture stress during pegging/flowering.",
                "recommendation": "Provide light irrigation during the morning or evening to keep soil moist.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        return advisories


class RiceAdvisoryStrategy(BaseCropAdvisoryStrategy):
    def get_crop_type(self) -> str:
        return "rice"
        
    def generate_advisory(self, location: str, forecast_day: Dict[str, Any], expires_at: datetime) -> List[Dict[str, Any]]:
        advisories = []
        chance_of_rain = forecast_day.get("chance_of_rain", 0)
        humidity = forecast_day.get("humidity", 0)
        max_temp = forecast_day.get("max_temp_c", 0.0)
        min_temp = forecast_day.get("min_temp_c", 0.0)
        forecast_date = forecast_day.get("forecast_date")
        
        if chance_of_rain >= 70:
            advisories.append({
                "location": location,
                "crop_type": "rice",
                "category": "Field Preparation",
                "forecast_date": forecast_date,
                "priority": "info",
                "title": "Heavy Rain: Favorable for Transplanting",
                "description": f"Heavy rain ({chance_of_rain}%) is forecasted, which helps maintain water levels.",
                "recommendation": "Prepare for nursery transplanting. Ensure fields have proper bunding to retain rainwater.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        if chance_of_rain < 20 and humidity < 50 and max_temp >= 35:
            advisories.append({
                "location": location,
                "crop_type": "rice",
                "category": "Irrigation",
                "forecast_date": forecast_date,
                "priority": "medium",
                "title": "Dry Spell: Maintain Water Level",
                "description": f"Hot ({max_temp}°C) and dry weather may dry out paddy fields.",
                "recommendation": "Ensure a standing water depth of 2-5 cm in the rice fields to support growth.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        if min_temp <= 15:
            advisories.append({
                "location": location,
                "crop_type": "rice",
                "category": "Plant Protection",
                "forecast_date": forecast_date,
                "priority": "medium",
                "title": "Cold Conditions: Seedling Protection",
                "description": f"Low temperatures ({min_temp}°C) can delay seedling development.",
                "recommendation": "Monitor nursery beds closely. Cover nurseries during cold nights if feasible.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        return advisories


class WheatAdvisoryStrategy(BaseCropAdvisoryStrategy):
    def get_crop_type(self) -> str:
        return "wheat"
        
    def generate_advisory(self, location: str, forecast_day: Dict[str, Any], expires_at: datetime) -> List[Dict[str, Any]]:
        advisories = []
        min_temp = forecast_day.get("min_temp_c", 0.0)
        max_temp = forecast_day.get("max_temp_c", 0.0)
        forecast_date = forecast_day.get("forecast_date")
        
        if min_temp <= 12 and min_temp > 4:
            advisories.append({
                "location": location,
                "crop_type": "wheat",
                "category": "Irrigation",
                "forecast_date": forecast_date,
                "priority": "info",
                "title": "Cool Weather: Excellent for Tillering",
                "description": f"Cool temperatures ({min_temp}°C) favor wheat tillering stage.",
                "recommendation": "Apply light irrigation at crown root initiation or tillering stages.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        if min_temp <= 4:
            advisories.append({
                "location": location,
                "crop_type": "wheat",
                "category": "Frost Protection",
                "forecast_date": forecast_date,
                "priority": "high",
                "title": "Frost Alert: Protect Wheat Crop",
                "description": f"Near-freezing temperature ({min_temp}°C) indicates high frost danger.",
                "recommendation": "Irrigate the field in the evening to raise the microclimate temperature via moisture heat capacity.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        if max_temp >= 30:
            advisories.append({
                "location": location,
                "crop_type": "wheat",
                "category": "Irrigation & Soil",
                "forecast_date": forecast_date,
                "priority": "medium",
                "title": "Terminal Heat Warning",
                "description": f"Warm temperatures ({max_temp}°C) during grain development can cause premature ripening.",
                "recommendation": "Irrigate crop lightly to cool the soil surface and maintain grain weight.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        return advisories


class BajraAdvisoryStrategy(BaseCropAdvisoryStrategy):
    def get_crop_type(self) -> str:
        return "bajra"
        
    def generate_advisory(self, location: str, forecast_day: Dict[str, Any], expires_at: datetime) -> List[Dict[str, Any]]:
        advisories = []
        chance_of_rain = forecast_day.get("chance_of_rain", 0)
        max_temp = forecast_day.get("max_temp_c", 0.0)
        wind_kph = forecast_day.get("wind_kph", 0.0)
        forecast_date = forecast_day.get("forecast_date")
        
        if chance_of_rain >= 70:
            advisories.append({
                "location": location,
                "crop_type": "bajra",
                "category": "Disease Management",
                "forecast_date": forecast_date,
                "priority": "medium",
                "title": "Rain at Flowering: Ergot Risk",
                "description": f"Rain ({chance_of_rain}%) during flowering can wash pollen and lead to ergot disease.",
                "recommendation": "Inspect panicles regularly. Keep field borders clear of wild grasses.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        if max_temp >= 38:
            advisories.append({
                "location": location,
                "crop_type": "bajra",
                "category": "Irrigation",
                "forecast_date": forecast_date,
                "priority": "info",
                "title": "High Heat: Early Irrigation Recommended",
                "description": f"Extreme heat ({max_temp}°C) during grain filling reduces yields.",
                "recommendation": "Although bajra is drought-resistant, early morning light watering prevents grain shriveling.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        if wind_kph >= 30:
            advisories.append({
                "location": location,
                "crop_type": "bajra",
                "category": "Plant Protection",
                "forecast_date": forecast_date,
                "priority": "medium",
                "title": "High Wind: Lodging Risk",
                "description": f"High winds ({wind_kph} kph) can blow over mature bajra plants.",
                "recommendation": "Delay irrigation to prevent soil loosening. Harvest mature panicles immediately.",
                "generated_at": datetime.utcnow(),
                "expires_at": expires_at
            })
            
        return advisories


class CropAdvisoryManager:
    """Strategy manager that registers and executes crop-specific strategies."""
    
    def __init__(self):
        self._strategies = {}
        # Register default crop strategies
        self.register_strategy(CottonAdvisoryStrategy())
        self.register_strategy(GroundnutAdvisoryStrategy())
        self.register_strategy(RiceAdvisoryStrategy())
        self.register_strategy(WheatAdvisoryStrategy())
        self.register_strategy(BajraAdvisoryStrategy())
        
    def register_strategy(self, strategy: BaseCropAdvisoryStrategy):
        self._strategies[strategy.get_crop_type()] = strategy
        logger.info(f"Registered crop advisory strategy: {strategy.get_crop_type()}")
        
    def generate_all_advisories(self, location: str, forecast_day: Dict[str, Any], expires_at: datetime) -> List[Dict[str, Any]]:
        all_advisories = []
        for name, strategy in self._strategies.items():
            try:
                advisories = strategy.generate_advisory(location, forecast_day, expires_at)
                all_advisories.extend(advisories)
            except Exception as e:
                logger.error(f"Error executing crop strategy {name} for {location}: {e}")
        return all_advisories

# Singleton instance
crop_advisory_manager = CropAdvisoryManager()
