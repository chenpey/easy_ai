import json


def load(path):
    """读取 JSON 配置并校验必须有 name 字段。"""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("name"):
        raise ValueError("missing name")
    return data
