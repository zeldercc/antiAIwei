#!/usr/bin/env python3
"""中文内部文档去 AI 味静态体检与改前后守恒校验脚本（纯 Python 3 标准库）。"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any


BUZZWORD_GROUPS: dict[str, list[str]] = {
    "公文与咨询黑话": [
        "赋能",
        "抓手",
        "闭环",
        "底座",
        "重塑",
        "深度嵌套",
        "极度咬合",
        "同频共振",
        "无缝对接",
        "强劲动能",
        "质的飞跃",
        "全面提升",
        "深度把控",
        "绝对把控权",
        "底层逻辑",
        "顶层设计",
        "里程碑意义",
        "双向管理弊端",
        "高效业务流",
        "完全契合管理初衷",
    ],
    "过渡与套话路标": [
        "值得注意的是",
        "不可否认",
        "综上所述",
        "总而言之",
        "不难看出",
        "不难发现",
        "正如前文所述",
        "从某种程度上",
        "某种程度上",
        "换言之",
        "展望未来",
        "持续优化",
        "不断优化",
        "各有利弊",
        "综合考量",
        "结合实际情况",
    ],
    "模糊归责与无源背书": [
        "研究表明",
        "专家认为",
        "普遍认为",
        "业内共识",
        "存在一定",
        "有所提升",
        "有所延迟",
        "相关方面",
        "相关部门",
    ],
    "夸张修饰词": [
        "至关重要的",
        "颠覆性的",
        "深远影响",
        "严重阻碍",
        "严重滞后",
        "极度依赖",
        "根本难以",
    ],
    "假人味口头禅": [
        "说实话",
        "讲真",
        "老实说",
        "说白了",
    ],
    "客服客套语": [
        "当然可以",
        "希望对你有帮助",
        "希望这能帮到你",
        "如有需要请随时告诉我",
        "你觉得呢",
    ],
}

PATTERN_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("对立翻转句式(并非/不是…而是…)", re.compile(r"(?:并非|不是)[^。！？\n]{1,35}而是")),
    ("递进对称壳(不仅…而且/更…)", re.compile(r"不仅[^。！？\n]{1,35}(?:而且|更)")),
    ("对比套路壳(与其说…不如说…)", re.compile(r"与其说[^。！？\n]{1,35}不如说")),
    ("自夸总结壳(既…又…)", re.compile(r"既[^。！？\n]{2,35}又")),
    ("抽象名词化翻译腔", re.compile(r"(?:实现|促进|达成|带来)了[^。！？\n]{1,18}(?:提升|优化|落地|增长|下降|推进|跃升)")),
    ("无生命主语做人动作", re.compile(r"(?:项目|系统|数据|机制|方案|平台)(?:深刻|充分)?(?:诠释|见证|赋予)了")),
]

DASH_RE = re.compile(r"—{1,2}|(?<![A-Za-z0-9-])--(?![A-Za-z0-9-])")
EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F6FF"
    "\U0001F900-\U0001FAFF"
    "\U00002600-\U000027BF"
    "]+"
)
MULTI_EXCL_RE = re.compile(r"[!！]{2,}|[?？]{2,}")
BOLD_LEAD_RE = re.compile(r"^\s*(?:[-*•]\s*)?\*\*[^*\n]{2,12}[：:]\*\*")
ANCHOR_NUMBER_RE = re.compile(
    r"(?:\d{4}[-/.年]\d{1,2}(?:[-/.月]\d{1,2}日?)?|\d+(?:\.\d+)?(?:\s*(?:%|‰|万|亿|元|美元|小时|天|周|月|年|ms|s|秒|分钟|次|个|成|倍|GB|MB|KB|TB))?)"
)
CODE_SPAN_RE = re.compile(r"`([^`\n]{1,60})`")


def read_text(path_arg: str) -> str:
    if path_arg == "-":
        return sys.stdin.read()
    return Path(path_arg).read_text(encoding="utf-8")


def count_effective_chars(text: str) -> int:
    zh = len(re.findall(r"[\u4e00-\u9fff]", text))
    en_words = len(re.findall(r"[A-Za-z0-9_.-]+", text))
    return zh + en_words


def split_sentences(text: str) -> list[str]:
    clean = re.sub(r"```[\s\S]*?```", "", text)
    parts = re.split(r"[。！？!?;\n]+", clean)
    return [p.strip() for p in parts if count_effective_chars(p.strip()) >= 3]


def extract_anchors(text: str) -> dict[str, list[str]]:
    # 排除纯列表编号（如行首 1. / 2. / 一、）
    lines = text.splitlines()
    stripped_lines = [re.sub(r"^\s*\d+[.、)）]\s*", "", ln) for ln in lines]
    cleaned = "\n".join(stripped_lines)
    nums = sorted(set(m.group(0).strip() for m in ANCHOR_NUMBER_RE.finditer(cleaned)))
    codes = sorted(set(m.group(1).strip() for m in CODE_SPAN_RE.finditer(text)))
    return {"numbers_and_dates": nums, "code_spans": codes}


def lint_text(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    sentences = split_sentences(text)
    sent_lengths = [count_effective_chars(s) for s in sentences]

    mean_len = round(sum(sent_lengths) / len(sent_lengths), 1) if sent_lengths else 0.0
    if len(sent_lengths) >= 2:
        variance = sum((x - mean_len) ** 2 for x in sent_lengths) / len(sent_lengths)
        std_len = round(math.sqrt(variance), 1)
    else:
        std_len = 0.0
    cv = round(std_len / mean_len, 2) if mean_len > 0 else 0.0

    buzzword_hits: list[dict[str, Any]] = []
    category_counts: Counter[str] = Counter()
    for lineno, line in enumerate(lines, start=1):
        for category, words in BUZZWORD_GROUPS.items():
            for word in words:
                if word in line:
                    buzzword_hits.append(
                        {
                            "line": lineno,
                            "category": category,
                            "term": word,
                            "snippet": line.strip()[:90],
                        }
                    )
                    category_counts[category] += line.count(word)

    pattern_hits: list[dict[str, Any]] = []
    for lineno, line in enumerate(lines, start=1):
        for rule_name, regex in PATTERN_RULES:
            for match in regex.finditer(line):
                pattern_hits.append(
                    {
                        "line": lineno,
                        "rule": rule_name,
                        "match": match.group(0),
                        "snippet": line.strip()[:90],
                    }
                )

    punctuation_hits: list[dict[str, Any]] = []
    bold_lead_streak = 0
    max_bold_lead_streak = 0
    for lineno, line in enumerate(lines, start=1):
        if DASH_RE.search(line):
            punctuation_hits.append({"line": lineno, "issue": "破折号", "snippet": line.strip()[:90]})
        if EMOJI_RE.search(line):
            punctuation_hits.append({"line": lineno, "issue": "表情符号", "snippet": line.strip()[:90]})
        if MULTI_EXCL_RE.search(line):
            punctuation_hits.append({"line": lineno, "issue": "连续感叹号或问号", "snippet": line.strip()[:90]})
        if BOLD_LEAD_RE.search(line):
            bold_lead_streak += 1
            max_bold_lead_streak = max(max_bold_lead_streak, bold_lead_streak)
        elif line.strip():
            bold_lead_streak = 0

    structural_warnings: list[str] = []
    if max_bold_lead_streak >= 3:
        structural_warnings.append(f"检测到连续 {max_bold_lead_streak} 行加粗小标题排比，注意核查是否为假结构。")
    if len(sent_lengths) >= 6 and cv < 0.28:
        structural_warnings.append(
            f"句长离散系数偏低（CV={cv}，均值 {mean_len}，标准差 {std_len}），节奏可能过于均匀。"
        )
    anchors = extract_anchors(text)
    if count_effective_chars(text) >= 180 and not anchors["numbers_and_dates"]:
        structural_warnings.append("全文超过 180 字但未检出具体数字或时间锚点，建议核查是否缺少一手量化依据。")

    return {
        "stats": {
            "effective_units": count_effective_chars(text),
            "raw_chars_no_space": len(re.sub(r"\s+", "", text)),
            "paragraphs": len(paragraphs),
            "sentences": len(sentences),
            "sentence_len_mean": mean_len,
            "sentence_len_std": std_len,
            "sentence_len_cv": cv,
        },
        "summary": {
            "buzzword_total": sum(category_counts.values()),
            "buzzword_by_category": dict(category_counts),
            "pattern_total": len(pattern_hits),
            "punctuation_total": len(punctuation_hits),
            "structural_warnings": structural_warnings,
        },
        "buzzword_hits": buzzword_hits,
        "pattern_hits": pattern_hits,
        "punctuation_hits": punctuation_hits,
        "anchors": anchors,
    }


def compare_texts(before_text: str, after_text: str) -> dict[str, Any]:
    before = lint_text(before_text)
    after = lint_text(after_text)

    b_chars = before["stats"]["raw_chars_no_space"]
    a_chars = after["stats"]["raw_chars_no_space"]
    compression_pct = round((1 - a_chars / b_chars) * 100, 1) if b_chars > 0 else 0.0

    b_nums = set(before["anchors"]["numbers_and_dates"])
    a_nums = set(after["anchors"]["numbers_and_dates"])
    lost_nums = sorted(b_nums - a_nums)
    added_nums = sorted(a_nums - b_nums)

    b_codes = set(before["anchors"]["code_spans"])
    a_codes = set(after["anchors"]["code_spans"])
    lost_codes = sorted(b_codes - a_codes)
    added_codes = sorted(a_codes - b_codes)

    return {
        "before_stats": before["stats"],
        "after_stats": after["stats"],
        "delta": {
            "chars_before": b_chars,
            "chars_after": a_chars,
            "compression_pct": compression_pct,
            "buzzwords_before": before["summary"]["buzzword_total"],
            "buzzwords_after": after["summary"]["buzzword_total"],
            "patterns_before": before["summary"]["pattern_total"],
            "patterns_after": after["summary"]["pattern_total"],
            "punctuation_before": before["summary"]["punctuation_total"],
            "punctuation_after": after["summary"]["punctuation_total"],
        },
        "anchor_retention": {
            "numbers_lost": lost_nums,
            "numbers_added": added_nums,
            "code_spans_lost": lost_codes,
            "code_spans_added": added_codes,
            "fact_drift_warning": bool(lost_nums or added_nums or lost_codes),
        },
        "after_remaining_warnings": after["summary"]["structural_warnings"],
    }


def format_lint_md(result: dict[str, Any]) -> str:
    st = result["stats"]
    sm = result["summary"]
    out = [
        "## 内部文档去 AI 味静态体检报告",
        "",
        f"- 字数（不含空白）：{st['raw_chars_no_space']} 字 | 段落：{st['paragraphs']} | 句子：{st['sentences']} | 句长均值/标准差：{st['sentence_len_mean']}/{st['sentence_len_std']}（CV={st['sentence_len_cv']}）",
        f"- 命中汇总：黑话/套话 {sm['buzzword_total']} 处 | 套路句式 {sm['pattern_total']} 处 | 标点违规 {sm['punctuation_total']} 处",
    ]
    if sm["structural_warnings"]:
        out.append("")
        out.append("### 结构与事实信号")
        for w in sm["structural_warnings"]:
            out.append(f"- {w}")

    if result["buzzword_hits"]:
        out.append("")
        out.append("### 命中的黑话与套话")
        for item in result["buzzword_hits"]:
            out.append(f"- L{item['line']} [{item['category']}] `{item['term']}`：{item['snippet']}")

    if result["pattern_hits"]:
        out.append("")
        out.append("### 命中的套路句式")
        for item in result["pattern_hits"]:
            out.append(f"- L{item['line']} [{item['rule']}] `{item['match']}`")

    if result["punctuation_hits"]:
        out.append("")
        out.append("### 标点与格式违规")
        for item in result["punctuation_hits"]:
            out.append(f"- L{item['line']} [{item['issue']}]：{item['snippet']}")

    nums = result["anchors"]["numbers_and_dates"]
    codes = result["anchors"]["code_spans"]
    out.append("")
    out.append("### 改前保护锚点")
    out.append(f"- 数字与时间：{', '.join(nums) if nums else '无'}")
    if codes:
        out.append(f"- 代码与标识：{', '.join(f'`{c}`' for c in codes)}")
    return "\n".join(out)


def format_compare_md(result: dict[str, Any]) -> str:
    d = result["delta"]
    ar = result["anchor_retention"]
    out = [
        "## 改前 / 改后守恒与去味对比",
        "",
        "| 指标 | 改前 | 改后 | 变化 |",
        "| :--- | ---: | ---: | :--- |",
        f"| 非空白字数 | {d['chars_before']} | {d['chars_after']} | 压缩 {d['compression_pct']}% |",
        f"| 黑话与套话 | {d['buzzwords_before']} | {d['buzzwords_after']} | {d['buzzwords_after'] - d['buzzwords_before']:+d} |",
        f"| 套路句式 | {d['patterns_before']} | {d['patterns_after']} | {d['patterns_after'] - d['patterns_before']:+d} |",
        f"| 标点违规 | {d['punctuation_before']} | {d['punctuation_after']} | {d['punctuation_after'] - d['punctuation_before']:+d} |",
        "",
        "### 事实锚点守恒核验",
    ]
    if not ar["fact_drift_warning"]:
        out.append("- 通过：原文数字、时间与代码标识均无丢失，且未新增凭空数字。")
    else:
        if ar["numbers_lost"]:
            out.append(f"- 警告（疑似丢失数字/时间）：{', '.join(ar['numbers_lost'])}")
        if ar["numbers_added"]:
            out.append(f"- 警告（改后新增数字/时间，请核实非编造）：{', '.join(ar['numbers_added'])}")
        if ar["code_spans_lost"]:
            out.append(f"- 警告（疑似丢失代码/标识）：{', '.join(ar['code_spans_lost'])}")
    if result["after_remaining_warnings"]:
        out.append("")
        out.append("### 改后剩余提醒")
        for w in result["after_remaining_warnings"]:
            out.append(f"- {w}")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description="中文内部文档去 AI 味静态体检工具")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_lint = subparsers.add_parser("lint", help="体检单份文本或文件")
    p_lint.add_argument("input", help="文件路径，或 '-' 表示从 stdin 读取")
    p_lint.add_argument("--format", choices=["md", "json"], default="md")

    p_cmp = subparsers.add_parser("compare", help="对比改前与改后两份文件")
    p_cmp.add_argument("before", help="改前文件路径")
    p_cmp.add_argument("after", help="改后文件路径")
    p_cmp.add_argument("--format", choices=["md", "json"], default="md")

    args = parser.parse_args()

    if args.command == "lint":
        res = lint_text(read_text(args.input))
        print(json.dumps(res, ensure_ascii=False, indent=2) if args.format == "json" else format_lint_md(res))
        return 0

    res = compare_texts(read_text(args.before), read_text(args.after))
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.format == "json" else format_compare_md(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
