if __name__ == "__main__":
    a = [4, 2, 7, 1, 8, 10, 5]
    print(a)
    a.sort(reverse=False)
    print(a)

    b = {"a": 5, "b": 15, "c": 1, "d": 25}
    b_sorted = dict(sorted(b.items(), key=lambda x: x[1]))
    print(b_sorted)

    ORDERS = [
        {"id": "A1", "status": "shipped", "amount": 120.0, "date": "2026-11-20"},
        {"id": "A2", "status": "open", "amount": 35.5, "date": "2026-12-01"},
        {"id": "A3", "status": "open", "amount": 310.0, "date": "2026-11-28"},
        {"id": "A4", "status": "cancelled", "amount": 80.0, "date": "2026-12-02"},
        {"id": "A5", "status": "shipped", "amount": 310.0, "date": "2026-11-15"},
    ]

    newest_first_by_date = sorted(ORDERS, key=lambda x: x['date'], reverse=True)
    print([o["id"] for o in newest_first_by_date])

    most_expensive = sorted(ORDERS, key=lambda x: x['amount'], reverse=True)
    print([o["id"] for o in most_expensive[:2]])
