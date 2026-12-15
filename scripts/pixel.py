"""
pixel.py — 精确视觉层：从截图里"读出"事实参数，不靠模型猜。

设计原则
--------
视觉模型擅长判断语义（这是什么组件、密不密、风格像谁），
但它读不出精确色值和尺寸——它会套训练里的常见值（比如一律说 #1890FF）。

所以这里用像素统计拿到**事实**，再把事实喂给模型做判断。
两者结合才叫视觉理解，只靠任一方都会偏。

依赖：Pillow + numpy（OpenCV 可选，用于圆角精测）
用法：
    python pixel.py report  shot.png              # 汇总 JSON
    python pixel.py colors  shot.png --top 15
    python pixel.py radius  shot.png
    python pixel.py rhythm  shot.png
    python pixel.py contrast shot.png
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

# ---------------------------------------------------------------- 基础工具


def load(path: str | Path) -> np.ndarray:
    """读图 → RGB ndarray。统一转 RGB，灰度/RGBA 都能吃。"""
    im = Image.open(path).convert("RGB")
    return np.asarray(im)


def hexstr(rgb) -> str:
    r, g, b = (int(round(x)) for x in rgb[:3])
    return f"#{r:02X}{g:02X}{b:02X}"


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def luminance(rgb) -> float:
    """WCAG 相对亮度。"""
    def ch(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = rgb[:3]
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast_ratio(c1, c2) -> float:
    l1, l2 = luminance(c1), luminance(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def saturation(rgb) -> float:
    r, g, b = (v / 255.0 for v in rgb[:3])
    mx, mn = max(r, g, b), min(r, g, b)
    return 0.0 if mx == 0 else (mx - mn) / mx


# ---------------------------------------------------------------- 取色


def color_histogram(arr: np.ndarray, buckets: int = 16):
    """量化 → 计数 → 用桶内真实均值回填，避免量化误差把 #6669FF 报成 #6060F0。"""
    flat = arr.reshape(-1, 3)
    step = 256 // buckets
    q = (flat // step) * step
    key = (q[:, 0].astype(np.int64) << 16) | (q[:, 1].astype(np.int64) << 8) | q[:, 2].astype(np.int64)
    uniq, counts = np.unique(key, return_counts=True)
    order = np.argsort(-counts)
    total = len(flat)
    out = []
    for i in order:
        k = int(uniq[i])
        cnt = int(counts[i])
        real = flat[key == k].mean(axis=0)
        rgb = tuple(int(round(v)) for v in real)
        out.append(
            {
                "hex": hexstr(rgb),
                "rgb": list(rgb),
                "pct": round(cnt / total * 100, 2),
                "pixels": cnt,
                "saturation": round(saturation(rgb), 3),
                "luminance": round(luminance(rgb), 3),
            }
        )
    return out


def classify_palette(hist: list[dict]) -> dict:
    """
    把色板切成角色：背景 / 表面 / 主色 / 强调 / 文字 / 边框。

    判据（面向小程序这种大面积白底的界面）：
      - 面积 top1 且亮度 > 0.75 → 背景
      - 亮度 > 0.85 且非背景        → 表面（卡片/输入框）
      - 饱和度 > 0.35 且面积 >= 0.5% → 主色 / 强调（取面积最大的那个为主色）
      - 亮度 < 0.35                  → 文字深色
      - 0.35 <= 亮度 <= 0.75 低饱和  → 文字次级 / 边框
    """
    if not hist:
        return {}
    bg = hist[0]
    roles: dict[str, list[str]] = {"background": [], "surface": [], "primary": [], "text": [], "border": []}
    colored: list[dict] = []

    for c in hist:
        if c["pct"] < 0.1:            # 太碎，忽略
            continue
        if c["hex"] == bg["hex"]:
            roles["background"].append(c["hex"])
            continue
        if c["saturation"] > 0.35 and c["luminance"] > 0.05:
            colored.append(c)
            continue
        if c["luminance"] > 0.85:
            roles["surface"].append(c["hex"])
        elif c["luminance"] < 0.35:
            roles["text"].append(c["hex"])
        else:
            roles["border"].append(c["hex"])

    colored.sort(key=lambda x: -x["pct"])
    if colored:
        roles["primary"] = [colored[0]["hex"]]
        roles["accent"] = [c["hex"] for c in colored[1:4]]
    return roles


# ---------------------------------------------------------------- 圆角


def dominant_radius(arr: np.ndarray, max_r: int = 40) -> dict:
    """
    量界面上真实存在的圆角。

    失败的教训：早先版本对"某颜色的所有像素"做整块扫描，把插画、照片、
    文字块也算成矩形，报出 34px 这种假值。现在改成：
      1. 用连通域把每个色块切开，只认「实心矩形块」——填充率必须 > 0.75
      2. 填充率接近 1.0 的说明是直角，跳过；0.75~0.99 才可能有圆角
      3. 在左上角逐行扫最左填充像素，找到它收回基准位置的行号 → 半径
      4. 多块投票，取众数
    """
    import cv2

    h, w, _ = arr.shape
    hist = color_histogram(arr, 16)
    votes: Counter = Counter()
    samples: list[dict] = []

    for c in hist:
        if not (0.8 <= c["pct"] <= 45.0):
            continue
        if c["luminance"] > 0.96:                 # 纯白当背景，不算组件
            continue
        target = np.array(c["rgb"])
        mask = np.all(np.abs(arr.astype(np.int16) - target) <= 4, axis=2).astype(np.uint8)
        if mask.sum() < 400:
            continue

        n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        for i in range(1, n):
            x, y, bw, bh, area = stats[i]
            if bw < 24 or bh < 16:                # 太小，量不准
                continue
            fill = area / float(bw * bh)
            if fill < 0.75 or fill > 0.995:       # 非矩形 / 纯直角
                continue
            comp = (labels[y : y + bh, x : x + bw] == i).astype(np.uint8)
            lefts = []
            for yy in range(min(max_r + 2, bh)):
                xs = np.where(comp[yy])[0]
                lefts.append(int(xs[0]) if len(xs) else None)
            valid = [v for v in lefts if v is not None]
            if len(valid) < 5:
                continue
            base = min(valid)
            r = None
            for idx, v in enumerate(lefts):
                if v is None:
                    continue
                if v - base <= 1:
                    r = idx
                    break
            if r and 2 <= r <= max_r:
                votes[r] += 1
                samples.append({"color": c["hex"], "radius": r, "fill": round(fill, 3), "box": [int(bw), int(bh)]})

    if not votes:
        return {"radius_px": None, "confidence": "none", "votes": {}, "samples": []}
    r, cnt = votes.most_common(1)[0]
    total = sum(votes.values())
    conf = "high" if cnt >= 3 and cnt / total >= 0.5 else ("medium" if cnt >= 2 else "low")
    return {
        "radius_px": int(r),
        "confidence": conf,
        "votes": dict(votes.most_common(6)),
        "samples": samples[:6],
    }


# ---------------------------------------------------------------- 间距节奏


def spacing_rhythm(arr: np.ndarray) -> dict:
    """
    量间距栅格。

    失败的教训：早先要求「整行 100% 是背景色」才算空白带，结果真实界面
    几乎一条都找不到（gap_count=0 却仍报出 base=2）。现在改成按占比阈值：
    一行里背景像素 >= 92% 就算空白带；再对空白带宽度用候选基数拟合。
    """
    h, w, _ = arr.shape
    hist = color_histogram(arr, 16)
    bg = np.array(hist[0]["rgb"])
    is_bg = np.all(np.abs(arr.astype(np.int16) - bg) <= 10, axis=2)

    THRESH = 0.92
    row_blank = is_bg.mean(axis=1) >= THRESH        # 横向空白带（行方向）→ 元素间的垂直间隔
    col_blank = is_bg.mean(axis=0) >= THRESH        # 纵向空白带 → 元素间的水平间隔

    def runs(profile: np.ndarray):
        out, cur = [], 0
        for v in profile:
            if v:
                cur += 1
            elif cur:
                out.append(cur)
                cur = 0
        if cur:
            out.append(cur)
        return [r for r in out if 3 <= r <= 150]

    gaps = sorted(runs(row_blank) + runs(col_blank))
    if not gaps:
        return {"gap_samples": [], "gap_count": 0, "base_px": None, "fit_rate": None, "suggest_design_grid": None, "note": "未找到可比对的空白带（界面可能过于密集或背景不纯）"}

    best = None
    for base in (4, 6, 8, 10, 12, 16):
        hit = sum(1 for g in gaps if g % base <= 1 or g % base >= base - 1)
        rate = hit / len(gaps)
        if best is None or rate > best[1] + 0.02:
            best = (base, rate)

    # 拟合率太低就不要硬报一个数，宁可说没测出来
    if best is None or best[1] < 0.6:
        return {
            "gap_samples": gaps[:40],
            "gap_count": len(gaps),
            "base_px": None,
            "fit_rate": round(best[1], 3) if best else None,
            "suggest_design_grid": None,
            "note": "空白带宽度不成倍数关系（截图可能混合了多种间距，或含图片/文本行间空白），不足以判定栅格",
        }

    return {
        "gap_samples": gaps[:40],
        "gap_count": len(gaps),
        "base_px": best[0],
        "fit_rate": round(best[1], 3),
        "suggest_design_grid": best[0] * 2,
        "note": "base_px 是截图上的像素节奏；小程序 750 设计稿通常为它的 2 倍",
    }


# ---------------------------------------------------------------- 密度


def density(arr: np.ndarray) -> dict:
    """非背景像素占比 + 边缘密度 → airy / normal / dense。"""
    hist = color_histogram(arr, 16)
    bg = np.array(hist[0]["rgb"])
    non_bg = ~np.all(np.abs(arr.astype(np.int16) - bg) <= 8, axis=2)
    ratio = round(float(non_bg.mean()), 4)

    g = np.asarray(Image.fromarray(arr).convert("L"), dtype=np.int16)
    edges = (np.abs(np.diff(g, axis=1)) > 18).mean() + (np.abs(np.diff(g, axis=0)) > 18).mean()
    edges = round(float(edges) / 2, 4)

    if ratio < 0.30:
        label = "airy"
    elif ratio < 0.60:
        label = "normal"
    else:
        label = "dense"
    return {"content_ratio": ratio, "edge_density": edges, "label": label}


# ---------------------------------------------------------------- 汇总


def report(path: str | Path, top: int = 15) -> dict:
    """
    全量体检。

    top 只控制「打印几条色」，不影响角色分类 ——
    主色往往只占 1~2%，如果按 top 截断再分类，会把主色漏掉（曾经踩过）。
    所以分类固定看前 60 个色，且过滤掉占比低于 0.05% 的噪点。
    """
    arr = load(path)
    h, w, _ = arr.shape
    full_hist = color_histogram(arr, 16)
    hist = full_hist[:top]
    palette = classify_palette([c for c in full_hist[:60] if c["pct"] >= 0.05])

    # 文字色对比度体检（对背景）
    bg_hex = palette.get("background", [hist[0]["hex"]])[0]
    bg_rgb = hex_to_rgb(bg_hex)
    text_check = []
    for t in palette.get("text", [])[:4]:
        text_check.append({"color": t, "on_bg": bg_hex, "contrast": contrast_ratio(hex_to_rgb(t), bg_rgb)})
    for p in palette.get("primary", [])[:2]:
        text_check.append({"color": p, "on_bg": bg_hex, "contrast": contrast_ratio(hex_to_rgb(p), bg_rgb)})

    return {
        "source": str(path),
        "size": {"w": w, "h": h},
        "aspect": round(w / h, 3),
        "device_guess": guess_device(w, h),
        "palette": palette,
        "top_colors": hist,
        "radius": dominant_radius(arr),
        "rhythm": spacing_rhythm(arr),
        "density": density(arr),
        "contrast": text_check,
    }


def guess_device(w: int, h: int) -> str:
    """按分辨率猜截图类型，决定 rpx 换算基准。"""
    aspect = w / h if h else 0
    if aspect > 1.25:                       # 明显横图 → 桌面/平板
        return "desktop-or-tablet"
    if 320 <= w <= 460:
        return f"phone-1x (对应 750 设计稿宽 {w*2}px)"
    if 640 <= w <= 920:
        return "phone-2x (≈750 设计稿宽，可直接读像素当 rpx)"
    return "unknown"


def main() -> int:
    ap = argparse.ArgumentParser(description="精确视觉层：从截图提取 UI 事实参数")
    ap.add_argument("cmd", choices=["report", "colors", "radius", "rhythm", "density", "contrast"])
    ap.add_argument("image")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--out", help="写入 JSON 文件")
    a = ap.parse_args()

    if a.cmd == "colors":
        arr = load(a.image)
        result = {"colors": color_histogram(arr, 16)[: a.top], "roles": classify_palette(color_histogram(arr, 16))}
    elif a.cmd == "radius":
        result = dominant_radius(load(a.image))
    elif a.cmd == "rhythm":
        result = spacing_rhythm(load(a.image))
    elif a.cmd == "density":
        result = density(load(a.image))
    elif a.cmd == "contrast":
        arr = load(a.image)
        hist = color_histogram(arr, 16)
        pal = classify_palette(hist)
        bg = pal.get("background", [hist[0]["hex"]])[0]
        rows = []
        for role in ("text", "primary"):
            for c in pal.get(role, []):
                rows.append({"role": role, "color": c, "on": bg, "contrast": contrast_ratio(hex_to_rgb(c), hex_to_rgb(bg))})
        result = {"pairs": rows}
    else:
        result = report(a.image, a.top)

    text = json.dumps(result, ensure_ascii=False, indent=2)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"written -> {a.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
