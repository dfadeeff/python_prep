"""
MOCK D: Meeting room assistant                           Time box: 50 minutes
=============================================================================

You are given a small agent that helps employees find and book meeting rooms.
It has a client, a basic agent loop and two tool templates. Work through the
parts in order. Talk through your decisions as you go.

  Part 1 - Tool logic
    check_availability is only a template. Implement it.
    - Times are "HH:MM" (24h). Rooms can be booked between 08:00 and 20:00.
    - A room is unavailable if the requested slot overlaps an existing booking
      for that room on that date.
    - Return whether the room is available and, if not, the conflicting slots.

  Part 2 - New tool
    Users want to book rooms, not just check them. Add a book_room tool.
    - Only book if the room is free and big enough for the attendees.
    - Return the booking ID.

  Part 3 - Prompting
    Users say things like "tomorrow at 2pm". Make the agent handle relative
    dates correctly, and make it confirm with the user before booking.

  Part 4 - Run "Find me a room for 8 people tomorrow from 14:00 to 15:00"
    and fix whatever breaks.

  Discussion (last minutes)
    - Would you keep check_availability per room, or design the tools
      differently? What are the trade-offs?
    - What would you change before this goes to real users?

Rules: no AI tools. Docs, Google and Stack Overflow are fine.
"""

import json

import anthropic
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 1024
MAX_TURNS = 8

TODAY = "2026-12-14"  # a Monday; treat this as "today" for the whole exercise

SYSTEM = "You are a helpful assistant for booking meeting rooms."

# ---------------------------------------------------------------- data

ROOMS = {
    "R1": {"name": "Alpen", "capacity": 4, "floor": 1, "equipment": ["screen"]},
    "R2": {"name": "Isar", "capacity": 8, "floor": 2, "equipment": ["screen", "whiteboard"]},
    "R3": {"name": "Zugspitze", "capacity": 12, "floor": 3, "equipment": ["screen", "video"]},
    "R4": {"name": "Englischer Garten", "capacity": 20, "floor": 3, "equipment": ["video", "whiteboard"]},
}

ORIGINAL_BOOKINGS = [
    {"booking_id": "B-001", "room_id": "R2", "date": "2026-12-15", "start": "13:30", "end": "14:30",
     "title": "Sales sync"},
    {"booking_id": "B-002", "room_id": "R3", "date": "2026-12-15", "start": "14:00", "end": "16:00",
     "title": "Board prep"},
    {"booking_id": "B-003", "room_id": "R4", "date": "2026-12-15", "start": "09:00", "end": "10:00",
     "title": "All hands"},
]
BOOKINGS = [dict(b) for b in ORIGINAL_BOOKINGS]


def reset_bookings():
    BOOKINGS.clear()
    BOOKINGS.extend(dict(b) for b in ORIGINAL_BOOKINGS)


# ---------------------------------------------------------------- tool code

def list_rooms(min_capacity=None):
    rooms = []
    for room_id, room in ROOMS.items():
        if min_capacity is None or room["capacity"] >= min_capacity:
            rooms.append({"room_id": room_id, **room})
    return rooms


def check_availability(room_id, date, start, end):
    # TODO (Part 1)
    # validate (pattern C)
    if room_id not in ROOMS:
        raise ValueError(f"Unkwown room '{room_id}'. Use list_rooms to see room ID")
    if not (start < end):
        raise ValueError(f"Start {start} must be before {end}")
    if start < "08:00" or end > "20:00":
        raise ValueError("Rooms are only between 8 and 20")

    # filter → collect (pattern B)
    conflicts = []
    for b in BOOKINGS:
        if b['room_id'] != room_id:  # "for that room"
            continue
        if b['date'] != date:  # "on that date"
            continue
        if start < b['end'] and b['start'] < end:  # "overlaps"
            conflicts.append({"booking_id": b["booking_id"], "start": b["start"], "end": b["end"]})

    # summarise
    return {"room_id": room_id, "date": date, "start": start, "end": end,
            "available": not conflicts, "conflicts": conflicts}


TOOL_FUNCTIONS = {
    "list_rooms": list_rooms,
    "check_availability": check_availability,
}

# --------------------------------------------------------- tool definitions

TOOLS = [
    {
        "name": "list_rooms",
        "description": (
            "Lists meeting rooms with their ID, name, capacity, floor and equipment. "
            "Optionally only rooms that fit at least min_capacity people."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "min_capacity": {"type": "integer", "description": "Minimum number of seats needed."},
            },
            "required": [],
        },
    },
    {
        "name": "check_availability",
        "description": (
            "Provide a function to return a dictionary with availability."
            "Most importantly, start and end dates MUST be in the format HH:MM so that it can be compared directly"
            "room id tells what is available inside bookings"
            "Function applies filters and records all conflicts"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string"},
                "date": {"type": "string"},
                "start": {"type": "string"},
                "end": {"type": "string"},
            },
            "required": ["room_id", "date", "start", "end"],
        },
    },
]


# --------------------------------------------------------------- agent loop

def run_agent(messages):
    """Runs one user turn. `messages` is the whole conversation and is updated in place."""
    response = client.messages.create(
        model=MODEL, max_tokens=MAX_TOKENS, system=SYSTEM, tools=TOOLS, messages=messages
    )

    turns = 0
    while response.stop_reason == "tool_use" and turns < MAX_TURNS:
        turns += 1
        block = next(b for b in response.content if b.type == "tool_use")
        print(f"  round {turns}: {block.name} {block.input}")
        try:
            content = json.dumps(TOOL_FUNCTIONS[block.name](**block.input))
            is_error = False
        except Exception as e:
            content = f"{type(e).__name__}: {e}"
            is_error = True

        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": block.id, "content": content, "is_error": is_error}
        ]})
        response = client.messages.create(
            model=MODEL, max_tokens=MAX_TOKENS, system=SYSTEM, tools=TOOLS, messages=messages
        )

    if response.stop_reason == "tool_use":
        return f"(Stopped after {turns} rounds.)"
    messages.append({"role": "assistant", "content": response.content})
    return "".join(b.text for b in response.content if b.type == "text")


# -------------------------------------------------------------------- tests

def show_bookings():
    for b in BOOKINGS:
        print(f"    {b['booking_id']}  {b['room_id']}  {b['date']}  {b['start']}-{b['end']}  {b['title']}")


QUESTIONS = [
    "Which rooms fit 10 people?",
    "Is Isar free on 2026-12-15 from 15:00 to 16:00?",
]

CONVERSATION = [
    "Book a room for 8 people tomorrow from 14:00 to 15:00 for the design review.",
    "Yes, please book it.",
]

if __name__ == "__main__":
    # for question in QUESTIONS:
    #     reset_bookings()
    #     print("\nQ:", question)
    #     try:
    #         print("A:", run_agent([{"role": "user", "content": question}]))
    #     except Exception as e:
    #         print("CRASH:", type(e).__name__, e)

    # print("\n=== Conversation ===")
    # reset_bookings()
    # messages = []
    # for turn in CONVERSATION:
    #     print("\nUSER:", turn)
    #     messages.append({"role": "user", "content": turn})
    #     try:
    #         print("A:", run_agent(messages))
    #     except Exception as e:
    #         print("CRASH:", type(e).__name__, e)
    #         break
    # print("  BOOKINGS:")
    # show_bookings()

    # print(BOOKINGS)
    print(check_availability("R2", "2026-12-15", "15:00", "17:00"))
    print(check_availability("R2", "2026-12-15", "14:00", "14:20"))
