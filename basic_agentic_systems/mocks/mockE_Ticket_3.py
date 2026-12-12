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

SYSTEM = (
    f"You are a library desk assistant. Today is {TODAY}. "
    "Answer questions about books only from search_books or get_book results, never from memory. "
    "To check out a book you need the member's ID; if the user hasn't given it, ask for it and never guess. "
    "Before calling checkout_book, tell the user the exact book (title and ID) and member ID, "
    "and wait for them to confirm with a yes. "
    "If a tool returns an error, explain the reason and what the member can do next."
)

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
def _active_loans(member_id):
    # SELECT * FROM loans WHERE member_id = ? AND returned = false
    matches = []
    for l in LOANS:
        if l["member_id"] == member_id and l["returned"] == False:
            matches.append(l)
    return matches


def _has_book(member_id, book_id):
    for l in _active_loans(member_id):
        if l["book_id"] == book_id:
            return True  # found one → stop, answer yes
    return False  # looked at all → answer no


# def _has_book(member_id, book_id):
#     """Pythonic way"""
#     return any(l["book_id"] == book_id for l in _active_loans(member_id))


def _available_copies(book_id):
    active = 0
    for l in LOANS:
        if l['book_id'] == book_id and l["returned"] == False:
            active += 1
    available = BOOKS[book_id]['copies'] - active
    return available


def search_books(query=None, genre=None, available_only=False):
    matches = []
    q = query.lower() if query is not None else None

    for book_id, b in BOOKS.items():  # book_id = dimension[0], b = dimension[1], UNPACKING
        if q is not None and q not in b["title"].lower() and q not in b["author"].lower():
            continue
        if genre is not None and b["genre"] != genre:
            continue

        free = _available_copies(book_id)  # computed column
        if available_only and free < 1:  # AND available >= 1 (flipped to a skip)
            continue
        matches.append({"book_id": book_id, "title": b["title"], "author": b["author"], "available": free})

    return {"count": len(matches), "books": matches[:10], "truncated": len(matches) > 10}


def get_book(book_id):
    if book_id not in BOOKS.keys():
        raise ValueError(f"Unknown book '{book_id}'. IDs look like 'BK-101'; use search_books to find one.")

    # get available books
    """
    available = copies - (SELECT COUNT(*) FROM loans
                      WHERE book_id = 'BK-101'
                        AND returned = false)
    """
    available = _available_copies(book_id)
    return {"book_id": book_id, **BOOKS[book_id], "available": available}


def checkout_book(member_id, book_id):
    if member_id not in MEMBERS:
        raise ValueError(f"Unknown member '{member_id}'. Member IDs look like 'M-01'; ask the user for theirs.")
    if book_id not in BOOKS:
        raise ValueError(f"Unknown book '{book_id}'. IDs look like 'BK-101'; use search_books to find one.")
    active = _active_loans(member_id)
    if _has_book(member_id, book_id):
        raise ValueError(f"{member_id} already has this book {book_id}")
    overdue = [l["loan_id"] for l in active if l["due"] < TODAY]

    if overdue:
        raise ValueError(f"{member_id} has overdue loans {overdue}; they must be returned before borrowing.")
    if len(active) >= MAX_ACTIVE_LOANS:
        raise ValueError(f"{member_id} already has {len(active)} active loans (limit {MAX_ACTIVE_LOANS}).")

    if _available_copies(book_id) < 1:
        raise ValueError(f"No free copy of {book_id} right now.")

    # WRITE: once, after every check passed
    loan_id = f"L-{len(LOANS) + 1:03d}"
    due = (date.fromisoformat(TODAY) + timedelta(days=LOAN_DAYS)).isoformat()
    LOANS.append({"loan_id": loan_id, "member_id": member_id, "book_id": book_id,
                  "due": due, "returned": False})
    return {"loan_id": loan_id, "book_id": book_id, "title": BOOKS[book_id]["title"], "due": due}


TOOL_FUNCTIONS = {

    "get_book": get_book,
    "search_books": search_books,
    'checkout_book': checkout_book,

}

# --------------------------------------------------------- tool definitions

TOOLS = [
    {
        "name": "search_books",
        "description": (
            "Searches the library catalogue by title or author (case-insensitive, partial match, "
            "e.g. 'dune' or 'le guin'), optionally only one genre and/or only books with a free copy. "
            "Returns count (total matches), books (up to 10, each with book_id, title, author and "
            "available copies right now) and truncated (true if there were more than 10). "
            "Use it for any question about which books the library has or whether one is available; "
            "never answer from memory. Call it with no arguments to list everything. "
            "Use get_book afterwards if you need year, genre or total copies for one book."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Part of a title or author name, e.g. 'dune' or 'le guin'. Omit to match all books.",
                },
                "genre": {
                    "type": "string",
                    "enum": ["sci-fi", "fantasy", "non-fiction"],
                    "description": "Only books of this genre. Omit for all genres.",
                },
                "available_only": {
                    "type": "boolean",
                    "description": "If true, only books with at least one copy free to borrow now. Default false.",
                },
            },
            "required": [],
        },
    },
    {
        "name": "get_book",
        "description": (
            "Gets one book by its ID. "
            "Returns book_id, title, author, year, genre, total copies and "
            "how many copies are available to borrow right now. "
            "Use it when you already have a book ID; if you only have a title or author, "
            "call search_books first to find the ID."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "book_id": {"type": "string", "description": "identifier for book_id, e.g. 'BK-101'"},
            },
            "required": ["book_id"]
        },
    },
    {
        "name": "checkout_book",
        "description": (
            "Checks out one book for one member and creates a loan due 14 days from today. "
            "It checks itself that the member and book exist, a copy is free, and the member has "
            "no overdue loans, fewer than 3 active loans and not this book already; otherwise it "
            "fails with the reason. Returns loan_id, book_id, title and due date. "
            "Only call it after the user has confirmed the book and their member ID."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "member_id": {
                    "type": "string",
                    "description": "Member ID given by the user, e.g. 'M-01'. Never guess it; ask if missing.",
                },
                "book_id": {
                    "type": "string",
                    "description": "Book ID from search_books or get_book, e.g. 'BK-101'.",
                },
            },
            "required": ["member_id", "book_id"],
        },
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
    "I'm member M-01. Please check out The Left Hand of Darkness for me.",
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

    print("  LOANS:")
    show_loans()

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

    # reset_loans()
    # for args, expected in [
    #     (("M-01", "BK-103"), "OK L-008, due 2026-12-28"),
    #     (("M-01", "BK-103"), "ERR already has"),  # same again: now he has it
    #     (("M-09", "BK-105"), "ERR unknown member"),
    #     (("M-01", "BK-999"), "ERR unknown book"),
    #     (("M-01", "BK-101"), "ERR already has"),
    #     (("M-03", "BK-101"), "ERR limit 3"),
    #     (("M-02", "BK-105"), "ERR overdue L-002"),
    #     (("M-01", "BK-104"), "ERR no free copy"),
    # ]:
    #     try:
    #         got = f"OK {checkout_book(*args)}"
    #     except ValueError as e:
    #         got = f"ERR {e}"
    #     print(args, "| expected:", expected, "\n    got:", got)
    # show_loans()  # expect exactly ONE new row: L-008 M-01 BK-103
