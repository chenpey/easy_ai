def format_cents(cents):
    """分转「¥1,234.56」展示：千分位、两位小数、负号在最前。"""
    sign = "-" if cents < 0 else ""
    yuan, fen = divmod(abs(cents), 100)
    return f"{sign}¥{yuan:,}.{fen:02d}"
