import copy

ORDER = {"customer": "Anna", "items": ["Headphones", "Case"]}

shallow = {**ORDER}
deep = copy.deepcopy(ORDER)
shallow["customer"] = "Bob"

shallow["items"].append("Cable")

deep["items"].append("Charger")

if __name__ == "__main__":
    print(shallow)
    print(ORDER)
    print(deep)
    print(ORDER)