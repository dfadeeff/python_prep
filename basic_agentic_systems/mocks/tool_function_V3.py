ORDERS = {
    "A1": {"customer": "Anna", "item": "Headphones", "total": 120.00, "status": "shipped", "ordered": "2026-11-20"},
    "A2": {"customer": "Ben", "item": "Coffee grinder", "total": 35.50, "status": "processing",
           "ordered": "2026-12-01"},
    "A3": {"customer": "Chloe", "item": "Desk lamp", "total": 310.00, "status": "delivered", "ordered": "2026-11-28"},
    "A4": {"customer": "David", "item": "Backpack", "total": 80.00, "status": "cancelled", "ordered": "2026-12-02"},
}


def get_order(order_id):
    if order_id in ORDERS:
        return {"order_id": order_id, **ORDERS[order_id]}
    raise ValueError(f"No order with ID '{order_id}'")


def find_orders(customer):
    wanted = customer.strip().lower()
    matches = []
    for order_id, order in ORDERS.items():
        if order['customer'].lower() == wanted:
            matches.append({"order_id": order_id, "item": order["item"]})
    return matches


TOOL_FUNCTIONS = {"get_order": get_order, "find_orders": find_orders}

if __name__ == "__main__":
    print(find_orders("Anna"))
    print(find_orders("Daniel"))
