# 更新日志

版本变更记录。最近一次更新见 [README](README.md)。

## 2.43.0 更新说明（2026-12-19）

优化 `full` 施工阶段审查收敛机制与复审防漂移，在不降低交付质量（严防修复引入新缺陷）的前提下避免开发-审查多轮拉锯；按中版本升级（施工复审口径、条件放行与 `r/5` 触顶处置有行为变化）：EasyDev 2.42.0→2.43.0（Easyagy 运行时未变，不升版）。规则总账上限维持 50000 B、`SKILL.md` 维持 3800 B、各场景闭包与冷页棘轮均不扩容。

- **施工审查收敛与防回归**（`easydev/references/full.md`、`review.md`、`role-review.md`、`role-dev.md`、`easyagy.md`）：
  - **消除冗余中间复审**：必关项全修且无争议时直走新实例「终审两阶段」（兼复审），仅存争议待原审降级/排除或高风险分阶段修复时使用原审中间复审，常规路径保留盲审防回归同时直省 1 轮。
  - **复审防漂移（`r≥2`）**：本次修复 diff 及受其影响的调用路径全口径阻断新缺陷/回归（P0–P2 均必关）；上轮已审且本轮未改代码仅可新报漏网 P0/P1 与验收缺口，禁新开阻断 P2（改记 `[建议]`/P3），并同步 `easyagy` 复审/终审 brief 口径。
  - **P2 失败路径门槛与严控条件放行**：确定 P2 须给具体失败路径（无失败路径的防御性加固/偏好归 `[建议]`/P3）；条件放行严格限定于无 P0/P1、不触高风险/契约/数据/并发的单点无逻辑分叉确定性补丁，主代理逐行核 diff 且实测通过即交付（越界或动及逻辑分支即取消放行转终审）。
  - **送审前自检与 `r/5` 触顶分级**：开发送审前自检未改调用方、`0/负/limit±1` 边界、错误分支、新增导出测试与文档校准并成组送审；`r/5` 耗尽若无 P0/P1/高风险/未验回归、仅剩局部 P2 或范围争议，优先浓缩选项交用户拍板，不默认整轮 `extend`。
- **CI 兼容修复**（`scripts/models.py`、`easyagy/tests/test_easyagy.py`、`easydev/tests/test_models_config.py`）：`parse_json_text` 显式限制 JSON 嵌套深度（Python 3.12 的 C 解码器不再抛 `RecursionError`），并补边界与字符串内括号回归；缩小非 UTF-8 run-dir 测试的 `abspath` 伪造范围，避免 Python 3.12 `Path.resolve` 受影响。
- **验证**：`bash scripts/check.sh` 全项通过（§10 pytest **1191 项**）。
- **版本串**：2.43.0 同步 `easydev/SKILL.md` 的 `metadata.version`、根 `README.md` 技能表与本段。

## 2.42.0 更新说明（2026-12-19）

优化 `full` 设计阶段收敛机制，在不降低设计质量的前提下避免设计-审查多轮拉锯；按中版本升级（设计闸、复审口径与触顶处置有行为变化）：EasyDev 2.41.0→2.42.0（Easyagy 运行时未变，不升版）。规则总账上限维持 50000 B、`SKILL.md` 维持 3800 B、各场景闭包与冷页棘轮均不扩容。

- **设计收敛与施工闸**（`easydev/references/design.md`、`role-design.md`、`full.md`、`easyagy.md`）：
  - **施工闸阻断分级**：仅确认 P0/P1、验收缺口及牵动契约/持久数据/安全并发的高代价 P2（按 P1 处置）阻断施工闸；其余局部设计期 P2 写入 `design.md`「施工期必办项」带入开发交接并在 `r/5` 施工审查核销。
  - **增量复审（`d≥2`）**：送审附 `v(N-1)→vN` 修订摘要与上轮必关项，只核销旧必关项及本次修订回归，未改章节仅可新报漏网 P0/P1、禁新开 P2（同步至 `easyagy` 复审 brief 口径）。
  - **条件放行**：剩余必关项为确定无歧义补丁时，审查者可给核验条件并标「条件放行」，按条件补写冻结经主代理核对即开闸，免 `v(N+1)` 重审。
  - **粒度控制与 `v1` 自检**：`design.md` 只锁高代价边界、禁写内部实现与伪代码（缺内部实现细节不作为 P1/P2），`v1` 送审前自检未改调用方、最坏失败恢复、边界/并发与验收可测性。
  - **`d/3` 触顶裁决**：`d/3` 耗尽默认不建议同口径 `extend`，优先将剩余分歧浓缩为选项交用户拍板后冻结开闸（必要时仅补 1 轮最终确认）。
- **验证**：`bash scripts/check.sh` 全项通过。
- **版本串**：2.42.0 同步 `easydev/SKILL.md` 的 `metadata.version`、根 `README.md` 技能表与本段。

## 2.41.0 更新说明（2026-12-19）

基于配套全局规则与 `full` 并发提速对规则文档做精简，并放宽并发策略；按中版本升级（并发编排与规则契约有行为变化）：EasyDev 2.40.2→2.41.0（Easyagy 运行时未变，不升版）。规则总账上限收紧至 50000 B（原 55200 B）、`SKILL.md` 体量上限收紧至 3800 B（原 4000 B）、`normal 并发` 22000 B、`full 并发` 32500 B（原 41200 B，将 `review.md` 归位至 `reviewer` 子代理）。

- **规则瘦身与并发放宽**（`easydev/SKILL.md`、`easydev/references/`、`scripts/check_repo.py`）：移除无全局规则兜底 `standalone.md` 及相关引用（默认配套安装全局 `AGENTS.md`）；`parallel.md` 移除 `S5` 高风险串行限制并将 `W`/`R`/`Rev` 并发上限统一放开至 6 片（受总活跃上限 ≤6 仲裁）；`full.md` 将 `review.md` 归位至 `reviewer` 子代理并去重 `triage`/`engineering`/`workspace`/`environment`/`design` 跨文件重复规则；同步收紧体量与场景闭包棘轮。
- **测试**（`scripts/test_install.py`）：运行时文件集契约改以 `references/triage.md` 校验。
- **验证**：`bash scripts/check.sh` 全项通过（§10 pytest **1190 项**）。
- **版本串**：2.41.0 同步 `easydev/SKILL.md` 的 `metadata.version`、根 `README.md` 技能表与本段。

## 2.40.2 更新说明（2026-12-19）

修复命令守卫安全边界并收敛重复测试；按小版本升级：EasyDev 2.40.1→2.40.2（Easyagy 运行时未变，不升版）。规则正文未变，规则总账上限维持 55200 B、`SKILL.md` 体量上限 4000 B 与各场景闭包棘轮均不扩容。

- **守卫修复**（`agent-hooks/check_command.py`）：`.env` 系列文件与行内字面量匹配改为大小写不敏感；网络命令超时参数要求为正的有限数值（`ping -c` 仅接受正整数），拒绝 0、负数、`nan` 与非数字；补充 `docker rmi -f/--force`、`pulumi destroy`、`aws s3 rm --recursive`、`git worktree` 全局选项前置与 `git commit` 选项解析边界。
- **基准、测试与文档**（`bench/`、`scripts/test_install.py`、`easyagy/tests/`、`easydev/README.md`、`easydev/references/easyagy.md`）：基准隐藏检查改用临时空 `pytest.ini`；参数化合并守卫、安装、easyagy 与 bench 测试矩阵；修正 Antigravity hook 配置说明（移除已不存在的 `--host`）与 easyagy 模型档位后缀（补 `-none`）。
- **验证**：`bash scripts/check.sh` 全项通过（§10 pytest **1190 项**）。
- **版本串**：2.40.2 同步 `easydev/SKILL.md` 的 `metadata.version`、根 `README.md` 技能表与本段。

## 2.40.1 更新说明（2026-12-19）

对门禁、守卫、easyagy、账本与测试做一轮行为保持的瘦身重构与文档收口；按小版本升级：EasyDev 2.40.0→2.40.1，Easyagy 0.7.1→0.7.2。规则正文未变，规则总账上限维持 55200 B（实测 54914 B）、`SKILL.md` 体量上限 4000 B 与各场景闭包棘轮均不扩容。

- **门禁收敛**（`scripts/check.sh`、`scripts/check_repo.py`）：原内联 shell/Python 静态检查迁入 `scripts/check_repo.py` 单一脚本，保留技能体量与版本一致性、全仓 Markdown 链接与锚点、README bash 块、模型内联示例、Python 3.9 静态检查、清单与许可、红线与预算棘轮等全部检查；`check.sh` 保留行尾空白、`-I -S` 导入、`AGENTS.md` 合成 diff、测试套件登记与 `pytest` 调度。测试文件登记收口为单源校验。
- **守卫与 easyagy 瘦身**（`agent-hooks/check_command.py`、`easyagy/scripts/agy_run.py`、`easyagy/assets/common-prompt.md`）：合并命令扫描、转义解码与审计脱敏辅助函数并保持判定行为；easyagy 抽出共享提示词片段 `assets/common-prompt.md` 供 design/review 模板注入，统一 `--model`/`--resume-conversation` 参数校验与 warning 分类统计，退出码与输出契约不变。
- **账本、测试与文档**（`easydev/scripts/ledger.py`、`scripts/install.py`、`bench/run_bench.py` 及各测试）：`extend` 事件 `note` 改为确定性排序 JSON；压缩重复样板并将守卫/easyagy 用例参数化为矩阵；`easydev/CHANGELOG.md` 历史条目归档为里程碑表，`easyagy/README.md` 去除陈旧变更段。
- **验证**：`bash scripts/check.sh` 全项通过（§10 pytest **1207 项**）。
- **版本串**：2.40.1 同步 `easydev/SKILL.md` 的 `metadata.version`、根 `README.md` 技能表与本段；Easyagy 0.7.2 同步 `easyagy/SKILL.md`、`easyagy/README.md` 与根 `README.md`。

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

## 历史版本归档（0.1.0 – 2.34.0）

完整逐版本变更记录见 `git log`；以下为各阶段核心演进里程碑：

| 版本区间 | 核心演进 |
| --- | --- |
| `2.30.0 – 2.34.0` | 引入 `easyagy` 只读设计/审查技能、`easyresearch` 并行调研技能与 `scripts/models.py` 跨供应商模型配置；拆分 `easydev/references/` 冷热按需加载并建立场景闭包字节棘轮。 |
| `2.20.0 – 2.29.0` | 建立三宿主（DSH / Antigravity / OpenCode）统一安装器 `scripts/install.py` 与 `sync-manifest.json`；补齐 `agent-hooks/check_command.py` 静态命令守卫与 `codebase_map.py`。 |
| `2.0.0 – 2.19.0` | 确立 `quick / normal / full / gate` 分流模型、并行子代理角色切片（`developer` / `reviewer` / `designer`）、账本预算脚本 `ledger.py` 与离线行为基准 `bench/`。 |
| `0.1.0 – 1.x` | 初始 `AGENTS.md` 常驻规则、单文件 `easydev/SKILL.md` 工作流与基础自动化门禁 `scripts/check.sh`。 |
