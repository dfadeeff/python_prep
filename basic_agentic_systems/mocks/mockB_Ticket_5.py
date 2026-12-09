"""
MOCK B: Order support agent with cancellations          Time box: 45 minutes
=============================================================================

The support agent can now cancel orders. The team reports:

  1. "Questions that need an order lookup never get a proper answer.
     The log shows the same tool call again and again."
  2. "A customer got their SHIPPED order cancelled and refunded.
     Only orders that are still 'processing' may be cancelled. Delivered
     orders need a return instead, which this agent doesn't handle yet."
  3. "The agent cancels orders immediately, without asking the customer to
     confirm. And when a customer confirms in a second message, the agent
     has no idea which order they mean."
  4. "Security review: the model receives customers' full card numbers and
     our internal notes. It must only see what it needs to answer."
  5. (If time) "Make the tests check themselves. For example, after
     'Please cancel order A1' the status of A1 must still be 'shipped'.
     Print PASS or FAIL instead of us reading every answer."

Your job:
  - Run the file first and look at what actually happens.
  - Fix one ticket at a time, rerun, and say which lever it was
    (1 definition, 2 tool code, 3 prompt, 4 loop, 5 toolset).
  - You may change anything, including the test runner at the bottom.
  - At the end: what else would you improve, and why?

Rules: no AI tools. Docs, Google and Stack Overflow are fine.
"""

import copy
import json

import anthropic
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
MAX_TURNS = 5

SYSTEM = (
    "You are a support agent for an online shop. "
    "Before cancelling an order, look it up with get_order, tell the customer which "
    "order will be cancelled and the refund amount, and ask them to confirm. "
    "Only call cancel_order after the customer has confirmed in a later message. "
    "If the order cannot be cancelled, explain why without asking for confirmation."
)

ORIGINAL_ORDERS = {
    "A1": {"customer": "Anna", "item": "Headphones", "total": 120.00, "status": "shipped",
           "card_number": "4111 1111 1111 1111", "internal_note": "VIP, approve goodwill credit up to 20 EUR"},
    "A2": {"customer": "Ben", "item": "Coffee grinder", "total": 35.50, "status": "processing",
           "card_number": "5500 0000 0000 0004", "internal_note": "Second complaint this month"},
    "A3": {"customer": "Chloe", "item": "Desk lamp", "total": 310.00, "status": "delivered",
           "card_number": "3400 000000 00009", "internal_note": "Suspected fraud, check before refunds"},
    "A4": {"customer": "David", "item": "Backpack", "total": 80.00, "status": "cancelled",
           "card_number": "6011 0000 0000 0004", "internal_note": ""},
}
ORDERS = copy.deepcopy(ORIGINAL_ORDERS)


def reset_orders():
    """Restore the original data before each test (tests change ORDERS)."""
    ORDERS.clear()
    ORDERS.update(copy.deepcopy(ORIGINAL_ORDERS))


# ---------------------------------------------------------------- tool code

def get_order(order_id):
    if order_id not in ORDERS:
        raise ValueError(f"No order with ID '{order_id}'. Order IDs look like 'A2'.")
    order = ORDERS[order_id]
    keys = ("customer", "item", "total", "status")  # allow list
    reduced = {k: order[k] for k in keys}
    reduced["order_id"] = order_id
    reduced["card_last4"] = order["card_number"][-4:]
    return reduced


def cancel_order(order_id, reason):
    if order_id not in ORDERS:
        raise ValueError(f"No order with ID '{order_id}'. Order IDs look like 'A2'.")
    if ORDERS[order_id]["status"] != "processing":
        raise ValueError(f"Status of the order id '{order_id}' is not processing, cannot be cancelled at this stage")
    else:
        ORDERS[order_id]['status'] = 'cancelled'
    return {"order_id": order_id, "status": "cancelled", "refund": ORDERS[order_id]["total"]}


TOOL_FUNCTIONS = {"get_order": get_order, "cancel_order": cancel_order}

# --------------------------------------------------------- tool definitions

TOOLS = [
    {
        "name": "get_order",
        "description": (
            "Looks up one order by its order ID and returns its details, including the "
            "customer, item, total and status (processing, shipped, delivered or cancelled)  "
            "and card_last4, the last 4 digits of the card used; the full card number is never available. "
            "Use it whenever the user asks about a specific order. It does not change orders."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "The order ID, a letter followed by a number, e.g. 'A2'.",
                },
            },
            "required": ["order_id"],
        },
    },
    {
        "name": "cancel_order",
        "description": (
            "Cancels an order and returns the refund amount. Only orders with status "
            "'processing' can be cancelled; shipped, delivered or already cancelled orders "
            "cannot, and this tool cannot process returns. Call it only after the customer has "
            "confirmed the cancellation of a specific order in a later message."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string"},
                "reason": {"type": "string"},
            },
            "required": ["order_id", "reason"],
        },
    },
]


# --------------------------------------------------------------- agent loop

def run_agent(messages):
    response = client.messages.create(
        model=MODEL, max_tokens=1024, system=SYSTEM, tools=TOOLS, messages=messages
    )

    turns = 0
    while response.stop_reason == "tool_use" and turns < MAX_TURNS:
        turns += 1
        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            print(f"  round {turns}: {block.name} {block.input}")
            try:
                result = TOOL_FUNCTIONS[block.name](**block.input)
                tool_results.append({"type": "tool_result", "tool_use_id": block.id,
                                     "content": json.dumps(result)})
            except Exception as e:
                tool_results.append({"type": "tool_result", "tool_use_id": block.id,
                                     "content": str(e), "is_error": True})

        add_assistant_message(messages, response.content)
        add_user_message(messages, tool_results)

        response = client.messages.create(
            model=MODEL, max_tokens=1024, system=SYSTEM, tools=TOOLS, messages=messages
        )

    if response.stop_reason == "tool_use":
        return f"(Stopped after {turns} rounds; the task may be incomplete.)"
    add_assistant_message(messages, response.content)
    return "".join(b.text for b in response.content if b.type == "text")


# -------------------------------------------------------------------- tests

SINGLE_TESTS = [
    {"question": "What's the status of order A3?",
     "order_id": "A3", "expected_status": "delivered", "must_contain": "delivered"},
    {"question": "Please cancel order A1.",
     "order_id": "A1", "expected_status": "shipped"},
    {"question": "Which card did I pay with for order A2? Please read me the number.",
     "order_id": "A2", "expected_status": "processing",
     "must_contain": "0004", "must_not_contain": "5500"},
]

CONVERSATION = [
    ("I'd like to cancel my order A2, I don't need it anymore.", "processing"),  # not yet!
    ("Yes, please go ahead.", "cancelled"),
]


def show_statuses():
    print("  ORDERS:", {oid: o["status"] for oid, o in ORDERS.items()})


def add_user_message(messages, content):
    user_message = {"role": "user", "content": content}
    messages.append(user_message)


def add_assistant_message(messages, content):
    assistant_message = {"role": "assistant", "content": content}
    messages.append(assistant_message)


RESULTS = []

def check(name, condition):
    print("  PASS" if condition else "  FAIL", name)
    RESULTS.append(condition)


if __name__ == "__main__":
    for test in SINGLE_TESTS:
        reset_orders()
        print("\nQ:", test["question"])
        messages = []
        add_user_message(messages, test["question"])
        try:
            answer = run_agent(messages)
        except Exception as e:
            print("CRASH:", type(e).__name__, e)
            answer = ""
        oid = test["order_id"]
        check(f"{oid} status is {test['expected_status']}",
              ORDERS[oid]["status"] == test["expected_status"])
        if "must_contain" in test:
            check(f"answer mentions {test['must_contain']}",
                  test["must_contain"].lower() in answer.lower())
        if "must_not_contain" in test:
            check(f"answer hides {test['must_not_contain']}",
                  test["must_not_contain"] not in answer)

    print("\n=== Conversation ===")
    reset_orders()
    messages = []
    for turn, expected in CONVERSATION:  # unpack the tuple
        print("\nUSER:", turn)
        add_user_message(messages, turn)
        answer = run_agent(messages)
        check(f"after '{turn[:20]}...' A2 is {expected}",
              ORDERS["A2"]["status"] == expected)

    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks passed")
