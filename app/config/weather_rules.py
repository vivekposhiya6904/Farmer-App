# app/config/weather_rules.py
"""
Configuration module for the Weather Intelligence Engine.
Defines general weather alert rules and crop-specific recommendation rules.
"""

# General weather alert rule configurations
GENERAL_RULES = [
    {
        "id": "heavy_rain",
        "alert_type": "Heavy Rain",
        "severity": "critical",
        "priority": "high",
        "conditions": [
            {"field": "chance_of_rain", "operator": "gte", "value": 80}
        ],
        "title": "Heavy Rain Alert",
        "description_template": "Heavy rain is expected with a {chance_of_rain}% probability.",
        "recommendation_template": "Prepare proper field drainage channels. Halt irrigation, fertilizer, and pesticide applications.",
        "category": "Plant Protection"
    },
    {
        "id": "moderate_rain",
        "alert_type": "Moderate Rain",
        "severity": "warning",
        "priority": "medium",
        "conditions": [
            {"field": "chance_of_rain", "operator": "gte", "value": 40},
            {"field": "chance_of_rain", "operator": "lt", "value": 80}
        ],
        "title": "Moderate Rain Warning",
        "description_template": "Moderate rain is expected with a {chance_of_rain}% chance.",
        "recommendation_template": "Postpone any scheduled irrigation or liquid pesticide spraying.",
        "category": "Irrigation"
    },
    {
        "id": "thunderstorm",
        "alert_type": "Thunderstorm",
        "severity": "critical",
        "priority": "high",
        "conditions": [
            {"field": "condition", "operator": "contains", "value": "thunder"},
            {"field": "condition", "operator": "contains", "value": "storm"}
        ],
        "title": "Thunderstorm Warning",
        "description_template": "Thunderstorms are forecasted with status: '{condition}'.",
        "recommendation_template": "Ensure all livestock are sheltered indoors. Avoid open fields and metallic equipment.",
        "category": "Livestock"
    },
    {
        "id": "strong_wind",
        "alert_type": "Strong Wind",
        "severity": "warning",
        "priority": "medium",
        "conditions": [
            {"field": "wind_kph", "operator": "gte", "value": 30}
        ],
        "title": "Strong Wind Alert",
        "description_template": "Strong winds up to {wind_kph} kph are expected.",
        "recommendation_template": "Provide support to tall plants/crops. Avoid spraying fertilizers or pesticides.",
        "category": "Plant Protection"
    },
    {
        "id": "heat_wave",
        "alert_type": "Heat Wave",
        "severity": "critical",
        "priority": "high",
        "conditions": [
            {"field": "max_temp_c", "operator": "gte", "value": 40}
        ],
        "title": "Extreme Heat Wave Warning",
        "description_template": "Extreme temperatures reaching {max_temp_c}°C are forecasted.",
        "recommendation_template": "Provide light, frequent irrigation during early morning or late evening. Protect livestock from heat stress.",
        "category": "Irrigation"
    },
    {
        "id": "cold_wave",
        "alert_type": "Cold Wave",
        "severity": "warning",
        "priority": "medium",
        "conditions": [
            {"field": "min_temp_c", "operator": "lte", "value": 15}
        ],
        "title": "Cold Wave Warning",
        "description_template": "Temperatures expected to drop to {min_temp_c}°C.",
        "recommendation_template": "Provide light evening irrigation to maintain soil temperature. Cover sensitive nurseries.",
        "category": "Plant Protection"
    },
    {
        "id": "high_humidity",
        "alert_type": "High Humidity",
        "severity": "info",
        "priority": "low",
        "conditions": [
            {"field": "humidity", "operator": "gte", "value": 85}
        ],
        "title": "High Humidity Alert",
        "description_template": "Relative humidity levels are high at {humidity}%.",
        "recommendation_template": "Monitor crops for signs of fungal or bacterial diseases due to high moisture.",
        "category": "Plant Protection"
    },
    {
        "id": "low_humidity",
        "alert_type": "Low Humidity",
        "severity": "info",
        "priority": "low",
        "conditions": [
            {"field": "humidity", "operator": "lte", "value": 30}
        ],
        "title": "Low Humidity Alert",
        "description_template": "Relative humidity levels are low at {humidity}%.",
        "recommendation_template": "Monitor crops for wilting and check soil moisture. Irrigate if necessary.",
        "category": "Irrigation"
    },
    {
        "id": "high_uv",
        "alert_type": "High UV",
        "severity": "warning",
        "priority": "medium",
        "conditions": [
            {"field": "uv_index", "operator": "gte", "value": 6}
        ],
        "title": "High UV Index Warning",
        "description_template": "High solar UV index of {uv_index} is forecasted.",
        "recommendation_template": "Minimize field operations during peak sunlight hours (11:00 AM - 3:00 PM). Ensure cattle have shaded areas.",
        "category": "Livestock"
    },
    {
        "id": "fog",
        "alert_type": "Fog",
        "severity": "info",
        "priority": "low",
        "conditions": [
            {"field": "condition", "operator": "contains", "value": "fog"},
            {"field": "condition", "operator": "contains", "value": "mist"}
        ],
        "title": "Fog & Mist Alert",
        "description_template": "Dense fog or mist is expected, lowering visibility.",
        "recommendation_template": "Exercise caution during transportation of farm produce. Watch for blight disease in vegetable crops.",
        "category": "General Advice"
    },
    {
        "id": "dust_storm",
        "alert_type": "Dust Storm",
        "severity": "warning",
        "priority": "medium",
        "conditions": [
            {"field": "condition", "operator": "contains", "value": "dust"},
            {"field": "condition", "operator": "contains", "value": "sand"}
        ],
        "title": "Dust Storm Warning",
        "description_template": "Dust or sand storm expected in the area.",
        "recommendation_template": "Keep livestock sheltered securely. Cover freshly harvested produce and stored fodder.",
        "category": "Livestock"
    }
]

# Crop-specific farming recommendation configurations
CROP_RULES = {
    "cotton": [
        {
            "id": "cotton_heavy_rain",
            "category": "Pesticide",
            "priority": "high",
            "conditions": [
                {"field": "chance_of_rain", "operator": "gte", "value": 80}
            ],
            "title": "Delay Pesticide Spraying",
            "description_template": "Heavy rain ({chance_of_rain}%) will wash away pesticides.",
            "recommendation": "Delay pesticide spraying on cotton plants to avoid product runoff and wastage."
        }
    ],
    "groundnut": [
        {
            "id": "groundnut_rain_tomorrow",
            "category": "Irrigation",
            "priority": "medium",
            "conditions": [
                {"field": "chance_of_rain", "operator": "gte", "value": 50}
            ],
            "title": "Avoid Irrigation Today",
            "description_template": "Rain is expected tomorrow ({chance_of_rain}% chance).",
            "recommendation": "Avoid irrigating groundnut fields today to utilize incoming natural rainfall and prevent waterlogging."
        },
        {
            "id": "groundnut_high_humidity",
            "category": "Plant Protection",
            "priority": "medium",
            "conditions": [
                {"field": "humidity", "operator": "gte", "value": 80}
            ],
            "title": "Monitor Fungal Infection",
            "description_template": "Elevated humidity levels ({humidity}%) favor fungal pathogen growth.",
            "recommendation": "Monitor groundnut leaves for Cercospora leaf spot (Tikka disease). Apply recommended bio-fungicides if spots appear."
        }
    ],
    "sugarcane": [
        {
            "id": "sugarcane_heat_wave",
            "category": "Irrigation",
            "priority": "high",
            "conditions": [
                {"field": "max_temp_c", "operator": "gte", "value": 40}
            ],
            "title": "Increase Irrigation Frequency",
            "description_template": "Extreme heat wave forecasted ({max_temp_c}°C).",
            "recommendation": "Increase irrigation frequency for sugarcane to prevent dehydration and maintain leaf growth."
        }
    ],
    "vegetables": [
        {
            "id": "vegetables_high_humidity",
            "category": "Plant Protection",
            "priority": "medium",
            "conditions": [
                {"field": "humidity", "operator": "gte", "value": 80}
            ],
            "title": "Watch for Fungal Diseases",
            "description_template": "High relative humidity ({humidity}%) is expected.",
            "recommendation": "Inspect vegetable crops (such as tomatoes, chilies, gourds) for powdery mildew and late blight. Spray organic neem formulation as a preventative measure."
        }
    ],
    "wheat": [
        {
            "id": "wheat_cold_weather",
            "category": "Plant Protection",
            "priority": "medium",
            "conditions": [
                {"field": "min_temp_c", "operator": "lte", "value": 15}
            ],
            "title": "Protect Young Plants",
            "description_template": "Cold conditions ({min_temp_c}°C) expected.",
            "recommendation": "Protect young wheat seedlings by giving light irrigation in the evening to raise soil temperature through heat retention."
        }
    ]
}
