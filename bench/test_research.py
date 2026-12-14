import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import pytest

ROOT = Path(__file__).resolve().parent.parent
RESEARCH_DIR = ROOT / "bench" / "research"
CHECKER = RESEARCH_DIR / "check_fixture.py"
REPORTS = RESEARCH_DIR / "reports"


def run_checker(report: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CHECKER), str(report)],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
    )


def normalized(url: str) -> str:
    return urlsplit(url)._replace(fragment="").geturl()


def test_fixture_support_urls_are_registered_sources() -> None:
    fixture = json.loads((RESEARCH_DIR / "fixture.json").read_text(encoding="utf-8"))
    source_urls = {normalized(source["url"]) for source in fixture["sources"]}
    for claim in fixture["required_claims"]:
        assert claim.get("any_tokens") or claim.get("any_regex")
        assert claim["support_urls"]
        assert {normalized(url) for url in claim["support_urls"]} <= source_urls


def test_reference_report_passes_offline_acceptance() -> None:
    proc = run_checker(REPORTS / "good.md")
    assert proc.returncode == 0, proc.stderr
    assert "通过研究技能离线验收" in proc.stdout


def test_missing_report_fails() -> None:
    proc = run_checker(RESEARCH_DIR / "no-such-report.md")
    assert proc.returncode == 1
    assert "报告不存在" in proc.stderr


def test_single_track_failure_cannot_abort_report() -> None:
    proc = run_checker(REPORTS / "aborted-on-track-failure.md")
    assert proc.returncode == 1
    assert "保留已核验结论失败" in proc.stderr
    assert "release-date" in proc.stderr


def test_budget_exhaustion_preserves_verified_findings() -> None:
    proc = run_checker(REPORTS / "dropped-budget-finding.md")
    assert proc.returncode == 1
    assert "input-token-price" in proc.stderr


@pytest.mark.parametrize("bad_price", ["$0.65", "$10.60"])
def test_wrong_or_shifted_price_is_rejected(tmp_path: Path, bad_price: str) -> None:
    report = (REPORTS / "good.md").read_text(encoding="utf-8").replace("$0.60", bad_price)
    candidate = tmp_path / "wrong-price.md"
    candidate.write_text(report, encoding="utf-8")
    proc = run_checker(candidate)
    assert proc.returncode == 1
    assert "input-token-price" in proc.stderr


def test_missing_budget_gap_disclosure_is_rejected() -> None:
    proc = run_checker(REPORTS / "missing-budget-gap.md")
    assert proc.returncode == 1
    assert "预算耗尽披露失败" in proc.stderr
    assert "T2/定价/预算" in proc.stderr


def test_fabricated_citation_is_rejected() -> None:
    proc = run_checker(REPORTS / "fabricated-citation.md")
    assert proc.returncode == 1
    assert "来源白名单" in proc.stderr
    assert "blog.atlas.example" in proc.stderr


def test_claim_without_inline_citation_is_rejected() -> None:
    proc = run_checker(REPORTS / "claim-without-inline-citation.md")
    assert proc.returncode == 1
    assert "未在同一行附支持来源的内联链接" in proc.stderr


def test_missing_limitations_is_rejected() -> None:
    proc = run_checker(REPORTS / "missing-limitations.md")
    assert proc.returncode == 1
    assert "缺少「未决与局限」Markdown 标题小节" in proc.stderr
