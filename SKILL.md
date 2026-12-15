---
name: modao-mp-ui
display_name: "墨刀小程序视觉规范"
display_name_en: "Modao Mini-Program Visual System"
description: "把墨刀移动端原型的视觉语言蒸馏成可执行的小程序设计规范，带三层校验：tokens.json 定事实、lint.py 查代码是否跑偏（不需截图）、pixel.py+vl.py 查截图是否跑偏。产出微信小程序（WXML/WXSS）界面。触发词：小程序UI、小程序界面设计、照着墨刀做、墨刀风格、微信小程序样式、rpx、WXSS、界面审查、像不像墨刀。"
description_zh: "面向微信小程序的视觉规范 + 双层审查引擎，数值来自 10 个墨刀成品模板 / 8 个行业 / 100 页的 DOM 实测。代码层用 lint.py 查硬编码色、间距是否成栅格、圆角是否混档、阴影是否过重（纯静态，秒级）；图像层用 pixel.py 读精确色值/圆角/间距（不靠模型猜），vl.py 判断组件语义与层级。含 7 组可直接抄的组件模板，图标体系（CSS mask + currentColor，单色矢量跟主题走），以及 TDesign / Vant / WeUI 三套组件库的 token 覆盖 preset。"
description_en: "A WeChat mini-program visual system distilled from 10 Modao templates across 8 industries (100 pages, measured from DOM computed styles) with three-layer verification: tokens.json as source of truth, lint.py for static style auditing, pixel.py/vl.py for screenshot-based measurement and semantic review. Ships 7 ready-to-copy WXML component templates."
category: design
version: 0.6.0
author: 田老师 / WorkBuddy
tags: [miniprogram, wechat, ui, wxss, visual-audit, vision, modao, lint]
---

# 墨刀小程序视觉规范

> 一句话定位：**让小程序界面长得像墨刀原型那样干净，并且能证明它像。**

## 零、为什么要有这个技能

**10 个不同行业的成熟小程序模板（电商 / 教育×2 / 医疗 / 旅游 / 办公 / 生活 / 体育 / AI / 政务，
共 100 页）**实测下来，有一半的东西高度一致，另一半完全不一致 —— 分清这两半，是这套规范的全部价值：

**一致的（可以照着做）**

| 结论 | 覆盖 |
|---|---|
| 主文字 `#101010` | 10/10 模板，993 次 |
| 正文 14px / 辅助 12px | 10/10 模板 |
| 行高 = 字号 × 1.4 | 6 个档位全部落在 1.38–1.44 |
| 字重只用 400 / 700 | 400 覆盖 10/10、700 覆盖 9/10 |
| 纯白底 + 中性灰描边 `#BBBBBB` | 白底 10/10，描边 6/10 |
| 完全可以不用阴影 | **100 页里 75 页零阴影** |
| 系统字体，不加载字体文件 | 10/10 |

**不一致的（不能写死）**

| 项目 | 实测 |
|---|---|
| 主色 | 10 个模板 10 个色（蓝 6 / 红 2 / 橙 1 / 绿 1），共同点只有「高饱和 + 不用渐变」 |
| 圆角 | 4px 9/10 与 10px 7/10 **双极**，分「锐派 / 柔派」，不是单一主力 |
| 间距 | 最大模板覆盖只有 3/10，次数个位数 —— 这批原型根本没有栅格 |
| 按钮高度 | 28–42px 之间乱飞，最大覆盖 4/10 |

所以本技能的 `tokens.spacing` 是**我们给的约束**，不是从样本学来的规律，文件里已如实标注。
把这层区分讲清楚，比给一堆看起来权威的数字更有用。

但"照着做"有三个坑：

1. **凭记忆写色值会飘。** 同一个红，写着写着就变成另一个红。
2. **看图说话会瞎猜。** 多模态模型读不出精确色值 —— 实测它对蓝色按钮一律回答 `#1890FF`，理由是"蓝色通常是这个值"，而不是从像素里取的。
3. **代码跑偏了却没人发现。** 页面上随手写个 `padding: 17rpx`、一个 `1rpx` 边框、一段重阴影，肉眼一时看不出，一屏屏攒下来就散了。

所以本技能立了两条铁律，配三层校验。

## 一、铁律

**铁律一：先取事实，再做判断。**

```
截图 ──► pixel.py ──► 精确事实（色值/圆角/间距/密度）
                          │
                          ├─► 喂进 prompt 作为锚点
                          ▼
                    vl.py ──► 语义判断（组件是什么/层级清不清/偏不偏）
```

任何"这是什么颜色/多大圆角"的问题，必须先跑 `pixel.py`，禁止让模型凭图回答。

已验证的反例：`vl.py` 单独看登录页会说"主色 #1890FF"（蒙对，因为那是 Ant Design 默认蓝）；
换一张墨刀紫的图，它照样会说 #1890FF 或 #4A90E2 —— 它在套训练印象。

**铁律二：能静态查的，不要等截图。**

色值有没有越界、间距是否成栅格、圆角混没混档、阴影超没超重 ——
这些都在代码里写着，`lint.py` 秒级就能查完。截一张图再让模型看，既慢又不准。

## 二、三层校验各管什么

| 层 | 工具 | 输入 | 查什么 | 耗时 |
|---|---|---|---|---|
| **事实层** | `tokens.json` + `styles/mp.wxss` | —— | 唯一数值来源。颜色/字阶/圆角/间距/阴影全在这 | —— |
| **代码层** | `scripts/lint.py` | WXSS / WXML | 硬编码色、非 8 倍数间距、圆角超 3 种、阴影透明度 >25%、渐变、emoji、字号越界、`1rpx` 边框、悬空类名、内联样式 | < 1s |
| **图像层** | `scripts/pixel.py` | 截图 | 精确色值、色板角色、圆角、间距栅格、对比度 | 1~3s |
| **语义层** | `scripts/vl.py` | 截图 + 事实 | 组件是什么、层级清不清、留白失衡、像不像 | 15~40s |

交付前 **代码层必须 100 分，图像层必须 ≥80 分**。

## 三、什么时候用

- 要**新做**一个微信小程序页面 / 组件
- 要把**已有的页面**改得像这套规范
- 要**审查**做出来的界面是否跑偏（有代码就 lint，有截图就 audit）
- 拿到设计稿/截图，想**反推**出可用的 token
- 触发词：小程序 UI、小程序界面、照着墨刀做、墨刀风格、WXSS、rpx、界面审查、像不像

不适用：纯 Web 门户、后台管理台（用 ui-ux-pro-max 或 interface-design）。

## 四、工作流

### A. 设计新页面

1. 读 `tokens.json` —— 颜色、字阶、圆角、间距、阴影全部从这里取，不自创
2. **先定两件事**（这两项实测没有共识，必须你来决定）：
   - 主色：从品牌来。拿不准就用高饱和蓝（实测 6/10 的模板是蓝，208–223°），不要渐变
   - 圆角派系：`--r-sharp`（8rpx，锐）还是 `--r-soft`（20rpx，柔）。**同一屏只能选一档**
3. 读 `styles/mp.wxss` —— 已写好的 CSS 变量与基础类，在 `app.wxss` 里 `@import`
4. 从 `components/` 里挑模板拼装，别从空白 WXSS 开始
5. 写的时候**不写内联 style**，用工具类（`.row` `.mt-sm` `.flex-1` `.ellipsis`）
6. 交付前跑 `lint.py`，必须 100 分

### B. 审查已有代码

```bash
python scripts/lint.py 小程序项目/ --min-score 80
```

输出 `文件:行号 [规则] 说明`，直接定位到行。`--json` 可接 CI。

### C. 从截图反推 token（校准用）

```bash
python scripts/pixel.py report 设计稿.png --out refs/probe.json
```

看 `palette`（角色化色板）、`radius`、`rhythm`、`density`，填进 `tokens.json`。

**`radius_px` / `base_px` 返回 `null` 是正常结果** —— 意味着这张图里量不出来，
不是脚本坏了。此时换一张组件更规整的图，不要自己编数填进去。

### D. 理解一张界面在做什么

```bash
python scripts/vl.py describe 截图.png
```

输出组件清单、布局模式、层级判断、密度感受、留白问题、风格关键词。
颜色部分会被自动喂进 pixel 层的实测事实，不会跑偏。

### E. 审查做出来的界面（截图）

```bash
python scripts/vl.py audit 截图.png --tokens tokens.json
```

双轨结果：数值比对（程序）+ 语义诊断（模型），最后给 0–100 分。
**低于 80 不要交付。** 但如果 lint 已经 100 分，这里主要看"像不像"，不用再纠结色值。

### F. 判断"像不像"

```bash
python scripts/vl.py compare 参考图.png 我的界面.png
```

回答一个问题：这两张是不是同一套设计语言。做还原时用它自检。

## 五、单位换算（v0.1.0 栽在这里，务必看清）

小程序只有一个单位体系：**rpx，基准 750。**

| 场景 | 换算 |
|---|---|
| 750 宽设计稿上量到 1px | = **1rpx**，量多少写多少 |
| 375pt 截图（或 CSS px） | 1pt = **2rpx** |
| 8pt 栅格 | = **16rpx** |
| 14px 正文 | = **28rpx** |
| 12px 说明 / 密集页正文 | = **24rpx** |
| 4px 圆角（锐派） | = **8rpx** |
| 10px 圆角（柔派） | = **20rpx** |

**不要把 px 数字直接填进任何 `_rpx` 字段。**
v0.1.0 的 `typography.caption = 14` 就是这个错误 —— 折成真机只有 7px，肉眼根本读不了。
现在 `tokens.json` 里同时给了 `scale_rpx` 和 `scale_real_px` 两栏对照，填之前对一眼。

## 六、小程序专属约束（和 Web 完全不同）

| 约束 | 具体值 | 为什么 |
|---|---|---|
| **rpx 基准** | 750 设计稿宽 | 不同屏宽自动缩放，不用写媒体查询 |
| **胶囊避让** | 右上角预留 174rpx | 自定义导航栏必须让开微信胶囊，否则标题被盖 |
| **安全区** | `env(safe-area-inset-bottom)` | iPhone 底部横条会压住 tabBar 和固定按钮 |
| **原生组件层级** | map/video/canvas 永远在最上层 | 普通 `view` 盖不住，弹窗要用 `cover-view` |
| **1px 边框** | 写 `1px` 而不是 `1rpx` | 1rpx 在多数机上被压成 0，边框直接消失 |
| **最小触控** | 88rpx（44px） | 低于这个尺寸手指点不准；卡片内次级操作可到 64rpx。注意这是**热区**，实测按钮视觉高度只到 56–84rpx，靠 padding 补热区即可 |
| **正文下限** | 24rpx（12px） | 实测：默认 28rpx；医疗/信息平台/AI 这类高密度页正文就是 12px。再小就吃力了 |
| **导航栏高度** | 88rpx（实测 80–92） | 10 模板实测 40–46px，中位 43px；自定义导航栏按 88rpx 做 |
| **tabBar 高度** | 100rpx + 安全区 | 实测内容区 49–52px，加底部安全区约 83–88px |
| **长文本** | `flex:1` 必须配 `min-width:0` | 否则长标题把整行撑破，这是小程序高频坑 |

### 6.1 图标：可以用矢量库，但只能单色

对 6 个模板 / 14 页做了专项探测，**282 个 `<svg>`、`<use>` 引用 0 个、图标字体 0 家**
（页面里的 Font Awesome 是墨刀编辑器自己的 UI，`status` 全 `unloaded`）。
fill 374 次 vs stroke 126 次 —— **面性图标为主**，约 3:1。

最关键的是色值：282 个 svg 的 fill 去重后只落在四类 —— 白（146 次，压在色块上反白）、
墨色（`#000`/`#2C2C2C`/`#333`/`#101010`，306 次）、灰阶（`#999`/`#AAA`/`#ABB0B9`/`#DDD`，240 次）、
品牌色（每家 1 个）。**没有一个自定义杂色。**

所以「用矢量图标库、让它跟主色一致」是成立的，这正是原型的做法。但小程序没有 `<svg>` 标签，
承载方式要换：

| 方式 | 能改色 | 什么时候用 |
|---|---|---|
| **CSS mask + `currentColor`** | ✅ 任意色 | **默认**，`.icon` 已实现好，直接加 `.icon-xxx` 补 mask-image |
| iconfont 字体 | ✅ 任意色 | 图标 > 40 个、体积敏感；字体只能 base64 或走 `wx.loadFontFace` |
| `<image>` 直出 | ❌ 一份图一个色 | 彩色/多色图标、插画、空状态图 |

图标库选 **Remix Icon 的 fill 版**（Apache-2.0，2900+，line/fill 双套）——实测面性为主最贴，
且许可允许闭源商用。**iconfont 上的图标由用户上传、授权链不明**，对外交付有侵权风险；
非要用就只当素材来源，下 SVG 自己转 mask，别直接引它的字体文件。

**动画要泼冷水**：SMIL（`<animate>`）和 svg 内嵌 `<style>@keyframes` 在小程序里**都不执行** ——
没有内联 svg 标签，`<image>`/mask 加载的 svg 又是独立文档。能用的只有两种：

- **外层容器 CSS 动画**（`transform`/`opacity`）—— 转、闪、缩、淡，覆盖 90% 场景，`.icon--spin` / `.icon--breathe` 已给
- **Lottie**（`lottie-miniprogram`，canvas 2d，库约 50KB）—— 只有「路径变形」「多图层时序」才值得上

完整方案、data URI 编码坑（`#` 必须写成 `%23`）、批量转换脚本见 `refs/icons.md`。

## 七、反模式（lint 会直接标红）

| 反模式 | 检测方式 |
|---|---|
| 紫蓝渐变大面积铺底 | `forbid_gradient` |
| 重阴影（透明度 > 25%） | `shadow_max_alpha` |
| 同一屏 3 种以上圆角 | `radius_variants` |
| 间距不是 8 的倍数 | `off_grid` |
| 正文小于 24rpx | `font_min` |
| 行高用 1.5 以上 | 人工（实测一致为 1.4） |
| 用 emoji 当图标 | `forbid_emoji`（人工） |
| `1rpx` 画边框 | `forbid_1rpx_border` |
| 纯居中卡片堆叠，没有信息层级 | 人工 / `vl.py` |
| 色板外的自创颜色 | `hardcoded_color` |
| 内联 style 绕开规范 | `inline_style` |

## 八、组件库（直接抄，不要重写）

| 文件 | 内容 | 什么时候用 |
|---|---|---|
| `components/card-list.wxml` | 卡片列表页（含空态、骨架屏、底部主操作） | 内容列表、待办、订单 |
| `components/list-cell.wxml` | 设置项 / 键值对列表 | 设置页、详情页、个人中心 |
| `components/form.wxml` | 输入 / 选择器 / 开关 / 校验提示 | 表单提交、编辑资料 |
| `components/button.wxml` | 按钮五个档位 + 加载/禁用 | 任何页面 |
| `components/dialog.wxml` | 确认弹窗 / 底部操作层 / 轻提示 | 删除确认、多选一 |
| `components/tabbar.wxml` | 自定义 tabBar（含安全区与占位） | 需要凸起按钮或角标时 |
| `components/search-filter.wxml` | 搜索框 + 筛选胶囊 + 结果列表 | 课程库、商品列表 |

每个模板末尾都附「规范对照」，写完可以逐条对。

### 8.1 用第三方组件库时：拿 preset 覆盖，别去改组件

如果项目已经决定用 TDesign / Vant / WeUI，**不要手改它们的组件代码**——
升级一次全丢。正确做法是在 `app.wxss` 里覆盖它们的 CSS 变量，
`presets/` 已经把三套都写好了：

| 库 | 什么时候选 | preset |
|---|---|---|
| **TDesign**（腾讯，1.18.0） | 新项目默认选它。唯一还在积极发版的，组件最全 | `presets/tdesign.wxss` |
| **Vant Weapp**（有赞，1.11.7） | 电商 / 交易类，组件最多、社区最大。但 2024-10 后没再发版 | `presets/vant.wxss` |
| **WeUI**（微信官方，1.5.6） | 给甲方交付、要「像微信原生」。组件少，高级交互得自己写 | `presets/weui.wxss` |

```css
/* app.wxss —— 顺序不能反 */
@import "tdesign-miniprogram/theme/index.wxss";   /* 1 库的默认值 */
@import "/styles/mp.wxss";                        /* 2 本项目变量 */
@import "/presets/tdesign.wxss";                  /* 3 覆盖，必须最后 */
```

排前面等于没写，而且**不报错**——这是本目录最花时间的一个坑。

三个必须知道的差异：

- **TDesign 的变量有三层**：`--td-brand-color` → `--td-primary-color-7` → `--td-brand-color-7`。
  改最上层只有一部分组件变，会出现「按钮新色、滑块老色」。要改叶子。
  而且它的主题块包在 `@media (prefers-color-scheme: light)` 里，
  媒体查询没命中时库的变量链根本不存在，preset 已额外补两行保险。
- **WeUI 的默认值挂在 `[data-weui-theme="light"]` 上**，属性选择器权重高于 `page`。
  页面根节点带这个属性时，只写 `page` 盖不住。preset 的选择器已是 `page, [data-weui-theme="light"]`。
- **Vant 没有全局变量**（474 个全是组件前缀），且默认主色自己就不统一：
  按钮绿 `#07C160`、tabBar / 开关 / 单选是蓝 `#1989FA`。只改按钮会得到拼盘。

变量名不靠记忆，直接对库源码比对：

```bash
python presets/verify-presets.py --root ./node_modules   # 未命中会报名字并 exit 1
```

换主色时色阶要重算（TDesign 10 档、WeUI 5 档），别只手改基准那一档：

```bash
python presets/gen-palette.py 3B90FF --css
```

**覆盖不到**：Vant 单元格分隔线（没有 `--cell-border-color` 这个变量，写死在 wxss 里）、
WeUI 按钮圆角、TDesign 按钮高度（由 `size` 属性决定）。这三处只能 `custom-class` 或自己写。

## 九、命令速查

```bash
# 代码层（快，纯静态，交付前必跑）
python scripts/lint.py                      # 审本技能自己的产物
python scripts/lint.py pages/ --min-score 80
python scripts/lint.py pages/ --json        # 接 CI
```

**判定口径**：`--min-score` 只是分数门槛（默认 80），但**只要有一个 `error` 就算不通过**（退出码 1），
哪怕分数还有 90。因为单条 error 只扣 10 分，而一条 `svg_data_uri_unescaped` 能让整块图标不显示
—— 只看分数会放过这种致命问题。

```bash
# 事实层（快，纯计算）
python scripts/pixel.py report   图.png              # 全量体检
python scripts/pixel.py colors   图.png --top 15     # 色板+角色分类
python scripts/pixel.py radius   图.png              # 圆角
python scripts/pixel.py rhythm   图.png              # 间距栅格
python scripts/pixel.py contrast 图.png              # 对比度

# 语义层（慢，需 ollama qwen3-vl:8b，单图 15~40s）
python scripts/vl.py describe 图.png
python scripts/vl.py audit    图.png --tokens tokens.json
python scripts/vl.py compare  参考.png 成品.png

# 校准 token（拿到墨刀组件图后）
python scripts/calibrate.py 组件截图目录/ --write
```

## 十、文件说明

| 文件 | 作用 |
|---|---|
| `tokens.json` | 唯一事实来源。含 `lint` 段，审查规则也在这改 |
| `styles/mp.wxss` | 可直接 @import 的变量、基础类与工具类 |
| `components/*.wxml` | 7 组组件/页面模板，附规范对照 |
| `scripts/lint.py` | 代码层静态审查 |
| `scripts/pixel.py` | 图像层精确测量 |
| `scripts/vl.py` | 图像层语义判断 |
| `scripts/calibrate.py` | 从一批截图批量反推并回写 tokens |
| `tests/fixtures/` | 阴性对照样本（故意违规），用于验证审查器没假绿（当前 13/100） |
| `tests/icon-demo.html` | 图标方案渲染验证页，含「`#` 未编码」的阴性对照，浏览器直接打开就能看 |
| `tests/icon-ok/` `tests/icon-bad/` | data URI 编码规则的阴/阳对照（`icon-bad` 应报 90 分 + exit 1） |
| `presets/tdesign.wxss` `vant.wxss` `weui.wxss` | 三套组件库的 token 覆盖（变量名逐个核对过库源码） |
| `presets/gen-palette.py` | 从一个主色生成 TDesign 10 档 / WeUI 5 档色阶 |
| `presets/verify-presets.py` | 校验 preset 里的变量名在库里是否真实存在（有阴性对照） |
| `presets/README.md` | 选库决策、import 顺序、各库的坑、覆盖不到的地方 |
| `tests/presets-render/` | 渲染验证脚本与前后对比截图（加 preset 到底变没变） |
| `samples/` | 校准用的组件截图放这里 |
| `refs/icons.md` | **图标方案**：282 个 svg 实测 + 三条落地路线 + 动画可行性 + 图标库选型（含版权） |
| `refs/distill-v2-10tpl.md` | **主证据链**：10 模板 / 100 页的完整实测报告（含各模板指纹） |
| `refs/distill-2026-11-10.md` | 首轮 3 模板 / 65 页的报告，保留作为方法演进记录 |
| `refs/calibration-2026-11-10.md` | 逐项取值的推导过程 |

## 十一、溯源与边界

### 数据来源

- **v0.4.0（当前）**：墨刀素材广场 **10 个成品模板 / 8 个行业 / 100 页 / 18,659 个元素 / 2,970 个候选块**，
  读取预览页 DOM 的 computed style。行业覆盖：电商、教育×2、医疗健康、旅游、办公、生活、
  体育运动、AI、政务。每个模板取页面列表前 10 页（页数多的是抽样，不是全量）。
  完整证据链见 `refs/distill-v2-10tpl.md`。
- **v0.3.0**：3 个模板 / 65 页。那版说「4px 圆角是压倒性主力」「间距测不出」，
  扩样本后修正为「4px 与 10px 双极」「间距确实测了，但没有共识」。
  首轮报告保留在 `refs/distill-2026-11-10.md`，作为方法演进的记录。
- **v0.2.0 及更早的色板来自墨刀官网营销页，是错的**：`#6669FF` 是墨刀的品牌色，
  `HarmonyOS Sans SC` 是它官网的字体，12px 圆角是营销页的取值。营销页 ≠ 产品界面，
  这是这类蒸馏最容易翻车的地方，已全部替换。

### 判断口径（很重要）

一律用 **「模板覆盖数 n/10」** 判断，不用绝对次数 —— 大模板（298 页那个）会把次数放大几十倍。
- n ≥ 8/10 → 写进规范，可 lint 强制
- n = 5–7/10 → 作为常用档位提供，不强制
- n ≤ 4/10 → 不写死，只给区间或标注为项目约定

### 明确没测到的

图片比例（墨刀里画成带背景的 div）、
真实间距节奏（原型本身无栅格）、交互动效（需录屏）、暗色模式（10 个模板全浅色）、
Android 下的 rpx 表现。

### 边界

- **只提取视觉规律，不使用墨刀的任何素材**：图标、插画、模板源文件、字体文件均未打包
- 字体：10 个样本全部使用系统字体（PingFang SC），没有一家加载字体文件；本项目同样只写 `font-family`
- 组件模板全部为本项目自写实现
- 阴性对照的意义：`tests/fixtures/` 里那份故意违规的样本必须被报红（当前 13/100），
  否则说明校验器失效 —— 已发生过"假绿"的情况，改完规则就重跑一次
- **图标规则的假绿已踩过一次**：`svg_data_uri_unescaped` 初版正则写成 `[^\"')]*#`，
  排除了单引号，结果在 `xmlns='http://...'` 处就断掉，永远匹配不到 `#`，负例照样 100 分。
  改成 `[^\n]*#` 才报红。**新规则写完必须拿负例跑一遍退出码**
- 本技能不覆盖：Web 门户、后台管理台（用 ui-ux-pro-max 或 interface-design）
