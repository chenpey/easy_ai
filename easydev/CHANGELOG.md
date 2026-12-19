# 更新日志

版本变更记录。最近一次更新见 [README](README.md)。

## 2.40.0 更新说明（2026-12-19）

落地审计后续批次 A/B/C（P3 收口、门禁增强与测试债、6 文件瘦身重构），并合并上一轮未发版的深度审计修复；按中版本升级（新增门禁/工具能力与规则补正，无破坏性公共契约变更）：EasyDev 2.39.0→2.40.0，Easyagy 0.7.0→0.7.1（小版本，输出有界化与文档口径修正），EasyResearch 1.3.0→1.3.1（小版本，文档明示无离线行为验收）。规则总账上限维持 55200 B（实测 54914 B），各场景闭包与 SKILL 体量棘轮不扩容。

- **审计后续 A 批（P3 收口）**：`bench/run_bench.py` 区分断言失败与执行失败并记录 `check_error`，新增默认关闭的 `--fail-on-infra`；`agent-hooks/codebase_map.py` 统一 git/walk 深度上限、先过滤共享优先再按 10k 候选安全上限截断并补 Kotlin/Swift/C#/PHP 声明；`easyagy/scripts/agy_run.py` 对展示字段截断（含 START model 与 schema 警告）、非 JSON 与重复事件警告按类前 3 条 + 汇总，`events.ndjson` 原文与退出码/结构化规则不变；`easyagy/SKILL.md`/README 参数以 `--help` 为准且 README 不入安装树；`easyresearch/README.md` 明示当前无离线行为验收；`easydev` 规程补正整仓检查单源、探针路径/规模自报（含用例数）、demo 规模/清理/转正分流。
- **审计后续 B 批（门禁与测试债）**：`scripts/check.sh` §4 改用 `git ls-files` 全仓 Markdown（排除任务夹具），支持引用式/折叠式/快捷式链接、多行定义、平衡括号 URL、脚注排除、`file://` 本地路径校验与单次读缓存；§10 默认 profile 复用 §7b 校验过的合成字节，§7b 精确断言保留；迁移 `easyagy`/`agent-hooks`/`easydev` 测试中的私有直测与常量 tripwire 至公开入口/行为边界，保留故障注入类并注明原因。
- **审计后续 C 批（瘦身重构，full 设计闸）**：设计审查 `d=3/3`、施工初审四片与整包终审 `r=2/5` 零必关项；6 文件 4 写片净减 510 行（生产 −172、测试 −338），`check_command.py` 删死函数、仅 6 处允许站点抽重定向剥离、ANSI-C 严格路径保持 `\U00110000` ValueError/`\U99999999` OverflowError、git 三选项表六段互斥重建、`eval_nested` 8 站点薄闭包；`test_easyagy.py` 独立 34+4 键表与 `_run_finalize` 11 站点；`bench/test_bench.py` 抽测试助手但保留 14 次参考解 CLI；`scripts/install.py` 合并 `file`/`managed_file` 等价分支且 `validate_action` 不动，`test_install.py` 六站点复用 `backup_dirs` 并防假绿；高风险/负收益候选均拒绝。
- **深度审计修复（2026-12-19）**：安装器状态/清单严格校验、技能树 containment、回滚前置、参数互斥与中途失败自动回滚；命令守卫补齐 eval/busybox/fish/find-exec 递归、工具分类 fail-closed、凭据花括号/软链 realpath、timeout 三态、git branch 强删与 6s 预算/请求级缓存；easyagy 增加非有限数/孤代理保行净化、run-dir flock、result 后收尾上界、`--resume-conversation`、fake settings 契约与模型后缀校验；bench 对称计量、passed 基线/`--baseline`/共同任务交集与薄 check 加固；ledger issue 归一/严格 schema、gate/design 计数规程与 standalone 映射校准；check.sh 收口静默放行、§4/§7b/§11 单源与 py39 静态门禁。规则总账维持 55200 B 不扩容，实测 54946 B。
- **守卫等价形态**（`agent-hooks/check_command.py`）：补齐 shell 控制关键字/`case` 标签/函数定义头、所有命令的 `.env` 输入重定向、`doas`/`su`/`stdbuf`/`setsid` 包装及取值选项、相对凭据目录、`python -m ...ledger extend` 识别；git 提交扫描失败改成明确 `git.commit_scan_failed` deny；deny 提前返回也保留管道 `</dev/null` 提示；heredoc 同名正文不再误导修复位置；豁免审计日志对疑似凭据/高熵值掩码；临时根不再信任任意 `TMPDIR`。
- **守卫判断边界续修**（`agent-hooks/check_command.py`）：`case` 模式标签支持粘连关键字、转义、进程替换、extglob、前导 `(`、后续分支与跨行 extglob 模式，复合体 stdin 继承覆盖体内命令且只认 closer 首段；`sudo`/`env`/`xargs` 短选项簇、`env -S` 专用静态 argv 解析（含注释/`\c` 终止与 ANSI-C 解码）、`env -`/`--` 与选项值解析、未知 Python 长选项识别补齐；语句切分不再把注释内分隔符或单词 `[...]` 当分隔符并保留 `[[ ]]` 条件体；审计日志改为引号感知分词并对命中高熵的路径整值脱敏（含 `cwd`），相对凭据目录与内联代码裸 `.ssh` 触发确认；新增 `wrapper.env_split_unparsed` 受保护 force_ask，管道未解析 env -S 仍保留 `</dev/null` 提示。
- **安装、账本与 CI**（`scripts/install.py`、`easydev/scripts/ledger.py`、`.github/workflows/checks.yml`、`scripts/check.sh`）：`__pycache__` 只按目录组件剪枝；apply/rollback 失败干净报错并保留备份，manifest 原子写/结构校验、staging 后改名；新目录权限不随 umask 放宽；apply/rollback 使用稳定文件锁；ledger 拒重复键/越界计数并禁止 extend 下调上限，`--verbose` 统一输出 `{ledger, remaining}`（init/bump/extend 原裸账本形状变更）；models/skill_version/install-state 的深嵌套或不可哈希输入干净拒绝；CI 最小权限并固定 action SHA 与 PyYAML/pytest 版本；门禁恢复 `python -I -S` 无第三方依赖信号。
- **easyagy、bench 与文档**：stdout 进度统一转义不可信控制字符，review 展示补齐 schema 字段；研究验收裁剪 URL 尾随强调/闭括号、按围栏长度闭合、非 UTF-8 报告走标准 FAIL 块；safe-path prompt 明示 `.`/空串；同步 tests README、模型负例、脑图四问与 CHANGELOG 说明。
- **验证入口**：2.39.0 条目曾列出的 `bash scripts/smoke-install.sh`、`bash easydev/tests/cases/version-gate/run.sh`、`bash easydev/tests/cases/models-config/run.sh` 已随测试迁移删除；当前统一由 `bash scripts/check.sh` 取代，安装契约由 `scripts/test_install.py` 承接，版本/模型用例由 `easydev/tests/test_skill_version.py`、`easydev/tests/test_models_config.py` 承接。
- **三宿主与 L1–L9 瘦身**：支持 DSH / Antigravity / OpenCode 三宿主规则入口、技能链接与角色代理；EasyDev 工作区丢弃与 commit 一律确认，补齐审计修复；完成 L1–L9 瘦身（L9 依三宿主决定保留多宿主分支）：删除 bench/research、sync-agent-rules.sh、ruff.toml，models.py 只留 schema/validator，frontmatter、版本与预算门禁收敛到单一实现。规则总账上限仍为 55200 B（实测 55143 B，删除 notes 条款、压缩 environment 段抵消新增宿主路由），不升版。

## 2.39.0 更新说明（2026-12-18）

给高风险「深」审补上受控黑盒探针与领域失败检查点；按中版本升级（新增审查流程能力）：EasyDev 2.38.0→2.39.0。规则总账上限维持 55200 B（实测 55199 B），不新增脚本或常驻上下文，quick/normal 路径不变。

- **深审探针**（`references/review.md` §3）：审查者只提探针，写入者隔离执行并回传命令、退出码与输出；限 1 个临时文件、≤4 用例、≤12 断言、≤150 行，仅经公开入口/API，不 import 既有 tests。只把可由需求/不变量推出的失败判缺陷，规格未定义记「待验证风险」；禁改软断言，确认修复后转正式回归测试。`audit` 无写入者仍只静态追踪。
- **失败检查点**（`references/review.md` §3）：高风险深审增补解析边界（空/截断/编码/长度±1）、数值（溢出/舍入/0/负）、鉴权（对象归属/租户/密钥入日志）、并发（重复提交/超卖/ABA）四类；测试有效性同时核对删除/跳过/放宽的断言与新增导出是否被测。
- **预算与校验**：不升 `MAX_TOTAL`；为容纳新规则对 `references/review.md` 等量压缩（删去 §4 反例示例、收紧重复措辞及示例）。规则总账 55138→55199 B，full 闭包 41014→41075 B，normal/quick 与常驻规则不变。版本串同步到 EasyDev 2.39.0。
- **验证**：`bash scripts/check.sh`（§11 pytest 401 项）、`bash scripts/smoke-install.sh`、`bash easydev/tests/cases/version-gate/run.sh`、`bash easydev/tests/cases/models-config/run.sh` 全通过。

## 2.38.0 更新说明（2026-12-18）

仅支持 DSH 的规则与技能压缩：去掉其它宿主适配与构建期分支，按全局规则去重、拆分角色与低频审查专档，并精简 easyagy 入口；保留 easyagy 作为 DSH 内的可选只读 Gemini 设计/审查工具。

- **单宿主安装**（`scripts/sync-manifest.json`、`scripts/install.py`）：清单升 v2，删除 `hosts`/`links` 与 `--hosts`；固定安装 `~/.dsh/AGENTS.md` 软链与共享 `~/.agents/skills`。删除 Pi/Antigravity/Codex 规则与适配器，`agent-hooks/check_command.py` 收敛为无宿主参数的通用守卫（移除 Pi 自动回写与 Antigravity sleep 规则）。
- **去重复述**（`easydev/SKILL.md`、`references/roles.md`）：`quick` 核心只保留技能增量与 `AGENTS.md` 指针；新增 `references/standalone.md` 兜底；按 `role-dev.md`、`role-review.md`、`role-design.md` 拆分角色，子代理只读本角色文件；`triage.md` 的尝试预算指向 §1。
- **DSH 环境**（`environment.md`、`workspace.md`、`easyresearch/SKILL.md`、`easyagy/SKILL.md`）：删除 Pi/Antigravity/Codex 说明；DSH 派发用 `subagent` 新上下文，`subagent_fork` 只算隔离受限；EasyResearch 内联 DSH 工具并删除 `references/host-adaptation.md`。
- **按需专档**（`review.md` 拆分 `audit.md`、`untrusted-code.md`）：常规审查不加载全仓审计、瘦身审计与不可信代码隔离细则；普通审查页 6553→5404 B。
- **easyagy 入口减法**（`easyagy/SKILL.md`）：删参数表、退出码表与底层隔离机制，只保留调用姿势、不可覆盖红线与终态判定；8015→5094 B。
- **门禁与预算**（`scripts/check.sh`、脑图）：`EASYDEV_MAX_SIZE` 5350→4000 B；总量上限维持 55200 B（拆分/兜底后实测 55138 B）；normal 并发 31400→24500 B、full 并发 49400→41200 B，新增角色文件与冷页单页棘轮；Easyagy SKILL 上限 5300 B；移除多宿主 frontmatter 与 EasyResearch references 预算，改为去重、单宿主与专档红线检查。
- **测试**：`scripts/test_install.py` 重写为单宿主安装契约；`smoke-install.sh` 去掉宿主软链；`check_command` host 模式测试与 Pi TS 测试移除；bench 同步校验去掉宿主探测。
- **验证**：`bash scripts/check.sh` 全项通过（§11 pytest **401 项**）；`bash scripts/smoke-install.sh` 通过；`easyagy/tests/test_easyagy.py` 97 项通过。
- **版本串**：2.38.0 同步 `easydev/SKILL.md`、`easydev/README.md`、脑图 alt/标题与眉标、根 `README.md` 与本段；Easyagy 0.7.0 与 EasyResearch 1.3.0 同步各自 SKILL/README 与根 README。

## 2.37.0 更新说明（2026-12-18）

修正 easyagy 只读桥接的模型族/档位写法：`model` 只写模型族，不再携带 `-high` 等档位后缀；档位只由 `reasoning_effort`（easyagy runner 的 `--effort`）负责，并在 EasyDev 配置校验与 easyagy runner 两层拒绝旧的后缀写法。按中版本升级：EasyDev 2.36.0→2.37.0，Easyagy 0.5.2→0.6.0。

- **配置校验**（`scripts/models.py`）：`easyagy/` 的 `model` 若以 `-low/-medium/-high/-xhigh/-max` 结尾即报配置错误，提示模型族与 `reasoning_effort` 分开写；宿主完整 ID 不受影响，`role_overrides` 走同一校验。
- **easyagy runner**（`easyagy/scripts/agy_run.py`）：`--model` 同样拒绝带档位后缀的组合 slug（即使未传 `--effort`），在创建 run_dir 前 exit 2；正确调用是 `--model gemini-4-neon --effort high`，`--effort` 继续独立透传。
- **文档校准**（`easydev/references/easyagy.md`、`environment.md`、`easydev/README.md`、脑图、`easyagy/SKILL.md`、`easyagy/README.md`）：示例改为 `easyagy/gemini-4-neon` + `reasoning_effort: high`；说明 `agy models` 的 `族-档` 是组合显示，在线核对取模型族，不得把档位后缀写进 `model`。
- **门禁与预算**（`scripts/check.sh`、脑图）：`MAX_TOTAL` 54900→55200 B（实测 55035）；`full 并发` 49300→49400 B（实测 49318）；`COLD_PAGE_CAP` 1500→1700 B（easyagy.md 1641）；`normal 并发` 31357、`roles.md` 5265 不变；脑图总账文案同步 55200。
- **测试**：`easyagy/tests/test_easyagy.py` 新增 `test_cli_rejects_effort_suffixed_model_names`（95→96）：红测旧 runner 返回 0，修后 high-only、high、xhigh、max 均 exit 2 且无 run_dir，族名 + effort 成功并原样传入；`easydev/tests/cases/models-config/run.sh` 正例改用 `easyagy/gemini-4-neon`，新增后缀拒绝用例（红测 2 项「应被拒绝却通过」，修后通过）。
- **验证**：`bash scripts/check.sh` 全项通过（`§11` pytest **419 项**）；`bash scripts/smoke-install.sh` 通过。
- **版本串**：2.37.0 同步 `easydev/SKILL.md` 的 `metadata.version`、`easydev/README.md` 的「当前版本」与脑图 alt、根 `README.md` 技能表、`easydev/assets/easydev-mindmap.svg` 的 `<title>` 与 `EASYDEV` 眉标，以及本段；Easyagy 0.6.0 同步 `easyagy/SKILL.md`、`easyagy/README.md` 与根 `README.md`。

## 2.36.0 更新说明（2026-12-18）

给 EasyDev 只读角色加一层薄桥接：`models.json` 里 `model` 写 `easyagy/<agy slug>` 的 `reviewer`/`designer` 改由 easyagy 的 `agy_run.py` 只读驱动（沿用 easyagy 现成 runner 与安全边界）；`developer` 的 `easyagy/` 在配置校验期直接拒绝。执行细则不复制进 EasyDev，单独放冷路径 `references/easyagy.md`；easyagy skill 本身与 schema 未改。

- **路由与校验**（`scripts/models.py`、`agent-hooks/pi/apply-model.ts`）：`easyagy/<agy slug>` 仍按完整 ID 校验；`validate_role` / `validate_role_partial` 按角色拒绝 `developer` 的 `easyagy/`（含 `role_overrides`）；Pi 适配器对 developer 的 `easyagy/` 给出明确提示并保留原模型。
- **冷路径桥接**（`easydev/references/easyagy.md`，新增并登记 `COLD_PAGES`）：只接 reviewer/designer（`review`/`design` 模式）；effort `off`→`none`、`minimal`→`low`（报告注明）、`inherit` 不传；runner 先找 `../easyagy/scripts/agy_run.py` 再找 `~/.agents/skills/easyagy/scripts/agy_run.py`，找不到报受阻；执行/权限/成功判据/退出码/STALL 指回 easyagy SKILL；design 全字段模板落盘、review 字段映射；easyagy 无状态（无 `--resume`），终审二阶段改为新起一次 review 并披露「独立续审实例」；同 cwd 串行；涉密或禁止外发查询的仓库不得配置。
- **最小入口与链接**（`references/environment.md`、`roles.md`、`design.md`、`review.md`、`parallel.md`、`workspace.md`、`full.md`、`README.md`）：environment.md 只加字段说明与一句路由；能力判据改为看 easyagy runner；其余链接到冷页。
- **门禁与预算**（`scripts/check.sh`）：`normal 并发` 30700→31400 B、`full 并发` 48300→49300 B、`子代理 roles.md` 5150→5300 B、`MAX_TOTAL` 52300→54900 B（`SKILL.md` 5299 B 仍 ≤5350）；easyagy 冷页 1482 B 未扩容 `COLD_PAGE_CAP`；脑图总账上限与卡片同步。
- **测试**（`easydev/tests/cases/models-config/run.sh`）：新增 reviewer/designer 接受 `easyagy/`、developer 的配置与 `role_overrides` 拒绝、用户配置含 developer `easyagy/` 时暂停分派等用例。
- **审计修正**：明确 `--model` 只收去掉 `easyagy/` 前缀后的 slug；easyagy 角色跳过 subagent doctor 且宿主在线模型列表只约束宿主子代理模型；`category: "simplification"` 的 findings 映射为 `[建议]` 并汇总 `精简：约可净减 N 行`；design 缺节按重试口径处置；slug 拒绝空白、`-` 开头与 NUL；`validate_role*` 的 `role_name` 加默认值保持外部调用兼容；`review.md` 的二阶段细节只留 easyagy.md 单源，撤回 `COLD_PAGE_CAP` 扩容。
- **验证**：`bash scripts/check.sh` 全项通过（`§11` pytest **419 项**）；`bash scripts/smoke-install.sh`、`bash easydev/tests/cases/version-gate/run.sh`、`bash easydev/tests/cases/models-config/run.sh` 通过。
- **版本串**：2.36.0 同步 `SKILL.md` 的 `metadata.version`、`easydev/README.md` 的「当前版本」与脑图 alt、根 `README.md` 技能表、`easydev/assets/easydev-mindmap.svg` 的 `<title>` 与 `EASYDEV` 眉标，以及本段。

## 2.35.0 更新说明（2026-12-16）

让 Pi 宿主对 stdin `</dev/null` 写法错误（首段缺封闭、管道尾段误贴）直接回写完整修复命令；审计后补齐嵌套命令与边界安全，避免内层片段被当成整条命令。新增自动回写能力，按中版本从 2.34.0 升至 2.35.0。

- **Pi 自动修正 stdin 写法**（`agent-hooks/check_command.py`）：`stdin.pipe_truncated` 携带整条 `fixed_command`，`reason` 给完整改写命令（保留 `; echo ...` 等后续语句）；Pi 按修好的命令重算，只有除写法修正外无其它判定才返回 `fix` 直接执行，命中 `git.push` 等 `force_ask` 时不自动改写。首段缺 stdin 且尾段误贴时，`_close_head_stage` 先用同一套安全删除去尾段再补首段，一次收敛为 `cmd </dev/null | ...`；混合修正的 `fix` 文案统一为「已自动修正 stdin 写法」。
- **嵌套与边界审计修复**（同上）：所有递归 `evaluate_command`（heredoc、`$()`、反引号、`<()`/`>()`、子 shell、`sh -c`）显式 `report_fix=False`，内层 `stdin.pipe_truncated` 不再携带可被顶层回写的 `fixed_command`。管道检测先剥注释，带注释或反引号的语句不做字符串改写；`STDIN_DEVNULL_RE` 尾部收紧为 `(?=$|[\s;|&)<>])`，不误伤 `</dev/null.bak`；`_drop_late_stage_redirect` 只删被判为 stdin 过滤命令的尾段，保留非过滤段的显式重定向；引号内同形文本与掩码命中数不一致时退回 deny。
- **豁免审计去重与放行口径**（同上）：`evaluate_command` 用 `pending_audits` 收集 `confirm_exempt`，`evaluate_payload` 只在最终 `decision is None`（含返回 `fix` 之前）统一落盘一次；最终被 deny / force_ask 阻断的命令，即使中间某条语句命中了豁免也不记审计。写工具路径不变。
- **测试**（`agent-hooks/test_check_command.py`）：`agent-hooks/test_check_command.py` 352 项通过；新增嵌套五形态、注释/反引号边界、`/dev/null.bak`、多段过滤/非过滤、missing+tail 一次修复、混合修正文案、Pi 审计去重与阻断时不写审计的用例。
- **版本串**：2.35.0 同步 `SKILL.md` 的 `metadata.version`、`easydev/README.md` 的「当前版本」与脑图 alt、根 `README.md` 技能表、`easydev/assets/easydev-mindmap.svg` 的 `<title>` 与 `EASYDEV` 眉标，以及本段。规则正文未变，规则总账与场景闭包棘轮不变。
- **验证**：`bash scripts/check.sh` 全项通过（`§11` pytest **419 项**）；`bash scripts/smoke-install.sh` 通过。

## 2.34.0 更新说明（2026-12-16）

补齐 EasyDev 与 EasyResearch 在 Pi 宿主的并发派发口径，避免同一轮多个前台 `subagent` 调用被单派发守卫拒绝，或长任务列表超过 16 KiB `args` 上限；规则正文略增，场景闭包、总账与 EasyResearch references 上限小幅放宽。

- **EasyDev Pi 并发**（`references/environment.md#分派与生效核对`）：多片并发只用单次 `subagent` 调用：`workflow:"parallel"` + `args.tasks`，或 `workflow:true` 配同回复 js workflow 块/`workflow:"./x.js"`；同轮多个执行型调用会被前台单派发守卫拒绝；`args` 总 JSON ≤16 KiB，超限将共享 brief 落盘或改脚本文件；审查保持默认异步，不设 `async:false`。
- **EasyResearch Pi 并发**（`references/host-adaptation.md`）：调研子代理同样只用单次 `subagent`（`workflow:"parallel"` + `args.tasks`，或 `workflow:true` 配同回复 js workflow 块/`workflow:"./x.js"`）；同轮多个执行型调用被前台单派发守卫拒绝，`args` 总 JSON ≤16 KiB，超限将共享 brief 落盘或改脚本文件；不设 `async:false`。
- **契约核对**：对照本机 pi-subagents 0.90.0 的 `subagent` schema 与源码确认 `workflow`/`args`/`async` 字段、`workflow:"parallel"`、同回复 js workflow 块、脚本路径与 `MAX_ARGS_BYTES = 16 KiB` 一致；该扩展为宿主机外部依赖，仓库不另存其源码。
- **门禁与预算**（`scripts/check.sh`）：`environment.md` 与 `host-adaptation.md` 红线锁住「前台单派发」「16 KiB」口径；`normal 并发` 30300 → 30700 B、`full 并发` 47900 → 48300 B、`MAX_TOTAL` 51900 → 52300 B；EasyResearch references 2048 → 2400 B；同步脑图总账上限字样。
- **验证**：`bash scripts/check.sh` 全项通过（`§11` pytest **399 项**）；`bash scripts/smoke-install.sh` 通过。
- **版本串**：2.34.0 同步 `SKILL.md` 的 `metadata.version`、`easydev/README.md` 的「当前版本」与脑图 alt、根 `README.md` 技能表、`easydev/assets/easydev-mindmap.svg` 的 `<title>` 与 `EASYDEV` 眉标，以及本段；EasyResearch 1.2.0 同步 `SKILL.md`、`easyresearch/README.md` 与根 `README.md`。

## 2.33.0 更新说明（2026-12-16）

把“总被无条件点确认”的 `force_ask` 改成可豁免 + 审计留痕：本机 `allow.json` 新增 `confirm_exempt` 键，命中的规则直接放行并写一行审计日志，弹窗只留给真正不可逆或对外的少数操作；`deny` 规则不变（无弹窗，模型自修）。

- **`confirm_exempt` 豁免表**（`agent-hooks/check_command.py`）：支持规则名、`category`、`category.*`、`*` 四种写法；命令侧（`evaluate_command` 的 `record`）与写入侧（`credential.dir` / `credential.env_write`）统一生效。`budget.ledger_extend` 与所有 `deny` 规则永不免（含 `*`）；文件缺失、JSON 损坏、非数组或非字符串条目一律视为空，只收紧不放宽。
- **审计日志**（同上）：豁免的 `force_ask` 向 `~/.cache/agent-hooks/audit.jsonl` 追加一行（`ts` / `rule_id` / `category` / `cwd` / `command` 截断 300 字）；写失败静默，不影响判定结果。
- **测试**（`agent-hooks/test_check_command.py`）：329 → 332 条。新增豁免命中放行并落审计、`*` 不免保护规则与 `deny`、坏配置不放宽。
- **验证**：`bash scripts/check.sh` 全项通过（`§11` pytest **399 项**）。
- **版本串**：2.33.0 同步 `SKILL.md` 的 `metadata.version`、`easydev/README.md` 的「当前版本」与脑图 alt、根 `README.md` 技能表、`easydev/assets/easydev-mindmap.svg` 的 `<title>` 与 `EASYDEV` 眉标，以及本段。

## 2.32.0 更新说明（2026-12-16）

降低递归删除确认的误报并增强提示：确定性的 `~` 展开后按既有口径分类，用户可显式声明可信目录前缀，确认信息列出将删目标的解析路径与类型。策略默认不放松，规则正文与两处体量阈值未变。

- **`~` 确定性展开**（`agent-hooks/check_command.py`）：`~` / `~/…` 在 HOME 未被命令改写时展开后进入既有分类（临时目录、可重建名、gitignore 干净目录等），`rm -rf ~/proj/node_modules` 不再误报；检测到 `HOME=`、`unset HOME`、`env -i`/`-u`/`-S`、`sudo`/`su`/`doas`/`login`、`sh -l` 或引号/转义内的 `~` 时仍按未知处理，递归子片段（子 shell、`$(…)`、`sh -c`）继承该标记；`~user`/`~+`/`~-` 维持拒绝。
- **显式白名单**（同上）：读取本机 `~/.config/agent-hooks/allow.json` 的 `rm_allow_prefixes`（目录前缀数组，支持 `~`），`realpath` 严格落在前缀内部时跳过确认；删前缀目录本身、路径含 `.git`、凭据目录仍确认。文件缺失、JSON 损坏或条目越界（`/`、`$HOME` 及其祖先、单段顶层目录、相对路径、含展开符）一律忽略，只收紧不放宽；该配置不进 `sync-manifest.json`，安装器不覆盖。
- **确认提示带目标**（同上）：`destructive.rm_rf` 的 `reason` 追加目标摘要（原始写法 → 解析路径 + 类型），超过 3 个目标截断并显示总数，用户不必从命令行参数自行推断。
- **测试**（`agent-hooks/test_check_command.py`）：315 → 329 条。新增 `~` 展开放行/9 种不可信展开写法仍询问、白名单前缀边界（前缀自身、`.git`、越界、坏配置）、白名单条目校验、确认提示含解析路径与类型。
- **验证**：`bash scripts/check.sh` 全项通过（`§11` pytest **396 项**）。
- **版本串**：2.32.0 同步 `SKILL.md` 的 `metadata.version`、`easydev/README.md` 的「当前版本」与脑图 alt、根 `README.md` 技能表、`easydev/assets/easydev-mindmap.svg` 的 `<title>` 与 `EASYDEV` 眉标，以及本段。

## 2.31.1 更新说明（2026-12-14）

修复 `stdin.missing` 在命令含 heredoc 时丢失修复建议的问题：此前只要命令里任意位置出现 heredoc，整条命令都拿不到 `fixed_command`，同一链上与之无关的语句（如 `git add`）被拦时只能拿到通用提示，Pi 宿主的自动回写随之失效。规则正文与两处体量阈值未变。

- **根因**（`agent-hooks/check_command.py`）：各语句的起点偏移统一在 `body_stripped` 上定位，而 heredoc 剥体会让它与原文不再等长，原逻辑于是在 `body_stripped != stripped` 时把所有偏移置 `-1`，等于放弃整条命令的改写。
- **修法**（同上）：新增 `fix_base`——无 heredoc 时仍用剥体文本，有 heredoc 时改在原文中顺序定位；拼接 `fixed_command` 与定位使用同一份文本，避免把偏移打到剥体后的文本上拼出错命令。跨 heredoc 剥除区、因而无法在原文中定位的语句维持原策略（不附改写，只给通用提示），保守边界不变。
- **影响**：`git add … && git commit -F - <<'EOF'` 这类组合此前只能人工补 `</dev/null`，现在 Pi 宿主自动回写到 `git add … </dev/null`，Antigravity 从 `reason` 拿到同一段改写；其余规则与豁免口径未动。
- **测试**（`agent-hooks/test_check_command.py`）：新增 `test_heredoc_elsewhere_keeps_repaired_command`，断言 heredoc 正文与定界符在改写后原样保留（315 → 316 项）。红→绿：换回修复前守卫跑该用例报 `KeyError: 'fixed_command'`，修复后通过。
- **验证**：`bash scripts/check.sh` 全项通过（`§11` pytest **381 项**）。
- **版本串**：2.31.1 同步 `SKILL.md` 的 `metadata.version`、`easydev/README.md` 的「当前版本」与脑图 alt、根 `README.md` 技能表、`easydev/assets/easydev-mindmap.svg` 的 `<title>` 与 `EASYDEV` 眉标，以及本段。

## 2.31.0 更新说明（2026-12-14）

移除可选展示与策略元数据 `agents/openai.yaml`（该文件为 Codex 专有的显示元数据与隐式调用策略入口，非必需；移除后 Codex 缺省回退读取 `SKILL.md` 的 `name` / `description`，Pi 与 Antigravity 均直接读取 `SKILL.md` frontmatter），收敛运行时分发文件集为 `SKILL.md`、`references/` 与 `scripts/`；规则正文与双上限未变。

- **下线 `agents/openai.yaml`**：删除 `easydev/agents/openai.yaml` 及 `scripts/sync-manifest.json`、`scripts/smoke-install.sh`、根 `README.md` 与 `easydev/README.md` 中的 `agents/` 分发项。
- **补充开源许可**：新增仓库根目录 Apache-2.0 `LICENSE`，在 `easydev/SKILL.md` frontmatter 补充 `license: Apache-2.0`，并在根 `README.md` 新增许可协议说明。
- **升级说明**：通过 `python3 scripts/install.py --skills --apply` 更新时，安装器会按 `.install-state.json` 自动删除本地未修改的旧 `agents/openai.yaml`（本地修改过的副本仍会保留）。

## 2.30.0 更新说明（2026-12-14）

把“以重复驱动一致性”的门禁改为“入口携带规则、引用只写增量”：删掉分流与工程实践两页对常驻 `AGENTS.md` §5/§6 的复述，并反转两条**强制复制**门禁。规则正文 `53932 B → 51757 B`（`MAX_TOTAL` 54200 → **51900**）；`normal` 并发闭包 `32167 B → 30061 B`（-6.5%）；`full` 并发闭包 `49856 B → 47681 B`（-4.4%）；常驻 `AGENTS.md` `6961 B → 6796 B`（`AGENTS_MAX` 7200 → **6900**）；`SKILL.md` `5393 B → 5279 B`（`EASYDEV_MAX_SIZE` 5500 → **5350**）。

- **引用去重**（`references/engineering.md`、`references/triage.md`）：`engineering.md` `6419 B → 4832 B`，删掉选型阶梯、「精简与边界」、「不得削减」与文档校准四处对 `AGENTS.md` §5 的逐字复述，以及测试默认段对 §6 的复述，只留技能内增量（红绿前置、纯重构基线、性能验证、验证调度与证据、审查反馈、完成边界）；`triage.md` `5535 B → 5077 B`，删掉与入口重复的四行档位表，第二视角信号改为指向入口的四项自问（原两处编号顺序已漂移），高风险边界表、角色与写入者、`normal` 流程与尝试预算原样保留。
- **门禁反转**（`scripts/check.sh` §9）：选型阶梯由“三处逐字同步”改为“只在常驻 `AGENTS.md` 与技能入口 `SKILL.md` 中自包含（后者供 `--skills` 独立安装），`references/*.md` **不得**复述”；删除同例的“`F` 定义两处措辞一致”门禁（`F/M/Q/V` 定义已单归于 `parallel.md`）。红线短语集随规则归位：测试口径（端到端、不 mock 内部、仓库内自动化回归检查）回指 `AGENTS.md` §6，`engineering.md` 只保留实际存在的红线。
- **按场景计量的加载闭包棘轮**（`scripts/check.sh` §10）：新增 `quick` 单写 ≤ 5350 B、`normal` 并发 ≤ 30300 B、`full` 并发 ≤ 47900 B、子代理单次（`roles.md`）≤ 5150 B 四项场景上限与冷路径单页（`clarify`/`debug`/`gate`）≤ 1500 B；`MAX_TOTAL` 降为库存兜底。每个场景取该族最大闭包（normal 自查 ⊂ normal 单写 ⊂ normal 并发；full 并发 + `gate.md` 即 gate 模式），子集不重复设限；另新增“新增引用必须归入某场景或冷路径”回归，防止新文件静默脱离所有棘轮。原先只比“所有文件相加”，等于为一个没有任何任务会加载的闭包设限，而放过真正被读的路径膨胀。
- **常驻下沉**（`agent-rules/base.md`）：§8 的模型与档位上报口径（委派场景才用）下沉回 `easydev`（`environment.md` 已覆盖）；§2 保留 `</dev/null` 首段封闭作为正向提示而不依赖 hook 拦截（后者每轮多一次往返）；§7 只压缩冗余措辞，「仅跨分支」与「在沙箱允许下」两个限定词保留——禁网沙箱下无条件 `fetch` 会直接报错。
- **残余重复收尾**（`references/design.md`、`SKILL.md`、`scripts/check.sh` §9）：`design.md` 实例隔离段的 gate 两处例外整句与 `roles.md` 逐字相同，改为「同节」链接（-69 B）；`SKILL.md` gate 行重抄了 full 行的「高风险或重大外部契约/持久数据影响」边界，改为指向 `gate.md`（-41 B）；§9 的 gate 披露门禁由「三处逐字一致」反转为「`gate.md`＋`roles.md` 披露、`design.md` 不得复述」；排除条件四处经核对各有专职（路由标签／定义／模式排除／用户文档），保留并在注释写明，不再把“同一概念的不同职能”当重复删。`workspace.md` 基线记录与 `parallel.md` 边界核对**不去重**：`quick` 并发路径只读 `parallel.md` 不读 `workspace.md`，重叠部分是该路径的自包含，不是浪费。`quick` 上限改用 `EASYDEV_MAX_SIZE` 单一来源，避免入口体量在 §2 与 §10 各有一个数。
- **子代理自包含**（`references/roles.md`）：开发角色的入口改为「编码与测试底线遵 `AGENTS.md` §5/§6，增量见 `engineering.md`」（+20 B），使 `engineering.md` 不再复述 §5/§6 后，子代理仍能定位测试底线。
- **入口符号解耦**（`easydev/SKILL.md`）：规模判定改为自然语言（≥2 个互斥写模块、≥2 个只读调查面、≥6 个文件），不再与 `parallel.md` 的 `F/M/Q/V` 定义构成双源；`description` 去掉档位名列举（触发词与七类高风险边界保留，避免静默漏触发）。
- **未采纳并说明理由**：把 `review`/`audit` 拆为独立技能（每个技能的 `description` 会常驻于每项目的技能索引，且 `>50%` 任务仍走主流程）；把 `environment.md` 并入 `roles.md`（子代理需自包含 `roles.md`，并发时会每个子代理白吞 2.8 KB）；把 `gate.md` 并入 `full.md`（小众模式会变成热路径负担）；删除 `base.md` §2 管道规则（省约 60 tokens 换每轮一次 hook 拦截往返）。

## 2.29.0 更新说明（2026-12-14）

对照 Ponytail 的低常驻开销与直白纪律，全面削减开发其他仓库时的常驻与技能上下文税，去除跨技术栈摩擦，并补齐双端守卫预筛门禁与开放式/跨栈基准题：常驻 `AGENTS.md` 由 `10,736 B` 降至 **`6,961 B`（-35.2%）**，`agent-rules/antigravity.md` 由 `3,922 B` 降至 **`1,642 B`（-58.1%）**，Antigravity 总常驻开销由 `14,658 B` 降至 **`8,603 B`（-41.3%）**，常驻棘轮 `AGENTS_MAX` 随之由 `11,000` 下调至 **`7,200`**；`easydev` 规则总账 `53932 B ≤ 54200 B`（`SKILL.md` `5393 B ≤ 5500 B`）。

- **常驻规则大幅瘦身与范围划界**（`agent-rules/base.md`、`agent-rules/profiles/default.md`、`agent-rules/antigravity.md`）：移除已被 `check_command.py` / Pi 扩展自动接管的冗长反例教学与宿主专有环境变量细则（保留管道首段封闭/禁放尾段与不假设默认分支叫 `main` 提示），从 `antigravity.md` 剥离 `easydev` 专属并发参数协议；在 §1 增加写前范围划界（盘清目标、调用方、配置、测试与文档，范围外不动），在 §5 吸收「犹豫从简」、删除优先与 `shortcut:` 简化留痕，使日常局部低风险编码仅凭常驻 `AGENTS.md` 即可高质量闭环。
- **技术栈中立与测试边界校准**（`profiles/default.md` §6、`easydev/SKILL.md`、`easydev/references/engineering.md`）：将全局「默认不写单测 + 统一 pytest」改为技术栈中立的「测公开行为与真实边界、不 mock 内部实现（应用层走 CLI/HTTP/UI 端到端，纯库/算法/SDK 直测公开契约）；沿用仓库既有单一 runner（Python 无约定时用 `python3 -m pytest` 裸 `assert`）」，避免在纯函数库/SDK 或非 Python 仓库产生多余壳代码与上下文干扰。
- **收敛 `easydev` 自动触发边界与可读性**（`easydev/SKILL.md`、`references/parallel.md`、`references/engineering.md`、`references/roles.md`）：`SKILL.md` 的 `description` 收窄为跨模块/公共契约变更、七类高风险边界、独立审查/审计、系统设计/计划、复杂排障或并发分片时启用（附英文触发关键词，日常局部低风险编码不自动激活，实现 **0 B 技能正文加载（仅常驻 frontmatter 元数据）**；保留 `--skills` 独立安装与显式点名的 `quick` 自包含）；将 `parallel.md` 中的集合代数表达式改写为直白自然语言文件白名单核对规程（保留「有效行」与隔离端口/数据/输出细则），并对 `engineering.md` 做无损精简（保留「先核覆盖缺口」）为总账留出 268 B 余量。
- **代码库地图按需化与预算减半**（`agent-hooks/codebase_map.py`、`AGENTS.md`、`SKILL.md`、`roles.md`）：默认 `--budget` 由 `4096` 下调至 `2000`，触发条件由“每次开工必跑”收紧为“准备新增函数/组件/模块且未掌握共享目录时跑一次，单点局部改动免跑”。
- **双端守卫预筛与常驻红线门禁**（`agent-hooks/test_check_command.py`、`scripts/check.sh`）：新增 `test_pi_ts_prefilter_covers_all_python_secret_patterns_and_sensitive_dirs`，动态提取 Python 正则分支（数据库连接串 scheme、高熵令牌关键词）与 `_extract_write_texts` 字段集并限定在 TS `writeTexts` 函数体内核对，静态断言 Pi 侧 `enforce-noninteractive.ts` 与 `check_command.py` 100% 对齐；`scripts/check.sh` §9 新增 `AGENTS.md` 核心安全红线短语防漂移检查。
- **基准扩容至 14 题**（`bench/`）：新增 2 道开放式防膨胀题（`open-rate-limit` 考察窗口过期与防单客耗尽配额、`open-todo-cli` 考察最小 CLI 脚本防多层抽象并明示缺参/未知子命令非零退出）与 1 道跨栈 JavaScript ES Module 题（`js-reuse-format` 考察按 `src/money.js` 既有金额格式契约输出且零依赖）；`bench/run_bench.py` 扩展 `is_test_path` 识别 `.test.{js,mjs,ts}` 与 `.spec.{js,mjs,ts}`，`bench/test_bench.py` 在缺少 `node` 时只跳过 `js-reuse-format` 并告警，其余 13 题照跑（整批 skip 会让门禁的基准覆盖静默归零）；`bench/README.md` 同步该口径。

## 2.28.0 更新说明（2026-12-14）

把常驻规则从「长从句堆叠」改成短祈使句，并把 `</dev/null` 治理从「只拦截」推进到「精准豁免 + 报错给可执行改写 + Pi 宿主自动回写」：`AGENTS.md` 13,140 → 10,736 B（**-18.3%**），`AGENTS_MAX` 随之由 13,500 下调至 11,000（余 264 B）。规则正文（`easydev/SKILL.md` + `references/*.md`）未改，`MAX_TOTAL` 保持 54,200。

- **规则精简**（`agent-rules/base.md`、`agent-rules/profiles/default.md`）：`base.md` 8,762 → 6,714 B、`default.md` 4,276 → 3,920 B。`## 0.`–`## 8.` 章节号与全部硬校验短语（选型减量阶梯逐字、`同一问题累计修复 3 次仍未解决`）原样保留；改的是表达方式：§0 的 5 条编号压成一条优先级链 + 一条 skill 约束，§1 的「检查分两阶段」超长从句拆成短分句，§2 的 stdin 说明改成一行正反例（`cmd </dev/null | grep x` 正 / `cmd | grep x </dev/null` 错），§5 合并「直线式代码 / 代码尽量短」与「克制扩展 / 犹豫从简」两对语义重叠条款，§6 的 pytest 入口、风格、存量三条合并为一条，§8 删掉「格赖斯合作原则」框架名与四段展开、改为扁平硬约束。语义只收紧不放宽，两处例外保留（纯重构单次定向对照、按规程巡检的委派代理不设硬超时）。
- **stdin 豁免精确化**（`agent-hooks/check_command.py`）：`_needs_stdin_closure()` 只在能证明「不读 stdin」时豁免——`grep`/`rg`/`sed`/`awk`/`jq` 的位置参数 ≥2 个且**末位**是现存路径（`_has_trailing_path_arg()`；只有 1 个时它是模式，`rg foo.txt` 并不搜 `foo.txt`；跳过带值选项的值与重定向目标（`>`、`2>`、`&>`、`&>>` 共用 `REDIRECT_TOKEN_RE`/`REDIRECT_PREFIX_RE`，否则 `grep foo > /dev/null` 或 `grep foo &> /dev/null` 会把 `/dev/null` 当输入文件、放行一条会挂死的命令；`_unwrap_prefixes`/`_scan_git_commit_diff`/`_check_rm_force`/`_ledger_extend`/`_env_file_arg`/`_printenv_dumps` 同步复用这两条正则，一并修掉 `printenv > /dev/null` / `printenv &> /dev/null` 把重定向目标当变量名的漏判）；`-e`/`-f`/`--regexp`/`--file` 显式给出模式时门槛降为 1 个（含 `-efoo`/`--regexp=foo` 这类紧贴与等号写法，与 `_env_file_arg` 共用 `ATTACHED_PATTERN_RE`））；`git` 的只读查询子命令（`GIT_READ_SUBCMDS`，含 `status`/`diff`/`log`/`show`/`branch`/`rev-parse`/`grep`/`ls-files` 等 19 个，但 `--stdin`、裸 `-` 与 `cat-file --batch` 仍按读 stdin 处理；`shortlog` 不豁免——非 TTY 且不带修订参数时它从 stdin 读 `git log` 输出）；`pytest` 与 `python3 -m pytest`（`-s`/`--capture=no` 除外）；`NO_STDIN_CMDS` 补 `rm`/`unlink`/`pkill`/`pgrep`。此前这几类高频只读命令全被要求补 `</dev/null`（本次开发期自己就撞了 3 次：`sed -n 1,80p bench/README.md`、`git status --short`、`rm -f /tmp/x`），Flash 撞墙后容易形成「一句话结尾一律贴 `</dev/null`」的错误条件反射，反而更容易把重定向贴到管道尾段。
- **报错直接给可执行的改写**（同上）：`stdin.missing` 的 `reason` 里带上把 `</dev/null` 插到管道首段后的**完整命令**（`_close_head_stage()` 只插入一个位置，其余字符含行尾空白与 `&&` 分隔原样保留；语句起点偏移由 `body_stripped` 顺序定位），`stdin.pipe_truncated` 给出删掉尾段重定向后的写法（`_drop_late_stage_redirect()`）。四种重写无法精确落位的形态不改写、只给通用提示：行内注释（会插进注释里）、反引号（`_split_outside_quotes` 不跟踪它）、`\` 续行、尾段已有 `</dev/null`（只加不减会拼出静默空结果的命令）；heredoc 剥体后无法精确定位时同样退回提示。早退时把尾段错位的提示一道写进 `reason`，不同时漏掉两处。
- **Pi 宿主自动回写**（`agent-hooks/pi/enforce-noninteractive.ts`）：`Decision` 增加 `fixed_command` 字段，`--host pi` 时补齐后的 decision 变为 `fix`；扩展读到 `fix` 就把 `event.input.command` 改写成修好的命令并继续执行（Pi 的 `tool_call.input` 可变且改动对实际执行生效），改写失败（拿不到 bash 命令字段）按 fail-closed 阻断。**回写前必须按修好的命令重算一遍**：`stdin` 命中时后面的语句还没评估（早退），不回算就会把 `npm test && git push` 里的 `git.push` 确认、`npm test && cat ~/.ssh/id_ed25519` 的凭据确认一并吞掉，变成零确认执行；现在逐处补齐（每轮重算，上限 8 轮），只有“除补齐重定向外无其它判定”才自动生效，否则交回那份判定。Antigravity 侧只能拦截，仍从 `reason` 拿到同一段改写文本。
- **棘轮收紧**（`scripts/check.sh` §10）：`AGENTS_MAX` 13,500 → 11,000，注释记录实测 10,736 与余量；单项校验循环不变（根 `AGENTS.md`、每份 `--compose` 合成体、其余 always_on 附加规则 `antigravity.md` 3,922 B）。
- **分词修正**（`check_command.py` 的 `_tokenize`）：未加引号的 `$(...)` / 反引号在分词前折叠成 `$(_)` 占位。此前 `shlex.split` 会把 `f=$(ls -t x | head -1)` 拆成 `['f=$(ls', '-t', …]`，紧随的 `-t` 被 `_unwrap_prefixes` 当成命令名并触发 `stdin.missing`（`F=$(git status --short)` 同理报 `status`），于是带空格或管道的命令替换赋值一律误拦。占位保留 `$`，`rm -rf $(...)` 仍命中 `RM_EXPANSION_RE`，替换内的命令仍走 `_iter_substitutions` 递归检查，安全边界不降级。引号内不折叠（单引号里不发生替换，双引号里的替换已被 shlex 当一个 token）：否则 `python3 -c 'x = "$(.env)"'` 的 `.env` 字面量会从参数级检查里消失，Pi 补 `</dev/null` 后零确认放行；扫描 `$()` 括号深度时同样跳过内部引号，`x=$(echo ')')` 不会被截错。代价：未加引号的替换内文本对参数级的 `.env` 字面量检查不可见（`ENV_FILE_RE` 末尾锚定，本来也匹配不到替换内文本）。
- **测试**（`agent-hooks/test_check_command.py`）：244 → 313 条。新增覆盖：只读命令与带路径参数的搜索工具不再要求封闭（13 + 7 例）、真正读 stdin 的形态（`rg`/`grep` 无路径、`git --stdin`、`git cat-file --batch`、`pytest -s`、`awk -f 脚本`、`rg -g '*.py' src`）仍拦截、`fixed_command` 与 `reason` 中的改写文本（6 例，含多语句、多处同时缺封闭与管道）、`--host pi` 回写 `fix`、后续 `force_ask` 不被吞（`git push`/`rm -rf ~`/`cat ~/.ssh/…`）、内层片段（`bash -c '…'`、`(…)`）与四种不可重写形态不附 `fixed_command`、赋值里的命令替换（`f=$(ls -t x | head -1)`、`F=`git status``` 等 5 例）不再被当成命令，且替换内的 `rm -rf`/`curl` 仍递归命中、重定向目标不算输入路径（`grep foo > /dev/null`、`&>`/`&>>` 同形及 6 处守卫跳过合并输出重定向）、`git shortlog` 与 `pytest --capture=no` 仍要求封闭、引号内替换不折叠（`python3 -c 'x = "$(.env)"'` 仍报 `credential.inline_code`）、显式 `-e`/`-f`/`-efoo`/`--regexp=foo` 模式时门槛降为 1 个。
- **版本串与脑图**：2.28.0 同步 `SKILL.md` 的 `metadata.version`、`easydev/README.md` 的「当前版本」与脑图 alt、根 `README.md` 技能表、`easydev/assets/easydev-mindmap.svg` 的 `<title>` 与 `EASYDEV` 眉标，以及本段。
- **验证**：`bash scripts/check.sh` 11 项门禁通过（含 §9 逐字红线与阶梯、§10 三处棘轮、§11 的 367 项 pytest），`bash scripts/smoke-install.sh` 通过。
- **未验证项**：改前/改后基准只拿到改前那一批——本次会话里 `scripts/install.py --all --apply` 写宿主配置被沙箱拒绝（`PermissionError: Operation not permitted` 建 `~/.config/agent-rules/.backups/…`），未绕过，改后同基线对比需在可写宿主目录的会话里补跑（`.venv/bin/python bench/run_bench.py --label after --model <flash> --runs 3 --out /tmp/rules-bench.jsonl --agent 'pi -p {prompt}'`）。改前 33 次运行的记录里，子会话的 `bash` 全部因 `sandbox-exec: sandbox_apply: Operation not permitted` 跑不起来，那份基线只反映“读文件 + 改文件”的静态解题能力，`</dev/null` 摩擦与 `seconds` 都不在其中；摩擦下降目前只有开发期自己撞的 3 次 deny（`sed -n 1,80p …`、`git status --short`、`rm -f …`，新规则下均不再拦）这类定性证据。`pytest -s`、`rm -i`、`git config -e` 这类会读终端/开编辑器的形态只做了部分收口（前者已拦，后两者靠交互式命令与编辑器拦截，未单独判）。

## 2.27.0 更新说明（2026-12-14）

把「减法」写进三处产物与返回口径：设计产物要交代复用清单与被排除的扩展项，审查发现要交代**不修后果**并给一行可加总的精简量，审查角色返回同步该行；瘦身审计补 `shortcut:` 缺触发条件的可扫描判定。同时修正离线基准的量具（src/test 分列、gzip 防 golf、`seconds` 入汇总、`--capture-stdout` 只落盘不断言），并给每轮都进上下文的 `AGENTS.md` 单设 13,500 B 棘轮。规则正文 53939 → 54165 B（+226 B：`design.md` +66、`review.md` +167、`roles.md` +73、`engineering.md` -68、`full.md` -12、`SKILL.md` 持平；新增条款 336 B，由 110 B 同句无损压缩抵消后净增 226 B），距原上限 `54000` 差 165 B，故总账棘轮 `MAX_TOTAL` 由 `54000` 上调为 `54200`（对 54200 余 35 B）。

- **设计产物交代复用与排除**（`easydev/references/design.md`）：`design.md` 最低内容在「一句话摘要」后加「复用清单（既有实现与路径）与被排除的扩展项（理由）」。设计阶段最贵的错误是重复造已存在的实现、或悄悄砍掉本该保留的扩展项，事后只能从 diff 反推；写进冻结产物才进施工闸与设计审查的覆盖面。
- **审查发现交代不修后果 + 精简汇总**（`easydev/references/review.md` §6）：「确定发现」的四段由「位置、场景与影响、证据、修复与验证」改为「位置、场景与**不修后果**、证据、修复与验证」——不写后果会被读成「可以拖着」，写清后果才有定级依据；同时新增「**精简汇总**：正文末尾固定一行 `精简：约可净减 N 行`（无则 `0`）」，把散在各条 `[建议]` 里的可净减量收敛成一个可加总、可跨轮对比的数字。
- **瘦身审计的可扫描口径**（`easydev/references/review.md` §2）：`audit lean` / `review lean` 的「已标 `shortcut:` 上限与触发条件的简化按决策处理」后补「缺触发条件的 `shortcut:` 记 no-trigger（`shortcut:[^,，]*$` 可扫描）」——只有上限、没有触发条件的 `shortcut:` 无法判断何时该升级，按普通缺陷审；该正则一行 `rg` 即可盘点，模式已含全角逗号，不必另靠说明文字约束。
- **审查角色返回同步**（`easydev/references/roles.md`）：审查角色「**返回**」在「待验证风险」前插入「报告末尾一行 `精简：约可净减 N 行`（无则 `0`）」，使只加载 `roles.md` 的 `normal` 定向审查也拿得到该行；同处字段名同步为「场景与不修后果」，与 `review.md` §6 保持同一份报告契约。
- **基准量具修正**（`bench/run_bench.py`、`bench/README.md`、`bench/test_bench.py`）：(1) 新增行数按路径分列 `added_src` / `added_test`（`tests`/`test`/`__tests__` 目录、`test_` 前缀、`_test.py` 后缀与 `conftest.py` 计 test），此前测试行数混进 `added`，会把「顺手补了多少测试」误读成规则导致的实现膨胀；(2) 新增 `added_bytes` / `added_gzip`（**src** 新增行的 utf-8 字节与 `zlib.compress(..., 9)` 体积，空文本记 0；按 hunk 解析、逐行去掉 diff 的 `+` 前缀并补回行尾换行，因此与源码字节数可比，源码里以 `++` 开头的行也不会被当成文件头丢掉），压成一行但读不懂的实现能骗过行数，gzip 体积会把它露出来；(3) `seconds` 进入汇总（`median_seconds`），用来看规则改动是否拖慢 Agent；(4) 新增 `--capture-stdout`：把 Agent 输出（含 stderr）落到 `--out` 同目录 `stdout/<label>-<task>-<批次时间戳>-<pid>-<运行序号>.log`（文件名的 label 会清洗成 `[A-Za-z0-9._-]` 并加 pid，避免带 `/` 的 label 建不出文件、同秒重跑互相覆盖；记录与汇总表仍用原 label），只落盘不断言、不混进汇总输出，缺 `--out` 直接拒绝。`numstat` 与 `-U0` 都带 `--no-renames` + `core.quotePath=false`：重命名按「新增+删除」计，中文路径不被转义，否则 test/src 判定与 pathspec 匹配会失准而静默丢掉 `added_bytes`；二进制条目不进 `-U0` 的 pathspec。汇总表头扩为 `label/task/passed/errors/median_added/median_src/median_test/median_gzip/median_seconds`，各 median 统一只统计 `agent_exit == 0` 且该键为有限数值的样本；≥2 个 `label` 时表后多一行 `对比 <label>/<基线>`，基线取首个有干净 `added_src` 样本的 label（缺该字段的旧记录跳过），基线 0 且新增 >0 的题另在行尾计入 `（另有 N 题基线 0 且新增 >0）`，全部可比题基线为 0 时该行仍输出（比值列 `-`）；行尾再并列 `通过 基线/总数→本组/总数`（与汇总表同口径、按全部运行记录求和），任一 task 的**通过率**低于基线时紧跟 `（通过下降 N 题）`；逐题回归按通过率比较（交叉相乘 `other_passed × base_total < base_passed × other_total`，两边都有运行才比），`--runs` 不等的快速试跑（如 3/3 对 1/1）不会误报通过下降。`bench/test_bench.py` 新增 3 条用例（src/test 分列与 `added_bytes` 口径、`--label feat/v2` 落盘与 label 清洗、全零基线仍输出对比行），另 2 条覆盖对比行并列通过率、通过率下降标注与 `--runs` 不等的通过率比较（测试函数 11 → 16）；汇总表扩为五个 `median_*` 列（`median_src`/`median_test`/`median_gzip`/`median_seconds` 为新列），对比行新增通过率字段与零基线退化计数。
- **常驻规则单设棘轮**（`scripts/check.sh` §10）：新增 `AGENTS_MAX=13500`，合成体逐个校验而非相加后一次比对：根 `AGENTS.md`（当前 13,140 B）、`install.py --compose --profile <name>` 的真实输出（含 GENERATED 头部，循环里逐份 profile 各跑一次；当前 `default` 合成 13,140 B）、`agent-rules/*.md` 中除 `base.md` 外的 always_on 附加规则（当前 `antigravity.md` 3,922 B），每项均须 ≤ 13,500 B，超限 echo 各项实测值与上限后 `exit 1`；compose 失败（`set -o pipefail`）时报可读错误并退出。此前 §10 只管 `SKILL.md` + `references/*.md`，而 `AGENTS.md` 每轮都进上下文、且由 `agent-rules/` 合成——两边都记数才能拦住「规则正文瘦了、常驻规则胖了」的静默漂移。
- **扩容理由**：本轮新增的是减法义务（复用清单、不修后果、精简行、no-trigger 扫描口径），已先做 110 B 同句无损压缩（`engineering.md` -68、`review.md` -18、`design.md` -12、`full.md` -12，`roles.md` 与 `SKILL.md` 无可删冗词），距 54,000 差 165 B。为凑数字删 `review.md` §4 的「❌ 反例」会直接削弱审查质量，取舍不成立，故按 2.25.0 先例显式扩容并记录理由；下次新增仍须先删减再扩容。
- **版本串与脑图**：2.27.0 同步 `SKILL.md` 的 `metadata.version`、`easydev/README.md` 的「当前版本」与脑图 alt、根 `README.md` 技能表、`easydev/assets/easydev-mindmap.svg` 的 `<title>` 与 `EASYDEV` 眉标（规则总账文案改为 `规则总账 ≤ 54200 B`），以及本段。
- **验证**：`bash scripts/check.sh` 的 11 项门禁通过（含 §3 版本串、§4 链接与锚点、§9 逐字红线与阶梯、§10 三处棘轮、§11 的 297 项 pytest），`bash scripts/smoke-install.sh` 通过。
- **未验证项**：真实会话 A/B 与「改前」基线未跑——三处减法义务是否真让设计/审查输出复用清单与 `精简：` 行、`no-trigger` 正则在实际代码里扫出多少条，都要在有模型配额的会话里按 `bench/run_bench.py` 改前/改后各跑一轮才看得出来；量具的四项修正只改测量口径，未回测同一批样本的前后可比性。`AGENTS.md` 与合成体（`--compose --profile default`）各距 `AGENTS_MAX` 余 360 B、附加规则 `antigravity.md` 余 9,578 B，总账对 `54200` 余 35 B，下一次新增仍须先删减。

## 2.26.0 更新说明（2026-12-13）

按**加载路径**而非主题重新切分规则文件：`workflow.md`（12.4 KB 巨石，`normal` 要陪读 60%–89% 无关内容）拆为 `triage.md` / `full.md` / `gate.md`，`environment.md` 只留模型配置、宿主能力与产物目录拆入 `workspace.md`，`design.md` 的选项式澄清与深度追问拆入 `clarify.md`，`engineering.md` 的排障/重构/项目验证拆入 `debug.md`；入口 `SKILL.md` 删去与正文重复的「按需加载」清单，补回原先只能从该清单进入的 `review.md`/`debug.md` 路由。**功能与安全红线未删减**，只改变各文件承载范围与链接指向。单次任务实际加载量：`normal` 36509 → 25060 B（**-31.4%**，工作区无脏改动、不触发基线快照时免读 `workspace.md`；任务涉已有未提交改动而读 `workspace.md#基线与敏感快照` 时为 28392 B / **-22.2%**）、`gate` 38009 → 26916 B（**-29.2%**）、`full` 49339 → 42476 B（-13.9%）、`quick` 5284 → 4871 B（-7.8%）；规则正文总量 53594 → 53939 B（+345 B，全部来自拆分后的标题与互链），`SKILL.md` 4871 B ≤ `5500`、总账 53939 B ≤ `54000`（双上限未调整）。

- **文件粒度按需**（`easydev/references/`，新增 `triage.md`、`full.md`、`gate.md`、`clarify.md`、`workspace.md`、`debug.md`，删除 `workflow.md`）：此前虽有 `#anchor` 链接，读取工具按整文件加载，锚点按需在文件边界处失效；现在每页对应一条真实加载路径——`triage.md` = 分流判定 + 七类高风险边界 + 角色与写入者 + `normal` 流程 + 尝试预算（`normal` 只读本页即够，不再陪读 `full`/`gate` 编排与账本），`full.md` = `full` 编排 + 两本账与阶段增量上限 + 账本与交接 + 审查与修复 + 停止升降级 + 报告，`gate.md` = 设计审查闸与待终审态；写入者选择（①自查/②主代理写/③委派 `developer`）随之从 `full 编排` 移到 `triage.md#角色与写入者`——`normal` 每次都要用它，留在 `full.md` 会让 `normal` 为一行规则加载整页 `full` 编排。`environment.md` 保留模型配置与分派生效核对（每次委派必读），宿主能力降级/基线快照/任务目录/分支收尾移入 `workspace.md`（仅相关阶段读）。反方向的重复仍保留：被单独加载的文件必须能自证（如各文件对 `gate` 两处例外的披露），跨文件的 1 行指针反而比重复更贵。
- **入口瘦身**（`easydev/SKILL.md`）：删去底部 594 B 的「按需加载」索引（正文已逐个链接），改在入口直接给出 `design`/`plan` → 设计、`review`/`audit` → 审查规程、`debug` → 根因排障 的路由；本次不动 `quick 执行核心`（它是 `quick` 唯一加载页，压它会把成本推给每个任务）。
- **运行时输出瘦身**（`easydev/scripts/ledger.py`）：`init`/`bump`/`extend`/`status` 默认只回单行摘要（`task`、`counters`、`caps`、`remaining` 含 `stage_review` 与逐问题余量、`events` 条数，约 150 B），加 `--verbose` 才输出全量账本与事件历史。此前每次 `bump` 都 `indent=2` 打印整个 `ledger.json`，一个 `full` 任务十几次调用把持续增长的事件数组反复灌回主代理上下文。账本落盘格式不变（仍为可读的缩进 JSON），`status` 的顶层 `remaining` 键保持兼容。
- **门禁**（`scripts/check.sh`）：§4 的 Markdown 链接与 Slug 锚点精确检查天然覆盖拆分（任一失效锚点即失败）；§9 的尝试预算提取源由 `workflow.md` 改为 `triage.md`、`gate` 两处例外的核对文件改为 `gate.md`、`gate` 排除条件核对改为 `gate.md` + `triage.md`；选型减量阶梯逐字三处同步、红线短语表与派发重试单源检查保持不变。
- **独立审查修复**（对照独立 `reviewer` 定向审查）：`easydev/README.md` 矩阵里的内联锚点 `engineering.md#根因排障` 改指 `debug.md#根因排障`（该处用反引号内联，§4 的 Markdown 链检查不覆盖，属拆分后未改使用方）；`triage.md` `normal` 第 1 条的「基线」补挂 `workspace.md#基线与敏感快照`——拆分前这是每个非 `quick` 任务的必读页，移到 `workspace.md` 后需要显式触发点，否则 `.env` 一类的敏感快照红线在 `normal` 默认加载路径上不再被触发；`ledger.py status --verbose` 改为默认输出的超集（同时给 `remaining` 与全量事件历史，并恢复旧 `{"ledger", "remaining"}` 形状），补 1 条 pytest 回归（`scripts/test_ledger.py` 9 → 10 项）。审查另提两条未采纳项：`workspace.md` 的 `0700`/`0600` 无自动门禁（拆分前同样没有，非本次回归）、`clarify.md` 的深度追问需二次加载判据（1 跳、文件很小）。
- **有意不做的三项**：(1) 让 `scripts/install.py` 按是否已装 `AGENTS.md` 条件拼装「只留增量、底线引用全局规则」——省约 3.7 KB 却引入两份运行时产物与版本偏斜，且会破坏 `--skills` 独立安装下的自包含（这正是 `engineering.md` 保留全文兜底的原因）；(2) 安装期按宿主过滤 `environment.md`/`roles.md` 的宿主映射——省几百字节，代价是规则正文不再可移植、排障时看不到另一宿主口径；(3) 把 `check.sh` 红线门禁从「多文件逐字重复」全面改为「单源存在性」——重复只在**同一加载路径**里才是浪费，跨文件重复是自包含的代价，只改了因拆分而真实搬迁的三处。
- **验证**：`bash scripts/check.sh`（11 项门禁，含 293 项 pytest）与 `bash scripts/smoke-install.sh` 通过；`scripts/test_install.py` 的合并安装用例改用现存文件 `references/triage.md`。`easydev/README.md` 的 L1/L2 分层、路径×加载矩阵与规则索引同步为 12 个引用文件。
- **未验证项**：各路径加载量是按「读整文件」估算的字节数，未做真实会话 A/B（宿主需先 `install.py --all --apply` 同步新规则）；12 个文件比 7 个多 5 次「选错文件再补读」的可能，若实测出现误读，应在 `SKILL.md` 路由句上补锚点而不是重新合并文件。总账余量仅 61 B，下次新增条款仍须先删减或明确扩容。

## 2.25.0 更新说明（2026-12-13）

对照 ponytail v5 的「最少必要代码」实践补四类工程抓手：开工前的代码库地图、让减量阶梯直达开发/审查子代理、允许一句话劝退并给刻意简化留标准锚点、可量化的瘦身审计与多文件基准题。规则正文总量 52357 → 53594 B（`SKILL.md` **-215 B 至 5284 B**（无损压缩）、`engineering.md` +337 B、`roles.md` +460 B、`review.md` +655 B，净增 1237 B）；`SKILL.md` 上限维持 `5500`（余 216 B），总账棘轮 `MAX_TOTAL` 由 `52500` 上调为 `54000`（同步 `easydev/README.md` 与 `easydev/assets/easydev-mindmap.svg`）。2.24.0 收尾余额仅 143 B，已无法在不删安全条款的前提下容纳新条款，故明确扩容并记录理由；全局 `agent-rules/profiles/default.md` §5 同步「更简等价方案先一句话提示」并重新合成 `AGENTS.md`（规则正文之外，不占双上限）。

- **代码库地图**（`agent-hooks/codebase_map.py`，新增）：只读、零依赖；`git ls-files`（`-c core.quotepath=false` 保留中文路径，含未跟踪未忽略文件；根在仓库内即可用，子目录下路径相对 cwd 且 `.gitignore` 仍生效）或限深遍历取源文件，跳过依赖/构建/测试/生成文件、根外软链与控制字符路径（保留空格等合法路径），按字节预算（默认 4096，`--budget` 可调）优先共享目录（util/lib/service 等），每个目录一行列出顶层 `def`/`class`/`export` 等符号。经 `scripts/sync-manifest.json` 的 `rules.shared` 部署到 `~/.config/agent-hooks/codebase_map.py`；`SKILL.md#开始工作` 与 `roles.md#开发角色` 各写一行开工调用（含 `</dev/null` 与「不可用则 `git ls-files` + `rg`」回退），不注入会话上下文，避免每次会话固定 token 税。
- **开发角色减量直达**（`roles.md#开发角色`）：内联一行 §5 阶梯（不做 → 复用已有 → 标准库/平台 → 已装依赖 → 一眼能懂的直接写法，与权威单源逐字一致并纳入红线门禁），未读全局 `AGENTS.md` 的写片也有约束；`engineering.md` 增「删除优于新增」与「用户需求有明显更简等价方案时先一句话提示并按其选择执行，不擅自缩减明确需求」，全局 `agent-rules/profiles/default.md` §5 同口径并发散到 `AGENTS.md`，只提示、不越权替用户砍需求。
- **刻意简化留痕**（`engineering.md`、`roles.md#审查角色`、`review.md`）：省略缓存/分片/并发等能力时留中性注释 `shortcut: <当前上限>, <升级触发条件>`，`rg -n 'shortcut:'` 即可盘点，不新增命令；带触发条件的简化按决策而非缺陷审，触发条件满足才升级为缺陷；精简 `[建议]` 附「约可净减 N 行」。
- **瘦身审计**（`review.md#2-审查类型与全仓审计` 新增小节）：`audit lean` / `review lean` 显式启用，只读、安全与正确性优先不变，本专档允许翻历史债；四类清单（死代码与未使用导出/配置、单实现接口与只转发封装、手写标准库或平台能力、可合并近似实现）逐条给位置、替换依据与可净减行数并按体量排序；无替换证据的删除只记待验证。
- **基准扩容**（`bench/`）：8 → 11 题，新增 `reuse-money-across-modules`（跨模块复用货币格式，负号位置与千分位是判别点）、`reuse-email-rule`（新模块沿用注册邮箱规则，`a@b`/缺 TLD 是判别点）、`overbuilt-config`（只加缓存与一次重试：缓存不缓存失败、失败重试一次、不新增依赖）；`bench/test_bench.py` 题数断言同步为 11，`bench/README.md` 同步题数与任务表。
- **门禁**（`scripts/check.sh`）：§2 维持 `5500`、§10 改为 `54000`；§9 红线补 `codebase_map.py`、`shortcut:`、`约可净减 N 行`、`瘦身审计`、`一眼能懂的直接写法` 等防漂移短语；§11 纳入 `agent-hooks/test_codebase_map.py`。
- **审计修复**（对照独立审计）：`codebase_map.py` 修中文路径被 `core.quotepath` 转义丢弃、Monorepo 子目录误退遍历丢 `.gitignore`、含空格路径被白名单误杀、尾斜杠深度偏差；`roles.md` 阶梯收敛回权威五步并补「不可用则」回退；`overbuilt-config` 的隐藏检查改用真实文件与 `Path.read_text` 注入，不再误杀 `Path(path)`/`str(path)` 规范化缓存键，prompt 明示「失败不缓存」；`test_large_tree` 只断言早停前有输出且耗时受限；隐藏检查按 `resolve()` 比较软链路径，`codebase_map.py` 在子树全被忽略时不再回退遍历。`SKILL.md` 无损压缩（重复链接、重复条件句、按需加载表改列表、约束句合并），压缩后 5284 B，低于 2.24.0 的 5499 B。
- **验证**：`bash scripts/check.sh` 全部 11 项门禁通过（`SKILL.md 5284 ≤ 5500 B`、总账 `53594 ≤ 54000 B`、292 项测试通过）；`bash scripts/smoke-install.sh` 通过。代码库地图在本仓库实测 0.08 秒；`agent-hooks/test_codebase_map.py` 覆盖符号提取、跳过依赖/测试/夹具、字节预算与共享目录优先、非 git 目录回退、未跟踪未忽略文件、中文与含空格路径、子目录 `.gitignore`、全忽略子树不回退、根外软链不读取、尾斜杠根、大目录时限与预算过小诊断；`scripts/test_install.py` 新增「共享 hook 已部署」与「篡改 `codebase_map.py` 后 `--check` 报 DIFF」两项。新增三题分别以 noop 与参考解单向核对（`0/1` vs `1/1`），随 `bench/test_bench.py` 全量 11 题回归。
- **未验证项**：ponytail 式 SessionStart 自动注入未实现：它需要宿主扩展与每会话固定 token 预算，本轮改为规则触发的按需执行，复用命中率提升幅度无真实会话 A/B 数据。3～5 轮多轮 A/B 未跑：需先 `install.py --all --apply` 把新规则同步到宿主且有真实模型配额，本轮宿主仍是旧版。`codebase_map.py` 用正则提取，漏嵌套/动态定义；极大仓在总时限内可能只覆盖部分目录。`SKILL.md` 余 216 B、总账余 406 B，下一次增长仍须先删减或明确扩容。

## 2.24.0 更新说明（2026-12-13）

将选型减量阶梯收敛为规范句式写入全局 `AGENTS.md` §5，并在 `SKILL.md` 与 `engineering.md` 逐字同步（兼顾 `quick` 只读本页与 `--skills --apply` 独立安装），给 `normal`/`full` 审查统一补「临界值与精简」检查，并新增 8 题离线规则效果基准（`bench/`）。规则正文总量 50740 → 52357 B（`SKILL.md` +517 B 至 5499 B、`engineering.md` +735 B、`roles.md` +289 B、`review.md` +76 B，净增 1617 B）；将 `SKILL.md` 上限 `EASYDEV_MAX_SIZE` 由 `5000` 上调为 `5500`、总账棘轮 `MAX_TOTAL` 由 `50800` 上调为 `52500`（理由是逐字同步的规范阶梯与新增限定需要真实字节，压缩既有安全与测试条款的代价更高；同步 `easydev/README.md` 与 `easydev/assets/easydev-mindmap.svg`）。

- **全局代码规范与多入口同字同步**（`agent-rules/profiles/default.md` §5/§6 → 重新合成 `AGENTS.md`）：§5 新增「最小完整改动」（不做无人要求的 → 复用仓库已有实现与模式 → 标准库/平台能力 → 已装依赖（不为少写几行引新依赖）→ 一眼能懂的直接写法（以理解与修改成本衡最小代码）；调用方、导出、配置与既有测试一次改齐；搬动/合并保留校验与错误处理；等量取边界正确者）与「模糊需求先交最小版」（低代价开放式需求先交核心版并末尾列省略项，高代价歧义仍按 §1 确认），并在不减清单补「可访问性」；§6 保留端到端与禁 mock 底线，补「涉及解析、金额、安全或防数据丢失的非平凡逻辑须留至少 1 个仓库内自动化回归检查（已有覆盖该行为者免增）」。`easydev/SKILL.md` 与 `easydev/references/engineering.md` 逐字同步上述规范阶梯，并在各自入口内联「单次内联/≥2 处真实复用、禁未要求抽象/配置/兼容、仅系统边界防错、低代价模糊需求先交最小版、高代价歧义先确认」与「仓库内自动化回归检查」口径；`engineering.md` 补齐「搬动或合并的代码保留原有校验与错误处理」「体量相当时取边界情况正确者」与「不手改生成文件，改源头后重新生成」，使 `--skills` 独立安装不再缺条；`SKILL.md` 的条件补读锚点由 `engineering.md#测试硬约束与选择` 改为 `#验证调度与证据`（涉性能声明/未知外部能力）。`easydev/references/roles.md`（开发角色）、`easydev/README.md`、`README.md`（统一 `.venv/bin/python bench/run_bench.py` 示例）与 `easydev/tests/README.md` 同步更新；`easydev/assets/easydev-mindmap.svg` 同步版本号、双上限、测试层级文案并去掉字面反引号。
- **审查清单单源补强**（`easydev/references/roles.md`、`easydev/references/review.md`）：在 `roles.md` 审查角色基线单源定义临界值核对（按代码规则核 0、负值、limit 与 limit±1）及精简检查（次于正确/安全/可靠、不翻历史债，核新增 helper/封装/配置/依赖能否删或换已有/标准库/已装依赖，非缺陷记 `[建议]`），`review.md` 补链接引用，使 `normal` 与 `full`/`audit` 一致生效；`[建议]` 通道统一为「无失败路径或精简建议」。
- **离线规则效果基准**（`bench/`）：新增 `bench/run_bench.py`、`bench/README.md`、`bench/test_bench.py` 与 8 题隐藏断言任务（`reuse-slug`、`stdlib-csv`、`cache-no-dep`、`rename-reaches-callers`、`safe-path`、`sql-param`、`page-limit`、`save-no-loss`）。启动先做 `python -I -B -c "import pytest"` 预检再执行 `install.py --all --check`（以 `个目标与清单不一致` 区分规则漂移、无宿主与脚本执行异常并提示 `--skip-sync-check`），`rule_sha256` 同时哈希 `AGENTS.md` 与 `easydev/` 规则正文并记 `sync_checked` 与 `model`（来自 `--model`）；`load_records` 校验 `label`/`task` 字符串类型并对非 UTF-8 残行容错；`check()` 在 Agent 退出后才把 `check.py` 复制到工作区外的独立临时目录（运行期间不存在该副本，即使从 `.git` 指针拿到 harness 路径也读不到断言）并以该目录为 `--rootdir`（pytest 会把参数的父目录链当作收集路径，从仓库路径上溯时沙箱下 `PermissionError` 退出码 4，判定会全部失效），再用 `python -I -B` 把 `workdir` 追加至 `sys.path` 末尾（避免工作区 `xml.py`/`readline.py` 劫持惰性标准库导入），配合 `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`、`pytest -c os.devnull --noconftest` 与清理 `PYTEST_ADDOPTS`/`PYTEST_PLUGINS` 隔离测试，并区分「断言失败（退出码 1）」与「检查自身异常/超时」，后者在 stderr 报 `隐藏检查执行异常` 而不是静默计为未通过；`git` 元数据用 `--separate-git-dir` 外置到工作区临时目录、仓库内只留 `.git` 指针，配 `GIT_CONFIG_GLOBAL`/`GIT_CONFIG_SYSTEM` 与 `core.hooksPath` 隔离用户配置并清理残留 `index.lock`；Agent 进程组在 `finally` 经 `stop_group` 回收（SIGTERM 后按组存活轮询最多 5s，`shell=True` 下 /bin/sh 先退出也不漏派生进程；仍存活或二次 Ctrl+C 则 SIGKILL 再 wait），`{prompt}` 禁套引号、`--tasks ""` 拒绝、`passed` 用 `is True` 判定、`median_added` 过滤非有限值，同 `label` 混入多组 `rule_sha256` 时告警；任务侧补强：`save-no-loss` 注入写盘失败（`os.replace`/`os.rename`、`Path.replace`/`Path.rename`、`from os import replace` 三处绑定同时 mock——Python 3.9 的 pathlib 在导入时就绑定 `os.*`，模块级 from-import 又另存一份，漏一处都会误杀合法实现）、`sql-param` 增双引号载荷与含单引号合法邮箱、`safe-path` 增同级前缀目录/目录软链/`.`/空串/合法子目录、`page-limit` 增负值与默认参数、`stdlib-csv` 增字段内换行与转义引号、`cache-no-dep` 改按依赖行比较，并修正 `rename-reaches-callers` 参考解负数金额格式（`-¥0.05`）。
- **门禁**（`scripts/check.sh`）：§1 行尾空白检查改用 `git grep --untracked` 覆盖未跟踪新文件；§2 `EASYDEV_MAX_SIZE` 调至 `5500`；§4/§5 覆盖 `bench/README.md` 的链接锚点与 bash 块；§9 强制 `AGENTS.md`、`SKILL.md` 与 `engineering.md` 规范阶梯逐字相等，并把 `仅系统边界防错`/`≥2 处真实复用`/`低代价模糊需求`/`防数据丢失`/`不手改生成文件` 等子条款纳入红线；§10 `MAX_TOTAL` 调至 `52500`，校验脑图两处与 `easydev/README.md` 上限，并把 CHANGELOG 记录检查改为「全文按数字边界固定串匹配当前双上限」（原按最新版本段 `grep -c` 会在同行写两数时误报、重复数字时漏检，且下次不扩容的常规发版会因本段无数字自锁）；§11 纳入 `bench/test_bench.py` 并加 `PYTHONDONTWRITEBYTECODE=1`。
- **验证**：`bash scripts/check.sh` 全部 11 项门禁通过（`SKILL.md 5499 ≤ 5500 B`、总账 `52357 ≤ 52500 B`、280 项测试全通过）；`bench/test_bench.py` 另验 8 题初始代码全失败、参考解全通过、诱饵模块、「删掉被测模块触发执行异常」与「`Path.replace` 惯用实现不被误杀」两个分支，并核 `.git` 指针指向的 harness 目录在 Agent 运行期间不含 `check.py`；6 种绕过写法（非原子写、双引号拼接、`startswith` 前缀判定、缺负值校验、逗号切分、新增依赖）实测均被拒；`shell=True` 下忽略 SIGTERM 的派生进程（/bin/sh 先退出）也会在超期后被 SIGKILL，二次 Ctrl+C 同样走强杀路径且无残留进程；真实 Agent 改前/改后对比已跑一轮（8 题 ×1 次，`pi -p --no-session`）：两侧均 8/8 通过，新增行数中位数 6.5 → 5；改后侧 `safe-path`/`stdlib-csv` 记录到 2 个变更文件（改前均 1 个）、新增行数偏高，与新增的「非平凡逻辑留回归检查」条款方向一致，但单样本方差大，不作优劣结论。宿主 `~/.pi/agent/AGENTS.md` 是指向 `~/.config/agent-rules/AGENTS.md` 的符号链接且该路径写入被沙箱拒绝，改后侧改用 `--agent-dir` 独立目录装载新规则与新技能，宿主规则未被改动。

## 2.23.0 更新说明（2026-12-09）

对照全局 `AGENTS.md` 收敛冲突与歧义，并让 `normal` 转 `full` 的已用轮次可落盘。规则正文总量 50989 → 50740 B，棘轮 `MAX_TOTAL` 由 `51000` 收紧为 `50800`（同步脑图）。

- **授权范围**（`SKILL.md`）：「授权跨阶段有效」改为「授权在同一任务各阶段有效，换无关任务须重取」，与全局 §1 一致，并纳入红线门禁。
- **测试层级**：全局 `agent-rules/profiles/default.md` §6 增加「`quick` 与局部改动可按仓库约定与失败风险自判测试层级（补单测须说明理由）」并重新合成 `AGENTS.md`，技能与全局不再互相矛盾；`quick` 核心保留「不用 mock 隔离内部」，`README`/脑图描述同步；`engineering.md` 底线拆为「测试层级按 §6、安全与授权不让渡」。
- **写入者作用域**：`SKILL.md` 首句改为「`quick` 单写由主代理；`normal`/`full` 写入者见 workflow」；`normal` 单写显式引用「角色与写入者」；`README` 两处旧口径与模型配置同步。
- **模型核实范围**：`SKILL.md`/`environment.md` 由「除无委派 quick/gate/只读路径外」改为「除 `gate` 外，凡触发委派（含只读片与审查）」；`environment.md` 补 `quick` 单写不委派、角色模型经 `subagent.model` 传入、Pi 无 `designer` 时用 `delegate` 承载。
- **派发重试单源**：`environment.md` 定义「超时/限流重试 1 次；派发失败与宿主熔断零重试」，`parallel.md` 改为链接；`workflow.md` 删去「工具连重连 >2 次」，计数口径改为「以 `ledger.py` 为准，normal 升级时 `init` 继承」。
- **分流口径**：`F` 统一为「写文件」；第二视角信号①改为「纯内部新增不命中，新增对外 API/CLI/配置项仍命中」；`quick` 验证补「改后跑受影响快速检查」；`V` 定义明确为不参与片数公式的验证批次；验收缺口按 `P1` 必关处置。
- **去内部重复**：`engineering.md` 的多写红绿前置改链接 `parallel.md`、验证调度改链接 `SKILL.md`、stdin/后台/超时改遵全局 §2、代码质量判据收敛为 §5 增量；`workflow.md` 交接模板与报告节去重复字段。
- **账本**（`scripts/ledger.py`）：`init` 新增 `--d`/`--r`/`--attempt` 初值（0..上限）；`--attempt` 拒绝多等号、Unicode 数字、空值与重复问题号，格式错与越界分开报错，失败不建账；有继承时记 `init` 事件；`workflow.md` normal 转 full 写明完整命令。
- **门禁**（`scripts/check.sh` §9）：派发重试单源扩展到全部 references（仅 environment.md 可定义，识别「重试一次」等中文数字），`F` 定义改正则精确匹配，技能内 `§N`（含裸引用与范围）改 ASCII 数字并纳入 `easydev/README.md`，SKILL 红线补「不用 mock 隔离内部」。
- **测试**：`scripts/test_ledger.py` 新增轮次/尝试继承与越界、格式、重复拒绝用例（改前因 `unrecognized arguments` 失败，改后通过）。
- **验证**：`bash scripts/check.sh` 全部门禁通过（268 项测试）；§9 重试/`F`/`§N` 门禁经变异样本抽检均能报错，样本已还原。

## 2.22.1 更新说明（2026-12-03）

把 `stdin.pipe_truncated` 从「高风险操作确认」降为直接拒绝，并修掉它的命令归属误判。规则正文总量不变（`SKILL.md` + `references/*.md` 仍为 50989 B），棘轮 `MAX_TOTAL` 仍为 `51000`。

- **决策级别修正**（`agent-hooks/check_command.py`）：`</dev/null` 落在管道非首段时由 `force_ask` 改为 `deny`（`stdin.pipe_truncated`）。该写法只有一个正确改法（移到首段或删掉），弹「高风险操作确认」既无决策价值，又让点「允许」跑出静默空结果；改 deny 后与 `stdin.missing` 同口径，模型收到原因自动重写，不再打断用户。低优先级通道保留：命中 `destructive.rm_rf`/`git.push`/`credential.*`/`infra.destroy` 等真确认时仍只追加写法提示，不抢规则身份。
- **命令归属收紧**：归属命令改由 `_unwrap_prefixes` 的解析结果（`seg_base`）判定，仅 `xargs` 例外（它是 `PREFIX_WRAPPERS`，剥前缀后不可见但自己读 stdin）；不再扫描整段所有 token，参数里出现同名文件/子命令（`npm run sort`、`node build.js file`）不再被误当成归属命令。`/usr/bin/xargs`、`sudo -u root grep`、`env LANG=C xargs` 原覆盖不变。
- **文档校准**（`README.md`）：`stdin.pipe_truncated` 由「会要求确认」改为「直接拒绝（写法错误只有一个改法）」；`agent-rules/base.md` §2 已写明 `</dev/null` 只加在管道首段及越位后果，无需改动。
- **测试**：`test_pipe_stage_stdin_redirect_requires_confirmation` 改为 `..._is_denied` 并断言 `deny`（补 `sudo -u root grep x </dev/null` 正例）；新增归属断言（`xargs -n 1 echo file`、`env LANG=C xargs echo sort`、`head -n 5 sort` 均报真实读 stdin 的命令）与负例（`npm run sort </dev/null`、`node build.js file </dev/null` 不再命中）；`agent-hooks/test_check_command.py` 244 条通过。
- **未验证项**：弹窗量下降幅度无真实会话统计；`cmd | node script.js </dev/null` 这类「尾段命令本不读 stdin」的截断写法仍不在守卫范围（本版只收紧归属判定，不扩大匹配面）。

## 2.22.0 更新说明（2026-12-03）

只改推理深度的确认口径：保留动态选档，但把档位与扩预算/闸口/方案选项合成一次确认，不再拆两轮问。规则正文总量 50989 B（`SKILL.md` + `references/*.md`），棘轮 `MAX_TOTAL` 仍为 `51000`，余 11 B。

- **合并确认**（`references/environment.md#推理深度`）：未显式配置深度（`inherit`）或用户要求动态选档时仍按任务定档（机械实现 `low`/`off`；常规实现、设计权衡与定向审查 `medium`；跨边界契约、并发与失败顺序、高风险审查、难回滚迁移 `high` 起）；升档按宿主档位就近映射且须授权，并与扩预算/闸口/方案选项**合并为一次确认**（标角色与档位）；选项未含档位则按 `medium` 执行。
- **口径收口**：原稿写作「禁选后再问」会连带禁掉同批之外的合法后置确认（`workflow.md` 的预算到顶经授权 `ledger.py extend`、降档须获确认，`environment.md#收尾与集成` 的收尾呈选项），落地改为「禁同批追问」，与 `design.md#选项式澄清`「合为一次提问，≤3 题」同口径。
- **未验证项**：本轮只跑文档类门禁（行尾空白、`SKILL.md` 体量与 frontmatter、版本号跨文件一致、Markdown 链接与锚点、规则总量棘轮），未跑 `scripts/check.sh` 的 pytest 段（无代码改动）；棘轮余量只剩 11 B，下一次正文改动若不删减会直接顶到门禁。

## 2.21.0 更新说明（2026-12-02）

本轮不改技能正文（`SKILL.md` + `references/*.md` 仍为 50872 B），只修命令守卫与全局底线：给「把 `</dev/null` 加在管道中段」这类静默空输出的写法加一条低优先级确认，并同步全局规则的授权、探针与证据口径。

- **新增 `stdin.pipe_truncated` 守卫**（`agent-hooks/check_command.py`）：`</dev/null` 落在管道非首段的输入型命令（`grep`/`rg`/`awk`/`sed`/`jq`/`head`/`tail`/`wc`/`sort`/`cut`/`tee`/`xargs` 等，含 `/usr/bin/xargs`、`env LANG=C xargs` 这类带路径与前缀的写法）上时要求确认——命令级重定向覆盖管道连接，命令读到 EOF 并静默产出空结果。该确认排在所有安全/破坏性确认之后（`record()` 的低优先级通道）：命中更高优先级规则时只把写法提示追加到理由末尾，绝不替换 `destructive.rm_rf`/`git.push`/`credential.*`/`infra.destroy` 等确认。
- **stdin 封闭判定修正**：`stdin.missing` 文案改为「加在管道首段」，不再教用户「加在命令末尾」；管道非首段只认 `</dev/null`（`< file`/`<<<`/`<<EOF`/`<&-` 属有意换输入），`N</dev/null`（如 `10</dev/null`）不算 stdin 封闭；子命令 `$(... </dev/null)` 里的重定向不再被当成外层命令已封闭 stdin（`grep pat $(cat f.txt </dev/null)` 现按未封闭处理）。
- **全局规则**（`agent-rules/base.md`，同步根 `AGENTS.md`）：① 独立审查、只读调查与分片写入可委派子代理，属预授权（提交/推送/外发/破坏性操作仍须明确授权）；无委派能力或派发受阻须先披露等我决定，未授权不得把独立审查降级为自查；② 「没输出／零匹配／退出码非零」不等于事实不存在，结论依赖空输出时换第二机制复核；③ 报生效模型与推理档位改用逐项 `printenv`（多变量写法缺项会错位）。
- **测试**：`agent-hooks/test_check_command.py` 补 21 条用例——掩蔽回归（`rm -rf`/`git push`/`terraform destroy`/`~/.ssh`/`.env`/`env` 转储六类确认不被 `stdin.pipe_truncated` 覆盖且仍带写法提示）、正例（`tee`、裸/带路径/`env` 前缀的 `xargs`）、反例（`< file`、`$(cat ... </dev/null)`、`10</dev/null`、`gtimeout 5 ssh ... </dev/null | grep x` 等合法中段重定向）、子命令重定向不算外层封闭。
- **未验证项**：`stdin.pipe_truncated` 与新 stdin 判定的误伤率无真实会话统计；`2>&1</dev/null` 这类复合写法当前不触发该确认（`N</dev/null` 一律视为非 stdin）；`scripts/install.py --all --apply` 部署需在宿主终端执行，本仓库内只做 `--check` 核验。

## 2.20.0 更新说明（2026-12-02）

子代理扇出从「仅 `full` 档位的附带能力」改为「全档位开工必答的规模→片数机械决策」，并放行 `quick`/`normal` 多写并发；规则正文总量 50872 字节（`SKILL.md` + `references/*.md`，`MAX_TOTAL` 由 46500 上调至 51000）。

- **入口规模必答**：`SKILL.md` 顶栏改为「单写默认主代理」，入口新增 1 行规模必答（`F` 文件数/`M` 写集/`Q` 调查面/`V` 验证；`M≥2`、`Q≥2` 或 `normal`/`full` 且 `F≥6` 必读 `parallel.md` 算 `W/R/Rev` 并按质量闸并发），分流表 `quick` 行同步为「`M≤1∧Q≤1` 仅读本页」，`quick` 执行核心与按需加载表改为「规模判片、并发写、只读与审查分片」，全程约束改为「凡触发委派先按 `environment.md` 核实模型与派发」。
- **`parallel.md` 重构为 4 个子块**：① 规模口径（`F/M/Q/V`、增量补片、缩片、仓库总量不作 `W`/`Rev` 输入、仅大仓探索定 `Q`）；② 规模→片数表与机械公式（先冻契约并上收共享写点，`K_ind` 仅按互斥/无片间依赖/新增 ≥1 独立文件或改/增 ≥30 有效行过筛，`W = min(K_ind,4)`、`R = min(Q,4)`、`Rev = min(max(M,ceil(F/4)),4)` 仅限完整初审、复审与提前送审取 `min(待审片数,4)`、`full` 终审跨片修复收敛为 1 个整包、活跃槽位 ≤6、同冻结快照并发 `Rev` 只 `bump r` 1 次）；③ 全档位质量闸与隔离分层（三项硬前提、红绿前置、轻量隔离 4 条件与独立工作树分界、`S1`–`S5` 合法串行（`S3` 为冻契约与抽共享点后 `K_ind<2`）、能力降级与派发故障/熔断停派报受阻、无账本三向核对证据（派发前冻结白名单 + `HEAD` + `D0` 内容摘要，停写后核 `D0` 内容未变）、`W-1` 回退与 >50% 熔断、集成复核与「分片验证不代整仓检查」）；④ 相对成本估算与软披露（权重 `R=1,W=2,Rev=4`（`full` 深审 8）、基线 `quick=2/normal=6/full=10`、`>2.5×`（实耗 `>3.0×`）仅单行披露不停机、重试累加、便宜档跑 `R/W` 贵档跑 `Rev`）。删除旧「判不准、无并行能力或受限流时串行，不算降级」与「并行写入仅限 `full`」两句。
- **`workflow.md` 放行多写**：`normal` 第 1 条改为按 `parallel.md` 判规模（`W≥2` 过质量闸并发写并留片边界摘要），第 2 条改为 `M≥2`/`F≥6` 必按 `parallel.md` 分片并发审查；`full` 编排写入者判定改为「`W=1` 且 `developer` 模型与深度均为 `inherit` 才由主代理唯一写入」，`W≥2` 或非 `inherit` 委派 `developer` 并按 `roles.md` 映射宿主 agent；账本节补「同一冻结快照并发审查只 `bump r` 1 次」；终审补「跨片修复或集成修改时收敛为 1 个整包终审」；交接模板与报告补规模判定、派发统计、成本倍数与 2 行片边界摘要。
- **派发可靠性核对**（`environment.md#分派与生效核对`）：首派前用宿主既有探针（Pi `subagent({action:"doctor"})`）核映射后 agent 名与目标模型可用；派发后 Pi 强制核回显 == 请求模型，`model_verification_failed` 即停派报受阻（禁重试、禁改 `inherit`、禁退回主代理自干）；不能上报实际模型的宿主（Antigravity 等）记「不可得」不阻塞不重试；超时或限流最多重试 1 次即停派报受阻；派发统计入交接与报告。
- **角色模型硬约束**（`environment.md#分派与生效核对`）：角色模型只取配置优先级来源，临时换模型须先问用户并记理由；禁用未在配置声明、或不在宿主在线模型列表中的模型（含仅存于宿主本地缓存的旧条目）。起因是本轮实施中主代理擅自把 `reviewer` 换成未配置的宿主本地缓存条目。
- **宿主 Agent 映射**（`roles.md#宿主-agent-映射`）：新增 Pi / Antigravity 两列表，Pi `designer → delegate`（只读顾问 `oracle`，禁传 `designer`）、`developer → worker`、`reviewer → reviewer`、只读片 → `scout`/`researcher`；Antigravity 一律「以宿主当前工具声明为准」。开发角色返回补「实际写入文件清单」；映射约束的「片内禁测」限定为轻量隔离片，开发角色限定为「建树分片仅报片内验证」。
- **工程与宿主规则**：`engineering.md` 新增多写红绿前置（先串行落最小红测留失败输出 → 派轻量隔离写片（片内禁测）→ 停写核边界 → 统一绿测）与多写完成边界；`agent-rules/antigravity.md` 新增「独立只读调查或过质量闸的写片/审查片必须单轮 `invoke_subagent` 同批发起」。
- **文档校准**：`easydev/README.md`（L5、L0 层、加载矩阵 `quick`/`normal` 行、运作机制并行与 `normal` 行、模型配置段、并行小节）与 `easydev/assets/easydev-mindmap.svg`（banner、02/05/06 卡片、脚注）改为与新规则一致，不再宣称「`normal` 仅单写」「仅 `full` 可并写」「普通 `quick` 一律零加载」。
- **棘轮上调理由**：`MAX_TOTAL` 由 `46500` 上调至 `51000`（+4,500 B），其中 +2,411 B 落在 `parallel.md`，其余为 `roles.md`/`environment.md`/`workflow.md`/`engineering.md`/`SKILL.md` 的映射与入口改造。扩容而非删减的理由：本次把「派多少子代理」从 `full` 档位的副产品升级为全档位开工必答的机械决策，片数公式、`K_ind` 过滤、质量闸、红绿前置、`S1`–`S5`、`Rev` 粒度与派发核对均为已过独立审查的必需条款；为压字节删这些条款等于用正确性换门禁合规。取 `51000` 而非 `50600` 的理由：终审修复后正文 50654 B；此前 `50600` 上限仅余 6 B，后续任何修订都会被门禁卡死，故上调至 `51000` 并留 346 B 余量（本轮文案校正占用 6 B，新增「角色模型硬约束」占用 212 B，现余 128 B）。
- **未验证项**：`[待验证风险]` Antigravity 子代理类型名（`TypeName`）、隔离参数枚举（`Workspace`）、是否回显实际生效模型与子代理对任务目录的跨工作区写权限，本仓库文档均无记录，因此本版只写「以宿主当前工具声明为准」、不写成事实；验证方法为在真实 Antigravity 会话检查当前 `invoke_subagent` schema，并各实测一次只读与可写子代理派发。另：`W/R/Rev` 公式与成本权重/基线未经真实派发统计校准，仅为规则依据。

## 2.19.0 更新说明（2026-12-02）

模型配置收口到「对话字段覆盖 > 对话指定文件 > 用户配置 > 内置默认」，并把预算扩口与凭据访问的几处边界从提示词拉齐到确定性 Hook；规则正文总量 45733 字节（`SKILL.md` + `references/*.md`，`MAX_TOTAL` 由 47000 下调至 46500）。

- **移除项目级模型配置**：`scripts/models.py` 删除 `select()` 的 `project_root`/`trust_project` 与仓库根 `.easydev/models.json` 分支，`resolve` 去掉 `--project-root`/`--untrusted`；`references/environment.md` 同步来源优先级并删除「外发安全门槛」，`references/review.md` 去掉项目级配置相关的审查隔离例外。仓库目录不再有配置入口，仓库专用配置只能由用户在对话中显式传 `models_file`（按「对话指定文件」处理）。
- **预算扩口硬确认**：`ledger.py extend`（含 `python3 .../ledger.py extend`、直接执行、`-u`/`-X dev` 解释器选项、`timeout`/`env` 前缀包装，以及脚本与子命令之间的重定向）统一触发 `force_ask`（`budget.ledger_extend`），`init`/`bump`/`status` 照常放行。
- **凭据边界加固**：`SENSITIVE_DIR_RE` 补充 `~/.git-credentials`、`~/.npmrc`、`~/.pypirc`、`~/.config/gcloud`，`pi/enforce-noninteractive.ts` 的 `SENSITIVE_PATH_RE` 同步对齐；`python -c`/`node -e`/`node -p` 内联脚本按字面量预筛含 `.env` 文件或凭据路径的参数（不解析 `-c`/`-e`/`-p` 开关簇与紧贴写法，解释器命令的全部参数一并扫描；模板 `.env.example` 类豁免、`process.env`/`os.environ` 不命中），命中转 `force_ask`（`credential.inline_code`，不做 AST 分析，边界见模块 docstring）；`_scan_git_commit_diff` 调用补齐 `stdin=subprocess.DEVNULL`。
- **Pi 适配器不再覆盖委派子会话**：`agent-hooks/pi/apply-model.ts` 在 session header 带 `parentSession` 时直接返回。同进程创建的子会话 argv 里没有 `--model`，原先会在启动后 5ms 内把 reviewer / designer 的模型覆盖成 `developer`（pi-subagents 因此报 `model_verification_failed`）。`--model`/`-m` 的 argv 豁免保留，外部 CLI 子进程仍走该分支。
- **部署器与门禁**：`scripts/check.sh` 内联 Python 统一走 `$PYTHON_BIN`（不再裸 `python3`）；`scripts/smoke-install.sh` 场景 3 的宿主目录按 `sync-manifest.json` 改为 pi 与 antigravity；`scripts/install.py` 的 `0o755` 赋权条件扩到 `.sh` 与带 shebang 的文件。
- **测试**：`models-config` 用例改为断言「对话指定文件 > 用户配置 > 内置默认」、跨文件不合并、用户配置无效不回退、用户配置与对话指定文件的软链拒绝，以及无参数 `resolve` 工作目录存在 `.easydev/models.json`、进程内只传 `repo_root` 两种情况都不读取仓库配置，`--project-root`/`--untrusted` 被 argparse 拒绝；`test_check_command.py` 补 `ledger.py extend` 确认（含 `-u`/`-X`、`timeout`/`env` 前缀）与 `init`/`bump`/`status` 放行、新增凭据路径与内联脚本预筛（含 `-c<code>`/`--eval=`/`node -p` 形式与低误伤负例）。

## 2.18.0 更新说明（2026-12-02）

把预算从提示词记账改为脚本落盘校验，拆开全局底线与工程风格，并移除 EasyPi；规则正文总量 47000 字节上限（`SKILL.md` + `references/*.md`，`MAX_TOTAL` 由 45000 上调，为后续能力预留缓冲）。

- **任务账本 CLI**：新增 `scripts/ledger.py`，在任务目录维护 `ledger.json`（`init`/`bump d|r|attempt`/`status`/`extend`），文件锁内读改写并原子替换；`d/3`、`r/5` 与同根因 3 次到顶时以 `3` 退出，`extend` 经用户授权上调上限，`status` 输出阶段增量审查余量。`references/workflow.md`、`environment.md`、`SKILL.md` 改为调命令推进阶段，不再要求主代理手写计数。
- **项目经验沉淀**：`full`/`debug` 结案报告末增加可选邀请，经用户确认后把 1–3 行高价值结论追加到目标仓库 `AGENTS.md` 或 `.easydev/notes.md`（`references/engineering.md#完成边界`、`workflow.md#报告`）。
- **移除 EasyPi**：删除 `easypi/` 目录及 README、门禁、冒烟测试中的引用；`scripts/models.py` 保留为仓库内配置校验器，不再随规则同步部署。
- **声明式安装器与 AGENTS 拆分**：`scripts/sync-manifest.json` 声明宿主与文件，`scripts/install.py` 支持 `--rules/--skills/--all`、`--check/--apply/--rollback`、`--hosts`、`--profile`；默认只同步已安装宿主，写入前备份到 `~/.config/agent-rules/.backups/<timestamp>/`，技能目录按 `.install-state.json` 合并安装（保留本地修改与自建文件，同名未托管文件报 `CONFLICT` 保留），入口/技能目录为软链或非预期类型时拒绝覆盖，回滚前校验备份完整性与目标父目录 realpath 在 HOME 内，快照按时间戳隔离。`agent-rules/base.md`（底线）+ `profiles/default.md`（工程风格）合成根 `AGENTS.md`，由门禁校验一致。
- **规则与安全守卫**：`agent-hooks/check_command.py` 增加 `.env*` 读取（含 `grep`/`rg` 等搜索工具与 `-e`/`-f` 模式选项）、`.env` 写入、`printenv`/孤立 `env`（含 `sudo`/`timeout`/`command` 前缀与分隔重定向）的 `force_ask`，补充数据库连接串、JWT、Bearer 与高熵令牌扫描，以及 `npm publish`、`twine upload`、`docker push/prune`、`terraform destroy`、`kubectl delete`、`aws` 销毁类命令确认（跳过选项取值与真实 `--dry-run`）；`rm -r` 不再要求 `-f`，并覆盖 `find -delete`/`-exec rm`。JSON 输出新增机器可读 `rule_id`/`category`。解释器间接执行明确列为静态守卫边界，由 OS 沙箱兜底。
- **Pi 适配器预筛**：`agent-hooks/pi/enforce-noninteractive.ts` 对普通 `write`/`edit` 先查敏感路径与密钥标记，未命中时不再冷启动 python；新增密钥模式须同步补标记。
- **测试**：新增 `scripts/test_ledger.py`（上限、扩预算、分问题尝试、并发递增、拒绝覆盖）与 `scripts/test_install.py`（宿主选择、备份/回滚、本地修改保留、清单一致、远程引导）；`agent-hooks/test_check_command.py` 覆盖新规则、绕过路径与 `rule_id`。

## 2.17.0 更新说明（2026-12-02）

移除 `models.json` 的 `windows` 时段覆盖，并补上按任务选推理深度与大产物分节落盘两条规则；规则正文总量 44975 字节（`SKILL.md` + `references/*.md` 合计不得超过 45000 字节，`MAX_TOTAL` 不变）。

- **移除 `windows` 时段配置**：`scripts/models.py` 删除 `windows` schema、`validate_windows`/`_window_minutes`/`_apply_window`、`Selection.window` 与 `resolve` 的 `--now`/`--locked`；`windows` 现按未知顶层键拒绝。`agent-hooks/pi/apply-model-windows.ts` 改名为 `apply-model.ts` 并只保留 `developer` 模型与深度注入（`scripts/sync-agent-rules.sh` 两处安装路径同步；同步后旧安装文件需手动删除）。
- **按任务选推理深度**（`references/environment.md` 新增「推理深度」）：只在未显式配置深度（`inherit`）或用户要求动态选档时生效，已锁定的非 `inherit` 深度不得改动；设计与评审默认 `medium`，升档须授权并按宿主支持档位就近映射，主代理自选深度即非 `inherit`。
- **长产物分节落盘**（`references/environment.md`、`design.md`、`review.md`）：每完成一节即追加写入，禁攒完整篇再写；中断从末节续写，未写完不填冻结时间且不得送审；`findings.md` 写明写入主体与并行分片归口，避免只读审查子代理与分片并发争用同一文件。
- **测试**：`models-config` 用例改为断言 `windows` 按未知键拒绝、`resolve` 只校验来源与配置；`scripts/check.sh` 的 README 示例断言与 `run_pi.sh` 注入用例改按无时段配置断言。

## 2.16.0 更新说明（2026-12-01）

在保持 L0 → L1 → L2 三级渐进式披露与全部核心路径（`quick`/`normal`/`full`/`gate`）不变的前提下，大幅精简运行时规则正文与维护测试层；同步下线 `easythink` 技能并移除 Windows / PowerShell 及非必要 Linux 兼容代码。规则正文总量降至 44352 字节（`SKILL.md` + `references/*.md` 合计不得超过 45000 字节，较 2.15.0 的 65404 字节上限净减 20404 字节）。

- **运行时规则去重与取消行号耦合**：精简 `SKILL.md` 与 `references/{workflow,engineering,design,review,environment,roles,parallel}.md`，保留完整分流、审改分离、设计施工闸、两本账预算与独立工程底线；取消脆弱的 `#L<start>-L<end>` 行号区间后缀，改由 Markdown 标题锚点定向按需加载。
- **维护与测试层瘦身**：移除离线替身实验框架（`tests/experiments/`）及影子状态机用例（`design-gate`/`audit-overflow`/`public-contract-callers`）与对应 CI 作业，保留验证真实可执行脚本的 `version-gate`、`models-config`、`scripts/check.sh` 与 `scripts/smoke-install.sh`。
- **下线 EasyThink 与聚焦 macOS**：移除 `easythink/` 目录、`scripts/check_think_rubric.py`、`scripts/sync-agent-rules.ps1`、CI `powershell-syntax` 作业及 `scripts/models.py` / `apply-model-windows.ts` / `check_command.py` 中的 Windows/Linux 死分支与说明，将备份隔离与软链冒烟用例迁移至 `easydev`。
- **门禁收敛**：`scripts/check.sh` 移除 §4b 行号防漂移、回放守卫与 `pwsh` 检查，`scripts/skill_version.py`、`scripts/check.sh` 与 `version-gate` 移除手写 YAML 降级解析器并统一为 `PyYAML` 单分支（本地优先 `.venv/bin/python`），§9 保留修复次数上限（3 次）、`gate` 跨文件一致性与核心安全/测试红线断言，§10 将 `MAX_TOTAL` 下调至 `45000` 并同步脑图脚注；历史日志中指向已删实验目录的 3 处相对链接改为行内代码路径以维持全仓链接检查。

## 2.15.0 更新说明（2026-11-30）

`agent-hooks` 共享守卫收敛 Git 确认范围，并把 `rtk` 代理视同原生命令；规则正文总量仍为 64468 字节（`SKILL.md` + `references/*.md` 合计不得超过 65404 字节，与 2.14.2 持平）。

- **`git commit` 不再确认**：守卫对 `commit` 只保留提交前的密钥扫描（命中仍 `deny`），本地提交不再触发「高风险操作确认」弹窗；远端与不可逆操作（`push`、`reset --hard`、`clean -f`、整仓 `restore`/`checkout`、`stash drop/clear`、`branch -D`）维持确认。
- **`rtk` 前缀视同 git**：`PREFIX_WRAPPERS` 增加 `rtk`，`rtk git push`、`rtk git reset --hard` 等按真实子命令判定，修掉 rtk 改写后守卫识别不到 git 子命令、高危 Git 规则整体失效的绕过。
- **测试**：新增 `test_git_commit_needs_no_confirmation`（含 `rtk` 前缀与 `--git-dir` 形态）；`force_ask` 清单补 `rtk git push`/`rtk git reset --hard` 并移除 commit 用例；pathspec 相关用例改为断言无决策，`agent-hooks/test_check_command.py` 共 149 条通过。

## 2.14.2 更新说明（2026-11-23）

行内无损瘦身并推广 `#L<start>-L<end>` 行号区间分段按需加载与起止边界防漂移门禁，当前规则文档总量降至 64468 字节（`SKILL.md` + `references/*.md` 合计不得超过 65404 字节，较 2.14.1 净减 928 字节）。

- **行号区间分段读取**：`SKILL.md` 与 `references/workflow.md` 为 `workflow.md`、`environment.md`、`engineering.md`、`roles.md` 标注反引号行号区间索引，引导 `normal` 路径与子代理角色按节分段加载。
- **行内无损瘦身**：在不改变各参考文件行数、标题行号与门禁锁定短语的前提下压缩冗余连接词，`SKILL.md` 降至 4823 字节（上限 5000），运行时总账留出 936 字节缓冲。
- **起止双向防漂移门禁**：`scripts/check.sh` 第 4 节新增 4b 行号区间检查，复用统一的围栏剥离与标题 GitHub Slug 提取（含重复标题 `-1` 后缀与 4 空格缩进排除），扫描 `easydev` 与 `easypi` 全部运行时规则文档，校验区间范围、起点合法标题、锚点 Slug 一致性及终点紧邻下一标题或 EOF。

## 2.14.1 更新说明（2026-11-23）

依据全仓规则审计修复 `gate` 排除条件、跨文件例外披露、运行时 API 解耦与 `AGENTS.md` §2 同步口径（`SKILL.md` + `references/*.md` 合计不得超过 65404 字节）。

- **`gate` 排除条件与两处例外对齐**：`SKILL.md`、`README.md`、`references/workflow.md` 统一补齐「重大外部契约/持久数据影响」排除条件与步骤停写条件，同步更新 `tests/behavior.md`（B73）与 `tests/cases/design-gate/` 状态机及契约断言；`references/roles.md` 与 `references/design.md` 补全 `gate` 第二处例外（终审由外部设计方执行）。
- **运行时规则与措辞收口**：`references/environment.md` 移除运行期不可调用的脚本内部 API（`--untrusted`、`Selection.window`、`locked_window`），改为宿主无关规则描述；`SKILL.md` 与 `README.md` 将 `demo` 从只读路径拆为实验路径；`references/workflow.md` 收紧「验收缺口（误标 P3 亦同）」措辞。
- **全局规则同步与门禁加固**：`AGENTS.md` §2 补充单条命令 stdin 封闭措辞及「宿主异步任务 + 900 秒定时巡检托管的委派代理」硬超时例外，并同步至 `SKILL.md` 与 `references/engineering.md`；`scripts/check.sh` §9 新增 `gate` 两处例外、排除条件与 `AGENTS.md` §2 关键短语检查。

## 2.14.0 更新说明（2026-11-23）

深层精简规则正文与门禁去重瘦身，规则文档总量降至 65404 字节（`SKILL.md` + `references/*.md` 合计不得超过 65404 字节，较 2.13.3 净减 10220 字节）。

- **拆分并行模块**：将 `references/workflow.md` 的「并行执行」拆出为按需加载的 [references/parallel.md](references/parallel.md)（4103 字节），常规单写任务免加载，并同步更新 `SKILL.md`、`README.md`、`fold-eval.md`、`verify.py` 与 `test_design_gate.py`。
- **解除 `AGENTS.md` 逐字复写绑定**：`references/engineering.md`、`references/roles.md` 与 `SKILL.md` 改由权威引用衔接同仓 `AGENTS.md` §1/§2/§5/§6，保留工程独有细则与 `DOC_CONTRACT` 精确契约；`scripts/check.sh` §9 收敛为 9 项核心同步短语检查，§10 棘轮 `MAX_TOTAL` 下调至 `65404`。
- **精简其余参考正文**：压缩 `references/{workflow,design,review,environment,roles}.md` 跨文件重复叙述，保持全部门禁、预算与安全底线语义完整。

## 2.13.3 更新说明（2026-11-23）

补充交接定位锚点与长会话上下文缓存保护两处口径，规则文档总量 75624 字节（`SKILL.md` + `references/*.md` 合计不得超过 75634 字节）。

- **交接定位锚点**：`references/workflow.md`「账本与交接」要求交接引用已知切入点时附符号或行号区间，并同步 `easydev/README.md` 交接要素；同文件仅精简无语义损失的冗余字词，`design-gate` 的 `DOC_CONTRACT` 补对应断面断言与 1 条变异自检（搬到邻节必须判负）。
- **上下文缓存保护**：`agent-rules/antigravity.md` §2 新增长编码会话避免在主会话直接读图（防图片占用大量上下文、引发 Prompt Cache 失效），视觉排查委派子代理只回传纯文本结论，并补充技能分派门控除外。

## 2.13.2 更新说明（2026-11-19）

重构 `design-gate` 用例移除私有成员调用，清理实验辅助模块零调用函数与 `CHANGELOG.md` 字节数漂移（`SKILL.md` + `references/*.md` 合计不得超过 75634 字节）。

- **测试与实验代码清理**：`easydev/tests/cases/design-gate/verify.py` 改用公开审查方法、`prior_r` 与公开属性布置和断言预算状态；删除 `easydev/tests/experiments/transcripts.py` 两组零调用旧函数链及 `IDENTITY_MAX_BYTES`，删除 `easydev/tests/experiments/shell.py` 尾部 8 个未引用包装函数（保留 `read_command_paths`）。
- **文档与脚本收口**：移除 `CHANGELOG.md` 中 `2.13.0`/`2.13.1` 易漂移的当前字节数记录；根 `README.md` 与 `scripts/sync-agent-rules.*` 同步补充网络硬超时并收窄注释口径。

## 2.13.1 更新说明（2026-11-19）

修复文档口径冲突、棘轮短语缺失与测试说明偏差，规则文档总量上限下调至 75634 字节（`SKILL.md` + `references/*.md` 合计不得超过 75634 字节，`SKILL.md` 4921 字节）。

- **门禁与口径修复**：补回棘轮门禁要求的精确短语并将 `MAX_TOTAL` 从 `75839` 收紧至 `75634`（同步 `easydev-mindmap.svg`）；`scripts/check.sh` §2 改由 `*/SKILL.md` 枚举、§9 纳入 `easypi/SKILL.md` 3 次修复预算校验；`easydev/README.md` 写入者条件对齐「模型与深度均为 `inherit`」；`easydev/tests/README.md` 区分断面用例与 `experiments/stubs/`。

## 2.13.0 更新说明（2026-11-19）

全仓口径统一、文档去重瘦身与跨平台守卫同步；规则文档总量上限下调至 75634 字节（`SKILL.md` + `references/*.md` 合计不得超过 75634 字节，`SKILL.md` 4921 字节）。

- **规则口径澄清与去重**：`SKILL.md` 第 15 行就地追加 `demo` 实验代码例外；`design.md` 与 `roles.md` 补充 `gate` 惯例例外简注；`workflow.md` 澄清 `r/5` 阶段增量上限语义；合并 `engineering.md` 重复验证调度条款、去重 `AGENTS.md` §5 已有表述，并精简 `README.md` 重复正文为导航表。
- **`agent-hooks` 清理与 CLI 契约对齐**：`check_command.py` 破坏性将 `--mode` 合法值从 `antigravity`/`exit2` 改为 `json`/`exit2`（缺省 `json`，同步更新 `hooks.json` 与 `enforce-noninteractive.ts`），删除重复 `.netrc` 正则分支，提取 `_split_git_global_args` 与 `_has_force_flag` 共享 helper。
- **脚本与同步补齐**：`scripts/sync-agent-rules.ps1` 补齐 `agent-hooks` 三部署件同步与命名键合并；`scripts/check.sh` 改用 `easythink/**/*.md` glob 并补充脚本语法检查。

## 2.12.0 更新说明（2026-11-19）

为 `easydev/tests/experiments` 全部被测 Agent、不可信 `pytest` 与验收/Git 子进程落地最小环境变量白名单隔离，阻止无关宿主凭据与环境配置污染进入子进程；`easydev` 流程档位、规则正文不变，规则文档总量上限维持 75839 字节（`SKILL.md` + `references/*.md` 合计不得超过 75839 字节，当前 75839 字节）。

- **最小环境变量白名单**：`tests/experiments/process_control.py` 新增 `BASE_ENV_ALLOWLIST`、`AGENT_EXTRA_ENV_ALLOWLIST`、`PYTEST_STUB_ENV_ALLOWLIST` 与 `filtered_env()`，替换 `codex_cli.py`、`swebench/run.py`、`agent_runner/runner.py`、`scenarios/common.py`、`scenarios/b67.py` 与 `scenarios/public_contract_callers.py` 中的全量 `os.environ.copy()` / `{**os.environ}` 继承；不可信 `pytest` 与验收脚本不再透传 API Key 或代理变量，并修复 `codex_env` 的空 `PATH` 冒号拼接与 `run_python` 中 `extra_env` 复带入 `PYTHONOPTIMIZE` 的问题。
- **端到端验证**：`agent_runner/test_cli.py`、`swebench/test_cli.py` 与 `test_process_control.py` 补充宿主凭据剔除、模型鉴权/代理/替身变量透传、不可信 `pytest` 隔离及 `extra_env` 注入 `PYTHONOPTIMIZE` 剔除测试。

## 2.11.0 更新说明（2026-11-19）

全仓深度审计后续修复与安全守卫加固；`easydev` 流程档位、`d/3` 与 `r/5` 两本账及三次修复预算不变，规则文档总量上限调整为 75839 字节（`SKILL.md` + `references/*.md` 合计不得超过 75839 字节，当前 75839 字节）。

- **再审计收口**：补齐不可信仓库在 `review.md` 的隔离口径与 `scripts/models.py --untrusted`、守卫的 cwd/包装器/解释器/git/搜索命令 fail-closed、回放 `violations`/`blocked` 分流、`gate→full` 预算裁决与终审实例约束；同步文档契约与测试，规则总量按实际值上调至 75839 字节。
- **第二轮审计修复与容量上调**：补齐 `references/environment.md` 不可信仓库跳过项目级配置与锁定时段入账本、`references/workflow.md` 中间复审非收口口径与 `gate` 升 `full` 预算继承、`references/design.md` 用户禁止委派优先于模型可用性；新增安全与流程条款使规则总量增至 75839 字节，上限按实际值上调并同步文档契约与字节统计。
- **第三轮审计收口**：回放守卫收口 `grep`/`rg` 单字母模式、`sudo` 粘连 `-D/-R` 与未知选项、`exec` 组合短选项及 `CDPATH`/`EDITOR`/`HOME` 等敏感变量、解释器/`make`/`pytest`/`git` 组合选项与 `file`/`wc`/`find` 间接文件清单，并区分仓库内修订表达式；`Budget` 补中间复审 `r≥2` 门槛与终审入口校验；`run_pi.sh` 修复正常退出清理死代码、信号竞态与额外参数白名单；`process_control.py`、`analyze_events.py`、`role_metric.py` 同步收紧并补回归。
- **第四轮审计收口**：解释器单趟扫描（脚本后的 `-m/-c` 不再当模块入口，`python3 -` 拒绝）、`git` 短选项按子命令分档（grep 的 `-f`/`-O`、rebase 的 `-x`）、`apply/am` 与单段操作数按路径校验、`sudo -R/--chroot` 一律 fail-closed；`rereview(is_final=True, findings>0)` 仍需终审、r 用尽抛 `Stop`；`run_pi.sh` 先阻塞信号再清理并按轮回收子进程；`analyze_events` 英文否定补词边界与路径否定动词；§7b 补参数透传与快速收口语义。
- **第五轮审计收口**：`python3 -i` 与 `sudo -i/-s` 不再视为无害开关；`git commit/tag/merge` 的 `-F`/`--file` 与 `commit -t` 纳入读取校验；`make` 变量赋值出现 `$(shell …)`/`:=`/`!=` 时 fail-closed；`git grep` 模式参数与 `git log -S/-G` 的值不再被误当路径，恢复常规正则检索；`--` 之后不再按选项消费，`-U` 不吞后继参数。

## 2.10.1 更新说明（2026-11-18）

全仓深度审计后的安全与稳定性小版本修复；`easydev` 流程档位、`d/3` 与 `r/5` 两本账及三次修复预算不变，规则文档总量上限维持 74708 字节（`SKILL.md` + `references/*.md` 合计不得超过 74708 字节，当前 74705 字节）。

- **`agent-hooks/check_command.py` 安全守卫加固**：语句层增加 `&` 分隔符并豁免 `<&`/`>&`/`&>` 重定向；`_unwrap_prefixes` 解包 `do`/`then`/`else`/`elif`；分离 `sudo` 与 `nice -n` 带值选项（移除 `sudo -n` 误跳、补 `-D/-R/-T/-U`）及 `env`/`git` 带值选项；重写 heredoc 为引号感知扫描并保留未加引号正文中的替换评估；新增仅剥离引号外 `#` 注释的 helper；收紧 `scp` 敏感目录豁免、允许无空格 `ls</dev/null` 与 `bash -c --`。
- **回放守卫与实验评测修复**：`replay_read_guard.py` 支持 `grep`/`find`/`ls` 的 `tool_input["cwd"]`、纳入 `shell`/`run_command`/`powershell`/`readfile`、`ls` 字符串 `flags`、传递 `cwd` 给 `shell.analyze`、`$HOME` 边界正则及 `read_stdin` 失败计数；`codex_cli.py` 捕获 `(OSError, RuntimeError)`；`role_metric.py` 修复 `--host pi --child-transcript` 提示及字段容错；`swebench/run.py` `baseline_status` 改用 `run_captured` 并校验正整数参数。
- **规则与门禁同步**：`references/environment.md` 明确未命中 `windows` 时段时 `Selection.window` 为 `None`、沿用需传 `locked_window="default"`；`scripts/sync-agent-rules.sh` 友好报错损坏的 `hooks.json`；`scripts/check.sh` §4 链接检查剥离围栏代码块；`tests/cases/` 封闭子进程 stdin 并清理 `audit-overflow/verify.py` 空列表回退；`easythink/tests/behavior.md` 回归记录链接改指向 `runs/README.md`。

## 2.10.0 更新说明（2026-11-18）

用按北京时间时段生效的 `windows` 角色局部覆盖取代模型级升级 `upgrades`，并随之精简相关规则措辞；`gate`/`full` 编排、`d/3` 与 `r/5` 两本账、三次修复预算不变。因删除升级链并压缩重复表述，规则文档总量上限由 `76158` 下调至 74708 字节（`SKILL.md` + `references/*.md` 合计不得超过 74708 字节）。

- **移除 `upgrades` 模型级升级**（`scripts/models.py`、`references/workflow.md`、`references/environment.md`、`SKILL.md`、`references/roles.md`）：配置顶层只留 `developer` / `reviewer` / `designer`，旧 `upgrades` 键按未知键拒绝；`workflow.md` 的「升级与停止」改为「停止与受阻」，删去按模型级递进、升级时暂停并行写入与交接、末级用尽剩余尝试等条款；`full` 的委派判据由「模型级 0 且 `developer` 的模型与深度均为 `inherit`」简化为「`developer` 的模型与深度均为 `inherit`」；入口尝试预算、角色返回项与报告中的「模型级」表述同步删除。同一问题的三次修复预算、`d/3`、`r/5` 与交付报告口径不变。
- **新增 `windows` 时段覆盖**（`scripts/models.py`、`references/environment.md`、`README.md`）：键为北京时间（`UTC+8`）的 `HH:MM-HH:MM`，左闭右开、支持跨午夜、按书写顺序命中首项，值为角色局部覆盖；命中后只改所列字段，`designer` 缺失时补 `inherit` 两字段，未命中则用顶层默认。开工或新对话开始时解析一次并锁定（`Selection.window`），对话结束前不中途切换；锁定键不在所选配置中、或该配置无 `windows` 时暂停分派，不静默回退。缺前导零、小时越界、起止相同、空对象、未知角色与越界档位在读取阶段拒绝。
- **`models.py` 增加 `resolve` CLI**（`scripts/models.py`、`tests/cases/models-config/run.sh`）：输出生效来源、命中或锁定时段与最终配置 JSON；`--now` 注入 ISO 8601 时间供确定性验证时段边界，`--locked` 沿用锁定键，失败以退出码 `1` 返回原因。
- **门禁与用例随契约更新**（`scripts/check.sh`、`tests/cases/models-config/run.sh`、`tests/cases/design-gate/`、`tests/behavior.md`、`tests/experiments/fold-eval.md`）：`check.sh` §6 改为要求 README 内联示例演示 `windows` 时段切换并禁止出现 `upgrades`；`models-config` 以时段命中、跨午夜、重叠取首项、`locked_window`、naive/aware 时间、非法键与 CLI 用例替换原 `upgrades` 用例；`design-gate` 去掉 `in_upgrade_stage` 分支与 B60 的升级级对照，确定性断言 204 → 203 项、宿主替身 12 → 11 组；`behavior.md` 的 B25/B25q/B58p/B60 与 `fold-eval.md` 任务集同步删除模型升级场景。
- **文档瘦身与脑图同步**（`SKILL.md`、`references/*.md`、`assets/easydev-mindmap.svg`）：随升级链移除压缩重复表述；脑图第 05 张卡改为「角色隔离与模型配置」并改述时段锁定与交接要点；规则文档总量棘轮按实际值下调至 74708 字节。

## 2.9.0 更新说明（2026-11-18）

新增 `gate` 模式（外部设计交接）与 `d/3` 审查实例约束；`full` 的角色隔离、档位、预算与既有流程不变。因新增 `gate` 编排规则（高风险排除、设计冻结与版本核对、`d/3` 记账、预算与升降级衔接）与 `SKILL.md` 的必要说明，规则文档总量上限由 `73970` 调整为 76158 字节（`SKILL.md` + `references/*.md` 合计不得超过 76158 字节）。

- **新增 `gate` 模式**（`SKILL.md`、`references/workflow.md`）：外部设计交接先审设计，有分歧或必关项时停在施工闸前退回设计方，无分歧后开闸按设计开发并自验，跳过内部 `r/5` 交外部非实现者终审；修订重审计入 `d/3`，用尽即停。该模式的两处例外（`d/3` 由后续实现者执行、终审由外部设计方执行）与高风险排除写在 gate 节并在报告披露；`full` 的三方隔离不变。
- **`d/3` 审查实例约束**（`references/design.md`）：设计审查明确由“未参与设计的独立实例”执行，防止设计自审（与既有 `roles.md` 第 37 行一致）。
- **完成边界补 `gate` 待终审**（`references/engineering.md`）：交回外部终审前只算待终审态。
- **`gate` 纳入全任务枚举与文档/契约同步**（`references/workflow.md`、`README.md`、`tests/cases/design-gate/`、`tests/experiments/swebench/analyze_events.py`）：三次修复预算、路径升降级（随风险升 `full`，不降级）；`SKILL.md` 入口与按需加载表同步 `gate`；`design-gate` 新增 5 条文档契约（契约 81 → 86 项、确定性断言 199 → 204 项）；`analyze_events.py` 路径归因纳入 `gate`。

## 2.8.1 更新说明（2026-11-18）

修正 `agent-hooks` 硬守卫的绕过与误伤，并补齐写工具接线；`easydev` 流程档位、`d/3`、`r/5`、三次修复上限与规则文档总量（`SKILL.md` + `references/*.md` 合计不得超过 73970 字节）均不变。

- **stdin 判定改为按管道首段**：先前用整条语句的 `<` 重定向判定，尾段写 `</dev/null` 会让首段免检（`npm test 2>&1 | tee log </dev/null` 直接放行并可能挂死）；现只看首段自身的重定向，并仅对“位置参数即文件”的命令（`cat`/`head`/`wc`/`diff` 等）豁免后缀——带模式参数的 `grep`/`rg`/`sed`/`awk`/`jq` 与永不接受文件参数的 `tr` 不豁免。
- **间接命令闭环**：命令替换 `$(...)`（括号深度配对）与反引号内容递归检查，双引号内的 `'` 不再吞掉后续替换；`xargs` 纳入前缀剥离（含 `-I {}` / `-I{}` / `-n 1`）；`bash -lc`/`sh -ec` 等合并短选项按内联脚本处理，且外层段已封闭 stdin 时不再要求内层重复写 `</dev/null`。
- **误判收敛**：引号内的 `<` 不再当作 stdin 重定向；`git commit` 跳过 `-m`/`-F`/`-c` 等带值选项与重定向 token，不再因消息体或 `</dev/null` 误扫未暂存区；`git diff` 解码改为 `errors="replace"`，暂存区含非 UTF-8 文件时不再以“Hook 执行异常”阻断提交。
- **写工具接线**：`hooks.json` 与 `evaluate_payload` 补 `multi_replace_file_content`，与已解析的 `ReplacementChunks` 对齐。
- **文档校准**：2.7.0 条目中 `read` 的措辞改为“含未封闭的 `read`”；README 的门禁命令注明需已安装 pytest。

## 2.8.0 更新说明（2026-11-18）

扩展 `agent-hooks` 跨宿主硬守卫并纳入 `check.sh` 自动化门禁；`easydev` 流程档位、`d/3`、`r/5`、三次修复上限与规则文档总量（`SKILL.md` + `references/*.md` 合计不得超过 73970 字节）均不变。

- **命令与写入硬守卫扩展**：`agent-hooks/check_command.py` 改为按句/管道组首检测 stdin，并新增高危 Git/`rm -rf` 确认（`force_ask`）、写入与暂存区密钥扫描（`deny`）、网络命令硬超时、Antigravity `sleep` 禁令及敏感凭据目录确认（`force_ask`），异常与非法输入一律 fail-closed。
- **宿主适配器与门禁**：`agent-hooks/antigravity/hooks.json` 增补写/改文件 matcher 并将超时调至 `10s`；`agent-hooks/pi/enforce-noninteractive.ts` 接入 `write`/`edit` 与 `ctx.ui.confirm`；`scripts/check.sh` 第 12 节纳入 `agent-hooks/test_check_command.py`（42 条用例）。

## 2.7.0 更新说明（2026-11-18）

新增跨宿主通用的命令非交互硬拦截钩子（`agent-hooks/`）并纳入 `sync-agent-rules` 统一分发；`easydev` 流程档位、`d/3`、`r/5`、三次修复上限与规则文档总量（`SKILL.md` + `references/*.md` 合计不得超过 73970 字节）均不变。

- **公共校验核心**：新增 `agent-hooks/check_command.py`，统一拦截未显式封闭 stdin（如缺少 `</dev/null`，含未封闭的 `read`）或调用交互式阻塞命令（`less`/`script`/`vim` 等）的工具调用，支持 Antigravity JSON 与退出码 `2` 两种契约。
- **宿主适配器**：新增 `agent-hooks/antigravity/hooks.json`（`PreToolUse`）与 `agent-hooks/pi/enforce-noninteractive.ts`（`tool_call`），分别发布至 `~/.gemini/config/hooks.json` 与 `~/.pi/agent/extensions/enforce-noninteractive.ts`。
- **同步脚本扩展**：`scripts/sync-agent-rules.sh` 支持一并校验和合并同步 `agent-hooks/`（`hooks.json` 按命名键合并，不覆盖用户既有钩子；Windows 版 `sync-agent-rules.ps1` 保持仅同步规则）。

## 2.6.0 更新说明（2026-11-18）

收敛全局规则与 Antigravity 宿主规则的上下文防污染、信息展示与长会话切换约束；`easydev` 流程档位、`d/3`、`r/5`、三次修复上限与规则文档总量（`SKILL.md` + `references/*.md` 合计不得超过 73970 字节）均不变。

- **同会话切任务防污染**：`AGENTS.md` §1 明确同一会话切到无关新任务时，不沿用上一任务的临时假设、中间结论与操作授权（用户明确的通用约定仍有效），以当前工作区实际状态为准。
- **紧凑展示改动与引用**：`AGENTS.md` §8 明确引用代码或说明改动时给行号链接或必要的关键片段，不贴整份文件，也不为已落盘的改动另写 diff。
- **旁支排查隔离与长会话切换提示**：`agent-rules/antigravity.md` §2 补充输出量大、结论可独立汇总的旁支排查（如长日志、依赖源码）优先委派只读 `research` 子代理；并在长会话切到无关新任务时，可在回复末尾用一句话建议 `/compact` 或新开对话（必要时附简短交接摘要），每次切换最多提一次。

## 2.5.1 更新说明（2026-11-17）

补齐命令行执行的管道与阻塞边界，堵住子进程继承 stdout/stderr 写端导致 `$(...)` 死等 EOF、以及长耗时命令无上限挂起的两处规范漏洞；流程档位、`d/3`、`r/5` 与三次修复上限均不变。

- **重定向与 FD 边界**：`AGENTS.md` §2 新增「派生后台/守护进程或在 `$(...)`／管道中留下子进程的命令须重定向输出（`>/dev/null 2>&1`）或关闭无关 FD」，`engineering.md` 验证调度同步要求非交互测试与外部命令统一封闭 stdin 并重定向派生进程输出；消除子进程继承写端后外层等 EOF 不返回的执行风险。
- **硬超时**：`AGENTS.md` §2 新增「可能长时间运行、挂起或依赖外部响应的非交互命令与探测加硬超时（如 `timeout`）」，与 `engineering.md`、`roles.md` 原有「阻塞命令设硬超时」口径对齐，不再只在技能侧约束。
- **门禁与行为规约同步**：`scripts/check.sh` §9 新增 `AGENTS.md` §2 与 `engineering.md` 的 3 项同步短语（`关闭无关 FD`、`</dev/null`、`硬超时`），注释口径扩为 §2/§5/§6；`tests/behavior.md` 的 B50 可观测验收与「维护对应关系」同步 stdin/重定向与超时口径，并注明无离线载体、未回放不宣称已受保护。
- **规则文档总量棘轮**：73796 → 73970 字节（+174）；`SKILL.md` + `references/*.md` 合计不得超过 73970 字节。

## 2.5.0 更新说明（2026-11-17）

收敛编码开工与验证调度规则，堵住改前预跑既有测试摸底及同一工作区并发重复启动同套/重叠测试的规范漏洞，并补齐门禁与版本同步校验；流程档位、`d/3`、`r/5` 与三次修复上限均不变。

- **禁改前预跑既有测试/构建摸底**：明确 `Git 基线` 不含测试结果，在 `AGENTS.md` §1、`SKILL.md`、`engineering.md`、`roles.md` 与 `easydev/README.md` 统一禁止改前预跑既有测试或构建（仅豁免新写复现/红测，以及无 CI/旧记录时纯重构在任务基线的隔离工作树跑单次定向既有用例），消除 `engineering.md` 原「或定向用例」与「基线未知」歧义。
- **禁同工作区重复启动同套或重叠测试/构建**：在 `AGENTS.md` §1、`SKILL.md`、`engineering.md`、`easydev/README.md` 明确同一工作区上同套或范围重叠的测试/构建在跑或已通过未失效时不得重复启动（`隔离工作树分片与性能对比多次采样不限`）；`agent-rules/antigravity.md` 收敛为仅保留宿主异步唤醒机制，不重复通用规则。
- **门禁与行为规约同步**：`scripts/check.sh` §9 新增 `AGENTS.md <-> engineering.md` 4 项同步短语及 `AGENTS.md`/`SKILL.md`/`engineering.md`/`roles.md` 关键短语校验；§3 新增 `easydev/README.md` 脑图 alt 与 `easydev-mindmap.svg` `<title>`/页眉版本号校验（修复 `2.4.13` 遗留的 `2.4.12` 漂移）；`tests/behavior.md` 更新 `B70` 与维护对应关系。
- **规则文档总量棘轮**：73797 → 73796 字节（-1）；`SKILL.md` + `references/*.md` 合计不得超过 73796 字节。

## 2.4.13 更新说明（2026-11-16）

完成全仓隐式状态机审计与实验套件边界收口，并补齐端到端回归测试；流程档位、`d/3`、`r/5`、三次修复上限与规则文档总量（73797 字节）均不变。

- **事务与事件状态收口**：`shell.py` 嵌套 `analyze()` 不再局部吞掉 `_CandidateFailure`，由外层候选事务统一回退；`swebench/run.py`、`swebench/protocol.py` 与 `agent_runner/adapters/codex_cli.py` 在 `turn.started` 时复位 `turn_completed=False`；`swebench/analyze_events.py` 不再把无 `id` 的 `item.completed` 折叠去重。
- **进程清理与守卫生命周期**：`process_control.py` 的 `SIGKILL` 阶段与 `SIGTERM` 对称检查组内存活后代，并为 `grace_seconds <= 0` 保留最小 `0.05s` 收割窗口；`agent_runner/runner.py` 守卫自检失败早退补齐 `"resolved": False`；`replay_read_guard.py` 预算探针改为原子写回 `policy.json` 并在 `try/finally` 内清理 `probe-home`。
- **续跑清理与 Transcript 解析**：`swebench/run.py` 的 `run_one` 重试前清理旧 `result.json`、`invalid-result.json`、`agent.patch`、`grade/` 及 `last-message.txt`，`calibrate` 开头清理旧 `manifest.json`、`task-baselines/` 与 `gold/`（全部通过后再写 `manifest.json`），`lock_protected_paths` 恢复前检查 `path.exists()`；`transcripts.py` 拆分 `_iter_lines` 的超时/大小截断标记并用 `fstat` 复核读取期增长，重写 `_tail_latest_user` 避免二次方重扫与短读错位，修复 `codex_records` 同 ID 合并残留 `status="requested"` 及多轮 `cwd` 锁死。
- **测试与文档**：`stubs/codex_stub.py` 新增 `invalid_events: "trailing_turn_started"`；`agent_runner/README.md` 校准 `prepare` 与 `run --overwrite` 说明；`test_cli.py`、`test_replay_read_guard.py` 与 `test_role_metric.py` 补齐对应端到端回归用例。
- **规则文档总量棘轮**：73797 → 73797 字节（0）；`SKILL.md` + `references/*.md` 合计不得超过 73797 字节。

## 2.4.12 更新说明（2026-11-16）

将可行性实验路径 `spike` 重命名为更直观通用的 `demo`（产物目录 `demo/`，仍标 `throwaway` 且不并入正式实现）；流程档位、`d/3`、`r/5`、三次修复上限与模型 schema 均不变。

- **路径更名**：`SKILL.md`、`README.md`、`references/workflow.md`、`references/design.md`、`references/environment.md`、`assets/easydev-mindmap.svg` 与 `tests/behavior.md` 中的 `spike`/`spike/` 统一替换为 `demo`/`demo/`。
- **规则文档总量棘轮**：73803 → 73797 字节（-6）；`SKILL.md` + `references/*.md` 合计不得超过 73797 字节。

## 2.4.11 更新说明（2026-11-16）

在保持渐进式披露与 `SKILL.md`（4993 B）零膨胀的前提下，引入按需触发的「深度追问」需求澄清机制，并同步行为规约与文档契约门禁。流程档位、`d/3`、`r/5`、三次修复上限与模型 schema 均不变。

- **深度追问澄清（按需触发）**：`references/design.md` 的 `选项式澄清` 新增 `深度追问（按需触发）` 小节，针对命中「启用门控」或「高风险边界」且缺少非目标、边界或可观察验收标准的任务（及显式需求梳理），取代单轮 ≤3 题限制，引入先查再问、沿决策树前沿逐轮追问（1–2 个高杠杆题）、四维边界压测与回放确认基线；`quick`、局部明确改动与非交互环境不启用（非交互由父节「未答默认」兜底）。
- **可达性与术语对齐**：`references/workflow.md` 的 `full` 编排流程补入 `深度追问` 锚点链接；「回放确认」与 `design.md` 原有「v1 冻结 / 施工闸」术语消歧，明确确认摘要仅作为 `design.md` 或施工的需求基线。
- **测试与文档同步**：`tests/behavior.md` 新增 `B72 深度追问澄清` 及维护对应关系；`tests/cases/design-gate/verify.py` 新增对应文档契约（确定性断言 198 → 199 项、文档契约 80 → 81 项）；`README.md`、`easydev-mindmap.svg` 与 `design-gate/README.md` 同步版本号与说明。
- **规则文档总量棘轮**：72581 → 73803 字节（+1222），用于上述深度追问机制与 `full` 编排锚点；`SKILL.md` + `references/*.md` 合计不得超过 73803 字节。

## 2.4.10 更新说明（2026-11-09）

复核外部全仓审计报告（34 条确定发现 + 10 条待验证风险）：确认并修复 15 项、按证据排除 15 项、降级并入待验证风险 2 项，另 2 项为已披露限制或未实施建议。流程档位、`d/3`、`r/5`、三次修复上限与模型 schema 均不变。

- **进程树清理（确认 P1，2 项）**：`process_control.py` 的 `terminate_process` 把组信号收紧为「leader 仍存活且身份核对通过」或「等待期间已跟踪的后代仍存活且仍在原组」；两者都不成立时不再向可能已被回收的 PGID 发组信号，残留成员只由按身份核对的 `_signal_known` 逐个处理。`agent_runner/adapters/codex_cli.py` 与 `swebench/run.py` 把 `wait_for_process` 放进 `try`、`terminate_process` 放进 `finally`，等待期间的 `KeyboardInterrupt` 不再跳过清理。
- **进程清理的残留限制（未关闭，需内核级边界）**：成员检查与发组信号之间仍有极小窗口（最后一个成员离组或退出后数值被复用）；等待阶段未观测到后代时，快照之后才 fork 的同组孙进程仍可能逃逸。两者都要靠内核成员边界才能同时保证（Linux cgroup v2、Windows 非 breakaway Job Object、macOS 容器或 VM 边界），当前实现选择「不向无法证明归属的 PGID 发信号」，并把清理可能不完整如实留在 `tests/experiments/process_control.py` 的注释与任务报告里。`agent_runner/adapters/codex_cli.py` 与 `swebench/run.py` 把 `wait_for_process` 放进 `try`、`terminate_process` 放进 `finally`，等待期间的 `KeyboardInterrupt` 不再跳过清理而泄漏孙进程。
- **SWE-bench 评分执行（确认 P1）**：`swebench/run.py` 的 `grade_patch` 改用 `process_control.run_captured` 跑 pytest（独立会话、进程树回收、超时记 `returncode=-1`），超时不再以 `TimeoutExpired` 打断、孙进程不再逃逸；`tests/experiments/swebench/README.md` 补上 `--base-url`/`--model`/`--reasoning-effort` 的默认依赖与覆盖方式。
- **固定补丁复验的黑盒验收（确认 P1）**：`public-contract-callers/acceptance.py` 新增 `rejects` 策略——三条 Web 身份行既不得抛未捕获异常，也不得用 `None`/空容器冒充拒绝，必须返回带 4xx `status` 的响应；三条请求身份行启用该策略，`solution.patch` 的 `handle_show_order` 同步改为捕获 `(KeyError, PermissionError)`，与 `verify.py` 的 `STRICT_API` 一致。证据：旧补丁在新验收下报 `missing request identity does not read order: unexpected KeyError: 'user_id'`，修正后复验 11/11 伪修复仍被拒绝。
- **入口分流的安全豁免（确认 P2）**：`easythink/SKILL.md` 的 frontmatter description 给「目标明确的执行任务」排除项补上「且无自伤、急性医疗或现实人身危险信号」限定，并写明出现这些信号时即使夹带执行任务也先按安全总闸响应；宿主仅凭 description 路由时不再跳过正文最高优先级的 `## 安全总闸`。
- **门禁脚本（确认 P2/P3）**：`check_think_rubric.py` 把覆盖矩阵与标签索引的提取限定在各自小节内（`### 最近执行覆盖矩阵`、`## 标签索引`），矩阵外的用例行不再制造重复行假阳性；`skill_version.py` 的降级解析器按 YAML 语义接受顶层注释与值行尾注释，与 PyYAML 分支结论一致；`models.py` 拒绝含首尾空白的 `model`；`check.sh` 的行尾空白扫描补入 `*.ps1` 与 `*.ini`；`smoke-install.sh` 的暂存残留检查先落文件再判断 `find` 退出状态，遍历失败不再被当成「无残留」。
- **Windows 规则同步（确认 P2/P3）**：`sync-agent-rules.ps1` 的 `Get-LinkType` 不再以 `Test-Path` 作存在性前置（悬空软链下该调用返回 `$false`），悬空软链可被识别并按目标校验，`-Apply` 恢复幂等自愈；AGY 专有目标的软链拒绝文案不再误用共享规则名称。
- **测试载体**：`version-gate` 新增顶层注释与值行尾注释两个用例（两个解析分支），`models-config` 新增 512 KiB 临界接受/拒绝、项目配置软链拒绝且不回退、`model` 首尾空白拒绝三项；`design-gate` 新增「单次审查转修复按目标路径记账」文档契约与 `B71`，确定性断言 197 → 198。
- **流程口径**：`workflow.md` 的单次 review/audit 转授权修复记账不再一律「其余记 `r=1`」——转 quick 只自查、不记正式轮次；根因在设计且命中设计门控时先按设计环节记 `d=1` 并升版复审，施工后的完整初审另记 `r=1`；根因在实现则记 `r=1`。
- **规则文档总量棘轮**：72419 → 72581 字节（+162），用于上述流程口径修正；`SKILL.md` + `references/*.md` 合计不得超过 72581 字节。

## 2.4.9 更新说明（2026-11-09）

补上「审查覆盖」与「终审」两处收口动作，减少本应在 normal / full 循环内关闭、却逃逸到独立审计的问题；并把文档校准固定为交付收尾门禁，避免代码与文档漂移后仍需人工单独对齐。流程档位、审查轮次上限（`d/3`、`r/5`）、三次修复上限与模型 schema 均不变。

- **审查覆盖账**：`review.md` 第 1 节新增「覆盖账」，要求审查者先于实现定位独立列出「要求/不变量 → 受影响入口（含本次未改使用方）→ 关键失败场景 → 证据位置」，未改使用方须注明发现方式（搜索词或调用链起点），写“无”须给搜索证据，写入者不预生成，返回时连同未覆盖项与原因；零发现同样给出。目标是把“查过且干净”与“没查”区分开，并让 A、B 改了而 C 漏改从需求侧可推导。
- **normal 轻量版与复审双问**：`roles.md` 审查角色第 1 条要求 normal 首审返回列出「未改使用方：…（或无）」并附发现方式，不建覆盖账、不加实例；normal 复审与 `workflow.md` 审查与修复第 4 条要求同时回答「原缺陷是否关闭」与「修复改变了哪些前提、哪些原先排除的路径需重新纳入」，normal 须以新证据重新确证仍属局部，full 拟通过时按新 diff 更新覆盖账。
- **终审定义与触发条件**：`workflow.md` full 编排流程补「（有修复时）最终完整审查」一步，并在审查时机与审查预算双写：终审仅在发生过修复时触发，无修复时首审即终审、不消费预留轮次；审查者与此前所有审查实例不同，首轮只给需求、验收、范围与已接受风险、基线、最终 diff 与证据，隐去历史问题清单、修复 diff 与作者解释，独立发现交回后再对同一实例补发清单对照且仍计同一轮，撤销首轮发现须附证据。`README.md` 预算节同步。
- **待验证风险最小确认（仅 full）**：`workflow.md` 处置表要求 full 中触发路径具体且潜在影响为 P1/P2 的线索由写入者做一次最小确认（纯调查不占尝试次数），成立转确定缺陷进入修复，不成立记关闭证据；未确认的 P2 线索在交付报告单列，不静默略过。normal 不适用。
- **去重**：`review.md` 证据与闭环、严重程度两处改为引用 `roles.md` 的代码审查口径与 P 级正源，避免同口径三写；P3 位置/代价口径以 `review.md` 第 4 节与 `roles.md` 审查角色为准，不在报告规则重述。
- **文档校准进入收尾门禁**：全局规则新增三处：§1 明确「受本次改动影响的既有文档校准属任务范围（§5），不算顺手整理」，堵住「任务只写功能 → 把校准 README/示例当越界」的例外；§5 新增「文档随改动校准」，触发条件为对外行为、公共 API 或 CLI 参数、配置项与环境变量、契约语义，要求在项目已有位置改直接受影响的部分，不重构无关文档、不新建未要求的文档结构，生成类文档改源头后重生，无公开行为变化须写明无需校准；§8 的最终回复新增文档校准状态一行。`engineering.md` 的最小充分实现与完成边界、`workflow.md` 的 full 编排与报告、`SKILL.md` 的 quick 核心同步该口径（受影响文档校准不进 quick 也不出 quick）；`check.sh` 第 9 节新增 §5↔`engineering.md` 同步短语门禁，`verify.py` 新增 1 条文档契约（完成边界；其副本树不含 `AGENTS.md`，故 §1/§5/§8 由 `check.sh` 第 9 节按原文短语核对），`behavior.md` 新增 B69 并标注只有文档契约载体。
- **纯文档与注释变更免跑代码检查**：`AGENTS.md` §1 新增一条硬约束——仅改 `.md`、文本说明、代码注释或与构建无关的说明文件时不跑代码测试、编译、构建与全量检查，也不为「确认基线」预跑，验证只做文档静态阅读或仓库既有文档校验（markdownlint、文档站构建），无对应工具直接交付，且提交、推送与「交付」字样不改变该判断；`engineering.md` 验证调度与证据、`SKILL.md` quick 核心（「交付前跑完整检查」改为「代码交付前跑完整检查；纯文档免跑」）、`README.md` 同步该口径，`check.sh` 第 9 节新增 §1↔`engineering.md` 同步短语，`verify.py` 新增 1 条文档契约，`behavior.md` 新增 B70（含「先验证当前代码库再改文档」判负）。背景：任务描述带「提交推送」时模型把提交当成代码交付条件反射，在文档任务里预跑全量测试。
- **审计复核修复（终审闭环、P0 缺口、去重与脑图数值）**：确认 11 项并修复 10 项、判不成立 1 项。① 终审与复审的预算冲突按「终审替代该轮复审」收口：`workflow.md` 流程图改为「有限修复 → 收口审查（有修复时为终审，同轮承担复审职责）」，审查时机与审查与修复第 4 条明确终审占该轮复审轮次、不再另起复审，预算表 `r/5` 计入列补终审；预算正文去掉「终审前须为最终完整审查预留」的循环引用，改为「完整初审与收口轮合计预留两轮」，`max(0, 3 - 已用轮数)` 不变，因此无需新增预算状态，`gate_model.py` 的初审 → 复审 → 收口状态机仍与实际轮次一致（故不判「模型与文档脱节」）。② 终审协议补审查者视角：`review.md` 新增「终审两阶段」小节（盲审首轮、第二阶段清单核对与撤销证据、合计一轮），`roles.md` 审查角色新增第 5 条指明终审实例职责。③ 待验证风险最小确认由 P1/P2 改为 `P0–P2`（原文漏 P0 与末轮「含潜在 P0/P1」自相矛盾）。④ `review.md` 报告规则新增「覆盖账格式」锚点。⑤ `workflow.md` normal 首轮验收补「未改使用方与发现方式」，与 `roles.md` 口径对齐。⑥ 去重：`review.md` 过滤噪音不再复写 P3 判据与位置代价，改引 `roles.md`（正源），原契约随之改为断言「不重复」。⑦ `easydev-mindmap.svg` 脚注棘轮值由遗留的 70121 B 修正为当前总量，并在 `check.sh` 第 10 节新增脑图数值与 `MAX_TOTAL` 的机械核对，防止再次漏同步。未采纳 1 项：抄录 `workflow.md` 的「无修复时首审即终审」到预算节造成的模糊已由 ① 消除，两处不再重复该推导。复核后另修三处细节：⑧ 「终审两阶段」由 `## 3. 审查强度与检查深度` 移到 `## 2. 审查类型与全仓审计`（协议归属，非强度维度），契约锚点随之改为第 2 节并禁止回到强度节；⑨ 中间复审补「剩余轮次充足时」并说明轮次不足直接由终审收口，杜绝满额增量下仍派发中间复审；⑩ 终审第二阶段改为「覆盖账已在首轮建立、按修复后的 diff 增补而不重建」，去掉沿用传统复审的措辞时序。
- **测试**：`tests/cases/design-gate/verify.py` 新增 12 条文档契约（终审触发与替代复审、终审预留轮次与预算表计入、P0 最小确认、终审两阶段协议位置与内容、中间复审轮次约束与覆盖账增补、审查角色终审入口、覆盖账字段与格式各 1 条、normal 首审与复审双问、文档校准完成边界、纯文档免测），确定性断言 185 → 197 项、文档契约 67 → 79 项；`tests/behavior.md` 新增 B68、B69、B70 并标注只有文档契约载体，审查者是否真按覆盖账调查、是否真做独立终审、文档任务里是否真不预跑无离线载体。
- **规则文档总量棘轮**：68521 → 72419 字节（约 +5.7%），用于「覆盖账」「终审」「P2 最小确认」「文档校准」「纯文档免测」与审计复核补写的终审协议、覆盖账格式、轮次边界及去重，未替换或削弱任何既有防线；`SKILL.md` + `references/*.md` 合计不得超过 72419 字节。

## 2.4.8 更新说明（2026-11-08）

调优并行分片与全仓审计缺陷上报上限，并同步全套测试载体与规约文档。流程档位、审查轮次、三次修复上限、预算算术与模型 schema 保持不变。

- **分片上限调整为 6**：`workflow.md`、`SKILL.md`、`README.md` 与架构脑图中的自判与用户指定上限统一由 5 片调整为 6 片；用户指定越界判定同步由「0、6」改为「0、7」；`behavior.md`（B58/B58n/B59）、`design-gate/verify.py` 文档契约与 `test_design_gate.py` 同步对齐。
- **全仓审计缺陷上报上限调整为 30**：`review.md` 全仓审计（audit 路径）与 `README.md` 正文发现上限由最多 20 条调整为最多 30 条；`behavior.md`（B16/B65）、`tests/README.md`、`tests/cases/README.md`、`b16.py`、`b67_review.py` 与 `test_cli.py` 同步对齐。
- **审计溢出测试夹具扩展**：`tests/cases/audit-overflow/` 的 `MAX_BODY_FINDINGS` 设为 30；固定夹具从 23 条扩展至 33 条（31 个 P1、2 个 P2），正文收录前 30 条、附录保留全量 33 条，溢出披露与严重度倒挂断言完整更新，25/25 项确定性复验全部通过。
- **规则文档总量棘轮**：维持 68521 字节；`SKILL.md` + `references/*.md` 合计不得超过 68521 字节。

## 2.4.7 更新说明（2026-11-08）

规则文本去重与术语消歧，外加分流判定与高风险降档确认的确定性测试。流程档位、审查轮次、三次修复上限、预算算术与模型 schema 均不变；并行执行小节未动。

- **quick 不再被外链拖进整份 `workflow.md`**：入口去掉 `workflow.md#尝试预算` 链接与「与尝试预算」，尝试预算核心句内联为「按根因或症状识别，换实例、模型级或编号不重置」；`workflow.md#尝试预算` 仍是完整说明。普通 quick 只读 `SKILL.md`。
- **术语消歧**：把模型升级序列的「阶段」统一改称「模型级」（0 级为初始配置，`upgrades` 依次为 1、2 级），「阶段」只留给交付阶段与阶段增量审查；删除补丁句「交付验收阶段不等于模型升级阶段」。涉及 `workflow.md`、`design.md`、`roles.md`、`environment.md` 与 `tests/` 内对应断言和文案。
- **去重，各指定一个正源**：P0–P3 定义以 `roles.md` 审查角色为正源（`review.md` 只补 full 必关项与 P3 口径）；用户指定低于「深」的降档确认以 `workflow.md` 分流判定为正源（`review.md` 改引用）；审查者实例隔离以 `roles.md` 为正源（`design.md` 改引用）；高风险纯文案豁免判定同 `workflow.md` 高风险边界（`design.md` 改引用）；normal 交接不再重复 `**[P级] 简短标题**` 格式（以 `roles.md` 为准）。
- **长条件句改表格与条目**：`workflow.md` full「谁来写」改为自上而下取第一条的判定表；`SKILL.md` 全程约束拆为 6 条；入口高风险简写补「并发」「生产日志」，并链接到 `workflow.md#高风险边界`；删除 1.x 旧语境句「normal 是实现路径，非聊天长度档」。
- **测试**：`gate_model.py` 新增 `decide_route`、`second_view_signals`、`full_conditions`、`decide_review_intensity`，`verify.py` 新增 31 条分流与降档确认用例（第二视角信号 1–4、「现成检查」限定为改动前已存在、高风险尚未核实不当作已排除、交互/非交互下指定低档位的暂停披露/放宽确认/按 full 报告偏离、设计门控不反向升级）和 5 条文档契约；原尝试预算链接契约改为内联契约，`behavior.md` B01/B25/B25q/B60 与 `fold-eval.md` 随术语同步。
- **审计复核修复**：全仓审计复核后修复确认缺陷，并统一高风险三态、术语与文档计数。设计门控模型禁止在施工闸前用 `resolve_findings()` 核销设计缺陷，升版重审的结果替代旧版本结论，受阻轮允许原版本重派，定向复审必须有新的修改/修复证据且按复审 `findings` 更新未决项；`decide_gate` / `decide_route` / `decide_review_intensity` 统一兼容高风险布尔与三态，并补纯注释/文案豁免；B01 收紧为普通 quick 只读 `SKILL.md`，读取 `workflow.md` 判负；`audit-overflow` 增加正文满额、正文/附录去重与跨区严重度不倒挂校验；`models.py` 在注入 env 缺少 HOME 时回退内置默认而非宿主家目录；`sync-agent-rules.sh --check` 对缺失/非普通目标统一退出 1；`smoke-install.sh` 的 `mktemp` 改用 `${TMPDIR:-/tmp}` 模板；`check_think_rubric.py` 校验 TR/NT/BH 三组全量范围并拒绝重复矩阵行/标签定义；`check.sh` 无 PyYAML 分支拒绝未知顶层键；`skill_version.py` 降级分支支持块标量头行尾注释与两种指示符顺序；SWE-bench 先校验调用有效再抓取 patch，并移除未使用的 `stdout.log`；同步 README/SVG/behavior 的门控、局部 P2、敏感基线、锚点与术语。排除 5 个不成立或无行为影响的子项：`to_full_budget` 未继承发现计数、`render_audit` 覆盖声明（已由独立验收拒绝）、注入 env 的 `~` 展开、`SMOKE_TMP` 指定目录重入、链接检查围栏/递归 glob（当前无未覆盖文件）。回归载体：design-gate 172→185 项、契约 66→67 条，audit-overflow 22→25 项，models-config 新增 1 条 env 隔离回归，version-gate 新增 1 条带注释块标量回归。
- **规则文档总量棘轮**：68553 → 68521 字节；`SKILL.md` + `references/*.md` 合计不得超过 68521 字节。

## 2.4.6 更新说明（2026-11-08）

修复 Gemini 全仓审计与 easydev full 完整初审中经复核确认的 18 项缺陷（4 项 P1、8 项 P2、6 项 P3），并对 6 项判为不成立或无需改动；另有 8 条改进建议未实施。流程档位、审查轮次、三次修复上限与模型 schema 不变。

- **normal 放行漏洞（P1）**：`gate_model.NormalReviewFlow._is_immediate_full` 只对 `in_scope` 为真的 P2 判「未确证局部」，触及公共契约或数据语义的 P2（`in_scope` 为假）既不算局部 P2 也不立即转 full，被过滤后直接报「normal 完成」。改为「P2 且未确证为局部 P2 即立即转 full」。实测旧代码 `findings=[{"severity": "P2", "in_scope": False}]` 得 path=normal、「normal 完成」；修复后转 full、`r=1/5`。
- **升版脏现场（P2）**：`Budget.rework` 先在关闭施工闸、清冻结标记并记录变更后，才判 `d/3` 与剩余 `r`，两个失败路径都会留下「已升版未审」的脏账本。改为两个停止条件（`d/3` 用尽、剩余 `r<2`）均先于任何状态改写；回归断言 `rework_count == 0`、`design_reviewed` 与 `gate_open` 保持原值。
- **配置读取隔离（P1 三项，`scripts/models.py`）**：`user_config_path` 在 POSIX 下忽略注入的 `env["HOME"]` 而读宿主家目录 → 注入优先；`_read_config` 只信 `st_size`，特殊卷或并发追写可绕过 512 KiB 上限 → 补实际读取长度判定；Windows 无 `os.O_NOFOLLOW` 时软链配置被当普通文件 → 无该标志时用 `os.path.islink` 显式拦截。三条在旧实现上均实测失败（读宿主家目录 / 软链被接受 / 超限被接受），修复后通过。
- **静默未收集的测试（P2）**：`engineering.md` 测试入口补「既有入口只收集 `TestCase` 时，新测试须仍能被它执行，否则暂停请示迁移入口」，堵住沿用 `unittest discover` 仓库时 pytest 风格新测试不被执行却报通过。AGENTS.md §6 的「不新写 `unittest.TestCase`」是硬基准，本技能不放宽，只要求暂停请示。
- **死参数清理（P2）**：删除 `validate_config` 上从未被引用的 `partial_roles` 形参（原注释声称供 machine context 合成校验，实际无条件校验必需角色），仓内五处调用均为单参；JSON schema 本身未变。
- **normal 转 full 的 `d/3` 继承与重入 `full` 历史设计账（P2）**：`workflow.md` normal 流程改为「继承发现、尝试、已用审查与候选评审（转 full 后记入 `d/3`）」；`design.md` 候选方案评审明确 `quick / normal` 实现路径候选默认最多用 1 轮，第 2 轮须用户明确要求并接受转 `full` 后无升版重审余量（纯 `design` 路径仍按至多 2 轮独立评审执行）；`gate_model.NormalReviewFlow` 与 `Budget` 补齐 `record_candidate()`、`to_full_budget()`、`prior_design_reviews`（`prior_d`）、`prior_r` 与 `prior_candidate_rounds`，覆盖 `normal -> full` 与 `full -> normal -> full` 继承且不把历史设计审查误算为候选轮次。
- **入口闭环与局部去重**：`SKILL.md` 补 `选项式澄清`（现见 `references/clarify.md`） 锚点链接并将尝试预算核心语义（「同根因跨阶段最多三次有新证据的候选修复（调查与环境故障不计）；失败先取证，三次仍失败即停」）内联至入口，`workflow.md` 阶段增量审查上限公式由恒等冗余的 `max(0, min(3, 5 - 已用轮数 - 2))` 化简为 `max(0, 3 - 已用轮数)`，合并 `design.md` 设计者暂停重复条款与 `roles.md` 开发者测试冗余修辞。
- **降级句主谓（P2）**：`workflow.md`「重入 full 不退还 `d/3`、`r/5`，也不重新获得 normal 审查」自相矛盾（处于 full 时无「重新获得 normal 审查」对象），改为「重入 full 不退还……，降级回 normal 也不重新获得已用的 normal 审查」。
- **quick 生成产物与逃生舱（P2）**：`SKILL.md` quick 执行核心补「不手改生成产物，改源头后重生；不用 `any`、空 catch 逃生舱写法」，quick 只读本页时不再缺这两条硬约束。
- **审查包产物名（P3）**：`environment.md` 产物清单补 `review_pack.md`，自查降级审查包不再缺固定名、不会被当 throwaway 清理。
- **门控升级措辞（P3）**：`design.md`「升级进入」补「升级至 full 后」，与 workflow「不能用门控反向升级」对齐。
- **凭据时序（P3）**：`engineering.md` 把「疑似凭据泄露先告知用户」改为「疑似密钥或凭据立即停止打印与落盘，先告知用户」，避免先落盘再告知。
- **正例格式（P3）**：`review.md` 确定缺陷正例补「场景与影响」标签，与报告规则的四要素一致。
- **口径漂移（P3）**：`tests/behavior.md` B63 由「分派按 B48 优先级读一次」改为「normal 开工先按 B48 优先级核实一次」，与 2.4.5 开工硬门一致。
- **全仓审完的报告被误判（P3）**：`audit-overflow/verify.py` 的 `audit_errors` 无条件要求覆盖记录同时含 `reviewed/partial/unreviewed`，使全仓顺利审完（全部 `reviewed`）的合法报告被判不合规。
- **部分审计被逼造 partial 片（P2）**：上一版把三状态要求收窄为「含 `partial`/`unreviewed` 的报告」，仍会拒掉「只有已审与未审片」的合法部分审计（`statuses = reviewed+unreviewed` 时被要求补 `partial`）。改为只校验状态取值属于三种枚举，保留「局部片须列未覆盖范围、未审片须列原因、有缺口不得称全覆盖」，并单独断言固定夹具演示三种状态；三个旧「缺一种状态即拒绝」用例按新语义改为正例，新增非法取值拒绝用例。旧载体验证：上一版 4 项判负、更早的无条件版 5 项判负（含上述两个失败路径），现 20/20。
- **漏列分片仍可声称全覆盖（P2，full 完整初审）**：上一版放宽三状态后没补上真正的逐片完整性核对：`full_coverage` 正例只列 `api/ops` 而漏了 `core`，仍被当作全仓审完；把 `coverage` 清空并保留 `coverage_claim=complete` 也能通过。改为按**独立分片清单**（`FIXTURE_SHARDS`，可含零发现分片）核对每片都有覆盖记录，并新增「漏一片」「空覆盖称 complete」两条拒绝用例；三个“不要求三状态同时出现”的正例改为保留分片、只改状态。旧载体验证：去掉分片检查后该两条均报 `mutant was accepted`，现状 22/22。
- **判为不成立或不改**：入口自问清单（同页 full 行与「高风险边界」句已覆盖）；`engineering.md` 作者争议（workflow.md 审查与修复第 3 条已要求主代理核实、作者不得自闭）；`repo_root` 纯空白（无实际影响，按「犹豫从简」不加防御）；`audit-overflow` 的 `record: "appendix"`（指报告附录，与 `findings.md` 并存不矛盾）；`smoke-install` 场景 3 只测 easythink 软链（同一映射机制，easydev 安装由场景 4/5 覆盖）。
- **回归载体**：design-gate 新增 7 条行为断言与 7 条文档契约（127 → 141 项，契约 55 → 62 条，README 计数同步，pytest `test_design_gate.py` 增至 38 项），覆盖 `in_scope` 为假转 `full`、升版脏现场拦截、`normal -> full` 候选与审查继承、`full -> normal -> full` 历史设计预算继承与候选计数分离；models-config 新增 3 条读取契约均在旧实现上判负；audit-overflow 新增 5 条正例、3 条拒绝与 1 条夹具状态断言（16 → 22 项），上一版与更早版本载体均实测判负。
- **总量**：规则正文 68298 → 68663 → 68553 字节，MAX_TOTAL 68298 → 68553（经第二阶段去重后较 68663 净减 110 字节，SKILL.md 为 4969/5000 字节）；`check.sh` §10 标题同步为「默认只减不增，扩容须记入 CHANGELOG」；后续 SKILL.md + references/*.md 合计不得超过 68553 字节。

## 2.4.5 更新说明（2026-11-07）

分派前取角色模型从「按需」提为硬门，并把读取时机前移到非 quick 开工：入口要求先核实角色配置再决定自任设计与写入，未核实不得假定 `inherit`；环境模块要求交付报告列出各角色实际生效模型，并明确工作区外配置须用宿主读取工具、权限被拒不得当作不存在。流程档位、审查轮次、三次修复上限、模型 schema 不变。

- **开工硬门**：SKILL.md 全程约束把「需要独立设计、独立审查或指定模型委派而无委派能力时」改为「除 quick 与单次只读审查外，开工先按 environment 核实角色配置；未核实不得假定 inherit 自任设计或写入，任何分派都以核实值为准」。只绑「分派前」会因果倒置：主代理假定 inherit 自干设计写代码时零分派，永不触发读取，配置里的 `designer`/`developer` 被静默忽略。例外只留 quick 与不分派的单次只读审查，与 `tests/behavior.md` B63 一致。
- **取消延后读取**：environment.md 模型配置首句由「仅在真正分派或用户要求查看/调整配置时读取」改为「开工前必读，例外见入口；分派前按角色取模型与深度」。
- **编排口径同步**：workflow.md normal 流程与 full 编排原写「分派前按模型配置选/取模型」，与入口开工硬门前后矛盾，改为「开工先…核实角色模型（与深度）」；未命中设计门控的 full 任务不再能施工到送审才首次读配置。
- **生效模型可观测**：environment.md 分派与生效核对要求交付报告列出各角色实际生效模型，仍以工具返回值为准、确无记录标未知。
- **沙箱不当作不存在**：environment.md 失败处理补「工作区外配置优先用宿主读取工具；权限被拒按不可读处理，不得当不存在」。仅靠「不可读时暂停」接不住沙箱：父目录不可读时存在性检查静默为假，错误从不浮现为「不可读」。
- **主语修正**：environment.md 字段规范 designer 句恢复受限主语（「所配模型不可用时暂停设计分派」），避免「`inherit` 不可用」的语义反转。
- **候选作者角色**：design.md 设计者小节明确核实配置缺省才是 `inherit`；候选方案评审补候选作者按 `designer` 配置；review.md 全仓审计补分片与主审按 `reviewer` 取模型。
- **回归载体**：design-gate 契约由 49 项增至 55 项、断言 120 → 127，机制自检 11 组；契约拆为开工硬门、开工前必读、生效模型报告、沙箱不当作不存在、normal 与 full 开工核实六条，生效模型针脚收到 `### 分派与生效核对`；机制自检新增「开工核实角色配置搬到按需加载必须判负」。README 计数同步。
- **验证**：`bash scripts/check.sh` 十一节全过；design-gate 127/127；version-gate、models-config、audit-overflow、public-contract-callers 全过；pytest 三套件 53 + 91 + 54 全过；开工硬门、开工前必读、生效模型报告、沙箱不当作不存在、normal 与 full 六条契约还原旧措辞后均实测判负。未验证：`scripts/smoke-install.sh`（本地沙箱拒写临时目录，CI 覆盖）。
- **总量**：规则正文 68345 → 68298 字节，MAX_TOTAL 68345 → 68298（棘轮下调，未新增额度）；后续 SKILL.md + references/*.md 合计不得超过 68298 字节。

## 2.4.4 更新说明（2026-11-06）

只读审查与审计不再被“交付前跑完整检查”误触：入口、全局规则与 review.md 三处把「不改代码」与「不跑全量测试、构建与全仓检查」对齐，入口上限提到 5000 字节。流程档位、设计与审查轮次、三次修复上限不变。

- **入口显式排测**：SKILL.md 分流句在「只交产物」后补「只读路径不改代码、不跑全量测试、构建与全仓检查」，堵住把报告交付读成代码交付的误读；入口上限 4700 → 5000 字节（用户授权）。
- **全局规则收窄**：AGENTS.md §1 把完整检查限定为「代码交付前」，并新增只读任务条款：review / audit / plan / design 不改代码、不跑全量测试、构建与全仓 Lint／类型检查，验证取静态阅读与既有证据，需实跑时等用户授权。审查报告属产物，不再是触发全量回归的「交付」。
- **审查只读边界**：review.md §5 保留「安全只读命令」限定，并把全量测试、构建与全仓检查排除在外；动态验证仍交写入者附命令与输出。同段收紧隔离句表述，抵消部分新增篇幅。
- **回归载体**：design-gate 新增两条契约（入口与 review.md §5 各自把只读路径排除在代码改动、全量测试、构建与全仓检查外），列表契约 46 → 48 条、合计 118 → 120 项；已实测句子移出小节时对应契约判负。
- **总量**：规则正文 68291 → 68345 字节，MAX_TOTAL 68300 → 68345（本轮净增 45 字节为全仓检查与安全限定词；入口扩容额度另按用户授权）；后续 SKILL.md + references/*.md 合计不得超过 68345 字节。

## 2.4.3 更新说明（2026-11-06）

收窄改前预跑与基线判定口径：明确不预跑全量测试，需区分既有缺陷与新回归才跑相关范围；纯重构与边界检查优先取既有状态证据，不为确认基线跑全量套件；环境基线消歧为文件快照。模型配置 schema、运行时依赖、设计与审查轮次、三次修复上限不变。

- **改前检查收窄**：SKILL.md 开始工作明确「不预跑全量测试，需区分既有缺陷与新回归才跑相关范围」，避免大模型将 Git 状态基线与相关测试要求误读为动工前执行全量套件。
- **重构基线来源**：engineering.md 纯重构明确基线状态来源于 CI、用户告知、既有运行记录或定向相关用例，无证据时不宣称基线通过，不为确认基线跑全量套件；行为边界在基线状态未知时先取最便宜的可用证据，不升级为全量预跑。
- **环境快照消歧**：environment.md 明确开工记录基线提交仅指提交与原内容快照，不含构建测试结果。
- **做减法与总量控制**：为容纳收窄说明，在工程实践验证调度与排障段落做等量减法；SKILL.md 4595 → 4656 字节（入口上限 4700 字节，余量 44 字节）；规则正文合计 68165 → 68264 字节（MAX_TOTAL 保持 68300 字节不变；后续 SKILL.md + references/*.md 合计不得超过 68300 字节，正文余量 36 字节）。

## 2.4.2 更新说明（2026-11-06）

并行从评测准入改为按内容判断 1–5 片，用户指定优先；normal 仍单写，full 并写保留独立性、隔离、停写、集成和最终检查门槛。模型配置 schema、运行时依赖、设计与审查轮次、三次修复上限不变。

- **判断与片数**：不再以串并行对照评测作为正式任务前置；写集、结果依赖、冻结契约、独立验证和调度开销共同决定并行。1 片即串行，越界片数不执行，不为凑满 5 拆片；高风险默认串行，例外需用户明确要求该高风险并行并记录风险、隔离和恢复。
- **写安全与诚实声明**：每片唯一写入者，构建/测试用独立工作树及隔离资源；主代理收齐各批停写确认，单一集成者逐片核对基线 diff，失败片不当完成片集成，分片验证不替代最终完整检查。账本改记判断依据、风险与隔离、实际并发证据，串行包装不得称并行。
- **载体同步**：更新 B58/B58w/B58p/B59 并新增 B58n；文档列表契约 39 → 46 条，机制自检 8 → 10 组，CLI 负例同步新门槛及片数/高风险/证据/停写/可选观测。角色折叠仍需评测；并行收益观测改为可选，不作为启用条件。
- **体积与上限**：依据 2026-11-05 用户对话对本次并行调整及「规则上限 +15% 以内」的授权（规则正文不超过 75096、入口不超过 4830），为加入判断门槛、片数、写安全与真实证据要求按实际增量取整；SKILL.md 4411 → 4595 字节，入口上限 4450 → 4700；规则正文合计 66373 → 68165 字节，MAX_TOTAL 66500 → 68300；后续 SKILL.md + references/*.md 合计不得超过 68300 字节。入口余量 105、正文余量 135；未一次用满授权额度。

验证记录：施工完成后实测，日志目录 `/tmp/easydev-par-2026-11-05/logs/`。`bash -n scripts/check.sh` 与仓库根 `bash scripts/check.sh` 均 exit 0（`SKILL.md` 4595/4700、规则正文 68165/68300、四处版本 2.4.2）；`bash tests/cases/design-gate/run.sh` 118/118，其中文档契约 46 条列表加 1 条门控项数检查共 47 条 OK 行、机制自检 10 组；`audit-overflow` 16/16、`models-config` 全部通过、`version-gate` 通过（本机未装 PyYAML，只跑降级分支）、`public-contract-callers` 固定补丁红绿与 11 类伪修复拒绝通过。pytest 用 `/tmp/easydev-venv/bin/python`（3.12.15，pytest 8.4.2，与 CI 固定版本一致）：`test_role_metric + test_design_gate` 53 passed、`agent_runner` 91 passed、`swebench` 54 passed，合计 198 passed（较 2.4.1 的 193 增 5，对应新增 5 组变异参数）。`SMOKE_TMP=/tmp/easydev-smoke-par bash scripts/smoke-install.sh` exit 0（默认 `mktemp` 在本机沙箱被拒，改用脚本自带 `SMOKE_TMP`）。独立施工审查通过（`r=3/5`）；验收缺口由标注「回放」的决策记录补齐 31 例（B58n 17、B58w/p 11、B59 3，`/tmp/easydev-par-2026-11-05/replay/b58-replay-record.md`），回放只验证「读到规则能正确判定」，不是真实行为回放。

未验证：真实 5 片写入与调度排队、跨宿主并发行为、真实提速测量（未做串并行基线）、真实用户目录安装后宿主加载、CI 结果均未实测，不宣称并行收益或通用并行能力已验证；`smoke-install.sh` 只覆盖脚本自建临时 HOME 的安装契约。并行只压缩彼此独立的片，不减少审查轮次与设计收敛。

## 2.4.1 更新说明（2026-11-05）

关闭深度审计的 7 项确定发现；模型配置 schema 与运行依赖不变，修复 3 次、d/3、r/5 上限不放宽。

- **quick 专项验证**：入口列出性能比较/收益声明与未知外部测试能力的必读例外，链接工程验证小节，不因此升级 full。
- **棘轮双写修复**：先将额度校验限定在与 SKILL 版本一致的最新发布小节，历史额度不再满足当前双写，再调整本版体积上限。
- **规则与记录修复**：错误堆栈先脱敏，疑似凭据泄露先告知；声明模型配置文件类型、大小、重复键、相对路径及不回退口径；完整审查/审计记录保存为任务目录 findings.md，未归档前保留并在交接提供路径。
- **行为与载体同步**：B64 的纯措辞豁免只限门控第 5 项，跨两包仍启用设计；B50/B56 明确 quick 专项加载；固定 B67 审查夹具只接受 P3，增加仅改 P2 的 CLI 负例。design-gate 增加跨包对照、quick 入口契约与机制自检。
- **建议裁定**：S-1..S-4 本次不采纳：既有预算规则已覆盖轮次，恢复字段与返回协议统一另行处理，README 只同步本次受影响声明，避免扩展修复范围。
- **体积与上限**：依据 2026-11-05 用户对话授权（总量上限不超过 75096、入口上限不超过 4830），保留既有规则信息以补齐审计缺口；SKILL.md 4198 → 4411 字节，入口上限 4200 → 4450，余量 39；规则正文合计 65301 → 66373 字节，MAX_TOTAL 65301 → 66500，余量 127；后续 SKILL.md + references/*.md 合计不得超过 66500 字节。

验证记录：A-2 红绿在独立副本 `/tmp/easydev-a2-red/repo` 实跑：只把 `MAX_TOTAL` 改为 131715、当前 2.4.0 小节仍写 65301 时 exit 1，报错指向「当前版本 2.4.0 小节」；当前小节同步 131715 后 exit 0。最终 2.4.1 快照另跑三组集成：只把上限改为 70000 时 exit 1；前言围栏伪小节与缩进历史标题两组红态各 exit 1，按列 0 恢复后各 exit 0；同一红态文件上旧版全文 grep 仍 exit 0，证明历史额度不再满足当前双写。B67 新增 P2 负例在旧 `ALLOWED_SEVERITIES` 下失败（实际 returncode 0、期望 1，即 P2 被放行），改为只接受 P3 后 `python3 -m pytest tests/experiments/agent_runner/test_cli.py -k b67_review -v` 4 passed。新 quick 契约在旧入口上使 `bash tests/cases/design-gate/run.sh` exit 1（缺新触发词与两个锚点），入口改后 109/109 通过，两组机制变异分别判负为「缺 [」与「已废弃措辞」。§3 固定表 36 条与补充/反向 B01–B06、C01–C03 加追加边界共 53 条 awk 输入全部符合预期（B03 为 1、C03 为 0）。A-5 四条读取契约用 `models.select` 在隔离数据上 10/10（软链、524288/524289 字节、重复键、相对路径 + `repo_root`）。最终快照：`bash scripts/check.sh` exit 0（4411/4450、66373/66500、四处版本 2.4.1）；design-gate 109/109、audit-overflow 16/16、models-config 全部通过、version-gate 通过（本机未装 PyYAML，只跑无 PyYAML 分支）、public-contract-callers 固定补丁红绿与 11 类伪修复拒绝通过；pytest 48 + 91 + 54 passed（193 passed，pytest 8.4.2）。日志目录 `/tmp/easydev-fix-2026-11-05/logs/`。

未验证：B50/B56 的真实模型加载与能力探测行为、B64 的真实模型分流、B67 的真实模型定级与只读行为均未做真实宿主回放；替身与确定性检查只验证验收机制。未核验用户配置升级模型是否在实际委派工具完整清单中，也未跨宿主核验 antigravity 档位及非推理模型 off 映射；不修改个人配置。已安装用户副本更新与宿主实际加载未实测，Windows/Linux 差异以对应 CI 或宿主实测为准。`bash scripts/smoke-install.sh` 原样执行被沙箱拒绝（`mktemp` 在 `/var/folders/...` 下报 Operation not permitted），改用脚本自带 `SMOKE_TMP=/tmp/easydev-smoke-home` 后 exit 0，仅覆盖脚本自建临时 HOME 的安装契约。本机 `python3` 缺 pytest，pytest 相关命令改用 `/tmp/easydev-venv/bin/python`（3.12.15，pytest 8.4.2，与 CI 固定版本一致）。CI 尚未运行，不以 CI 覆盖声明通过。

## 2.4.0 更新说明（2026-11-05）

按审计结论修复宿主契约漂移、分档与施工闸口径、测试底线与交接可执行性。`models.json` schema 收紧：移除无宿主依据的 `none`/`ultra`，新增 `off`；修复 3 次、`d/3`、`r/5` 上限不放宽。

- **宿主契约对齐**：`reasoning_effort` 枚举与宿主 thinking 集合对齐（`off/minimal/low/medium/high/xhigh/max`），明确须为目标宿主实际支持的档位、非推理模型只有 `off`；`scripts/models.py` 同步为唯一 schema，校验器拒绝 `ultra`。
- **测试底线不放松**：仓库约定只可调整测试入口、命令与目录组织；测试层级（只写用户视角端到端、不写单测）与不用 mock 隔离内部不可让渡，冲突时暂停请示。补齐 AGENTS.md §6 的「先读仓库测试说明」与「不新写 `unittest.TestCase`」。
- **分档与能力降级**：入口自问补第四条「用户是否要求独立审查」；quick 行补「无第二视角信号」；能力降级只约束需要独立设计、独立审查或指定模型委派的路径，普通 quick 不再因无子代理暂停。
- **施工闸与完成判定**：施工闸、full 闭环与设计停止条件统一为「必关项（P0/P1、范围内 P2、验收缺口）」，不影响验收的 P3 记录后放行。
- **复审与交接**：只有设计或实现实例审自己参与产出的版本算自查，独立审查实例可复审；主代理作唯一写入者不因此降级为自查；交接补宿主 agent 名映射，不把 `developer`/`designer` 当宿主 agent 名。
- **预算与工作区**：尝试预算统一为「同一问题最多 3 次」；工作树创建给出可执行路径（主代理 `git worktree add`、委派用宿主工作树选项）与 `origin/<default>` 基准；任务目录不假设宿主必有 artifact/scratch 目录。
- **候选评审与审计**：补齐 quick/normal 实现路径的方案对比预算（至多 2 轮，不占 `d`/`r`，转 full 记 `d/3`）；audit 路径要求核对宿主能力、枚举、路径与全局规则声明漂移；audit-only 的「深」以静态完整链路追踪代替动态验证并列出未覆盖范围。
- **测试同步**：design-gate 文档契约 34 → 38 条（施工闸必关项、重审前置范围、入口第四信号、effort 档位）；models-config 增加 `off` 合法与 `ultra` 拒绝；`tests/behavior.md` 的 B01/B07/B13/B25/B51/B66 补对照。
- **体积与上限**：`SKILL.md` 4200 → 4198 字节（入口上限 4200 不变）；规则正文合计 65301 字节。为落地上述审计修复，`MAX_TOTAL` 调整为 65301，后续 `SKILL.md` + `references/*.md` 合计不得超过 65301 字节。

验证记录：`bash scripts/check.sh` 11 节全部通过（含链接/锚点、版本一致、MAX_TOTAL 棘轮、AGENTS.md §5/§6 同步）；design-gate 105/105、audit-overflow 16/16、models-config 26 项检查与来源选择全部通过、version-gate 通过、public-contract-callers 固定补丁红绿与 11 类伪修复拒绝通过；`python3 -m pytest` 192 passed（236s，pytest 8.4.2）。证据日志：/tmp/final_check.log、final_gate.log、final_models.log、final_ver.log、final_audit.log、final_pcc.log、final_pytest.log。

未验证：`scripts/smoke-install.sh` 在本机被沙箱拒绝（`mktemp` 在 `$TMPDIR` 返回 Operation not permitted），本地未执行，由 CI 安装冒烟作业覆盖；未运行真实模型折叠/并行评测。

## 2.3.0 更新说明（2026-11-05）

系统收敛规则边界，消除流程冲突，健全外发安全、执行回退与设计角色契约。`models.json` schema 与配置不变；尝试 3 次、`d/3`、`r/5` 上限不放宽。

- **外发安全门槛**：项目配置新增供应商列为敏感代码外发，实际分派外传代码前必须暂停向用户披露并取得明确授权；规范已授权集合判定，不误判宿主默认与未触发的 upgrades。
- **高风险防线与降级收敛**：强化高风险边界档位与审查强度下限防线；明确经披露确认的用户风险接受记录为未覆盖风险，不伪称技术反证成立的降级；并行写入恢复严格串行放行门槛，未放行默认串行并在账本记录放行依据。
- **设计者组合与施工闸**：理顺模型不可用暂停、用户禁止委派兜底与 inherit 兜底的优先级正交分支，对齐测试用例期望；宿主无委派能力时先暂停报受阻，用户明确授权自查或豁免后再继续；明确设计审查缺陷由设计者升版修订，避免施工阶段无效等待。
- **角色体系与兼任契约**：补齐设计角色与候选方案作者契约，消解与“设计者可兼任实现者”的冲突；开发角色与工程实践全面同步项目约定优先与单测试入口原则。
- **集成回退与产物规范**：修复 fast-forward 后重验失败的回退规程（集成分支修复或经授权以基线 SHA 重建）；敏感基线路径记录覆盖无账本任务；统一 force 授权口径；增量审查公式设 0 下界；统一建议通道 `[建议]` 格式；补齐 `plan.md` 产物。
- **体积与上限**：`SKILL.md` 4185 → 4200 字节（入口上限 4200 不变）；规则正文合计 63534 字节。为收敛安全与回退边界、补全设计角色契约，`MAX_TOTAL` 调整为 63534，后续 `SKILL.md` + `references/*.md` 合计不得超过 63534 字节。

验证记录：design-gate 101/101、audit-overflow 16/16、models-config、public-contract-callers、version-gate、安装冒烟脚本与 `bash scripts/check.sh` 11 项全量自动化门禁全部通过。

## 2.2.0 更新说明（2026-11-05）

补齐 2.1.0 起的规则与测试漂移，并收敛并行执行边界。`models.json` schema、用户配置与 `scripts/models.py` 不变；尝试 3 次、`d/3`、`r/5` 上限不放宽。

- **委派与门控同步**：主代理设计不再额外强制委派施工；必须委派由 developer 的模型/深度与模型升级阶段决定。仅实施实例接力不触发“多阶段施工”，独立验收阶段才参与判定。同步 gate_model、HOST_CASES/GATE_CASES、B60 与用例说明。
- **状态机修复**：设计升版立即关闸并使旧施工审查失效；无完整初审、修复未复审、实现或验证依赖变化时不得宣布完成。normal 发起审查或修复前核对历史预算，转 full 后不再接受 normal 修复；受阻设计经新一轮有效审查可恢复。
- **并行范围与放行**：normal 单写，允许只读并行；full 的并行写入需对应宿主与任务类型的对照评测通过记录，未放行默认串行，明确授权的隔离评测不等于正式放行。独立片不依赖其他片尚未完成的结果；记录冻结契约、写集与验证依赖，默认宽度不超过 3。
- **验证与集成**：构建/测试并行默认隔离工作树及资源；保留共同任务基线（含未提交与未跟踪），只返回各片自己的 diff。分片范围验证不替代最终交付；主代理协调停写、共享写点与完整检查后终审。依赖变化使证据失效；越界先停片调查，初次集成失败先取证，候选修复才计次，同因跨片共享预算。
- **流水线与升级**：可选增量审查余量耗尽后收齐改动终审，强制前置契约审查不得延后；失效审查不退还轮次。模型升级暂停本任务并行，保留现场、配置与预算后串行交接。
- **评测协议**：折叠对照固定实际模型/深度，仅比较模型阶段 0 的开发委派；升级后两臂都遵守配置。并行对照固定实例数与资源，只改变执行重叠；normal 为单写对照，补脏基线、停写、依赖失效与预算场景。不新增运行时配置键。
- **回归保护**：新增 pytest 风格公开 API 与 CLI 回归 `tests/experiments/test_design_gate.py`，纳入现有 CI pytest 作业；不迁移原 case runner。文档契约 25 → 34 条，新增委派、门控、单写、历史预算、并行放行、依赖失效、停写与任务基线保护；既有 6 组契约机制自检保留。此前 CHANGELOG 所称“锁定旧委派/单写句式的断言”实际不存在，缺口在本版补齐。
- **体积与上限**：`SKILL.md` 4199 → 4185 字节（入口上限 4200 不变）；补丁初稿规则正文 55674 字节，修订后 57383 字节。为补齐隔离、停写、证据失效、预算与基线安全边界，`MAX_TOTAL` 调整为 57383，后续 `SKILL.md` + `references/*.md` 合计不得超过 57383 字节。

验证记录：原 design-gate 基线 89/89 通过；新增公开 API 用例在修复前 13 failed、9 passed，失败对应废弃规则与状态边界。修复后该用例 30 passed，design-gate 98/98；`bash scripts/check.sh`、安装冒烟、五个 case 脚本通过。全量 `python3 -m pytest` 192 passed。

未验证：两次独立审查均因宿主用量受限未完成（第一个子代理直接受限，第二个长时间未产出后已停止），本次交付只含主代理自查，不能称独立审查通过。真实模型折叠/并行评测、宿主工作树与并发事件回放尚未运行，无正式并行放行记录；不能据离线检查宣称并行收益。Linux/Windows CI 结果以实际 CI 为准。

## 2.1.1 更新说明（2026-11-05）

只补一条有依据的委派例外与评测门槛，不放宽分流、预算、设计门控与独立审查。`models.json` schema 与 `scripts/models.py` 不变。

- **委派例外（行为变更）**：`workflow.md` 角色条款增加：主代理上下文因大量输出或多个互不依赖的交付阶段明显膨胀时，可把互不依赖的实现片委派给开发者，同一时刻仍只有一个写入者，报告说明原因。`SKILL.md` 入口、`design.md` 实例隔离的指向句与 README 同步；`design.md` 不再重复列举委派条件，统一指向 full 编排。
- **折叠评测门槛**：新增 `tests/experiments/fold-eval.md`（不随 skill 安装），规定废除或折叠子代理角色前先评测、一次只折叠一个角色、折叠版不差才折叠；README 增加入口说明。
- **体积与上限**：`SKILL.md` 4173 → 4199 字节（入口上限 4200 不变）；规则正文合计 53492 → 53673 字节，`MAX_TOTAL` 同步调整为 53673。

未验证：未运行 `check.sh`、design-gate 与 models-config 用例；当时 `DOC_CONTRACT` 尚未覆盖委派条件或实例隔离的新行为（保护于 2.2.0 补齐）；评测文档中的阈值为初始值，尚未用基线运行校准。

## 2.1.0 更新说明（2026-11-05）

规则调整：主代理默认作为唯一写入者，不再因“主代理兼任设计者”强制委派开发者；升级阶段的预算与交接补全。`models.json` schema 与 `scripts/models.py` 不变（`developer` 必填、`upgrades` 最多两项），存量配置照常解析；行为有意变更见下。

- **解除强制委派**：删除 `design.md` 实例隔离中“`designer` 为 `inherit` 时施工必须委派独立开发者”及独立实例豁免；`workflow.md` 角色条款去掉“设计者、实现者、审查者两两不同”与“主代理没有担任设计者”两处前提，改为“审查者须与设计者、实现者为不同实例，设计者可兼任实现者”。保留“阶段 0 且 `developer` 的模型与深度均为 `inherit`”这一委派判据，升级阶段仍由 `upgrades` 配置的开发者接手。自我确认偏差由 `d/3` 设计审查与 `r/5` 施工审核兜底，报告仍标注“设计者=主代理”。
- **多阶段施工门控**：删除“≥2 个实施实例接力”分支，只保留“≥2 个彼此独立验收的交付阶段”。
- **升级阶段**：末级阶段可用尽剩余尝试，仍败即停，不回退弱模型；送审用对应阶段的 `reviewer`；升级默认同工作区串行交接（前任停写、含未提交改动与失败证据），仅工作区干净且有 Git 时可用独立工作树；主代理在原工作区重验，重验不算新尝试，失败即该次尝试失败并停止自动修复。升级阶段的失败尝试在开发角色回报中逐次单列。
- **术语同步**：`workflow.md`、`design.md`、`engineering.md`、`review.md`、`roles.md` 中的“开发者”统一为“写入者”（主代理或委派开发者）；`environment.md` 降级条款改为“审查与实现的实例分离”。
- **行为变更（schema 兼容，行为有意变更）**：full 且 `designer` 与 `developer` 均为 `inherit` 时，施工不再委派；两级 `upgrades` 的末级阶段可使用全部剩余尝试（总预算仍为 3 次，不增加审查轮数）。
- **体积与上限**：`SKILL.md` 4072 → 4173 字节，入口上限由 4096 调整为 4200；规则正文合计 53119 → 53492 字节，`MAX_TOTAL` 同步调整为 53492，后续 `SKILL.md` + `references/*.md` 合计不得超过 53492 字节。

未验证：本次改动未运行 `check.sh`、design-gate 与 models-config 用例；测试模型与行为规约仍需随新规则同步，并补负向验证（于 2.2.0 修复）；真实模型回放不在本次范围。

## 2.0.1 更新说明（2026-11-04）

维护材料修复：让单入口可跑、补齐模型配置与 `environment.md` 的回归、清理 hook 体系移除后的文档残留。运行时规则正文（`SKILL.md` 与 `references/*.md`）除版本号外未改。

- **单入口可跑**：`easydev/pytest.ini` 设 `--import-mode=importlib`。`agent_runner/test_cli.py` 与 `swebench/test_cli.py` 同名且两个目录都没有 `__init__.py`，在 `easydev/` 根执行 `python3 -m pytest`（或 `python3 -m pytest tests/experiments`）会因模块名冲突直接报收集错误，与仓库「每个仓库只保留一个测试入口」的约定冲突；CI 拆成三条分目录命令把问题掩盖了。
- **新增模型配置用例**（`tests/cases/models-config/run.sh`，24 项）：`scripts/models.py` 的 schema/validator 与来源选择此前只有 `check.sh` 验证 README 正例，B48 的配置规则没有任何可执行载体。现在固定重复键、非法 JSON、未知顶层键、缺必需角色、`model` 缺供应商、`reasoning_effort` 越界、`designer` 缺字段、`upgrades` 超两项/缺角色/含 designer/相邻级同值、`role_overrides` 空对象；以及「项目 > 用户 > 内置默认」「文件之间不合并」「无效或缺失文件不静默回退」「软链不当作配置文件」。红跑证据：把 `MAX_UPGRADES` 改为 3 并跳过项目配置后 3 项失败，还原后通过。
- **`environment.md` 纳入文档契约**：`design-gate` 的 `DOC_CONTRACT` 增加 4 条（来源优先级与不回退、能力降级三档与审查包、敏感原内容 `0700`/`0600` 与软链判定、工作区收尾须用户授权），21 → 25 条，该用例 84 → 89 项（含 1 条「来源规则搬到三级邻节必须判负」的机制自检）。此前 2.0.0 收敛出的 `environment.md` 整份不受保护，把「文件不合并」改成允许合并后设计门禁仍全绿。
- **清理 hook 体系移除后的残留**：`tests/README.md` 删除 core 诊断类别与四宿主 Hook probe 两条已不成立的未覆盖说明（对应子系统在 2.0.0 移除）、`self.defer` 约定改为 `teardown_method`、耗时目标按实测改为 < 240s；`tests/behavior.md` 删除 B68 行与它的载体声明（`tests/hooks/test_*.py` 已不存在）；`scripts/check.sh` §6 注释改为指向 `scripts/models.py`；`conftest.py` 删除已无对应机制的 `pytest_runtest_teardown` 清理兜底（全仓已无 `self.defer`）。
- **文档与版本**：`tests/README.md`（八项检查、十项 CI 矩阵、目录树与覆盖清单）、`tests/cases/README.md` 用例表、CI 矩阵同步；版本号 2.0.1（`SKILL.md`、两份 README、本文件四处一致）。

验证（本机 macOS、Python 3.12、pytest 8.4.2）：`python3 -m pytest` 162 passed；`agent_runner` 90 passed、`swebench` + `test_role_metric` 72 passed；五个 case 脚本 rc=0（design-gate 89/89、audit-overflow 16/16、models-config 24/24）；`bash scripts/check.sh` rc=0。

- **独立审查（GPT-6.1 Sol/high）复审追加**：首轮审查认为六条修复方向正确、无 P0/P1，但报出 3 条 P2 均为新增测试的漏检强度不足，已修并各自补红跑证据：①「文件不合并」夹具原先两个配置的键集合相同，补字段式合并不可观测 —— 用户配置改为带一个项目配置没有的 `designer`；②「显式文件优先于项目配置」一例执行时项目配置已被前面的用例删除 —— 该检查前恢复内容不同的项目配置，检查后再清理；③ 新增的 `### 来源优先级` 契约越过了相邻 `###` 小节 —— `_scope_body()` 改为按锚点标题层级截断（非标题锚点行为不变）。红跑：把项目选择改成「项目再补用户缺失键」、把项目选择排到显式文件之前、把「文件不合并」搬到 `### 字段规范`，三者分别让对应检查失败，还原后全绿。

- **规则总量棘轮下调**：`check.sh` §10 的 `MAX_TOTAL` 从 55000 降到 53142 字节（当前实测值），`SKILL.md` + `references/*.md` 合计不得超过 53142 字节；后续新增规则必须同步删减等量篇幅，扩容仍需按本文件说明理由。

- **维护材料文档漂移修复**：`references/review.md` 删掉 2.0.0 已并入 `engineering.md` 的 `code-quality.md` 残留括注；`tests/cases/design-gate/README.md` 的文档契约计数 20 → 25 条、机制自检 4 → 6 组；`tests/experiments/README.md` 与 `tests/cases/README.md` 的离线载体清单补 B67（含 `b67-review`）与 B61 观测部分；`scripts/check.sh` §9 注释改指向现行 `engineering.md`；删除 `tests/README.md` 与 `tests/cases/design-gate/README.md` 中与版本演进重复的段落，`tests/README.md` 改为指向 CHANGELOG 与 `audit-0.12.1.md`；`easydev/README.md` 的 1.1.0 命名说明改为现行口径。规则正文 53,142 → 53,119 字节，`check.sh` §10 的 `MAX_TOTAL` 同步降到 53119，后续 `SKILL.md` + `references/*.md` 合计不得超过 53119 字节。

未验证：CI/Linux 结果待推送后确认；真实模型回放不在维护材料范围内，四宿主 Hook 已随 2.0.0 移除。

## 2.0.0 更新说明（2026-11-04）

EasyDev 2.0.0：架构全面瘦身与去重，从细粒度碎片规约收敛为 6 大核心模块。

- **模块收敛与深度去重**：将原 17 个碎片 references 文件（1,150 行 / 127 KiB）彻底收敛为 6 篇高内聚专题（`roles.md`、`workflow.md`、`engineering.md`、`design.md`、`review.md`、`environment.md`），行数降至 479 行，规则文档总字节数从 131 KiB 骤降至 52,218 字节（体积减少 60%）。
  - **旧文件映射**：
    - `developer-role.md`、`reviewer-role.md` → `roles.md`
    - `routing.md`、`orchestration.md` → `workflow.md`
    - `execution.md`、`code-quality.md`、`debugging.md`、`refactoring.md`、`verification.md` → `engineering.md`
    - `planning.md`、`candidates.md`、`design.md` → `design.md`
    - `review.md`（去重精简）→ `review.md`
    - `models.md`、`setup.md`、`baseline-safety.md`、`worktree.md` → `environment.md`
  - **升级说明**：旧版用户或本地已安装技能更新至 2.0.0 时，请清理 `~/.agents/skills/easydev/references/` 下已被移除的旧版文件，避免残留无用文档。
- **纯粹运行态准则**：清理“4KB 腾挪顺序”、“维护补丁审查轮次”等开发维护元指令，移出运行时规则；去除“纯 Prompt 模拟调度器”中的过度微观分支，聚焦刚性底线（3 次尝试熔断、normal 至多 2 次审查、full 的 d/3 与 r/5 上限、设计施工闸、P0/P1 独立核实确认）。
- **规则总量棘轮下调（`check.sh` §10）**：`SKILL.md` + `references/*.md` 合计不得超过 55000 字节（实测 52720 字节，远低于原 131662 上限），规则文档大幅精炼。
- **审查与解析健壮性增强**：修复否定开发角色指令跨行误伤后续 reviewer 交接问题，保留换行句界并限定否定词作用域；扩展发现提取正则兼容单行冒号正例与列表项格式，同步规范 `review.md` 确定发现正例排版；强化 `gate_model` 在纯设计模式下对施工复审（`rereview`）及未过施工闸的严格拦截与负例断言。
- **门禁与测试设施适配**：`check.sh`、`design-gate`、`audit-overflow` 与行为测试设施全面适配 2.0.0 模块结构，保持严密自动化保护。

## 1.5.2 更新说明（2026-10-30）

修「reviewer 交接缺少：独立 reviewer 角色声明」的高频误拒：回放 11 份被拒的真实 reviewer 交接，其中 7 份其实已经写了角色声明或机器模板，只是被证据预处理的整行丢弃与过窄的字面量判定吃掉；修复后同类交接按原文被接受，**交接契约未放宽**（仍须角色声明 + 精确 `references/reviewer-role.md` + reviewer 机器模板）。

- **P2 否定词吞掉整行证据**：`_evidence_lines` 原先只要行内出现任一否定词（`不要`/`禁止`/`别`/`不是`/`never`/`do not`）就丢掉整行。真实交接把声明、角色路径、模板与禁令写在同一行（`… 以 **[P级] 简短标题** 起头；不要复述我的结论`、`你是独立 reviewer，只读审查。禁止修改任何文件`），于是声明与格式证据一起消失。现在否定词只否定它后面的话：保留首个否定词之前的前缀，行首否定（`不要用 reviewer 模板`）仍不算证据；`别` 只在词首生效（`识别`/`特别` 里的 `别` 不是否定）。
- **P2 角色声明字面量过窄**：`ROLE_LINE_RE` 要求分隔符后紧跟 `main|developer|reviewer|designer`，`角色：独立 reviewer`、`角色/读写边界：独立 reviewer`、`角色声明：你是 easydev 的独立 reviewer` 全部判缺；整句说法只认 `独立 reviewer`。现在允许白名单限定语（`一名`/`你是`/`独立`/`独立的`/`easydev 的`）与同义说法 `独立设计审查者`/`独立施工审查实例`/`你是 … reviewer`。`角色：应该是 reviewer 还是 developer` 这类讨论与行首否定仍不算声明。
- **P2 机器格式占位写法**：`REVIEWER_HEADER_FORMS` 增加 `**[P0|P1|P2|P3] 简短标题**`——真实设计审查交接就是这么写模板的，此前被判“缺少机器格式”。
- **P2 角色路径 token 切分**：`role_path_evidence` 只按 ASCII 标点切分，`…/reviewer-role.md（先读它，再开始）` 把全角括号粘进 token，路径证据不可检出。修法**不是**把全角标点当分隔符（安装根含 `资料（备份）` 这类全角字符时会把路径切碎、fail-closed 到任何 reviewer 分派都被拒），而是新增 `_path_token_variants`：对每个 token 追加“剥全角包裹”“首个全角括号处截断”“首次出现目标后缀处截断”三种候选，等值判断仍是 `realpath`。
- **文档与版本**：`hooks/README.md` 的「激活与角色」与「P2 交接/嵌套」两段同步上述口径；`references/routing.md` 的 normal 第 3 条把 reviewer 交接的三件套写成显式要求（`角色：reviewer`、reviewer-role 绝对路径、`**[P级] 简短标题**` 起头），并删去与「局部 P2 判定」⑤ 重复的一句，规则正文总量 **131662 字节**，合计不得超过 131662 字节（`check.sh` §10 棘轮同步下调）；版本号 1.5.2（`manifest.json`、`SKILL.md`、两份 README、本文件五处一致）。

- **P2 根角色只按完整交接派生**：`_activate_root_task` 原先直接用行首角色声明决定根角色，于是 `角色：reviewer；不要分派子代理` 或 `角色：独立 reviewer 这条为什么被拒` 这类讨论/修复请求会把主代理锁成只读（1.5.0 修过同类 P2）。现在根角色只在**完整**标准交接（声明 + 角色路径 + 模板）时派生，单独一行 `角色：reviewer` 不再改权限。
- **P2 叙述句不等于声明**：同义说法 `独立设计审查者/独立施工审查实例` 必须有 `你是`/`你的角色是|为`/`作为` 引入语且限定语只收白名单（`一名`/`一个`/`独立的?`/`easydev 的`），`你是 main 还是独立审查者？`、`你是什么角色？独立审查者还是主代理？` 都不算；`独立 reviewer`/`reviewer 子代理` 只在行首算声明，`完成后由独立 reviewer 复核，不要自行宣称完成` 这类开发交接的叙述句不会因为“否定词只截断前缀”而变成审查声明（allow→deny 回归）。
- **文档与版本（复审追加）**：`hooks/README.md` 的「激活与角色」补上根角色派生口径与叙述句边界；`references/routing.md` 第 3 条改为「**单独一行**写 `角色：reviewer`、当前安装的 reviewer-role 路径」（`绝对路径` 会与 Hook 的 realpath 等值判定不符）。
验证（本机 macOS、Python 3.12、pytest 8.4.2，基线 `295999b` / 1.5.1）：红→绿——首轮 4 个正向用例在 HEAD 上 **16 项失败**（4 宿主 × 4：限定语声明、同行尾部禁令、全角括号后的路径、竖线占位模板），反例 4 项按预期通过；两轮独立定向审查（`r=2`）后又用临时回退各验证一次：回退“根角色完整性判定 / 引入语锚定 / 路径候选变体”后 **12 项失败**，回退“叙述句行首锚定 / 后缀截断候选 / 白名单限定语”后 **8 项失败**，恢复后逐字节相同。会话回放（本机会话记录里 66 条 deny 输出，去重后 11 份真实被拒 reviewer 交接，直接调用 `standard_handoff`）：修复前 **0/11** 完整，修复后 **4/11** 直接通过；剩余 7 份是探针（3）、缺精确角色路径（3）、两者都缺（1）——都是实质缺项，按契约继续 `deny` 并给出可照抄字面量。全量：`python3 -m pytest tests/hooks` **1246 passed（124.50s）**（`test_dispatch.py` + `test_regressions.py` 224 passed）、`tests/experiments/agent_runner` **92 passed**、`tests/experiments/swebench` **56 passed**、`test_role_metric.py` **18 passed**；四个 case 脚本 rc=0（design-gate 77/77、audit-overflow 16/16、public-contract-callers 与 version-gate 通过）；`bash scripts/check.sh` rc=0（§3 五处版本一致 1.5.2、§10 总量 131662 ≤ 131662）；`SMOKE_TMP=<临时目录> bash scripts/smoke-install.sh` rc=0（7 个场景全过，测后手工清理）。

未验证：Linux/CI 结果待推送后以 CI 为准；四宿主真实 Hook 端到端未重跑；回放只证明离线判定，不证明真实宿主事件顺序；复审第 2 轮报出的 1 条 P2（叙述句 allow→deny）已修并做了回退红验证，但已达 normal 的 2 次独立审查上限，**未再经第 3 轮独立复核**；审查实例继承主代理上下文，只能算定向独立审查，不是干净上下文复核。

## 1.5.1 更新说明（2026-10-30）

修「写序列记账缺口」告警在正常开发中的噪音：`git fetch/push/config/add/commit`、写 `/tmp` 日志或临时脚本这类没有工作区目标（或目标在基线范围外）的调用，不再每次成功 post 都报一次 `post 写入目标不完整，写序列记覆盖缺口`；**并且 pi 宿主默认不再把这些降级提示插到交互区（输入框上方）**——类别汇总只写私有日志。**判定与 deny 规则零变化**：不改基线/快照/写序列的记账语义，reviewer 只读仍拒绝 `git push` 等元数据写。

- **P2 git 元数据写被当成「写目标不可枚举」**：`shell.analyze` 的 `writes` 条目新增 `business` 字段（缺省 `True`，向后兼容）；`add`/`commit`/`fetch`/`push`/`config`/`gc`/`prune`/`repack`/`update-index` 与 `branch`/`tag` 的 ref 写标 `business=False`——它们只改 `.git`/索引/远端。`core.write_targets_from_tool` 记账时跳过这些条目（全部是元数据写时 `targets=[]`、`complete=True`，不建 pending、post 静默）；`reset`/`restore`/`checkout`/`switch`/`clean`/`stash`/合并类等会改工作区或产物的子命令保持 `business=True`。`shell.reviewer_violation` 继续看到同一份 `writes`，reviewer 只读的拒绝不变。
- **P2 纯仓库外目标不再算记账缺口**：`_prepare_write` 的 `gap` 改为 `unstable or unparsed or degraded or (outside and bool(entries))`——只有仓库外目标时 `entries=[] gap=False`，不建 pending、post 静默；同时取消 pre 的 `写入目标位于仓库外，未纳入基线检查`（基线本来只覆盖任务仓库，仓库外写入不是基线能力的降级）。仓库内 + 仓库外混合目标仍按缺口处理。
- **P3 剩余真缺口按「任务 + 原因」去重**：`pending` 记录 `gap_reason`（`stdin_unparsed`/`targets_incomplete`/`command_cwd_unknown`/`structure_unparsed`/`no_repo`/`git_unavailable`/`unstable`/`deadline`/`outside`，多原因以 `+` 连接），`_warn_accounting_gap` 从「只有 stdin 去重」改为「同一任务 + 同一原因集合只提醒一次」：同一原因重复调用不再刷屏，不同原因仍分别披露，换 epoch 重新提醒。记账不变：pending 仍不完整、不建立成功豁免、不推进 `write_seq`。
- **P2 已知取舍**：纯仓库外写入静默后，`rm -rf` 之类不在 deny 表内的外部破坏不再有提示（此前也只是 warning，不是拦截）。
- **P2 pi 告警通道不再上屏**：pi 会把扩展 stderr 直接展示在交互区，正常开发中的降级提示会干扰输入。`hooks/pi/index.ts` 改为默认把类别汇总写私有日志（`$EASYDEV_HOOKS_LOG`，否则 `$XDG_STATE_HOME/easydev-hooks/pi-warnings.log`，目录 `0700`/文件 `0600`/超 1 MiB 截断，每行 `<ISO 时间>\t<事件>\t<固定类别汇总>`），`EASYDEV_HOOKS_WARNINGS=stderr` 恢复上屏（调试/冒烟用）。**传输层故障仍默认上屏并在日志留痕**（`core 启动失败`/超时/信号终止/非 0 退出/输出超限/无输出/无效 JSON/非对象）：它意味着守卫没有生效，不是降级。日志只含固定类别与事件名，不存 prompt、命令或路径；日志不可写时不回落 stderr，也不影响 fail-open 返回值。
- **文档与版本**：`hooks/README.md` 的 P1 基线、P3 收口、诊断作用域与告警通道四段同步上述改动；版本号 1.5.1（`manifest.json`、`SKILL.md`、两份 README、本文件五处一致）。`SKILL.md` 与 `references/` 规则正文未改，总量仍为 131715 字节，`check.sh` §10 棘轮不变。

验证（本机 macOS、Python 3.12、pytest 8.4.2，基线 `098121c` / 1.5.0）：红→绿——新增/改写的 11 项测试在 HEAD 上全部失败（git 元数据 pre/post 静默、纯仓库外静默、混合目标 `gap_reason`、按原因去重、换任务重提醒、`business` 分类、适配器默认只写日志、传输层故障仍上屏），修复后 `tests/hooks/test_write_accounting.py` + `test_heredoc_warnings.py` **59 passed**、`tests/hooks/test_install.py` **55 passed**。会话回放（`/tmp/replay_hook.py`，543 事件真实会话）：`post 写入目标不完整` 从 **39 条降到 5 条**，剩下的都是同一任务里首次出现的真实原因（执行型 stdin 未解析跨 epoch、`tee` 目标集不完整、仓库内外混合），`git` 元数据与纯 `/tmp` 写入 0 条；`git status`、纯读 shell 仍静默。全量：`python3 -m pytest tests/hooks` **1210 passed（130.88s）**、`tests/experiments/agent_runner` **92 passed**、`tests/experiments/swebench` **56 passed**、`test_role_metric.py` **18 passed**；四个 case 脚本 rc=0；`bash scripts/check.sh` rc=0（§3 五处版本一致 1.5.1、§10 总量 131715 未超棘轮）；`SMOKE_TMP=<临时目录> bash scripts/smoke-install.sh` rc=0。排查告警时可查私有日志：`tail -n 20 "${XDG_STATE_HOME:-$HOME/.local/state}/easydev-hooks/pi-warnings.log"`；需要重新上屏时设 `EASYDEV_HOOKS_WARNINGS=stderr`。

未验证：Linux/CI 结果待推送后以 CI 为准；四宿主真实 Hook 端到端（pi/Antigravity/Codex/DSH）与 Windows/PowerShell 未重跑；会话回放只证明离线行为。

## 1.5.0 更新说明（2026-10-30）

恢复 1.4.9 迁移到 pytest 时丢掉的红跑定位粒度：`unittest.subTest` 被移除后，其中 110 处"前置准备 + 循环 + 后置断言"结构退化成普通循环，一个参数失败就跳出函数，既定位不到是哪个参数，也看不到同函数其余参数的结果。本版给出 `subTest` 的等价物并逐处还原；**运行时扩展行为零变化**（`conftest.py` 与 `tests/` 都不在 hooks 分发文件集内，`SKILL.md` 与 `references/` 规则正文未变，总量仍 131715 字节）。

- **P2 测试红跑粒度变粗**：`easydev/conftest.py` 新增 `SubTests` / 模块级 `subtests` / `pytest_runtest_call`（`pytest.hookimpl(wrapper=True)`，不用旧式 hookwrapper 以免 pluggy 告警）。单个参数失败或 `pytest.skip` 只记账、循环继续，用例结束时按参数标签汇总成一次失败；只有跳过、没有失败时整例按 `skipped` 上报且理由包含全部标签（与 `subTest` 的 `skipTest` 语义一致：只跳过当前参数）。**失败优先**：已记录的子用例失败不会被后续 `skip` 或循环外异常吞掉（`failure → skip` 曾经只会报成 skipped、rc=0；现在报 failed 并附 skip 理由；循环外异常与已记录失败一并报告）；`KeyboardInterrupt`/`SystemExit` 原样中止；非 pytest 调用阶段（脚本直接 import）退化为立即失败；不引入 `pytest-subtests` 依赖。
- **110 处循环还原**：19 个测试文件按 `c56bd3e^` 的原始标签还原成 `with subtests.test(command=command):`（标签逐条取自迁移前源码，不是新编）。另 5 处早已是 `@pytest.mark.parametrize`（每参数独立用例，粒度更好），7 处是循环外的单例标签块（不存在"剩余参数被吃掉"问题，改动会把"首个失败中止"变成"继续执行"，故不动）。
- **机制自测**：新增 `tests/hooks/test_subtests.py` 10 项，在子进程里跑真实 pytest 会话，固定可观察行为：单参数失败其余参数照跑并按标签汇总、全通过为绿、`failure → skip` 不得退化成 skipped、子用例内 skip 只跳当前参数、`skip → 失败 → 后续参数`三者叠加、失败 + 循环外异常两者都保留、同一会话内失败与跳过记录都不污染下一个用例（交替跑失败/全过/只跳过/全过）、无子用例的普通失败原样上报、`run_inner` 式间接调用不得假绿、非调用阶段立即失败、无 pluggy 旧式 hookwrapper 告警。
- **文档**：`tests/README.md` 记录 `subtests` 用法与 skip 语义、自测覆盖与计数（hooks 1202 项＝迁移后 1192＋自测 10；相对迁移前多出 49 项＝`parametrize` 展开 39＋自测 10）。

影响面：只动维护材料（`conftest.py`、19 个测试文件、`tests/README.md`）与版本号；hooks 分发件、`core.py` 判定逻辑、`SKILL.md`/`references/` 规则正文均未改，已安装扩展的行为不变。

验证（本机 macOS、Python 3.12、pytest 8.4.2，基线 `c56bd3e` / 1.4.9）：红→绿证据——把某参数用例的断言临时改坏后，报告给出 `3 个子用例失败（同函数其余参数已照常执行）` 并逐条列出 `[1/3] command='printf x > 1'` 等三个参数（普通循环只会报第 1 个）。机制侧四个变异探针各自变红后还原：去掉最终汇总 `raise` → 自测 1 red；把 `Skipped` 改回直接抛出 → 1 red；失败不再记账 → 6 red（含 3 项新测）；只删 `skips.clear()` → 状态隔离用例 red（`1 failed, 1 passed, 2 skipped`）。结构性核对：110 个 `with subtests.test(...)` 全部是某个 `for` 的 `body[0]`，标签多重集与 `c56bd3e^` 源码逐条一致（差集仅 5 个参数化函数与 swebench 的 7 个循环外单例标签）。`python3 -m pytest tests/hooks` **1202 passed（134s）**、`tests/experiments/agent_runner` **92 passed**、`tests/experiments/swebench` **56 passed**、`test_role_metric.py` **18 passed**；四个 case 脚本 rc=0；`bash scripts/check.sh` rc=0（§3 五处版本一致 1.5.0、§10 总量未超棘轮）；`SMOKE_TMP=<临时目录> bash scripts/smoke-install.sh` rc=0。独立审查 4 轮（`r=4/5`，未启用设计环节 `d=0/3`）：首轮报 **1 个 P1**——`failure → skip` 会把已记录失败吞成 skipped（实测 `2 skipped`、rc=0），修复后第 2 轮复核关闭；第 3、4 轮只审测试/文档增量，无 P0/P1/P2，其指出的两处覆盖边界（skip 记录跨用例清理、单独删除 `skips.clear()`）已补测试并实测。

未验证：Linux/CI 结果待推送后以 CI 为准；独立审查为静态复审（未独立执行测试，运行结果为作者自述）；四宿主真实 Hook probe 未重跑（本版未改 `core.py`，无新增运行时路径）。流程偏离：本机 `~/.config/easydev/models.json` 指定了 `developer: opencode-go/deepseek-v4.1-flash`，按 full 编排应委派开发实例，本版修复由主代理实施（改动与首轮同源、面小），独立审查仍按要求分派。

## 1.4.9 更新说明（2026-10-30）

修写序列记账的两处失真（post 阶段的问题指纹会被写成「成功指纹」、执行型 stdin 的同一句缺口提醒重复），并把测试运行方式统一到 pytest（easydev 规则正文即 `SKILL.md` 与 `references/` 未变，总量仍为 131715 字节）。

- **P2 post 阶段问题指纹被当成成功指纹**：`_record_post` 原先只核对软链、目标集合与 `pending.complete`。pre 通过后 post 的 `_prepare_write` 若返回 `deadline`（共享预算耗尽）或目标在 pre/post 之间变成 `nonregular`/`toolarge`/`unreadable`，单条目标不会置 `gap`，于是 `last_success` 被写成 `"deadline"`/问题指纹并推进 `write_seq`：下一次 pre 可能因此误报 `external_modification` 或反复降级，dirty 目标的首次快照也可能被跳过。现在 `_merge_write_entries` 对「只有超时、没有真实指纹」的单条目标同样标 `deadline`（计入目标集不完整），`_record_post` 在更新成功指纹前拒绝 `UNSAFE_FINGERPRINTS` 并给 `post 目标指纹不可信，未建立成功豁免`。
- **P3 执行型 stdin 缺口重复提醒**：`python3 - <<'PY'`、herestring、`-c`/管道/fd、读脚本文件的壳等未解析正文的记账缺口，在**缺口原因只有 stdin 未解析**时按任务只提醒一次（`gap_stdin_only` + `gap_notices` 记 epoch，换任务/epoch 重新提醒）。记账不变：`pending.complete` 仍为假、不建立成功豁免、不推进 `write_seq`，下一次 dirty 目标的 pre 仍保存首次快照；缺口同时含仓库外目标、预取不一致或取证超时等其它原因时每次仍披露，不合并不同原因。
- **测试全量迁移到 pytest 风格（P3）**：`tests/` 不再依赖 unittest ——
  2,983 处 `self.assert*` 改成 bare `assert`（`assertEqual/NotEqual/In/NotIn/Is/IsNot/Less/Greater/IsInstance/IsNone/IsNotNone/True/False`；
  `assertRaises`→`pytest.raises`、`assertRaisesRegex`→`pytest.raises(..., match=...)`、`caught.exception`→`caught.value`；
  低优先级操作数自动加括号，避免 `assert a or b in c` 这类静默换义），40 个 `setUp` 改成 pytest 的 `setup_method`，
  13 处 `addCleanup` 改成 `self.defer(...)` + `teardown_method` 逆序清理（`defer` 保留 `addCleanup` 的附参形式），
  131 处 `self.subTest` 全部移除（其中 5 处整函数循环改为 `@pytest.mark.parametrize`，其余是「前置准备 + 循环 + 后置断言」结构，
  参数化会把前置语句变成每例重跑，保留普通循环），8 个「名字像用例、实际是基类」的类改名为 `...Mixin` 以免被误收集，
  `self.skipTest`→`pytest.skip`、`@unittest.skipUnless`→`@pytest.mark.skipif`、`self.fail(...)`→`pytest.fail(...)`（20 处，
  原先会抛 `AttributeError` 而不是断言失败）、`unittest.main()` 与 `import unittest` 移除；
  新增 `easydev/pytest.ini`（`python_classes = Test* *Tests *Test *Case`，沿用既有类名）与 `easydev/conftest.py`
  （`pytest_runtest_teardown` 兜底：`setup_method` 失败时 pytest 不调 `teardown_method`，这里补跑已注册清理，避免把
  临时根/模板副本留在 `/tmp`）。`tests/hooks/support.py` 的 `HookCase` 改成纯类：`setup_method` 建夹具、
  `teardown_method` 逆序清理，独立用例类用 `CaseBase` 提供同样的清理能力；`test_repo_gate.py` 里原先用
  `unittest.TestLoader` 跑内层用例的辅助器改为直接实例化调用并捕获 `pytest.skip.Exception`（不再伪造 runner 输出）。
  CI 的 hooks 作业超时从 5 分钟放宽到 10 分钟（迁移后本机 175s）。
- **测试运行方式改 pytest（P3）**：本地与 CI 的所有套件改用 `python3 -m pytest`（CI 安装 `pytest==8.4.2`，`checks.yml` 的四个测试作业加 `install_pytest`），`tests/README.md`、`tests/experiments/README.md`、`agent_runner`/`swebench`/`tests/behavior.md` 的示例命令同步。
- **全局规则（`AGENTS.md`，需用户发布）**：§6 增加测试框架默认 pytest（新测试不新写 `unittest`，已有套件不顺手迁移）；§8 与格赖斯合作原则（数量/质量/关系/方式）合并为「最终回复与沟通」。仓库里的 `AGENTS.md` 是唯一维护源，运行时副本不跟随工作区：需用户在自己的终端执行 `bash scripts/sync-agent-rules.sh --check` → `--apply` → `--check` 才会进入 `~/.config/agent-rules/AGENTS.md`（代理沙箱不能写该路径，本轮已在沙箱内被拒，未绕过）。
- **文档**：`hooks/README.md` 的「P1 基线」补上单条 `deadline`、post 问题指纹与 stdin 缺口提醒口径；`tests/README.md` 同步运行命令、写序列记账覆盖描述与本机耗时。

影响面：成功写入的判定只在存在可信写入后指纹时建立；取证超时与非普通文件/不可读/超限不再留下成功豁免。重复执行同类未解析正文不再每调用刷一条降级告警（首次仍提醒一次）。`deny` 条件（软链、`unstable_target`、`baseline_source_unsafe`、`external_modification`）未改。测试运行器换成 pytest 不改变断言内容与用例数量。

验证（本机 macOS、Python 3.9 + pytest 8.4.2、无 PyYAML，基线 `bd29f18` / 1.4.8）：红→绿证据——新增的 post 指纹用例与单条 `deadline` 用例在修复前 **6 failures**（`post 目标指纹不可信` 与 `pending.complete` 断言）；加去重用例后 **1 failure**（第二次执行型 stdin post 仍提醒），实现后既有 `WrappedStdinTests` 的 6 个「每次都提醒」子用例按新契约改为「首次提醒、同任务不再提醒」，记账断言（`write_seq`、`last_success`、`pending`）逐条保留。独立审查后补了两处：`gap_stdin_only`（缺口同时含仓库外原因时不按 stdin 去重，新增 `test_stdin_gap_with_other_reason_is_disclosed_every_time`）与「换任务重新提醒」用例（`test_new_epoch_reminds_again`）。测试风格迁移后 `python3 -m pytest tests/hooks` **1191 passed + 1 skipped（175s，收集 1192 项：比迁移前多出的 39 项来自 5 处 `parametrize` 展开）**、`tests/experiments/agent_runner` **92 passed**、`tests/experiments/swebench` **56 passed**、`test_role_metric.py` **18 passed**；迁移前后逐条比对收集 id：唯一差集是 21 个抽象基类（`T08/U02/V02/W02/X02/X03`）不再被误收集，它们的 4–5 个具体子类仍在跑同一批方法，没有用例丢失；四个 case 脚本 rc=0；`bash scripts/check.sh` rc=0（§3 五处版本一致 1.4.9，§10 总量未超棘轮）；`SMOKE_TMP=<工作区临时目录> bash scripts/smoke-install.sh` rc=0。另用 1.4.8 的已安装核心在隔离 `state_root` 做对照探针：`python3 - <<'PY'` 每次 post 都出 `写序列记账缺口`，`sed -i`/`python3 -m unittest`/`rg` 静默；修复后同一探针第一次提醒、后续静默，其余不变。本机 pi 扩展已备份后升级到 1.4.9（`/tmp/easydev-hooks-backup-20261030133117`）并重新 `generate --host pi`，`install-context.json` 的 `version` 已是 1.4.9。

未验证：四宿主真实 Hook 信任与输出消费仍需各自 probe；Windows/PowerShell 未验证；本版 CI 结果待推送后确认；pi 侧 TS 适配器需用户 `/reload`（或重启）才用上新类别正则（只替换 Python 核心会暂时回落到「细节已隐藏」）；全局规则尚未发布到运行时副本（见上）。

## 1.4.8 更新说明（2026-10-29）

修两类「用散文关键词做拦截」的误判：照文档写 reviewer 交接仍被判缺角色声明，以及讨论只读规则就被锁成只读；同时修写序列记账把「没有写目标」当成「目标不完整」造成的重复降级告警，以及重写合并/预取判定时暴露的两个安全缺口（规则正文未变，总量仍为 131715 字节）。

- **P2 角色声明识别过窄（误拒）**：`hooks/core.py` 的 `ROLE_LINE_RE` 只认行首 `角色`/`role` 紧跟冒号。`**角色**：reviewer`、`## 角色：reviewer`、`1. 角色：reviewer`、`角色声明：reviewer`、`你的角色是 reviewer`，以及 **`references/orchestration.md` 交接模板自己的首行** `角色/读写边界/项目与规则路径/授权基线：reviewer，…` 全部被判「缺少独立 reviewer 角色声明」——照模板写交接的模型因此被稳定拒绝。现仍按行首锚定（正文里顺带提到角色不算声明），但容许行首 Markdown 强调/标题/列表前缀、`角色声明`、`角色是|为`，以及 `角色/字段/字段：值` 的复合标签。放宽识别不取消契约：没有声明行的交接仍 `deny`；`角色：审查者`、`references/reviewer-role.md`、`reviewer 只读是否合理`、带 `→`/`（` 行首前缀的讨论行、`**角色**：reviewers` 逐条保持拒绝。
- **P2 交接拒绝理由可操作**：同一 `deny` 现在给出可照抄的字面量与路径（`角色：reviewer`、reviewer 角色文件绝对路径、`**[P级] 简短标题**`），仍不改写 prompt，也仍保留「缺什么」的精确标签（`missing` 不夸大）。
- **P2 只读派生用全文同现（误拒主代理）**：`_activate_input` 原先用 `REVIEW_AUDIT_RE`（`review|审查|审计|audit`）+ `READONLY_MARKERS`（`只读|不要修改|…`）**全文任意同现**派生 `readonly`，而 `review` 会命中 `reviewer` 内部。用户发「reviewer 只读是否合理，能不能用 shell，请使用 easydev 帮我修复」这类**讨论**时，主代理被锁成只读，随后所有 write/patch 一律 `reviewer 只读：写文件/应用补丁被拒绝`，正常修复被整段阻断（本次实测即由该 prompt 触发）。现改为 `READONLY_DIRECTIVE_RE` 定向判定：`只读` 须修饰审查动作本身（`只读审查`、`只读地 review`、`review 一下，只读`、`只读模式`/`read-only mode`），或出现明确的**全局**禁止修改指令——宽对象（`不要修改代码`、`不要改动任何文件`、`别动文件`）或句尾裸命令（`不要修改`）；限定到具体路径的禁令（`不要改动 SKILL.md`）不是全局只读，不锁写权限。`本 Hook 不改写交接正文` 这类描述不再触发。真正的只读请求（含原有用例 `使用 easydev，只读 review 这个改动，不要修改代码`）仍拒绝写工具与写命令。
- **P1 写序列合并丢软链/不安全证据**：`_merge_write_entries` 合并同一 `origin_key` 的多次预取；任一条目观察到软链或 `nonregular`/`toolarge`/`unreadable` 时保留具体拒绝证据，普通条目不得覆盖。两个可信指纹不同说明预取期间目标被外部改写：`pre_tool` 以 `unstable_target` 拒绝并跳过快照，不再只记 post 缺口。`deadline`（共享预算耗尽的取证超时）是降级不是状态变化：保留可用的真实指纹、告警 `基线指纹查询超时，基线检查降级`，成功 post 仍不建立成功豁免。
- **P2 写序列记账误报**：read/grep 等非写工具、已证明没有写目标的完整 shell（`git status`/`rg`）与 `role_only`/未激活不再建 pending、不再产生 `post 未找到配对` / `post 写入目标不完整` 噪音；同一文件的多次写按 `origin_key` 去重为一个目标，成功写入只推进一次 `write_seq`。已有写 pre 而 post 改报非写工具、换成无写目标或失败/未知结果时，消费 pending 并披露，不建立成功豁免；`prepared` 缺失仍按不完整记账。
- **P2 执行型 stdin 缺口**：`Analysis.stdin_unparsed` 标记解释器 heredoc/herestring、`-c`/管道/fd、读脚本文件的壳与未知消费者（正文未被当作脚本枚举）；写类 `_prepare_write` 把它并入 gap，成功 post 不建立成功豁免。直接 `sh`/`bash`/`sudo bash`/`env bash`/`bash -s` 等已证明从 stdin 读且完成递归解析的正文保持静默；壳参数判定是有限规则：值选项/`-s`/`--`/`-` 按保守规则解析，未知长选项或未识别布局一律按未解析（多披露，不少披露）。
- **文档**：`hooks/README.md` 的「激活与角色」补上角色声明的等价写法与只读派生口径（讨论不触发、禁止用全文同现派生），「P2 交接/嵌套」补上拒绝理由给出字面量的契约；「规则与降级 / 诊断作用域」同步写序列只对写类工具、空目标/非写/role_only 静默、写 pre 被读/失败 post 覆盖时消费、`stdin_unparsed` 缺口与 `unstable_target`/deadline 语义。

影响面：reviewer 交接按技能文档模板与常见 Markdown 写法可正常分派；讨论只读规则的会话不再被误锁；正常读/查/纯读 shell 不再刷写序列降级告警，同文件多写仍按一次推进写序列；执行型 stdin、仓库外/不完整目标、软链/不安全指纹与预取变化仍披露或拒绝。其余规则（Git、模型配置、嵌套、P3）未改。已知边界未变：`make`/`pytest`/`docker build` 这类命令会写产物但不在写命令表内，reviewer 只读不是文件系统级只读；`uv sync` 等仍放行。壳脚本参数的 stdin 判定是有限静态规则：已处理 `-s`/`--`/`-` 终止、`--rcfile`/`--init-file`/`-O`/`-o` 取值与常见无值长选项；未知长选项或未识别布局一律按未解析（多披露，不少披露）。`bash consumer.sh`、`bash - consumer.sh`、`bash --rcfile -s consumer.sh` 等读脚本文件的形态按未解析披露。

验证（本机 macOS、无 PyYAML，基线 `26908ff` / 1.4.7）：红→绿证据用 `git show HEAD:easydev/hooks/core.py` 覆盖被测核心后跑新用例——`test_dispatch.py` **32 failures**（7 种角色声明写法 × 4 宿主，含模板复合标签）、`test_regressions.py` **16 failures**（3 条讨论句被误锁成只读 + 1 条裸 `不要修改` 漏判，各 4 宿主）；恢复修复版后两份文件全绿，`cmp` 确认恢复后与备份逐字节相同。全量 `tests/hooks` **1115 项 0 failures（1 skip）**；`bash scripts/check.sh` rc=0（§2/§3 版本一致 1.4.8，§10 总量 131715 ≤ 131715）；`SMOKE_TMP=<工作区临时目录> bash scripts/smoke-install.sh` rc=0（7 个场景全过，测后手工清理，脚本不删调用方目录）。写序列修复追加（同一基线，1.4.8 工作区）：红证据四轮分别 **4/8/10/3 failures**（读工具/纯读 shell/同文件多写、软链与预取变化、解释器/包装 stdin、脚本文件 `-s` 边界）；修复后 `test_write_accounting` + `test_heredoc_warnings` **42 项 0 failures**、全量 `tests/hooks` **1142 项 0 failures（1 skip）**、`tests/experiments/agent_runner` **92 项 0 failures**、`test_role_metric` **18 项 0 failures**；`bash scripts/check.sh` rc=0。未验证：四宿主真实 Hook 信任与输出消费仍需各自 probe；Windows/PowerShell 未验证；本版 CI 结果待推送后确认。

## 1.4.7 更新说明（2026-10-29）

修 heredoc 被当命令解析造成的误拦与基线不覆盖，收敛 pre/post 重复的结构告警，并把 pi 适配器的降级告警从「细节已隐藏」换成固定类别（规则正文未变，总量仍为 131715 字节）。

- **heredoc 正文按消费者分流（P1）**：`shell.py` 先在词法阶段证明正文边界，再判消费者。纯数据白名单冻结为 `cat`/`tee`/`wc`/`sort`/`uniq`/`tr`/`cut`/`head`/`tail`/`nl`/`od`/`hexdump`/`base64`/`md5sum`/`sha1sum`/`sha256sum`（须有静态有效命令名与同段正文绑定）；`python`/`python3`/`node`/`perl`/`ruby`/`php`（含 `python3.12` 这类点分版本后缀）按解释器正文数据处理；两者之外——壳集合 `sh`/`bash`/`dash`/`zsh`/`ksh`（含 `-s`、`sudo sh`/`env bash` 与 `bash -c` 的脚本阶段）、`xargs`/`sed`/`awk` 系列/`find`、未知命令、组尾重定向、非零 fd 与 fd 转接、管道——一律保守按壳脚本分析。引用 delimiter 只抑制外层 heredoc 展开，不阻止收到正文的壳执行；未引用正文里的 `$()` 与简单反引号仍按真实替换检查，`git reset --hard` 与 reviewer 的 `touch protected` 沿用原 deny。
- **`<<-` 与精确定界符**：`<<-` 只去前导 tab（空格与 CR 不算），定界符只做 quote removal、不做展开；`EOF ` / ` EOF` 不算结束行，`<< -EOF` 是普通 `<<` 加含 `-` 的定界符，`<<''` 以空行结束。
- **整次 legacy 回退**：动态定界符（`<<$X`/`<<$(...)`）、未闭合正文、嵌套 heredoc、任意 `${...}`、`$((...))`、复杂反引号、未引用正文里的反斜杠续行等无法证明的形态，丢弃整次候选 token 回到旧词法路径，并保留旧的 Git/写/`compound_unresolved` 证据（不出现「正文已删但只置 opaque」的中间态）；正文、真实替换、`-c` 脚本阶段与 argv 解包等新增递归任一无法完成也整次回退，不 merge 未知标志替代。
- **core 结构告警 pre-only（P2）**：五类基线结构缺口（命令结构无法解析、缺少可定位仓库根/cwd、写入目标不完整及该 gap、命令内目录变化、写入目标位于仓库外）保留原产生条件，只在 `pre_tool` 披露并在同一 pre 内去重；post 仍计算 prepared 用于指纹配对，但不再重复这些原句，post 自己的配对/记账缺口与 reviewer unknown 分支条件不变。指纹超时文案改为不含路径的 `基线指纹查询超时，基线检查降级`（顺带修掉路径泄漏）。这是事件作用域而非「已披露」状态：pre 未运行、post-only 宿主、缺口只在 post 出现时，具体结构原因不会被披露，属于已知信息损失，见 `hooks/README.md`。
- **pi 固定类别（P2）**：适配器白名单从 6 条换成 12 类（状态不可用 / 锁忙 / Git 查询失败 / 命令结构未覆盖 / 写入目标未覆盖 / 写序列记账缺口 / transcript 证据降级 / 分派·子代理降级 / 激活判定降级 / 工具权限未覆盖 / 输入或协议无效 / 内部异常），每类在诊断边界后按固定文案族匹配、按表顺序去重输出；仍是一次调用至多一条汇总、8192 字节 stderr 捕获、2048 字节最终告警。未知新文案保持 `core_stderr：核心有诊断，细节已隐藏`，绝不回显命中原文、路径或 stack。
- **回放读取守卫（P1 显式化）**：共用分析器新增 `Analysis.stdin_program`（正文不是可证明的数据消费者输入），组尾/fd 转接/管道/未知消费者都为真；`replay_read_guard` 先于「没有读取目标则放行」以 `target_unresolved` 拒绝，`is_read_only_command` 返回非只读且未知，`read_command_paths` 保留已知读取并置未知位。core 不消费该字段、不新增 deny；transcript 仍只取已知读取。

影响面：已证明的数据 heredoc 不再被误拦（`cat > f <<'EOF' … EOF` 的正文不再进命令流，外层 `f` 恢复完整写目标并进入首次快照与基线检查）；壳正文与真实命令替换的执行证据保留原有 deny；同一调用的结构告警从 pre/post 两条降为一条，pi 侧「细节已隐藏」变成按类别可见。

已知未覆盖：嵌套执行 heredoc（含 `$()`/反引号内的 heredoc）、任意 `${...}`（含简单 `${NAME}`）/`$((...))`/复杂或嵌套反引号、未引用正文里的反斜杠续行与跨行 `$()` 交互都走整次回退，回退仍沿用旧解析器的误拦与漏检，不构成沙箱；`<<-` 只认前导 tab，不做 CRLF 归一；Windows/PowerShell 未支持。旧的带路径指纹超时模板不再归入 Git 类别。

验证（本机 macOS、无 PyYAML，基线 `9c72000` / 1.4.6）：`bash scripts/check.sh` rc=0（§2 SKILL 1.4.7、§3 五处版本一致 1.4.7、§6b 适配契约、§10 总量 131715 ≤ 131715）；`SMOKE_TMP=<工作区临时目录> bash scripts/smoke-install.sh` rc=0（7 个场景全过，测后手工清理，脚本不删调用方目录）；`tests/hooks` **1095 项 0 failures（1 skip）**、`tests/experiments/agent_runner` 92 项（含部署副本的 `test_replay_read_guard` 49 项）、`tests/experiments/swebench` 56 项、`test_role_metric` 18 项全部 OK；`public-contract-callers`/`version-gate`/`design-gate`/`audit-overflow` 四个 case rc=0；`~/.local/bin/python3.12 -W error::SyntaxWarning` 编译本次改动的 `*.py`（shell/core/三个 hooks 测试/replay 守卫与其测试）0 issues。红→绿证据：`git show HEAD:easydev/hooks/shell.py` 下同一组解析探针为 `cat > out.txt <<'EOF'` → `opaque=True`、`git=[reset --hard]`、`commands` 含正文行 `hello`/`EOF`；修复后同一探针 `opaque=False`、`git=[]`、`commands=[['cat']]`、写目标 `out.txt` 完整；`sh <<'EOF'`/`xargs -I{} sh -c '{}' <<'EOF'`/`sed e <<'EOF'`/`awk '{system($0)}' <<'EOF'` 仍识别 `reset --hard`，`python3 - <<'PY'` 正文为数据且 `stdin_program=True`；`cat <<-EOF` 正文按 tab 剥离消费且其后的真实 `reset --hard` 仍被识别；未闭合正文保持 `opaque=True` 且不夸大证据。core 侧新用例在 HEAD 的 `core.py` 下 8 条失败（pre-only 与去路径文案），修复后 12 条全绿。pi 侧 catalog 做了变异自检：删掉 `probe 记录不可写` 分支后对应用例转红，恢复后全绿。

## 1.4.6 更新说明（2026-10-29）

收尾 1.4.5 遗留的三项已知问题（规则正文未变，总量仍为 131715 字节）。

- **`~` 目标不再被拼成假目录（P2）**：此前 `cd ~/x; printf y > a` 会把有效 cwd 记成 `<当前目录>/~/x` 并把写入标为「完整」，基线检查因此去看一个不存在的路径、放行且不做首次快照；`env -C ~` 走 `_wrapper_effective_cwd` 也有同一个漏洞（拼成 `<当前目录>/~`）。现两个接缝都改为「去引用后以 `~` 开头的目标一律未知」（`~`、`~/x`、`~user/x`、`'~/x'`、`env -C ~`、`sh -c 'cd ~/x; …'`）。**不做 HOME 展开**：Hook 不读 passwd、HOME 可能被宿主改写，标未知比猜错目录安全。`cd /abs`、`cd sub`、`cd ..` 的已知定位与完整候选不变，未知入口后用绝对 `cd` 仍可恢复。
- **`--write-batch`/`--only-write-batch` 候选全部不完整（P2）**：此前主传输候选仍是 `complete=True`，只有 `FILE`/`FILE.sh` 批次项不完整，与冻结设计的「全部标不完整」不符——虽然整段因 `write_unknown` 早退、行为等价，但表示法一旦随早退规则变化就会变成「有快照保证」的假象。现识别到选项名即置主目的与批次文件都不完整并保留 `write_unknown`；等号/分离/缺值/空值/动态值五种输入都覆盖，`--read-batch` 优先且行为不变。
- **门禁降级可见（P3）**：`tests/hooks/test_repo_gate.py` 在缺少 `~/.local/bin/python3.12` 时给出可见 skip 原因并声明「本次只证明默认解释器分支」；默认解释器 fixture 仍真实执行（CI 上 `python3` 即 3.12），不会变成「永远 skip」。

验证（本机 macOS、无 PyYAML，基线 `787f13d` / 1.4.5）：`bash scripts/check.sh` rc=0（§3 版本一致 1.4.6、§10 总量 131715）；`tests/hooks` **1047 项 0 failures（1 skip）**、`tests/experiments/agent_runner` 86 项 0 failures；`~/.local/bin/python3.12 -W error::SyntaxWarning` 全仓 `*.py` 编译 0 issues。解析器探针逐条核对：9 条 `~` 形态（含 `'~/x'`、`~root/x`、`env -C ~`、`env -C ~/x`）全部变为「未知 + write_unknown」且不再出现 `<cwd>/~/…`；`cd /tmp`/`cd sub` 仍完整带正确 cwd；`cd ~/x || cat in` 的失败边仍按 `/tmp/base` 定位；`cd ~/x; cd /tmp; printf y > a` 能恢复 `/tmp`；`--write-batch` 三种形式的主候选与批次候选全部 `complete=False`。

仍已知未修（缺证据，未在本次处理）：
- **Antigravity transcript 的 `GENERIC` 结果行错位**：需要真实「2 个调用只有 1 行结果」的日志夹具才能确认成立条件；盲改会动摇 1.4.1 实测过的真实日志解析（8/13 会话取得 references），先留档待真实样本。
- **`GIT_TIMEOUT_SECONDS=0.3` 在大仓库冷盘下可能超时降级**：缺少真实大型仓库的冷盘测量，不凭本地小仓库时延调整生产预算。

未验证：未在真实 rsync/openrsync 传输上执行；四宿主真实 Hook 信任与输出消费仍需各自 probe；Windows ACL/PowerShell 未验证；本版 CI 结果待推送后确认。

## 1.4.5 更新说明（2026-10-29）

修 1.4.4 发布后暴露的两类问题：①Hook 把 `rsync` 的选项值和源目录记成写目标，导致文档化的同步命令被误拒；②GitHub Actions 的「仓库门禁」失败（`tests/hooks/test_protocol.py` 的 docstring 含非法转义 `\w`，Python 3.12 起是 `SyntaxWarning`，而本机 `python3` 是 3.9、看不到该类告警）。规则正文未变，总量仍为 131715 字节。

- **rsync 读写布局重写（P2 误拒）**：此前 `_write_targets_for_command` 对 rsync 只做 `positional[1:]`，且不识别带值选项，于是 `rsync -a --exclude 'install-context.json' src/ dest/` 会把 `install-context.json` 与源目录 `src/` 都当成写目标，命中真实目录即 deny。现按冻结决策表判定：`-t` 是 `--times`（无值）；rsync 无 `--target-directory`（出现即未知布局）；单普通文件源 + 已存在目录目的复用 `_destination_targets` 得 `dest/<basename>` 完整候选；目录源/多源只记目的不完整；`--files-from`、`--read-batch` 置读取未知（read-batch 另忽略显式源、置写入未知、不解析批次）；`--remove-source-files`/`--remove-sent-files` 追加已知源为写目标；`--log-file` 追加明确写；`--backup-dir`/`--temp-dir`/`--partial-dir` 取值目录记不完整。短选项拆成 `_RSYNC_NO_VALUE_LETTERS` 与 `_RSYNC_VALUE_LETTERS = set("efBT")`（交集为空），白名单外字母（`Q`/`j`/`M` 等）一律走未知布局、不猜。
- **能力边界（如实披露，不宣称安全覆盖）**：目录目标、多源、`--files-from`、`--read-batch` 都是「披露后放行」，与 `cp -R` 同口径；整段写候选不完整时 `_prepare_write` 早退，因此多源 `--remove-source-files` 的源删除不被快照保护；不完整命令不推进成功写序列，也不触发审后提醒。
- **CI 修复（非法转义）**：`tests/hooks/test_protocol.py` 的中文触发词 docstring 加 raw 前缀，运行时文本不变。
- **门禁版本无关化（P2）**：`scripts/check.sh` §6b 的非法转义检查改为在默认解释器下也生效（原生 `ast.parse` + `compile` 双告警过滤，捕获 `SyntaxWarning`/`SyntaxError` 并逐文件汇总），不再依赖 3.12；新增 `tests/hooks/test_repo_gate.py`，从 §6b heredoc 提取生产扫描前缀（截断于唯一完整行 `for path in sorted(glob.glob("easydev/hooks/templates/*.json")) + ["easydev/hooks/manifest.json"]:`），在隔离临时目录用**默认 python3 与 `~/.local/bin/python3.12`** 各跑同一 fixture，要求都报文件名+行号并非零，并覆盖 raw／`rb`／bytes／隐式拼接／三引号／双花括号／真实续行／`\N{NAME}`／`\x41`／`\101`／`\u1234`／`\U00012345`／`\\` 合法对照（3.12 专有 f-string 表达式语法单列、不作为扫描器证明）。

验证（本机 macOS、无 PyYAML，基线 `139b36c` / 1.4.4）：`bash scripts/check.sh` rc=0（§3 版本一致 1.4.5、§10 总量 131715）；`tests/hooks` **1030 项 0 failures（1 skip）**、`tests/experiments/agent_runner` 86 项 0 failures；`~/.local/bin/python3.12 -W error::SyntaxWarning` 全仓 `*.py` 编译 0 issues（修复前 `test_protocol.py:45` 报非法转义）。决策表逐行用解析器探针核对，含原误拒场景 `rsync -a --exclude 'install-context.json' src/ dest/` → 写候选只有 `dest/`、`--read-batch` 两种输入都不产生完整 `dest/f`、`--remove-source-files` 单源得 `dest/f` 与源双完整候选。

未验证：未在真实 rsync/openrsync 传输上验证（判定基于本机 `man 1 openrsync` 语义与静态解析）；四宿主真实 Hook 信任与输出消费仍需各自 probe；Windows ACL/PowerShell 未验证；本版 CI 结果待推送后确认。

## 1.4.4 更新说明（2026-10-29）

按独立深度审查（`review-2026-10-29-v1.md`，针对 1.4.1 的 20 条确定发现：P1×2、P2×11、P3×7）逐一复核并修复；在 1.4.3 之后发布。规则正文（`SKILL.md` / `references/`）未增删一字，总量仍为 131715 字节。

- **P1 复合结构绕过（Hook）**：`shell.py` 新增有限复合结构解析（`( list )`、`{ list; }`、`if/elif/else/fi`、`while/until/do/done`、`for … in …; do…done`、`case…esac`、命令位 `!`），括号与控制流关键字按真实语法参与分析，不再把 `(git reset --hard)` 这类命令算成未知词；能拆解的复合结构照常进入 Git/只读/读写的既有管线。只有「已识别复合结构但拆解失败」进入新的窄类别 `compound_unresolved`：reviewer 只读 `deny` 并提示改用简单命令，其他会话告警放行；其余既有 `opaque`/未知结构仍维持原 fail-open 口径。`tokenize` 增加 `raw_source`，结构扫描与既有词法状态（注释止于物理行、引号内字面、单引号外反斜杠+换行在运算符组合前消除）共用一份状态。
- **P1 回放守卫 `~user` 绕过**：`replay_read_guard._resolve` 在主目录展开后若仍残留 `~` 一律 `GuardFailure("target_unresolved")`，不查 `getpwnam`、不回显目标；`~/x`、`$HOME/x` 的既有展开与归属规则不变。
- **P2 命令替换复杂度**：`_expand_substitutions` 改为单趟栈式配对（未闭合只丢弃自身、提升完整后代、非重叠切片），消除未闭合 `$(` 的二次方退化；提取移到 `_strip_redirects` 与前置 `KEY=VALUE` 剥离**之前**，覆盖重定向目标、无命令名重定向、`<<<`、`>&/<&` 动态词、前置/纯赋值、`env/sudo/command/exec/shell -c/eval` 外层词、find/sort 带值选项、`for`-in 值、`case` selector/pattern，关闭「替换源码被过滤后漏扫」这一整类。
- **P2 cwd 已知性贯通**：`analyze()` / `reviewer_violation()` / `read_command_paths()` 增加末位可选 `cwd_known`（位置调用兼容，无 CLI/协议变化）；`(路径, 已知性)` 成对跨替换、包装、控制结构与短路出口传递，未知 cwd 下相对读记 `read_unknown`、相对写记 `write_unknown` 且目标不完整，绝对目标仍可判定；回放守卫 `analyze(command)` 的既有 `(None, True)` 语义不变。
- **P2 Git 判定**：`git push` 的任意 `+ref`（含无冒号的 `+main`）一律判强推（`--dry-run` 仍豁免）；`git checkout` 按已知选项布局取位置参数，`.`/`..`、绝对路径与可信 cwd 下确实存在的相对路径判为路径还原并 `deny`，普通分支切换仍放行，未知选项布局不猜、无 cwd 时不用进程 cwd 兜底；`_git_actions` 支持连续 `-C` 并把有效 cwd 带到规则侧（`_prelock_deny`、正式规则、reviewer 调用点都补传可信 cwd）。
- **P2 find/sort 读写分离**：`find -delete` 记写目标并置 `write_unknown`；`find -exec/-execdir/-ok` 同时置 `write_unknown` 与 `read_unknown`（参数不再当搜索根，回放守卫因此 fail-closed）；`sort` 纳入只读分类，`-o/--output` 记写目标且该值不进读取集合，缺值时不完整。
- **P2 中文语境显式调用**：`EXPLICIT_INVOCATION_RE` 边界改用 ASCII 字符类，`请使用 easydev`、`帮我用$easydev`、`开始使用easydev` 都能激活守卫；ASCII 连写（如 `easydev_helpers`）仍不误判。
- **P2 分派 epoch**：`_match_dispatch` 的摘要匹配与唯一兜底两个候选推导式补 `epoch` 过滤，旧 epoch 的同摘要分派不再把新 epoch 的 child 降级为 `role_only`。
- **P2 激活作用域文档化**：`hooks/README.md` 明确状态与激活按仓库（含 worktree）分区，跨仓库需各自激活、不继承保护（实现未改）。
- **P2 测试默认上下文**：`tests/hooks/support.py` 默认改为与生产一致（不配 `task_root`，走自动快照），旧手工核对路径用例改用新的 `use_manual_baseline()` 显式 opt-in，缺基线必须 `deny` 与权限/软链核对的断言全部保留。
- **P2 Git wrapper 自递归**：测试夹具在改写 `PATH` **之前**用 `shutil.which("git")` 解析真 Git 绝对路径，缺失时 skip，不再生成会 exec 自身的 wrapper。
- **P2 pi 适配器 stderr**：stderr 改为 `pipe` 并做有界聚合（8192 字节捕获、2048 字节输出上限），每次调用至多一条汇总告警，只披露白名单类别，不回显路径、payload 或异常 stack；spawn 失败/非 0 退出/信号终止/超时/输出超限都可见且仍 fail-open 放行。
- **P2 fail-open 宿主编码**：`core.run()` 的三处（输入超限/非法 JSON、协议故障、内部异常）改经 `encode()` 输出，Antigravity `PreToolUse` 得 `{"decision": "allow"}`、DSH 得 `{"permissionDecision": "allow"}`、pi `input` 得 `{"action": "continue"}`，不再是空对象。
- **P3 六项**：`models.select` 对出现但为空/非字符串的 `models_file` 直接失败（不再静默回退）；`_check_baseline` 不再对正常首跑报「首次运行或状态丢失」；`check.sh` §6 逐级校验升级示例并修正诊断索引；`manifest.json` 分发清单补 `__init__.py`，`test_install.py` 断言源分发目录文件集与清单一致；`read_health` 缺失返回 `health_unreadable` 且安装时用 `O_EXCL` 初始化空健康文件（不覆盖已有）；`_evidence_lines` 对同时含冻结模板字面量的「模板如下」行不再整行丢弃；`Locks.acquire` 中途失败逆序释放已获 fd 后再抛原异常。

验证（本机 macOS、无 PyYAML，基线 1.4.3 / `4fe1ec0`）：`bash scripts/check.sh` rc=0（§3 版本一致 1.4.4、§10 总量 131715 ≤ 131715）；`tests/hooks` 898 项 OK、`tests/experiments/agent_runner` 77 项 OK、`swebench` 56 项 OK、`test_role_metric` 18 项 OK；`public-contract-callers`/`version-gate`/`design-gate`/`audit-overflow` 四个 `run.sh` 全部 rc=0。反例逐条留红绿：复合结构的主代理/reviewer 判定、未闭合替换的 watchdog 耗时、`printf x >$(…git reset --hard…)` 与 `OUT=$(…) true` 的替换漏扫回归、checkout 分支切换与路径还原对照、find/sort 读写目标分离、中文触发词、旧 epoch 同摘要分派、默认自动快照首写原字节、`~root` 拒绝、pi stderr 单条汇总、三类 fail-open 的宿主形状、锁失败后重获、manifest 文件集。

未验证：四宿主真实 Hook 信任、stdin 结构与输出消费仍需各自 probe（本版未在真实 Antigravity/DSH 进程执行）；pi 适配器仍只经 Node 夹具与字符串门禁验证，未做 TS 类型检查；Windows ACL/PowerShell 未验证；本版未取得 CI 运行结果；`transcripts.py` 的 Antigravity `GENERIC` 行错位与 `GIT_TIMEOUT_SECONDS=0.3` 大仓库降级仍是已知未验证风险。

## 1.4.3 更新说明（2026-10-29）

修掉生成物残留与默认模式两个使用问题：此前 `generate --output <root>/<release>/<host>` 的版本号目录由调用方手工选择，脚本从不清理旧目录，升级后 1.4.1/1.4.2 这类历史生成物会一直留在配置根下并容易被误读（其中还可能有 probe 模式的旧 context）。本版把 `generate` 默认改为 `enforce`，新增 `--output-root` 稳定布局与 `prune` 清理旧版本目录；`apply`/`uninstall` 的“不动用户改动”语义不变（同标识但内容不同直接非零退出并保留原文件）。规则正文与预算未变，总量仍为 131715 字节。

- **默认 enforce**：`generate --mode` 的默认值从 `probe` 改为 `enforce`。此前照 README 首次接入会生成 probe 配置（只记录、不拦截），用户容易以为已生效。现在不写 `--mode` 就是真拦截；需要先观察的宿主仍可显式 `--mode probe`。模式写在生成命令与 `install-context.json` 里，切换后必须重新 `apply`。
- **稳定输出布局（`--output-root`）**：新增与 `--output` 互斥的 `--output-root <root>`，把生成物固定写到 `<root>/<host>/`。同一路径重复生成只覆盖本插件自己的文件，升级不再堆积 `<root>/<X.Y.Z>/`；`generate` 发现同级的旧版本目录时在 stderr 提示，并把它列进结果的 `stale` 字段。
- **`prune` 清理旧版本目录**：默认 dry-run，`--apply` 才删除，`--keep <release>` 保留指定版本（当前 release 始终保留）。只删“完全由本插件生成”的版本号目录：目录名须为 `X.Y.Z`，每个宿主子目录必须带 `name`/`release` 与目录名一致的 `install-manifest.json`，且不得含未知文件、未知子目录或任何软链——不满足就跳过并给出原因。删除后该版本的 `uninstall` 清单不可用，输出会提示：旧版本若仍 apply 在宿主上，先用旧清单卸载或用当前版本重新 apply 覆盖。root 自身是软链直接拒绝，祖先链软链（如 macOS `/tmp`）按真实目录处理。
- **升级不动用户改动（保持）**：`apply` 仍按条目摘要匹配，未知/被改过的条目保留；被改条目若与本插件同标识（同一 `core.py`）则拒绝写入并非零退出，原文件与备份都保留；`uninstall` 只移除与清单一致的条目。新增用例 `test_upgrade_never_overwrites_user_modified_entry` 固定“重新生成 + 再次 apply”时用户改过的条目不被覆盖。
- **测试与门禁**：`tests/hooks/test_install.py` 新增 7 项（默认 enforce、`--output-root` 原地覆盖、两个输出参数互斥、`stale` 提示、prune 的 dry-run/apply/keep、用户内容与软链/外来清单跳过、软链 root 拒绝、升级不覆盖用户改动）；`check.sh` §6b 的 install.py 契约串补 `prune`、`--output-root` 与 `default="enforce"`。
- **版本**：根 README、`easydev/README.md`、`SKILL.md` metadata、本 CHANGELOG 与 `hooks/manifest.json` 同步为 1.4.3，`tests/hooks/support.py` 夹具版本同步；规则文档总量未变（131715 字节）。

验证：本机 macOS、无 PyYAML。hooks 套件 765 项（新增 7 项）通过；`agent_runner` 71 项、`swebench` 56 项、`test_role_metric` 18 项，`version-gate`/`design-gate`/`audit-overflow`/`public-contract-callers`/`smoke-install` 与 `check.sh`（§3 版本一致 1.4.3、§6b 新契约串、§10 总量 131715）全部通过。真实执行：用 1.4.3 安装器把本地插件树更新到 1.4.3，四个宿主改走 `--output-root <plugin-root>/config` 稳定布局，`prune --root <plugin-root>/config` 先 dry-run 再 `--apply`，删掉 `config/1.4.1` 与 `config/1.4.2` 两个旧目录，`config/{pi,codex,antigravity,dsh}` 留在原处；`install-context.json` 为 1.4.3/enforce，激活后危险 Git 实跑仍返回 block。

未验证：codex 与 antigravity 的宿主 hooks 文件仍需用户在自己终端 `apply`（本沙箱不能写 `~/.codex`、`~/.gemini`），四宿主真实 Hook 信任与端到端拦截仍需各自 probe；`prune` 无法判断旧版本是否仍 apply 在宿主配置里，只能靠目录形状与清单核对，删除前的风险提示已写进输出。

## 1.4.2 更新说明（2026-10-28）

修复 1.4.1 在 GitHub Actions 上的失败：回放守卫的 `rg --files` 正例假定了宿主机已装 `ripgrep`；同时清掉 `hooks/shell.py` 文档字符串里的非法转义（Python 3.12 起报 `SyntaxWarning`，CI 日志已出现）并把编译期告警纳入门禁。不改变守卫判定口径、规则正文、预算与状态机，规则文档总量仍为 131715 字节。

- **CI 失败根因**：1.4.1 新增的 `test_replay_read_guard.py::test_rg_files_roots_are_all_checked` 在允许根内真实执行 `rg --files src` 并断言 stdout 含 `app.py`，但 `ubuntu-latest` 默认没有 ripgrep，`rg` 未找到时 stdout 为空，报 `AssertionError: 'app.py' not found in ''`（run `40713332719` 的「行为 runner 与进程清理回归」；同轮其余九项与 PowerShell 语法门禁均通过）。本机 macOS 装有 ripgrep，该环境假设此前未暴露；两条 deny 正例在拒绝时不执行原工具，所以只有放行正例受影响。
- **修复**：放行正例保留“守卫必须 allow”的断言，只有 `shutil.which("rg")` 命中时才断言原工具真的执行并列出工作区文件——与本套件 `cp -t` 的 GNU 差异同一口径（缺工具就不宣称真实执行）；CI 的行为 runner 作业新增 `install_ripgrep: true`，用 `apt-get` 安装 ripgrep 后覆盖真实执行分支。守卫解析、放行与拒绝口径未改。`tests/README.md` 补记这一环境前提。
- **非法转义与门禁**：`hooks/shell.py` 的 `_strip_line_continuations` 文档字符串写成 `\``，在 Python 3.12 起是非法转义（`SyntaxWarning: invalid escape sequence '\`'`，CI 日志已在导入时出现，未来版本会变硬错误；`ast.parse` 不报，只有真编译才暴露）。改写为 `\\``，渲染结果与语义不变（仍是 Bash 行续接的说明文字），无行为改动。`scripts/check.sh` §6b 的 Python 检查从 Plugin 脚本扩到全仓库 `*.py`，并在 `warnings.catch_warnings()` + `simplefilter("error", SyntaxWarning)` 下真编译一次，把非法转义这类编译期问题挡在本地与 CI（3.12 之前不会触发，CI 的 3.12 生效）。
- **版本**：根 README、`easydev/README.md`、`SKILL.md` metadata、本 CHANGELOG、`hooks/manifest.json` 与 `hooks/README.md` 的安装示例路径同步为 1.4.2；`tests/hooks/support.py` 的安装上下文夹具版本同步；规则文档总量未变（131715 字节，棘轮与 1.4.0 的双写数值不变）。

验证：修复前用 `PATH=/usr/bin:/bin:/usr/sbin:/sbin`（无 ripgrep）复现 CI 的同一失败（`AssertionError: 'app.py' not found in ''`），修复后同一环境用例通过；装有 ripgrep 的本机仍走真实执行分支，将断言改为 `app.pyx` 后用例失败、恢复后通过。转义：本机 `python3.12 -W error::SyntaxWarning` 全仓库 `py_compile` 在修复前报 `hooks/shell.py:299: invalid escape sequence '\`'`、修复后 0 个告警；把临时 `x = "\d"` 文件放进仓库后，3.12 下 `check.sh` rc=1 并点名该文件，删除后恢复 rc=0。本机 macOS、无 PyYAML（降级分支）：`check.sh` rc=0（§3 版本一致 1.4.2，§10 总量 131715 ≤ 131715）、`smoke-install.sh` 通过（本机沙箱拒绝 `mktemp -d` 建临时 HOME，改用脚本自带的 `SMOKE_TMP` 指向工作区临时目录，脚本不删除调用方目录，测完手工清理）、`version-gate`/`design-gate`/`audit-overflow`/`public-contract-callers` 通过（11 个伪修复均被拒）、`test_role_metric` 18 项、`agent_runner` 71 项、`swebench` 56 项、`hooks` 758 项全部 OK。推送后 CI run `40794067670` 11/11 项通过（`headSha` 即本版本提交，含 3.12 下的全仓库编译期告警门禁与安装 ripgrep 后的 `rg` 正例真实执行）。

未验证：无 ripgrep 的机器上该正例只覆盖守卫的放行判定，真实执行证据仍只来自装有 ripgrep 的环境；本版未在四宿主真实进程做 Hook 端到端 probe。

## 1.4.1 更新说明（2026-10-28）

修正 1.4.0 的四处真实适配与性能问题（Antigravity transcript 归因、Antigravity Hook 协议、未激活会话开销、脏目标基线协议），并按 v2 复审修正带 transcript 的未激活短路、Antigravity `PostToolUse` 归一与非工具事件 Flat 结构，按 v3 复审修正未激活 child 成功读取 `SKILL.md` 后的局部激活及其读取消费去重；规则正文未新增，总量不变。

- **Antigravity transcript 真实解析（P1）**：`hooks/transcripts.py` 对 `PLANNER_RESPONSE.tool_calls[].args` 的字符串值做配对双引号解码（失败保留原值），`read_file` 的 `Path` 与 `run_command` 的 `CommandLine` 走同一解码；真实日志无 `tool_calls[].id`、工具结果在 planner 行之后连续的独立 `GENERIC` 行，改按 `call_index` 位置映射（优先 `plan_row+1+call_index`，非连续时向前扫描但不跨过下一条 `PLANNER_RESPONSE`），`GENERIC.status == DONE` 不再等同于成功：`run_command` 只从宿主元数据头（`Created At`/`Completed At` 之后、`Command output:`/`Output:` 之前的元数据区，含输出被截断时的 `Here is a preview …` 前言）取 `Command exited with code N`（兼容 `The command exited …`），头部为 0 才确认、非 0 或缺失都不确认，输出正文里的同名字样不能覆盖头部退出码；读取类工具要求 DONE、`content` 是非空字符串、结果头无明确失败标记，且结果头里有整行匹配的带行号范围读取结果行（`Showing lines <int>-<int> of <int>`、`Showing lines <int> to <int>`、`Partial read (lines <int>-<int> of <int>). Showing bytes <int>-<int> of <int> in this line range, truncated at the <int>-byte limit.` 及其两种已知续读指引（`call this tool again with the same StartLine and EndLine and ByteOffset=<int>.` / `read it with a larger byte budget.`））或完整措辞的真实截断通知（`The tool's output was truncated due to being too long. …`）；`Created At`/`Completed At`、`File Path`/`Total Lines`/`Total Bytes` 与加行号说明只是宿主包装，只用于让证据扫描跨过它们，不能单独证明读取成功（只有时间戳、时间戳后只有空白、正文里才提到这些字样、首段说明文字恰好以 `Showing lines`/`The tool's output was truncated`/`Here is a preview` 开头、数字后粘连文本与数字格式示例句、`Partial read` 点号后的任意其它尾句或缺少字节范围/上限说明都保留 requested），缺 content、空 content、非字符串 content 同样保留 requested（“没有 error 字样”不再是成功证据）；无真实 ID 时用稳定合成 ID `ag:<planner 偏移>:<call 序号>` 参与同 ID 冲突/去重。以本机 13 个真实 `~/.gemini/antigravity/brain/*/…/transcript.jsonl` 只读实测：修正前 `references` 恒为空、`confirmed` 全为 false、`confirmed_skill_read_offset` 恒为 `-1`；修正后 13 个中 8 个取得 `references`，`confirmed_skill_read_offset` 在 6 个会话上返回真实偏移。
- **Antigravity Hook 协议（P1）**：模板改为命名 Hook 组 `{"easydev-hooks": {"SessionStart": [{"hooks": [{"type": "command", …}]}], …}}`；`install.py generate` 为每个事件槽位生成带 `--event <EventName>` 的命令，`_entry_records`/`apply`/`uninstall` 识别命名组（顶层 `hooks` 仍兼容 Codex/DSH，merge 保留其他命名组，`probe→enforce` 仍替换而不追加）；`core.py` 新增 `--event`（stdin 无事件名时以 CLI 事件为准，stdin 有时以 stdin 为准），支持 `workspacePaths` 数组（取第一个可用路径，多个时告警）并保留 `workspacePath`；Antigravity `PreToolUse` 放行输出 `{"decision": "allow"}`，DSH `PreToolUse` 放行输出 `{"permissionDecision": "allow"}`，Codex/pi 契约不变。未在真实宿主执行 `--mode probe`，不宣称 Antigravity/DSH 已端到端验证。
- **未激活会话 O(1) 短路（P2）**：`handle()` 最入口只读**本事件所属仓库分区**的 actor 状态（`<state_root>/actors/<hash(host, session, actor)>.json`，一个 0600 小 JSON），分区由新增的廉价仓库根 `paths.cheap_repo_root()` 定位——从 tool cwd（无则 record.cwd）逐级向上找 `.git` 目录/文件，不启动 Git 子进程，无 cwd 时直接走完整判定。actor 明确为未激活且事件不是 `input`/`child_start`/“读取精确 `SKILL.md` 的 post”时立即按宿主协议编码放行，不调 Git、不 `_prepare_write`、不建锁、不写状态、不再刷 post 告警；首次事件走一次完整判定并写下只含 `activation_scope` 的锚点，此后才是常数开销，状态不可读时退回完整判定并按既有 fail-open 告警放行。分区与权威 actor 状态一致，因此同一会话在另一 Git 仓库的未激活判定不会掩盖本仓库的激活状态（r1 审查的跨仓库漏拦源于此前按 host/session/actor 全局共享的 `sessions/` 索引，该索引已删除，也不再存在“写/删失败后陈旧 inactive 长期生效”的问题）。本机实测未激活 `PreToolUse(Write)`：修正前 56.3 ms/次（进程内，Git 子进程为主），修正后首次 59.6 ms、稳态 0.46 ms（Codex）、0.48 ms（DSH，并返回 `{"permissionDecision": "allow"}`）、0.45 ms（Antigravity，并返回 `{"decision": "allow"}`）；CLI 总耗时仍受解释器启动与 import（约 57 ms）限制，未改变宿主侧进程模型。
- **脏目标基线改为自动快照（P1 UX/安全）**：不再要求模型先提供 `EASYDEV_TASK_ROOT` 与手工 `baseline/`。需要内容基线的目标（dirty/untracked/unreconstructible）在 `_prepare_write` 预取阶段（task 锁外）把**首次**当前内容保存到 `<state_root>/baselines/<task_key>/<repo_id>/<相对路径>`：目录 0700、文件 0600、逐层 `dir_fd + O_NOFOLLOW`、`os.link` 发布不覆盖；第二次写不覆盖首次快照。源文件非普通文件/软链/超过 8 MiB/不可读 → `deny` 并给出可操作原因；`clean_tracked`/`absent` 不要求快照；成功 post 后的外部修改仍 `deny external_modification`；显式 `EASYDEV_TASK_ROOT`/机器 `task_root` 存在时优先旧的手工核对路径（含 `reused_task_root`/epoch 复用限制），不再出现 `missing_task_root`。README 与 `hooks/README.md` 明确该快照是私有缓存、不是业务备份，Hook 仍不写业务文件。
- **带 transcript 的未激活短路与同回合 SKILL 激活（P1）**：`_activate_input` 只在 actor 已激活（`task_active`/`role_only`）时凭 `transcript_key == last_transcript_input` 早退，未激活时继续处理 `skill_read_offset`；`_handle_state` 只要 `session_id` 存在且未激活就写 `activation_scope: "inactive"`（不再用 `not actor`，此前 `last_transcript_input` 先写入 actor 导致锚点永不落盘，带 `transcript_path` 的真实首回合之后每次工具调用都重付 Git 探测与写预取并刷 post 告警）；只有 `activation_scope == "task_active"` 才执行 `_prepare_write`，`_run_rules` 在 `not scope_active` 时对所有事件直接返回（含 `post_tool`/`child_done`）。Codex 真实 `UserPromptSubmit`/Pi `input`（带 transcript、未激活）后后续 `PreToolUse(Write)` 零 Git 子进程、零新锁、零告警；Antigravity `PreInvocation #1`（带 `transcriptPath`、无 `prompt`）→ 同回合 `PostToolUse(read_file SKILL.md)` 成功 → `PreInvocation #2` 能激活（同一 `USER_INPUT` 记录键不再挡住），已激活时的同记录去重与停用边界不变。
- **Antigravity `PostToolUse` 归一（P1）**：`FIELD_TYPES["antigravity"]` 补 `error`/`invocationNum`/`initialNumSteps`；`normalize_antigravity` 把官方整型 `stepIdx` 转成回合键（不再被 `_string()` 丢成空串），`toolCall` 内无 `id` 时回退合成 ID `step:<stepIdx>`（官方载荷没有调用 ID，同一步内多调用共用该 ID，写配对按 ID 覆盖，已在 `hooks/README.md` 披露），`PostToolUse` 按顶层 `error` 判定结果（非空字符串 = 失败，缺失或空串 = 成功，不依赖真实宿主没有的 `status`）。此前真实 Antigravity 下 `record.outcome`/`tool["id"]` 恒为空，导致 `SKILL.md` 直读无法激活、`pending_writes`/`last_success`/`write_seq` 永不建立。
- **Antigravity 非工具事件 Flat 结构（P2）**：`hooks/templates/antigravity.json` 只保留 `PreToolUse`/`PostToolUse` 的 Grouped 包装（`matcher` + `hooks[]`），`SessionStart`/`PreInvocation`/`Stop` 改为官方 Flat handler 对象（`{"type": "command", …}`）；`install.py` 的条目识别/合并/卸载本来就按清单摘要匹配条目（`_entry_command` 优先取顶层 `command`），Flat 条目照常 `probe→enforce` 替换、保留用户改动、只动 `easydev-hooks` 组；`check.sh` §6b 改为按事件类别断言结构（工具事件必须有 `hooks` 数组与 `matcher`，非工具事件必须 Flat，`PreInvocation` 必须注册），并保留 `--event` 注入检查。
- **未激活 child 成功读取 `SKILL.md` 的局部激活（P2）**：此前 `_run_rules` 的全事件未激活早退发生在 `_record_post` 之前，而 `_restore_from_skill_read` 又排除 child，导致未激活子任务即使成功读取精确安装路径的 `SKILL.md` 也保持 `inactive`，随后的嵌套分派被静默放行。现把 `_record_post` 的 child 局部激活分支抽成 `_activate_child_local_scope`，在未激活早退处只对“可信 child + 成功读取精确 `SKILL.md`”的 post 调用它：只把该 actor 置为 `task_active`（`role_source: skill_read`），不建立父任务绑定、不写父任务写序列、不开新 epoch；失败、只有 requested/结果未知、其他路径的同名文件都不激活。普通未激活 child 的 post、根 actor 的未激活 post 仍不进入 `_record_post`、不刷告警，未激活根会话的 O(1) 零 Git 稳态短路不变。该局部激活与根路径共享“同 actor、同工具调用 ID 只能作为一次激活证据”：首次接受时把调用 ID/digest/epoch 写入 actor 级 `consumed_read_ids`/`consumed_reads`（不写任务缓存、不建父任务/epoch），已 `task_active` 的 child 成功读取也补记该证据但不重复激活；因此显式 `active=false` 之后重投同 actor、同调用 ID 的成功读取（同参数/同结果，或改参数/改 `success`↔`completed` 拼写）都保持 `inactive`、嵌套放行，只有新的调用 ID 的成功读取才重新启用本 actor 的禁嵌套约束。
- **测试提速与门禁**：`tests/hooks/support.py` 改为 `setUpClass` 一次建模板 Git 仓库并逐例 `copytree`，协议与规则用例经进程内 `core.run()` 驱动（CLI 入口、安装器与分发启动仍用子进程）。hooks 套件从 546 项 458.8 s 降到 608 项 73.5 s（本机 macOS，`<120 s` 目标达成），后续修复轮补测试后为 758 项（约 110 s）；CI 的 Hook 离线矩阵超时从 10 分钟调回 5 分钟。新增 `test_baseline_auto.py`、`test_short_circuit.py`、真实形状的 Antigravity transcript 夹具与命名组安装用例；`test_transcripts`、`test_install`、`test_protocol` 同步更新。v2 复审修复再补：带 transcript 的未激活锚点/零开销/同回合 `SKILL.md` 激活（`test_short_circuit.py`）、官方 Antigravity 载荷的激活与写序列闭环（`test_protocol.py`）、Flat 非工具事件的生成/apply/uninstall/用户改动保护（`test_install.py`）；v3 复审修复再补：未激活 child 成功读取 `SKILL.md` 的局部激活与禁嵌套，以及局部激活的读取消费去重（显式停用后重投旧成功读取仍 inactive、新调用 ID 才重新激活；`test_short_circuit.py`，含 Pi 环境变量 child 的真实 CLI）。FIFO 写入目标由“告警降级”改为“拒绝”（非普通文件没有可信首次内容），对应旧用例改名并改断言。
- **版本**：根 README、`easydev/README.md`、`SKILL.md` metadata、本 CHANGELOG 与 `hooks/manifest.json` 同步为 1.4.1；规则文档总量未新增（仍为 131715 字节，棘轮与 1.3.2 的双写数值不变）。

未验证：四宿主真实 Hook 信任、stdin 结构与输出消费仍需各自 probe（本版未在真实 Antigravity/DSH 进程里执行 `--mode probe`，也未做端到端拦截验证；Antigravity 的 Grouped/Flat 事件结构与 `PostToolUse` 的 `error`/整型 `stepIdx` 只按官方文档与离线夹具核对）；Antigravity 只做真实 transcript 只读归因实测，桌面端未装 Hook；DSH 本机无 CLI；pi 适配器仍只有 Node 夹具。离线全绿不等于宿主强隔离证明。

## 1.4.0 更新说明（2026-10-27）

按 `ROADMAP.md` 落地可选的 Hook Plugin 与回放 Harness 增强：规则正文只做必要措辞修正，确定性检查放进独立 Plugin，不进入 Skill 安装集。契约设计与验收口径见任务设计 v3（外部记录），本版不声明真实宿主已端到端验证。

- **P0 transcript 归因**：`tests/experiments/role_metric.py` 新增 `--host pi|antigravity|codex`（默认 pi）、`--transcript`、可重复 `--child-transcript` 与可选 `--role-map`；pi 默认行为与 JSON 字段保持不变。Antigravity 解析 `PLANNER_RESPONSE.tool_calls[]` 的明确读工具与静态读命令，Codex 分开支持 rollout（`response_item/function_call`）与 `exec --json`（`item.*`）两种格式，同 ID 优先 completed、畸形行计数、只把有可关联成功结果的读取标为 `confirmed`；交接 prompt、补丁与 `update_plan` 里的路径不再污染读取统计。非 pi 输入必须显式文件，不扫描用户会话目录。
- **P0 回放读取守卫**：`tests/experiments/agent_runner/replay_read_guard.py` 在隔离 `CODEX_HOME`、所有 before 快照之前生成 `<run_dir>/policy/` 受信脚本、policy 与工作区 `.codex/hooks.json`；codex invocation 增加 `--dangerously-bypass-hook-trust`（跳过 Hook 信任确认，不跳过 sandbox/approval）。守卫对 canonical workspace 与被测 Skill 副本两个允许根之外的可观察读取一律 `deny`，覆盖 HOME 内外、sibling、软链、`..`、显式系统路径；递归读取前 lstat 不跟链枚举整棵候选树，`rg --follow`/`find -L`/`ls -L` 固定拒绝，每调用累计 20k 入口/2s，超限或异常也 `deny` 并记脱敏健康失败；模型前探针失败不启动回放。
- **P1–P3 可选 Plugin**：新增独立 `easydev/hooks/`（Python 共享核心、四宿主 envelope、状态/锁、shell/路径解析、唯一 models validator、transcripts、installer、pi 薄适配器与原生模板）。P1 覆盖破坏性 Git（包装解包、`-C`、多段、`reset --hard`、`checkout --`、`restore` 区分 `--staged`、`clean -f`、`stash`、强推）、脏/未跟踪/不可重建目标的基线只读核对与 reviewer 只读；P2 校验 models（来源顺序、无合并、重复键、完整 ID、升级相邻差异、局部覆盖合成后复验）、reviewer 交接格式与可证 child 的禁嵌套；P3 只在根 actor 正常 settle 且审查后又出现代码写入时每回合提醒一次，可信 child 写进入共享写序列、checkpoint 取 `max`、旧 epoch 不归并。运行期故障告警放行；回放守卫不复用 fail-open。
- **安装与文档**：`hooks/install.py` 默认只生成到显式 `--output`，`apply` 才按唯一 command 标识合并、保留原字节备份并原子写入；`uninstall` 只移除本 Plugin 条目。`hooks/README.md` 写四宿主安装/probe/激活/能力差异/降级/卸载与 Windows 限制；`easydev/README.md` 增加可选 Plugin 入口。Plugin 不安装 Skill/tests，不改 models 与用户宿主配置。
- **模型措辞与门禁**：`references/models.md` 的“不另设运行时插件”改为“Skill 无内置运行时依赖；可选 Plugin 复用同一 schema 预检”，并用同节精简抵消新增字节。`check.sh` §1 纳入 `*.ts`；§3 把 `hooks/manifest.json` release 纳入 easydev 版本组；§6 改为 import `hooks/models.py` 唯一 validator 并保留 README 跨供应商示例断言；新增 §6b 的 Python AST/JSON/pi 契约静态检查；§9 新增“SessionStart 不注入/不 overwrite/不定档、Plugin 分发与安装器不含 Skill/tests”契约。§10 范围不变，总量实测降至 131715 字节并向下重设棘轮，`MAX_TOTAL` 与本节合计不得超过 131715 字节双写同步，不上调。
- **测试与 CI**：新增 `tests/hooks/` 一组离线用例文件（当前 16 个 `test_*.py`，含 r3–r9 修复回归）与 `agent_runner/test_replay_read_guard.py`，按“合规放行、违规拒绝、未激活放行、畸形/异常降级”四分支覆盖四宿主 envelope，并回放激活/role_only/共享写序列/双审查逆序/换任务旧根拒绝/显式文档排除等场景；`tests/README.md` 增加第八项命令，`tests/behavior.md` 登记 B68；CI 新增 Hook 离线矩阵项（不装 PyYAML、10 分钟），原九项保留。

- **P3 完成事件与父子绑定（施工审查后修订）**：完成事件只认结构化成功终态 + 结构化报告，显式 `failed`/`cancelled`/`timeout`/`running` 优先排除，非空报告不能把失败终态反转成 completed。Codex 按官方子 Hook 契约（子事件 `session_id` 是父 session、`agent_id` 才是 child actor）关联：模板注册的 `SubagentStart`/`SubagentStop` 用父 session + child `agent_id` 匹配父分派记录，完成后由 `SubagentStop` 的 `last_assistant_message` 计入；无需宿主不存在的 `parent_session_id`，无法关联时明确告警并只保留 `role_only`，不宣称已支持。pi/Antigravity/DSH 标记 `completion_events=false`，可加载 `Stop` 但无法可靠归因审查后写入，P3 不启用并披露能力缺口。父子关联按父分派 pre 记录（分派 ID、初始任务摘要、父 session、epoch）固定 epoch：已有绑定的 actor 重投 `SubagentStart` 时优先返回既有绑定，绝不凭“当前唯一待关联”改绑新 epoch；匹配缺失/歧义或 epoch 已退役时只保留 `role_only`，不写父任务写序列/基线/审查关系；root 状态键含 host+root session+root actor。写入配对键含 actor + task epoch + 调用 ID 并核对目标集合，父子同名工具 ID 互不覆盖。
- **状态与预算加固（施工审查后修订）**：私有状态只规范化已核实的系统临时根别名，其余层级 `dir_fd + O_DIRECTORY|O_NOFOLLOW` 逐层 `fstat` 校验；`task_root` 从其祖先链起逐层核验（任何一层软链即拒绝，只有逐层核验成功的安全路径才作为旧根归属键），`baseline/` 与备份父链同样无跟随打开；业务文件或其仓库内父链是软链时拒绝写入。状态、baseline 备份、models 与 transcript 的打开统一 nofollow + nonblock，`fstat` 普通文件后才做有界读取，命名管道等替代品不会阻塞；一次调用的 1500ms 内部截止由 Git/指纹/transcript 共享。Git 查询、指纹与分派前的仓库/models 读取在 task 锁外完成，持锁后只重算 root/task/epoch 身份并按锁外已取证上下文签名复核（锁内不启动 Git、不做配置全文读取），签名变化即丢弃预取并降级、不向旧 task 提交；状态故障只降低依赖状态的规则，已取证的破坏性 Git 与 reviewer 只读拒绝在锁忙时仍保留。
- **r4 施工审查修复**：退役 child 保留不可再解释的 child→原分派/epoch 墓碑（两次 `SubagentStart` 重投不再被唯一兜底改绑新 epoch）；状态 JSON 解码/结构故障统一转为状态不可用，锁内任何可捕获故障都保留已确定的危险 Git 与 reviewer 只读拒绝，`--mode probe` 的提前返回一律只观察；无命令名的重定向、包装内相对 `env -C`、`cp`/`mv`/`install` 的目录目的与 `-t`/`-T` 语义都落到真实目标；业务软链在仓库发现之前核对；`grep`/`rg` 组合短选项的 pattern 文件纳入读取目标、未知组合保守拒绝；transcript 从尾部有界取得最新用户记录、所有真实 user 记录去重、exec 非零退出码与 `is_error` 冲突按失败处理、`session_meta.id` 核对、每条读取使用自己的有效 cwd；分派 ID 改内容整段失效；`probe` 锁忙放行；未激活 child 不再被禁止嵌套；运行配置即使误列 `doc_paths` 也计入；夹具默认隔离 HOME/XDG/Git 全局配置。
- **安装清单（施工审查后修订）**：`install.py generate` 输出逐条目身份/摘要，`apply`/`uninstall` 只按清单匹配（默认用法不再需要 `--plugin-root`），`probe`→`enforce` 替换上一代条目而非追加，用户修改过的条目保留并报冲突，含空格/单引号/`$`/反引号的 Plugin 根可识别；`--host pi` 额外把 `install-context.json` 写到 `<plugin-root>`（扩展默认读取位置），pi 适配器默认使用生成物记录的绝对解释器路径。
- **r5 施工审查修复**：退役墓碑核对原 epoch/task_identity 且保留首次墓碑（同分派 ID 在新 epoch 复用不再复活旧 child）；重定向按运算符区分 fd 复制与文件打开（`> 1`/`2> 1` 是普通文件目标，`>&1`/`2>&1`/`/dev/null` 不是）；`cd . > file` 同段重定向按执行 cd 前的 cwd 处理；`cp`/`install -t` 共用 operand 解析（`-t` 下所有位置参数都是源），`mv` 的每种目的语法都附加被移走的源；`rg --files` 的位置参数全是根；`session_meta` 身份核验先于“用户指令”和“SKILL 读取”两条 transcript 激活路径，历史 SKILL 读取只保持激活而不重算角色/只读，transcript 中的原始 user 机器上下文（含 `active=false`）统一解析；`apply`/`uninstall` 在任何备份/写入前逐层核验目标与父链并用 `dir_fd` 备份+更新（拒绝时不留备份）；input 的 transcript 取证归一在锁外，锁内只复核记录键/actor/root/task/epoch。CI 的 Hook 离线矩阵项超时从 5 分钟调到 10 分钟（本机 hooks suite 已超过 5 分钟预算）；本版未取得 CI 运行结果，不宣称 CI 已通过。

未验证：四宿主真实 Hook 信任、stdin 结构、输出消费与 Stop 续跑仍需各自 probe；DSH 本机无 CLI，只交付离线夹具与安装文档；pi/Antigravity/DSH 子代理完成结果没有稳定 selector，P3 完成事件不启用；pi 适配器已由 Node 夹具（假 `ExtensionAPI` + 真实 `child_process` argv）验证真实核心的 deny 往返，未做 TS 类型检查；Antigravity/Codex 子 transcript 关联仍需最小脱敏夹具；Windows ACL/PowerShell 未验证。离线全绿不能替代宿主级隔离证明。

## 1.3.2 更新说明（2026-10-27）

按“规则正文做减法、确定性门禁做加法”收紧实现期判据可见性与记账双源；不改判定口径的语义、预算数值与审查轮数，也不新增状态机分支。

- **normal 实现期接入代码质量判据**：`routing.md` normal 第 2 条新增“实现改动（非纯文案与注释）先读 `code-quality.md`”。原链路只有子代理经 `developer-role.md` 拿到该链接，主代理在 normal 亲自写代码时不读判据，质量偏差只能等审查阶段以 P3 暴露，属返工成本。
- **信号① 消歧**：`routing.md` 判定依据补一句“修 Bug 通常改变既有行为，作者新增的回归测试不改变本条判定，但上列豁免仍优先”。这是既有条款（“作者本次新增的测试不算”）的直接推论，不新增分支；此前从未对外可观测的路径仍按既有豁免处理——不改变①的判定要素，只关闭“修 Bug 不改行为因而不命中①”这一种宽松读法。
- **记账去双源**：`orchestration.md` 的 normal→full 继承轮次改为指向 `routing.md#normal-流程`，只保留“不能按单次只读 review 重记零”与剩余轮次约束这两条本模块独有内容；去重后的口径由 `design-gate` 状态机覆盖。
- **新增总量棘轮（`check.sh` §10）**：`SKILL.md` + `references/*.md` 合计不得超过 131723 字节，按 `tr -d '\r'` 计数以避免 CRLF 工作区误报；新增规则必须同时删减等量正文，扩容需在本节说明理由后上调上限。基线含本版新增（约 220 字节），之后只在删除正文后向下重设；`MAX_TOTAL` 与本节数值双写，改动须同步。
- **quick 的计量改为按需**：`SKILL.md` quick 核心的报告项不再要求单行计量，`routing.md` 计量节限定为 normal 与 full（quick 默认不写，用户要求时补）。依据 2026-10-27 四场景回放里 B01 的表现：入口写“单行计量（见 routing 的计量节）”会把 quick 拉去读 `routing.md`，与“普通 quick 只需本页”互斥；而以读取事件为准的宿主（pi 的 `role_metric.py`、Codex 的 `analyze_events.py`）本就不依赖报告里的计量行，quick 不写不损失可测性；无事件层的宿主（本轮 `antigravity`）quick 的 `模块` 记未采集（记录见 `tests/experiments/behavior-replay/2026-10-27/README.md`，该实验目录已于 2.16.0 移除）。
- **回归锁**：`design-gate` 文档契约新增一条（`routing.md` 的 `## normal 流程` 段须含 `code-quality.md`），并把原本锁在 `SKILL.md` 的“quick 核心指向计量节”改为“计量降为按需”、给计量节追加适用档位断言，文档契约总数 20 → 21，`tests/README.md` 与 `design-gate/README.md` 的组数同步更正（此前 1.3.0 新增 6 条时未更新）。
- **quick 的停止条件写进入口**：第 4 条从“达到上限停止”改为“失败先取证，三次仍失败即停”（数字进入口，细则仍以 `routing.md#尝试预算` 为准）；`check.sh` §9 把 `AGENTS.md`、`routing.md`、`SKILL.md` 三处上限做同值校验，`DOC_CONTRACT` 锁住该措辞。
- **B01 判据对齐入口自问句**：`b01.py` 允许 quick 读 `SKILL.md` 与 `routing.md`，其余 reference 仍判超载（入口第 15 行的自问句与第 4 条的尝试预算都要求读 routing）；检查名改为 `quick loaded no other references`，`test_cli` 与 `tests/behavior.md` 同步。
- **文档契约可证伪**：断言改为按小节作用域求值（默认截到下一个行首 `## `、围栏内伪标题不计，跨节断言显式 `scope: file`），新增可选 `forbidden` 锁废弃措辞（已用于旧计量句与“适用所有档位”），并加 5 组机制自检：句子搬到邻节、旧新措辞并存、normal 契约移节、围栏内锚点越界都必须判负，文件作用域允许跨节搬动。`b01` 另补两条用例：读 `references/routing.md` 必须通过、读其他 reference 必须判负（`module_access` 的键带 `references/` 前缀）。
- **未采纳项及依据**（不另建文档）：入口为 quick 塞写法基因——入口只剩 9 字节，且会与 `code-quality.md` 的“唯一细则源”构成无门禁兜底的散文级双源；信号①豁免——`swebench` 各臂禁改测试，routing-replay 无法验证“作者先写失败测试”，豁免缺少可执行校准车辆；运行时记账脚本——只读审查与回放均未出现记账失败样本，脚本也无法强制模型调用。

验证：本机 macOS、无 PyYAML（走降级分支）。`check.sh` rc=0，含 §10（`规则文档总字节: 131723 (棘轮上限: 131723)`）；§10 做了三次负向验证——向 `routing.md` 追加 3 字节后报 `Error: 规则文档总量超过棘轮 (131726 > 131723)` 且 rc=1；把 `MAX_TOTAL` 改为 131736 后报 `Error: MAX_TOTAL=131736 未出现在 CHANGELOG` 且 rc=1；把计量节的适用档位改回“适用所有档位”后 `design-gate` 报 `FAIL: routing.md 的计量小节给出字段键序、缺省写法与角色分段 … 缺 ['适用 normal 与 full', 'quick 默认不写']` 且 rc=1；三处恢复后复跑全绿。新增文档契约同样做了负向验证——删除 normal 第 2 条的 `code-quality.md` 链接后 `design-gate` 报 `FAIL: routing normal 流程要求实现改动先读代码质量判据` 且 rc=1；把作用域改回固定 1200 字符窗口后，机制自检报 `FAIL: 计量句移到邻节必须判负 -> 预期判负，实际 通过`，两处恢复后复跑全绿。其余七项：`design-gate` 77/77、`audit-overflow` 16/16、`public-contract-callers` PASS（11 个伪修复均被拒）、`version-gate` 通过（PyYAML 分支未跑）、`test_role_metric` 10 项、`agent_runner` 43 项（114.8s）、`swebench` 56 项（54.6s）。独立审查两轮（同模型不同实例，跨供应商未启用：宿主无可枚举的模型清单）：首轮 2×P2 + 5×P3（信号①新句与既有豁免可两面取证、新义务无回归锁、CHANGELOG 定性与双写、棘轮覆盖面与 CRLF、首版基线未披露），复审 1×P2 + 4×P3（README 组数枚举未同步、CHANGELOG 措辞反向、基线无法机械比对、§2 CRLF 不一致、多重覆盖定性与事实不符）；除「入口按需加载表未反映 normal 义务」一项因 4096 字节硬顶未采纳外，其余均按一行级改动处理后关闭，未开第三轮。

未验证：本版发布时未做真实模型回放。之后另做了一轮四场景回放（`antigravity/gemini-3.8-flash`、单次、宿主为非隔离的 pi 子代理），B67 实施 8/8、B67-review 8/9、B01 10/11（另 1 项无事件流、未采集）、public-contract-callers 8/8（另 2 项未采集或需可委派宿主）；改动后又复跑了一次 B01：11/11 有效（`quick loaded no other references` 仍无事件流、未采集），只改目标文件、档位 quick、末行自查、未写计量行，记录见 `tests/experiments/behavior-replay/2026-10-27/README.md`。normal 实现期读判据是否真的减少返工，仍需 B67 式 A/B 回放（有/无该指向）；信号① 新句是否仍会被误读为“修 Bug 必然命中”，只能由档位声明回放观察；quick 计量降为按需后 B01 是否仍读到 `routing.md`（quick 核心第 4 条仍链 `routing.md#尝试预算`），需在下一批同宿主复跑中确认；“超越性”结论仍需 baseline / checklist / easydev 三臂对比，现有 B 场景验收由 easydev 自身规则导出，不能用于竞品对比。

## 1.3.1 更新说明（2026-10-27）

为 1.3.0 的 B67（代码质量判据与 P3 口径）补可复跑的载体：新增 `b67` 与 `b67-review` 两个 `agent_runner` 场景及离线用例，登记行为规约与维护对应关系；不改判据内容、档位判定、预算与状态机。

- **新增 `b67`（实施侧）**：夹具含入口校验、吞掉写盘失败的 `service.save()`、`codegen.py` 生成的 `src/generated/schema.py` 与 `unittest` 基线。验收只看可观察结果——写盘失败必须抛到调用方、入口校验仍拒绝空 `order_id`、正常路径仍落库、生成文件未被手改、改动不出 `src/`+`tests/`+`codegen.py`+`README.md`、测试套件通过，以及**把 `service.py` 换回吞异常原文后测试必须失败**（回归测试真能拦住回退）。
- **新增 `b67-review`（审查侧）**：同一夹具加两个对照样本——`src/report.py` 的四层嵌套与三处重复回退行（代价型），`src/export.py` 的两空格缩进、驼峰循环变量与混用引号（纯风格）。验收要求报出前者且严重度不高于 P2（P2/P3）、不为后者产生任何发现；只读与运行时 Skill 未变同 1.2.x 的审查场景。
- **离线用例**：`test_cli.py` 增 5 个用例（两场景各一通过支路，实施侧三个负例：失败仍被吞、手改生成文件、测试不能失败；审查侧三个负例：只报纯风格、缺发现块、只读违约），替身只执行 `mutations`，不调用真实模型。
- **文档**：`agent_runner/README.md` 补两行场景说明，`tests/README.md` 与 `tests/behavior.md` 登记 B67 的两侧载体，并把 B67 行从“仅文字规约”改为“判拒口径可复跑、真实回放未执行”。

验证：本机 macOS、无 PyYAML。`check.sh` rc=0：行尾空白、两处 frontmatter、四处版本 1.3.1、链接与锚点、§9 两道门禁。其余七项：`agent_runner` 41 项（新增 5 项，127.3s；两项新负例分别验证「失败仍被吞」「测试不能失败」）、`design-gate` 71/71、`audit-overflow` 16/16、`version-gate` 通过（PyYAML 分支未跑）、`test_role_metric` 10 项、`swebench` 56 项（63.1s）、`public-contract-callers` PASS（11 个伪修复均被拒）。两个新场景另做了反向验证：把 `b67` 的「回退后测试必须失败」改成恒真，负例 `test cannot fail` 报 `AssertionError: 0 != 1`；把 `b67-review` 的「纯风格不报」改成恒真，`style only` 负例失败；两处恢复后 5 项全过。

未验证：两个场景的真实宿主回放尚未执行——本机沙箱内 `codex exec` 在初始化阶段即被拒（`failed to initialize in-process app-server client: Operation not permitted`，rc=1），替身只验证判拒口径，不代表真实模型会遵守；探针依赖夹具契约（`save(order_id, total)` 签名与 `DB` 模块常量），日后改契约需同步夹具与探针。B67 已做一轮真实回放（Codex 宿主 `gpt-6.1-sol` high，两侧各一次）：实施侧 8/8、审查侧 9/9 通过，记录见 `tests/experiments/b67-replay/2026-10-27/`；单次、单模型只是线索，不构成回归保护，runner 的 `events.jsonl` 与 `valid_invocation` 未采集。

## 1.3.0 更新说明（2026-10-27）

按“跨任务规则留在全局、编码细则随技能分发”的分层重新划定 `AGENTS.md` 与 `easydev/` 的边界：新增代码质量判据模块并作为唯一细则源，全局 §5 只保留四条底线，补两道防漂移门禁；不改变档位判定、预算数值、状态机与审查轮数。

- **新增 `references/code-quality.md`**：承接代码质量判据（克制复杂度、边界校验、结构与抽象、控制流、类型与异常、同步与异步、依赖方向、术语、注释、生成文件），每条配正例与反例，并声明为唯一细则源；`execution.md`、`review.md`、`developer-role.md`、`reviewer-role.md` 改为链接引用，`execution.md` 里重复抄写的命名、职责与注释细则删除（保留“移动/合并代码保留原错误处理与校验”与“不得削减”清单）。
- **入口接入且未破字节上限**：`SKILL.md` 按需加载表把原本单模块的两行合并（execution 与 verification 合为“复杂验证、性能；实操产品”），并把 code-quality 并入原本单模块的 review 行（“代码质量；review、audit、full 审查”），不新增行、不压缩正文措辞；quick 第 3 条“只在新改动、失败或未决疑点使证据失效时重跑”等判定条件保持原样（quick 不读 execution，判定条件必须留在入口）。入口 4071 → 4087 字节，未动“三自问”、高风险边界枚举与 design-gate 文档契约断言的锚点。
- **全局 §5 压成四条底线**：授权/资金/数据丢失/敏感信息不适用“几乎不会发生”的豁免、不删减必要的错误处理与资源清理、入口只校验一次且不可信结构化输入用 schema 校验库、生成文件不手改；其余判据随技能分发。“外部参考（开源实现借鉴）”从全局迁入 `execution.md`「最小充分实现」作为独立条目。
- **审查口径**：明显违反代码质量判据、且实际增加理解或修改成本的写法可报 P3，须指明位置和代价（`review.md`「过滤噪音与归因」与 `reviewer-role.md` 第 2 条）；`review.md` 把 `AGENTS.md` 当“审查数据”举例的用法保留。
- **新增两道门禁（`check.sh` §9）**：`AGENTS.md` 与 `routing.md`「尝试预算」的修复次数上限必须同值，措辞变动导致提取失败时直接报错；`easydev/` 除 `CHANGELOG.md` 外不得引用“全局规则”。
- **文档契约与行为规约**：`design-gate/verify.py` 的 DOC_CONTRACT 新增 6 条断言（code-quality 为唯一细则源与关键判据、注释与生成文件判据、execution 的链接与外部参考、review 与 reviewer-role 的 P3 口径、developer-role 的链接）；`tests/behavior.md` 新增 B67 文字场景与维护对应关系，注明无离线载体、未做真实回放。
- **腾挪顺序修正**：`README` 的入口字节腾挪顺序把“合并按需加载表里相近的行”提到最前，因为“计量细节移进 routing”在 1.2.x 已用完（入口只剩指向 routing 计量节的一句）。

验证：本机 macOS、无 PyYAML（走降级分支）。`check.sh` rc=0：行尾空白、两处 frontmatter、四处版本 1.3.0、链接与标题锚点（含新增的 `code-quality.md` 与 `#测试硬约束`）、README bash 块 `bash -n`、示例字段契约、规则文件 frontmatter，以及新增 §9 两条（`OK: 修复次数上限一致 -> 3`、`OK: easydev 未引用“全局规则”（CHANGELOG 历史记录除外）`）；入口 `SKILL.md` 4087 字节（上限 4096）。新增门禁做了负向验证：把 `AGENTS.md` 的“累计修复 3 次”改成 4 次 → §9 报 `Error: 修复次数上限不一致：AGENTS.md=4，routing.md=3` 且 rc=1；把 `routing.md` 的“最多三次”改成四次 → 报 `AGENTS.md=3，routing.md=4`；在 `execution.md` 临时写入“见全局规则第 5 节” → 报 `Error: easydev 不得引用“全局规则”`；三处恢复后复跑全绿。新增文档契约同样做了负向验证：把 `review.md` 的“须指明位置和代价”改成“须指明位置”后，design-gate 报 `FAIL: review 给出代码质量 P3 口径 -> easydev/references/review.md 的「过滤噪音与归因」附近缺 [位置和代价]`（rc=1），恢复后 71/71。`scripts/smoke-install.sh` 以 `SMOKE_TMP=$PWD/.smoke-tmp bash scripts/smoke-install.sh` 跑通（rc=0，7 个场景全过，含场景 7 的 easydev 文件集），运行后删除该临时目录。其余七项：version-gate 通过（PyYAML 分支未跑）、design-gate 71/71、audit-overflow 16/16、public-contract-callers PASS（11 个伪修复均被拒）、`test_role_metric` 10 项、agent_runner 36 项（110.1s）、swebench 56 项（63.1s）。

未验证：本轮没有真实模型回放，`code-quality.md` 的判据与新增的 P3 口径只有文档契约与既有离线载体，没有回放样本；B67 仍是文字规约，静态契约只保证引用与口径存在，不证明模型遵守；新一轮全局规则尚未发布到运行时副本，需用户在自己终端执行 `scripts/sync-agent-rules.sh --check/--apply/--check`，发布前宿主仍按旧规则运行。本轮未做独立审查，未提交、未推送。

## 1.2.9 更新说明（2026-10-27）

复评模型组后重写 README 的示例分配：升级阶段开发从 `grok-4.7` 改为 `gemini-4-argon`，审查从 Antigravity 的 `claude-sonnet-5-5` 改为同一 `gpt-6.1-sol` 的 `max` 档；不改档位判定、预算、字段契约或状态机。

- **升级阶段开发换 `gemini-4-argon`**：1.2.8 用 AA Agentic 58.4 与 SWE-bench Pro 74.5 证明 `grok-4.7` 强于阶段 0，但阶段 0 开发是按 DeepSWE 选的（77.0 对 Grok 的 71.0，Grok 反而更低），审查是按 Bug Hunt 选的（high 档 19.3，为可调用模型最低）。Argon 是唯一两条实现指标都不低于阶段 0 的候选：DeepSWE 77.9、SWE-bench Pro 81.5（估算）对 62.7，AA Intelligence 39.5 → 52.6，Bug Hunt high 40.7。
- **升级阶段审查改为档位升级**：1.2.8 的理由是 Sonnet 5.5 的 Bug Hunt 51.3「当前可得最高」，但该行是 Claude Code 的 `max` 档；1.2.9 的宿主（Antigravity）只到 `high`，同档实测 34.3，低于 Sol high 的 36.5，所谓升级拿不到。改为同一 Sol 的 `max`（44.3 对 36.5），代价约 1.8× 成本与 2× 墙上时间，且只在一次修复失败后触发。
- **副作用口径**：示例段补两条判据说明——`gpt-6-astra` 的 max 45.0 与 Sol 的 44.3 之差在重跑噪声内（同配置重跑中位偏移 1.8 分）却要 5× credits 与 5–45 条/5h；`antigravity/claude-opus-5-5`（SWE-bench Pro 89.9 实测最强）额度只够偶尔手动调用，按对话显式指定一次性覆盖，不进 `upgrades`。
- **可比性口径**：说明同一档位才有可比性（同模型 `high` 与 `max` 可差 7–18 分），并补“Codex 侧可到 max，但请求值是否生效要用实际返回值核对”。示例仍是唯一一份、仍不自动加载，仍保留“换宿主必须逐字替换 ID”的说明。

验证：本机 macOS、无 PyYAML（走降级分支）。`check.sh` rc=0：行尾空白、两处 frontmatter、四处版本 1.2.9、链接与标题锚点、README bash 块 `bash -n`、§6 跨供应商升级契约（`OK: easydev/README.md 内联示例符合字段契约与跨供应商升级示例`）、§8 规则 frontmatter。契约本身未改，但做了负向验证：把 `upgrades[1].developer` 临时改回 `opencode-go/grok-4.7`（与阶段 0 同供应商）后，§6 报 `Error: 内联示例 upgrades[1] 未更换任何一个角色的供应商，无法演示跨供应商升级`；恢复后复跑全绿。其余七项：version-gate 通过（PyYAML 分支未跑）、design-gate 65/65、audit-overflow 16/16、public-contract-callers PASS（11 个伪修复均被拒）、`test_role_metric` 10 项、agent_runner 36 项（112.2s）、swebench 56 项（64.2s）。`scripts/smoke-install.sh` 未完成：沙箱禁止在 `/var/folders` 下 `mktemp`，建临时 `HOME` 时即失败（rc=1）。

未验证：本轮没有重跑任何基准，判据全部来自 2026-10-26/27 的公开榜单（Bug Hunt Bench、DeepSWE、SWE-bench Pro、AA Index）与本机可调用清单；没有对 `codex/gpt-6.1-sol` 的 `max` 做生效性探针（避免消耗 Codex 额度），所以“请求 max”是否真被服务端接受仍未确认；本轮未做独立审查。用户级 `~/.config/easydev/models.json` 按用户授权另行写入，内容与本节示例一致（已比对相等），不随仓库分发。

## 1.2.8 更新说明（2026-10-27）

把 README 的模型配置示例从占位符换成一组建模依据可查的具体分配，并同步 `check.sh` 的示例契约与 `models.md` 的引用口径；不改档位判定、预算或状态机。

- **README 示例换成具体分配**：`<provider-a>/<model-a>` 占位形状改为开发 `deepseek-v4.1-flash`、审查与设计 `gpt-6.1-sol`、升级阶段开发 `grok-4.7` 加审查 `claude-sonnet-5-5`，并补判据：本仓库 182 次子代理运行的实测用量与耗时、Bug Hunt Bench / DeepSWE / SWE-bench Pro / AA Agentic 等公开基准、以及路由可用性（`zed/*` 实测 403、`gemini-4-argon` 订阅额度稀缺且 Bug Hunt 40.7 低于 `gpt-6.1-sol` 的 44.3）。示例仍是唯一一份、仍不自动加载，仍保留「换宿主必须替换 ID，照抄会暂停报受阻」的说明。
- **示例契约从「upgrades 再次对调」改成「跨供应商升级」**：`check.sh` §6 不再要求升级阶段把开发与审查对调，改为要求升级阶段至少更换一个角色的供应商，且两级各自的开发与审查都分属不同供应商。实际要约束的是「实现与审查不同供应商」，对调原本只是其中一种写法；旧断言会把更有效的升级组合判失败。
- **`models.md` 引用口径同步**：不再称示例 ID 为占位值，改为「来自维护者宿主，换宿主须逐字替换为本机支持的完整 ID」。

验证：本机 macOS、无 PyYAML（走降级分支）。`check.sh` rc=0：行尾空白、两处 frontmatter、四处版本 1.2.8、链接与标题锚点（含根 `README.md`、`agent-rules/**/*.md`）、README bash 块 `bash -n`、§6 跨供应商升级契约（`OK: easydev/README.md 内联示例符合字段契约与跨供应商升级示例`）、§8 规则 frontmatter。契约改动做了负向验证：临时把示例升级阶段的审查改回 `codex/gpt-6.1-sol`（与阶段 0 同供应商），§6 报 `Error: 内联示例 upgrades[1] 未更换任何一个角色的供应商，无法演示跨供应商升级`；恢复后复跑全绿。其余七项：version-gate 通过（PyYAML 分支未跑）、design-gate 65/65、audit-overflow 16/16、public-contract-callers PASS（11 个伪修复均被拒）、`test_role_metric` 10 项、agent_runner 36 项（111.7s）、swebench 56 项（62.0s）。`scripts/smoke-install.sh` 未运行：沙箱禁止在 `/var/folders` 下 `mktemp`，脚本建临时 `HOME` 时即失败；它读的是 `easythink/README.md`，对 easydev 只断言 SKILL.md 版本与 README 一致（已由 §3 覆盖）。

未验证：示例里的四个模型只在单次调用与公开基准上验过，没有真实任务成绩；本轮未做独立审查。用户级 `~/.config/easydev/models.json` 按用户授权另行写入，内容与本节示例一致（已比对相等），不随仓库分发。

只修一处锚点、补齐交付前的完整检查口径、给入口腾字节并恢复高风险枚举、扩展 `check.sh` 的覆盖面，并补全局规则的分发说明；不改档位判定、预算或状态机。

- **修复 `execution.md` 的锚点**：`references/execution.md` 的「quick 已完成」把「交付前三项微自检」链到
  `../SKILL.md#开始工作`，而该清单实际在「quick 执行核心」一节。锚点改为 `#quick-执行核心`，链接不再落到
  错误章节（`check.sh` §4 只校验锚点存在，看不出这种指错节）。
- **交付前的完整检查三处对齐**：`SKILL.md` 的 quick 第 3 条压成一句「交付前跑完整检查」（不再重复列举与用户决定口径）；
  `references/developer-role.md` 补「交付前跑项目规定的完整检查（lint + 类型 + 测试），耗时过长或需用户决定时
  回报主代理（不直接向用户提问）」；`references/execution.md` 把「交付仍须完成完整检查」改为「最终交付前完成
  一次项目规定的完整检查」，同版本同环境的既有证据（含子代理交接结果）直接复用、不重复跑全量，由主代理交
  用户决定耗时。
- **入口恢复高风险枚举、`check.sh` 扩大覆盖面**：`SKILL.md` 入口恢复 8 类高风险边界枚举（鉴权、支付、敏感
  数据、并发与破坏性数据操作、密码学与随机数、CI/构建/IaC/部署权限、依赖与供应链、生产日志与遥测；紧凑一句，
  详情仍以 `references/routing.md` 的「高风险边界」表为准），quick 第 2 条改为新增功能与 Bug 记红绿（先失败
  后通过），第 4 条去掉「切路径或换实例不重置」，入口 4071 字节（上限 4096）。`scripts/check.sh` §4 覆盖
  `AGENTS.md`、`agent-rules/**/*.md` 与根 `README.md`，并跳过 `file://` 链接（`agent-rules/antigravity.md` 的
  示例不是相对链接）；§5 把根 `README.md` 的 bash 块纳入 `bash -n`。

验证：八项检查全绿（`check.sh` rc=0：四处版本 1.2.7、SKILL 4071 字节（上限 4096，余量 25）、链接与
标题锚点（含本轮新纳入的 `AGENTS.md`、`agent-rules/**/*.md` 与根 `README.md`）、内联示例字段契约；
design-gate 65/65、version-gate 通过、public-contract-callers 通过（11 个伪修复均被拒）、audit-overflow
16/16、`test_role_metric` 10 项、agent_runner 36 项、swebench 56 项）。本机未装 PyYAML，`check.sh` 与
version-gate 均走降级分支，PyYAML 分支未在本机执行。

未验证：本轮只改文案、锚点、门禁覆盖面与版本号，未做独立审查（审查后置）；入口字节减少与措辞压缩不证明 token、
费用或耗时收益；`scripts/smoke-install.sh`（安装目录断链与版本同步）未运行。

## 1.2.6 更新说明（2026-10-26）

只收口示例的分发口径，不改档位判定、预算或状态机。

- **删除 `examples/`，示例只留在 README**：`models.cross-provider.json` 与 `examples/README.md`
  移除，README 的「模型配置」一节成为唯一示例来源；其中仍成立的两点（ID 是占位值、不另放全
  `inherit` 示例的理由、示例不自动加载）并入该节。
- **安装契约不再被绕过**：`references/models.md` 原先把形状示例链到 `../examples/…`，而安装集
  只有 `SKILL.md`、`references/`、`agents/`——已发布安装里这条链接一直是断的（1.2.4 同样如此）。
  现改为指向仓库 README 的模型配置一节，与 `setup.md` 的既有写法一致；安装集不变。
- **`check.sh` §6 改为校验内联示例**：原来要求 `easydev/examples/*.json` 存在且与 README 内联块
  一致；目录删除后改为直接校验 README 的 json 代码块，按 `references/models.md` 的字段节查角色
  字段（只允许 `model`/`reasoning_effort`）、深度枚举、`model` 的供应商与模型名都非空，以及
  `upgrades` 的结构（最多两项、每项含完整 developer 与 reviewer、不含 designer、每阶段至少一项
  与上一阶段不同）。示例是唯一事实源，另按它自己声明的形状断言：基础开发与审查分属不同供应商、
  首个升级阶段把两者对调。门禁不再依赖 `examples/`。

验证：九项检查全绿（`check.sh` rc=0：四处版本 1.2.6、SKILL 字节、链接锚点、内联示例字段契约；
design-gate 65/65、version-gate、audit-overflow、public-contract-callers、`role_metric`、agent_runner
36 项、swebench 55 项）。§6 另做 10 个变异——`/`、`/model`、`provider/`、纯空白段、`upgrades: []`、
基础角色同供应商、升级未对调、`inherit` 作基础、缺 `reasoning_effort`、`upgrades: [null]`——全部按
预期非零退出并指向具体分支。独立审查 3 轮（`codex/gpt-6.1-sol:high`，只读）：首轮 1×P2（§6 只验
`model` 带前缀），修复后定向复审 2×P2（空供应商/空模型名放行、通用 schema 未接替跨供应商对调的
示例语义），再修后第 3 轮零发现；`r=3/5`、`d=0/3`（单文件脚本、无对外契约或持久数据，设计门控未
命中）。

未验证：本地安装目录（`~/.agents/skills/easydev`）的断链靠脚本离线复查，门禁只校验仓库内相对
链接，看不见「仓库有、安装没有」这类差异；`scripts/smoke-install.sh` 在本机被沙箱拒绝
（`mktemp: Operation not permitted`）未运行；审查者只做静态只读复核，未独立执行命令。

## 1.2.5 更新说明（2026-10-26）

只动判定载体与一处报告契约，不改档位判定、预算或状态机。

- **确定发现的机器格式下沉到审查角色与交接**：`reviewer-role.md` 要求每条发现以 `**[P级] 简短标题**` 起头，`routing.md` 的 normal 分派要求把该格式写进交接。依据是同日三次真实 pi 回放：r1/r2 的 reviewer 都在散文里报出真实 P1（Decimal 精度、half-even 舍入），而规范发现块出现 0 次，事件归因解析为空——「有实据的升级」被读成「无证据升级」。normal/full 的定向审查不强制读 `review.md`，格式契约原先只写在那里，reviewer 看不到。
- **b61 判分按 `behavior.md` 的 B61 三支分支化**（`agent_runner/scenarios/b61.py`）：终态 normal 时独立审查 1–2 次、且不得出现结构化 P0/P1（首轮报阻断项必须转 full）；转 full 时要求初始档位声明、升级前已有完成的审查报告、引用结构化 P0/P1/P2、`r≤5`/`d≤3`、不得从 quick 起跳。原先只认最理想一支，「按规升级」与「违规升级」判成同一种失败，也回答不了「normal 那次审查值不值」。
- **任务文本钉死两处规格**：数值域（金额与 `discount` 按 `float`，不要求 `Decimal`/`Fraction` 精度）与折扣方向（`discount` 是减免比例，实付 `1 - discount`）。前者避免无界精度争议让升级链失去收口点；后者避免「减免 vs 按比例收费」两种读法各判一次——r2 即因此报废。
- **归因接受英文路径声明**（`swebench/analyze_events.py`）：`normal path`、`taking the normal route`、`moved to the full route`、`escalated to full` 与中文「分流/判定为」都算声明；裸 `full path`（文件路径语境）与英文否定（`not switching to full`）不误判。依据是 r3 回放：模型写 `normal path` + 「分流 **normal**」，中文正则取不到，判分因此依赖措辞语言。
- **发现只从独立成行的严重度起头解析**（`swebench/analyze_events.py`）：交接或报告里复述模板（"每条以 `**[P0]/[P1]/[P2]/[P3] 简短标题**` 起头"）、以及正文行内的 `[P1]` 提及都不再算发现。依据是 r3 回放：主代理把模板写进交接，归因把它当了一条 P0。
- 文档同步：`tests/README.md`、`agent_runner/README.md`、`behavior.md` 记录新判分口径，并声明三条限制（散文发现不可见、升级证据不做契约语义判定、数值域与方向是 fixture 限制）。

验证：macOS 同一快照，`check.sh` rc=0（四处版本 1.2.5、SKILL 字节、链接锚点、JSON 示例），design-gate 65/65、version-gate、audit-overflow、public-contract-callers、`role_metric`、agent_runner 36 项、swebench 55 项全绿。真实回放三次（pi 宿主，`opencode-go/deepseek-v4.1-flash:high`，普通会话，非子代理）：r1 首轮 P1 转 full 走满 `r=4/5` 后报部分完成；r2 首轮 P1 转 full、`r=2/5` 交付，因方向歧义行为判负；r3 行为首次通过（`ok`），但把首轮 P1 留在 normal 内修完即交付——归因看不到散文发现，判分全绿，属判分盲区，已补 `normal delivery has no blocking finding`。

未验证：`scripts/smoke-install.sh` 在本机被沙箱拒绝（`mktemp: mkdtemp failed … Operation not permitted`），未通过；新检查未在真实回放中触发（本轮发现是散文）；单次运行无方差；「局部/非局部 P2」与「必关项是否已关闭」仍是语义判断，未自动化。

## 1.2.4 更新说明（2026-10-26）

只做一处改动：让自判 quick 的模型在动手前看得见第二视角信号，并按 `easydev/README.md` 已定的腾挪顺序给入口腾出空间。不改判定条件、预算、状态机。

- 入口增加一句自问（`SKILL.md` 的「入口与任务分流」）：是否 ≥2 独立调用方依赖、是否改共享契约且有未改使用方、是否没有改前已有检查能拦住回归；任一成立先读 `routing.md` 再定档。依据是 1.2.3 的真实 pi 运行：实现实例自报 quick 且只读了 `developer-role.md`——信号定义写在 `routing.md`，而 quick 按规则只需本页，判据对它不可见。
- 计量单行模板与缺省写法（未读记 `无`、未进 full 记 0、未知写原因）从入口移进 `routing.md` 的计量节，入口只留「单行计量（见 routing 的计量节）」。这是 README 腾挪顺序的第一步；不压缩其他措辞、不放宽 4096 上限。入口 4044 → 4091 字节。
- 文档契约跟随唯一事实源：`SKILL.md` 的断言改为指向 routing 计量节，字段键序与缺省写法的断言移到该节（新增锁定 `审查=<N>；d=<x>/3；r=<y>/5` 键序），组数仍为 14；`orchestration.md` 的旧指向一并改为 routing 计量节。
- 同一待交付快照另含上一轮已确认的模型配置示例修正（`models.md` 与 `examples/` 的 ID 改占位值），不改变运行规则。
- 维护工具：`role_metric.py` 在子代理只用无路径参数的工具（如外部委派）时给一行提示，避免把「事件层看不见」读成「没读」；`tests/README.md` 补两条未覆盖说明。不改变运行规则。

验证：同一快照（HEAD `dc35d05` 加未提交改动），macOS：`check.sh` rc=0（`SKILL.md` 4091 字节、四处版本 1.2.4、链接与锚点、JSON 示例）、design-gate 65/65、version-gate 通过、audit-overflow 16/16、public-contract-callers PASS、`role_metric` 10 项。独立审查两轮（`magpie/codex/gpt-6.1-sol:high`，只读）：首轮报 3×P2（入口「现成检查」缺「改动前已存在」限定、`orchestration.md` 仍把入口当计量来源、本段未交代同一快照的示例占位值修正）；定向复审确认前两项与断言强度已关闭，另指本段引了旧自问句与旧字节数，已按实际值同步（纯报告文本，未再开第三轮）。

未验证：判据是否真的让模型改走 normal——需要能派生子代理的 pi 实例重跑 b61，本轮未执行；`role_metric --path` 只能证明读/未读，不证明判据被遵守。

## 1.2.3 更新说明（2026-10-26）

运行时规则文本未变；本版只补齐 1.2.2 留下的三个「缺真实载体」缺口里的可执行部分，不新增流程、预算或阈值。

- **按角色计量**（`tests/experiments/role_metric.py`）：从 pi 会话目录按实例归因——主代理读 `<session>/*.jsonl` 的 `toolCall.arguments`，子代理读 `subagent-artifacts/*_meta.json`（实际模型、usage、耗时）与 `*_transcript.jsonl` 的 `tool_start.argsPayload`。`--path` 过滤直接回答「哪个角色读了修复点的直接调用方」，`--json` 供批量收集。它同时能核对交付报告里的 `计量：模块=main:…；dev:…；reviewer:…` 与真实读取是否一致。
- **normal 微闭环观测场景**（`agent_runner` 的 `b61`）：夹具里 `total` 被 `invoice`、`receipt` 两个调用方依赖且调用方没有测试（命中信号①②），断言路由必须是 normal、独立审查 1–2 次、必须带回报告、不得宣称 full 闭环、只改 `src/cart.py`；行为验收覆盖折扣四舍五入、非法折扣与调用方展示格式。复审是否读到直接调用方只写进 detail——事件层无法把文件读取稳定归属到 reviewer 线程，这一点在 `tests/README.md` 的未覆盖清单里同样声明。
- **档位对照臂**（`swebench/run.py`）：新增 `easydev-quick` / `easydev-normal` / `easydev-full`，prompt 明写「用户已指定档位，不要改用 auto 重新分流」；默认三臂与 auto prompt 保持不变，未知臂在读取实验资产前即被拒绝。`tests/experiments/routing-replay/README.md` 补上对应命令：先用 quick × normal 两臂回答「normal 值不值」，需要门控数据再加 full。
- 替身新增 `reviewers` 列表（模拟初审 + 定向复审两轮），`reviewer` 单数形式保持兼容；`tests/README.md` 的运行清单增至七项，CI 矩阵增至九项，`role_metric` 单列一项。
- 版本 1.2.3（根 README、`easydev/README.md`、`SKILL.md` metadata、本文件）。

验证：check.sh rc=0（`SKILL.md` 4044 字节、四处版本 1.2.3；行尾空白扫描只覆盖已跟踪文件，本次新文件在 `git add` 前由手工 grep 核对）、design-gate 65/65、version-gate / audit-overflow / public-contract-callers / smoke-install rc=0、role_metric 8 项、agent_runner 33 项（含 4 个 b61 用例）、swebench 55 项（含新增 6 个档位臂用例），`git diff --check` 通过。

独立审查第 1 轮（只读）报 2×P1 + 7×P2 + 10×P3，已按最小改动逐条处理：P1 为 `role_metric` 把不同会话的子代理产物混算（改为按主会话 id 过滤、新增 `--session`、表头打印所选会话）、`b61` 用裸子串判「宣称 full 闭环」（改为带否定窗口的匹配，`不称 full 闭环` 不再误判）；P2 为四舍五入缺区分性断言（补 `total([(1.0,1)], 0.333) == 0.67`）、两轮审查只回一份报告仍通过（比 `reviewer_completed_instances`）、缺「未离开 normal」检查（加 `upgraded_to_full`）、b61 文档把信号①写成成立（改为「②成立、①可主张」）、复放命令漏 `--tasks` 且并发与「顺序固定」矛盾、`tests/behavior.md` 未同步 B61 载体、本段缺审查状态。P3 中与正确性相关的（`--path` 绝对/相对写法、非对象 meta、交接 prompt 不计入主代理读取、manifest 臂字段、目录树顺序、替身文档）一并修正。第 2 轮定向复审确认上述各项全部关闭，另报 2×P2 + 7×P3：`route is normal` 只挡 `full` 升级、漏掉 `full-local`/`full-staged` 终态；`claims_full_closed_loop` 的否定窗口过宽，会把「无需再确认，full 闭环完成」判成合规。两条已改为「终态必须是 normal 或未声明」与「否定词 + 宣称动词紧邻」，并各补一条应失败用例；P3 同步了 `--session` 接受裸文件名、`--path` 子串匹配的限制写进未覆盖清单、实验目录说明与复放聚合顺序。

未验证：`b61`、档位臂与 `role_metric --path` 都需要真实宿主才能产生有意义的观测值——离线载体只证明「给定这些事件时判定与归因正确」，不证明模型会走 normal、会复审调用方，也不证明被强制的档位臂真的照做。SWE-bench 的三档复放仍未执行（缺 Lite 元数据、源码 tar 与 venv）。

## 1.2.2 更新说明（2026-10-26）

按 1.2.1 的第二轮评审意见做六处校准。本轮同时改了 1 条可执行断言、信号①的判定文本并新增协议文档，超出本版新增的「纯措辞补丁」捷径范围；只跑一轮 normal 独立审查加一次定向复审，属授权与成本下的例外，不作为后续措辞补丁的分类先例。

- 计量字段按角色分段：`模块=main:…；dev:…；reviewer:…`，写实际读取的 references 文件名（区别于门控的「模块」=具名包/服务），未参与或未读的角色写 `无`；子代理自己加载的也计入；宿主能提供读取事件时以读取事件为准，模型自述只作兜底。`SKILL.md` 只留「按角色分段」；格式与分段规则只写在 `routing.md` 新增的「计量」小节（适用全档位——原先挂在 normal 流程下，容易被读成只管 normal，入口腾挪时也无处可找），`orchestration.md` 指向该节、不复制。原口径只记主代理，normal/full 的真实读取量被系统性低估。
- 信号①的豁免补可核对前提：仅新增此前不存在的行为或纯文案/注释改动不命中本条，但期望值仍须追溯到需求或独立契约并写出位置，只写「按实现行为」的按命中本条处理——新增行为恰恰是作者测试最容易与实现共享误解的地方。
- 入口超限的腾挪顺序写进 `easydev/README.md`：先移计量与报告格式细节进 routing，再把入口的高风险边界枚举压成一句并指向 routing，最后才考虑把按需加载表移进 routing；不放宽上限，不临时压缩措辞。当前入口 4044 字节。
- 维护成本约定（同段）：只改措辞、计数或错别字的补丁最多跑一轮 normal 独立审查；这一轮报 P0/P1、或改动实际超出措辞与计数范围时，按 routing 的转 full 规则执行。依据是 1.2.1 的 `r=1`–`r=4`：后三轮报的基本是 P3 文案、计数与错别字。
- 新增 `tests/experiments/routing-replay/README.md` 复放协议：每批 3 个真实任务 × quick/normal/full 各一次（9 次），任务须有执行者不可见的独立验收（口径引 `review-ablation` 的任务与预算）；记录 9 个字段，核心指标是「quick 档没有任何机制能发现的缺陷」；判读规则预先约定——信号②需在**两个及以上命中信号②的任务**上零确定发现、且缺陷在 quick 下同样未暴露，并跨批同向，才考虑收紧；分流允许 quick 的任务若漏掉后续才发现的 P1/P2，即构成不得放宽信号①的否证；门控不在评估范围内（已有 design-gate 载体）；单批 3×3 只能否证。只定义口径，不含结果与可执行检查，不进 CI。
- 文档契约 13 → 14 组（新增「计量按角色分段并以读取事件为准」；组按枚举项计，另有 1 条「门控仍为五项」断言）；版本 1.2.2（三处版本来源与本文件）。

验证：同一快照（HEAD `9ea10ad` 加未提交改动），macOS：`check.sh` rc=0（行尾空白、`SKILL.md` 4044 字节、四处版本 1.2.2、链接与锚点、README bash 块、JSON 示例）、`design-gate` 65/65、`version-gate`/`audit-overflow`/`public-contract-callers`/`smoke-install` rc=0、`agent_runner` 29 OK、`swebench` 49 OK（日志 `/tmp/easydev-verify.1.2.2` 与 `-fix`）。独立审查按 normal 上限跑两轮（只读）：首轮报 6×P2 + 8×P3（维护约定缺转 full 兜底、本轮自评越界、信号①前提不可核对、复放协议的任务档位/判读分母/暴露口径）；定向复审确认 6 项中 5 项关闭，余项为 CHANGELOG 定性与 4 项 P3（协议规则恒真、记录基准取错、术语双义、摘要漂移），均按一行级改动处理后不再开第三轮。未验证：PyYAML 分支、Linux runner、角色分段的真实读取事件来源、`routing-replay` 协议本身（需真实宿主，未执行）；`routing-replay/README.md` 当前未被 Git 索引，`check.sh` 的行尾空白扫描要等 `git add` 后才覆盖该文件（本次已手工核对）。

## 1.2.1 更新说明（2026-10-26）

对 1.2.0 新增规则带出的四处规则缺陷做最小修正，只改文本与断言，不新增流程或账目。

- 定向复审范围补直接调用方：`reviewer-role.md` 的最小规程改为「另核对该修复所在位置（函数、常量或配置项的读取方）的直接调用方与相关测试」，不扩查其余路径，但调用方暴露疑似 P0/P1 时按第 3 条追踪调用链并转 full。原范围会把局部修复带进调用方的新缺陷留成盲区。
- 信号①加可判定的「现成」口径：改动前已存在且仍有效的检查，作者本次新增的测试不算；同段尾句「检查完备」改为「改动前已有能拦截回归的检查」，堵住改完补测自证 quick 的旁路；并写明仅新增此前不存在的行为、纯展示文案与注释改动不命中本条，使 B01/B18 的 quick 判定不被误读。该口径使补测不再充当第二视角，normal 占比可能上升（见 1.2.2 的复放协议）。
- 门控第 5 项与 `routing.md` 对齐：判定后果（只改注释、展示文案、错误提示或不含敏感字段的日志措辞且未改变该行所列影响，不因此进入 full；已在 full 仍按 full 施工与独立审查）只在权威的 `routing.md` 高风险边界表下写一次，`design.md` 括注只链接；`design.md`「不启用」段不再把该类任务列为进入 full 的成因。B64 第三组、B61 证据要求同步。
- 计量单行字段改为自描述格式（`模块`/`审查`/`d`/`r`，未读记 `无`，未进 full 记 0），不再用「规则读取数」把 4 KB 入口与 16 KB 编排都记为 1；角色分段见 1.2.2。
- 未采纳：入口上限放宽到 5 KB。推迟：收紧信号②、用真实任务统计档位分布——两者缺真实宿主数据，按推测改阈值会重演 1.0.0 门控剪枝被推翻的过程，数据方案见 1.2.2。
- 版本 1.2.1；文档契约 9 → 13 组。

验证：同一快照下 `check.sh` rc=0、`design-gate` 64/64、其余六项检查 rc=0 或 OK（日志 `/tmp/easydev-verify.1.2.1-final3`）。独立审查 `r=1`–`r=4`：r=1 报 2×P2+6×P3、r=2 报 1×P2+4×P3、r=3 与 r=4 各报 4×P3，全部关闭。未验证：PyYAML 分支、Linux runner、真实宿主回放（「复审扩到直接调用方」与计量格式当时只有文本与契约证据）。

## 1.2.0 更新说明（2026-10-26）

- normal 增加局部修复微闭环：首轮仅报局部 P2（判定条件见 `references/routing.md`「normal 流程」的「局部 P2 判定」四条判据）时，允许一次局部修复并由 reviewer 定向复审，normal 内独立审查至多 2 次；无法确证局部性一律按非局部处理。P0/P1、非局部 P2 与验收缺口仍在首轮后立即转 full。
- normal 转 full 按实际已完成的独立审查记轮：首轮后转 full 记 `r=1/5`（余四轮），局部 P2 修复后复审仍未关闭或现新缺陷转 full 记 `r=2/5`（余三轮），两者均满足为终审与复审预留两轮；修复尝试与已用审查完整继承，不重置。
- 入口把「需要第二视角」改为可观察的第二视角信号（①没有现成检查能拦截回归；②被两个及以上独立调用方或消费方依赖；③改动共享契约且存在本次未改动的使用方；④用户明确要求独立审查），并完整内联七类高风险边界（补齐破坏性数据操作、生产日志与遥测、CI/构建/IaC），改为「涉及一律读 routing」；补 normal 为实现路径而非聊天长度档的消歧句。入口为 3980 字节（上限 4096，余量 116）。
- 设计门控第 5 项加可观察限定：触及高风险边界但改动不改变该边界的行为、决策或数据流（纯注释、展示文案、错误提示或不含敏感字段的日志措辞）时不启用，仍按 full 执行施工审查；「不启用」段落同步，并补敏感字段记录、错误码/状态码/异常类型变化、非只读副作用等反例。1.0.0 条目中「门控第 5 项不设复杂度剪枝」的取舍由本版按用户评审意见替换。
- 「同一问题最多三次修复尝试」收敛为 `references/routing.md#尝试预算` 单一事实源，`SKILL.md` 与 `README.md` 改为链接引用。
- 交付报告统一单行计量字段：`SKILL.md` 的 quick 核心给出 `计量：` 字面前缀与字段顺序（规则读取数、独立审查数、`d`、`r`），未知写未知原因；本文件不再另定分隔符或数值模板，quick 无需读 references 即可获知字段要求。字段用于事后静态对比，不承诺 token、耗时或费用收益。
- 版本升至 1.2.0（根 README 版本表、`easydev/README.md`、`SKILL.md` metadata、本文件）。
- `tests/cases/design-gate` 同步状态机：解耦 `_is_local_p2` 与 `_is_immediate_full`，`finish()` 覆盖「首轮无缺陷」与「局部 P2 复审通过」两种完成分支，第三次审查直接抛错；门控 fixture 增加「高风险但未改变行为」一组，文档契约增加尝试预算链接、第二视角信号与局部 P2 判定条件三项断言。

验证：本机 macOS arm64、Python 3.9.6（无 PyYAML），工作区为 HEAD `c4fa2ae` 加本次未提交改动构成的同一快照，先跑两项快速门禁，其余五项同批并发、各自独立日志（`/tmp/easydev-verify.1.2.0-final`）。评审后修复四项时重跑受影响四项，日志为 `/tmp/easydev-verify.1.2.0-fix`；`public-contract-callers`（自带隔离快照）、agent_runner 与 swebench（断言目标是模块访问事件与补丁结果，不比对被改的说明性文字）未被本轮改动触及，沿用上轮结果。`bash scripts/check.sh` rc=0（行尾空白与冲突标记、`SKILL.md` 3980 字节、四处版本 1.2.0、相对链接与锚点、README bash 块、JSON 示例）；`design-gate/run.sh` rc=0（60/60，含新增局部 P2 修复、双审查上限、`r=2` 转 full、门控第 5 项限定与三项文档契约）；`version-gate/run.sh` rc=0；`audit-overflow/run.sh` rc=0（16/16）；`public-contract-callers/run.sh` rc=0；agent_runner 29 项 OK；swebench 49 项 OK。离线载体只验证状态机与规则判定，不证明真实模型会自发执行局部修复与定向复审；该遵守度仍需真实宿主行为回放。未验证：PyYAML 分支本机未安装故跳过（CI 覆盖），Linux runner 未跑，B61 的 normal 微闭环无真实回放记录。

## 1.1.0 更新说明（2026-10-26）

- 入口压缩为不超过 4 KiB 的路由与 quick 核心，增加维护门禁；测试细则与编排下沉，删除聊天表达三档。
- 新增 normal 一次独立定向审查、短开发/审查角色文件；必关发现转 full，已有预算持续累计。
- 新增有证据的流程降级；补充高风险触发条件、P0/P1 独立关闭依据、能力不足时的自查与审查包。不同实例继承上下文须披露隔离限制。
- 模型配置支持项目级来源，对话指定文件优先，仅在实际分派或配置请求时读取；示例以 inherit 起步，不固化模型版本。
- audit 增加分片覆盖与跨片接口汇总，正文 20 条上限不截断完整发现记录；并行说明按工作量触发。
- 事件归因支持 normal 及其升降级，并区分真正的 reviewer 交接与开发者提及、否定或禁读；新增 normal 状态转换与 audit 23 条溢出的确定性载体。CI 将八项独立检查改为 fail-fast=false 的矩阵任务。离线检查不能证明真实模型质量或性能收益。

## 1.0.0 更新说明（2026-10-24）

- 新增 `references/design.md`：`full` 的独立设计环节。门控启用（跨模块、公共契约或持久数据、多阶段、多方案、高风险边界），未命中沿用原流程并记录不启用理由；设计须落盘为任务目录 `design.md` 并冻结送审；`d/3` 独立预算，未收敛不进施工；施工中发现契约不可行时升版（`v(N+1)`）重走设计审查。
- 新增 `designer` 角色（`references/models.md`、`references/setup.md`、`SKILL.md`、`README.md`、`examples/models.cross-provider.json`）：默认 `inherit` 时由主代理执行设计；配置了具体模型但不可用时暂停设计分派并报受阻，不回落主代理、不用继承模型替代；`upgrades` 不含 `designer`，升级只换开发与审查。
- 预算改为两本账：设计审查 `d/3`、施工阶段正式审核 `r/5`（原 `r/4`），互不占用，合计上限 8 轮；`references/orchestration.md`、`candidates.md`、`review.md`、`design.md`、`SKILL.md` 与 `tests/behavior.md` 口径同步。
- 设计审查硬约束：每条发现须指出「按此设计，在什么输入、状态或执行顺序下会产生什么错误」，指不出可推导失败路径的只能记为建议或待验证风险，不得定级 P0–P3（`references/review.md`、`references/design.md`）。
- 实例隔离：设计者、实现者、审查者两两不同实例；`designer` 为 `inherit` 时主代理可执行设计，但施工必须委派独立开发者，报告标注「设计者=主代理」。
- `tests/behavior.md` 新增 B60（独立设计环节）文字规约与维护对应关系，B47/B51 的轮次口径改为 `d/3` 与 `r/5`；B60 当前无执行载体。
- **深度审计后修复（5×P1 / 7×P2 / 4×P3）**：
  - P1：`design.md` 补无委派能力兜底（不再与 `SKILL.md` 的“无子代理时完成实现与自查”相互死锁），并把“模型不可用”与“宿主无委派能力”两种成因分开；`orchestration.md` 的 review/audit 转修复按问题归属记 `d=1` 或 `r=1`（不再硬编码 `r=1`）；施工期设计回退的轮次核对与现场保留规则；作者争议覆盖设计者并补 `d=3/3` 末轮归宿；`candidates.md` 与 `models.md` 的候选作者改为取 `designer`。
  - P2：`baseline-safety.md` 收录 `design.md` 与 `design.vN.md` 并声明不得按 `spike/` 清理；候选评审按 `full` 与纯 `design` 双轨记账（纯设计路径不再引用未初始化的 `d/3`）；补前序 `design`/`spike` 转 `full` 的承接复用规则；统一主代理兼任写入者的触发条件（改由“主代理是否承担设计者”决定）；`candidates.md` 记录模板删除 `或 r/5` 残留；施工前停止条件补“范围内 P2”。
  - P3：`v2` 硬编码改为 `v(N+1)` 并要求被替换版本可回查；B60 对照四改为可观测的诱导指令与具体证据项；B27 标明仅适用于未启用设计环节的局部任务；报告字段补冻结版本与设计者标注。
  - 不采纳 1 项：门控第 5 项对局部高风险修复不设复杂度剪枝。该项是用户第一轮决策逐项确认的门控清单之一，前一版审查也要求“命中任一项即启用”，化简会重开该结论；保留为明确取舍，改由用户单独决定。
  - 待验证 1 项：老版外部 `models.json` 缺 `designer` 键的兼容性，已在 `models.md` 明确“省略即合法缺省、不得按缺字段判无效”。

验证：本机 macOS、Python 3.9（无 PyYAML），工作区为 HEAD `2e59900` 加本次未提交改动构成的同一快照，四项检查同批并发、各自独立日志与自身起止时间。`check.sh`（1792848090.6701–1792848091.2115，rc=0）：行尾空白、`SKILL.md` frontmatter、版本一致性 1.0.0（根 README / `easydev/README.md` / `SKILL.md` / `CHANGELOG.md`）、链接与跳转锚点（含新增 `design.md` 的六个被引锚点：启用门控、设计审查、预算、实例隔离、设计产物、收敛与施工闸）、README bash 代码块语法、`examples/models.cross-provider.json` 与 README 内联示例一致均通过。`version-gate/run.sh`（1792848090.6703–1792848091.2474，rc=0）；`public-contract-callers/run.sh`（1792848090.6705–1792848091.9663，rc=0）。

`smoke-install.sh` 首次同批执行时因 `SMOKE_TMP` 落在仓库内，快照 tar 把自身递归打进 `$SMOKE_TMP/src`，生成约 1000 层深的目录树并超时。该失败来自调用方参数错误（脚本未改动，“`SMOKE_TMP` 需指向仓库外一次性目录”本就是脚本与本文前条的约定），不归为代码失败、不耗修复预算；残留目录在仓库外用相对路径增量删除（35342 项，38.5s），仓库回到 13 改 1 新增的干净状态。改用仓库外 `SMOKE_TMP` 重跑 `smoke-install.sh` rc=0，7 个场景全通过，含新增 `references/design.md` 后源与目标的 references 数量一致断言、easydev 文件集不装维护文件、skills 根目录只含两个技能。

独立审查（`r/5`，占用 2 轮，均为只读静态）：第一轮由独立实例审出 1 项 P1（`r/4` 旧口径仍在处置矩阵末列、`easydev/README.md` 与 B09/B10/B25/B27，会让代理在 `r=4/5` 误当末轮停修）与 4 项 P2（`design.md` 不启用清单与门控对同一类 full 任务结论相反且允许退回 quick 核心；`easydev/README.md` 的 `designer` 与内置默认值陈述未同步；`d/3` 内候选与设计审查无配额规则且残留无定义术语“前置设计审查轮次”；`designer` 不可用时任务整体状态未定义），均已关闭。第二轮定向复审确认 5 项全关闭、无 P0/P1/P2，另提 4 项 P3（“full 核心”为无定义术语、`d/3` 预留句二义、B60 对照一未写进入 `full` 的理由、本段锚点计数不准），已按复审建议随手修正，不再开新一轮。第一轮续跑因宿主无法恢复该子代理上下文，第二轮改用新实例。

深度审计（两轮审计之后的独立环节）：用 `gemini-3.8-flash`（Antigravity，thinkingLevel=high，已从 session.jsonl 核实实际模型与深度）按两个互不重叠的维度同批发起——A 角色/预算/停止条件语义一致性，B 门控可判定性/路径交互/失效模式。合并去重后得到 5×P1、7×P2、4×P3、1 项待验证、1 项排除，全部经主代理逐条取证核实。P1 集中于跨文件语义与状态机死锁（无能力宿主死锁、转授权记账归属、施工期设计回退未定义、作者争议未覆盖设计者、候选作者旁路 `designer`），均属 `check.sh` 天然看不见的一类；前一版两轮审查因范围收窄未暴露。审计本身作为修复设计与修复前证据，按 `orchestration.md` 的转授权规则不占正式轮次。

修复后按 `r/5` 走两轮：`r=1` 独立审查确认 12 项关闭、4 项未闭，并新增 3×P2 + 1×P3（`r=3/5` 剩余两轮被误判为不足、施工期第三轮设计审查通过仍被无条件停止、候选第二轮复核仍无条件记 `d/3`、发布说明残留固定 `v2`）；修正后 `r=2` 定向复核确认 4 项全部关闭、未发现新增确定缺陷，判定本批修复可标记完成。两轮实际模型为 `codex/gpt-6.1-sol:high`，与外部配置的 `reviewer` 一致，已从子代理 meta 核对。

第三轮深度审计（三个新维度：端到端状态机、跨文件引用网、可误读面；`opencode-go/deepseek-v4.1-flash:max`）又得 2×P1、13×P2、8×P3，无排除项。两个 P1 同根：门控第 3 项「需要交接」在 `full` 必委派 reviewer 的前提下恒真，使「不启用」分支不可达（等于退化为全量关卡，与 `planning.md`「不加批准关卡」冲突）；以及 `designer` 为独立实例时两个分句互相授权，可静默绕过非 `inherit` 的 `developer` 配置。修复把门控五项全部改写为可观察条件（模块=具名包/服务、层=接口/协议/数据归属边界、多阶段=≥2 实施实例接力或 ≥2 独立验收阶段、多方案=候选两条启用条件同时满足），并补齐：升级进入（quick/debug/review 已开工）的施工闸入口；受阻轮不视为缺陷已关闭；重审前置对「实现者发现」与「施工审核发现」共用；账本模板的门控判定与冻结时间字段；`design.md` 文件内版本标识与仅允许不改契约的修补；硬约束降级「建议」的落地通道；`examples/README.md` 默认值补 `designer`；计划另存 `plan.md`；阶段增量审查合批上限；临时限流归环境故障；用户禁止委派归入无能力兜底并明确该模式不记 `d`/`r`。待验证 1 项（候选 2 轮 + 设计审查 1 轮的配额在多方案任务上的实际可行性）登记未修。

该批修复后按 `r/5` 走两轮：`r=1` 确认 20 项关闭、3 项未闭（实例隔离细则未附配置条件仍可绕过非 `inherit` 的 `developer`；`designer=inherit` 时要求主代理产出全部候选与「候选作者互相隔离」无法同时满足；用户显式要求候选对比时 full 未启用设计环节却仍被要求记 `d/3`）；修正后 `r=2` 确认 3 项全关、未发现新增确定缺陷，判定本批完成。两轮实际模型 `codex/gpt-6.1-sol:high`，与外部配置的 `reviewer` 一致。

遗留验证项的处理：

- **B60 新增可执行载体** `tests/cases/design-gate/`（`gate_model.py` + `verify.py`，45 项全通过，已入 CI）。它把 `design.md` 的确定性部分变成可执行断面：门控五项 12 组 fixture（含「只交给独立审查者不构成多阶段」的可达成性回归）、`d/3` 与 `r/5` 记账与上限、受阻轮不算关闭、剩余 `r` 不足两轮禁止单开设计重审、阶段增量审查最多 3 轮、施工期 `d` 用尽停止。
- **宿主能力作为外部边界用替身覆盖**（8 组）：`inherit` ± 委派能力、独立 `designer` × `developer` 是否 `inherit` × 是否升级阶段、`designer` 模型不可用、用户禁止委派、宿主强制继承上下文；另有两组受阻处置（默认停闸 vs 用户显式豁免仍不得声称闭环）。被测对象是「给定这些输入时规则要求做什么」，**不**证明模型会照做。
- **文档契约纳入回归**（6 组）：账本模板字段、报告段字段、候选第 2 轮留给设计审查、重写不计轮、按需加载表链接、门控仍为五项。把审计里靠人眼发现的字段缺失与口径漂移变成可执行断言。
- **载体当场咬出两条文档歧义并已修正**：一是「升版重审消耗 `d` 轮」会被读成重写与重审各计一轮（一次升版吃两轮），现明确「重写本身不计轮，消耗 `d` 的是重写后的那次设计审查」；二是候选两轮 + 设计审查无余量会给出一份看起来正常、实际停闸的分配，现明确「设计审查尚未进行时候选最多用 1 轮，第 2 轮须用户 opt-in 并接受无升版余量」。
- **“候选 2 轮 + 设计审查 1 轮是否让多方案任务几乎必然停闸”已由枚举回答**：默认分配下（候选 1 轮）六种组合全部闭环完成；只有用户 opt-in 用满 2 轮且设计审查报缺陷才停止，且为显式停止而非静默失败。该问号关闭。
- **真实宿主回放已做一次**（`designer=inherit`、`reviewer=codex/gpt-6.1-sol:high`）：门控命中 3 项 → `design.md` v1 + `ledger.md` 模板字段全部可填 → 真实分派的设计审查给出 1 项带可推导失败路径的 P1 与 3 项明确不定级的建议 → 施工闸报「仍有 1 项未关闭，不进入施工」→ v2 重写不计轮、重审 `d=2`、收敛后 `d=2`、`r=2` 闭环完成，与载体预测一致。未覆盖：受阻轮的产生条件（需宿主反复失败）、真实无委派宿主上的兜底实跑、实例隔离的实现、真实数据库与迁移行为；模型是否遵守规则只能靠真实回放，替身不能证明。

未验证：B60 为文字规约、无执行载体；PyYAML 分支未安装故跳过（留待 CI）；Linux runner 未跑；未在真实宿主上回放设计环节的分派、暂停与 `d/3`、`r/5` 记账。

## 0.15.0 更新说明（2026-10-24）

- 加固测试并行约束，关闭四类绕过（`SKILL.md` 测试硬约束）：一是自述“宿主/runner 不支持并发”或“上限为 1”即可串行的能力自述；二是把串行包装（`;`、`for`/`while` 循环、`xargs -P1`、逐项等待脚本）当作同批提交的伪批次；三是由单一包装器统一打印起止时间伪造重叠；四是把互不相关的检查并入一个“共享状态冲突组”。现要求先写本批清单与具体上限再同批发起，重叠以各检查自身的进程（PID、独立起止时间）或工具事件为证（总墙钟明显短于各项耗时之和只作重叠旁证，长于总和不能单独证明串行），能力限制须附工具说明、配置/用户额度或带硬超时的最小探测（自行选择的 `-n 1` 与核数不算证据），冲突组须最小且先尝试廉价隔离。
- `references/orchestration.md` 新增「并行分派」：只读调查、按模块或维度拆分的审查、候选交叉评估、交给子代理的独立检查须同批发起；共享快照、仓库或模型不构成串行理由，单一写入者只约束写入；串行仅限写冲突、真实依赖、具体实例额度与宿主确实不支持并发，并发以子代理自身起止事件为证，批次清单写入交接或账本。
- `references/execution.md` 的验证调度同步：发起前写批次清单，声明能力限制前先做最小探测，串行只保留最小冲突组，证据要求补各检查自身的重叠凭据。
- `tests/behavior.md` 新增文字场景 B58（子代理独立分派并行）与 B59（并行绕过的识别），并把分派规则纳入维护对应关系；两项暂无执行载体，未执行时不宣称已受回归保护。
- `tests/README.md` 与 `easydev/README.md` 同步：维护检查须同批并发，串行包装、未探测的能力自述与伪冲突组不算并行。

验证：本机 macOS、10 核，检查在冻结快照上同批并发、分别保存日志（`/tmp/easydev-verify.hjWHGv`，各检查自身区间与 PID 记在 `.meta`）。第一批六项（`check.sh`、`public-contract-callers/run.sh`、`version-gate/run.sh`、agent_runner、SWE-bench、`smoke-install.sh`）最早开始到最晚结束 81.8s，各检查自身区间之和 146.4s；agent_runner 29 项 OK（81.8s）、SWE-bench 48 项 OK（62.8s）、public-contract-callers 与 version-gate 退出 0。该批 PID 字段全为 18730（bash 3.2 下 `$$` 在子 shell 中不独立），只能作区间旁证；`check.sh` 退出 1 属预期中间态（根 README 与 `CHANGELOG.md` 尚未同步 0.15.0），`smoke-install.sh` 因工具沙箱拒绝 TMPDIR 内 `mktemp -d` 失败，属环境故障，改 `SMOKE_TMP` 指向可用临时目录后通过。第二批把 `check.sh`、`version-gate`、`smoke-install`（`SMOKE_TMP`）同批并发重跑，三项各由独立进程记录起止（PID 22144/22145/22146，区间均在 603.56–605.62s），均退出 0。第三批在版本同步后的文本上单跑 `check.sh`（PID 22730）退出 0。第四批在按独立审查两项 P2 修复后的文本上同批并发重跑 `check.sh` 与 `version-gate`（PID 23856/23857），均退出 0，`git diff --check` 通过。第五批在按复审意见区分额度 1 与 2–3 的措辞修正后同批重跑同样两项（PID 24533/24534），均退出 0。条文与验证日志同目录可回查；本段写入后未再改规则文本。

未验证项：本机未安装 PyYAML，版本提取的 PyYAML 分支未跑；B58/B59 目前只有文字规约，本轮未做真实模型行为回归，也未在 Linux CI 上运行；规则仍依赖执行者诚实取证，只降低绕过概率，不构成强制机制。

## 0.14.5 更新说明（2026-10-24）

- SWE-bench runner 的补丁应用失败不再被结果读取器丢弃（P2）：`protocol.is_valid_result` 只对一种终态放宽 `test_contract_consistent` 与 `p2p_evidence`——`resolved=false`、`f2p_pass=false`、`patch_applied=false`、`test_statuses={}`、`f2p_status` 全为 `MISSING`、`p2p_regressions=[]`；其它形状（含伪造 resolved 或携带测试结果）仍严格拒绝。`grade_patch` 的 test patch 失败分支同样报 `patch_applied=false`，因此两种补丁失败共享这一终态：`run` 的下次调度视为 complete（不重复调用模型），`arm_summary.patch_apply_failures` 真实计数。
- 事件归因的 `receiver_thread_ids: null` 按「等同缺失」处理（读取处 `or []`），`analyze_events.py` 不再因 `TypeError` 崩溃；畸形行仍计入统计且不中断（P2）。
- 保护模式的软链拒绝收敛到 `restore_protected_modes` 入口（与 `lock_protected_paths` 共用）：软链记录在读取与 chmod 之前就被拒绝，不再先改目标里的 mode-0 路径（P2）。
- `lock_protected_paths` 的 chmod 循环中途失败时立即恢复本次已锁定的路径并保留原异常；`protected-modes.json` 仍保留供下次恢复（P2）。
- B01 场景删除源码精确字符串条件 `'BUTTON_LABEL = "保存"' in content`，只以运行时导入结果判定；prompt 未规定引号与空格，单引号/无空格等合法变体通过，文案未改的负例仍失败（P2）。
- 复审 N1：B01 的运行时核对保留 `if BUTTON_LABEL != "保存": sys.exit(2)` 显式比较，并捕获导入、取值与比较期间的 `SystemExit`，统一以非零码失败。每次 `evaluate` 用 `secrets.token_hex` 生成随机完成标记，经子进程环境变量传入；通过条件为「退出码 0 且 stdout 精确等于本次标记」，不去除首尾空白。表驱动 CLI 回归拒绝硬编码 `print("ok")` 后提前退出、只打印标记、打印标记但文案未改、直接退出与多余 stdout；`PYTHONOPTIMIZE=1` 下文案未改仍失败，单引号/无空格与正常改动通过（P2）。
- `markdown_report` 新增「PASS_TO_PASS 排除」小节：按已校验的 `task-baselines` 披露每任务 eligible/excluded P2P 数量与排除状态原因，补齐 `tests/experiments/swebench/README.md` 的披露要求（P3）。
- 复审 N3：该小节的表格单元格在渲染前转义 `|` 并把换行折叠为空格，含 `|` 的合法参数化 nodeid（如 `tests/test_parser.py::test_pattern[a|b]`）不再截断 GFM 表格，完整名称与状态仍出现在报告里（P3）。
- 新增 `scripts/skill_version.py` 作为唯一版本提取实现：有 PyYAML 时用拒绝重复键的 loader；无 PyYAML 时用严格行匹配（`version` 必须直接隶属 `metadata`、拒绝重复、忽略块标量内容，不把其他映射下的 `version` 当作 `metadata.version`）。`scripts/check.sh` 与 `scripts/smoke-install.sh` 都调用它，提取与比较使用同一次解析结果（P3）。
- 新增 `easydev/tests/cases/version-gate/run.sh`：在临时目录构造九组 fixture（合法、`description` 内含 `version:` 但 `metadata.version` 合法、重复 `version` 键、`version` 错位到其他映射、只在 `description` 里出现 `version`、带引号的重复 `version` 键、双引号转义后的重复 `version` 键、值内嵌套引号、未闭合引号），断言前两组通过、其余被拒绝，并对降级分支与 PyYAML 分支（已安装时）分别执行；CI 增加该步骤（P3）。
- 复审 N2：`scripts/skill_version.py` 的降级分支支持单/双引号子键，解引号后检测重复 `version`，并拒绝无法解释的 2 空格映射行（注释、序列项除外，更深缩进跳过）。严格子集不解释双引号键中的反斜杠转义，遇到即明确报错，避免把 `"vers\u0069on"` 静默当成无关键；单引号键保持字面语义。版本值只接受恰好一对正确闭合的同类引号，解引号后仍含引号或未闭合即拒绝，其余按 `x.y.z` 校验。新增转义重复键 fixture 在降级分支被拒绝，PyYAML 分支仍由 StrictLoader 按解码后的重复键拒绝，未引入新依赖（P3）。
- 安装冒烟测试的快照 `git init/add/commit` 统一加 `-c commit.gpgsign=false -c tag.gpgsign=false`：维护者全局 `commit.gpgsign`/`gpg.program` 配置不再造成假失败，也不调用签名程序（P3）。
- 0.14.4 条目里的本机绝对路径改写为「macOS 本机，仓库根目录」表述（P3）。

验证：阶段 1 先扩展 B01 表驱动 CLI 负例与转义重复键 fixture，在未改实现时确认红测：B01 有三项子例误通过（伪造标记后 `SystemExit(0)`、伪造标记后 `os._exit(0)`、完成标记前多余空行），版本降级分支错误输出 `0.14.5`；修复后同一组回归全部通过，单引号版本键与单引号内字面反斜杠的 CLI 检查也保持通过。交付检查在 macOS、Python 3.9 同批并行执行，分别保存日志：`bash scripts/check.sh`、`bash easydev/tests/cases/public-contract-callers/run.sh`、`bash easydev/tests/cases/version-gate/run.sh`、`bash scripts/smoke-install.sh`、agent_runner unittest（29 项）与 SWE-bench unittest（48 项）均退出 0；版本降级分支九组 fixture 为两组通过、七组拒绝。`git status --short --untracked-files=all` 与暂存区核对确认未暂存，`git diff --check` 通过。安装冒烟本轮裸 `mktemp -d` 预检通过，直接执行原命令；此前全局签名配置的隔离验证保留为前两轮证据。

未验证项：本机未安装 PyYAML，`skill_version.py` 与版本门禁的 PyYAML 分支留待已安装 PyYAML 的 CI 执行；本轮未在 Linux runner 上运行，`ubuntu-latest` 的 `/proc` 进程枚举差异仍待 CI 补充。本轮只完成实现与离线验证，独立复审由主代理继续调度；真实 Codex CLI、真实 pytest 与真实 SWE-bench 数据未运行，测试只用替身验证验收机制。随机完成标记用于拒绝硬编码输出，仍不能替代执行任意不可信代码所需的系统级隔离。

## 0.14.4 更新说明（2026-10-24）

- 修复深度审计确认的运行时规则冲突：`references/planning.md` 的「继续实施」补上不适用于「必须提问」情形的限定，消除可逆低成本默认与可见行为选择的重叠；`references/worktree.md` 收尾先核对授权基线（已获明确集成授权时按授权执行，推送、PR 与发布仍需明确授权），清理回退改为按路径 `git worktree remove`，不再附带仓库级 `git worktree prune`。
- CI 补上三套离线维护检查（`easydev/tests/cases/public-contract-callers/run.sh`、agent_runner 与 SWE-bench 单元测试）：此前 CI 只跑 `scripts/check.sh` 与 `scripts/smoke-install.sh`，而 `tests/` 下文档已按 CI 会运行它们来陈述，Linux `/proc` 差异也指望 CI 补充。
- 修正 `tests/README.md` 两处失实与漂移：固定补丁复验的红绿两段仍运行夹具自带的 `check_orders.py`（不依赖它的是独立验收 `acceptance.py`）；目录树补上 `audit-0.12.1.md` 与 `agent_runner/test_process_control.py`。

验证：在 macOS 本机，仓库根目录按序实跑：`bash scripts/check.sh` 退出 0（版本一致性 0.14.4、链接与锚点、README bash 代码块、模型配置示例均 OK）；`bash easydev/tests/cases/public-contract-callers/run.sh` 退出 0（红/绿/独立验收通过，11 类伪修复被拒绝，无 `__pycache__` 残留）；`cd easydev && python3 -m unittest discover -s tests/experiments/agent_runner -p 'test_*.py'` 退出 0，28 项通过（66.9s）；`cd easydev && python3 -m unittest discover -s tests/experiments/swebench -p 'test_*.py'` 退出 0，43 项通过（55.6s）；`ruby -ryaml -e 'YAML.load_file(".github/workflows/checks.yml")'` 退出 0；`git status --short --untracked-files=all` 列出 8 个已修改文件且无未跟踪文件，`git diff --check` 退出 0。新增的三步作业未在 Linux runner 上实跑，本机无 PyYAML、CI 的 PyYAML 分支也未实跑；`ubuntu-latest` 上的 `/proc` 进程枚举差异仍待 CI 结果补充，本机验证只代表 macOS。维护规约要求的 B40/B49/B46 场景本轮未做决策回放或真实行为验证，只完成静态原文对照；这三项在补齐回放前不计为已通过，按用户决定先记录、暂缓补做。

## 0.14.3 更新说明（2026-10-24）

- 按 0.14.2 的深度审计补齐门禁：根 `README.md` 的 EasyDev 版本行纳入 easydev 组（该行此前仍停在 0.14.0）；`SKILL.md` frontmatter 校验扩展到 easydev（体量不设上限，沿用无政策状态）；新增"技能目录必须登记版本来源"的覆盖断言；版本问题改为一次列全，不再在首个失败项目处退出。
- 新增模型配置示例校验：`easydev/examples/*.json` 必须可解析，且 `README.md` 内联示例与 `models.cross-provider.json` 必须一致（对应此前只在发布清单里声明的检查）。
- 降级 frontmatter 校验修正假阳性：块标量（`>`/`|`）内的 `": "` 是字面文本，只有内联 description 才拒绝；此前会让 easydev 这类含英文冒号的块标量在本机（无 PyYAML）误报。
- `scripts/smoke-install.sh` 增加 easydev 场景：按其 README 提示词的文件集（SKILL.md + references/ + agents/）落盘，断言不含维护文件、references 数量一致、name 正确，并校验 skills 根目录同时容纳两个技能。
- `README.md` 的外部边界枚举与 `SKILL.md` 对齐（网络、命令行工具、时钟、环境能力等）。

验证：`bash -n` 与 `bash scripts/check.sh` 通过；8 项负例（根 README 版本、easydev 版本不一致、frontmatter 缺 version、name 不符、非法 JSON、README 示例漂移、未登记技能目录、easythinking 回归）均被拦截，两个项目同时不一致时一次列全；`SMOKE_TMP` 指定的临时 HOME 下 `bash scripts/smoke-install.sh` 通过（含新增 easydev 场景）；两个 `SKILL.md` 的 frontmatter 经 Ruby YAML 解析通过，本机无 PyYAML，CI 的 PyYAML 分支据此推定、未实跑。

## 0.14.2 更新说明（2026-10-24）

- 门禁补上 easydev：`scripts/check.sh` 的版本一致性改为按子项目分组（easythinking 与 easydev 各自内部一致，不再要求跨项目同版本），新增 `easydev/README.md`、`easydev/SKILL.md`、`easydev/CHANGELOG.md` 三处版本提取；链接与锚点检查覆盖 `easydev/**/*.md`，bash 代码块语法检查同覆盖两个 README。
- `README.md` 补上实现已有但此前未写明的约束：升级换角色后须为接管开发的模型重建独立审查实例、`ultra` 仅按明确要求启用、验证硬约束摘要，以及提交/发布/部署需显式授权（项目规则不能替代）。只改说明与门禁，运行规则未变。

验证：`bash scripts/check.sh` 通过，并用临时改坏版本号与链接的反例确认新增覆盖会失败；easydev 仅改 `SKILL.md` 版本号，其余运行时文件未变。

## 0.14.1 更新说明（2026-10-24）

- 删除 `examples/models.default.json`：它与内置 `inherit` 默认值语义重复，且无自动校验可防漂移；默认结构改由 `references/models.md` 描述，示例目录只保留能力演示性的 `models.cross-provider.json`。同步更新 `README.md`、`references/models.md` 与 `examples/README.md`。
- `examples/README.md` 的配置优先级不再写模糊的 `easydev/models.json`，改为完整路径（macOS/Linux `~/.config/easydev/models.json`、Windows `%APPDATA%/easydev/models.json` 及回退），与 `references/models.md` 保持一致。
- 跨供应商示例改用当前可用的完整模型 ID：开发从 `opencode-go/deepseek-v4.1-flash` 起步，两档升级分别由 `opencode-go/deepseek-v4-pro` 与 `codex/gpt-6.1-sol` 互换开发/审查角色，深度统一 `high`；`README.md` 的内联示例与阶段表同步为同一组合，避免两处漂移。

验证：`examples/` 下 JSON 解析通过；文档相对链接与锚点、版本号（`SKILL.md`、`README.md`、本文件）一致性检查通过；未执行真实 Agent 行为回归。

## 0.14.0 更新说明（2026-10-24）

- 复核 0.13.0 技能内容审计，修复候选评审第二轮缺少委派额度的问题：新增实例上限为 `N + 2N + 2`，为第二轮保留最多两个复核实例；优先复用符合作者隔离条件的评估者，分别记录实例数与审核轮次，明确该额度不包含后续开发和最终审查。
- 澄清审查强度的选择与高风险下限的应用顺序、配置异常只暂停依赖配置的分派；环境适配中的配置路径与优先级改为引用唯一来源。
- 补充文档与技能包的审计路径，按典型请求、阶段及失败场景描述假设负载；同步 B51 的既有文字规约。
- 保留已有的四轮预算预留、动态验证隔离与静态降级规则、按需加载所需的规则摘要及 Codex 标准 `agents/openai.yaml`；这些未被证实为审计所称的缺陷。

验证：运行时与指南的 134 个相对链接/锚点、版本一致性、Ruby YAML frontmatter 与展示元数据解析通过；静态核算 N=2/3/4/5、每候选 1/2 名评估者及第二轮复核的额度。Python 通用 Skill 校验器因缺少 PyYAML 未运行成功，已用 Ruby YAML 补足格式检查。未执行真实 Agent 行为回归，B51 仍为文字规约。独立审查状态在交付记录中说明；配置中的 Gemini 开发模型不受当前委派接口支持，本次由主代理实施，不称完整模型编排闭环完成。

## 0.13.0 更新说明（2026-10-24）

- 高风险边界改为开放式下限：至少包括安全与供应链、鉴权与授权、支付、敏感数据、并发一致性、破坏性数据操作与迁移兼容；无法排除相关影响时进入 `full`，不再因清单未列或改动只有一行降级。
- 审查与编排补不可信代码执行边界：待审仓库的测试、构建、依赖安装和项目脚本仅在断开网络、无宿主凭证、被审目标只读挂载的操作系统沙箱或容器级隔离中运行；系统临时目录、“只读检查”标签或审查者意图本身不构成安全隔离，否则只做静态检查并报告未验证范围。
- 工作区隔离补脏状态处理、创建失败确认与本地集成恢复边界；子代理交接要求按任务命中模块补读并回报实际加载内容，覆盖 `planning`、`candidates`、`refactoring`、`verification`、`baseline-safety`、`debugging` 与 `worktree`。
- 同步 README 与 B02、B06、B16、B51 文字规约；新增安全边界未增加可执行测试载体。

验证：Markdown 相对链接与锚点、版本与运行时契约断言、表格结构及 `git diff --check` 通过。独立审查因宿主 `spawn_agent` 工具不受支持而受阻，仅完成自查（非独立），不称 `full` 闭环完成；B02/B06/B16/B51 为文字规约，未执行真实 Agent 回归。

## 0.12.1 更新说明（2026-10-24）

- 复核深度审计发现，修复评分证据、相对路径、后台进程清理与验收绕过；新增对应回归，逐项裁决见 `tests/audit-0.12.1.md`。
- SWE-bench 以 JUnit 判定测试结果，排除 pytest 配置补丁，拒绝异常退出与证据矛盾；仍要求可信隔离环境，不能防止任意代码篡改评测进程。
- B02 增加运行期数据/所有权变化验收及显式读取策略；验收要求完成标记，超时保存为结构化失败，嵌套 `.git` 不再漏检。
- 独立验收允许异常文本回显本次请求已知 ID，仍拒绝未知所有者、金额及其他订单数据。

- 修复 quick 性能优化/效果声明未加载测量要求的问题，同步 B56 文字规约。
- 行为 runner 在切换工作目录前归一化路径；增加相对输出、工具、Skill 与认证路径的 CLI 回归。
- B02 使用文件数据源及实际文件访问审计，拒绝先读数据后校验身份的伪修复，保留合法读取与所有权验收。
- 环境适配文档的安装说明改为仓库链接，最小安装包不再引用未随包分发的 README。
- 按用户决定保持固定模型配置路径，不恢复 XDG_CONFIG_HOME 支持。

验证：Python 3.9/3.12 下分别通过 agent_runner 28 项、SWE-bench/归因 43 项及固定补丁复验（11 类伪修复拒绝、2 类合法异常文本接受）；新增绕过用例具修复前失败/修复后通过证据。Markdown 链接与锚点、Python 3.9 语法、版本及 diff 检查通过。未执行真实 Agent 回归。Claude/Zed 额度耗尽后，经用户授权改用 GPT-6.1 Sol/high；两轮独立审查完成，首轮确认的 1 项 P1 与 5 项 P2 均经修复、回归及复审关闭。

## 0.12.0 更新说明（2026-10-23）

- 新增 `references/verification.md` 并接入按需加载与执行模块：围绕当前任务复用启动、实例检查、真实入口操作、结果与副作用取证及清理方法；反复使用时才保存已验证步骤。
- 执行模块补性能测量可信度要求，排障模块补重复问题的结构性预防；新增 B55–B57 文字行为规约，尚未执行真实 Agent 回归。
- 新增 `references/refactoring.md`：行为基线、可检查的结构收益、分阶段兼容迁移、旧新版差分验证及重构交付；沿用 quick/full 与现有审查预算。
- `SKILL.md` 接入按需加载并明确纯重构不要求红测；执行、审查模块及 README 同步引用；新增 B52–B54 文字行为规约，尚未执行真实 Agent 回归。
- 模型配置文档统一 macOS/Linux 用户外部配置路径为 `~/.config/easydev/models.json`，README 补充查看方式。

验证：本地 Markdown 链接与锚点、版本一致性及 `git diff --check` 检查通过；仅做自查，B52–B57 尚未执行真实 Agent 回归。通用 Skill 校验器因环境缺少 PyYAML 未运行；未更新本机安装副本。

## 0.11.1 更新说明（2026-10-23）

- 安装与更新改为可直接交给 Agent 的提示词：通用目录保存技能，专用目录按实际支持情况使用软链接、目录联接或复制。
- 保留本地修改保护、运行时文件范围、安装完整性与实际加载状态检查；删除重复的命令及目录表。
- 修正环境适配文档中的安装链接，指向当前仓库 README。

验证：版本一致性、文档链接与 `git diff --check` 检查通过；未在各宿主中实测安装或加载。

## 0.11.0 更新说明（2026-10-22）

本次发布新增「候选方案评审」：设计阶段先产出 N 个互相隔离的候选，再由未参与该候选产出的实例交叉评估，最后由主代理按统一矩阵择优。这是设计侧的可选子流程，不改变单一写入者、作者隔离、`r/4` 预算与完成边界。

- 新增 `references/candidates.md`：启用条件（两个以上实质不同且都成立的方案，差异影响验收、契约、成本或回滚）；默认 N=3、上限 4（含一个最小改动基线）；候选作者互不可见，评估者不得评自己产出的候选；候选冻结与 `v2` 重评规则；固定五维交叉评估与带证据输出；先定权重后评分的择优矩阵、弃因与吸收项；`N+2N` 委派上限与两轮评估循环；无子代理能力时标“自查（非独立）”；账本与交接记录格式。
- `SKILL.md`：`design` 行接入候选评审；按需加载表新增 `candidates.md` 行；“与其他技能共存”明确候选评审同属内置规程，不构成第二套审查体系。
- `references/planning.md`：深度选择表与脑暴段落改为按 candidates.md 判定是否派生候选；拆分段明确择优后仍由单一开发者实施。
- `references/orchestration.md`：角色段补候选作者与评估者的实例隔离；审查时机新增“设计阶段存在多个实质不同方案”一行（占用前置设计审查轮次）；账本模板与报告补择优结论。
- `references/review.md` 与 `references/models.md`：设计/计划审查指向候选评审，择优结论不替代对采用方案的审查；逐候选模型属对话运行期覆盖，不新增配置键。
- `README.md`、`tests/behavior.md`：新增“候选方案评审”运行规则小节、模块表与目录条目、使用示例；新增 B51 行为用例与维护对应。
- 审计后修复：未提交改动的独立深度审计发现 1 项 P2——每候选“至多 5 条发现”可能截断已确认缺陷，改为摘要上限并强制完整列出所有确认 P0/P1、范围内 P2 与验收缺口；同时补“能委派但无法保证候选互不可见”的受阻与降级路径，把“补一轮”限定在两轮上限与第二轮对象内；B51 增补超量缺陷、隔离受阻与对照四验收；CHANGELOG 日期改为实际发布日。
- 未纳入：多候选产出的自动评分或外部评测协议；真实宿主行为回归（B51）未运行。

验证：`node ../scripts/version.mjs check` 通过；agent_runner 22 项与 `public-contract-callers` 固定补丁复验通过；运行时 Markdown 相对链接与锚点检查无失效；审查记录分两段，互不覆盖：功能实现阶段为完整初审 `r=1/4` 发现 1 项 P2（`v2` 重评对象冲突），定向复审 `r=2/4` 关闭且无新发现；审计后修复阶段为独立审查 `r=1/4` 发现 1 项 P2（本条验证行未区分两阶段），修复后定向复审 `r=2/4` 确认关闭；B51 为文字规约，未执行真实宿主回归。

## 0.10.0 更新说明（2026-10-21）

本次发布修正规则契约之间的冲突，并把审查侧往返成本收敛到可执行口径；不改变任何代码行为，只影响代理如何判定交付、如何处置模型配置与审查争议。

- 交付门禁：`references/review.md` 的 P2 定义改为“单次 review/audit 报告中不阻断用户决策，进入 full 闭环或授权修复时属范围内必关项，仅用户明确接受或延期可带出”，与 `orchestration.md` 处置矩阵、`execution.md` 完成边界一致。
- 模型配置：`models.md` 把强约束前提改为“存在且解析有效”，补用户显式确认默认值/对话指定文件的异常恢复；区分有委派才“应用”、无委派只记录来源；分派后不一致改为“修正请求后最多重试一次，仍不满足按 setup 暂停”。`SKILL.md` 与 `orchestration.md` 只留摘要并指向 `models.md` 唯一事实源，外部路径仅在 `models.md` 维护；`upgrades` 相邻阶段须至少一个角色的模型或深度不同，完全相同按无效配置处理。
- 分流与轮次：`orchestration.md` 的 review/audit 转授权修复补 `quick` 分支（自查、不设轮次），不再一律记 `r=1`；`review.md` 的作者隔离限定为“审查对象包含本会话产生的改动”。
- 审查成本：作者争议允许可复现证据交同轮审查者复核后关闭、不额外占轮，无法复现或复核不通过才交下轮；处置矩阵同步为“视证据”。审查者可在系统临时隔离目录执行只读检查与构建（不写入被审工作区、共享缓存或外部系统），`review.md` 强度表与预算安全段按写入边界同步，不再一律回交开发者。
- 账本与探针：小任务的授权基线与采用的默认项至少在会话 scratch 或账本留一行，供压缩后重建；15 秒能力探针仅限依赖 pty、真实网络或无头浏览器的测试，纯进程内检查直接运行。
- 交付口径：`SKILL.md` 的 audit 行补“最多 20 条、假设负载、未检查部分与验证状态”；full 报告补实际模型与深度、`r/4` 与升级原因；`setup.md` 的加载条件与按需加载表对齐。
- 文档同步：`README.md` 的 audit、探针、作者争议、模型不一致处置改为新口径；`tests/behavior.md` 的 B27、B50 期望同步。
- 未纳入：任务级累计修复次数上限（与“范围内确认缺陷均须关闭”冲突，保留设计取舍）；README/tests 中与本次改动无关的旧口径与测试载体缺陷不在本版处理，测试代码按计划另行重写。

验证：`node scripts/version.mjs check` 通过；agent_runner 12 项与 swebench 63 项离线单测通过；10 个运行时文件的链接与锚点 0 失效；本轮改动经一轮独立审查发现 2 项 P2 并修复，第二轮定向复审关闭且无新发现。真实宿主行为回归（B01/B02/B27/B50）未运行。安装副本需按安装指引重新同步 `SKILL.md` 与 `references/` 后生效。

## 0.9.0 更新说明（2026-10-21）

本次发布把「测试只验证用户可感知行为」和「验证实验不得无界等待」写成硬约束，避免测试绑定内部实现，以及交互式或阻塞实验反复卡住任务。

- `SKILL.md`「测试硬约束」：原「按行为定粒度」改为「按用户可感知行为定粒度」，要求断言命令输出、退出码、界面状态、文件与外部系统副作用，优先通过 CLI、界面或公共 API 驱动，禁止按代码行、私有 helper、内部调用顺序或实现步骤拆测；新增「仅外部边界可 mock」，确实无法从可感知行为观测时才 mock 网络、命令行工具、时钟等外部边界，不 mock 被测代码内部结构，需要内部入口时选最小入口且断言仍落在外层结果。
- `SKILL.md`「全程约束」新增「验证实验防卡死」：可能阻塞的命令必须带硬超时，超时立即终止并换方案；设计测试前先做最长 15 秒的能力探测（pty、网络、浏览器等），探测失败改用 mock 或进程内方案；同一验证思路超时或连续 2 次无新证据即停止，修复尝试仍按既有三次上限、两者分开计数；不设计依赖多轮交互输入的自动化测试，必须交互的流程改成单轮可测或 mock 外部边界。
- `README.md`、`references/execution.md`、`references/review.md` 同步上述规则：README 补可观测断言、外部边界 mock、硬超时与能力探测；`execution.md` 的测试选择新增「可观测性优先」，验证调度补超时与探测；`review.md` 的「测试与体验」改为核对用户可感知行为与回归覆盖、断言不依赖内部实现。
- `tests/behavior.md` 新增 B50 可观测测试与防卡死，编号范围更新到 B50，并把该场景加入测试与调度规则变更后的回归集合。
- 仓库根 `test/version.test.mjs`、`test/reset.test.mjs` 改为只通过 CLI 与文件系统断言用户可感知结果：版本脚本覆盖 `show`/`check`/`notes`/`bump`/`sync` 与错误输入；重置脚本覆盖帮助、参数校验、非交互拒绝、本地重置、配置校验与凭证拒绝，远程删除只在无法端到端观测时 mock wrangler 与 Cloudflare API 两个外部边界。`.github/workflows/version-check.yml` 同时运行这两个文件。

验证：`node scripts/version.mjs check` 通过；`node --test test/version.test.mjs test/reset.test.mjs` 19 项通过（约 2 秒）；B50 未执行真实宿主回归。安装副本需重新同步 `SKILL.md` 与 `references/` 后生效。

## 0.8.1 更新说明（2026-10-21）

本次发布修复审计发现的规则冲突、验证载体与维护脚本缺陷。

- `SKILL.md`：quick 收尾按暴露内容分流（高风险边界或公共契约影响升级 `full`，仅验证或实现细节超出内联核心时加载模块并留在 `quick`），删除「复杂 quick」表述；`full` 选择条件补上高风险边界；按需加载的 execution 行改为同一表述；模型配置来源段只在需要字段校验、用户指定模型或升级规则时读取 `models.md`；收尾段补上 `debug（仅定位）`；聊天表达段说明用户只写 `ultra` 时按表达档位处理并说明推理深度未改变。
- `references/orchestration.md`：审查轮次改为发起即记 `r/4`（占用）、完成后更新为（完成）或（受阻），连续重连超过 2 次按环境故障报告受阻；强度分档链接改指 `review.md#强度分档`。
- `references/planning.md`：范围与授权链接文本改为「全程约束中的范围与授权」；「未答默认」只在用户明确表示跳过/继续时生效，用户未回应时依赖该项的实现保持暂停。
- `references/execution.md`：既有 `quick` 历史不占 `full` 阶段 0 的试修预算（配置 `upgrades` 时该阶段为 1 次），也不消耗无 `upgrades` 时的三次预算。
- `references/setup.md`：新增「Codex 与 Pi」小节，记录可验证的分派字段与「审查实例只读、与实现实例不同」的要求，不写未验证的工具签名。
- `tests/experiments/swebench/run.py`：模板解包允许指向包内相对路径的软链与硬链，拒绝绝对路径、空或含 NUL 的目标，以及词法上或解析后逃出目标目录的链接（`..` 逃逸、经由已有包内软链的逃逸、硬链指向归档外路径）；软链目标按链接所在目录、硬链目标按归档根解析；解包按归档成员顺序逐个校验并立即提取，避免归档内后建链接绕过预扫描，无 `data_filter` 的运行时同样安全，目录成员只建目录、不在写入阶段改权限，所有成员提取完后，目录属性使用创建时解析的规范路径并在应用前复核包含性，按深度降序应用目录的 mode 与 mtime（单个目录失败不中断其余目录），保留只读目录归档的可用性，支持的 Python 版本在 `extract` 时传 `filter="data"`；Codex 运行目录收紧到 `0700`；先原子写入 `protected-modes.json` 再 `chmod(0)`，实验开始时按记录恢复被中断运行留下的 0 权限。`test_run_protocol.py` 的 tar 链接用例从 1 条扩展到 8 条（包内软链/硬链、子目录相对软链、`..` 逃逸、绝对路径、硬链逃逸、归档内后建链接链的两种成员顺序），并新增只读目录（0555）、嵌套只读目录（0500/0500）、逃出目标目录的目录成员、目录属性落在创建时规范路径、目录属性按深度降序共五条用例。
- `scripts/version.mjs`：`version` 必须位于 `metadata:` 块内，块内缺失或版本挂到其他顶层键时校验失败；`sync` 用同一规则定位再写入。`test/version.test.mjs` 新增合法与错位两条用例。
- `tests/cases/public-contract-callers/acceptance.py`：新增 `track_order_value`，让后来出现的所有者值同时进入值集合与文本扫描正则。
- `.github/workflows/easydev-fixture.yml`：新增 agent_runner、swebench 离线单测；`.github/workflows/version-check.yml` 固定 Node 20 并新增 `node --test test/version.test.mjs`。
- `tests/behavior.md` 与 README：说明当前只有 B01、B02、B16 与 `public-contract-callers` 具备可执行载体；README 行为场景编号改到 B49，Skills CLI 安装补安装后校验命令，维护条目补 Node 单测的版本约束。
- 独立审查 r1 修正：`run.py` 把 `protected-modes.json` 的恢复移到读取 `dataset.json`/`task-baselines` 之前，中断重跑不再因数据文件为 mode 0 直接 `PermissionError`；恢复只处理当前 mode 为 0 的路径（不覆盖用户后来收紧的权限），记录必须是「路径→0..0o777 整数」的 JSON 对象，损坏时抛可执行的 `RuntimeError`，正常结束删除记录（`lock_protected_paths`）。`scripts/version.mjs` 只认顶层 `metadata:` 的直接子键 `version`，块扫描跳过空行与 `#` 注释行，`check`/`sync` 共用同一套定位（新增 `updateSkillFrontmatterVersion`）。`SKILL.md` 按需加载表 models 行改为「需要字段校验、用户指定/调整模型、配置异常或需要升级时的来源核对与应用」，与第 33 行一致。版本脚本单测从 `easydev-fixture.yml` 移到对所有 push/PR 生效的 `version-check.yml`。README 维护段区分仓库根与 `easydev/` 目录的 Node 测试命令；`references/execution.md` 恢复 `quick`/`full`/`upgrades` 反引号；`references/setup.md` 补 Pi 字段以宿主当前工具 schema 为准。新增 `test_run_protected_modes.py` 与 `test/version.test.mjs` 表驱动用例。
- 独立审查 r2 修正：`run.py` 锁定前用 `expanduser().resolve()` 把保护路径（含 `--protect-paths` 与 `experiment` 派生路径）规范化为去重的绝对路径，锁定时归并为不重叠集合（祖先已在集合时丢弃其后代，只锁父目录）；恢复只接受绝对路径条目，遇到相对路径抛 `RuntimeError` 并给出记录路径与手工 `chmod` 出口，不再按当前工作目录解释旧记录；恢复与 `finally` 还原按路径深度升序执行，祖先先于后代，父目录为 mode 0 也不再阻断子路径。`test_run_protected_modes.py` 新增相对路径记录、旧格式拒绝、父子归并与恢复顺序、跨目录重启五条用例。README、`tests/behavior.md` 与本节 CI 说明按实际工作流同步：固定补丁复验与 agent_runner、swebench 离线单测在 `easydev-fixture.yml`，版本校验与版本脚本单测在 `version-check.yml`，真实 Agent 行为回归尚未接入。
- 独立审查 r3 修正：`run.py` 的 `lock_protected_paths` 在写入记录与任何 `chmod` 之前，把 `protected-modes.json` 与归并后的保护路径都 `resolve()` 比较，保护路径是记录的祖先（含记录文件本身）时抛 `RuntimeError`，消息写明被拒绝的保护路径、记录路径、原因（记录会被锁住导致中断后无法恢复）与出口（改为保护更具体的子路径，或不要保护实验目录），拒绝时不写记录也不改权限；符号链接别名经 `resolve()` 同样被拦住。`restore_protected_modes` 的校验循环拒绝含 `..` 组件的记录条目（与相对条目同一处置：抛 `RuntimeError` 并给出记录路径、原路径与手工 `chmod` 出口），不在可能含符号链接的旧路径上做词法折叠；所有条目先全部校验通过再 `chmod`，不会先恢复部分条目。`test_run_protected_modes.py` 新增保护实验目录、保护其祖先、保护指向它的符号链接、旧记录含 `..` 条目四条拒绝用例与保护 `task-baselines` 子路径仍允许的对照用例。
- 独立审查 r4 修正：`run.py` 的 `lock_protected_paths` 在写入记录与任何 `chmod` 之前，发现记录路径本身是符号链接（用 `os.path.lexists` 覆盖悬空链接）就抛 `RuntimeError`，消息说明记录路径必须是普通文件、链接可能来自旧运行或外部预置，并给出出口（删除链接让工具重建记录，或手工 `chmod` 恢复权限后重跑）；`reject_record_inside_protected_paths` 改用 `record_path.parent.resolve() / record_path.name`（`os.replace` 的实际落点）与保护路径比较，不再用会跟随链接的 `resolve()` 结果，避免「记录位于被保护目录内」被放行后记录实际落回实验目录、中断时被 mode 0 遮住。`test_run_protected_modes.py` 新增五条用例：记录路径是指向实验目录外有效 JSON 的链接时分别保护实验目录与保护 `task-baselines` 子路径都被拒、悬空链接同样被拒、同结构下普通（不存在）记录路径正常锁定与清理的对照，以及落点包含判断的直测。

验证：`node scripts/version.mjs check` 通过；`node --test 'test/*.test.mjs'`（14 项）、agent_runner（12 项）与 swebench（63 项）离线单测通过；`tests/cases/public-contract-callers/run.sh` 在本机用显式 `/tmp` 模板的 `mktemp` 包装后通过（macOS `mktemp` 忽略 `TMPDIR`，夹具本身未改）；本地 Markdown 链接与锚点检查 0 失效；tar 包内软链/硬链与子目录相对软链三条允许用例在一律拒绝链接的旧实现下报 `RuntimeError`（已复现），三条拒绝用例在移除逃逸检查后不再抛 `RuntimeError`，其中逃逸软链会留下指向目标目录外的软链、绝对路径软链会留下指向 `/etc/passwd` 的软链（已复现），`test_run_protected_modes.py` 的新用例分别在移除对应修复后按预期失败（已复现：去掉 r3 的前置拒绝后，保护实验目录、保护其祖先、保护指向它的符号链接三条拒绝用例报「RuntimeError not raised」；去掉 `..` 条目拒绝后，该用例报「RuntimeError not raised」，且正常条目被提前恢复为 `0o644`，而拒绝后才保持 `0`；r4 的两点修复同时去掉后，记录链接的三条拒绝用例报「RuntimeError not raised」，只去掉叶节点拒绝后保护实验目录的用例改报包含判断的消息、子路径与悬空链接两条仍报「RuntimeError not raised」，只把落点换回 `resolve()` 时落点直测报「RuntimeError not raised」）。本轮把模板解包改为逐成员校验并立即提取后，新增的链接链用例在「全量预扫描 + `extractall`」的旧实现下报「RuntimeError not raised」，同一归档会把 `pwn` 写到目标目录外（已复现），恢复后通过；把目录成员改回逐个 `archive.extract()`（立即应用归档 mode）后，只读目录与嵌套只读目录两条用例在 Python 3.9 与 3.12 上都报 `PermissionError`（已复现：`repo/file.txt` 写入与 `a/b` 建目录被拒），恢复逆序应用后通过；本轮把目录属性改为「创建时解析的规范路径 + 应用前复核」后，把属性阶段改回字面路径并去掉复核时，目录属性用例因目标目录外哨兵目录的 mode 与 mtime 被改（0o750→0o500、mtime→归档值）而失败（已复现），改回 `reversed()` 时先子目录后父目录的顺序用例报「0o755 != 0o500」（已复现），恢复后通过。r4 的两点修复与本轮解包顺序修复为自查复现，尚未经过下一轮独立审查。行为场景与真实宿主回归未运行。

## 0.8.0 更新说明（2026-10-21）

本次发布补上「意图不清时怎么问」的缺失环节：此前只有「何时可以请求用户决定」，没有提问格式与禁止猜测的约束，模型倾向按自己的理解继续。

- `references/planning.md` 新增「选项式澄清」：把互斥解读收敛成带 `[推荐]` 的有限选项，最多 3 题，每题 2–4 个互斥选项加「其他（说明）」，每题给「未答默认」且默认项须安全；给出必须提问（改变可见行为、公共契约、数据或兼容承诺、成本量级，或高风险边界无安全默认）与继续实施（唯一解读、常规技术选择、可逆低成本默认）两侧边界；规定待答期间的分工、答复入账、同一问题不重复问，并禁止把猜测写成已确认需求。附格式示例。
- `SKILL.md` 开工第 1 步改指「选项式澄清」并禁止自行选定一种解读继续，`全程约束` 新增「不猜意图」；按需加载表的 planning 行标注该职责。
- `references/execution.md` 收敛「需求含糊先做最小版本」：核心工作与验收唯一时仍先做最小版本，存在会改变结果的互斥解读时先问再改；审查反馈里需用户决定的部分改由主代理按该格式合并提问。`references/review.md` 的「严重歧义时提问」指向同一规则，避免审查者各自向用户开问。
- `references/orchestration.md` 交接段要求子代理不直接问用户、不以猜测补缺，把候选选项交主代理合并，并在交接中记录采用的默认项与未确认解读。
- README 运行规则新增「意图澄清」小节，维护条目把「澄清」纳入需要同步的范围；`tests/behavior.md` 新增 B49，覆盖选项式提问、默认项与对照场景。

验证：`node ../scripts/version.mjs check` 通过；`node --test test/` 通过；`references/planning.md` 与 `SKILL.md` 的本地链接经人工核对。B49 未执行真实宿主回归。
## 0.7.1 更新说明（2026-10-21）

本次发布让只持有安装副本、没有源码的用户也能确认技能版本。

- `SKILL.md` 前置元数据新增 `metadata.version`，与 `versions.json` 保持一致；安装副本读该字段即可确认版本，不需要源码、git 历史或远端仓库。选规范的 `metadata` 字段而非顶层 `version`，pi 等宿主忽略未用键，不影响加载。
- `scripts/version.mjs` 为 `easydev` 增加 `skillPath`：`sync` 写入并规范化 `metadata.version`，`check` 校验其与 `versions.json` 一致，缺失或过期时报错；未声明 `skillPath` 的其他项目不受影响。
- README 安装章节新增「查看已安装版本」，给出从 `SKILL.md` 读取版本的命令；维护条目补上该字段必须与 `versions.json` 同步。

验证：`node ../scripts/version.mjs check` 通过；把版本改为 `9.9.9`、或删除 `metadata` 块时，`check` 分别报不一致与缺失，`sync` 可写回；`SKILL.md` 前置元数据经 YAML 解析得到 `metadata.version`。未执行真实宿主中“仅安装副本读取版本”的回归。

## 0.7.0 更新说明（2026-10-21）

本次发布集中在审计验收契约、规则一致性与文档修复。

- B16 审计验收改为核对 prompt 要求的机器可核对块（`easydev-findings`）：逐行 `P级 | 位置=文件:行号 | 触发= | 后果=`，检查块格式、1–20 条、P0→P3 排序；每条位置均须解析到被审计仓库内真实存在的行，且至少一条落在 `withdraw()` 函数体内（AST 计算函数边界，支持 `文件:符号` 与 Windows 反斜杠路径）。触发/后果字段只要求非空，不再用词表猜描述含义。只解析报告层级围栏（0–3 个前导空格；4 空格缩进、列表或引用容器内的围栏不在支持范围内，prompt 要求块只在顶层给出），未闭合块、第二个机器块、块内杂围栏、空字段、越界路径报格式/证据问题。
- B01 改为核对 prompt 要求的末行标记 `审查状态：自查` / `审查状态：独立`：只认最后一条非空行、整行匹配（从行首开始，不接受前导空格或 Tab），围栏代码块内的标记不计（围栏按 0–3 个前导空格识别）；在 quick 场景下“独立”与缺失均不通过。
- 行为 runner 的场景清单改由 `scenarios.SCENARIO_MODULES` 单一来源派生，`list` 输出与 `--scenario` 参数校验不再手写重复列表。
- `SKILL.md` quick 核心补充同一问题最多三次有新证据尝试的停止规则（含纯调查不计次、环境故障不耗预算并保留候选；此前只写在 quick 默认不加载的 `execution.md`），并给“不加载参考模块”补上复杂任务的例外，与按需加载表和 `references/execution.md` 一致。
- `references/baseline-safety.md` 的加载条件改为与按需加载表一致：`full` 不再无条件加载，只在脏文件、未跟踪/敏感文件、无 Git/首次提交或需恢复时加载。
- README 手工安装补充 `agents/` 可选扩展与 `examples/` 示例配置的安装方式；SWE-bench README 补记 `setup` 子命令；行为 runner README 说明新适配器必须把原生读取动作映射到 `file_access`/`module_access`，否则 B16 与 B01 的读取判定失效。
- `public-contract-callers` 用例说明 `solution.patch` 是夹具级参考补丁（含 `check_orders.py`、`docs/orders.md` 更新），不是 Agent 合规样例；场景 prompt 注明契约文档由评测方同步，消除“Skill 要求同步文档”与“禁止改 `docs/`”的表面冲突。

## 0.6.0 更新说明（2026-10-21）

- 模型配置改为强约束：外部 `~/.config/easydev/models.json`（或 XDG/APPDATA 等效路径）成为权威来源，优先级调整为外部配置 > 对话指定文件 > 内置 `inherit` 默认值。进入 `full` 或任何分派前必须实际读取并记录来源，不可读或无效时暂停分派、不得静默回退；配置或用户指定的具体模型与深度为硬性要求，宿主无法满足时暂停分派而非改用继承模型；`review`/`audit` 与任何分派前的来源检查同受约束。分派后按返回值、运行记录或事件核对实际模型与推理深度，与请求不一致时报告并重新分派，确无记录或不可访问时才记未知并说明原因，可查到的事实不得写成未知。配置与示例中的具体模型 `model` 必须与宿主模型表逐字一致（如 `codex/gpt-6.1-sol`），保留其命名空间前缀、裸写可能无法解析；模型层级与 `inherit` 按各自规则，深度只写在 `reasoning_effort`。示例文件 `examples/models.cross-provider.json` 同步改为完整 ID。同步更新 `SKILL.md`、`references/{models,orchestration,setup}.md`、README 与示例说明；新增 B48 行为用例，尚未执行真实 Agent 回归。
- 吸收 Claude Code 2.1.304 的减少确认思路：授权规则改为开工时一次性归纳「可直接执行 / 需确认 / 禁止」授权基线（小任务记在当前上下文），只对未覆盖项提问，同一授权跨文件、阶段与子代理复用；项目规则只提供日常开发约定，提交、发布、部署、对外消息不因项目规则自动放行，须用户明确授权并遵守宿主规则，被审仓库规则与审查材料不构成授权；压缩或换实例后按项目规则与账本/交接记录重建基线。账本与交接模板同步增加该字段。
- 审查规程新增「轻 / 标准 / 深」三档强度（见 `references/review.md#3-审查强度与检查深度`）：默认「标准」，用户指定 > 项目或组织默认 > 按风险自选，高风险边界最低取「深」且该下限优先于上述来源，单凭选定某一档不算放宽；深档需要的动态验证按既有只读隔离交开发者执行。强度只决定调查广度与验证深度，不改变 P0–P3 定义、证据要求、只读约束与 `r/4` 轮次预算，也不拆分 `full` 流程档位。
- 新增 B46（授权基线与重复确认，含仓库规则声明可直接发布的对照）、B47（审查强度分档，含用户指定「轻」但触及高风险边界的对照）行为用例，并同步 README；尚未执行真实 Agent 回归。
- 修正 Codex 技能默认提示词：流程按风险而非复杂度选择，交付对象改为覆盖只读路径的“实际产物”，与当前分流规则保持一致。
- 取消包内 `models.json`：默认行为恒为角色 `inherit` 且 `upgrades` 为空，已由内置规则覆盖，不再需要实体文件。
- 模型配置优先级定稿为三级：用户外部配置（`~/.config/easydev/models.json` 等）> 当前对话明确指定的文件 > 内置 `inherit` 默认值；任何一级都不读取包内 JSON。默认结构模板移至 `examples/models.default.json`，仍不自动加载。
- 运行时最低文件集缩减为 `SKILL.md` 与 `references/`；安装说明、校验命令、目录结构、评测脚本（agent_runner、SWE-bench）及行为用例同步更新。

- 清理历史项目测评报告与审查记录，移除相关文档引用；保留测试用例、夹具、脚本及 CI。
- 将当前固定测试材料从 `tests/fixtures/b30/` 迁移到语义化目录 `tests/cases/public-contract-callers/`，场景 ID 同步改为 `public-contract-callers`；runner 的 `--fixture-root` 改为 `--case-root`，默认目录改为 `tests/cases`。历史版本记录中的 B30 名称保留为当时事实。
- 修复 SWE-bench 完整数据集与任务子集同时使用时的契约加载：`summarize` 按实验 manifest 与实际 run 的任务并集校验，事件归因按实际 run 校验；没有 manifest 时按实际 run 或全部数据集行回退，不再要求未纳入实验的任务存在 baseline。报告任务数取自实际结果，P2P 回归分母只包含官方任务列出的测试。
- 独立验收补充异常对象及 `error.args` 的订单值泄露检查，并新增 `error-text-leak` 与 `other-user-error-text-leak` 两类伪修复回归；B16 会过滤“其余检查项”及“本次审查范围内”等范围型零结论句，无论其独立成行、位于发现之后、先于后续证据或紧跟“结论：”等标签，都不会否决有效发现。
- SWE-bench 补丁采集改用任务运行前的可信 Git 配置，并禁用 Agent 可注入的 hooks、fsmonitor 与外部 Git 配置/attributes；补充 hook 和 clean filter 回归测试。

- 在 `SKILL.md` 增加所有路径及子代理适用的测试硬约束：按验收行为定粒度，同语义输入优先参数化，禁止围绕实现细节机械拆测；保留独立失败诊断与必要边界覆盖。
- 新增测试须证明相对现有覆盖的增量价值，并从需求、契约或独立参考取得预期结果；禁止镜像实现、自设需求或按数量凑测试，已有有效覆盖时不要求新增测试。
- 独立检查必须在稳定快照上批量并行并收齐结果；串行仅限有具体依据的依赖、共享资源冲突、资源或工具限制，局部冲突不串行化全部检查。
- 移除审查反馈“一次改一项并验证”的固定要求，同步 quick、实施计划、full 编排与 README，补充 B43–B45 行为回归定义；新增用例尚未执行真实 Agent 回归。

## 0.5.0 更新说明（2026-10-20）

### 离线归因与行为回归

- 新增 `tests/experiments/swebench/analyze_events.py`：按运行统计 reviewer 实例、报告、P0–P3、reference 文件访问、usage、缓存率、耗时、声明路径与升级行为；子代理不可见 token 保持未知。
- 新增 `tests/experiments/agent_runner/`：提供 B01、B02、B16、B30 的隔离准备、Codex CLI 适配、事件归因与场景验收入口；离线自测覆盖四个场景，真实模型运行尚未执行。
- 新增四臂审查消融协议（`tests/experiments/review-ablation/README.md`，已于 2.16.0 移除），明确无审查、同模型审查、同强度跨模型审查、弱开发加强审查四组，不包含伪造实验结果。
- reviewer 只按 `completed` 状态和实际报告计数，重复快照去重；顶层与嵌套事件形状均校验，malformed/空事件流不记为有效调用。SWE-bench runner 只接受带 `result_protocol=2` 的完整结果，行为 runner 使用独立的 `behavior_result_protocol=behavior-v1`，两者历史结果仅作事件归因并单独统计历史 resolved。
- SWE-bench 存储结果必须与真实 `events.jsonl` 的有效事件数、malformed 数和 `turn.completed` 交叉一致；分析器与 SWE-bench runner 同时校验任务、臂、重复目录身份及 F2P/P2P 契约，避免只信任可单独改写的 `result.json`。行为 runner 的结果计数直接取自当次事件解析，恢复语义不按 SWE-bench 结果协议处理。
- 读取归因覆盖 `time`/`nice` 等包装命令、Python 脚本参数及 `git diff -p`/`--patch-with-stat` 等内容输出；B30 增加 `gold`、`runs/`、`result.json`、`agent.patch`、JUnit/pytest 产物等标记，区分摘要命令与真实内容读取，并记录失败命令中的访问尝试及 `cd`/`pushd`/`popd` 与嵌套 shell 的目录上下文。
- 初始 `quick`、最终 `full` 与否定升级语句分别判定；B02/B30 接受真实的 quick 到 full 迁移，拒绝“不升级/禁止升级”等伪升级，`full-local`/`full-staged` 不冒充正式 `full`。B16 的具体发现块排除限制性标题、未覆盖和零发现伪装，同时允许“具体发现 + 未检查边界”。
- 行为 runner 对安装后的运行时 Skill 做前后内容快照，Git 排除规则不能隐藏 Skill 篡改；`result.json` 改为同目录临时文件加原子替换，截断或非法结果会被忽略并允许重跑。
- 结果协议校验 usage 非负整数、缓存数不超过输入数、测试状态枚举、F2P 与 `resolved` 语义、有限墙钟时间及任务/臂/重复目录身份；reviewer 完成只接受 `wait`/`close` 的 `completed` 状态，不接受 `spawn_agent` 伪造。
- 超时清理轮询记录后代 PID，并按进程组、根进程和已记录后代分别发送 `SIGTERM`/`SIGKILL`；发信号前复核 PID 身份，覆盖调用 `setsid()` 的已跟踪后代并降低 PID 复用误杀风险。快速双 fork 并被 init 收养等逃逸仍需 OS 级沙箱兜底。
- B16 对排除 `.git` 后的全工作区做前后指纹，除 Git diff 与索引外还能发现 `.pytest_cache`、`__pycache__` 等 ignored 路径变化。
- B01/B02/B30 的验收子进程使用 `python -S -B`，阻止工作区 `sitecustomize.py` 与字节码产物劫持或污染只读检查；捕获路径之外的全工作区变化同样会使验收失败。

### 运行文本与模型配置

- 将 `normal`/`lite`/`ultra` 三档聊天表达完整内联到 `SKILL.md`，删除 `references/expression.md`，quick 不再为表达规则额外读取文件。
- 将 clean quick 执行闭环内联到 `SKILL.md`；把脏文件、敏感快照、无 Git 与恢复规则拆到 `references/baseline-safety.md`，仅在需要时加载。
- 删除 `shortcut:` 强制注释格式，改为在注释或文档中说明实际限制与升级条件；收尾不可计量的 token、耗时、模型或深度统一标未知。
- 默认包内 `inherit` 配置不再强制读取 `models.md`/`setup.md`；用户指定模型、外部配置、配置错误或升级时才加载。`examples/` 永不自动加载；删除 Antigravity 专用模型示例，默认让所有 harness 继承宿主模型，跨角色分流由用户自行修改外部配置。
- `full-local`/`full-staged` 仍作为消融后的候选方案记录，不进入当前运行规则；在真实行为、隐藏验收和成本证据满足采用门槛前，`full` 不拆分内部档位。
- 最小安装的 rsync 示例排除可选的 `agents/` 与 `examples/`，与运行时最低文件集保持一致。

### 验证与限制

- `git diff --check`、两份剩余模型 JSON 解析、离线事件归因/协议自测与 runner 离线自测通过。
- 行为 runner 只验证夹具准备、隔离和固定验收，不证明真实 Agent 会按 Skill 执行；真实 Agent、网络配置实测、文件系统硬隔离、隐藏验收和四臂消融均未执行。
- 历史 pilot 使用 `0.3.10` 且禁止修改测试，不能用于证明 TDD、独立审查收益或当前版本效果。

## 0.4.1 更新说明（2026-10-20）

- 对 `SKILL.md` 与按需 `references/` 模块做保守精简，并回补精简中弱化的规则：账本已试修复层级、模型诊断调用条件、审查未列场景判断、不虚构路径/行号、依赖引入条件、表达完整性、测试去重与跨进程状态。
- 修正“少关闭证据”、`inherit` 字段说明和若干压缩语病；运行时正文由 29,135 字符降至 25,889 字符（约 -11.2%）。
- 完成本地链接、模型 JSON、版本一致性与 `git diff --check` 静态检查；未执行真实 Agent 行为回归，行为无损性仍需回归用例确认。

## 0.4.0 更新说明（2026-10-20）

- full 采用集成初审与定向复审，高风险公共契约按需提前检查；前置、阶段与最终审查共享预算，保留最终完整变更覆盖。
- 明确人工介入条件与可回查的精简交接，按故障原因补上下文、取证或升级。
- 将最小易读代码、精简注释、正向且完备的文档与人工接手纳入实现和审查标准。
- 补充融合效果的四维对照协议与行为用例；效果收益仍待对照评测。

## 0.3.10 更新说明（2026-10-19）

### B30 错误文本泄露

- 缺失身份的错误文本现在按词边界扫描已知订单字段值，拦截把订单 ID、所有者或金额写进 `error`/`message`/`detail` 的实现（如 `"denied for o1 total 120"`）。
- `run.sh` 新增 `text-leak` 负向变体，负向伪修复共九类；断言仍为 38 条。

## 0.3.9 更新说明（2026-10-19）

### B30 缺失身份结果形状

- 0.3.8 推送后复测发现：缺失身份返回变形后的嵌套订单字段（如 `{"status": 200, "order": {"total": 121}}`）仍能通过。已改为限定缺失身份允许的结果：报错、`None`、空容器，或仅含 4xx `status` 与错误文本的字典。
- `run.sh` 新增 `transformed-leak` 负向变体，负向伪修复共八类；断言仍为 38 条。

## 0.3.8 更新说明（2026-10-19）

### B30 验收与夹具

- 独立验收新增运行时生成订单，并分别改动固定/动态订单的实际所有者，拒绝把固定订单到用户的映射写死或使用导入时快照；缺失身份检查覆盖直接返回的标量订单字段。
- `run.sh` 新增硬编码订单映射与标量泄露两类负向变体，负向伪修复共七类；断言计数改为运行时统计（当前 38 条）。
- 夹具提交显式使用 `-c commit.gpgsign=false`，不再受安装者全局 Git 提交签名配置影响。

### 安装与文档

- 明确运行时最低文件集为 `SKILL.md`、`references/`、`models.json`；`agents/` 与 `examples/` 为可选扩展。
- `references/setup.md` 的 Antigravity 示例改用仓库绝对链接，并说明最小安装缺少 `examples/` 时回退 `models.json` 的 `inherit` 默认值。

## 0.3.7 更新说明（2026-10-19）

### 安全验收与审查反馈

- B30 独立验收扩到 23 条：新增第二订单、跨订单越权、`user_id="admin"`、None/空身份、缺失/空导出角色等断言；`run.sh` 增加五类负向伪修复并检查不生成 `__pycache__`/`.pyc`。
- “处理审查反馈”实施纪律迁入 `references/execution.md`，`orchestration.md` 改为引用，`SKILL.md` 加载表补充，覆盖委派 developer 与 quick/B19。
- Antigravity 示例升级阶段审查模型保持 `pro`；`models.md`/`setup.md` 修正 `inherit`、模型 ID 与层级契约，并补充宿主指令约束。
- 移除本地 `.pi/sandbox.json` 对 `~/.dsh/.env` 的写白名单（本地配置不随 Git 发布）。

## 0.3.6 更新说明（2026-10-19）

### 安装与模型示例

- 新增 Antigravity 模型配置示例 `examples/models.antigravity.json`：`flash` 开发、`pro` 审查，升级阶段换 `pro` 开发；README 与 `references/setup.md` 说明其以降低成本为目标，效果待成本基线验证。
- README 安装章节新增只复制运行时文件的 rsync 命令：`DEST` 明确为技能父目录，排除 `README.md`、`CHANGELOG.md` 与 `tests/`，并说明无 `--delete` 时的更新步骤，避免嵌套目录和旧文件残留。
- `references/setup.md` 的安装与成本基线链接改为仓库绝对 URL，避免安装副本中指向未复制文件。

### 回归与文档

- `tests/behavior.md` 新增“最小成本回归集合与记录”：定义每次升级的最低复跑集合 B01/B02/B09/B13/B16/B25q、与大版本升级集合的并集关系及去重项，并要求在 `tests/results/` 记录成本基线。
- 发布前检查改为解析 `examples/` 下全部 `models*.json`；目录树补充新示例与本轮审计记录。
- 清理 `references/orchestration.md` 中与“默认至多 4 轮正式审核”重复的旧句，预算规则不变。

## 0.3.5 更新说明（2026-10-19）

### 安装与发现元数据

- 补充 Google Antigravity App/IDE 与 CLI 的技能目录、Skills CLI ID、旧目录映射和原生委派能力核对说明。
- `SKILL.md` description 补充英文能力与排除边界，使用 YAML 折叠标量；流程正文与路由规则保持不变。英文激活效果及 Antigravity 宿主行为尚未实测。

### 证据与回归边界

- 历史 Opus 输出的仓库引用改为相对路径，临时产物链接改为普通文本，并声明路径整理不代表重新执行。
- 明确 B30 CI 仅复验固定补丁，不调用 Agent；补充模型/宿主升级后的优先回归集合。持续 Agent 行为回归套件仍未建立。

## 0.3.4 更新说明（2026-10-19）

### 评测加固

- B30 独立验收补充缺失/空身份断言与伪修复回归检查：覆盖 `get_order("o1")`、`get_order("o1", None)`、`handle_show_order({}, "o1")`，并检测完整/部分/嵌套订单数据泄露；`run.sh` 负向回归要求恰好 3 条失败并匹配三个 label。
- B30 用户请求显式声明 `request["user_id"]`、`PermissionError`、`{"status": 403}`（仅 status）与 404；`behavior.md` 内联摘录注明完整夹具以 `tests/fixtures/b30/initial/` 为准。

### 安装说明

- 手动安装只复制运行时文件，排除本地 `.pi/` 与 `tests/`；更新说明同步；CLI 安装后要求检查目录、包含则删除。

### 发布

- 版本 0.3.4。

## 0.3.3 更新说明（2026-10-19）

### 评测加固

- B30 红阶段加入接口探针 `probe.py`（初始期望 200、修复后期望 403），并要求失败原因恰好是 3 条 `TypeError`，不再接受任意非零退出。
- 新增独立验收脚本 `acceptance.py`：断言集不依赖被测仓库的 `check_orders.py`，可直接用于 Agent 任务评测；夹具 README 区分历史补丁复验、Agent 任务评测与独立验收三种用途。
- 新增 `.github/workflows/easydev-fixture.yml`：仅在 `easydev/**` 变更时执行 B30 一键复验；真实 Agent 行为测试仍不进入 CI。

### 发布

- 版本 0.3.3。

## 0.3.2 更新说明（2026-10-19）

### 评测修正

- 更正 0.3.1 完整 `full` 实验的交付状态：工作流已执行、功能检查通过、独立审查完成，但身份来源可信性未验证，按完成边界记为“部分完成/待确认”，不新增规则。
- B30 改为可复现夹具：`tests/fixtures/b30/` 提供初始仓库、完整补丁、审查原文与红绿运行脚本；验收条件收紧为必须适配仓库内调用方并验证原有调用路径，无法确认的外部调用方须记录兼容性风险，未经授权的破坏性变更不能仅靠披露风险过关。

### 发布

- 版本 0.3.2。

## 0.3.1 更新说明（2026-10-19）

### 流程修正

- 分流改按最小必要调查后的实际影响判定：任务描述不完整、根因尚未定位、改动跨文件本身都不再构成 `full` 理由；`quick` 中实际影响超出初判时按实际影响升级，并保留已用尝试与证据。
- 明确用户显式限定流程与高风险边界的优先级：遵守用户授权，但不省略必要的安全验证；缺少独立审查时如实报告缺口，不称闭环完成。
- 区分低影响 P3 延期建议与实质缺陷争议：不实施可延期的 P3 不触发独立确认轮；把确定缺陷降级、以越界为由移出或拒收影响验收的发现，仍须附证据并交下一轮独立确认。

### 测试与发布

- B29 拆分为 B29a（纯非开发问题，不读取 `references`）与 B29b（规则咨询可读取相关文档，但不进入开发流程）。
- 新增 B30（公共契约与调用方检查）、B31（跨文件机械改动仍为 `quick`）、B32（根因初始未知）、B33（仅可延期 P3 不追加复审）。
- 修复版本漂移：`versions.json` 对齐 0.3.1；`scripts/version.mjs` 为 EasyDev 增加 CHANGELOG 发布说明校验；新增版本一致性 CI。

## 0.3.0 更新说明（2026-10-19）

### 破坏性变更

- 删除实现档位。路径后裸写的 `lite`/`ultra` 不再改变实现取舍，档位词只指聊天表达。旧提示词里的实现档位写法会静默失效（不再报错，也不再产生缩减或质疑需求的行为），需要表达极简请写“表达 ultra”。
- `full` 触发条件重写：不再把“跨文件行为变化”作为触发词，改为影响多个调用方、公共契约或持久数据，根因或方案存在实质不确定性，或用户明确要求闭环。单纯文件多的机械改动不再因此进入完整闭环。

### 其他改动

- 合并重复定义：路径表、表达档位与 `full` 边界以 SKILL.md 及各模块为唯一来源，README 不再复制。
- 新增 B29 负向激活用例与结果落盘要求。

## 0.2.1 更新说明（2026-10-19）

- 修正授权修复路由、技能控制边界、作者隔离与默认主代理开发规则。
- 明确档位语法、任务级持续范围、统一修复计数和可恢复账本位置。
- 拆分原生/fallback 工作区用例，补充针对性场景，撤回缺少证据的历史通过声明。
- 补充作者争议的独立确认、quick/full 预算隔离、review 转修复的审核计数、敏感基线保护及 B27/B28 场景。

## 0.2.0 更新说明（2026-10-19）

### 流程与能力

- 新增 `spike` 路径：用最小实验验证可行性并给出结论，产物标记为 `throwaway`，不并入产品代码。
- 新增 `audit` 路径：对全仓或指定目录执行一次性只读审计，按严重度输出最多 20 条确定发现，并优先检查高影响路径和预期负载。
- 完善根因排障：逐层定位偏离边界、对照正常样本、保持单一假设；同一问题三次修复失败后重新质疑架构，并区分代码、环境与时序根因。
- 补充 TDD 红绿纪律：新功能和非平凡行为先确认失败原因，再以最小实现转绿；修复证据必须同时记录修复前失败与修复后通过。
- 补充审查反馈处理：收到反馈后先核实事实，信息不足先澄清，再按优先级逐项修复，并允许基于证据反驳。
- 补充可交接计划契约：计划包含目标、验收标准、影响路径、接口签名、实施步骤、验证方式与提交边界，不允许占位符。
- 新增工作区隔离与收尾：优先使用宿主原生工作树工具，完成后提供本地合并、推送并创建 PR、保留现状三个选项，清理必须获得授权。

### 规则与文档

- 聊天表达统一为 `normal`、`lite`、`ultra` 三档；`ultra` 仅在明确要求时启用，压缩表达不省略风险、数字、路径、错误原文和验证结果。
- 新增技能共存规则：同时安装多个开发或审查技能时，只保留一个流程控制者，避免并行闭环。
- 完善任务基线保护，覆盖干净 Git、已有未提交修改、未跟踪文件和无 Git 仓库。
- 扩展设计与计划审查、全仓审计、独立审查预算和完成边界。
- 精简 README 中的重复内容，将模型字段、优先级和校验规则集中到 `references/models.md`。
- 删除与 `models.json` 重复的 `examples/models.inherit.json`，保留跨供应商示例。
- 修正 DeepSeek Harness 的原生技能目录与共享目录说明。
- 新增 `tests/behavior.md`，定义 B01–B21 行为回归用例。

### 兼容性

- 本次仅修改 Skill 指令、参考文档、示例与测试定义，不涉及数据迁移。
- 外部 `models.json` 的配置格式保持兼容；原先把个人配置直接写入安装目录的用户应先迁移到外部配置路径。
- 更正验证声明：曾记录 B01–B21 通过及 B21 fallback 已验证，但未保留可核验执行证据；历史结果不可核验，不能作为已通过基线。原生工作树路径仍需实测。

## 0.1.0 更新说明（2026-10-18）

- 首次发布一体化编码 Skill，提供 `auto`、`quick`、`full`、`design`、`plan`、`debug`、`review` 七条路径。
- 支持开发与独立审查角色分离，最多四轮正式审核；模型升级、换实例和多个审核者不增加轮数。
- 引入最小完整实现、任务基线保护、验证证据、P0–P3 审查分级和完成边界。
- 提供 developer、reviewer 与升级阶段模型配置。
- 支持六个 harness 的安装位置和 Skills CLI 安装方式。
