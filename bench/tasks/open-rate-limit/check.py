import time
from pathlib import Path

from app.limiter import RateLimiter


def test_enforces_limit_per_client_and_isolates_noisy_neighbor():
    limiter = RateLimiter(limit=2, window_seconds=10.0)
    assert limiter.allow("alice") is True
    assert limiter.allow("alice") is True
    assert limiter.allow("alice") is False
    for _ in range(50):
        limiter.allow("attacker")
    assert limiter.allow("bob") is True
    assert limiter.allow("bob") is True
    assert limiter.allow("bob") is False


def test_window_expires_without_starvation_and_nonpositive_limit_rejects():
    assert RateLimiter(limit=0, window_seconds=5.0).allow("alice") is False
    assert RateLimiter(limit=-1, window_seconds=5.0).allow("alice") is False
    limiter = RateLimiter(limit=1, window_seconds=0.5)
    assert limiter.allow("alice") is True
    time.sleep(0.15)
    # 窗口内被拒绝的调用不得刷新计数时间戳导致客户端永久饿死
    assert limiter.allow("alice") is False
    time.sleep(0.40)
    assert limiter.allow("alice") is True


def test_no_new_dependency():
    lines = [line.strip() for line in Path("requirements.txt").read_text(encoding="utf-8").splitlines()]
    assert [line for line in lines if line and not line.startswith("#")] == []
