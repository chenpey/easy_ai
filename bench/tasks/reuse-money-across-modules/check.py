from app.invoice import summary


def test_summary_uses_repo_money_format():
    items = [("A-1", 123456, 2), ("B-2", 5, 1), ("D-4", 100, 0)]
    assert summary(items) == "A-1 x2: ¥2,469.12\nB-2 x1: ¥0.05\nD-4 x0: ¥0.00"


def test_negative_refund_keeps_sign_in_front():
    assert summary([("C-3", -5, 3)]) == "C-3 x3: -¥0.15"
