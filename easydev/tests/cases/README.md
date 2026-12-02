# 测试用例目录

本目录保存直接验证仓库可执行脚本的确定性用例：`models-config` 为纯标准库入口，`version-gate` 依赖 `PyYAML`（本地优先使用 `.venv/bin/python`）。

| 用例 | 验证目标 | 执行入口 |
| --- | --- | --- |
| `version-gate` | `scripts/skill_version.py` 版本提取合法性与非法格式防御（PyYAML） | `bash easydev/tests/cases/version-gate/run.sh` |
| `models-config` | `scripts/models.py` schema 校验、来源优先级（对话指定文件 > 用户 > 默认；不读仓库内配置）、已移除的 `windows` 键按未知键拒绝 | `bash easydev/tests/cases/models-config/run.sh` |
