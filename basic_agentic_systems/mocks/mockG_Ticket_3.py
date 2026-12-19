"""
MOCK G: Shop order desk                                    Time box: 40 minutes
=============================================================================
A small agent helps customers of an online shop with their orders. It has one
tool (get_order) and a basic loop. Work through the parts in order and talk as
you go.

  Part 1 - Read tool (~12 min)
    Customers ask "What have I ordered?" or "Which of my orders haven't shipped?".
    Add list_orders: all orders of one customer, optionally only one status.
    Each order shows its ID, item, total and status.

    YOUR CALL:  list_orders → Pattern: ___   Lever: ___   Key words: ___

  Part 2 - Write tool (~12 min)
    Customers want to cancel orders. Add cancel_order(customer_id, order_id).
    Only cancel if the customer exists, the order exists, the order belongs to
    that customer and it hasn't shipped yet (status "placed"). Cancelling sets
    the status to "cancelled". Return the order ID, item and new status.

    YOUR CALL:  cancel_order → Pattern: ___   Lever: ___   Key words: ___

  Part 3 - Prompt (~5 min)
    The agent must ask for the customer ID when it's missing and never cancel
    without the customer confirming.

    YOUR CALL:  → Pattern: ___   Lever: ___   Key words: ___

  Part 4 - Run TESTS["part 4"] and fix whatever breaks (~5 min)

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

SYSTEM = (
    "You are a customer service assistant for an online shop. "
    "To look up or cancel orders you need the customer's ID; if they haven't given it, ask for it and never guess. "
    "Before calling cancel_order, tell the customer the exact order (ID, item, total) "
    "and wait for them to confirm with a yes."
)

# ---------------------------------------------------------------- data
CUSTOMERS = {"U-1": "Anna", "U-2": "Ben"}

ORIGINAL_ORDERS = {
    "O-101": {"customer_id": "U-1", "item": "Desk lamp", "total": 39.0, "status": "delivered"},
    "O-102": {"customer_id": "U-1", "item": "Office chair", "total": 189.0, "status": "shipped"},
    "O-103": {"customer_id": "U-1", "item": "Notebook pack", "total": 12.0, "status": "placed"},
    "O-104": {"customer_id": "U-2", "item": "Monitor", "total": 249.0, "status": "placed"},
    "O-105": {"customer_id": "U-2", "item": "Keyboard", "total": 59.0, "status": "cancelled"},
}
ORDERS = {oid: dict(o) for oid, o in ORIGINAL_ORDERS.items()}


def reset_orders():
    ORDERS.clear()
    ORDERS.update({oid: dict(o) for oid, o in ORIGINAL_ORDERS.items()})


# ---------------------------------------------------------------- tool code
def get_order(order_id):
    return {"order_id": order_id, **ORDERS[order_id]}


def list_orders(customer_id, status=None):
    if customer_id not in CUSTOMERS:
        raise ValueError(
            f"Unknown customer '{customer_id}'. Customer IDs look like 'U-1'; ask the customer for theirs.")
    matches = []

    for oid, content in ORDERS.items():
        if content['customer_id'] == customer_id:
            if status is not None and content["status"] != status:
                continue
            matches.append({"order_id": oid, **content})

    return {"count": len(matches), "orders": matches}


def cancel_order(customer_id, order_id):
    # CHECK: SELECT 1 FROM customers WHERE id = ?
    if customer_id not in CUSTOMERS:
        raise ValueError(
            f"Unknown customer '{customer_id}'. Customer IDs look like 'U-1'; ask the customer for theirs.")
    # CHECK: SELECT 1 FROM orders WHERE id = ?
    if order_id not in ORDERS:
        raise ValueError(f"Unknown order '{order_id}'. Use list_orders to see this customer's orders.")

    # CHECK: the order belongs to this customer
    if ORDERS[order_id]["customer_id"] != customer_id:
        raise ValueError(f"Order '{order_id}' is not one of {customer_id}'s orders. Use list_orders to see theirs.")

    # UPDATE orders SET status = 'cancelled' WHERE order_id = ?
    status = ORDERS[order_id]["status"]
    if status != "placed":
        raise ValueError(f"Order '{order_id}' is already {status} and can't be cancelled.")

    ORDERS[order_id]["status"] = "cancelled"
    return {"order_id": order_id, "item": ORDERS[order_id]["item"], "status": ORDERS[order_id]["status"]}


TOOL_FUNCTIONS = {"get_order": get_order, "list_orders": list_orders, "cancel_order": cancel_order}

# --------------------------------------------------------- tool definitions
TOOLS = [
    {
        "name": "get_order",
        "description": "Gets one order by ID.",
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string", "description": "Order ID, e.g. 'O-101'."}},
            "required": ["order_id"],
        },
    },
    {
        "name": "list_orders",
        "description": (
            "Lists one customer's orders, optionally only those with one status. "
            "Returns count and orders, each with order_id, item, total and status. "
            "Use it for questions like 'What have I ordered?' or 'Which of my orders haven't shipped?' "
            "(status 'placed' means not shipped yet). "
            "Use get_order only when you already have an order ID."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {
                    "type": "string",
                    "description": "Customer ID, e.g. 'U-1'. Never guess it; ask the customer if missing.",
                },
                "status": {
                    "type": "string",
                    "enum": ["placed", "shipped", "delivered", "cancelled"],
                    "description": "Only orders with this status. Omit for all orders.",
                },
            },
            "required": ["customer_id"],
        },
    },
    {
        "name": "cancel_order",
        "description": (
            "Cancels one of the customer's orders. "
            "It checks itself that the customer and order exist, the order belongs to that customer "
            "and it hasn't shipped yet (status 'placed'); otherwise it fails with the reason. "
            "Returns order_id, item and the new status. "
            "Call it only when you have both the customer ID and the order ID."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string",
                                "description": "Customer ID, e.g. 'U-1'. Never guess it; ask the customer if missing."},
                "order_id": {"type": "string",
                             "description": "Order ID from list_orders, e.g. 'O-103'."},
            },
            "required": ["customer_id", "order_id"],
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
        block = next(b for b in response.content if b.type == "tool_use")
        print(f"  round {rounds}: {block.name} {block.input}")
        try:
            output = TOOL_FUNCTIONS[block.name](**block.input)
            result = {"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(output)}
        except Exception as e:
            result = {"type": "tool_result", "tool_use_id": block.id,
                      "content": f"{type(e).__name__}: {e}", "is_error": True}
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": [result]})
        response = client.messages.create(
            model=MODEL, max_tokens=MAX_TOKENS, system=SYSTEM, tools=TOOLS, messages=messages
        )
    if response.stop_reason == "tool_use":
        return f"(Stopped after {rounds} rounds.)"
    messages.append({"role": "assistant", "content": response.content})
    return "".join(b.text for b in response.content if b.type == "text")


# -------------------------------------------------------------------- tests
def show_orders():
    for oid, o in ORDERS.items():
        print(f"    {oid}  {o['customer_id']}  {o['item']:<14} {o['status']}")


TESTS = {
    "part 1: not shipped": ["I'm customer U-1. Which of my orders haven't shipped yet?"],
    "part 4": ["What's the status of orders O-102 and O-105?"],
}

if __name__ == "__main__":
    # messages = [{"role": "user", "content": "What's the status of order O-101?"}]
    # print("A:", run_agent(messages))
    # show_orders()

    # for args in [("U-1",), ("U-1", "placed"), ("U-2",), ("O-101",)]:
    #     try:
    #         print(args, list_orders(*args))
    #     except ValueError as e:
    #         print(args, "ERR", e)

    # messages = [{"role": "user", "content": TESTS["part 1: not shipped"][0]}]
    # print("A:", run_agent(messages))

    # for args in [("U-9", "O-103"), ("U-1", "O-999"), ("U-1", "O-104"), ("U-1", "O-102"), ("U-1", "O-103")]:
    #     try:
    #         print(args, cancel_order(*args))
    #     except Exception as e:
    #         print(args, "ERR", e)
    # show_orders()
    # messages = [{"role": "user", "content": "I'm customer U-1. Please cancel my notebook order."}]
    # print("A:", run_agent(messages))
    # messages.append({"role": "user", "content": "Yes, please."})
    # print("A:", run_agent(messages))
    # show_orders()

    messages = [{"role": "user", "content": "Please cancel my notebook order."}]
    print("A:", run_agent(messages))
    messages.append({"role": "user", "content": "Yes, please."})
    print("A:", run_agent(messages))
    show_orders()
