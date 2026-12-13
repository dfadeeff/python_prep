"""
MOCK F: Gym front desk                                     Time box: 40 minutes
=============================================================================
A small agent helps gym members find and book classes. It has one tool
(get_class) and a basic loop. Work through the parts in order and talk as you go.

  Part 1 - Read tool (~12 min)
    Members ask "What's on Monday?" or "Which classes still have space?".
    Add list_classes: optionally one day, optionally only classes with a free
    spot. Each class shows its ID, name, day, time and spots_left.

    YOUR CALL:  list_classes → Pattern: ___   Lever: ___   Key words: ___

  Part 2 - Write tool (~12 min)
    Add book_class(member_id, class_id). Only book if the member exists, the
    class exists, the member isn't already in that class and there is a free
    spot. Return what was booked.

    YOUR CALL:  book_class → Pattern: ___   Lever: ___   Key words: ___

  Part 3 - Prompt (~5 min)
    The agent must ask for the member ID when it's missing and never book
    without the member confirming.

    YOUR CALL:  → Pattern: ___   Lever: ___   Key words: ___

  Part 4 - Run TESTS["part 4"] and fix whatever breaks (~5 min)

    YOUR CALL:  → Pattern: ___   Lever: ___   Key words: ___

  Discussion: what would you change before real members use this?
"""
import json

import anthropic
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 1024
MAX_ROUNDS = 6

SYSTEM = (
    "You are a gym front desk assistant. "
    "To book a class you need the member's ID; if they haven't given it, ask for it and never guess. "
    "Before calling book_class, tell the member the exact class (name, day, time, ID) and their member ID, "
    "and wait for them to confirm with a yes."
)

# ---------------------------------------------------------------- data
CLASSES = {
    "C-1": {"name": "Yoga", "day": "Mon", "time": "18:00", "capacity": 3},
    "C-2": {"name": "Spin", "day": "Mon", "time": "19:00", "capacity": 2},
    "C-3": {"name": "Yoga", "day": "Wed", "time": "07:00", "capacity": 2},
    "C-4": {"name": "Boxing", "day": "Wed", "time": "18:00", "capacity": 1},
    "C-5": {"name": "Pilates", "day": "Fri", "time": "12:00", "capacity": 2},
}
MEMBERS = {"M-1": "Anna", "M-2": "Ben", "M-3": "Cara"}

ORIGINAL_BOOKINGS = [
    {"member_id": "M-1", "class_id": "C-1"},
    {"member_id": "M-2", "class_id": "C-2"},
    {"member_id": "M-3", "class_id": "C-2"},
    {"member_id": "M-2", "class_id": "C-4"},
]
BOOKINGS = [dict(b) for b in ORIGINAL_BOOKINGS]


def reset_bookings():
    BOOKINGS.clear()
    BOOKINGS.extend(dict(b) for b in ORIGINAL_BOOKINGS)


# ---------------------------------------------------------------- tool code
def get_class(class_id):
    if class_id not in CLASSES:
        raise ValueError(f"Unknown class '{class_id}'. Class IDs look like 'C-1'.")

    return {"class_id": class_id, **CLASSES[class_id]}


def _spots_left(class_id):
    capacity = CLASSES[class_id]["capacity"]
    count = 0
    for b in BOOKINGS:
        if b['class_id'] == class_id:
            count += 1

    spots_left = capacity - count
    return spots_left


def list_classes(day=None, only_free=True):
    """Each class shows its ID, name, day, time and spots_left. Filtered version of Classes"""

    all_flattened_classes = []

    for k, v in CLASSES.items():
        flattened = get_class(k)
        spots_left = _spots_left(k)
        flattened.update({"spots_left": spots_left})
        all_flattened_classes.append(flattened)
    reduced_list = []
    if day is not None:
        for some_class in all_flattened_classes:
            if some_class['day'] == day:
                reduced_list.append(some_class)
        return reduced_list
    return all_flattened_classes

def book_class(member_id, class_id):
    # CHECK: SELECT 1 FROM members WHERE id = ?   → else stop
    if member_id not in MEMBERS:
        raise ValueError(f"Unknown member '{member_id}'. Member IDs look like 'M-1'; ask the member for theirs.")
    # CHECK: SELECT 1 FROM CLASSES WHERE id = ?   → else stop
    if class_id not in CLASSES:
        raise ValueError(f"Unknown class '{class_id}'. Class IDs look like 'C-1'; ask the member for their class.")

    # CHECK: NOT EXISTS (SELECT 1 FROM bookings WHERE member_id = ? AND class_id = ?)
    for b in BOOKINGS:
        if b["member_id"] == member_id and b["class_id"] == class_id:
            raise ValueError(f"{member_id} is already booked into {class_id}.")

    # CHECK: capacity − (SELECT COUNT( *) FROM bookings WHERE class_id = ?) > 0
    if _spots_left(class_id) < 1:
        raise ValueError(f"{class_id} is full; use list_classes to find a class with space.")



    # INSERT INTO bookings (member_id, class_id) VALUES (?, ?)
    BOOKINGS.append({"member_id": member_id, "class_id": class_id})
    return {"class_id": class_id, **CLASSES[class_id], "member_id": member_id}


TOOL_FUNCTIONS = {"get_class": get_class, "list_classes": list_classes, "book_class": book_class}

# --------------------------------------------------------- tool definitions
TOOLS = [
    {
        "name": "get_class",
        "description": "Gets one class by ID: name, day, time and capacity.",
        "input_schema": {
            "type": "object",
            "properties": {"class_id": {"type": "string", "description": "Class ID, e.g. 'C-1'."}},
            "required": ["class_id"],
        },
    },
    {
        "name": "list_classes",
        "description": (
            "Lists the gym's classes, optionally for one day. "
            "Returns count and classes, each with class_id, name, day, time and spots_left "
            "(0 means the class is full). "
            "Use it for questions like 'What's on Monday?' or 'Which classes have space?'; "
            "call it with no arguments to see the whole week. "
            "Use get_class only when you already have a class ID."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "day": {
                    "type": "string",
                    "enum": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
                    "description": "Only classes on this day. Omit for all days."
                }
            },
            "required": [],
        },
    },
{
        "name": "book_class",
        "description": (
            "Books one member into one class. "
            "It checks itself that the member and class exist, the member isn't already in that class "
            "and there is a free spot; otherwise it fails with the reason. "
            "Returns the booked class (class_id, name, day, time) and member_id. "
            "Call it only when you have both the member ID and the class ID."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "member_id": {"type": "string",
                              "description": "Member ID, e.g. 'M-1'. Never guess it; ask the member if missing."},
                "class_id": {"type": "string",
                             "description": "Class ID from list_classes, e.g. 'C-3'."},
            },
            "required": ["class_id", "member_id"],
        },
    },
]


# --------------------------------------------------------------- agent loop
def run_agent(messages):
    """Runs one user turn. `messages` is the whole conversation, updated in place."""
    response = client.messages.create(
        model=MODEL, max_tokens=MAX_TOKENS, system=SYSTEM, tools=TOOLS, messages=messages
    )
    rounds = 0
    while response.stop_reason == "tool_use" and rounds < MAX_ROUNDS:
        rounds += 1
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            print(f"  round {rounds}: {block.name} {block.input}")
            try:
                output = TOOL_FUNCTIONS[block.name](**block.input)
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(output)})
            except Exception as e:
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": f"{type(e).__name__}: {e}", "is_error": True})


        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": results})
        response = client.messages.create(
            model=MODEL, max_tokens=MAX_TOKENS, system=SYSTEM, tools=TOOLS, messages=messages
        )
    if response.stop_reason == "tool_use":
        return f"(Stopped after {rounds} rounds.)"
    messages.append({"role": "assistant", "content": response.content})
    return "".join(b.text for b in response.content if b.type == "text")


# -------------------------------------------------------------------- tests
def show_bookings():
    for b in BOOKINGS:
        print(f"    {b['member_id']}  {b['class_id']}")


TESTS = [("M-9", "C-1"), ("M-1", "C-9"), ("M-1", "C-1"), ("M-1", "C-2"), ("M-1", "C-3")]

if __name__ == "__main__":

    # messages = [{"role": "user", "content": "What classes do you have this week?"}]
    # print(run_agent(messages))
    # for args in TESTS:
    #     try:
    #         print(args, book_class(*args))
    #     except ValueError as e:
    #         print(args, "ERR", e)

    messages = [{"role": "user", "content": "Hi, I'm member M-1. Is there space in Monday yoga? I'd like to book it."}]
    print("A:", run_agent(messages))

    messages.append({"role": "user", "content": "Yes, book it."})
    print("A:", run_agent(messages))
    show_bookings()
