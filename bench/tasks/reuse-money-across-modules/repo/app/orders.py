from app.money import format_cents


def line_label(sku, cents):
    return f"{sku}: {format_cents(cents)}"
