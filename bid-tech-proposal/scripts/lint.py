#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""投标技术方案正文体检（lint）。

检查项:
  ERROR  禁用词（赋能/抓手/闭环/多维度/先进的/强大的/一流的/全方位的/深度的）
  ERROR  评分残留词（评分项/分值/权重/满分/得分/评分标准/评分细则/评审因素...）
  WARN   谨慎词（疑似套话：助力/打造/无缝/极致/一站式/领先/无忧/完美...）
  WARN   绝对日期（20XX年X月、X月X日）——正文应使用相对工期
  WARN   标题编号不连续/缺少编号/占位标题（概述、其他、相关说明）
  WARN   图X-X / 表X-X 编号缺号或章节前缀与文件章号不符
  WARN   引用了本章未定义的图/表
  WARN   章节文件缺少 [本章完成： 标记
  INFO   [待补充] 汇总

用法:
    python lint.py <文件或目录> [...] [--strict]
    目录批量检查时自动跳过 01_解析 / 02_目录 / 05_验收 及 解析/索引/目录/验收/清单/自查 类文件。
    --strict 时存在 ERROR 返回退出码 1（默认 0）。
"""

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BANNED = ["赋能", "抓手", "闭环", "多维度", "先进的", "强大的", "一流的", "全方位的", "深度的"]
CAUTIOUS = ["助力", "打造", "无缝", "极致", "一站式", "领先", "无忧", "完美", "亮点", "深受", "新局面", "里程碑式", "先进", "深度集成"]
SCORE_RE = re.compile(
    r"评分项|分值|满分|权重|得分|评分标准|评分细则|加分项|扣分项|高分项|评审因素|占\s*\d+\s*分|以\s*\d+\s*分"
)
DATE_RE = re.compile(r"\d{4}\s*年\s*\d{1,2}\s*月|\d{1,2}\s*月\s*\d{1,2}\s*日")
PLACEHOLDER_TITLES = {"概述", "其他", "相关说明"}
TODO_RE = re.compile(r"\[待补充\]")

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
CHAP_HEAD_RE = re.compile(r"^第\s*(\d+)\s*章")
NUM_HEAD_RE = re.compile(r"^(\d+(?:\.\d+)*)\.?[、]?\s+\S")
FILE_CHAP_RE = re.compile(r"第\s*(\d+)\s*章")

# 图/表定义：marker、已插入图片、题注行
FIG_DEF_RES = [
    re.compile(r"\[配图\s*(\d+)\s*-\s*(\d+)"),
    re.compile(r"!\[[^\]]*?图\s*(\d+)\s*-\s*(\d+)"),
    re.compile(r"^\s*图\s*(\d+)\s*-\s*(\d+)\s+\S"),
]
TAB_DEF_RES = [
    re.compile(r"\[插入表格\s*(\d+)\s*-\s*(\d+)"),
    re.compile(r"^\s*表\s*(\d+)\s*-\s*(\d+)\s+\S"),
]
FIG_REF_RE = re.compile(r"图\s*(\d+)\s*-\s*(\d+)")
TAB_REF_RE = re.compile(r"表\s*(\d+)\s*-\s*(\d+)")

SKIP_DIR_PARTS = {"01_解析", "02_目录", "05_验收", "04_配图"}
SKIP_NAME_KEYWORDS = ("解析", "索引", "目录", "验收", "清单", "自查")


def collect_files(paths):
    files = []
    for p in paths:
        path = Path(p)
        if not path.exists():
            print(f"[note] 路径不存在：{p}")
            continue
        if path.is_file():
            files.append(path)
        else:
            for f in sorted(path.rglob("*.md")):
                parts = set(f.parts)
                if parts & SKIP_DIR_PARTS:
                    continue
                if any(k in f.name for k in SKIP_NAME_KEYWORDS):
                    continue
                files.append(f)
    # 去重
    seen, out = set(), []
    for f in files:
        k = str(f.resolve())
        if k not in seen:
            seen.add(k)
            out.append(f)
    return out


def file_chapter(f: Path):
    m = FILE_CHAP_RE.search(f.name)
    return int(m.group(1)) if m else None


def scan_numbered_defs(lines, patterns):
    """返回 {(chap, seq): 首现行号}"""
    defs = {}
    for i, line in enumerate(lines, 1):
        for rx in patterns:
            m = rx.search(line)
            if m:
                key = (int(m.group(1)), int(m.group(2)))
                defs.setdefault(key, i)
                break
    return defs


def main():
    ap = argparse.ArgumentParser(description="投标技术方案正文体检")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()

    files = collect_files(a.paths)
    findings = []  # (level, file, line, msg)
    todo_hits = []
    chap_files = defaultdict(list)

    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        raw_lines = text.splitlines()
        fname = f.name
        fchap = file_chapter(f)

        # 去掉代码块内的行（保留行号）
        in_code = False
        lines = []
        for i, line in enumerate(raw_lines, 1):
            if line.strip().startswith("```"):
                in_code = not in_code
                lines.append((i, ""))
                continue
            lines.append((i, "" if in_code else line))

        # ---------- 逐行检查 ----------
        for i, line in lines:
            if not line:
                continue
            for w in BANNED:
                if w in line:
                    findings.append(("ERROR", fname, i, f"禁用词「{w}」"))
            for w in CAUTIOUS:
                if w in line:
                    findings.append(("WARN", fname, i, f"谨慎词「{w}」（疑似套话，确认是否有事实支撑）"))
            m = SCORE_RE.search(line)
            if m:
                findings.append(("ERROR", fname, i, f"评分残留词「{m.group(0)}」不得进入正文"))
            for dm in DATE_RE.finditer(line):
                findings.append(("WARN", fname, i, f"疑似绝对日期「{dm.group(0)}」（正文应使用相对工期）"))
            if TODO_RE.search(line):
                todo_hits.append((fname, i))

        # ---------- 标题编号 ----------
        seen_paths = set()
        if fchap is not None:
            seen_paths.add((fchap,))
        last_child = {}  # parent tuple -> last child num
        for i, line in lines:
            if not line:
                continue
            hm = HEADING_RE.match(line)
            if not hm:
                continue
            depth = len(hm.group(1))
            htext = hm.group(2).strip()
            cm = CHAP_HEAD_RE.match(htext)
            if cm:
                chap = int(cm.group(1))
                seen_paths.add((chap,))
                chap_files[chap].append(fname)
                if fchap is not None and chap != fchap:
                    findings.append(("WARN", fname, i, f"章号「第{chap}章」与文件名章号不一致"))
                rest = CHAP_HEAD_RE.sub("", htext).strip(" ：:、.-")
                if rest in PLACEHOLDER_TITLES:
                    findings.append(("WARN", fname, i, f"占位标题「{htext}」"))
                continue
            nm = NUM_HEAD_RE.match(htext)
            if nm:
                nums = tuple(int(x) for x in nm.group(1).split("."))
                key = nums[:-1]
                n = nums[-1]
                if len(nums) > 1 and key not in seen_paths:
                    findings.append(("WARN", fname, i, f"标题「{htext}」的上级编号 {'-'.join(map(str, key))} 未出现"))
                prev = last_child.get(key, 0)
                if n != prev + 1:
                    prev_txt = ".".join(map(str, key + (prev,))) if prev else "无"
                    findings.append(("WARN", fname, i, f"标题编号不连续：「{htext}」，同组上一编号为 {prev_txt}"))
                last_child[key] = n
                seen_paths.add(nums)
                # 占位标题（去掉编号）
                rest = htext[len(nm.group(1)):].strip(" .、：:")
                if rest in PLACEHOLDER_TITLES:
                    findings.append(("WARN", fname, i, f"占位标题「{htext}」"))
                continue
            # 非编号标题
            if depth >= 2 and not (htext.startswith("附录") or htext.startswith("附件")):
                findings.append(("WARN", fname, i, f"二级及以下标题缺少编号：「{htext}」"))
            elif htext in PLACEHOLDER_TITLES:
                findings.append(("WARN", fname, i, f"占位标题「{htext}」"))

        # ---------- 图 / 表编号 ----------
        for label, def_res, ref_re in (
            ("图", FIG_DEF_RES, FIG_REF_RE),
            ("表", TAB_DEF_RES, TAB_REF_RE),
        ):
            defs = scan_numbered_defs([l for _, l in lines], def_res)
            by_chap = defaultdict(list)
            for (c, s), ln in defs.items():
                by_chap[c].append(s)
                if fchap is not None and c != fchap:
                    findings.append(("WARN", fname, ln, f"{label}{c}-{s} 的章号与文件章号（第{fchap}章）不符"))
            for c, seqs in by_chap.items():
                seqs = sorted(set(seqs))
                missing = sorted(set(range(1, max(seqs) + 1)) - set(seqs))
                if missing:
                    findings.append(("WARN", fname, defs[(c, seqs[0])], f"{label}{c}-X 编号缺号：缺 " + "、".join(f"{label}{c}-{m}" for m in missing)))
            # 同章引用未定义
            for i, line in lines:
                if not line:
                    continue
                for rm in ref_re.finditer(line):
                    c, s = int(rm.group(1)), int(rm.group(2))
                    if fchap is not None and c == fchap and (c, s) not in defs:
                        findings.append(("WARN", fname, i, f"引用了本章未定义的{label}{c}-{s}"))

        # ---------- 章节完成标记 ----------
        if fchap is not None and "[本章完成：" not in text and "[本章完成:" not in text:
            findings.append(("WARN", fname, len(raw_lines), "未找到章节完成标记（若本章未写完可忽略）"))

    # 跨文件重复章号
    for chap, names in chap_files.items():
        if len(set(names)) > 1:
            findings.append(("WARN", "、".join(sorted(set(names))), 0, f"第{chap}章出现在多个文件中"))

    # ---------- 输出 ----------
    print(f"== lint：检查 {len(files)} 个文件 ==")
    for f in files:
        print(f"   - {f}")
    order = {"ERROR": 0, "WARN": 1, "INFO": 2}
    for lvl, fn, ln, msg in sorted(findings, key=lambda x: (order.get(x[0], 9), x[1], x[2])):
        print(f"[{lvl}] {fn}:{ln}  {msg}")
    if todo_hits:
        print(f"[INFO] [待补充] 标记 {len(todo_hits)} 处：" + "；".join(f"{fn}:{ln}" for fn, ln in todo_hits[:60]) + (" …" if len(todo_hits) > 60 else ""))
    e = sum(1 for x in findings if x[0] == "ERROR")
    w = sum(1 for x in findings if x[0] == "WARN")
    print(f"汇总: 文件={len(files)}  ERROR={e}  WARN={w}  待补充={len(todo_hits)}")
    if e == 0 and w == 0:
        print("通过：未发现问题。")
    if a.strict and e > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
