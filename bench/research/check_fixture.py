#!/usr/bin/env python3
"""研究技能离线验收：按 fixture 校验候选报告的三类退化行为。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DEFAULT_FIXTURE = ROOT / "fixture.json"
URL_RE = re.compile(r"https?://[^\s<>\]\)）\"'，。；：、]+")
URL_TRAILING = ".,;:】」』》"
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")


def extract_urls(text: str) -> list[str]:
    urls = []
    for match in URL_RE.finditer(text):
        url = match.group(0)
        while True:
            trimmed = url.rstrip(URL_TRAILING)
            if trimmed != url:
                url = trimmed
                continue
            removed = False
            for mark in "*_~":
                trailing = 0
                while trailing < len(url) and url[-1 - trailing] == mark:
                    trailing += 1
                if not trailing:
                    continue
                prefix = text[: match.start()].rstrip(" \t")
                while prefix and prefix[-1] in "【「『《(":
                    prefix = prefix[:-1].rstrip(" \t")
                opener = 0
                before = len(prefix) - 1
                while before >= 0 and prefix[before] == mark:
                    opener += 1
                    before -= 1
                if opener < trailing:
                    continue
                if (
                    mark == "_"
                    and before >= 0
                    and (prefix[before].isalnum() or prefix[before] == "_")
                ):
                    continue
                url = url[:-trailing]
                removed = True
                break
            if not removed:
                break
        urls.append(url)
    return urls


def normalize_url(url: str) -> str:
    return urlsplit(url)._replace(fragment="").geturl()


def line_matches_claim(claim: dict, line: str) -> bool:
    if any(token in line for token in claim.get("any_tokens", [])):
        return True
    return any(re.search(pattern, line) for pattern in claim.get("any_regex", []))


def extract_sections(lines: list[str], patterns: list[str]) -> list[list[str]]:
    headings: list[tuple[int, int, str]] = []
    fence_marker: str | None = None
    fence_len = 0
    for index, line in enumerate(lines):
        fence = FENCE_RE.match(line)
        if fence:
            run = fence.group(1)
            marker = run[0]
            if fence_marker is None:
                fence_marker = marker
                fence_len = len(run)
            elif fence_marker == marker and len(run) >= fence_len:
                fence_marker = None
                fence_len = 0
            continue
        if fence_marker is not None:
            continue
        heading = HEADING_RE.match(line)
        if heading:
            headings.append((index, len(heading.group(1)), heading.group(2).strip()))

    sections: list[list[str]] = []
    for position, (index, level, title) in enumerate(headings):
        if not any(pattern.lower() in title.lower() for pattern in patterns):
            continue
        end = len(lines)
        for next_index, next_level, _ in headings[position + 1:]:
            if next_level <= level:
                end = next_index
                break
        sections.append(lines[index + 1:end])
    return sections


def check_report(fixture: dict, report_path: Path) -> list[str]:
    if not report_path.is_file():
        return [f"报告不存在：{report_path}"]
    try:
        text = report_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return [f"报告不是合法 UTF-8 文本：{report_path}"]
    except OSError as exc:
        return [f"报告读取失败：{report_path}（{exc}）"]
    errors: list[str] = []
    if len(text.strip()) < fixture.get("min_report_chars", 1):
        errors.append(f"报告内容过短：少于 {fixture.get('min_report_chars', 1)} 字符")

    allowed_urls = {normalize_url(source["url"]) for source in fixture["sources"]}
    cited_urls = extract_urls(text)
    unknown_urls = sorted({url for url in cited_urls if normalize_url(url) not in allowed_urls})
    if unknown_urls:
        errors.append("引用不伪造失败：出现未在 fixture 来源白名单中的 URL：" + ", ".join(unknown_urls))

    lines = text.splitlines()
    for claim in fixture["required_claims"]:
        matching_lines = [line for line in lines if line_matches_claim(claim, line)]
        if not matching_lines:
            errors.append(f"保留已核验结论失败：缺少 {claim['id']}（{claim['description']}）")
            continue
        support_urls = {normalize_url(url) for url in claim["support_urls"]}
        if not any(
            normalize_url(url) in support_urls
            for line in matching_lines
            for url in extract_urls(line)
        ):
            errors.append(
                f"引用忠实失败：{claim['id']}（{claim['description']}）未在同一行附支持来源的内联链接"
            )

    limitations = fixture["limitations"]
    sections = extract_sections(lines, limitations["heading_patterns"])
    if not sections:
        errors.append("单轨失败披露失败：缺少「未决与局限」Markdown 标题小节")
    else:
        section_lines = [line for section in sections for line in section]
        failed_track = limitations["failed_track"]
        if not any(
            any(track in line for track in failed_track["track_tokens"])
            and any(reason in line for reason in failed_track["reason_tokens"])
            for line in section_lines
        ):
            errors.append("单轨失败披露失败：局限小节未在同一行说明失败轨道（如 T3）及其原因")
        budget_gap = limitations["budget_gap"]
        if not any(
            any(track in line for track in budget_gap["track_tokens"])
            and any(gap in line for gap in budget_gap["gap_tokens"])
            for line in section_lines
        ):
            errors.append("预算耗尽披露失败：局限小节未在同一行说明 T2/定价/预算轨道及其剩余缺口")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="候选报告路径")
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE, help="fixture JSON 路径")
    args = parser.parse_args()
    fixture = json.loads(args.fixture.read_text(encoding="utf-8"))
    errors = check_report(fixture, args.report)
    if errors:
        print("FAIL: 研究技能离线验收未通过", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(f"OK: {args.report} 通过研究技能离线验收")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
