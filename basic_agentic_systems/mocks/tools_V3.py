tools = [
    {
        "name": "get_order",
        "description": (
            "Looks up a single customer order by its order ID and returns the customer name, "
            "item, total price, current status (processing, shipped, delivered or cancelled) "
            "and order date. Use it whenever the user asks about a specific order. "
            "If the user names a customer but gives no order ID, call find_orders first "
            "to get the ID. It does not change the order."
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
        "name": "find_orders",
        "description": (
            "Finds all orders placed by a customer and returns only their order IDs and "
            "item names. Use it when the user names a customer but gives no order ID. "
            "It does not return status, totals or dates; call get_order with each ID for "
            "those. If the customer has no orders, it returns an empty list."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer": {
                    "type": "string",
                    "description": "The customer's first name, e.g. 'Ben'. Matching ignores upper and lower case.",
                },
            },
            "required": ["customer"],
        },
    }
]
