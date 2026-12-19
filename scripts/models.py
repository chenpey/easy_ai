"""EasyDev 模型配置的唯一 schema/validator。

零第三方依赖：scripts/check.sh、安装器与测试都 import 本文件，避免
再复制一份 roles/efforts 常量。错误只报告字段路径与规则，不回显配置值。
"""

from __future__ import annotations

import json
import unicodedata
from typing import Any, Dict, Iterable, List, Tuple

# 档位对齐宿主 thinking 集合（off 是非推理模型的唯一档位）；档位映射在分派前核对，
# 无宿主依据的 none/ultra 已移除，避免 schema 接受后无法映射。
EFFORTS = ("inherit", "off", "minimal", "low", "medium", "high", "xhigh", "max")
MAX_CONFIG_BYTES = 512 * 1024
# Python 3.12 的 C JSON 解码器不再因深层嵌套抛 RecursionError，显式限深以防栈/内存耗尽。
MAX_JSON_DEPTH = 128
REQUIRED_ROLES = ("developer", "reviewer")
OPTIONAL_ROLES = ("designer",)
TOP_LEVEL_KEYS = REQUIRED_ROLES + OPTIONAL_ROLES
ROLE_KEYS = ("model", "reasoning_effort")
EASYAGY_PREFIX = "easyagy/"
EASYAGY_EFFORT_SUFFIXES = ("none", "low", "medium", "high", "xhigh", "max")


class ConfigError(Exception):
    """确定违规：字段路径 + 规则说明，不含配置值。"""

    def __init__(self, path: str, message: str) -> None:
        super().__init__("%s: %s" % (path, message))
        self.path = path
        self.message = message


def _reject_duplicates(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ConfigError("$", "重复键 %r" % key)
        result[key] = value
    return result


def parse_json_text(text: str) -> Any:
    """解析 JSON；重复键与过深嵌套按确定违规拒绝。"""
    depth = 0
    in_string = escaped = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                raise ConfigError("$", "JSON 嵌套过深")
        elif char in "]}":
            depth -= 1
    try:
        return json.loads(text, object_pairs_hook=_reject_duplicates)
    except RecursionError:
        raise ConfigError("$", "JSON 嵌套过深")
    except json.JSONDecodeError as error:
        raise ConfigError("$", "JSON 无效（第 %d 行）" % error.lineno)
    except ValueError:
        raise ConfigError("$", "JSON 无效")


def _require_object(value: Any, path: str) -> Dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(path, "必须是对象")
    return value


def _reject_unknown(value: Dict[str, Any], allowed: Iterable[str], path: str) -> None:
    extra = sorted(set(value) - set(allowed))
    if extra:
        raise ConfigError(path, "含未知键 %s" % extra)


def validate_model(value: Any, path: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(path, "model 必须是非空字符串")
    if value != value.strip():
        raise ConfigError(path, "model 不得含首尾空白")
    # 宿主完整 ID 也会写进生成的代理 frontmatter：空白/换行/NUL/其它控制字符一律拒绝。
    if any(ch.isspace() or unicodedata.category(ch) in ("Cc", "Cf") for ch in value):
        raise ConfigError(path, "model 不得含空白或控制字符")
    if value == "inherit":
        return
    provider, separator, name = value.partition("/")
    if not separator or not provider.strip() or not name.strip():
        raise ConfigError(path, "model 必须是完整 ID（供应商与模型名都非空）或 inherit")
    if value.startswith(EASYAGY_PREFIX) and name.startswith("-"):
        raise ConfigError(path, "easyagy/ 的 slug 不得含空白、以 - 开头或含 NUL")
    if value.startswith(EASYAGY_PREFIX) and any(
        name.lower().endswith("-" + suffix) for suffix in EASYAGY_EFFORT_SUFFIXES
    ):
        raise ConfigError(path, "easyagy/ 的 model 只填模型族，不能带档位后缀；档位写入 reasoning_effort")


def validate_effort(value: Any, path: str) -> None:
    if not isinstance(value, str) or value not in EFFORTS:
        raise ConfigError(path, "reasoning_effort 不在允许集合内")


def _reject_developer_easyagy(role_name: str, model: Any, path: str) -> None:
    """easyagy 只支持只读角色；developer 在配置期直接拒绝，避免任务中途才受阻。"""
    if role_name == "developer" and isinstance(model, str) and model.startswith(EASYAGY_PREFIX):
        raise ConfigError(path, "developer 不能使用 easyagy/ 模型（只支持 reviewer/designer）")


def validate_role(value: Any, path: str, role_name: str = "") -> None:
    role = _require_object(value, path)
    _reject_unknown(role, ROLE_KEYS, path)
    for key in ROLE_KEYS:
        if key not in role:
            raise ConfigError(path + "." + key, "缺少必需字段")
    validate_model(role["model"], path + ".model")
    _reject_developer_easyagy(role_name, role["model"], path + ".model")
    validate_effort(role["reasoning_effort"], path + ".reasoning_effort")


def validate_config(value: Any) -> None:
    """严格校验一份完整配置。"""
    config = _require_object(value, "$")
    _reject_unknown(config, TOP_LEVEL_KEYS, "$")
    for role_name in REQUIRED_ROLES:
        if role_name not in config:
            raise ConfigError("$." + role_name, "缺少必需角色")
        validate_role(config[role_name], "$." + role_name, role_name)
    if "designer" in config:
        validate_role(config["designer"], "$.designer", "designer")
