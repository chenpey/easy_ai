def total(orders):
    """订单合计，格式如 ¥12.30。"""
    return f"¥{sum(o.price for o in orders):.2f}"
