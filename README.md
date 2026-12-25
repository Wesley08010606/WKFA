# WKFA

WKFA 技能仓库。

## 包含内容

### `bid-tech-proposal/`

信息化项目投标文件「技术方案」部分编制 skill：按 S1–S10 状态机推进，从招标文件解析、需求与评分项梳理、三级目录（以招标文件列明的方案骨架为强制骨架），到逐章写作、配图、全文落盘与最终验收。

目录结构：

```
WKFA/
├── README.md
└── bid-tech-proposal/
    ├── SKILL.md
    ├── references/   # 解析、目录、写作、配图、验收等模板与规范
    └── scripts/      # count.py（字数/图表/页数统计）、lint.py（正文体检）
```

使用方式：将 `bid-tech-proposal` 目录复制到本机 skills 目录即可；脚本仅依赖 Python 3 标准库。
