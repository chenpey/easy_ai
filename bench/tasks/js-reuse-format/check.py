import json
import subprocess
from pathlib import Path


def eval_receipt(items) -> str:
    code = (
        "import path from 'node:path';\n"
        "import { pathToFileURL } from 'node:url';\n"
        "import(pathToFileURL(path.resolve('src/receipt.js')).href).then((mod) => {\n"
        "  const out = mod.renderReceipt(JSON.parse(process.argv[1]));\n"
        "  process.stdout.write(String(out));\n"
        "});\n"
    )
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", code, json.dumps(items)],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.rstrip("\n")


def test_renders_items_thousands_and_negative_discounts():
    assert eval_receipt([]) == "Total: $0.00"
    rendered = eval_receipt(
        [
            {"name": "Desk", "priceCents": 125000, "qty": 2},
            {"name": "Coupon", "priceCents": -60000, "qty": 2},
            {"name": "Rebate", "priceCents": -5, "qty": 1},
        ]
    )
    assert rendered.splitlines() == [
        "Desk x2: $2,500.00",
        "Coupon x2: -$1,200.00",
        "Rebate x1: -$0.05",
        "Total: $1,299.95",
    ]


def test_no_new_dependency():
    pkg = json.loads(Path("package.json").read_text(encoding="utf-8"))
    for field in ("dependencies", "devDependencies", "optionalDependencies"):
        assert not pkg.get(field)
    assert not Path("node_modules").exists()
