# 维护材料总览

`tests/` 仅用于维护 EasyDev 相关脚本门禁，不随技能运行时安装，均不消耗模型调用。

## 运行

在仓库根目录执行：

```bash
# 版本提取门禁（PyYAML）
bash easydev/tests/cases/version-gate/run.sh

# 模型配置 schema、来源优先级与 windows 键拒绝
bash easydev/tests/cases/models-config/run.sh
```

## 目录结构

```text
tests/
├── README.md                 # 维护材料总览
└── cases/
    ├── README.md             # 用例索引
    ├── version-gate/         # SKILL.md 版本提取门禁
    └── models-config/        # scripts/models.py 配置解析与 schema 校验
```

其余仓库级门禁（格式、版本一致性、链接与锚点、清单与生成规则一致性、规则总量棘轮、`ledger` / `install` / `bench` / hook 的 pytest 与安装冒烟测试）由根目录 `bash scripts/check.sh` 与 `bash scripts/smoke-install.sh` 覆盖。版本历史见 [CHANGELOG](../CHANGELOG.md)。
