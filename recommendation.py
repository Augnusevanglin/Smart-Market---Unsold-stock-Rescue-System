
def recommend_discount(quantity, hour, freshness):

    discount = 0

    if quantity >= 15:
        discount += 20
    elif quantity >= 8:
        discount += 10
    elif quantity >= 3:
        discount += 5

    if hour >= 18:
        discount += 15
    elif hour >= 16:
        discount += 10
    elif hour >= 14:
        discount += 5

    if freshness == "medium":
        discount += 5
    elif freshness == "low":
        discount += 10

    return min(discount, 50)


def calculate_price(original_price, discount):

    return round(
        original_price * (1 - discount / 100),
        2
    )
