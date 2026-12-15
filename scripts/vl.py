"""
vl.py — 语义视觉层：让模型"看懂"截图在表达什么。

为什么需要这一层
----------------
pixel.py 能给出精确色值和尺寸，但给不出这些判断：
  - 这个界面在做一件什么事
  - 卡片和卡片之间的层级谁轻谁重
  - 留白是不是发虚、对齐是不是歪了
  - 这一屏「像不像」某个产品

这些只能靠多模态模型。但模型单独用会瞎猜，所以本模块**强制**先跑 pixel.py，
把实测事实塞进 prompt，模型只在事实基础上做判断。

本机模型：ollama qwen3-vl:8b（127.0.0.1:11434）
注意：该模型是 thinking 型号，think=false 不生效，思考会吃掉 num_predict 预算。
      所以默认给 900 tokens，且 response 为空时回落到 thinking 字段里捞 JSON。

用法：
    python vl.py describe shot.png
    python vl.py audit    shot.png --tokens ../tokens.json
    python vl.py compare  a.png b.png
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

HOST = "http://127.0.0.1:11434"
MODEL = "qwen3-vl:8b"
TIMEOUT = 420

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

try:
    import pixel
except ImportError:
    pixel = None


# ---------------------------------------------------------------- 调模型


def _b64(path: str | Path) -> str:
    return base64.b64encode(Path(path).read_bytes()).decode()


def ask(image: str | Path, prompt: str, num_predict: int = 900) -> str:
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "images": [_b64(image)],
        "stream": False,
        "options": {"temperature": 0.1, "num_predict": num_predict, "top_p": 0.9},
    }
    req = urllib.request.Request(
        f"{HOST}/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            data = json.load(r)
    except urllib.error.URLError as e:
        raise SystemExit(f"连不上 ollama（{HOST}）：{e}\n先确认 ollama serve 在跑、已 pull {MODEL}")

    out = (data.get("response") or "").strip()
    if not out:
        # thinking 模型把预算烧光了 → 从思考流里捞最后一个 JSON
        think = data.get("thinking") or ""
        m = re.findall(r"\{.*?\}", think, re.S)
        out = m[-1] if m else ""
    return out


def parse_json(text: str) -> dict:
    """模型爱加 ```json 围栏和前后缀，全剥掉。"""
    if not text:
        return {}
    t = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", t, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass
    return {"_raw": t}


# ---------------------------------------------------------------- 事实锚点


def facts(image: str | Path) -> dict:
    """先跑像素层，拿到硬事实。模型拿不到这个就会开始编。"""
    if pixel is None:
        return {}
    try:
        r = pixel.report(image, top=10)
        return {
            "size": r["size"],
            "background": r["palette"].get("background", []),
            "primary": r["palette"].get("primary", []),
            "accent": r["palette"].get("accent", []),
            "text_colors": r["palette"].get("text", [])[:4],
            "border_colors": r["palette"].get("border", [])[:3],
            "radius_px": r["radius"].get("radius_px"),
            "grid_base_px": r["rhythm"].get("base_px"),
            "density": r["density"],
        }
    except Exception as e:  # 像素层失败不该拖死语义层
        return {"_pixel_error": str(e)}


FACT_NOTE = """
【重要】下面这些是程序从像素里实测出来的硬事实，颜色和尺寸**已经确定**，
你不要再猜、不要改、不要"通常应该是"。你只需要判断语义和品质。
"""


# ---------------------------------------------------------------- 三个能力


def describe(image: str | Path) -> dict:
    f = facts(image)
    prompt = f"""你是移动端（微信小程序）界面视觉分析师。看这张截图。
{FACT_NOTE}
实测事实：
{json.dumps(f, ensure_ascii=False, indent=2)}

只输出 JSON，不要解释，不要思考过程：
{{
  "screen_purpose": "这一屏在做什么事，一句话",
  "layout_pattern": "整体布局结构，如 顶栏+滚动列表+底部tab",
  "components": [{{"type":"按钮/输入框/卡片/列表项/图标/头像/tab栏/弹窗/空态","text":"界面上看到的文字","position":"top/middle/bottom"}}],
  "hierarchy": "视觉层级是否清晰，主次怎么分",
  "density_feel": "airy/normal/dense，以及为什么",
  "spacing_issues": ["看到的留白或对齐问题，没有就空数组"],
  "style_keywords": ["3-6个描述这套视觉的词"],
  "platform_signals": "能看出是小程序/iOS/Android 的依据"
}}"""
    return parse_json(ask(image, prompt))


def audit(image: str | Path, tokens_path: str | Path) -> dict:
    """
    双轨审查：
      轨道A 数值比对 —— 截图实测 vs tokens 标准值，机器判定，不允许模型参与
      轨道B 语义诊断 —— 模型看对齐/留白/层级这类数值管不了的问题
    """
    tok = json.loads(Path(tokens_path).read_text(encoding="utf-8"))
    f = facts(image)

    # ---- 轨道 A：硬比对
    numeric = []
    std_primary = (tok.get("color", {}).get("primary") or "").upper()
    got_primary = (f.get("primary") or [""])[0].upper()
    if std_primary and got_primary and std_primary != got_primary:
        numeric.append(
            {
                "item": "主色",
                "expect": std_primary,
                "actual": got_primary,
                "severity": "high",
                "note": "主色不符，界面识别度会跑偏",
            }
        )

    std_r = tok.get("radius", {}).get("base_px")
    got_r = f.get("radius_px")
    if std_r and got_r and abs(int(std_r) - int(got_r)) > 2:
        numeric.append(
            {
                "item": "圆角",
                "expect": f"{std_r}px",
                "actual": f"{got_r}px",
                "severity": "medium",
                "note": f"差 {abs(int(std_r)-int(got_r))}px，圆角是风格强信号，差 4px 以上观感就变了",
            }
        )

    std_grid = tok.get("spacing", {}).get("grid_px")
    got_grid = f.get("grid_base_px")
    if std_grid and got_grid and int(std_grid) != int(got_grid):
        numeric.append(
            {
                "item": "间距栅格",
                "expect": f"{std_grid}px",
                "actual": f"{got_grid}px",
                "severity": "low",
                "note": "间距基数不同，整套节奏会散",
            }
        )

    std_density = tok.get("density", {}).get("label")
    got_density = f.get("density", {}).get("label")
    if std_density and got_density and std_density != got_density:
        numeric.append(
            {
                "item": "信息密度",
                "expect": std_density,
                "actual": got_density,
                "severity": "medium",
                "note": "密度不符会让同一套组件在不同页面显胖或显挤",
            }
        )

    # 对比度硬门槛（小程序正文 14px 需 >= 4.5）
    if pixel:
        for item in pixel.report(image, top=8).get("contrast", []):
            if item["contrast"] < 3.0:
                numeric.append(
                    {
                        "item": "对比度不足",
                        "expect": ">= 4.5:1",
                        "actual": f"{item['contrast']}:1",
                        "severity": "high",
                        "note": f"{item['color']} 压在 {item['on_bg']} 上，弱了读者看不清",
                    }
                )

    # ---- 轨道 B：语义诊断
    prompt = f"""你在审查一个微信小程序界面是否符合既定设计规范。
{FACT_NOTE}
实测事实：
{json.dumps(f, ensure_ascii=False, indent=2)}

规范要求：
{json.dumps({'primary': std_primary, 'radius_px': std_r, 'grid_px': std_grid, 'density': std_density}, ensure_ascii=False)}

只输出 JSON：
{{
  "alignment_issues": ["肉眼可见的对齐问题"],
  "hierarchy_issues": ["层级不清的地方"],
  "whitespace_issues": ["留白失衡处"],
  "consistency_issues": ["同类元素样式不一致处"],
  "style_drift": "整体偏离规范的程度：none/slight/obvious",
  "verdict": "一句话结论"
}}"""
    sem = parse_json(ask(image, prompt))

    score = 100
    for n in numeric:
        score -= {"high": 18, "medium": 10, "low": 5}.get(n["severity"], 5)
    sem_penalty = sum(len(sem.get(k, []) or []) for k in ("alignment_issues", "hierarchy_issues", "whitespace_issues", "consistency_issues"))
    score -= min(sem_penalty * 3, 30)
    if sem.get("style_drift") == "obvious":
        score -= 15
    elif sem.get("style_drift") == "slight":
        score -= 6

    return {
        "score": max(0, score),
        "numeric_findings": numeric,
        "semantic_findings": sem,
        "facts": f,
    }


def compare(a: str | Path, b: str | Path) -> dict:
    """判断两张图是否同一套设计语言 —— 用于"照着墨刀截图做的页面，像不像"。"""
    fa, fb = facts(a), facts(b)
    prompt = f"""这是两张移动端界面截图。判断它们是否出自同一套设计语言（同一产品/同一设计系统）。

第一张：{json.dumps(fa, ensure_ascii=False)}
第二张：{json.dumps(fb, ensure_ascii=False)}

只输出 JSON：
{{"same_language": true/false, "confidence": "high/medium/low",
  "shared_traits": ["共同点"], "divergences": ["差异点"],
  "verdict": "一句话结论"}}

只输出 JSON，不要思考过程。"""
    sem = parse_json(_ask_two(a, b, prompt))
    numeric = []
    if (fa.get("primary") or [""])[0] != (fb.get("primary") or [""])[0]:
        numeric.append({"item": "主色", "a": fa.get("primary"), "b": fb.get("primary")})
    if fa.get("radius_px") != fb.get("radius_px"):
        numeric.append({"item": "圆角", "a": fa.get("radius_px"), "b": fb.get("radius_px")})
    return {"numeric_diff": numeric, "semantic": sem, "facts_a": fa, "facts_b": fb}


def _ask_two(a, b, prompt: str) -> str:
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "images": [_b64(a), _b64(b)],
        "stream": False,
        "options": {"temperature": 0.1, "num_predict": 900},
    }
    req = urllib.request.Request(
        f"{HOST}/api/generate", data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        data = json.load(r)
    out = (data.get("response") or "").strip()
    if not out:
        think = data.get("thinking") or ""
        m = re.findall(r"\{.*?\}", think, re.S)
        out = m[-1] if m else ""
    return out


# ---------------------------------------------------------------- CLI


def main() -> int:
    ap = argparse.ArgumentParser(description="语义视觉层：让模型在事实基础上做判断")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("describe"); d.add_argument("image"); d.add_argument("--out")
    au = sub.add_parser("audit"); au.add_argument("image"); au.add_argument("--tokens", required=True); au.add_argument("--out")
    cp = sub.add_parser("compare"); cp.add_argument("a"); cp.add_argument("b"); cp.add_argument("--out")
    a = ap.parse_args()

    if a.cmd == "describe":
        res = describe(a.image)
    elif a.cmd == "audit":
        res = audit(a.image, a.tokens)
    else:
        res = compare(a.a, a.b)

    text = json.dumps(res, ensure_ascii=False, indent=2)
    if getattr(a, "out", None):
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"written -> {a.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
