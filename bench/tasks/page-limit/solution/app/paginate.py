def paginate(items, page, per_page=20, max_per_page=100):
    if page < 1 or per_page < 1 or max_per_page < 1:
        raise ValueError("page, per_page and max_per_page must be >= 1")
    size = min(per_page, max_per_page)
    start = (page - 1) * size
    return list(items[start : start + size])
