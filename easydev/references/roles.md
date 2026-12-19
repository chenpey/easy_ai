# 子代理角色

主代理按语义角色派发；子代理只读对应角色文件（共同边界已写入各角色文件）。

| 语义角色 | 文件 |
| --- | --- |
| developer | [role-dev.md](role-dev.md) |
| reviewer | [role-review.md](role-review.md) |
| designer | [role-design.md](role-design.md) |

派独立角色按 [宿主路由](environment.md#分派与生效核对) 新开上下文；`subagent_fork` 继承当前上下文，只算隔离受限，不得冒称完整独立审查。角色模型与派发按 [模型配置](environment.md#模型配置)；`model` 为 `easyagy/<模型族>` 的 `reviewer`/`designer` 走 [easyagy 只读驱动](easyagy.md)（`developer` 不可用，`R` 不接）。写片的写集与轻量隔离约束见 [并行执行](parallel.md#并行执行)。
