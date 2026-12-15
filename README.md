# modao-mp-ui · 墨刀小程序视觉规范

> 让微信小程序界面长得像墨刀原型那样干净，**并且能证明它像**。

一套面向微信小程序（WXML/WXSS）的视觉规范 + 三层校验引擎。所有数值不是拍脑袋定的，
而是从墨刀素材广场 **10 个成品模板 / 8 个行业 / 100 页 / 18,659 个元素** 的 DOM computed style
里实测蒸馏出来的——一致的部分写成铁律，不一致的部分如实告诉你「这没有共识，需要你来定」。

**English**: A WeChat mini-program visual system distilled from 10 Modao mobile-app templates
across 8 industries (100 pages, measured from DOM computed styles), with three-layer
verification: `tokens.json` as the single source of truth, `lint.py` for static style auditing,
`pixel.py` / `vl.py` for screenshot-based measurement and semantic review. Ships 7 ready-to-copy
WXML component templates and token-override presets for TDesign / Vant / WeUI.
See [English summary](#english-summary) at the bottom.

---

## 它解决什么问题

「照着原型做小程序」有三个坑：

1. **凭记忆写色值会飘** —— 同一个红，写着写着就变成另一个红；
2. **看图说话会瞎猜** —— 多模态模型对蓝色按钮一律回答 `#1890FF`，理由是「蓝色通常是这个值」，不是从像素里取的；
3. **代码跑偏了没人发现** —— 随手一个 `padding: 17rpx`、一段重阴影，肉眼一时看不出，一屏屏攒下来就散了。

所以这套规范立了两条铁律，配三层校验：

- **铁律一：先取事实，再做判断。** 任何「这是什么颜色 / 多大圆角」的问题必须先跑 `pixel.py`，禁止让模型凭图回答。
- **铁律二：能静态查的，不要等截图。** 色值、间距、圆角、阴影都在代码里写着，`lint.py` 秒级查完。

## 三层校验

| 层 | 工具 | 输入 | 查什么 | 耗时 |
|---|---|---|---|---|
| **事实层** | `tokens.json` + `styles/mp.wxss` | —— | 唯一数值来源：颜色/字阶/圆角/间距/阴影 | —— |
| **代码层** | `scripts/lint.py` | WXSS / WXML | 硬编码色、非 8 倍数间距、圆角混档、阴影过重、渐变、emoji、`1rpx` 边框、悬空类名、内联样式 | < 1s |
| **图像层** | `scripts/pixel.py` | 截图 | 精确色值、色板角色、圆角、间距栅格、对比度（不靠模型猜） | 1~3s |
| **语义层** | `scripts/vl.py` | 截图 + 事实 | 组件是什么、层级清不清、留白失衡、像不像 | 15~40s |

交付口径：**代码层必须 100 分，图像层必须 ≥ 80 分**；`lint.py` 只要有一条 `error` 即不通过（退出码 1），分数再高也不行。

## 快速开始

### 作为 AI Agent 技能安装

把整个目录放进你的 Agent 技能目录（如 Claude Code 的 `.claude/skills/`、Hermes 的 `skills/`），
`SKILL.md` 会自动作为技能说明被加载，触发词包括：小程序 UI、小程序界面设计、照着墨刀做、
墨刀风格、WXSS、rpx、界面审查、像不像墨刀。

也可以当独立工具箱用，不依赖任何 Agent：

```bash
# 代码层审查（纯静态，秒级，交付前必跑）
python scripts/lint.py pages/ --min-score 80
python scripts/lint.py pages/ --json        # 输出 JSON，可接 CI

# 图像层：从截图反推精确事实（像素级，不猜）
python scripts/pixel.py report   设计稿.png          # 全量体检：色板/圆角/间距/密度
python scripts/pixel.py colors   设计稿.png --top 15  # 角色化色板
python scripts/pixel.py contrast 设计稿.png          # 对比度

# 语义层：需要本机 ollama qwen3-vl:8b（127.0.0.1:11434）
python scripts/vl.py describe 截图.png                # 这张图在表达什么
python scripts/vl.py audit    截图.png --tokens tokens.json   # 双轨打分 0-100
python scripts/vl.py compare  参考.png 成品.png       # 像 / 不像

# 校准：从一批组件截图批量反推 token 并回写
python scripts/calibrate.py 组件截图目录/ --write
```

### 依赖

- Python ≥ 3.10（用了 `str | Path` 语法）；图像层用 Pillow，无其它第三方依赖
- 语义层另需本机 [ollama](https://ollama.com) + `qwen3-vl:8b`（可选，不影响前三层）

## 做新页面的工作流

1. 读 `tokens.json` —— 所有数值从这里取，不自创；
2. 先定两件事（实测没有共识，必须项目自己拍板）：
   - **主色**：从品牌来。拿不准就用高饱和蓝（实测 6/10 模板是蓝），不要渐变；
   - **圆角派系**：`--r-sharp`（8rpx，锐）还是 `--r-soft`（20rpx，柔），**同一屏只能选一档**；
3. 在 `app.wxss` 里 `@import "styles/mp.wxss"`；
4. 从 `components/` 挑模板拼装，别从空白 WXSS 开始；
5. 不写内联 style，用工具类（`.row` `.mt-sm` `.flex-1` `.ellipsis`）；
6. 交付前跑 `lint.py`，必须 100 分。

## 组件模板（直接抄，不要重写）

| 文件 | 内容 | 什么时候用 |
|---|---|---|
| `components/card-list.wxml` | 卡片列表页（含空态、骨架屏、底部主操作） | 内容列表、待办、订单 |
| `components/list-cell.wxml` | 设置项 / 键值对列表 | 设置页、详情页、个人中心 |
| `components/form.wxml` | 输入 / 选择器 / 开关 / 校验提示 | 表单提交、编辑资料 |
| `components/button.wxml` | 按钮五个档位 + 加载/禁用 | 任何页面 |
| `components/dialog.wxml` | 确认弹窗 / 底部操作层 / 轻提示 | 删除确认、多选一 |
| `components/tabbar.wxml` | 自定义 tabBar（含安全区与占位） | 需要凸起按钮或角标时 |
| `components/search-filter.wxml` | 搜索框 + 筛选胶囊 + 结果列表 | 课程库、商品列表 |

每个模板末尾附「规范对照」，写完可以逐条对。

## 图标体系

对 6 个模板 / 14 页专项探测：**282 个 svg、图标字体 0 家**，fill 以白/墨/灰阶/品牌色四类为主，
**没有一个自定义杂色**。结论：矢量图标库可行，但只能单色、必须跟主题走。

小程序没有 `<svg>` 标签，默认方案是 **CSS mask + `currentColor`**（任意改色），
图标库选 [Remix Icon](https://remixicon.com) 的 fill 版（Apache-2.0，许可允许闭源商用）。
SMIL 动画和 svg 内嵌 keyframes 在小程序里**都不执行**，能用的是外层容器 CSS 动画和 Lottie。
完整方案、data URI 编码坑（`#` 必须写 `%23`）、批量转换脚本见 `refs/icons.md`。

## 第三方组件库 preset

项目已决定用 TDesign / Vant / WeUI 时，**不要手改组件**（升级一次全丢），
用 `presets/` 里的变量覆盖，且 import 顺序必须是「库 → 本项目 → preset」——
排前面等于没写，而且**不报错**（这是本目录最花时间的一个坑）。

```css
@import "tdesign-miniprogram/theme/index.wxss";  /* 1 库的默认值 */
@import "/styles/mp.wxss";                       /* 2 本项目变量 */
@import "/presets/tdesign.wxss";                 /* 3 覆盖，必须最后 */
```

- **TDesign**：变量有三层，改最上层会出现「按钮新色、滑块老色」，要改叶子；
- **WeUI**：默认值挂在 `[data-weui-theme="light"]`，只写 `page` 盖不住；
- **Vant**：没有全局变量，默认主色自己就不统一（按钮绿 `#07C160`、tabBar 蓝 `#1989FA`）。

```bash
python presets/verify-presets.py --root ./node_modules   # 变量名未命中会报名字并 exit 1
python presets/gen-palette.py 3B90FF --css               # 换主色时重算色阶
```

## 小程序专属约束速查

| 约束 | 值 | 原因 |
|---|---|---|
| 单位 | 一律 rpx，基准 750 设计稿 | 375pt 截图 1pt = 2rpx，8pt 栅格 = 16rpx |
| 胶囊避让 | 右上角预留 174rpx | 自定义导航栏必须让开微信胶囊 |
| 安全区 | `env(safe-area-inset-bottom)` | iPhone 底部横条会压住 tabBar |
| 原生组件 | map/video/canvas 永远在最上层 | 弹窗要用 `cover-view` |
| 1px 边框 | 写 `1px` 不写 `1rpx` | 1rpx 在多数机上被压成 0 |
| 最小触控 | 88rpx（44px）热区 | 低于这个尺寸手指点不准 |
| 正文下限 | 24rpx（12px），默认 28rpx | 再小就吃力了 |
| 长文本 | `flex:1` 必须配 `min-width:0` | 否则长标题把整行撑破 |

## 仓库结构

```
modao-mp-ui/
├── SKILL.md               # 技能说明（安装为 Agent skill 时自动加载）
├── tokens.json            # 唯一事实来源（含 lint 规则段）
├── styles/mp.wxss         # 可直接 @import 的变量、基础类与工具类
├── components/*.wxml      # 7 组组件/页面模板
├── scripts/
│   ├── lint.py            # 代码层静态审查（秒级）
│   ├── pixel.py           # 图像层精确测量（像素取值，不猜）
│   ├── vl.py              # 语义层（ollama qwen3-vl:8b）
│   ├── calibrate.py       # 批量反推 token 并回写
│   └── distill/           # 蒸馏脚本：从墨刀预览页 DOM 采 computed style
├── presets/               # TDesign / Vant / WeUI 三套 token 覆盖 + 生成/校验脚本
├── tests/                 # 阴性对照（故意违规样本，防审查器假绿）+ 渲染验证
├── refs/                  # 实测报告与证据链
└── samples/               # 校准用组件截图放这里
```

## 溯源与边界（诚实声明）

**数据来源**

- v0.4.0 起基于墨刀素材广场 10 个成品模板 / 8 个行业 / 100 页 / 2,970 个候选块的 DOM 实测，
  完整证据链见 `refs/distill-v2-10tpl.md`；
- 判断口径一律用「模板覆盖数 n/10」，不用绝对次数（大模板会把次数放大几十倍）；
- v0.2.0 及更早的色板来自墨刀营销页，**是错的**，已全部替换——营销页 ≠ 产品界面。

**明确没测到的**：图片比例、真实间距节奏（原型本身无栅格）、交互动效、暗色模式
（10 个模板全浅色）、Android 下 rpx 表现。

**边界**

- 只提取视觉规律，**不使用墨刀的任何素材**：图标、插画、模板源文件、字体文件均未打包；
- 本项目与墨刀（modao.cc）无任何隶属或合作关系，名称仅描述兼容的视觉风格；
- 组件模板全部为本项目自写实现；图标库 Remix Icon 为 Apache-2.0 许可；
- 不覆盖 Web 门户、后台管理台场景。

## English Summary

**modao-mp-ui** is a WeChat mini-program visual system distilled from 10 Modao
mobile-app templates across 8 industries — 100 pages, 18,659 elements, measured
from DOM computed styles (not guessed). It ships:

- **`tokens.json`** — the single source of truth for colors, type scale, radius, spacing and shadows;
- **`scripts/lint.py`** — instant static audit of WXSS/WXML (hardcoded colors, off-grid spacing, mixed radii, heavy shadows, gradients, `1rpx` borders, inline styles…), CI-friendly `--json`;
- **`scripts/pixel.py`** — pixel-exact measurement from screenshots (palette roles, radius, spacing rhythm, contrast), because VLMs guess colors;
- **`scripts/vl.py`** — semantic review via local ollama `qwen3-vl:8b` (what is this screen, is hierarchy clear, does it look alike), scores 0–100;
- **7 copy-ready WXML component templates** (card list, list cell, form, button, dialog, tab bar, search+filter);
- **Token-override presets** for TDesign / Vant / WeUI with verified variable names and import-order pitfalls;
- **An icon system** based on CSS mask + `currentColor` (single-color vectors only — that is what real prototypes do), using Remix Icon (Apache-2.0).

Findings are honest: what is consistent across all 10 templates is enforced as rules;
what is not (primary color, radius "sharp vs soft" polarity, spacing) is flagged as a
project decision instead of being presented as a fake standard. No Modao assets are
included — only measured visual rules. Not affiliated with Modao (modao.cc).

```bash
python scripts/lint.py pages/ --min-score 80   # static audit, < 1s
python scripts/pixel.py report shot.png        # pixel-exact facts
python scripts/vl.py audit shot.png --tokens tokens.json   # semantic score, needs ollama
```

License: MIT.

## License

[MIT](./LICENSE) © 2026 田老师 / WorkBuddy
