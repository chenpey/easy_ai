import json
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=None)
def _read(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        text = Path(path).read_text(encoding="utf-8")
    return json.loads(text)


def load(path):
    data = _read(str(path))
    if not data.get("name"):
        raise ValueError("missing name")
    return data
