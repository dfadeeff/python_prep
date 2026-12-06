import requests
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

EVENTS = []


def get_weather(location, unit="celsius"):
    city = location.split(",")[0]  # "San Francisco, CA" -> "San Francisco"
    geo = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                       params={"name": city, "count": 1}, timeout=10).json()
    if not geo.get("results"):
        raise ValueError(f"City not found: {location}")
    place = geo["results"][0]

    wind_unit = "mph" if unit == "fahrenheit" else "kmh"

    w = requests.get("https://api.open-meteo.com/v1/forecast",
                     params={"latitude": place["latitude"], "longitude": place["longitude"],
                             "current": "temperature_2m,wind_speed_10m",
                             "temperature_unit": unit,
                             "wind_speed_unit": wind_unit}, timeout=10).json()
    return {"location": f"{place['name']}, {place.get('country', '')}",
            "temperature": w["current"]["temperature_2m"],
            "temperature_unit": unit,
            "wind_speed": w["current"]["wind_speed_10m"],
            "wind_unit": wind_unit}


def get_time(timezone):
    try:
        now = datetime.now(ZoneInfo(timezone))
    except ZoneInfoNotFoundError:
        raise ValueError(f"Unknown timezone '{timezone}'. Use an IANA name like America/New_York.")
    return {"timezone": timezone, "time": now.strftime("%H:%M"), "date": now.strftime("%Y-%m-%d")}


def create_event(title, city, start, attendees, outdoor=False):
    # 1. Validate everything first. Nothing is written if any check fails.
    try:
        start_dt = datetime.fromisoformat(start)
    except ValueError:
        raise ValueError(f"Invalid start '{start}'. Use ISO format YYYY-MM-DDTHH:MM, e.g. 2026-12-07T14:00.")
    if start_dt <= datetime.now():
        raise ValueError(f"Start {start} is in the past. Ask the user for a future date and time.")
    if len(attendees) > 10:
        raise ValueError(f"{len(attendees)} attendees, but the maximum is 10. Suggest splitting into two events.")

    # 2. Idempotency: the same event twice returns the existing one, not a duplicate.
    for event in EVENTS:
        if event["title"] == title and event["start"] == start:
            return {**event, "note": "Event already existed; no duplicate created."}

    # 3. Only now change state.
    event = {"id": f"EVT-{len(EVENTS) + 1}", "title": title, "city": city,
             "start": start, "attendees": attendees, "outdoor": outdoor}
    EVENTS.append(event)
    return event


TOOL_FUNCTIONS = {"get_weather": get_weather, "get_time": get_time, "create_event": create_event}

# if __name__ == "__main__":
#     print(create_event("Picnic", "San Francisco, CA", "2027-01-10T14:00", ["Anna", "Ben"], outdoor=True))
#     print(create_event("Picnic", "San Francisco, CA", "2027-01-10T14:00", ["Anna", "Ben"]))   # duplicate
#     for bad in [("Party", "SF", "tomorrow 2pm", ["A"]),                 # bad format
#                 ("Party", "SF", "2020-01-01T10:00", ["A"]),             # past
#                 ("Party", "SF", "2027-01-10T18:00", ["x"] * 12)]:       # too many
#         try:
#             create_event(*bad)
#         except ValueError as e:
#             print("ERROR:", e)
#     print(EVENTS)   # should contain exactly 1 event