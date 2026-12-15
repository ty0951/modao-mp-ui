#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 presets 的渲染验证页：同一段组件 HTML，一份不带 preset、一份带 preset。

浏览器里跑不了 rpx，所以统一按 375 逻辑宽换算：1rpx = 0.5px。
小程序里 `page` 是根元素，浏览器里没有这个标签，验证时替换成 `body`
（只影响选择器名字，不影响「后写的同权重规则覆盖前面的」这个机制本身）。
"""

import io
import os
import re

LIB = os.environ.get("PKGS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "pkgs"))
OUT = os.environ.get("OUTDIR", os.path.dirname(os.path.abspath(__file__)))
PRESETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "presets")

CASES = {
    "weui": {
        "css": [os.path.join(LIB, "weui/miniprogram_dist/index.wxss")],
        "preset": "weui.wxss",
        "body": '<a class="weui-btn weui-btn_primary">主要操作</a>',
    },
    "vant": {
        "css": [os.path.join(LIB, "vant/lib/common/index.wxss"),
                os.path.join(LIB, "vant/lib/button/index.wxss")],
        "preset": "vant.wxss",
        "body": '<button class="van-button van-button--primary van-button--normal">主要操作</button>',
    },
    "tdesign": {
        "css": [os.path.join(LIB, "tdesign/miniprogram_dist/common/style/theme/_index.wxss"),
                os.path.join(LIB, "tdesign/miniprogram_dist/button/button.wxss")],
        "preset": "tdesign.wxss",
        "body": '<button class="t-button t-button--primary t-button--size-medium">主要操作</button>',
    },
}


def page_to_body(css):
    """小程序根元素是 page，浏览器没有这个标签。换成 body 才能让库的默认变量挂上，
    这是唯一一处「为了在浏览器里验证」而做的等价替换。"""
    return re.sub(r'(?<=[\s,{}])page(?=[\s,{:])', 'body', css)


def rpx_to_px(css):
    return re.sub(r"(-?\d+(?:\.\d+)?)rpx",
                  lambda m: "%gpx" % (float(m.group(1)) / 2), css)


def load_css(paths):
    parts = []
    for p in paths:
        with io.open(p, encoding="utf8", errors="ignore") as fh:
            s = fh.read()
        # 去掉 @import，改成由我们手动拼接
        s = re.sub(r"@import\s+[^;]+;", "", s)
        parts.append(rpx_to_px(page_to_body(s)))
    return "\n".join(parts)


def load_preset(name):
    with io.open(os.path.join(PRESETS, name), encoding="utf8") as fh:
        s = fh.read()
    # 浏览器里没有 page 标签，换成 body（同权重，验证机制不变）
    s = re.sub(r"(?m)^page\b", "body", s, count=1)
    return rpx_to_px(s)


TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
/* ---- 库自带样式 ---- */
{lib}
/* ---- 本项目 preset（带 preset 的版本才有）---- */
{preset}
</style></head>
<body>
<div class="demo">{body}</div>
</body></html>
"""


def main():
    os.makedirs(OUT, exist_ok=True)
    for key, cfg in CASES.items():
        lib = load_css(cfg["css"])
        preset = load_preset(cfg["preset"])
        for variant in ("base", "preset"):
            html = TEMPLATE.format(
                lib=lib,
                preset=preset if variant == "preset" else "/* 未注入 preset */",
                body=cfg["body"],
            )
            path = os.path.join(OUT, f"{key}-{variant}.html")
            with io.open(path, "w", encoding="utf8") as fh:
                fh.write(html)
            print("生成", path)


if __name__ == "__main__":
    main()
