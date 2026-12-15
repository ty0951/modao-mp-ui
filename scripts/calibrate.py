"""
calibrate.py — 从一批墨刀组件截图批量反推 token，并回写 tokens.json。

为什么要批量
------------
单张截图的主色可能被大面积图片污染，圆角可能只露出一种。
多张一起投票（取众数 + 一致性比率）才能压住噪声。

用法
----
    python calibrate.py ../samples/components/            # 只看结果，不写文件
    python calibrate.py ../samples/components/ --write    # 写回 tokens.json（自动备份）
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import pixel  # noqa: E402

IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def collect(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in IMG_EXT)


def vote(values, label: str) -> dict:
    """众数 + 一致率。一致率低就明确标出来，别假装很确定。"""
    vals = [v for v in values if v is not None]
    if not vals:
        return {"value": None, "agreement": 0.0, "samples": 0, "note": f"{label}：所有样本都没测出来"}
    c = Counter(vals)
    val, n = c.most_common(1)[0]
    rate = n / len(vals)
    note = ""
    if rate < 0.6:
        note = f"{label}：一致率仅 {rate:.0%}，样本间差异大，建议人工确认"
    return {"value": val, "agreement": round(rate, 3), "samples": len(vals), "distribution": dict(c.most_common(5)), "note": note}


def calibrate(folder: Path) -> dict:
    files = collect(folder)
    if not files:
        raise SystemExit(f"{folder} 里没有图片（支持 {', '.join(sorted(IMG_EXT))}）")

    primaries, radii, grids, densities, bgs = [], [], [], [], []
    per_file = []

    for f in files:
        try:
            r = pixel.report(f, top=12)
        except Exception as e:
            per_file.append({"file": f.name, "error": str(e)})
            continue
        pal = r["palette"]
        primaries.append((pal.get("primary") or [None])[0])
        bgs.append((pal.get("background") or [None])[0])
        radii.append(r["radius"].get("radius_px"))
        grids.append(r["rhythm"].get("base_px"))
        densities.append(r["density"].get("label"))
        per_file.append(
            {
                "file": f.name,
                "size": r["size"],
                "primary": (pal.get("primary") or [None])[0],
                "background": (pal.get("background") or [None])[0],
                "text": pal.get("text", [])[:3],
                "border": pal.get("border", [])[:2],
                "radius_px": r["radius"].get("radius_px"),
                "radius_conf": r["radius"].get("confidence"),
                "grid_px": r["rhythm"].get("base_px"),
                "grid_fit": r["rhythm"].get("fit_rate"),
                "density": r["density"].get("label"),
                "content_ratio": r["density"].get("content_ratio"),
            }
        )

    result = {
        "_generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "_source_folder": str(folder),
        "_file_count": len(files),
        "color.primary": vote(primaries, "主色"),
        "color.background": vote(bgs, "背景色"),
        "radius.base_px": vote(radii, "圆角"),
        "spacing.grid_px": vote(grids, "间距栅格"),
        "density.label": vote(densities, "密度"),
        "per_file": per_file,
    }
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description="批量反推 token")
    ap.add_argument("folder")
    ap.add_argument("--tokens", default=str(HERE.parent / "tokens.json"))
    ap.add_argument("--write", action="store_true", help="写回 tokens.json")
    a = ap.parse_args()

    res = calibrate(Path(a.folder))
    print(json.dumps(res, ensure_ascii=False, indent=2))

    if not a.write:
        print("\n（未写入。确认无误后加 --write）")
        return 0

    tp = Path(a.tokens)
    tok = json.loads(tp.read_text(encoding="utf-8"))

    # 备份
    bak = tp.with_suffix(f".json.bak-{datetime.now():%Y%m%d-%H%M%S}")
    shutil.copy2(tp, bak)

    def apply(key: str, path: list[str]):
        v = res.get(key, {}).get("value")
        agree = res.get(key, {}).get("agreement", 0)
        if v is None:
            return f"  跳过 {key}（未测出）"
        node = tok
        for k in path[:-1]:
            node = node.setdefault(k, {})
        node[path[-1]] = v
        return f"  写入 {key} = {v}（一致率 {agree:.0%}）"

    logs = [
        apply("color.primary", ["color", "primary"]),
        apply("color.background", ["color", "background"]),
        apply("radius.base_px", ["radius", "base_px"]),
        apply("spacing.grid_px", ["spacing", "grid_px"]),
        apply("density.label", ["density", "label"]),
    ]

    tok.setdefault("_meta", {})
    tok["_meta"]["status"] = "calibrated"
    tok["_meta"]["calibrated_at"] = res["_generated"]
    tok["_meta"]["calibrated_from"] = res["_source_folder"]
    tok["_meta"]["samples"] = res["_file_count"]
    tok["_meta"].setdefault("sources", []).append(
        {
            "url": str(res["_source_folder"]),
            "type": "modao-component-screenshots",
            "collected": res["_generated"],
            "evidence": f"{res['_file_count']} 张组件截图投票聚合",
        }
    )

    tp.write_text(json.dumps(tok, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n已备份 -> {bak.name}")
    for line in logs:
        print(line)
    print(f"已写入 -> {tp}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
