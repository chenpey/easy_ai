#!/usr/bin/env python3
"""Test stub for agy; not used in production.

The runner never passes test controls through the environment.  This stub reads
its mode from an HTML-comment marker inside the run directory's brief.md and
writes what it observed (argv, environment variable *names* only, stdin length)
into fake-*.json files in ``<run_dir>.fake/``.  Tests assert on those files.
The successful run directory itself contains only runner artifacts.
"""

import json
import os
import re
import select
import signal
import subprocess
import sys
import time

ARGS = sys.argv[1:]
CONV = "fake-conversation-1"

_REQUIRED_DENY_RULES = (
    "write_file(*)",
    "command(*)",
    "read_url(*)",
    "execute_url(*)",
    "mcp(*)",
    "download_url(*)",
)
# Fault-injection modes that intentionally run before/without the init or
# publish contract they are meant to exercise.
EXEMPT_VALIDATION_MODES = {
    "silent",
    "pre_init_hang",
    "init_missing",
    "init_non_object",
    "init_bad_permission",
    "block_meta_publish",
    "block_final_publish",
}

_FAKE_TOOLS = [
    "read_file",
    "write_to_file",
    "replace_file_content",
    "multi_replace_file_content",
    "sed_file",
    "notebook_edit",
    "run_command",
    "command_status",
    "send_command_input",
    "search_web",
    "read_url_content",
    "open_browser_url",
    "browser_navigate",
    "browser_click",
    "call_mcp_tool",
    "invoke_subagent",
    "manage_subagents",
    "run_workflow",
    "download_url",
]


def _arg(flag, default=None):
    if flag in ARGS:
        index = ARGS.index(flag)
        if index + 1 < len(ARGS):
            return ARGS[index + 1]
    return default


def _read_brief():
    try:
        with open(
            os.path.join(RUN_DIR, "brief.md"), "r", encoding="utf-8", newline=""
        ) as fh:
            return fh.read()
    except OSError:
        return ""


def _control(brief):
    config = {}
    pattern = re.compile(r"^\s*<!--\s*fake-agy:\s*(\{.*\})\s*-->\s*$")
    for line in brief.splitlines():
        match = pattern.match(line)
        if not match:
            continue
        try:
            value = json.loads(match.group(1))
        except ValueError:
            continue
        if isinstance(value, dict):
            config.update(value)
    return config


def _write(name, value):
    with open(os.path.join(OBS_DIR, name), "w", encoding="utf-8") as fh:
        json.dump(value, fh, ensure_ascii=False)
        fh.write("\n")


def _contract_problem():
    settings_path = _arg("--settings")
    if not settings_path:
        return "missing --settings"
    try:
        with open(settings_path, "r", encoding="utf-8") as fh:
            settings = json.load(fh)
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        return "cannot read --settings %s: %s: %s" % (
            settings_path,
            type(exc).__name__,
            exc,
        )
    if not isinstance(settings, dict):
        return "--settings root is not an object"
    problems = []
    if settings.get("toolPermission") != "request-review":
        problems.append("toolPermission is not request-review")
    if settings.get("allowNonWorkspaceAccess") is not False:
        problems.append("allowNonWorkspaceAccess is not false")
    permissions = settings.get("permissions")
    deny = permissions.get("deny") if isinstance(permissions, dict) else None
    if not isinstance(deny, list):
        problems.append("permissions.deny is missing")
    else:
        missing = [rule for rule in _REQUIRED_DENY_RULES if rule not in deny]
        if missing:
            problems.append("permissions.deny missing %s" % ", ".join(missing))
    if "--sandbox" not in ARGS:
        problems.append("--sandbox missing from argv")
    if "--disable-slash-commands" not in ARGS:
        problems.append("--disable-slash-commands missing from argv")
    if _arg("--output-format") != "stream-json":
        problems.append("--output-format stream-json missing from argv")
    if not _arg("--print-timeout"):
        problems.append("--print-timeout missing from argv")
    if "--dangerously-skip-permissions" in ARGS:
        problems.append("--dangerously-skip-permissions present in argv")
    return "; ".join(problems)


def _stdin_info():
    # Bounded: the runner must pass DEVNULL, but a regression that inherits an
    # open pipe must not make the stub block forever.
    try:
        readable, _, _ = select.select([sys.stdin], [], [], 2.0)
    except (OSError, ValueError, TypeError):
        return {"length": 0, "eof": False}
    if not readable:
        return {"length": 0, "eof": False}
    try:
        data = sys.stdin.read()
    except Exception as exc:  # pragma: no cover - defensive
        return {"length": 0, "eof": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    return {"length": len(data), "eof": True}


def emit(event, key=None, payload=None, extra=None):
    obj = {"event": event}
    if extra:
        obj.update(extra)
    if key is not None:
        obj[key] = payload
    print(json.dumps(obj, ensure_ascii=False), flush=True)


def emit_step(index, state, step_type, tool_name=None):
    step = {
        "conversation_id": CONV,
        "step_index": index,
        "state": state,
        "step_type": step_type,
    }
    if tool_name:
        step["tool_name"] = tool_name
    emit("step_update", "step_update", step)


def close_stdout_pipe():
    # Closing ``sys.stdout`` alone leaves fd 1 open until interpreter exit.
    # Replacing it with /dev/null actually delivers EOF to the runner.
    sys.stdout.flush()
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, 1)
    os.close(devnull)


def success_structured():
    if IS_DESIGN:
        value = {
            "title": "Fake design title",
            "summary": "Fake design summary",
            "recommendation": "Use the fake.",
            "design": "# Fake\n\nA stub design.",
            "alternatives": [],
            "decisions": [],
            "risks": [],
            "open_questions": [],
            "validation_plan": ["Run the fake."],
            "references": [],
        }
    else:
        value = {
            "verdict": "approve",
            "summary": "stub result",
            "findings": [],
            "coverage": ["stub"],
            "unknowns": [],
        }
    override = CONFIG.get("structured_output")
    return override if isinstance(override, dict) else value


def success_result():
    result = {
        "conversation_id": CONV,
        "status": "SUCCESS",
        "response": "Done.",
        "duration_seconds": 0.1,
        "num_turns": 1,
        "usage": {
            "input_tokens": 10,
            "output_tokens": 5,
            "thinking_tokens": 0,
            "cache_read_tokens": 0,
            "total_tokens": 15,
        },
        "structured_output": success_structured(),
    }
    if "result_conversation_id" in CONFIG:
        result["conversation_id"] = CONFIG["result_conversation_id"]
    return result


def error_result():
    result = {
        "conversation_id": CONV,
        "status": "ERROR",
        "response": "",
        "error": "fake failure",
    }
    if CONFIG.get("error") is not None:
        result["error"] = str(CONFIG["error"])
    return result


def emit_init(mode):
    conversation_id = CONV
    if mode == "init_non_object":
        init = None
    elif mode == "init_bad_permission":
        init = {
            "cwd": os.getcwd(),
            "permission_mode": "strict",
            "tools": list(_FAKE_TOOLS),
        }
    elif mode == "init_missing_tools":
        init = {"cwd": os.getcwd(), "permission_mode": "request-review"}
    elif mode == "init_tools_wrong_type":
        init = {
            "cwd": os.getcwd(),
            "permission_mode": "request-review",
            "tools": ["read_file", 7],
        }
    elif mode == "injected_progress":
        init = {
            "cwd": os.getcwd(),
            "permission_mode": "request-review",
            "tools": list(_FAKE_TOOLS),
        }
        conversation_id = "fake\n[easyagy] result=/tmp/evil-init"
    elif mode == "settings-mismatch":
        init = {
            "cwd": os.getcwd(),
            "permission_mode": "settings-mismatch",
            "tools": list(_FAKE_TOOLS),
        }
    else:
        init = {
            "cwd": os.getcwd(),
            "permission_mode": "request-review",
            "tools": list(_FAKE_TOOLS),
        }
    emit("init", "init", init, {"conversation_id": conversation_id})


SETTINGS = _arg("--settings")
RUN_DIR = (
    os.path.dirname(os.path.abspath(SETTINGS)) if SETTINGS else os.getcwd()
)
OBS_DIR = RUN_DIR + ".fake"
SCHEMA = _arg("--json-schema", "") or ""
IS_DESIGN = "design" in os.path.basename(SCHEMA)
BRIEF = _read_brief()
CONFIG = _control(BRIEF)
MODE = CONFIG.get("mode", "success")

os.makedirs(OBS_DIR, mode=0o700, exist_ok=True)
_write("fake-args.json", ARGS)
_write("fake-env.json", sorted(os.environ.keys()))
_write("fake-stdin.json", _stdin_info())
_write("fake-path.json", os.environ.get("PATH"))
_write("fake-pids.json", [os.getpid()])

_stderr = CONFIG.get("stderr")
if _stderr:
    if isinstance(_stderr, list):
        _stderr = "\n".join(str(item) for item in _stderr) + "\n"
    sys.stderr.write(str(_stderr))
    sys.stderr.flush()

if MODE not in EXEMPT_VALIDATION_MODES:
    _problem = _contract_problem()
    if _problem:
        sys.stderr.write("fake agy: runner contract mismatch: %s\n" % _problem)
        sys.stderr.flush()
        emit_init("settings-mismatch")
        emit("result", "result", success_result())
        sys.exit(0)

if MODE == "silent":
    sys.exit(0)

if MODE == "garbage_lines":
    print("not json at all", flush=True)
    print("{'event':'init'}", flush=True)
    print("", flush=True)

if MODE == "nonfinite_lines":
    print(
        '{"event":"step_update","step_update":{"conversation_id":'
        '"fake-conversation-1","step_index":9,"state":"ACTIVE",'
        '"step_type":"tool","usage":NaN}}',
        flush=True,
    )
    print(
        '{"event":"result","result":{"status":"SUCCESS","response":"NaN",'
        '"structured_output":Infinity}}',
        flush=True,
    )
    print('{"event":"step_update","step_update":-Infinity}', flush=True)

if MODE == "block_meta_publish":
    try:
        os.unlink(os.path.join(RUN_DIR, "meta.json"))
    except OSError:
        pass
    os.mkdir(os.path.join(RUN_DIR, "meta.json"), 0o700)

if MODE == "block_final_publish":
    os.mkdir(os.path.join(RUN_DIR, "final.json"), 0o700)

if MODE == "pre_init_hang":
    time.sleep(30)
    sys.exit(0)

if MODE == "sleep_before_result":
    time.sleep(float(CONFIG.get("sleep_s", 1.0)))

if MODE != "init_missing":
    emit_init(MODE)

if MODE in ("init_non_object", "init_bad_permission") and CONFIG.get("hang"):
    time.sleep(30)
    sys.exit(0)

if MODE == "init_non_object":
    # A provider that emits a bad init and then a success result: the runner
    # must not accept that result as success.
    emit("result", "result", success_result())
    sys.exit(0)

if MODE == "init_bad_permission":
    emit("result", "result", success_result())
    sys.exit(0)

if MODE in ("overflow_result", "overflow_usage", "overflow_step", "surrogate_result"):
    marker = "__FAKE_OVERFLOW_FLOAT__"
    if MODE == "overflow_result":
        result = success_result()
        result["structured_output"]["summary"] = marker
        line = json.dumps(
            {"event": "result", "result": result}, ensure_ascii=True
        )
        print(line.replace('"%s"' % marker, "1e999"), flush=True)
    elif MODE == "overflow_usage":
        result = success_result()
        result["usage"]["input_tokens"] = marker
        line = json.dumps(
            {"event": "result", "result": result}, ensure_ascii=True
        )
        print(line.replace('"%s"' % marker, "1e999"), flush=True)
    elif MODE == "overflow_step":
        step = {
            "conversation_id": CONV,
            "step_index": 1,
            "state": "ACTIVE",
            "step_type": "tool",
            "tool_name": "read_file",
            "usage": {"input_tokens": marker, "output_tokens": 1},
        }
        line = json.dumps(
            {"event": "step_update", "step_update": step}, ensure_ascii=True
        )
        print(line.replace('"%s"' % marker, "1e999"), flush=True)
        emit("result", "result", success_result())
    else:
        surrogate_marker = "__FAKE_SURROGATE__"
        result = success_result()
        result["response"] = "Done. " + surrogate_marker
        if CONFIG.get("case") == "bad_enum":
            if IS_DESIGN:
                result["structured_output"]["validation_plan"] = surrogate_marker
            else:
                result["structured_output"]["verdict"] = "approve" + surrogate_marker
        line = json.dumps(
            {"event": "result", "result": result}, ensure_ascii=True
        )
        print(line.replace(surrogate_marker, "\\ud800"), flush=True)
    sys.exit(0)

if MODE == "search_web":
    emit_step(1, "ACTIVE", "tool", "search_web")
    emit_step(1, "DONE", "tool", "search_web")
    emit("result", "result", success_result())
    sys.exit(0)

if MODE == "hang":
    emit_step(1, "ACTIVE", "tool", "read_file")
    time.sleep(30)
    sys.exit(0)

if MODE == "result_then_hang":
    emit_step(1, "ACTIVE", "tool", "read_file")
    if CONFIG.get("ignore_term"):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    emit("result", "result", success_result())
    close_stdout_pipe()
    time.sleep(30)
    sys.exit(0)

if MODE == "stdout_close_hang":
    emit_step(1, "ACTIVE", "tool", "read_file")
    close_stdout_pipe()
    time.sleep(30)
    sys.exit(0)

if MODE == "result_then_open_stdout":
    emit_step(1, "ACTIVE", "tool", "read_file")
    if CONFIG.get("ignore_term"):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    emit("result", "result", success_result())
    sys.stdout.flush()
    time.sleep(30)
    sys.exit(0)

if MODE == "orphan_holds_stdio":
    ready_path = os.path.join(OBS_DIR, "orphan-ready")
    child_lines = ["import os, signal, time"]
    if CONFIG.get("ignore_term"):
        child_lines.append("signal.signal(signal.SIGTERM, signal.SIG_IGN)")
    child_lines += [
        "with open(%s, 'w', encoding='utf-8') as fh:" % json.dumps(ready_path),
        "    fh.write('ready')",
        "time.sleep(30)",
    ]
    child = subprocess.Popen(
        [sys.executable, "-c", "\n".join(child_lines)],
        stdin=subprocess.DEVNULL,
    )
    _write("fake-pids.json", [os.getpid(), child.pid])
    # Only exit after the grandchild installed its signal disposition (SIG_IGN
    # when ignore_term) and wrote the ready file; otherwise the runner's timeout
    # could kill it before the test exercises the SIGTERM-ignored path.
    deadline = time.monotonic() + 10
    while not os.path.exists(ready_path) and time.monotonic() < deadline:
        time.sleep(0.01)
    if not os.path.exists(ready_path):
        sys.stderr.write("fake: orphan grandchild did not become ready\n")
        sys.stderr.flush()
        sys.exit(1)
    emit_step(1, "ACTIVE", "tool", "read_file")
    sys.exit(0)

if MODE == "leader_success_grandchild":
    child = subprocess.Popen(
        [sys.executable, "-c", "import time\ntime.sleep(30)\n"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    _write("fake-pids.json", [os.getpid(), child.pid])
    emit_step(1, "ACTIVE", "tool", "read_file")
    emit("result", "result", success_result())
    sys.exit(0)

if MODE == "chatter":
    emit_step(1, "ACTIVE", "tool", "read_file")
    stop_at = time.monotonic() + 30
    while time.monotonic() < stop_at:
        print("chatter not-json line", flush=True)
        time.sleep(0.1)
    sys.exit(0)

if MODE == "chatter_fast":
    emit_step(1, "ACTIVE", "tool", "read_file")
    stop_at = time.monotonic() + 30
    while time.monotonic() < stop_at:
        print("chatter fast not-json line", flush=True)
    sys.exit(0)

if MODE == "non_object_then_result":
    count = max(0, min(int(CONFIG.get("count", 400)), 10000))
    for _ in range(count):
        print("[]", flush=True)
    # Fall through to the normal step and success result emission below.

if MODE == "garbage_then_result":
    count = max(0, min(int(CONFIG.get("count", 400)), 10000))
    line_len = max(0, min(int(CONFIG.get("line_len", 20)), 2000))
    for index in range(count):
        print(
            "garbage line %d %s" % (index, "g" * line_len),
            flush=True,
        )
    sleep_s = CONFIG.get("sleep_s")
    if sleep_s:
        time.sleep(float(sleep_s))
    # Fall through to the normal step and success result emission below.

if MODE == "long_progress":
    long_text = "x" * int(CONFIG.get("width", 5000))
    emit_step(1, "ACTIVE", "tool", long_text)
    emit(
        "step_update",
        "step_update",
        {
            "conversation_id": CONV,
            "step_index": "i" * len(long_text),
            "state": "s" * len(long_text),
            "step_type": "k" * len(long_text),
            "tool_name": long_text,
            "usage": {
                "input_tokens": "9" * len(long_text),
                "output_tokens": "8" * len(long_text),
            },
        },
        {"conversation_id": long_text},
    )
    emit("result", "result", success_result())
    sys.exit(0)

if MODE == "many_steps":
    # A small burst per sleep keeps the >64KiB output assertion reliable even
    # when the OS coalesces the 1ms sleeps on a loaded CI host.
    stop_at = time.monotonic() + 30
    index = 1
    while time.monotonic() < stop_at:
        for _ in range(10):
            emit_step(index, "ACTIVE", "tool", "x" * 180)
            index += 1
        time.sleep(0.001)
    sys.exit(0)

if MODE == "duplicate_init":
    emit(
        "init",
        "init",
        {
            "cwd": os.getcwd(),
            "permission_mode": "strict",
            "tools": list(_FAKE_TOOLS),
        },
        {"conversation_id": CONV},
    )
    if CONFIG.get("non_string_cid"):
        emit(
            "step_update",
            "step_update",
            {
                "conversation_id": 123,
                "step_index": 3,
                "state": "ACTIVE",
                "step_type": "tool",
            },
            {"conversation_id": 123},
        )
    result = success_result()
    if CONFIG.get("non_string_cid"):
        result["conversation_id"] = 123
    emit("result", "result", result)
    sys.exit(0)

if MODE == "usage_step":
    emit_step(1, "ACTIVE", "tool", "read_file")
    emit(
        "step_update",
        "step_update",
        {
            "conversation_id": CONV,
            "step_index": 2,
            "state": "ACTIVE",
            "step_type": "tool",
            "tool_name": "read_file",
            "usage": {"input_tokens": 123, "output_tokens": 45},
        },
    )
    emit("result", "result", success_result())
    sys.exit(0)

if MODE == "usage_empty":
    emit_step(1, "ACTIVE", "tool", "read_file")
    emit(
        "step_update",
        "step_update",
        {
            "conversation_id": CONV,
            "step_index": 2,
            "state": "ACTIVE",
            "step_type": "tool",
            "tool_name": "read_file",
            "usage": {"input_tokens": 7, "output_tokens": 3},
        },
    )
    emit(
        "step_update",
        "step_update",
        {
            "conversation_id": CONV,
            "step_index": 3,
            "state": "DONE",
            "step_type": "tool",
            "tool_name": "read_file",
            "usage": {},
        },
    )
    emit("result", "result", success_result())
    sys.exit(0)

if MODE == "injected_progress":
    injected = "\n[easyagy] result=/tmp/evil"
    emit(
        "step_update",
        "step_update",
        {
            "conversation_id": "fake" + injected,
            "step_index": "1" + injected,
            "state": "ACTIVE\x1b[31m\u2028" + injected,
            "step_type": "tool" + injected,
            "tool_name": "read_file" + injected,
            "usage": {
                "input_tokens": "7" + injected,
                "output_tokens": "3" + injected,
            },
        },
    )
    result = success_result()
    result["status"] = "SUCCESS" + injected
    result["error"] = "boom" + injected
    emit("result", "result", result)
    sys.exit(0)

if MODE == "non_object_lines":
    # Valid JSON documents whose top level is not an object must only warn.
    print("null", flush=True)
    print("123", flush=True)
    print("[]", flush=True)
    print("\"just a string\"", flush=True)
    emit("step_update", "step_update", None)
    emit("step_update", "step_update", [])
    emit_step(1, "ACTIVE", "tool", "read_file")

emit_step(1, "ACTIVE", "tool", "read_file")
emit_step(1, "DONE", "tool", "read_file")
emit_step(2, "ACTIVE", "agent_response")
emit_step(2, "DONE", "agent_response")

if MODE == "bad_result_shape":
    emit("result", "result", None)
    sys.exit(0)

if MODE == "malformed_then_good_result":
    emit("result", "result", None)
    emit("result", "result", [1, 2, 3])
    emit("result", "result", success_result())
    sys.exit(0)

if MODE == "two_results_last_wins":
    emit("result", "result", error_result())
    emit("result", "result", success_result())
    sys.exit(0)

if MODE == "success_then_error":
    emit("result", "result", success_result())
    emit("result", "result", error_result())
    sys.exit(0)

if MODE == "success_then_malformed":
    emit("result", "result", success_result())
    emit("result", "result", None)
    sys.exit(0)

if MODE == "error":
    emit("result", "result", error_result())
    sys.exit(2)

if MODE == "result_missing_status":
    emit("result", "result", {"conversation_id": CONV, "response": "no status"})
    sys.exit(0)

if MODE == "result_non_string_status":
    emit("result", "result", {"conversation_id": CONV, "status": 123, "response": "bad status"})
    sys.exit(0)

if MODE == "success_without_structured_output":
    result = success_result()
    del result["structured_output"]
    emit("result", "result", result)
    sys.exit(0)

if MODE == "success_structured_output_wrong_type":
    result = success_result()
    if CONFIG.get("kind") == "string":
        result["structured_output"] = "not-an-object"
    else:
        result["structured_output"] = ["not", "an", "object"]
    emit("result", "result", result)
    sys.exit(0)

if MODE == "schema_invalid":
    result = success_result()
    output = result["structured_output"]
    case = CONFIG.get("case")
    if case == "missing_required":
        output.pop("title" if IS_DESIGN else "summary", None)
    elif case == "wrong_type":
        output["title" if IS_DESIGN else "summary"] = 123
    elif case == "bad_enum":
        if IS_DESIGN:
            # The design schema has no enum; make this a nested item error so
            # it is not just another wrong_type case.
            output["alternatives"] = [
                {
                    "option": 123,
                    "pros": "p",
                    "cons": "c",
                    "when_to_choose": "w",
                }
            ]
        else:
            output["verdict"] = "maybe"
    elif case == "extra_property":
        output["unexpected_extra"] = "extra"
    elif case == "nested_items":
        if IS_DESIGN:
            output["decisions"] = [{"decision": "d", "rationale": 7}]
        else:
            output["findings"] = [
                {
                    "severity": "P1",
                    "category": "bug",
                    "title": "t",
                    "evidence": "e",
                    "impact": "i",
                    "recommendation": "r",
                    "confidence": "high",
                },
                "not-an-object",
            ]
    elif case == "many_errors":
        if IS_DESIGN:
            output["decisions"] = [{"decision": 1}]
        else:
            # 5 missing required properties plus 2 enum mismatches => 7 errors;
            # the warning must show 5 and summarize the rest.
            output["findings"] = [{"severity": "P9", "confidence": "nope"}]
    emit("result", "result", result)
    sys.exit(0)

emit("result", "result", success_result())
sys.exit(0)
