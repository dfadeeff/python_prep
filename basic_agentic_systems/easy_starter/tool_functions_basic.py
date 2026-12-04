import requests
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def get_weather(location, unit="celsius"):
    city = location.split(",")[0]  # "San Francisco, CA" -> "San Francisco"
    geo = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                       params={"name": city, "count": 1}, timeout=10).json()
    if not geo.get("results"):
        raise ValueError(f"City not found: {location}")
    place = geo["results"][0]
    w = requests.get("https://api.open-meteo.com/v1/forecast",
                     params={"latitude": place["latitude"], "longitude": place["longitude"],
                             "current": "temperature_2m,wind_speed_10m",
                             "temperature_unit": unit}, timeout=10).json()
    return {"location": f"{place['name']}, {place.get('country', '')}",
            "temperature": w["current"]["temperature_2m"],
            "unit": unit,
            "wind_kmh": w["current"]["wind_speed_10m"]}


def get_time(timezone):
    try:
        now = datetime.now(ZoneInfo(timezone))
    except ZoneInfoNotFoundError:
        raise ValueError(f"Unknown timezone '{timezone}'. Use an IANA name like America/New_York.")
    return {"timezone": timezone, "time": now.strftime("%H:%M"), "date": now.strftime("%Y-%m-%d")}


TOOL_FUNCTIONS = {"get_weather": get_weather, "get_time": get_time}
