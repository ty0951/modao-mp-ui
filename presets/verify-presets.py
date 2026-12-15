#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify-presets.py — 校验 presets 里的变量名是否真实存在于组件库。

为什么非要这个脚本：
    变量名写错一个字符，CSS 不报错、构建不报错、页面也不报错 ——
    只是「没生效」。你看到按钮还是绿的时候，会先怀疑顺序、再怀疑权重，
    最后才想到是名字打错了，而这时候半小时已经过去了。
    所以变量名不靠记忆、也不靠文档，直接对库的源码做字符串比对。

用法：
    # 直接指向 node_modules（推荐，用项目里实际装的版本）
    python verify-presets.py --root ./node_modules

    # 或者手动指定解包后的目录
    python verify-presets.py --td D:/tmp/td --van D:/tmp/vant --weui D:/tmp/weui

退出码：全部命中 0；有任何一个名字不在库里 1。
"""

import argparse
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def read_all(patterns):
    text = []
    for p in patterns:
        for f in glob.glob(p, recursive=True):
            try:
                with open(f, encoding="utf8", errors="ignore") as fh:
                    text.append(fh.read())
            except OSError:
                pass
    return "\n".join(text)


def declared_names(preset_path):
    """取出 preset 里我们定义的变量名（`--x:` 形式）。"""
    with open(preset_path, encoding="utf8") as fh:
        s = fh.read()
    # 去掉注释，避免把说明文字里提到的变量名当成定义
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return re.findall(r"(--[A-Za-z0-9_-]+)\s*:", s)


def library_names(kind, root):
    """从库源码里收集它认识的变量名。"""
    if kind == "td":
        src = read_all([os.path.join(root, "**", "*.wxss")])
        # TDesign 的变量既被定义也被引用，定义形式是 `--td-x:`
        return set(re.findall(r"(--td-[A-Za-z0-9-]+)\s*:", src))
    if kind == "van":
        src = read_all([os.path.join(root, "**", "*.wxss")])
        # Vant 只在 var(--x, 默认值) 里出现，从不单独定义
        return set("--" + m for m in re.findall(r"var\(--([A-Za-z0-9-]+)\s*,", src))
    if kind == "weui":
        src = read_all([os.path.join(root, "**", "*.wxss")])
        return set(re.findall(r"(--weui-[A-Za-z0-9_-]+)", src))
    raise ValueError(kind)


TARGETS = [
    ("td", "tdesign.wxss", "TDesign"),
    ("van", "vant.wxss", "Vant Weapp"),
    ("weui", "weui.wxss", "WeUI"),
]


def main():
    ap = argparse.ArgumentParser(description="校验 preset 变量名")
    ap.add_argument("--root", help="node_modules 目录，脚本会自动拼各包路径")
    ap.add_argument("--td", help="tdesign-miniprogram 包目录")
    ap.add_argument("--van", help="@vant/weapp 包目录")
    ap.add_argument("--weui", help="weui-miniprogram 包目录")
    ap.add_argument("--presets", default=HERE, help="presets 目录，默认脚本所在目录")
    args = ap.parse_args()

    manual = {"td": args.td, "van": args.van, "weui": args.weui}
    auto = {
        "td": "tdesign-miniprogram",
        "van": os.path.join("@vant", "weapp"),
        "weui": "weui-miniprogram",
    }

    total_bad = 0
    for kind, fname, label in TARGETS:
        root = manual.get(kind)
        if not root and args.root:
            root = os.path.join(args.root, auto[kind])
        preset = os.path.join(args.presets, fname)

        if not root or not os.path.isdir(root):
            print(f"[跳过] {label}: 找不到包目录 {root}")
            continue
        if not os.path.isfile(preset):
            print(f"[跳过] {label}: 找不到 {preset}")
            continue

        known = library_names(kind, root)
        used = declared_names(preset)
        # 本项目自己的变量（--c- / --t- / --r- / --s- / --mb- 等）不参与校验
        ours = ("--c-", "--t-", "--r-", "--s-", "--icon-", "--h-", "--mb-")
        checked = [u for u in used if not u.startswith(ours)]
        bad = [u for u in checked if u not in known]

        uniq_bad = sorted(set(bad))
        print(f"[{label}] 库内变量 {len(known)} 个 / 本文件使用 {len(checked)} 个 "
              f"/ 未命中 {len(uniq_bad)} 个")
        for u in uniq_bad:
            print(f"    ✗ {u}   ← 库里没有这个名字，写了也不会生效")
        total_bad += len(uniq_bad)

    print()
    if total_bad:
        print(f"有 {total_bad} 个变量名对不上，先改完再用。")
        return 1
    print("全部命中。presets 里的变量名都能在对应库中找到。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
