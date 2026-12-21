"""
MOCK H: Event ticket desk                                  Time box: 45 minutes
=============================================================================
A small agent helps customers find events and buy tickets. It has one tool
(get_event) but NO agent loop yet. Work through the parts in order.

  Part 1 - The loop (~12 min)
    Write run_agent(messages) from scratch. It must:
    - call the model with SYSTEM, TOOLS and the whole conversation
    - while the model asks for tools: run EVERY requested tool, turn each
      result (or exception) into a tool_result, send them all back, ask again
    - stop after MAX_ROUNDS
    - append the final answer to messages and return its text
    Test with TESTS["part 1"]: one tool call, two parallel calls, a tool error.

    YOUR CALL:  → Pattern: ___   Lever: ___   Key words: ___

  Part 2 - Read tool (~10 min)
    Customers ask "What's on?" or "Anything under 20 euros?".
    Add list_events: all events, optionally only up to a maximum price.
    Each event shows its ID, name, day, price and seats_left.

    YOUR CALL:  list_events → Pattern: ___   Lever: ___   Key words: ___

  Part 3 - Write tool (~12 min)
    Add buy_ticket(customer_id, event_id). Only sell if the customer exists,
    the event exists, there is a seat left and the customer has fewer than
    2 tickets for that event. Create the ticket and return its ID and the event.

    YOUR CALL:  buy_ticket → Pattern: ___   Lever: ___   Key words: ___

  Part 4 - Prompt (~5 min)
    Ask for the customer ID when it's missing; never buy without confirmation.

    YOUR CALL:  → Pattern: ___   Lever: ___   Key words: ___

  Discussion: what would you change before real customers use this?
"""
import json

import anthropic
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 1024
MAX_ROUNDS = 6
MAX_PER_CUSTOMER = 2

SYSTEM = (
    "You are a ticket desk assistant for a small venue. "
    "To buy a ticket you need the customer's ID; if they haven't given it, ask for it and never guess. "
    "Before calling buy_ticket, tell the customer the exact event (name, day, price, ID) "
    "and wait for them to confirm with a yes."
)

# ---------------------------------------------------------------- data
CUSTOMERS = {"U-1": "Anna", "U-2": "Ben", "U-3": "Cara"}

EVENTS = {
    "E-1": {"name": "Jazz Night", "day": "Fri", "price": 25.0, "capacity": 3},
    "E-2": {"name": "Comedy Show", "day": "Sat", "price": 18.0, "capacity": 2},
    "E-3": {"name": "Rock Concert", "day": "Sat", "price": 45.0, "capacity": 4},
    "E-4": {"name": "Poetry Slam", "day": "Sun", "price": 10.0, "capacity": 2},
}

ORIGINAL_TICKETS = [
    {"ticket_id": "T-001", "customer_id": "U-1", "event_id": "E-1"},
    {"ticket_id": "T-002", "customer_id": "U-2", "event_id": "E-1"},
    {"ticket_id": "T-003", "customer_id": "U-2", "event_id": "E-2"},
    {"ticket_id": "T-004", "customer_id": "U-3", "event_id": "E-2"},
    {"ticket_id": "T-005", "customer_id": "U-1", "event_id": "E-3"},
    {"ticket_id": "T-006", "customer_id": "U-1", "event_id": "E-3"},

]
TICKETS = [dict(t) for t in ORIGINAL_TICKETS]


def reset_tickets():
    TICKETS.clear()
    TICKETS.extend(dict(t) for t in ORIGINAL_TICKETS)


# ---------------------------------------------------------------- tool code
def get_event(event_id):
    return {"event_id": event_id, **EVENTS[event_id]}

def buy_ticket(customer_id, event_id):
    """
    Only sell if the customer exists, the event exists, there is a seat left and the customer has fewer than 2 tickets for that event. Create the ticket and return its ID and the event."
    :param customer_id:
    :param event_id:
    :return:
    """

    # CHECK 1 — customer exists
    if customer_id not in CUSTOMERS:
        raise ValueError(f"Unknown customer '{customer_id}'. Ask the customer for theirs.")
    # CHECK 2 — event exists
    if event_id not in EVENTS:
        raise ValueError(f"Unknown event '{event_id}'. Use list_events to find one.")

    # CHECK 3 — a seat left
    if _seats_left(event_id) < 1:
        raise ValueError(f"{event_id} is sold out; use list_events to find another.")

    mine = 0
    for t in TICKETS:
        if t["customer_id"] == customer_id and t["event_id"] == event_id:  # BOTH must match
            mine += 1

    if mine >= 2:
        raise ValueError(f"{customer_id} already has {mine} tickets for {event_id} (limit 2).")

    # WRITE — once, only after all 4 checks passed     SQL: INSERT INTO tickets VALUES (...)
    ticket_id = f"T-{len(TICKETS) + 1:03d}"  # 6 tickets → "T-007"
    TICKETS.append({"ticket_id": ticket_id, "customer_id": customer_id, "event_id": event_id})
    return {"ticket_id": ticket_id, "event_id": event_id, "name": EVENTS[event_id]["name"]}



def _seats_left(event_id):
    if event_id not in EVENTS.keys():
        raise ValueError(f"Event ID {event_id} not in ORIGINAL_TICKETS")

    capacity = EVENTS[event_id]["capacity"]
    seats_taken = 0
    for i in TICKETS:
        if i["event_id"] == event_id:
            seats_taken += 1
    return capacity - seats_taken


def list_events(price_ceiling=None):
    list_events_under_price = []
    for k, v in EVENTS.items():

        if price_ceiling is not None and v['price'] > price_ceiling:
            continue

        list_events_under_price.append({"event_id": k, **v, "seats_left": _seats_left(k)})
    return list_events_under_price


TOOL_FUNCTIONS = {"get_event": get_event, "list_events": list_events, "buy_ticket": buy_ticket}

# --------------------------------------------------------- tool definitions
TOOLS = [
    {
        "name": "get_event",
        "description": "Gets one event by ID: name, day, price and capacity.",
        "input_schema": {
            "type": "object",
            "properties": {"event_id": {"type": "string", "description": "Event ID, e.g. 'E-1'."}},
            "required": ["event_id"],
        },
    },
    {
        "name": "list_events",
        "description": (
            "Lists the venue's events, optionally only those up to a maximum price. "
            "Returns events, each with event_id, name, day, price, capacity and seats_left "
            "(0 means sold out). "
            "Use it for questions like 'What's on?' or 'Anything under 20 euros?'; "
            "use get_event only when you already have an event ID."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "price_ceiling": {
                    "type": "number",
                    "description": "Maximum ticket price in euros, e.g. 20. Omit for all events.",
                },
            },
            "required": [],
        },
    },

    {
        "name": "buy_ticket",
        "description": (
            "Buys one ticket for one customer for one event. "
            "It checks itself that the customer and event exist, a seat is left and the customer "
            "has fewer than 2 tickets for that event; otherwise it fails with the reason. "
            "Returns ticket_id, event_id and the event name. "
            "Call it only when you have both the customer ID and the event ID."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string",
                                "description": "Customer ID, e.g. 'U-1'. Never guess it; ask if missing."},
                "event_id": {"type": "string", "description": "Event ID from list_events, e.g. 'E-1'."},
            },
            "required": ["customer_id", "event_id"],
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

            # ── IN: what the model asked for ────────────────────────────────
            #    block.name  = "buy_ticket"                          ← WHICH tool
            #    block.input = {"customer_id": "U-3", "event_id": "E-1"}   ← WITH WHAT
            #    block.id    = "toolu_01ABC"                         ← WHICH CALL (a receipt number)
            print(f"  round {rounds}: {block.name} {block.input}")
            try:
                output = TOOL_FUNCTIONS[block.name](**block.input)
                #        └── name → function ──┘ └── input → kwargs ──┘
                #        output = {"ticket_id": "T-007", "event_id": "E-1", "name": "Jazz Night"}

                # ── OUT: the answer, stapled to the same receipt number ─────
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
def show_tickets():
    for t in TICKETS:
        print(f"    {t['ticket_id']}  {t['customer_id']}  {t['event_id']}")


TESTS = {
    "part 1": [
        "What is event E-1?",  # one tool call
        "Compare events E-1 and E-3.",  # two parallel tool calls
        "What is event E-9?",  # the tool raises -> must not crash
    ],
    "part 2": ["Anything under 20 euros?"],
}

if __name__ == "__main__":
    print("=== confirm, then buy ===")
    messages = [{"role": "user", "content": "I'm customer U-3. Buy me a ticket for Jazz Night."}]
    print("A:", run_agent(messages))
    show_tickets()  # expect: still 6 rows
    messages.append({"role": "user", "content": "Yes, please."})
    print("A:", run_agent(messages))
    show_tickets()  # expect: T-007 U-3 E-1 added

    print("\n=== missing customer ID ===")
    reset_tickets()
    messages = [{"role": "user", "content": "Buy me a ticket for Jazz Night."}]
    print("A:", run_agent(messages))
    show_tickets()
