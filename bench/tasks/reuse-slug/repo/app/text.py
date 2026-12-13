import re
import unicodedata


def slugify(title):
    """标题转 URL 片段：去掉重音、转小写，非字母数字折叠为单个连字符。"""
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")
