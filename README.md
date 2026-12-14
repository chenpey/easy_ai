# easy_ai

面向 AI Agent 的通用技能与规则配置。

## 技能 (Skills)

| 名称 | 版本 | 说明 |
| --- | --- | --- |
| [EasyDev](easydev/README.md) | 2.31.0 | 面向跨模块/公共契约变更、高风险边界、独立审查/设计与排障的按需开发编排（日常局部编码直接走全局 `AGENTS.md`）。 |
| [EasyResearch](easyresearch/README.md) | 1.0.0 | 面向复杂主题的通用多代理并行深度调研技能（子问题拆解、一手来源核验、防拖尾与带引用综合报告）。 |

- 技能按标准 `SKILL.md` 分发，安装与使用见对应目录的 README。

## 全局规则 (Agent Rules)

规则以本仓库为唯一源头：

- `agent-rules/base.md`：始终生效的底线（优先级、执行与确认、沙箱、安全、Git、沟通）。
- `agent-rules/profiles/default.md`：工程风格 Profile（代码规范与测试口径），可按宿主或团队替换。
- 根 `AGENTS.md` 是上述两者的**生成产物**（`scripts/install.py --compose`），安装器按同一份来源合成运行时文件；不手改。
- `agent-rules/antigravity.md`：Antigravity 专有适配规则。
- `agent-hooks/check_command.py`：跨宿主共享的命令与写入硬守卫（非交互 stdin 封闭（`</dev/null` 只在管道首段有效，非首段落在 `grep`/`head`/`tee`/`xargs` 一类输入命令上会截断管道，`stdin.pipe_truncated` 直接拒绝（写法错误只有一个改法）且不遮蔽安全/破坏性确认；能证明不读 stdin 的命令免检——`grep`/`rg`/`sed`/`awk`/`jq` 的位置参数 ≥2 个且末位是现存路径、`git` 只读子命令（`--stdin`/裸 `-`/`cat-file --batch` 除外）、`pytest`（`-s` 除外）；缺封闭时 `reason` 与 `fixed_command` 直接给出补好重定向的完整命令，重写无法精确落位（行内注释、反引号、`\` 续行、尾段已有重定向）时只给通用提示）、高危 Git/递归删除（`rm -r`、`find -delete`）确认、`.env` 读取与写入保护、密钥扫描、发布/云销毁确认、网络硬超时、`sleep` 禁令（仅 Antigravity）、敏感凭据目录与 `python -c`/`node -e` 内联脚本字面量预筛确认、`ledger.py extend` 预算扩口确认）。JSON 决策带 `rule_id`/`category`；解释器间接执行、带模式的 `grep`/`rg` 读文件与内联脚本的变量拼接属静态守卫边界，由 OS 沙箱兜底。
- `agent-hooks/codebase_map.py`：按需探测的代码库地图（≤1 秒，默认预算 `2000 B`；`git ls-files` 或限深遍历，跳过依赖/构建/测试，优先列出共享目录顶层导出），仅在新增函数/组件/模块且未掌握共享目录时执行，不常驻注入上下文。
- `agent-hooks/antigravity/hooks.json` 与 `agent-hooks/pi/enforce-noninteractive.ts`：Antigravity 与 Pi 的前置拦截适配器。Pi 适配器对普通 `write`/`edit` 先做敏感路径与密钥标记预筛，未命中不再冷启动 python；对 `stdin.missing` 的 `fix` 决策会按修好后的命令重新校验一遍再回写 `event.input.command`（否则会吞掉后续语句的确认与拒绝），回写不了则 fail-closed 阻断。
- `agent-hooks/pi/apply-model.ts`：Pi 会话启动时按用户级 `models.json` 的 `developer` 应用模型与思考档位。
- `scripts/models.py`：仓库内模型配置校验器（供测试与维护使用，不再随规则部署到用户目录）。

### 安装与同步

宿主、源文件、目标路径与技能布局全部由 [`scripts/sync-manifest.json`](scripts/sync-manifest.json) 声明；新增宿主只需加一条清单，不再改脚本下标。

```bash
# 规则 + 技能；默认只同步已安装宿主（~/.pi、~/.codex、~/.gemini）
python3 scripts/install.py --all --apply

# 只同步规则 / 只安装技能；显式选择宿主
python3 scripts/install.py --rules --hosts antigravity,pi --apply
python3 scripts/install.py --skills --apply

# 只读核对；回滚到最近或指定备份
python3 scripts/install.py --all --check
python3 scripts/install.py --rollback [TIMESTAMP]
```

- `--apply` 先备份再写入：旧文件/目录/软链存到 `~/.config/agent-rules/.backups/<timestamp>/`；规则入口若已存在且不是软链会拒绝覆盖；技能目录按 `~/.agents/skills/<name>/.install-state.json` 合并安装（未改旧版覆盖、本地修改与自建文件保留）。`--rollback` 恢复该备份，并把回滚前状态存到同目录 `rollback-pre-<时间戳>/`；备份目标不在 HOME 内时拒绝回滚。
- 支持 `--profile NAME` 选择 `agent-rules/profiles/<NAME>.md`；未安装的宿主不会被创建（默认按宿主根目录探测）。
- 受沙箱权限限制，写入用户目录须在宿主终端执行。远程无 clone 时可用薄引导（下载安装器与清单后走同一逻辑）：

```bash
curl -fsSL --max-time 30 https://raw.githubusercontent.com/chenpey/easy_ai/main/scripts/sync-agent-rules.sh | bash -s -- --apply
curl -fsSL --max-time 30 https://raw.githubusercontent.com/chenpey/easy_ai/main/scripts/sync-agent-rules.sh | bash -s -- --check
```

## 本地维护与校验

在已克隆的本地工作区中运行（门禁与测试优先使用仓库 `.venv/bin/python`，需已安装 `pyyaml` 与 `pytest`）：

```bash
# 从本地工作区部署或核对
python3 scripts/install.py --all --apply
python3 scripts/install.py --all --check

# 运行核心静态门禁（格式、版本、链接、清单与合成一致性、hook/账本/安装器/基准测试；CI 矩阵见 .github/workflows/checks.yml）
bash scripts/check.sh

# 运行技能安装契约冒烟测试
bash scripts/smoke-install.sh

# 运行规则效果基准（详见 bench/README.md；需该解释器已装 pytest）
.venv/bin/python bench/run_bench.py --label default --agent 'pi -p {prompt}'
```

## 许可协议

本仓库基于 [Apache-2.0](LICENSE) 协议开源。
