"""
MOCK A: Order support agent                      Time box: 25 minutes
=================================================================

You inherit this agent from a colleague. The support team reports:

  1. "Every question about an order fails."
  2. "Asking to compare two orders crashes."
  3. "When a customer types a wrong order ID, the agent breaks."
  4. "When customers ask about their order by NAME ('What's Ben's order
     status?'), the agent asks them for an order ID. Please make that work."

Your job:
  - Run the file first and look at what actually happens.
  - Fix one problem at a time, rerun, and say which lever it was
    (1 definition, 2 tool code, 3 prompt, 4 loop, 5 toolset).
  - Number 4 is a feature request, not a bug.
  - If you have time left: what else would you improve, and why?

Rules: no AI tools. Docs, Google and Stack Overflow are fine.
"""

import json

import anthropic
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
MAX_TURNS = 5

SYSTEM = "You are a customer support assistant for an online shop. Be concise."

ORDERS = {
    "A1": {"customer": "Anna", "item": "Headphones", "total": 120.00, "status": "shipped", "ordered": "2026-11-20"},
    "A2": {"customer": "Ben", "item": "Coffee grinder", "total": 35.50, "status": "processing",
           "ordered": "2026-12-01"},
    "A3": {"customer": "Chloe", "item": "Desk lamp", "total": 310.00, "status": "delivered", "ordered": "2026-11-28"},
    "A4": {"customer": "David", "item": "Backpack", "total": 80.00, "status": "cancelled", "ordered": "2026-12-02"},
}


# ---------------------------------------------------------------- tool code

def get_order(order_id):
    if order_id in ORDERS:
        return {"order_id": order_id, **ORDERS[order_id]}
    raise ValueError(f"No order with ID '{order_id}'")


TOOL_FUNCTIONS = {"get_order": get_order}

# --------------------------------------------------------- tool definitions

TOOLS = [
    {
        "name": "get_order",
        "description": "Gets an order.",
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string"},
            },
            "required": ["order_id"],
        },
    },
]


# --------------------------------------------------------------- agent loop

def run_agent(question):
    messages = [{"role": "user", "content": question}]
    response = client.messages.create(
        model=MODEL, max_tokens=1024, system=SYSTEM, tools=TOOLS, messages=messages
    )

    turns = 0
    while response.stop_reason == "tool_use" and turns < MAX_TURNS:
        turns += 1
        tool_results = []

        for call in response.content:
            if call.type == "tool_use":
                # call = next(b for b in response.content if b.type == "tool_use")
                print(f"  round {turns}: {call.name} {call.input}")
                try:
                    result = TOOL_FUNCTIONS[call.name](**call.input)
                    tool_results.append({"type": "tool_result", "tool_use_id": call.id,
                                         "content": json.dumps(result)})

                except Exception as e:

                    tool_results.append({"type": "tool_result", "tool_use_id": call.id,
                                        "content":str(e),"is_error":True})

        messages.append({"role": "assistant", "content": response.content})
        messages.append({
            "role": "user",
            "content": tool_results,
        })
        response = client.messages.create(
            model=MODEL, max_tokens=1024, system=SYSTEM, tools=TOOLS, messages=messages
        )

    if response.stop_reason == "tool_use":
        return f"(Stopped after {turns} rounds; the task may be incomplete.)"
    return "".join(b.text for b in response.content if b.type == "text")


# -------------------------------------------------------------------- tests

TESTS = [
    "What's the status of order A2?",
    "Compare the totals of orders A1 and A3.",
    "Where is order Z9?",
    "What's the status of Ben's order?",
]

if __name__ == "__main__":
    for question in TESTS:
        print("\nQ:", question)
        try:
            print("A:", run_agent(question))
        except Exception as e:
            print("CRASH:", type(e).__name__, e)
