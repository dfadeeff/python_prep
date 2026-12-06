tools = [
    {
        "name": "get_weather",
        "description": "Get the current weather in a given location",
        "input_schema": {
            "type": "object",
            "properties": {
                "location": {
                    "type": "string",
                    "description": "The city and state, e.g. San Francisco, CA",
                },
                "unit": {  # ← new
                    "type": "string",
                    "enum": ["celsius", "fahrenheit"],
                    "description": "Temperature unit. Defaults to celsius.",
                },
            },
            "required": ["location"],
        },
    },
    {
        "name": "get_time",
        "description": "Get the current time in a given timezone",
        "input_schema": {
            "type": "object",
            "properties": {
                "timezone": {
                    "type": "string",
                    "description": "The timezone, e.g. America/New_York",
                }
            },
            "required": ["timezone"],
        },
    },

    {
        "name": "create_event",
        "description": (
            "Creates a calendar event and returns it with its new event ID. "
            "Use it only when the user clearly asks to plan, book or schedule something "
            "with a time and a city. For outdoor events, call get_weather for that city "
            "first. It does not check the weather itself and does not send invitations. "
            "It allows at most 10 attendees and only start times in the future."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Short event name, e.g. 'Picnic'.",
                },
                "city": {
                    "type": "string",
                    "description": "City and state or country, e.g. 'San Francisco, CA'.",
                },
                "start": {
                    "type": "string",
                    "description": "Local start time in ISO format YYYY-MM-DDTHH:MM, e.g. 2026-12-07T14:00.",
                },
                "attendees": {
                    "type": "array",
                    "items": {"type": "string"},
                    "maxItems": 10,
                    "description": "Names of the people invited, at most 10.",
                },
                "outdoor": {
                    "type": "boolean",
                    "description": "True if the event takes place outside. Defaults to false.",
                },
            },
            "required": ["title", "city", "start", "attendees"],
        },
    },

]
