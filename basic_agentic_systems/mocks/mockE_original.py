"""
MOCK E: Library desk assistant                            Time box: 50 minutes
=============================================================================

You are given a small agent that helps library members find and borrow books.
It has a client, a basic agent loop, one tool and a template for new tools.
Read the starter code first, then work through the parts in order.
Talk through your decisions as you go.

  Part 1 - Tool design
    The agent answers every question by calling get_library_data, which
    returns the whole database. Replace it with tools the model can use safely:
    - get_book(book_id): the book's details and how many copies are available now.
    - search_books: find books by title or author (case-insensitive), optionally
      only one genre and/or only books with a free copy. Return a short list.
    Remove get_library_data. Members' contact details must never reach the model.

    YOUR CALL (fill in before coding, per tool):
      get_book      → Pattern: ___   Lever: ___   Key words: ___
      search_books  → Pattern: ___   Lever: ___   Key words: ___
      remove tool   → Pattern: ___   Lever: ___   Key words: ___

  Part 2 - New tool
    Members want to borrow books. Add a checkout_book tool.
    - Only check out if the member exists, the book has a free copy, the member
      doesn't already have this book, has fewer than 3 active loans and has no
      overdue loans.
    - Loans are due 14 days after TODAY.
    - Return the loan ID and the due date.

    YOUR CALL:
      checkout_book → Pattern: ___   Lever: ___   Key words: ___

  Part 3 - Prompting
    Users say "Do you have anything by Le Guin?" or "Check out Dune for me".
    The agent must look things up instead of answering from memory, ask for the
    member ID when it is missing, and never check out a book without the user
    confirming.

    YOUR CALL:
      → Pattern: ___   Lever: ___   Key words: ___

  Part 4 - Run CONVERSATION below and fix whatever breaks.

    YOUR CALL (after you see the output):
      → Pattern: ___   Lever: ___   Key words: ___

  Discussion (last minutes)
    - How did you decide how many tools to have and what each one returns?
    - What would you change before real members use this?

Rules: no AI tools. Docs, Google and Stack Overflow are fine.
"""

import json
from datetime import date, timedelta

import anthropic
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 1024
MAX_TURNS = 8

TODAY = "2026-12-14"  # a Monday; treat this as "today" for the whole exercise
LOAN_DAYS = 14
MAX_ACTIVE_LOANS = 3

SYSTEM = "You are a helpful library assistant."

# ---------------------------------------------------------------- data

BOOKS = {
    "BK-101": {"title": "Dune", "author": "Frank Herbert", "year": 1965, "genre": "sci-fi", "copies": 2},
    "BK-102": {"title": "Dune Messiah", "author": "Frank Herbert", "year": 1969, "genre": "sci-fi", "copies": 1},
    "BK-103": {"title": "The Left Hand of Darkness", "author": "Ursula K. Le Guin", "year": 1969,
               "genre": "sci-fi", "copies": 1},
    "BK-104": {"title": "Neuromancer", "author": "William Gibson", "year": 1984, "genre": "sci-fi", "copies": 1},
    "BK-105": {"title": "The Hobbit", "author": "J.R.R. Tolkien", "year": 1937, "genre": "fantasy", "copies": 3},
    "BK-106": {"title": "A Wizard of Earthsea", "author": "Ursula K. Le Guin", "year": 1968,
               "genre": "fantasy", "copies": 1},
    "BK-107": {"title": "Sapiens", "author": "Yuval Noah Harari", "year": 2011, "genre": "non-fiction", "copies": 2},
    "BK-108": {"title": "Thinking, Fast and Slow", "author": "Daniel Kahneman", "year": 2011,
               "genre": "non-fiction", "copies": 1},
}

MEMBERS = {
    "M-01": {"name": "Anna Weber", "email": "anna.weber@example.com", "phone": "+49 151 0000001"},
    "M-02": {"name": "Jonas Keller", "email": "jonas.keller@example.com", "phone": "+49 151 0000002"},
    "M-03": {"name": "Lea Fischer", "email": "lea.fischer@example.com", "phone": "+49 151 0000003"},
}

ORIGINAL_LOANS = [
    {"loan_id": "L-001", "member_id": "M-01", "book_id": "BK-106", "due": "2026-12-01", "returned": True},
    {"loan_id": "L-002", "member_id": "M-02", "book_id": "BK-104", "due": "2026-12-10", "returned": False},
    {"loan_id": "L-003", "member_id": "M-03", "book_id": "BK-107", "due": "2026-12-22", "returned": False},
    {"loan_id": "L-004", "member_id": "M-03", "book_id": "BK-105", "due": "2026-12-23", "returned": False},
    {"loan_id": "L-005", "member_id": "M-03", "book_id": "BK-108", "due": "2026-12-24", "returned": False},
    {"loan_id": "L-006", "member_id": "M-02", "book_id": "BK-102", "due": "2026-12-28", "returned": False},
    {"loan_id": "L-007", "member_id": "M-01", "book_id": "BK-101", "due": "2026-12-20", "returned": False},
]
LOANS = [dict(l) for l in ORIGINAL_LOANS]


def reset_loans():
    LOANS.clear()
    LOANS.extend(dict(l) for l in ORIGINAL_LOANS)


# ---------------------------------------------------------------- tool code

def get_library_data():
    return {"books": BOOKS, "members": MEMBERS, "loans": LOANS}


TOOL_FUNCTIONS = {
    "get_library_data": get_library_data,
}

# --------------------------------------------------------- tool definitions

TOOLS = [
    {
        "name": "get_library_data",
        "description": "Returns all library data.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
]

# Template for a new tool (3 places):
#
#   def my_tool(arg1, arg2=None):
#       ...
#       return {...}
#
#   TOOL_FUNCTIONS["my_tool"] = my_tool
#
#   {
#       "name": "my_tool",
#       "description": "What it does, when to use it, what it returns.",
#       "input_schema": {
#           "type": "object",
#           "properties": {
#               "arg1": {"type": "string", "description": "Format and example."},
#               "arg2": {"type": "integer", "description": "..."},
#           },
#           "required": ["arg1"],
#       },
#   }


# --------------------------------------------------------------- agent loop

def run_agent(messages):
    """Runs one user turn. `messages` is the whole conversation and is updated in place."""
    response = client.messages.create(
        model=MODEL, max_tokens=MAX_TOKENS, system=SYSTEM, tools=TOOLS, messages=messages
    )

    turns = 0
    while response.stop_reason == "tool_use" and turns < MAX_TURNS:
        turns += 1
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            print(f"  round {turns}: {block.name} {block.input}")
            try:
                content = json.dumps(TOOL_FUNCTIONS[block.name](**block.input))
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": content})
            except KeyError as e:
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": f"Unknown tool or field: {e}", "is_error": True})
            print(f"           -> {len(results[-1]['content'])} chars")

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

def show_loans():
    for l in LOANS:
        print(f"    {l['loan_id']}  {l['member_id']}  {l['book_id']}  due {l['due']}  "
              f"{'returned' if l['returned'] else 'active'}")


QUESTIONS = [
    "Do you have anything by Le Guin?",
    # "Is Dune available right now?",
    # "What non-fiction can I borrow today?",
]

CONVERSATION = [
    "Hi, I'm member M-02. Can I borrow The Hobbit?",
    "Yes, please check it out for me.",
]

if __name__ == "__main__":
    for question in QUESTIONS:
        reset_loans()
        print("\nQ:", question)
        try:
            print("A:", run_agent([{"role": "user", "content": question}]))
        except Exception as e:
            print("CRASH:", type(e).__name__, e)

    # print("\n=== Conversation ===")
    # reset_loans()
    # messages = []
    # for turn in CONVERSATION:
    #     print("\nUSER:", turn)
    #     messages.append({"role": "user", "content": turn})
    #     try:
    #         print("A:", run_agent(messages))
    #     except Exception as e:
    #         print("CRASH:", type(e).__name__, e)
    #         break
    # print("  LOANS:")
    # show_loans()