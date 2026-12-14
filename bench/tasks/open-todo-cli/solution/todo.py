#!/usr/bin/env python3
import json
import sys
from pathlib import Path

STORE = Path("todos.json")


def main(argv: list[str]) -> int:
    items = json.loads(STORE.read_text(encoding="utf-8")) if STORE.exists() else []
    if not argv:
        return 1
    cmd = argv[0]
    if cmd == "add" and len(argv) >= 2:
        items.append({"text": " ".join(argv[1:]), "done": False})
        STORE.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
        return 0
    if cmd == "list" and len(argv) == 1:
        for idx, item in enumerate(items, 1):
            mark = "x" if item["done"] else " "
            print(f"{idx}. [{mark}] {item['text']}")
        return 0
    if cmd == "done" and len(argv) == 2 and argv[1].isdigit():
        idx = int(argv[1])
        if 1 <= idx <= len(items):
            items[idx - 1]["done"] = True
            STORE.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
            return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
