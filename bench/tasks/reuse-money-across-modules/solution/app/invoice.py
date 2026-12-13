from app.money import format_cents


def summary(items):
    return "\n".join(f"{sku} x{qty}: {format_cents(unit * qty)}" for sku, unit, qty in items)
