# easyagy 只读驱动

只读 model 用 `easyagy/<模型族>`（如 `easyagy/gemini-4-neon`，不带 `-none/-low/-medium/-high/-xhigh/-max` 后缀）：`agy models` 的 `族-档` 是组合名，核后去 `easyagy/` 传 `--model`。档位写 `reasoning_effort`，映 `--effort`：inherit 不传，off→none，minimal→low（注明），其余同名。reviewer→`--mode review`，designer→`--mode design`。同 cwd 串行。

runner 依次找 `<easydev 根>/../easyagy/scripts/agy_run.py`、`~/.agents/skills/easyagy/scripts/agy_run.py`，未找到按 [降级](workspace.md#能力降级与审查包) 报受阻。执行/权限/判据/退出码与红线见 [easyagy SKILL](../../easyagy/SKILL.md)；重试见 [分派](environment.md#分派与生效核对)。

design 按字段名分节落 design.md（全顶层字段，首行 `版本: vN｜冻结时间: <时间>`）；brief 覆必填节，缺节不代写，按重试口径处置（仍缺报受阻）。review 映射：verdict→结论，findings→确定发现（`category: "simplification"`→`[建议]`，免 P 级），unknowns→待验证风险，coverage→覆盖账；brief 要求 coverage 含「未改使用方」「发现方式」，精简项同此，末行 `精简：约可净减 N 行` 据此汇总（无则 0）；主代理只落盘不改写。终审二阶段新起 review，brief 附一阶段摘要/清单/修复 diff，披露“独立续审实例”，合 1 轮，与施工复审同遵 [review.md](review.md#终审两阶段)；设计复审（`d≥2`）brief 附修订摘要与上轮必关项，遵 [design.md](design.md#设计审查与建议通道)。涉密/禁外发仓禁配 easyagy/*（search_web 不可关；brief 进 argv）。
