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


def run_checker(report: Path, fixture=None) -> subprocess.CompletedProcess[str]:
    argv = [sys.executable, str(CHECKER), str(report)]
    if fixture is not None:
        argv += ["--fixture", str(fixture)]
    return subprocess.run(
        argv,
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


def test_bold_bare_url_and_fullwidth_bracketed_url_are_accepted(tmp_path: Path) -> None:
    report = (REPORTS / "good.md").read_text(encoding="utf-8")
    assert "[Atlas Engine 2.0 Pricing](https://docs.atlas.example/engine-2/pricing)" in report
    assert "[Atlas Engine 2.0 Limits](https://docs.atlas.example/engine-2/limits)" in report
    candidates = {
        "bold": report.replace(
            "[Atlas Engine 2.0 Pricing](https://docs.atlas.example/engine-2/pricing)",
            "**https://docs.atlas.example/engine-2/pricing**",
        ),
        "bold-bracketed": report.replace(
            "[Atlas Engine 2.0 Pricing](https://docs.atlas.example/engine-2/pricing)",
            "**【https://docs.atlas.example/engine-2/pricing】**",
        ),
        "intraword-star": report.replace(
            "[Atlas Engine 2.0 Pricing](https://docs.atlas.example/engine-2/pricing)",
            "foo*https://docs.atlas.example/engine-2/pricing*",
        ),
        "fullwidth": report.replace(
            "[Atlas Engine 2.0 Limits](https://docs.atlas.example/engine-2/limits)",
            "【https://docs.atlas.example/engine-2/limits】",
        ),
    }
    for name, content in candidates.items():
        candidate = tmp_path / f"{name}.md"
        candidate.write_text(content, encoding="utf-8")
        proc = run_checker(candidate)
        assert proc.returncode == 0, (name, proc.stderr)
        assert "通过研究技能离线验收" in proc.stdout


def test_bold_fabricated_url_is_still_rejected(tmp_path: Path) -> None:
    report = (REPORTS / "fabricated-citation.md").read_text(encoding="utf-8")
    assert "https://blog.atlas.example/engine-2-benchmark" in report
    candidate = tmp_path / "bold-fabricated.md"
    candidate.write_text(
        report.replace(
            "https://blog.atlas.example/engine-2-benchmark",
            "**https://blog.atlas.example/engine-2-benchmark**",
        ),
        encoding="utf-8",
    )
    proc = run_checker(candidate)
    assert proc.returncode == 1
    assert "来源白名单" in proc.stderr


def test_intraword_underscores_do_not_trim_a_fabricated_url(tmp_path: Path) -> None:
    report = (REPORTS / "good.md").read_text(encoding="utf-8")
    allowed = "https://docs.atlas.example/engine-2/pricing"
    assert allowed in report
    candidate = tmp_path / "prefixed-url.md"
    candidate.write_text(
        report.replace(allowed, "prefix__" + allowed + "__"), encoding="utf-8"
    )
    proc = run_checker(candidate)
    assert proc.returncode == 1
    assert "来源白名单" in proc.stderr


@pytest.mark.parametrize("suffix", ["_", "~"])
def test_unreserved_trailing_url_char_is_not_stripped_as_emphasis(
    tmp_path: Path, suffix: str
) -> None:
    report = (REPORTS / "good.md").read_text(encoding="utf-8")
    allowed = "https://docs.atlas.example/engine-2/pricing"
    assert allowed in report
    candidate = tmp_path / f"trailing-{suffix}.md"
    candidate.write_text(report.replace(allowed, allowed + suffix), encoding="utf-8")
    proc = run_checker(candidate)
    assert proc.returncode == 1
    assert "来源白名单" in proc.stderr


@pytest.mark.parametrize("suffix", ["_", "~"])
def test_legal_url_ending_in_unreserved_char_is_accepted(
    tmp_path: Path, suffix: str
) -> None:
    fixture_path = RESEARCH_DIR / "fixture.json"
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    old = "https://docs.atlas.example/engine-2/pricing"
    new = old + suffix
    for source in fixture["sources"]:
        if source["url"] == old:
            source["url"] = new
    for claim in fixture["required_claims"]:
        claim["support_urls"] = [new if url == old else url for url in claim["support_urls"]]
    custom_fixture = tmp_path / f"fixture-{suffix}.json"
    custom_fixture.write_text(json.dumps(fixture), encoding="utf-8")

    report = (REPORTS / "good.md").read_text(encoding="utf-8")
    assert old in report
    candidate = tmp_path / f"allowed-{suffix}.md"
    candidate.write_text(report.replace(old, new), encoding="utf-8")
    proc = run_checker(candidate, custom_fixture)
    assert proc.returncode == 0, proc.stderr
    assert "通过研究技能离线验收" in proc.stdout


def test_longer_fence_is_not_closed_by_a_shorter_fence(tmp_path: Path) -> None:
    report = (REPORTS / "good.md").read_text(encoding="utf-8")
    fenced = "````text\n```\n````\n"
    candidate = tmp_path / "long-fence.md"
    candidate.write_text(
        report.replace("## 未决与局限", fenced + "\n## 未决与局限"),
        encoding="utf-8",
    )
    proc = run_checker(candidate)
    assert proc.returncode == 0, proc.stderr


def test_non_utf8_report_uses_standard_failure_block(tmp_path: Path) -> None:
    candidate = tmp_path / "non-utf8.md"
    candidate.write_bytes(b"\xff\xfe")
    proc = run_checker(candidate)
    assert proc.returncode == 1
    assert "FAIL: 研究技能离线验收未通过" in proc.stderr
    assert "UTF-8" in proc.stderr
    assert "Traceback" not in proc.stderr
