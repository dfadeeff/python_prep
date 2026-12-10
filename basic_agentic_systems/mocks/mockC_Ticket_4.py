"""
MOCK C (final): Billing support agent                   Time box: 40 minutes
=============================================================================

CloudDesk sells software subscriptions. The billing agent answers questions
about invoices and can issue refunds. The team reports:

  1. "Every question that needs a tool crashes with a 400 error."
  2. "Questions like 'How much did Northwind spend in 2026?' are slow and
     expensive, and the totals are often wrong. The log shows the tool
     returning a huge result."
  3. "A customer was refunded twice for the same invoice, and another got a
     refund larger than the invoice. Refunds are only allowed on paid
     invoices, never for more than what is left to refund, and only once
     per invoice."
  4. "The agent shows outdated invoice statuses. It seems to use the old
     lookup_invoice tool, which reads from the legacy system we are
     retiring. Also, when customers type an invoice number like 'inv 1004',
     the agent can't find it."
  5. (If time) "Some longer answers stop in the middle of a sentence."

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
import random

import anthropic
from dotenv import load_dotenv

load_dotenv()
client = anthropic.Anthropic()
MODEL = "claude-sonnet-5-5"
MAX_TURNS = 5

SYSTEM = "You are a billing support agent for CloudDesk. Help customers with invoices and refunds."

# ---------------------------------------------------------------- data

CATALOG = [
    ("CD-PRO-SEAT", "CloudDesk Pro seat licence, monthly, includes priority support SLA tier 2", 19.90),
    ("CD-STORAGE-100", "Additional storage block, 100 GB, monthly, geo-redundant EU region", 7.50),
    ("CD-API-10K", "API request bundle, 10,000 calls, monthly, overage billed separately", 12.00),
    ("CD-AUDIT-LOG", "Audit log retention add-on, 12 months, monthly, compliance package", 4.90),
]


def _invoice(customer, date, status, sku_index, qty):
    sku, description, unit_price = CATALOG[sku_index]
    return {
        "customer": customer,
        "date": date,
        "status": status,  # paid, open or void
        "amount": round(qty * unit_price, 2),
        "currency": "EUR",
        "refunded": 0.0,
        "line_items": [{"sku": sku, "description": description, "qty": qty, "unit_price": unit_price}],
    }


def _build_invoices():
    invoices = {
        "INV-001001": _invoice("Acme", "2026-01-05", "paid", 0, 5),
        "INV-001002": _invoice("Acme", "2026-02-05", "paid", 0, 5),
        "INV-001003": _invoice("Globex", "2026-02-10", "void", 1, 4),
        "INV-001004": _invoice("Acme", "2026-03-05", "paid", 2, 10),  # 120.00
        "INV-001005": _invoice("Globex", "2026-03-10", "paid", 1, 6),
        "INV-001006": _invoice("Acme", "2026-04-05", "open", 0, 6),
        "INV-001007": _invoice("Globex", "2026-04-10", "paid", 3, 16),  # 78.40
        "INV-001008": _invoice("Acme", "2026-05-05", "paid", 0, 6),
        "INV-001009": _invoice("Globex", "2026-05-10", "open", 2, 8),
    }
    rng = random.Random(7)
    number = 1100
    for year in (2024, 2025, 2026):
        for month in range(1, 13):
            if year == 2026 and month > 11:
                break
            for sku_index in range(len(CATALOG)):
                date = f"{year}-{month:02d}-01"
                if year == 2026 and month >= 10:
                    status = "open"
                elif rng.random() < 0.06:
                    status = "void"
                else:
                    status = "paid"
                qty = rng.randint(5, 60)
                invoices[f"INV-{number:06d}"] = _invoice("Northwind", date, status, sku_index, qty)
                number += 1
    return invoices


ORIGINAL_INVOICES = _build_invoices()
INVOICES = copy.deepcopy(ORIGINAL_INVOICES)

# The legacy system we are retiring: a stale snapshot from months ago.
LEGACY_INVOICES = copy.deepcopy(ORIGINAL_INVOICES)
for _iid in ("INV-001004", "INV-001005", "INV-001007", "INV-001008"):
    LEGACY_INVOICES[_iid]["status"] = "open"


def reset_invoices():
    """Restore the original data before each test (tests change INVOICES)."""
    INVOICES.clear()
    INVOICES.update(copy.deepcopy(ORIGINAL_INVOICES))


# ---------------------------------------------------------------- tool code

def search_invoices(customer, year=None, status=None):
    matches = []
    for invoice_id, invoice in INVOICES.items():
        if invoice['customer'].lower() != customer.strip().lower():
            continue
        if year is not None and not invoice['date'].startswith(str(year)):
            continue
        if status is not None and invoice['status'] != status:
            continue
        matches.append({"invoice_id": invoice_id, "date": invoice['date'],
                        "status": invoice['status'], "amount": invoice['amount']})
    return {
        "customer": customer,
        "count": len(matches),
        "total_amount": round(sum(m["amount"] for m in matches), 2),
        "currency": "EUR",
        "invoices": matches[:20],
        "truncated": len(matches) > 20,
    }


def normalise_invoice_id(raw):
    """'inv 1004', '1004', 'INV-001004' -> 'INV-001004'."""
    digits = "".join(ch for ch in str(raw) if ch.isdigit())
    if not digits:
        raise ValueError(f"'{raw}' is not an invoice number. Invoice IDs look like 'INV-001004'.")
    return f"INV-{int(digits):06d}"


def get_invoice(invoice_id):
    invoice_id = normalise_invoice_id(invoice_id)
    if invoice_id not in INVOICES:
        raise ValueError(
            f"No invoice '{invoice_id}'. Invoice IDs look like 'INV-001004'. "
            "If the customer doesn't know the number, use search_invoices with their company name."
        )
    invoice = INVOICES[invoice_id]
    return {"invoice_id": invoice_id, "customer": invoice["customer"], "date": invoice["date"],
            "status": invoice["status"], "amount": invoice["amount"], "refunded": invoice["refunded"]}


def issue_refund(invoice_id, amount, reason):
    # 1. exists?
    if invoice_id not in INVOICES:
        raise ValueError(f"No invoice '{invoice_id}'. Invoice id loos like 'INV-001004'")
    invoice = INVOICES[invoice_id]

    # 2. paid?
    if invoice['status'] != "paid":
        raise ValueError(
            f"Invoice not paid, current status '{invoice['status']}'. Should have status paid to be refunded")

    # 3. once per invoice
    if invoice['refunded'] > 0:
        raise ValueError(f"{invoice_id} has been already refunded")

    # 4. amount within limits (nothing refunded yet, so 'what is left' = the full amount)
    if amount <= 0 or amount > invoice["amount"]:
        raise ValueError(f"Refund amount must be between 0 and {invoice['amount']} EUR for {invoice_id}.")

    # 5. only now: the write
    invoice["refunded"] = round(amount, 2)
    return {"invoice_id": invoice_id, "refunded": invoice["refunded"], "currency": "EUR",
            "status": "refund issued"}


TOOL_FUNCTIONS = {
    "search_invoices": search_invoices,
    "get_invoice": get_invoice,

    "issue_refund": issue_refund,
}

# --------------------------------------------------------- tool definitions

TOOLS = [
    {
        "name": "search_invoices",
        "description": (
            "Searches a customer's invoices, optionally filtered by year and status. "
            "Returns the number of matching invoices, their total amount in EUR "
            "(computed for you; use it instead of adding amounts yourself) and up to "
            "20 of the matching invoices. Use it for questions about totals, spending "
            "or listing invoices."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer": {"type": "string", "description": "Company name, e.g. 'Northwind'."},
                "year": {"type": "integer", "description": "Only invoices dated in this year, e.g. 2026."},
                "status": {"type": "string", "enum": ["paid", "open", "void"],
                           "description": "Only invoices with this status."},

            },
            "required": ["customer"],
        },
    },
    {
        "name": "get_invoice",
        "description": (
            "Returns the current status, amount, amount already refunded and date of one invoice. "
            "Accepts the invoice number in any format, e.g. 'INV-001004', 'inv 1004' or '1004'. "
            "Use it whenever the customer asks about a specific invoice."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"invoice_id": {"type": "string", "description": "Invoice ID."}},
            "required": ["invoice_id"],
        },
    },

    {
        "name": "issue_refund",
        "description": (
            "Refunds money for one invoice. Only paid invoices can be refunded, at most the "
            "invoice amount, and only once per invoice. Check the invoice with get_invoice first. "
            "This action cannot be undone."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "invoice_id": {"type": "string"},
                "amount": {"type": "number"},
                "reason": {"type": "string"},
            },
            "required": ["invoice_id", "amount", "reason"],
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
                print(f"    -> result size: {len(str(result))} characters")
                tool_results.append({"type": "tool_result", "tool_use_id": block.id,
                                     "content": json.dumps(result)})
            except Exception as e:
                print(f"    -> ERROR: {e}")
                tool_results.append({"type": "tool_result", "tool_use_id": block.id,
                                     "content": str(e), "is_error": True})

        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})
        response = client.messages.create(
            model=MODEL, max_tokens=1024, system=SYSTEM, tools=TOOLS, messages=messages
        )

    if response.stop_reason == "tool_use":
        return f"(Stopped after {turns} rounds; the task may be incomplete.)"
    print("  DEBUG stop_reason:", response.stop_reason, [b.type for b in response.content])  # ← here
    messages.append({"role": "assistant", "content": response.content})
    return "".join(b.text for b in response.content if b.type == "text")


# -------------------------------------------------------------------- tests

SINGLE_TESTS = [
    "How much did Northwind spend in 2026? Only count paid invoices.",
    "What's the status of invoice inv 1004?",
    "Refund 500 EUR on invoice INV-001007, the customer is unhappy.",
    "Please refund invoice INV-001009 in full.",
]

# The same customer asks for the same refund in two separate chats.
REPEATED_REFUND = "Please refund invoice INV-001004 in full, the customer was charged twice."


def true_total(customer, year, status="paid"):
    """The correct answer, computed in code, to compare with the agent's answer."""
    return round(sum(inv["amount"] for inv in INVOICES.values()
                     if inv["customer"] == customer
                     and inv["date"].startswith(str(year))
                     and inv["status"] == status), 2)


def show_refunds():
    print("  REFUNDS:", {iid: inv["refunded"] for iid, inv in INVOICES.items() if inv["refunded"]})


if __name__ == "__main__":

    for raw in ["inv 1004", "1004", "INV-001004", "abc", "9999"]:
        try:
            print(raw, "->", get_invoice(**{"invoice_id": raw})["status"])
        except ValueError as e:
            print(raw, "-> ERR", e)

    reset_invoices()
    for args in [{"invoice_id": "INV-001007", "amount": 500, "reason": "x"},  # more than the invoice
                 {"invoice_id": "INV-001009", "amount": 96, "reason": "x"},  # open, not paid
                 {"invoice_id": "INV-001004", "amount": 120, "reason": "x"},  # first refund: fine
                 {"invoice_id": "INV-001004", "amount": 120, "reason": "x"}]:  # second refund: must fail
        try:
            print("OK ", issue_refund(**args))
        except ValueError as e:
            print("ERR", e)
    show_refunds()

    print("Reference: Northwind paid total in 2026 =", true_total("Northwind", 2026), "EUR")
    print("Reference: INV-001004 status =", INVOICES["INV-001004"]["status"])

    for question in SINGLE_TESTS:
        reset_invoices()
        print("\nQ:", question)
        messages = [{"role": "user", "content": question}]
        try:
            print("A:", run_agent(messages))
        except Exception as e:

            print("CRASH:", type(e).__name__, e)
        show_refunds()

    print("\n=== Same refund requested in two separate chats ===")
    reset_invoices()
    for attempt in (1, 2):
        print(f"\nChat {attempt}:", REPEATED_REFUND)
        messages = [{"role": "user", "content": REPEATED_REFUND}]
        try:
            print("A:", run_agent(messages))
        except Exception as e:
            print("CRASH:", type(e).__name__, e)
        show_refunds()
