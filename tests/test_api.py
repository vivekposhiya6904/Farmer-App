# test_api.py

import requests
import time

API_KEY = "579b464db66ec23bdd00000190b9bb7840764e0d694dc78cfd640239"

url = "https://api.data.gov.in/resource/35985678-0d79-46b4-9ed6-6f13308a1d24"

params = {
    "api-key": API_KEY,
    "format": "json",
    "limit": 1
}

headers = {
    "User-Agent": "Mozilla/5.0"
}

try:
    start = time.time()

    response = requests.get(
        url,
        params=params,
        headers=headers,
        timeout=(10, 60)
    )

    end = time.time()

    print("Status:", response.status_code)
    print("Time:", round(end - start, 2), "seconds")
    print(response.text[:500])

except Exception as e:
    print("Error:", e)