#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen-palette.py — 从一个主色生成组件库需要的色阶。

为什么需要这个脚本：
    TDesign 和 WeUI 的品牌色不是「一个颜色」，而是一条色阶
    （TDesign 10 档、WeUI 5 档）。只改主色那一个变量，
    悬停态、禁用态、浅底强调块仍然是库自带的蓝/绿，页面看着就「不干净」。
    手搓色阶一定会歪，所以用固定的混色比例算。

算法（线性混合，和 TDesign 自带蓝阶的实测比例基本吻合）：
    浅色档 = 主色向白色混合，比例越大越浅
    深色档 = 主色向黑色混合，比例越大越深
    基准档 = 主色本身

用法：
    python gen-palette.py 3B90FF
    python gen-palette.py "#EC0D0D" --css      # 直接输出可粘贴的 CSS 片段
"""

import sys
import argparse


def hex_to_rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "#{:02X}{:02X}{:02X}".format(*(max(0, min(255, round(c))) for c in rgb))


def mix(base, target, ratio):
    """base 向 target 混合 ratio（0=全 base，1=全 target）。"""
    return tuple(base[i] + (target[i] - base[i]) * ratio for i in range(3))


WHITE = (255, 255, 255)
BLACK = (0, 0, 0)

# TDesign 色阶 1..10，索引 6 是基准档（brand-color-7）
TD_RATIOS = [
    ("white", 0.94),  # 1  极浅底
    ("white", 0.86),  # 2
    ("white", 0.72),  # 3  浅描边
    ("white", 0.58),  # 4
    ("white", 0.40),  # 5  悬停
    ("white", 0.22),  # 6
    ("base", 0.0),    # 7  基准（主色）
    ("black", 0.24),  # 8  按下
    ("black", 0.46),  # 9
    ("black", 0.64),  # 10 最深
]

# WeUI 后缀是明度百分比：120/170 比基准浅，80/90 比基准深
WEUI_RATIOS = [
    ("120", "white", 0.22),
    ("170", "white", 0.72),
    ("100", "base", 0.0),
    ("90", "black", 0.10),
    ("80", "black", 0.20),
]


def build(hexcolor):
    base = hex_to_rgb(hexcolor)
    td = []
    for i, (kind, r) in enumerate(TD_RATIOS, start=1):
        if kind == "base":
            v = base
        elif kind == "white":
            v = mix(base, WHITE, r)
        else:
            v = mix(base, BLACK, r)
        td.append((i, rgb_to_hex(v)))
    weui = []
    for suffix, kind, r in WEUI_RATIOS:
        if kind == "base":
            v = base
        elif kind == "white":
            v = mix(base, WHITE, r)
        else:
            v = mix(base, BLACK, r)
        weui.append((suffix, rgb_to_hex(v)))
    return td, weui


def main():
    ap = argparse.ArgumentParser(description="从主色生成 TDesign / WeUI 色阶")
    ap.add_argument("hex", help="主色，如 3B90FF 或 #3B90FF")
    ap.add_argument("--css", action="store_true", help="输出可直接粘贴的 CSS")
    args = ap.parse_args()

    td, weui = build(args.hex)

    if args.css:
        print("  /* TDesign 品牌色阶（10 档，第 7 档 = 主色） */")
        for i, v in td:
            print(f"  --td-brand-color-{i}: {v};")
        print()
        print("  /* WeUI 品牌色阶（后缀是明度百分比） */")
        for suffix, v in weui:
            print(f"  --weui-BRAND-{suffix}: {v};")
        return

    print(f"主色 {rgb_to_hex(hex_to_rgb(args.hex))}\n")
    print("TDesign  --td-brand-color-1..10")
    for i, v in td:
        mark = "  ← 基准" if i == 7 else ""
        print(f"  {i:>2}  {v}{mark}")
    print("\nWeUI  --weui-BRAND-<后缀>")
    for suffix, v in weui:
        mark = "  ← 基准" if suffix == "100" else ""
        print(f"  {suffix:>3}  {v}{mark}")


if __name__ == "__main__":
    main()
