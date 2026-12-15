#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
lint.py — 小程序样式的静态审查（不需要截图，纯代码层）

它回答一个问题：**这份 WXSS/WXML 有没有偏离 tokens.json 的规范。**
和 vl.py 的 audit 是两条轨道：
    lint.py  看代码   → 硬编码色、间距是否成栅格、圆角种类、阴影深浅、字号下限
    vl.py    看截图   → 对齐、层级、留白、像不像

用法：
    python lint.py                          # 默认审本技能自己的 styles/ components/ examples/
    python lint.py 页面目录/                # 审某个小程序项目的目录
    python lint.py a.wxss b.wxml            # 审指定文件
    python lint.py pages/ --json            # 机器可读
    python lint.py pages/ --min-score 85    # 低于分数时退出码 1

规则全部从 tokens.json 的 lint 段读取，改规则不用改代码。

评分：满分 100，每个 error 扣 10，每个 warn 扣 3。
      < 80 不要交付。
"""

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.dirname(HERE)


# ----------------------------------------------------------------- 工具

def load_tokens(path=None):
    path = path or os.path.join(SKILL_ROOT, "tokens.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def flatten_colors(node, out=None):
    """把 tokens.color 里所有色值摊平成一个十六进制大写集合。"""
    if out is None:
        out = set()
    if isinstance(node, dict):
        for v in node.values():
            flatten_colors(v, out)
    elif isinstance(node, list):
        for v in node:
            flatten_colors(v, out)
    elif isinstance(node, str):
        for m in re.findall(r"#[0-9a-fA-F]{3,8}\b", node):
            out.add(normalize_hex(m))
    return out


def normalize_hex(h):
    h = h.upper()
    if len(h) == 4:  # #abc -> #AABBCC
        h = "#" + "".join(c * 2 for c in h[1:])
    return h[:7]  # 丢掉 alpha 通道，只比 RGB


def strip_comments(text):
    """把注释换成等长空格，保证行号偏移不变。"""
    def blank(m):
        return re.sub(r"[^\n]", " ", m.group(0))
    text = re.sub(r"/\*.*?\*/", blank, text, flags=re.S)
    return text


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


RULE_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")


def parse_rules(text):
    """产出 (selector, prop, value, line)。line 是声明所在行。"""
    for m in RULE_RE.finditer(text):
        selector = " ".join(m.group(1).split())
        if selector.startswith("@"):
            continue
        body_start = m.start(2)
        for dm in re.finditer(r"([-a-zA-Z]+)\s*:\s*([^;]+);?", m.group(2)):
            yield selector, dm.group(1).strip().lower(), dm.group(2).strip(), line_of(text, body_start + dm.start())


def parse_css_vars(text):
    """收集 --x: 24rpx 这类变量，用于把 var(--x) 还原成数值。"""
    out = {}
    for m in re.finditer(r"(--[a-zA-Z0-9-]+)\s*:\s*([^;]+);", text):
        out[m.group(1)] = m.group(2).strip()
    return out


def resolve_value(value, cssvars, depth=0):
    """把 var(--x) 展开成真实值，最多钻 5 层防环。"""
    if depth > 5 or "var(" not in value:
        return value

    def repl(m):
        name = m.group(1).strip()
        return cssvars.get(name, m.group(0))

    return resolve_value(re.sub(r"var\(\s*(--[a-zA-Z0-9-]+)\s*\)", repl, value), cssvars, depth + 1)


def rpx_numbers(value):
    """抽出值里所有 rpx 数字（含 calc 内的）。"""
    return [float(x) for x in re.findall(r"(-?\d+(?:\.\d+)?)rpx", value)]


def px_numbers(value):
    return [float(x) for x in re.findall(r"(-?\d+(?:\.\d+)?)px", value)]


# ----------------------------------------------------------------- 检查器

class Report:
    def __init__(self):
        self.items = []

    def add(self, level, rule, path, line, message, snippet=""):
        self.items.append({
            "level": level,          # error | warn
            "rule": rule,
            "file": path,
            "line": line,
            "message": message,
            "snippet": snippet.strip()[:120],
        })

    @property
    def errors(self):
        return [i for i in self.items if i["level"] == "error"]

    @property
    def warns(self):
        return [i for i in self.items if i["level"] == "warn"]

    def score(self):
        return max(0, 100 - 10 * len(self.errors) - 3 * len(self.warns))


SPACING_PROPS = {
    "margin", "margin-top", "margin-right", "margin-bottom", "margin-left",
    "padding", "padding-top", "padding-right", "padding-bottom", "padding-left",
    "gap", "row-gap", "column-gap",
    "top", "right", "bottom", "left", "inset",
}

SIZE_KEYWORD = ("auto", "fit-content", "max-content", "min-content", "inherit", "initial")


def check_wxss(path, text, tokens, report):
    cfg = tokens.get("lint", {})
    enabled = set(cfg.get("enable", []))
    palette = flatten_colors(tokens.get("color", {}))
    grid = cfg.get("spacing_multiple_rpx", 8)
    min_font = cfg.get("font_min_rpx", 22)
    body_min = cfg.get("font_body_min_rpx", 28)
    exempt = cfg.get("font_body_min_exempt_selectors", [])
    allow_neutral_rgba = cfg.get("allow_rgba_neutral", True)
    max_shadow_alpha = cfg.get("shadow_max_alpha", 0.25)

    vars_ = parse_css_vars(text)
    allow_values = set(cfg.get("spacing_allow_values_rpx", []))
    radius_exempt_files = set(cfg.get("radius_check_exempt_files", []))
    radii = {}          # 圆角值 -> 首次出现行号
    radius_line = {}

    for selector, prop, raw_value, line in parse_rules(text):
        value = resolve_value(raw_value, vars_)
        low_sel = selector.replace(" ", "")

        # ---------- 1. 间距必须落在栅格上 ----------
        if "spacing_grid" in enabled or rule_on(enabled, "off_grid") or rule_on(enabled, "spacing_grid"):
            if prop in SPACING_PROPS:
                nums = rpx_numbers(value)
                if nums and not any(k in value for k in ("calc(", "%")):
                    for n in nums:
                        if n == 0 or n in allow_values:
                            continue
                        if n % grid != 0:
                            report.add("error", "off_grid", path, line,
                                       f"间距 {n:g}rpx 不是 {grid} 的倍数",
                                       f"{selector} {{ {prop}: {raw_value}; }}")
                            break

        # ---------- 2. 圆角种类 ----------
        if prop == "border-radius":
            for n in rpx_numbers(value):
                if 0 < n < 900:      # pill=1000rpx 单独算一档
                    radii.setdefault(n, line)
                else:
                    radii.setdefault("pill", line)

        # ---------- 3. 阴影透明度 ----------
        if "shadow_max_alpha" in enabled and prop == "box-shadow":
            for m in re.finditer(r"rgba\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*\)", value):
                alpha = float(m.group(4))
                if alpha > max_shadow_alpha:
                    report.add("error", "shadow_max_alpha", path, line,
                               f"阴影透明度 {alpha:.2f} 超过上限 {max_shadow_alpha}",
                               f"{selector} {{ box-shadow: {raw_value}; }}")

        # ---------- 4. 禁用写法（渐变 / 1rpx 边框） ----------
        for pat in cfg.get("forbidden_patterns", []):
            if re.search(pat["regex"], f"{prop}: {value}", re.I):
                report.add("error", pat["id"], path, line, pat["message"],
                           f"{selector} {{ {prop}: {raw_value}; }}")

        # ---------- 5. 字号下限 ----------
        if "font_min" in enabled and prop == "font-size":
            nums = rpx_numbers(value)
            if nums:
                size = nums[0]
                is_exempt = any(tok in low_sel for tok in exempt)
                if size < min_font:
                    report.add("error", "font_min", path, line,
                               f"字号 {size:g}rpx 低于硬下限 {min_font}rpx（真机看不清）",
                               f"{selector} {{ font-size: {raw_value}; }}")
                elif size < body_min and not is_exempt:
                    report.add("warn", "font_min", path, line,
                               f"字号 {size:g}rpx 低于正文下限 {body_min}rpx，只能用于辅助信息",
                               f"{selector} {{ font-size: {raw_value}; }}")
            elif px_numbers(value):
                report.add("warn", "font_min", path, line,
                           "字号用了 px，小程序里应使用 rpx 才能自适应屏幕",
                           f"{selector} {{ font-size: {raw_value}; }}")

        # ---------- 6. 硬编码色 ----------
        if "hardcoded_color" in enabled and prop in ("color", "background", "background-color", "border-color", "border-top-color", "border-bottom-color"):
            for hexv in re.findall(r"#[0-9a-fA-F]{3,8}\b", value):
                if normalize_hex(hexv) not in palette:
                    report.add("warn", "hardcoded_color", path, line,
                               f"颜色 {hexv} 不在 tokens 色板里，容易越用越花",
                               f"{selector} {{ {prop}: {raw_value}; }}")
            for m in re.finditer(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", value):
                rgb = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
                hexv = "#%02X%02X%02X" % rgb
                neutral = rgb in ((0, 0, 0), (255, 255, 255))
                if hexv not in palette and not (allow_neutral_rgba and neutral):
                    report.add("warn", "hardcoded_color", path, line,
                               f"rgb{list(rgb)} 不在 tokens 色板里",
                               f"{selector} {{ {prop}: {raw_value}; }}")

    # ---------- 圆角种类汇总（按文件） ----------
    norm = os.path.normpath(path).replace("\\", "/")
    radius_exempt = any(norm.endswith(os.path.normpath(x).replace("\\", "/")) for x in radius_exempt_files)
    if "radius_variants" in enabled and not radius_exempt and len(radii) > cfg.get("radius_max_variants_per_file", 3):
        detail = "、".join(f"{k}" for k in list(radii.keys())[:6])
        report.add("warn", "radius_variants", path, min(radii.values()),
                   f"本文件出现 {len(radii)} 种圆角（{detail}），超过上限 "
                   f"{cfg.get('radius_max_variants_per_file', 3)} 种，同一屏会显得杂",
                   "")


def rule_on(enabled, rule):
    return rule in enabled


# ----------------------------------------------------------------- WXML

CLASS_ATTR_RE = re.compile(r'class\s*=\s*"([^"]*)"')
STYLE_ATTR_RE = re.compile(r'style\s*=\s*"([^"]*)"')
CLASS_TOKEN_RE = re.compile(r"[A-Za-z][\w-]*")
TEMPLATE_RE = re.compile(r"\{\{.*?\}\}", re.S)


def collect_defined_classes(wxss_texts):
    defined = set()
    for text in wxss_texts:
        for m in RULE_RE.finditer(text):
            for cls in re.findall(r"\.([A-Za-z][\w-]*)", m.group(1)):
                defined.add(cls)
    return defined


def check_wxml(path, text, defined, tokens, report):
    cfg = tokens.get("lint", {})
    enabled = set(cfg.get("enable", []))
    whitelist = set(cfg.get("builtin_class_whitelist", []))
    clean = strip_comments(text)

    if "dangling_class" in enabled:
        for m in CLASS_ATTR_RE.finditer(clean):
            line = line_of(clean, m.start())
            raw = m.group(1)
            # 去掉 {{ ... }} 表达式后再取类名，避免把变量名当类
            literal = TEMPLATE_RE.sub(" ", raw)
            # 表达式里的字符串常量可能是三元分支里的类名（'btn--primary'），
            # 但比较运算的另一侧（status === 'done'）是值不是类，先剔掉这两种形态
            expr = raw
            expr = re.sub(r"[\w.$\[\]]+\s*[=!]==?\s*'[^']*'", " ", expr)
            expr = re.sub(r"'[^']*'\s*[=!]==?\s*[\w.$\[\]]+", " ", expr)
            for s in re.findall(r"'([A-Za-z][\w\- ]*)'", expr):
                literal += " " + s
            for cls in CLASS_TOKEN_RE.findall(literal):
                if cls in defined or cls in whitelist:
                    continue
                report.add("warn", "dangling_class", path, line,
                           f"类名 .{cls} 没有在任何 WXSS 里定义（拼错或是删了样式没删结构）",
                           m.group(0)[:100])

    # 内联样式绕过规范：颜色和尺寸写在 wxml 里，改主题时改不到
    if "inline_style" in enabled:
        for m in STYLE_ATTR_RE.finditer(clean):
            value = m.group(1)
            if re.search(r"\d+rpx|#[0-9a-fA-F]{3,8}", value):
                report.add("warn", "inline_style", path, line_of(clean, m.start()),
                           "内联样式里写了尺寸或颜色，绕过 tokens 校验；请改成 class",
                           m.group(0)[:100])


# ----------------------------------------------------------------- 主流程

def gather(paths):
    files = []
    for p in paths:
        if os.path.isfile(p):
            files.append(p)
        else:
            for root, _dirs, names in os.walk(p):
                if "node_modules" in root or "__pycache__" in root:
                    continue
                for n in names:
                    if n.lower().endswith((".wxss", ".wxml")):
                        files.append(os.path.join(root, n))
    return sorted(set(files))


def main():
    ap = argparse.ArgumentParser(description="小程序样式静态审查")
    ap.add_argument("paths", nargs="*", help="要审的文件或目录，默认审本技能 styles/ components/ examples/")
    ap.add_argument("--tokens", default=None, help="tokens.json 路径")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--min-score", type=int, default=80, help="低于该分数退出码为 1")
    args = ap.parse_args()

    tokens = load_tokens(args.tokens)
    if not args.paths:
        paths = [os.path.join(SKILL_ROOT, d) for d in ("styles", "components", "examples")]
        paths = [p for p in paths if os.path.exists(p)]
    else:
        paths = args.paths

    files = gather(paths)
    if not files:
        print("没有找到 .wxss / .wxml 文件")
        return 2

    report = Report()
    texts = {}
    for f in files:
        with open(f, encoding="utf-8", errors="replace") as fh:
            texts[f] = strip_comments(fh.read())

    defined = collect_defined_classes([t for f, t in texts.items() if f.endswith(".wxss")])

    for f, text in texts.items():
        rel = os.path.relpath(f, SKILL_ROOT) if f.startswith(SKILL_ROOT) else f
        if f.endswith(".wxss"):
            check_wxss(rel, text, tokens, report)
        else:
            check_wxml(rel, text, defined, tokens, report)

    score = report.score()

    if args.json:
        print(json.dumps({
            "score": score,
            "files": len(files),
            "errors": report.errors,
            "warnings": report.warns,
        }, ensure_ascii=False, indent=2))
    else:
        print(f"审查文件 {len(files)} 个  ·  规范来源 tokens.json v{tokens.get('_meta', {}).get('version', '?')}")
        print("=" * 66)
        if not report.items:
            print("✓ 全部通过，没有发现偏离规范的地方")
        else:
            for item in sorted(report.items, key=lambda x: (x["file"], x["line"])):
                mark = "✗" if item["level"] == "error" else "!"
                print(f"{mark} {item['file']}:{item['line']}  [{item['rule']}]  {item['message']}")
                if item["snippet"]:
                    print(f"    {item['snippet']}")
        print("-" * 66)
        print(f"得分 {score}/100   error {len(report.errors)}   warn {len(report.warns)}")

    # 有 error 就不算交付，哪怕分数还高于门槛。
    # 原因：单条 error 只扣 10 分，一条「SVG data URI 漏编码 #」会让图标整块不显示，
    # 但分数还有 90 —— 只看分数会放过这种致命问题。
    ok = score >= args.min_score and not report.errors
    if not args.json:
        if ok:
            print("达到交付线")
        elif report.errors:
            print(f"有 {len(report.errors)} 个 error，不算交付（分数 {score} 仅供参考，先改 error）")
        else:
            print(f"低于交付线 {args.min_score}，先按上面提示改")

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
