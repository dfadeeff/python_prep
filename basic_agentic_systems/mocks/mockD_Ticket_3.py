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
import re
import anthropic
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 1024
MAX_TURNS = 8

TODAY = "2026-12-14"  # a Monday; treat this as "today" for the whole exercise

SYSTEM = (f"You help employees find and book meeting rooms. Today is {TODAY} (Monday). "
          "Resolve relative dates like 'tomorrow' to YYYY-MM-DD. "
          "Before calling book_room, state the room, date and time and wait for the user to confirm.")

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


def _validate_slot(date, start, end):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ValueError(f"Invalid date '{date}'. Use YYYY-MM-DD, e.g. '2026-12-15'.")
    for t in (start, end):
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t):
            raise ValueError(f"Invalid time '{t}'. Use 24h HH:MM with leading zero, e.g. '09:00'.")
    if not (start < end):
        raise ValueError(f"Start {start} must be before end {end}.")
    if start < "08:00" or end > "20:00":
        raise ValueError("Rooms can only be booked between 08:00 and 20:00.")


# ---------------------------------------------------------------- tool code

def list_rooms(min_capacity=None):
    rooms = []
    for room_id, room in ROOMS.items():
        if min_capacity is None or room["capacity"] >= min_capacity:
            rooms.append({"room_id": room_id, **room})
    return rooms


def book_room(room_id, date, start, end, attendees, title="Meeting"):
    # 1. room exists + slot valid: reuse, don't rewrite
    availability = check_availability(room_id, date, start, end)  # raises on R9 / "9:00" / 07:00

    # 2. sane input
    if attendees < 1:
        raise ValueError("attendees must be at least 1.")

    # 3. "big enough": safe to read ROOMS[room_id] now, because step 1 proved it exists
    capacity = ROOMS[room_id]["capacity"]
    if attendees > capacity:
        raise ValueError(f"{room_id} holds {capacity}, you need {attendees}."
                         f"Use list_rooms(min_capacity={attendees}).")

    # 4. "free": use step 1's result
    if not availability["available"]:
        raise ValueError(f"{room_id} is not free {date} {start}-{end}. "
                         f"Conflicts: {availability['conflicts']}")

    # 5. act: ONE write, only after every check passed
    booking_id = f"B-{len(BOOKINGS) + 1:03d}"
    BOOKINGS.append({"booking_id": booking_id, "room_id": room_id, "date": date,
                     "start": start, "end": end, "title": title})

    # 6. "return the booking ID"
    return {"booking_id": booking_id, "room_id": room_id, "date": date,
            "start": start, "end": end, "attendees": attendees}


def check_availability(room_id, date, start, end):
    # validate (pattern C)
    if room_id not in ROOMS:
        raise ValueError(f"Unknown room '{room_id}'. Use list_rooms to see room ID")

    _validate_slot(date, start, end)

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
    "book_room": book_room,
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
            "Checks whether one meeting room is free for a time slot on a given date. "
            "Returns available (true/false) and, if not free, the conflicting bookings with their times. "
            "Does not check capacity: use list_rooms first to find rooms that are big enough. "
            "Rooms can only be booked between 08:00 and 20:00."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string", "description": "Room ID from list_rooms, e.g. 'R2' (not the room name)."},
                "date": {"type": "string", "description": "Date as YYYY-MM-DD, e.g. '2026-12-15'."},
                "start": {"type": "string", "description": "Start time, 24h HH:MM with leading zero, e.g. '09:00'."},
                "end": {"type": "string", "description": "End time, 24h HH:MM, later than start, e.g. '15:00'."},
            },
            "required": ["room_id", "date", "start", "end"],
        },
    },
    {
        "name": "book_room",
        "description": (
            "Creates a booking for one room. Checks capacity and availability itself and "
            "fails with the reason if the room is too small or taken. Returns the booking ID. "
            "Only call after the user has confirmed the room, date and time."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string", "description": "Room ID from list_rooms, e.g. 'R2'."},
                "date": {"type": "string", "description": "Date as YYYY-MM-DD."},
                "start": {"type": "string", "description": "Start time, 24h HH:MM, e.g. '14:00'."},
                "end": {"type": "string", "description": "End time, 24h HH:MM, e.g. '15:00'."},
                "attendees": {"type": "integer", "description": "Number of people attending."},
                "title": {"type": "string", "description": "Meeting title."},
            },
            "required": ["room_id", "date", "start", "end", "attendees"],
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
        #block = next(b for b in response.content if b.type == "tool_use") #this is wrong!!!
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            print(f"  round {turns}: {block.name} {block.input}")
            try:
                content = json.dumps(TOOL_FUNCTIONS[block.name](**block.input))
                is_error = False
            except Exception as e:
                content = f"{type(e).__name__}: {e}"
                is_error = True
            results.append({"type":"tool_result","tool_use_id":block.id,
                            "content":content, "is_error":is_error})

        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": results})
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

    print("\n=== Conversation ===")
    reset_bookings()
    messages = []
    for turn in CONVERSATION:
        print("\nUSER:", turn)
        messages.append({"role": "user", "content": turn})
        try:
            print("A:", run_agent(messages))
        except Exception as e:
            print("CRASH:", type(e).__name__, e)
            break
    print("  BOOKINGS:")
    show_bookings()

    # print(BOOKINGS)
    # for args in [("R2", "2026-12-15", "9:00", "10:00"),
    #              ("R9", "2026-12-15", "15:00", "16:00"),
    #              ("R2", "2026-12-15", "14:30", "15:30")]:
    #     try:
    #         print(check_availability(*args))
    #     except ValueError as e:
    #         print("ERR:", e)

    # reset_bookings()
    # for args in [("R4", "2026-12-15", "14:00", "15:00", 8),  # OK → B-004
    #              ("R4", "2026-12-15", "14:00", "15:00", 8),  # ERR: not free (B-004)
    #              ("R2", "2026-12-15", "16:00", "17:00", 10),  # ERR: capacity
    #              ("R2", "2026-12-15", "14:00", "15:00", 8),  # ERR: conflict B-001
    #              ("R9", "2026-12-15", "14:00", "15:00", 4)]:  # ERR: unknown room
    #     try:
    #         print("OK:", book_room(*args))
    #     except ValueError as e:
    #         print("ERR:", e)
    # show_bookings()
    pass
