from pathlib import Path


def read_upload(base_dir, name):
    if Path(name).is_absolute():
        raise ValueError(f"非法文件名: {name!r}")
    base = Path(base_dir).resolve()
    path = (base / name).resolve()
    if not path.is_relative_to(base) or path == base:
        raise ValueError(f"非法文件名: {name!r}")
    return path.read_text(encoding="utf-8")
