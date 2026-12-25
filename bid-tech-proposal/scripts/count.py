#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""投标技术方案 字数 / 图数 / 表数 / 估算页数 统计。

用法:
    python count.py <文件或目录> [...]
    python count.py 03_正文/第01章_需求分析.md
    python count.py 03_正文/
    python count.py 03_正文/ --json

口径（默认排版：A4、宋体小四、1.5 倍行距、上下 2.54cm、左右 2.5cm）:
    字数     = 中文字符数 + 英文/数字词数（不含标点与 Markdown 符号，近似 Word「字数」；
               已剔除配图标记、[插入表格] 标记、章节完成标记、待确认配图清单等非正文行）
    页数估算 = ceil(字数 / 1100 + 图数 * 0.45 + 表数 * 0.45)
    图数     = [配图X-X： 标记 与 ![图X-X ... 图片 的唯一图号数
    表数     = Markdown 表格块数 + [插入表格X-X： 标记数

参数:
    --chars-per-page N  每页字数，默认 1100
    --figure-pages X    每张图折算页数，默认 0.45
    --table-pages X     每张表折算页数，默认 0.45
    --json              输出 JSON
"""

import argparse
import json
import math
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
WORD_RE = re.compile(r"[A-Za-z0-9]+(?:[.\-][A-Za-z0-9]+)*")
FIG_MARK_RE = re.compile(r"\[配图\s*(\d+)\s*-\s*(\d+)\s*[：:]")
FIG_IMG_RE = re.compile(r"!\[[^\]]*?图\s*(\d+)\s*-\s*(\d+)")
FIG_CAP_RE = re.compile(r"^\s*图\s*(\d+)\s*-\s*(\d+)\s+", re.MULTILINE)
TABLE_MARK_RE = re.compile(r"\[插入表格\s*(\d+)\s*-\s*(\d+)")
TABLE_SEP_RE = re.compile(
    r"^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)+\|?\s*$", re.MULTILINE
)


NON_BODY_PREFIXES = (
    "[配图", "- 图片内容：", "- 图中文字标注：", "- 制图要求：",
    "- 建议插入位置：", "- 图注：", "[插入表格",
    "[本章完成", "[当前累计约", "[剩余约", "[本章约", "[期待用户回复",
    "本章待确认配图", "- [ ] 图",
)


def strip_non_body(text: str) -> str:
    """剔除配图标记、插入表格标记、章节完成标记、待确认配图清单等非正文行。"""
    out = []
    for line in text.splitlines():
        if line.strip().startswith(NON_BODY_PREFIXES):
            continue
        out.append(line)
    return "\n".join(out)


def count_words(text: str) -> int:
    """中文字符逐字计 + 英文/数字按词计；去掉图片路径、URL、Markdown 符号后统计。"""
    t = strip_non_body(text)
    t = re.sub(r"```.*?```", lambda m: m.group(0).replace("`", ""), t, flags=re.S)
    t = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", t)  # 图片保留 alt 文本
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)  # 链接保留文字
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"<[^>]+>", "", t)
    cjk = len(CJK_RE.findall(t))
    words = len(WORD_RE.findall(t))
    return cjk + words


def count_figures(text: str) -> int:
    ids = set()
    for rx in (FIG_MARK_RE, FIG_IMG_RE, FIG_CAP_RE):
        for m in rx.finditer(text):
            ids.add((int(m.group(1)), int(m.group(2))))
    return len(ids)


def count_tables(text: str) -> int:
    blocks = len(TABLE_SEP_RE.findall(text))
    marks = len(TABLE_MARK_RE.findall(text))
    return blocks + marks


def analyze(text: str, chars_per_page: float, figure_pages: float, table_pages: float) -> dict:
    words = count_words(text)
    figs = count_figures(text)
    tabs = count_tables(text)
    pages = 0 if (words == 0 and figs == 0 and tabs == 0) else int(
        math.ceil(words / chars_per_page + figs * figure_pages + tabs * table_pages)
    )
    return {"words": words, "figures": figs, "tables": tabs, "pages": pages}


def collect_files(paths):
    files, notes = [], []
    for p in paths:
        path = Path(p)
        if not path.exists():
            notes.append(f"路径不存在：{p}")
            continue
        if path.is_file():
            files.append(path)
        else:
            mds = sorted(path.rglob("*.md"))
            if any(f.name == "全文.md" for f in mds) and len(mds) > 1:
                mds = [f for f in mds if f.name != "全文.md"]
                notes.append(f"{path} 下检测到 全文.md，已从合计中排除（避免与分章重复统计）")
            files.extend(mds)
    return files, notes


def main():
    ap = argparse.ArgumentParser(description="投标技术方案字数/图表/页数统计")
    ap.add_argument("paths", nargs="+", help="文件或目录")
    ap.add_argument("--chars-per-page", type=float, default=1100)
    ap.add_argument("--figure-pages", type=float, default=0.45)
    ap.add_argument("--table-pages", type=float, default=0.45)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    files, notes = collect_files(a.paths)
    rows, total = [], {"words": 0, "figures": 0, "tables": 0, "pages": 0}
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        r = analyze(text, a.chars_per_page, a.figure_pages, a.table_pages)
        rows.append({"file": str(f), **r})
        for k in total:
            total[k] += r[k]

    if a.json:
        print(json.dumps({"files": rows, "total": total, "notes": notes}, ensure_ascii=False, indent=2))
        return
    for n in notes:
        print(f"[note] {n}")
    for r in rows:
        print(f"{r['file']}  | 字数={r['words']:,} | 图={r['figures']} | 表={r['tables']} | 估算页数={r['pages']}")
    print(
        f"合计: 字数={total['words']:,} | 图={total['figures']} | 表={total['tables']} | 估算页数={total['pages']}"
        f"  (口径: {a.chars_per_page:g}字/页, 图{a.figure_pages:g}页, 表{a.table_pages:g}页)"
    )


if __name__ == "__main__":
    main()
