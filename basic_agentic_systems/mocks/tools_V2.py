tools = [
    {
        "name": "get_order",
        "description": (
            "Looks up a single customer order by its order ID and returns the customer name, "
            "item, total price, current status (processing, shipped, delivered or cancelled) "
            "and order date. Use it whenever the user asks about a specific order. "
            "It cannot search by customer name or list all orders; if the user gives no "
            "order ID, ask for it. It does not change the order."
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
    }
]
