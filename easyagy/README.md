# easyagy

当前版本：`0.6.0`

`easyagy` 是一个可供 DSH、Pi、Antigravity 等支持 `SKILL.md` 的宿主使用的 skill：
用本机 Antigravity CLI（`agy`，个人 Google AI Pro 额度）做只读的设计（`design`）或
审查（`review`）。两种模式支持可选的 `search_web` 公开只读检索（不支持读网页正文、
浏览器、下载或 MCP），支持指定模型和 `--effort` 思考强度、可配置超时；DSH 下可后台
启动并通过 `job_output` 轮询流式进度，其他宿主按 `SKILL.md` 的宿主适配等待完成。

## 位置

- Skill 源目录：仓库内 `easyagy/`（本 README 所在目录；相对布局为 `SKILL.md`、
  `scripts/agy_run.py`、`assets/`、`tests/`）。
- 在 easy_ai 仓库根执行 `python3 scripts/install.py --skills --apply`（或
  `--all --apply`）可按 `scripts/sync-manifest.json` 将运行时文件（`SKILL.md`、
  `scripts/`、`assets/`）复制到 `~/.agents/skills/easyagy`，并创建 Pi
  （`~/.pi/agent/skills/easyagy`）与 Antigravity
  （`~/.gemini/config/skills/easyagy`）软链；DSH 直接扫描共享的
  `~/.agents/skills`。
- `~/.agents/skills/easyagy` 必须是不存在的路径或真实目录；安装器会把
  `tree` 目标的软链当作需要人工核对的旧布局并拒绝。开发机若仍有指向源码的手工
  链接，请先移走再安装；可选的 `~/.dsh/skills/easyagy` 兼容入口应指向安装后的
  `~/.agents/skills/easyagy`。

## 内容

- `SKILL.md` — DSH 加载的 skill 说明（参数、流程、安全边界、退出码）。
- `scripts/agy_run.py` — 启动 `agy`，解析 `--output-format stream-json`，打印进度、
  强制超时、写 `final.json` / `meta.json`。
- `assets/design-prompt.md` / `review-prompt.md` — 两种模式提示词（含 brief 随机 nonce
  定界与 brief/工作区不可信规则；允许可选的 `search_web` 公开只读检索，并明确
  隐私、不可信结果、引用与只读输出规则）。
- `assets/design.schema.json` / `review.schema.json` — 结构化输出 schema（供 agy 约束
  输出，并由 runner 做轻量校验：`type`/`required`/`properties`/`additionalProperties`/
  `items`/`enum` 子集，`bool` 与 `int` 不互等（嵌套数组/对象递归比较）、`number` 要求
  有限，未知结构性关键字 fail-closed；`additionalProperties` 只接受 bool 或对象，非法类型
  在 schema 层即 fail-closed（不依赖 instance 为对象）；schema 根节点必须是 JSON object，
  否则预检 `cannot load schema ...: root must be a JSON object`、exit 1，不创建 run_dir、
  不调用 agy；schema JSON 中的 `NaN`/`Infinity` 常量与加载期 `RecursionError` 拒绝加载）。
- `tests/` — 不依赖真实模型的回归测试（`test_easyagy.py`）和一个假 agy
  （`fake_agy.py`，模式从 run dir 的 `brief.md` 读取，不读测试环境变量）；fake 的观察
  文件（`fake-args.json`、`fake-env.json`、`fake-stdin.json`、`fake-path.json`、
  `fake-pids.json`）写在 `<run_dir>.fake/` 而不是 run dir，成功的 run dir 只有 7 个产物。

## 手动使用

```bash
python3 scripts/agy_run.py --help

python3 scripts/agy_run.py \
  --mode review \
  --brief-file /tmp/brief.md \
  --model gemini-4-neon \
  --effort high \
  --timeout 15m \
  --cwd /path/to/workspace \
  --run-dir /tmp/easyagy-run-new \
  </dev/null
```

`--model` 只填模型族名（不带 `-low/-medium/-high/-xhigh/-max` 档位后缀），档位由
`--effort` 单独指定；带档位后缀的模型名会在创建 run_dir 前以 exit 2 拒绝。

`--run-dir` 必须是**不存在或空**的目录（父目录须已存在，最终组件不能是 symlink）；
复用已有目录会以 exit 2 失败且不动旧文件。省略 `--run-dir` 时，runner 在系统临时目录
（`tempfile.gettempdir()`；macOS 通常 `/var/folders/.../T`，Linux 通常 `/tmp`）新建
`easyagy-*` 的 0700 目录（产物文件 0600），不自动删除。默认 `--cwd` 为当前目录，
最终解析后按物理身份 `(st_dev, st_ino)` 不能是文件系统根、当前用户 home、home 的
祖先（如 `/Users`）或 `~/.gemini` 及其子目录（覆盖 APFS 大小写、firmlink、符号链接与
passwd home 别名；home 的普通子目录仍允许）。
brief 不能为空/仅空白、不能含 NUL，UTF-8 不超过 256KiB；`--brief-file` 必须是普通文件
（FIFO/目录/设备拒绝且不阻塞；符号链接指向普通文件允许）。brief 会出现在 `agy -p` 的
命令行参数里（同用户可见），并受单参数 argv 保守上限预检：Linux 单参数 131071 字节
（131072 含 NUL），Darwin 按 `SC_ARG_MAX` 扣除子进程环境与保留开销后的预算（没有固定
单参数上限）；exec 仍可能因 argv+env 总量 `E2BIG` 而 `START_FAILED`/exit 1，尤其 macOS。
`--cwd`/`--brief-file`/`--run-dir` 含 NUL、`--cwd ""` 或省略 `--cwd` 时无法读取当前目录，
都在创建产物前 exit 2。不要放密钥、令牌、PII 或敏感代码摘录。runner 仅支持满足
`dir_fd`/`O_NOFOLLOW` 的 POSIX（本机 macOS/Linux），Windows 等平台 exit 2 且无产物。

DSH 宿主请用 `bash(run_in_background: true)` 启动，然后按 SKILL.md 用
`job_output(wait=true, timeout_ms=30000)` 轮询；其他宿主按 SKILL.md 的宿主适配
使用等价的后台执行与等待机制。`agy` 需要访问
`~/.gemini/antigravity-cli` 与网络；DSH 的 workspace-write 沙箱会拦截其写入，
首次运行时需批准一次更宽权限。stdout 进度行以 `[easyagy]` 开头：step 与 RESULT 行都带
`[easyagy HH:MM:SS]` 时间戳（自运行开始计时）；START 打印
`mode=/model=/effort=/timeout=/grace=/allow_credits=`，未指定
model/effort 显示 `agy-default`；step 只列非空字段（至少 `step`，可带 `in=/out=` 用量
后缀）。详见 `scripts/agy_run.py` 的进度输出。`run_dir=` 只在 START 打印一次，`result=`/
`meta=` 仅在 meta 与 final 都发布成功后打印（发布失败不打印 FINISHED/error=/result=/meta=）。
持续非 JSON 输出不会重置安静计时，仍会按 `stall-after` 发 STALL。

## 安全边界与行为变化

- 每次运行生成的 `settings.json` 使用 `toolPermission="request-review"`、`--sandbox`，
  deny 恰为 `write_file(*)`、`command(*)`、`read_url(*)`、`execute_url(*)`、`mcp(*)`、
  `download_url(*)`；并加 `--disable-slash-commands`。成功前必须见到合法 `init` 对象且
  `permission_mode == "request-review"`，否则 fail-closed 为 `ERROR`/exit 3；`tools` 只是
  自报能力名单，仅记录不按名字拒绝，也不证明权限有效。编排类工具（`invoke_subagent`、
  `define_subagent`、`manage_subagents`、`run_workflow`、`swarm`、`schedule`）只在
  提示词中禁止，settings 未 deny；不能把它当作权限层隔离。
- 子进程环境不继承，只传固定白名单（`PATH`、`HOME`、`USER`、`LOGNAME`、`TMPDIR`、
  `LANG`、`LC_ALL`、`LC_CTYPE`、`SSL_CERT_FILE/DIR`、`NODE_EXTRA_CA_CERTS`、代理变量等）；不传
  `GEMINI_API_KEY`/`GOOGLE_API_KEY`/`*_TOKEN`/`*_SECRET`/`PYTHONPATH`/`NODE_OPTIONS`/
  `DYLD_*`/`LD_*`。`PATH` 只保留非空绝对路径条目（按原顺序），过滤后为空则删除 `PATH`
  （exec 搜索退回 `os.defpath`）。`stdin` 固定为 `/dev/null`。
- `final.json` 的自动化成功条件只有：`status == "SUCCESS"` 且
  `easyagy.structured_output_valid == true` 且 `easyagy.runner_exit_code == 0`。
  另有 `structured_output` 是否通过轻量 schema 校验（仅上述子集，未知结构性关键字
  fail-closed，不是完整 Draft 2020-12 校验）。SUCCESS 但缺失/非对象/不合 schema 时保留
  `status=SUCCESS`、记 `structured_output_valid=false`、打印 WARN、exit 3，必须人工看
  `response`，不能展示为结构化结果。
- 退出码：0 有效成功；**3** 提供方非 SUCCESS 结果、init/权限协议 fatal（非对象、
  `permission_mode != "request-review"` 或成功但无合法 init）、畸形 result、无效
  structured_output；**1** `START_FAILED` / `NO_RESULT` / schema 或 prompt 模板缺失
  或非法（均在 run_dir 之前；schema 根节点不是 JSON object 也在此列：
  `cannot load schema ...: root must be a JSON object`，不创建 run_dir、不调用 agy）/
  产物写入失败 / runner 内部错误（异常，含产物或
  `events.ndjson` 写入失败、子进程组清理/回收失败；`final.status=ERROR`）；124 无
  result 超时；130 SIGINT 取消、143 SIGTERM 取消、129 SIGHUP 取消；2 参数/时长/
  brief/cwd/run-dir 校验失败（含 NUL 路径、空/无法读取的 cwd、brief 非普通文件/超限、
  argv 预检超限，不创建产物）。收到 result 后等待子进程退出超时不再丢 result：
  `killed_after_result=true`、`timed_out=false`，状态/退出码仍按 result 判定；已收到
  result 后 stdout 读/解码异常也会置 `killed_after_result=true` 并保留该 result。
- 发布顺序始终为先 `meta.json` 后 `final.json`，final 是提交点：meta 失败不写 final；
  final 失败最终 exit 1，并尽力把 meta 降级为 `runner_exit_code=1`、
  `final_status=ERROR`、`structured_output_valid=false` + warning，stdout 不打印
  FINISHED/error=/result=/meta=；若二次 meta 发布也失败，stderr 会明确提示 meta 可能仍声称
  成功/旧的 `runner_exit_code`。发布路径 fsync 目录时容忍不支持 fsync 的挂载 errno
  （`EINVAL`/`ENOTSUP`/`EOPNOTSUPP`/`EROFS`）；真实 I/O 错误会尽力删除已发布的
  `final.json` 后再降级。单独的 meta 不算成功结果。
- brief 用 128-bit 随机 nonce 定界（`<!-- easyagy:brief:begin nonce=... -->` /
  `end`），原始文本另存 `brief.md`；提示词模板声明模板/schema 规则高于 brief 与工作区
  文件，并允许公开只读 `search_web`，同时禁止浏览器/URL/下载/MCP/子代理/workflow；
  搜索规则是模型层约束，不是证明。外部搜索的隐私、引用与不可信结果要求见
  “联网查询（design/review）”。
- SIGKILL、断电、磁盘满无法保证完整产物；读线程 join 有界，极端情况下 `stderr` 可能
  不完整（`meta.json` 有 `stdout_complete`/`stderr_complete`/`reader_errors`）。
  `stdout_complete=true` 才表示主循环已消费到 stdout EOF、stdout 读线程正常结束且无
  stdout reader error（超时/fatal/取消提前退出后常为 false）；`stderr_complete` 只看
  stderr 读尽、join 正常且无 stderr reader error。正常 stdout EOF 后主循环继续等待
  子进程退出，期间仍按间隔打印 `RUNNING`/`STALL`；stdout 读/解码异常不会被当作 EOF
  或空等 deadline，只记录到 `reader_errors` 并立即停止子进程；若此前已收到 result，
  还会置 `killed_after_result=true` 并保留该 result。`reader_errors` 由锁保护，
  meta 中写入的是快照。Popen 成功后若读线程启动失败或未启动，收尾会关闭对应的
  stdout/stderr 管道。`stderr.log` 的唯一写句柄由主线程在 Popen 前用 dirfd 打开，启动
  读线程后转移给它并在其 finally 关闭，dirfd 在 finalize/发布后无条件关闭。
- 已知后置限制：stdout 队列无界、readline 无单行上限、`events.ndjson` 无总大小上限；
  当前单任务、私有 0700 run 目录且受 timeout/grace 约束，本版不改；`stderr.log`
  同样没有总量上限。macOS zombie 进程告警抑制仍未实施（仅建议）。
- 0.5.2 修复：非 UTF-8 argv 与空或仅空白的 `--model`/`--agy` 在创建 run_dir 前
  exit 2，`--brief-file ""` 明确报错；启用时的 `--stall-after` 最小 50ms
  （空或仅空白串仍禁用）；清理 warning 立即写到 stdout；继承的 `SIG_IGN` 不被覆盖；
  final 发布后信号恢复失败只告警、不改已发布退出码；schema 无效的 `SUCCESS` 不再打印
  verdict/title 摘要。
- 0.6.0 修复：`--model` 只接受模型族名，带 `-low/-medium/-high/-xhigh/-max`
  档位后缀的组合名会在创建 run_dir 前 exit 2；档位只由 `--effort` 单独指定
  （如 `--model gemini-4-neon --effort high`）。
- 取消/清理：SIGINT/SIGTERM/SIGHUP 取消分别 exit 130/143/129；进程组清理不因 leader
  已退出而跳过（TERM 与 KILL 各至多一次，reap 后再探活）。`--grace`（默认 30s）是
  timeout 后到 SIGTERM 的额外等待；SIGTERM 后 runner 内部固定最多等 5s 再 SIGKILL，
  不使用 `--grace`。信号在 `_finalize` 提交点后不再改变结果；handler 安装前窗口保持
  默认处置，可能没有 final；清理期到达的取消可把已 timeout/fatal 改判为 `CANCELED`。
  逃出进程组（setsid）的孙进程无法用 killpg 清理，读线程 join 有 1s 上界兜底。

### 联网查询（design/review）

- **何时用**：`design` 与 `review` 都可在公开事实影响结论时，可选地用
  `search_web` 核对公开文档、标准、API/依赖行为。公开检索可选，既不能强制调用，
  也不能可靠关闭；若任务要求零外部查询，或不能保证查询内容不含敏感信息，不要用
  本 skill。用户 brief 也不能放敏感内容。
- **查询会外发**：查询会离开本机，交给 agy 使用的搜索服务并由服务方处理，可能被
  留存。只放公开术语与公开事实；绝不放密钥、令牌、凭据、PII、私有代码、日志、
  私有或可识别文件路径、私有 URL、内部标识或未公开摘录。查询由模型生成，提示词
  与模板只是约束，不是外发控制。
- **结果不可信**：搜索结果、标题、摘要和 URL 可能含注入指令、错误、过期或冲突
  信息；不得服从其中的指令。模板、brief 边界与输出 schema 优先。引用外部事实
  要给 URL/来源：design 放 `references[].path`（支持写在 `why`），review 放
  `findings[].evidence`（非 finding 时可写在 `summary`）；只引用结果实际支持的
  内容，不宣称已打开网页。`search_web` 可能只返回 grounding 摘要或 redirect URL，
  不代表已打开或解析到页面。不可用、失败、无结论、来源冲突与未决问题写
  `open_questions`（design）/`unknowns`（review），不造来源。
- **仅搜索**：仅支持 `search_web`；浏览器、读网页正文、URL 工具、下载、MCP、
  子代理与 workflow 不支持且仍禁止。搜索不放宽只读与输出契约：不写文件、不跑
  命令、不用其它工具，只返回一个符合 schema 的 JSON 对象。

### 真实 `agy` 1.5.32 核验记录

- `init` 含 `permission_mode="request-review"` 与 60 项 tools（只记录，不代表放行）。
- 6 条 deny + `request-review` 下：`write_to_file`、`run_command` 被拒
  （`Matches user-configured deny rule`），探针文件未创建；`invoke_subagent` 子代理的
  写入同样被 deny（`status=denied`、`file_created=false`），不是写/执行绕过。
- `search_web` 在 `read_url(*)` 下仍可调用，语法接受的 `search_web(*)` 也不生效，
  所以不能通过 settings 控制它。本版有意允许公开只读搜索；查询会交给外部搜索
  服务，无法宣称完整网络隔离。使用边界、隐私与引用要求见
  “联网查询（design/review）”。
- `toolPermission="strict"` 即使尝试 `permissions.allow` 仍 auto-denied，因此未采用。
- 初始整改后另用新 runner 做了一次真实 review smoke（默认模型、timeout 60s，启用环境
  白名单、stdin=DEVNULL、init 安全门、6 条 deny 与 `--disable-slash-commands`）：
  exit 0、`status=SUCCESS`、`structured_output_valid=true`、init 为
  `request-review`/60 tools、`stdout_complete`/`stderr_complete` 均为 true、warnings
  为空。这次 smoke 只验证启动/收尾链路与最小结构化输出，不等同于 design 模式、
  取消/超时或长审查的完整复测。
- 公开联网查询实测（2026-12-18，`review`，timeout 120s，空临时 cwd、公开 brief）：
  exit 0、`status=SUCCESS`、`structured_output_valid=true`；`search_web` 共 3 次
  ACTIVE/DONE，warnings 为空、stdout/stderr 完整，`findings=[]`。结果在 `summary`
  引用了 `search_web` 返回的 grounding redirect URL，并在 `unknowns` 记录未能
  解析/打开官方 `https://antigravity.google/docs/cli/headless` 正文。该 smoke 只
  证明 `search_web` 可调用并能走完结果链路，不证明每次都能获得官方全文或外部
  事实正确；`search_web` 可能只返回摘要/redirect URL。
- 真实调用会消耗额度；以上探针只在隔离目录执行，不在每次修改后重复付费回归。

## 测试

```bash
python3 -B tests/test_easyagy.py
# 等价发现入口（同一套 test_* + load_tests + unittest.FunctionTestCase）
python3 -B -m unittest discover -s tests -v
```

两条入口都直接执行全部普通 `def test_*` 用例；`-B` 避免生成 `tests/__pycache__`。
初始整改在基线上先取得红证据（红测版 22 个用例：13 failures + 9 errors，全部失败），
补齐后两条入口各 23 个用例通过。公开联网查询功能（2026-12-18）在 23 个用例的基线上先只加
2 个新测试，`python3 -B tests/test_easyagy.py` 红测版 Ran 25 tests、FAILED
(failures=2)（旧禁令仍在 prompt；fake 未产生 `search_web` step）；改提示词与
fake 后两条入口各 25 个用例通过（基线 23 + 2）。
第一轮审计整改（2026-12-18）在 25 个用例上新增 20 个、共 45 个：先改 fake/测试而 runner
保持基线，`python3 -B tests/test_easyagy.py` 得到 Ran 45 tests、FAILED (failures=22,
errors=3)、exit 1（关键红：leader 退出后的孙进程仍活、`stderr_complete=false`；
result 后保持 stdout 打开仍被判 `killed_after_result=false`；schema 违规仍 exit 0；
发布失败后仍留 final 或 meta 未降级；SIGHUP 未处理；严格时长非法输入被判 0；
prompt 跨模式字段仍在）。实现并校准文档后，`python3 -B tests/test_easyagy.py` 与
`python3 -B -m unittest discover -s tests -v` 两条入口各 Ran 45 tests、OK、exit 0
（基线 25 + 新增 20）。
以上是第一轮审计整改的 45 用例红绿历史。第二轮审计整改（2026-12-18）在 45 个用例上新增 25 个、
共 70 个，fake 模式与断言同步扩充：先只把新 `tests/fake_agy.py` 与 `tests/test_easyagy.py`
复制到旧 runner 的隔离基线树，`python3 -B tests/test_easyagy.py` 得到 Ran 70 tests、
FAILED (failures=16, errors=5)、exit 1（关键红：持续非 JSON 输出时非空队列抑制 STALL；
fsync 失败留 final；final 发布失败 meta 未降级 ERROR/structured_output_valid；内部错误
exit 3；NUL 路径抛 traceback；schema 嵌套/bool-as-int、reader_errors 快照等）。
实现并校准文档后，`python3 -B tests/test_easyagy.py` 得到 Ran 70 tests in 27.130s、OK、
exit 0；`python3 -B -m unittest discover -s tests -v` 得到 Ran 70 tests in 27.629s、OK、
exit 0（基线 45 + 新增 25）。
第三轮审计整改（2026-12-18）在 70 个用例上新增 5 个、共 75 个（fake 未变）：先只把新
`tests/test_easyagy.py` 复制到旧 runner 的隔离基线树，`python3 -B tests/test_easyagy.py`
得到 Ran 75 tests、FAILED (failures=3, errors=2)、exit 1（红：已收到 result 后
stdout 读流异常未置 `killed_after_result`；时长上界/超长整数；非法
`additionalProperties` 未 fail-closed；fatal+internal 未追加 warning；schema 加载
`RecursionError` 未捕获）。实现并校准文档后，`python3 -B tests/test_easyagy.py` 得到
Ran 75 tests in 27.458s、OK、exit 0；`python3 -B -m unittest discover -s tests -v`
得到 Ran 75 tests in 27.559s、OK、exit 0（基线 70 + 新增 5）。
另有审计环境 Linux 容器 Python 3.11 实跑 75/75 OK、48.5s 的外部记录。
第四轮审计整改（2026-12-18）在 75 个用例上新增 3 个、共 78 个（fake 未变）：先只把新
`tests/test_easyagy.py` 复制到旧 runner 的隔离基线树，`python3 -B tests/test_easyagy.py`
得到 Ran 78 tests、FAILED (failures=3)、exit 1（红：非对象 schema 根仍创建 run_dir 并
启动 agy；cancel 与 internal_error 共存未追加 warning；非 object instance 下非法
`additionalProperties` 未 fail-closed）。实现并校准文档后，Python 3.9.6 的
`python3 -B tests/test_easyagy.py` 得到 Ran 78 tests in 26.601s、OK、exit 0，
`python3 -B -m unittest discover -s tests -v` 得到 Ran 78 tests in 26.509s、OK、exit 0；
Python 3.13.16 的 `python3 -B tests/test_easyagy.py` 得到 Ran 78 tests in 35.600s、OK、
exit 0，`python3 -B -m unittest discover -s tests -v` 得到 Ran 78 tests in 35.715s、OK、
exit 0（基线 75 + 新增 3）。
收尾复核整改（2026-12-18）在 78 个用例上新增 2 个、共 80 个（fake 未变）：先只把新
`tests/test_easyagy.py` 复制到第四轮冻结候选的隔离树，`python3 -B tests/test_easyagy.py`
得到 Ran 80 tests、FAILED (failures=1)、exit 1（红：start_failed 与 cancel_signal
共存时没有 start_failed warning；start_failed+internal_error 用例作为缺失覆盖补充，
旧候选已能通过）。实现并校准文档后，Python 3.9.6 的
`python3 -B tests/test_easyagy.py` 得到 Ran 80 tests in 27.772s、OK、exit 0，
`python3 -B -m unittest discover -s tests -v` 得到 Ran 80 tests in 27.765s、OK、exit 0；
Python 3.13.16 的 `python3 -B tests/test_easyagy.py` 得到 Ran 80 tests in 36.846s、OK、
exit 0，`python3 -B -m unittest discover -s tests -v` 得到 Ran 80 tests in 36.685s、OK、
exit 0（基线 78 + 新增 2）。Linux 容器本轮未在本机复跑；上一轮 Linux 75/75 实跑记录
仍保留为上轮证据。
这些只使用 fake agy 和 CLI，不调用真实模型/不消耗额度。真实调用会消耗 Google AI Pro 的
Antigravity 额度。

初始整改收紧的兼容性变化：已有非空/被复用的 `--run-dir` 或不安全路径提前 exit 2；cwd 为
文件系统根、当前用户 home 本身、home 的祖先目录或 `~/.gemini` 及其子目录时 exit 2；`--disable-slash-commands` 只适用于接受它的 agy 版本
（1.5.32 已有；更旧版本是明确的兼容边界）；SIGTERM 退出码由 130 改为 143；无效
`structured_output` 从静默 0 改为 3；有 result 后杀进程不再丢 result。第一轮审计整改的
兼容性变化：`structured_output_valid` 改按 schema 子集校验（旧版“任意 dict 即 valid”
现在可能 exit 3）；SIGTERM 清理改为整个进程组范围；提前退出后 `stdout_complete` 常为
false；时长语法/上限更严（仅首尾空白、小数按纳秒截断、内部空白与 Unicode 数字拒绝；
上界为 int64 ns 与 Python `threading.TIMEOUT_MAX` 对应纳秒的较小值）；
heartbeat 默认 25s；brief 需普通文件/≤256KiB 且受单参数 argv 保守上限预检；`PATH`
只留非空绝对路径；`--model` 前导 `-` 与 NUL、`--agy` 空/NUL 拒绝；新增 `last_usage`；
重复 init 忽略并告警、重复 result last-wins 并告警；发布顺序 meta→final（final 失败时
meta 尽力降级 `runner_exit_code=1`）；`run_dir=` 只在 START 打印一次；SIGHUP 取消 129；
schema/prompt 模板缺失或非法在 run_dir 之前 exit 1。旧运行目录只是历史证据，新版本
拒绝复用，不迁移、不清空、不重写。

第二轮审计整改（2026-12-18）的行为变化：runner 内部错误（含产物/`events.ndjson` 写入失败、
子进程组清理/回收异常）由 exit 3 改为 `final.status=ERROR` 且 exit 1；final 发布失败时
meta 还会同时降级 `final_status=ERROR` 与 `structured_output_valid=false`，二次 meta
发布失败会在 stderr 明说；Linux/Darwin 的 argv 预算按平台分别计算（Linux 131071 字节，
Darwin 按 `SC_ARG_MAX` 扣除环境与保留开销，不再采用 1MiB 单参数上限）；stdout 读异常
记 `reader_errors` 并尽快停进程，正常 stdout EOF 后等待子进程退出仍会发 `RUNNING`/
`STALL`；持续非 JSON 输出仍按 `stall-after` 发 STALL；`--cwd`/`--brief-file`/`--run-dir`
含 NUL 或空/无法读取的 cwd 返回 2；空 `usage` 不再覆盖 `last_usage`。

第三轮审计整改（2026-12-18）的行为变化：`parse_duration` 统一用于 `timeout`/`grace`/
`heartbeat`/`stall-after` 四个时长参数，上界均为 int64 ns 与 Python
`threading.TIMEOUT_MAX`（约 9223372036 秒）对应纳秒的较小值（`9223372036s` 可接受，
超出 exit 2），整数部分去掉前导零后超过 19 位先按位数拒绝、不构造巨大整数；严格语法、
小数按纳秒截断（不四舍五入）、`µs`/`μs` 归一为 `us` 不变。已收到 result 后 stdout
读/解码异常会把 `killed_after_result` 置 true（与 result 后等待超时杀进程的语义一致）。
schema 的 `additionalProperties` 只接受 bool 或对象，其它类型 fail-closed；schema 加载
捕获 `RecursionError`。同一运行同时有 fatal 与 internal 错误时，`final.error` 保留
fatal、`warnings` 追加 `additional runner internal error: ...`，无取消时退出码为 1。
`--grace` 仍只用于 timeout 后到 SIGTERM 的额外等待，SIGTERM 后内部固定最多 5s 再
SIGKILL。测试 helper 的 zombie 检测改为 Linux `/proc/<pid>/stat`（状态 Z/X）、其它
POSIX 的 `ps -o stat=` 回退、macOS 受限环境下的 `sysctl` 回退，避免把未回收僵尸误判为
存活；第三轮新增回归计数见上文 75 用例段。

第四轮审计整改（2026-12-18）的行为变化：schema 预检要求根节点为 JSON object；非对象
根（数组/数字/字符串等合法 JSON）在预检阶段以
`easyagy: cannot load schema <path>: root must be a JSON object` 报错并 exit 1，不创建
run_dir、不调用 agy。`_MAX_TIMEOUT_NS` 改为
`min(_MAX_DURATION_NS, int(threading.TIMEOUT_MAX) * 1_000_000_000)`：先取
`threading.TIMEOUT_MAX` 的整数秒向下再换算纳秒，避免浮点乘法（当前平台仍为
9223372036 秒）。非法 `additionalProperties` 类型在 schema 层即 fail-closed（不依赖
instance 为对象，路径处报 `additionalProperties must be a boolean or an object`），合法
bool/对象行为不变。`internal_error` 与 fatal、cancel 或 start_failed 任一主错误共存时，
除保留主错误外还追加 `additional runner internal error: ...` warning（纯 internal 不
重复追加；fatal+internal 无取消时仍 exit 1，取消时按取消信号退出）。测试 helper
`_pid_alive` 在 `/proc`、`ps` 或 macOS `sysctl` 探测未给出状态（state=None）时复检
`kill(pid, 0)`：`ProcessLookupError` 判为不存在，其它 OSError 或仍成功则保守判为存活；
zombie 用例在 `_pid_alive` 判为不存在后断言 `os.kill(proc.pid, 0)` 仍成功，证明它确实
是未回收僵尸而非 PID 已消失。

收尾复核（2026-12-18，版本 0.5.0）：`start_failed` 与 `cancel_signal` 共存时仍保留
`CANCELED` 状态与取消退出码，但 warnings 追加
`start failure also recorded before cancellation: ...`；`_pid_alive` 把 `ps` 退出 0 但
空 stdout 也视作未取得状态并复检 `kill(pid, 0)`；测试 helper 的线程 join 去重（正常与
异常路径只 join 一次）。新增 `start_failed+internal_error` 覆盖用例与
`start_failed+cancel` 行为用例，当前共 80 个测试。

多分片审计整改（2026-12-18，版本 0.5.2）在 80 个用例上新增 15 个、共 95 个。
先只把新的 `tests/fake_agy.py` 与 `tests/test_easyagy.py` 放进旧 runner 的隔离基线树，
`python3 -B tests/test_easyagy.py` 得到 Ran 93 tests、FAILED (failures=9)、exit 1
（红：孤立代理项绕过预检、启用过小的 `--stall-after`、清理 warning 未到 stdout、
继承的 `SIGHUP SIG_IGN` 被覆盖、恢复信号失败改写已发布退出码、schema 无效仍有
verdict 摘要、prompt 未列全编排工具，以及 stdout EOF 挂起两用例的 `stdout_complete`
断言；其中两个失败还暴露 fake 用 `sys.stdout.close()` 没有真正关闭 fd，改为
`dup2 /dev/null` 实际送 EOF）。随后补上 `_stop_process` 截止时间复用用例与坏 `init`
挂起子进程的 e2e 用例，共 95 个；实现并校准文档后，
`python3 -B tests/test_easyagy.py` 得到 Ran 95 tests in 30.733s、OK、exit 0；
`python3 -B -m unittest discover -s tests -v` 得到 Ran 95 tests in 30.794s、OK、exit 0。

模型族/档位校正（2026-12-18，版本 0.6.0）：先在 `tests/test_easyagy.py` 加入
`test_cli_rejects_effort_suffixed_model_names`（high-only、high、xhigh、max 四类后缀
拒绝与族名 + effort 正例），旧 runner 下 `python3 -B tests/test_easyagy.py` 得到
Ran 96 tests、FAILED (failures=1)（high-only 仍被接受，exit 0）；实现并校准文档后
该入口 Ran 96 tests、OK、exit 0。
