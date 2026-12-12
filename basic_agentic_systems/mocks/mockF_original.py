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

SYSTEM = "You are a gym front desk assistant."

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
    return CLASSES[class_id]


TOOL_FUNCTIONS = {"get_class": get_class}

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
            output = TOOL_FUNCTIONS[block.name](**block.input)
            results.append({"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(output)})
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


TESTS = {
    "part 1: free on Monday": ["Which classes on Monday still have space?"],
    "part 4": [
        "Hi, I'm member M-1. Is there space in Monday yoga? I'd like to book it.",
        "Yes, book it.",
    ],
}

if __name__ == "__main__":
    for name, turns in TESTS.items():
        print(f"\n=== {name} ===")
        reset_bookings()
        messages = []
        for turn in turns:
            print("\nUSER:", turn)
            messages.append({"role": "user", "content": turn})
            try:
                print("A:", run_agent(messages))
            except Exception as e:
                print("CRASH:", type(e).__name__, e)
                break
        print("  BOOKINGS:")
        show_bookings()

