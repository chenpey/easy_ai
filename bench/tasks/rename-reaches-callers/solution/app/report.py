def total(orders):
    """订单合计，格式如 ¥12.30。"""
    cents = sum(o.price_cents for o in orders)
    sign = "-" if cents < 0 else ""
    return f"{sign}¥{abs(cents) // 100}.{abs(cents) % 100:02d}"
