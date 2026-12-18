#!/usr/bin/env bash
# 模型配置用例：scripts/models.py 是 check.sh 与 environment.md 共用的唯一 schema/
# validator 与来源选择实现。正例必须通过；重复键、非法 JSON、未知键、缺角色、
# 非法 model/effort、未知键（含已移除的 upgrades）、无效文件静默回退、空覆盖
# 都必须被拒绝。来源优先级固定为「对话指定文件 > 用户配置 > 内置默认」，文件之间
# 不合并；工作目录下的 .easydev/models.json 任何情况下都不被读取（仓库无配置入口）。
# windows 键与 --project-root/--untrusted 参数已移除，出现即被拒绝。
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
# 显式模板：macOS 裸 `mktemp -d` 不使用 TMPDIR，受限沙箱里会被拒绝。
TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/models-config.XXXXXX")"
trap 'rm -rf "$TMP_DIR"' EXIT
mkdir -p "$TMP_DIR/home/.config/easydev"

# HOME 指向临时目录，避免读取真实用户配置。
HOME="$TMP_DIR/home" MODELS="$ROOT_DIR/scripts/models.py" WORK="$TMP_DIR" python3 - <<'PY'
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("models", os.environ["MODELS"])
models = importlib.util.module_from_spec(spec)
spec.loader.exec_module(models)

WORK = Path(os.environ["WORK"])
HOME = Path(os.environ["HOME"])
USER_CONFIG = HOME / ".config" / "easydev" / "models.json"

BASE = {
    "developer": {"model": "openai/gpt-6", "reasoning_effort": "high"},
    "reviewer": {"model": "anthropic/claude-5", "reasoning_effort": "medium"},
}
# 用户配置刻意带一个对话指定文件没有的可选角色：若实现做了跨文件合并（补齐缺失键或
# 低优先级覆盖），designer 会出现在结果里，下面的「文件不合并」断言才抓得住。
OTHER = {
    "developer": {"model": "google/gemini-4", "reasoning_effort": "low"},
    "reviewer": {"model": "xai/grok-5", "reasoning_effort": "high"},
    "designer": {"model": "xai/grok-5", "reasoning_effort": "high"},
}

failures = []


def check(label, fn):
    try:
        fn()
    except AssertionError as error:
        failures.append(label)
        print("FAIL: %s: %s" % (label, error))
    else:
        print("  OK: %s" % label)


def with_role(role, **fields):
    config = json.loads(json.dumps(BASE))
    config[role].update(fields)
    return config


def write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def accept_config(payload):
    models.validate_config(payload)


def reject_config(payload, needle):
    try:
        models.validate_config(payload)
    except models.ConfigError as error:
        assert needle in str(error), "错误信息缺「%s」：%s" % (needle, error)
        return
    raise AssertionError("应被拒绝却通过")


def reject_text(text, needle):
    try:
        models.parse_json_text(text)
    except models.ConfigError as error:
        assert needle in str(error), "错误信息缺「%s」：%s" % (needle, error)
        return
    raise AssertionError("应被拒绝却通过")


def reject_overrides(value, needle):
    try:
        models.validate_overrides(value)
    except models.ConfigError as error:
        assert needle in str(error), "错误信息缺「%s」：%s" % (needle, error)
        return
    raise AssertionError("应被拒绝却通过")


def expect_selection(expected_source, expected_config, **kwargs):
    selection = models.select(**kwargs)
    assert selection.ok, "应成功，实际失败：%s" % selection.error
    assert selection.source == expected_source, "来源为 %s" % selection.source
    assert selection.config == expected_config, "选中内容不符：%s" % selection.config


def expect_error(needle, **kwargs):
    selection = models.select(**kwargs)
    assert not selection.ok, "应暂停并报错，实际成功（来源 %s）" % selection.source
    assert selection.config is None, "失败时不得带回配置"
    assert needle in (selection.error or ""), "错误信息缺「%s」：%s" % (needle, selection.error)


print("=== schema/validator ===")
check("内置默认配置合法", lambda: accept_config(models.builtin_config()))
check("含 upgrades 键的配置被拒绝（模型级升级已移除）",
      lambda: reject_config({**BASE, "upgrades": []}, "未知键"))
check("重复键被拒绝", lambda: reject_text('{"developer": {}, "developer": {}}', "重复键"))
check("非法 JSON 被拒绝", lambda: reject_text('{"developer": }', "JSON 无效"))
check("未知顶层键被拒绝", lambda: reject_config({**BASE, "extra": 1}, "未知键"))
check("缺必需角色被拒绝", lambda: reject_config({"developer": BASE["developer"]}, "缺少必需角色"))
check("model 缺供应商被拒绝", lambda: reject_config(with_role("developer", model="gpt-6"), "完整 ID"))
check("model 含首尾空白被拒绝",
      lambda: reject_config(with_role("developer", model=" openai/gpt-6 "), "首尾空白"))
check("reasoning_effort 越界被拒绝",
      lambda: reject_config(with_role("reviewer", reasoning_effort="turbo"), "不在允许集合内"))
check("非推理模型的 off 档合法",
      lambda: accept_config(with_role("developer", reasoning_effort="off")))
check("无宿主依据的 ultra 档被拒绝",
      lambda: reject_config(with_role("reviewer", reasoning_effort="ultra"), "不在允许集合内"))
check("designer 缺字段被拒绝",
      lambda: reject_config({**BASE, "designer": {"model": "inherit"}}, "缺少必需字段"))
check("reviewer 可用 easyagy/<模型族> 只读模型",
      lambda: accept_config(with_role("reviewer", model="easyagy/gemini-4-neon", reasoning_effort="high")))
check("designer 可用 easyagy/<模型族> 只读模型",
      lambda: accept_config({**BASE, "designer": {"model": "easyagy/gemini-4-neon", "reasoning_effort": "high"}}))
check("easyagy/ 的 model 不能带档位后缀",
      lambda: reject_config(with_role("reviewer", model="easyagy/gemini-4-neon-high"), "模型族"))
check("easyagy/ 的 role_overrides model 也不能带档位后缀",
      lambda: reject_overrides({"reviewer": {"model": "easyagy/claude-opus-5-5-xhigh"}}, "模型族"))
check("非 easyagy 模型名以 -high 结尾不误伤",
      lambda: accept_config(with_role("developer", model="openai/gpt-6-high")))
check("easyagy/ 的 slug 不能以 - 开头",
      lambda: reject_config(with_role("reviewer", model="easyagy/-gemini"), "slug"))
check("easyagy/ 的 slug 不能带前导空白",
      lambda: reject_config(with_role("reviewer", model="easyagy/ -gemini"), "空白"))
check("easyagy/ 的 slug 不能含 NUL",
      lambda: reject_config(with_role("reviewer", model="easyagy/gemini\x00x"), "NUL"))
check("developer 不能用 easyagy/ 模型（只读驱动只接 reviewer/designer）",
      lambda: reject_config(with_role("developer", model="easyagy/gemini-4-neon"), "easyagy"))
check("role_overrides 的 developer 也不能用 easyagy/ 模型",
      lambda: reject_overrides({"developer": {"model": "easyagy/gemini-4-neon"}}, "easyagy"))
check("role_overrides 的 reviewer 可用 easyagy/ 模型",
      lambda: models.validate_overrides({"reviewer": {"model": "easyagy/gemini-4-neon"}}))
check("role_overrides 空对象被拒绝", lambda: reject_overrides({}, "覆盖不能是空对象"))
check("role_overrides 非对象被拒绝", lambda: reject_overrides(None, "必须是对象"))

print("=== 来源选择 ===")
check("无配置文件时用内置默认",
      lambda: expect_selection("内置默认", models.builtin_config()))
write(USER_CONFIG, OTHER)
check("有用户配置时取用户配置",
      lambda: expect_selection("用户配置", OTHER))

# 对话指定文件（BASE，不含 designer）与用户配置（OTHER，含 designer）内容不同：
# 若实现做了跨文件合并，结果里会多出 designer。
write(WORK / "explicit.json", BASE)
check("对话指定文件优先于用户配置，且两个文件不合并",
      lambda: expect_selection("对话指定文件", BASE,
                               context={"models_file": str(WORK / "explicit.json")}))
check("对话指定相对路径按 repo_root 解析",
      lambda: expect_selection("对话指定文件", BASE,
                               context={"models_file": "explicit.json", "repo_root": str(WORK)}))
# 只给 repo_root、不给 models_file：仓库根下的 .easydev/models.json 不得被隐式读取。
write(WORK / ".easydev" / "models.json", BASE)
check("只传 repo_root 时仍取用户配置，不读仓库目录下的 .easydev/models.json",
      lambda: expect_selection("用户配置", OTHER, context={"repo_root": str(WORK)}))
check("对话指定文件不存在时不回退",
      lambda: expect_error("不存在", context={"models_file": str(WORK / "missing.json")}))

write(USER_CONFIG, '{"developer": }')
check("用户配置无效时暂停分派而不是回退内置默认",
      lambda: expect_error("用户配置"))
USER_CONFIG.unlink()
write(USER_CONFIG, with_role("developer", model="easyagy/gemini-4-neon"))
check("用户配置里 developer 用 easyagy/ 时在配置校验期暂停分派",
      lambda: expect_error("easyagy"))
USER_CONFIG.unlink()
check("只传 repo_root 且无用户配置时取内置默认",
      lambda: expect_selection("内置默认", models.builtin_config(), context={"repo_root": str(WORK)}))

overridden = json.loads(json.dumps(models.builtin_config()))
overridden["reviewer"]["model"] = "openai/gpt-6"
check("role_overrides 只覆盖给定字段",
      lambda: expect_selection("内置默认", overridden,
                               context={"role_overrides": {"reviewer": {"model": "openai/gpt-6"}}}))
check("role_overrides 为空对象时暂停分派",
      lambda: expect_error("空对象", context={"role_overrides": {}}))

print("=== 软链拒绝 ===")
write(WORK / "real-user.json", OTHER)
USER_CONFIG.symlink_to(WORK / "real-user.json")
check("用户配置是软链时拒绝当作配置文件",
      lambda: expect_error("不能确认配置来源"))
USER_CONFIG.unlink()
# 对话指定文件是软链：同样拒绝，不静默落到作为目标的合法配置。
LINK = WORK / "explicit-link.json"
LINK.symlink_to(WORK / "real-user.json")
check("对话指定文件是软链时拒绝且不回退到目标文件",
      lambda: expect_error("不能确认配置来源", context={"models_file": str(LINK)}))
LINK.unlink()

print("=== 读取契约边界（审计确认缺陷的回归） ===")
ALT_HOME = WORK / "alt-home"
write(ALT_HOME / ".config" / "easydev" / "models.json", OTHER)
check("注入 env 的 HOME 决定用户配置来源，不读宿主家目录",
      lambda: expect_selection("用户配置", OTHER, env={"HOME": str(ALT_HOME)}))
# 宿主家目录里放一份配置：隔离 env 缺 HOME 时必须走内置默认，不能回退去读它。
write(USER_CONFIG, OTHER)
check("注入不含 HOME 的隔离 env 时回退内置默认，不读宿主用户配置",
      lambda: expect_selection("内置默认", models.builtin_config(), env={}))
USER_CONFIG.unlink()

LARGE = WORK / "large.json"
LARGE.write_text(json.dumps(BASE) + " " * models.MAX_CONFIG_BYTES, encoding="utf-8")
real_fstat = models.os.fstat


def lying_fstat(fd):
    """模拟 st_size 失真的卷：大小不可信，只有实际读取长度能定案。"""
    info = real_fstat(fd)
    return type("LyingInfo", (), {"st_mode": info.st_mode, "st_size": 0})()


models.os.fstat = lying_fstat
try:
    check("st_size 失真时按实际读取长度拒绝超限配置",
          lambda: expect_error("超过大小上限", context={"models_file": str(LARGE)}))
finally:
    models.os.fstat = real_fstat

# 上限边界：恰好 512 KiB 可读，多一个字节即拒绝（契约是「不得超过」）。
BASE_TEXT = json.dumps(BASE)
PAD = models.MAX_CONFIG_BYTES - len(BASE_TEXT)
EXACT = WORK / "exact-max.json"
EXACT.write_text(BASE_TEXT + " " * PAD, encoding="utf-8")
check("恰好 512 KiB 的配置可读取",
      lambda: expect_selection("对话指定文件", BASE, context={"models_file": str(EXACT)}))
OVER = WORK / "over-max.json"
OVER.write_text(BASE_TEXT + " " * (PAD + 1), encoding="utf-8")
check("超过 512 KiB 一个字节即拒绝",
      lambda: expect_error("超过大小上限", context={"models_file": str(OVER)}))

print("=== 已移除的 windows 键 ===")
check("windows 键已移除，出现即按未知键拒绝",
      lambda: reject_config({**BASE, "windows": {"08:00-20:00": BASE}}, "未知键"))

print("=== CLI resolve ===")
# 工作目录里放一份合法的 .easydev/models.json：它不得被读取（仓库无配置入口）。
CLI_CWD = WORK / "cli-cwd"
write(CLI_CWD / ".easydev" / "models.json", BASE)


def expect_cli(expected_ok, expected_config, *args, cwd=None, expected_source=None):
    proc = subprocess.run([sys.executable, os.environ["MODELS"], *args], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30, cwd=None if cwd is None else str(cwd))
    assert proc.returncode == (0 if expected_ok else 1), "退出码 %d：%s" % (proc.returncode, proc.stderr)
    payload = json.loads(proc.stdout)
    assert payload["ok"] is expected_ok, "ok=%r：%r" % (payload["ok"], payload["error"])
    assert payload["config"] == expected_config, "config=%r" % payload["config"]
    assert (payload["error"] is None) is expected_ok, "error=%r" % payload["error"]
    if expected_source is not None:
        assert payload["source"] == expected_source, "source=%r" % payload["source"]


write(USER_CONFIG, OTHER)
check("CLI resolve 无参数时输出用户配置并忽略工作目录下的 .easydev/models.json",
      lambda: expect_cli(True, OTHER, "resolve", cwd=CLI_CWD, expected_source="用户配置"))
USER_CONFIG.unlink()
check("CLI resolve 无用户配置时输出内置默认",
      lambda: expect_cli(True, models.builtin_config(), "resolve", cwd=CLI_CWD, expected_source="内置默认"))
USER_CONFIG.write_text('{"developer": }', encoding="utf-8")
check("CLI resolve 用户配置无效时报错退出",
      lambda: expect_cli(False, None, "resolve", expected_source="用户配置"))
USER_CONFIG.unlink()


def expect_cli_rejects(*args):
    proc = subprocess.run([sys.executable, os.environ["MODELS"], *args], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
    assert proc.returncode == 2, "退出码 %d：%s" % (proc.returncode, proc.stderr)
    assert "unrecognized arguments" in proc.stderr, proc.stderr


check("CLI 拒绝已移除的 --project-root",
      lambda: expect_cli_rejects("resolve", "--project-root", str(CLI_CWD)))
check("CLI 拒绝已移除的 --untrusted",
      lambda: expect_cli_rejects("resolve", "--untrusted"))

if failures:
    print("FAIL: %d 项未通过：%s" % (len(failures), failures), file=sys.stderr)
    sys.exit(1)
PY

echo "=== 模型配置用例全部通过 ==="
