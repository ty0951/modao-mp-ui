# 小程序图标：能不能用矢量图标库？

> 结论先说：**能，而且实测的成熟模板就是这么做的 —— 但必须是单色矢量，颜色跟着文字走。**
> 彩色图标库、SVG 内嵌动画、SMIL，这三样在小程序里都用不了。

---

## 一、先看真实模板怎么做的

对 6 个模板 / 14 页做了专项探测（`scripts/distill/probe-icon.js`），结果：

| 指标 | 实测 |
|---|---|
| 内联 `<svg>` 数量 | 282 个（单页 7–52 个） |
| `<use>` 引用 symbol | **0 个** —— 没有一家用 symbol sprite |
| 图标字体 | **0 家** —— 页面里的 Font Awesome 5 是墨刀编辑器自己的 UI，`status` 全是 `unloaded` |
| 填充 vs 描边 | fill **374** 次 / stroke **126** 次，约 **3:1，面性为主** |
| 主力尺寸 | 25px 30 次、24px 14 次、21px 14 次、18px 12 次、15px 14 次、13px 16 次、10px 14 次 |

**最关键的发现是色值。** 282 个 svg 的 fill 去重后，只落在四类：

| 类别 | 色值 | 次数 | 用途 |
|---|---|---|---|
| 反白 | `#FFFFFF` | 146 | 压在色块/主色底上 |
| 墨色 | `#000000` / `#2C2C2C` / `#333333` / `#101010` | 306 | 主图标 |
| 灰阶 | `#999999` / `#AAAAAA` / `#ABB0B9` / `#DDDDDD` | 240 | 弱化、占位、分割 |
| 品牌色 | 每家 1 个（医疗 `#0379FF` 64 次） | — | 强调、当前选中 |

**没有任何一个自定义杂色。** 这就是「同样色调」的原始做法：图标不自己配色，它继承文字色；只有「强调」时才换成品牌色。

所以你的直觉是对的。下面的问题是：怎么在小程序里做到这一点。

---

## 二、三条落地路线

微信小程序**不支持 `<svg>` 标签**（WXML 里根本没有这个组件），所以原型里的内联 SVG 必须换一种承载方式。

| 路线 | 能改色 | 体积 | 上手成本 | 适用 |
|---|---|---|---|---|
| **A. CSS mask**（推荐） | ✅ 任意色，`currentColor` | 中（每个图标一段 data URI） | 低 | 绝大多数项目 |
| **B. iconfont 字体** | ✅ 任意色，改 `color` | **最小**（几十个图标 ~10KB） | 中（要建字体文件、加字码） | 图标多、体积敏感 |
| **C. `<image>` 直出** | ❌ 一份图一个色 | 小 | 最低 | 彩色/多色图标、插画 |

### 为什么默认选 A

- 小程序没有 svg 标签，但 webview 认 `-webkit-mask`，iOS/Android 都支持
- `background-color: currentColor` 让图标颜色直接继承父级 `color` —— **改主题只需要改一处**
- 一份 svg 源文件走天下，不用为「主色版 / 灰色版 / 白色版」各导一张图
- 换图标库不需要重新生成字体文件

### 什么时候选 B（iconfont）

- 图标总数超过 40 个，data URI 堆在 wxss 里开始影响可读性
- 团队已经有 iconfont 项目，有现成的字体工作流
- 注意：**小程序的 `@font-face` 不能引用本地 `.ttf` 路径**，只能 base64 内嵌，或用 `wx.loadFontFace` 加载 https 字体（要配域名白名单）
- 代价：字体图标在不同安卓机型有基线偏移，要单独调 `line-height`；增删图标必须重新生成整个字体文件

### 什么时候选 C（image）

- **彩色/多色图标**（比如品牌 logo、节日主题图标）—— 这类无法用 mask 单色化
- 静态插画、空状态图
- 代价：不能改色，深色模式或换主题时要重新出图

---

## 三、路线 A 的具体写法

### 底座（已在 `styles/mp.wxss` 里实现）

```css
.icon {
  display: inline-block;
  width: var(--icon-md);       /* 48rpx = 24px，实测主力档 */
  height: var(--icon-md);
  flex-shrink: 0;
  background-color: currentColor;   /* ← 关键：取父级 color */
  -webkit-mask-repeat: no-repeat;
  -webkit-mask-position: center;
  -webkit-mask-size: 100% 100%;
}
```

用法：

```html
<!-- 图标跟着所在行的文字色走 -->
<view class="row">
  <view class="icon icon--sm icon-search" />
  <text>搜索</text>
</view>

<!-- 想强调，给父级或图标加品牌色 -->
<view class="icon icon--md icon--brand icon-scan" />
```

### 图标本体：把 SVG 转成 mask-image

```css
.icon-search {
  -webkit-mask-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M15.5 14h-.79l-.28-.27A6.47 6.47 0 0 0 16 9.5 6.5 6.5 0 1 0 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z'/%3E%3C/svg%3E");
}
```

### 三个必须知道的编码坑

1. **`#` 必须写成 `%23`**。否则浏览器把它当锚点，整条规则失效，图标直接不显示。这是最常见的翻车点 —— 因为很多 SVG 里有 `fill="#000"`。
2. **`<` `>` 要编码成 `%3C` `%3E`**，属性值用**单引号**，避免和外层双引号打架。
3. **不要带 `fill` 属性**。mask 只取形状，颜色由 `background-color` 决定；留着 `fill="#000"` 反而可能让形状计算异常。批量处理时可以先把 `fill` 删掉再编码。

**已验证**：`tests/icon-demo.html` 里并排放了两个 data URI —— 左边 `#` 未编码、右边编码成 `%23`，
CSS 其余部分完全相同。截图结果：**左边渲染成空白，右边正常出图形**。
所以这一条不是经验之谈，是截图能看到的硬现象。

一个小工具脚本（放项目里，批量转换 SVG 目录）：

```python
import pathlib, urllib.parse, re

for f in pathlib.Path('icons').glob('*.svg'):
    s = f.read_text(encoding='utf8')
    s = re.sub(r'\s*fill="[^"]*"', '', s)          # 去 fill
    s = re.sub(r'<!--.*?-->', '', s, flags=re.S)    # 去注释
    s = ' '.join(s.split())                          # 压成一行
    enc = urllib.parse.quote(s, safe="=:/'")         # 保留结构字符
    name = f.stem
    print(f'.icon-{name} {{ -webkit-mask-image: url("data:image/svg+xml,{enc}"); }}')
```

### 体积红线

- 单个 wxss 文件建议 **< 200KB**（base64/data URI 会显著膨胀）
- 一个 24×24 的简化图标，编码后约 300–600 字节；50 个图标约 20–30KB，可以接受
- 超过 40 个图标、或带复杂路径的（插画型），考虑路线 B

---

## 四、动画：这里是最大的认知差

你提到「SVG 动画类」的库 —— 这块要泼点冷水，**小程序里能用的比想象中少很多**。

| 方案 | 小程序支持情况 | 结论 |
|---|---|---|
| SMIL（`<animate>` / `<animateTransform>`） | ❌ 不支持内联 svg，无从谈起 | **完全用不了** |
| SVG 内部 `<style>@keyframes` | ❌ `<image>`/mask 加载的 svg 是独立文档，动画不执行 | **用不了** |
| 外层 CSS 动画（`transform`/`opacity`） | ✅ 作用在 `.icon` 容器上，完全有效 | **首选** |
| GIF | ✅ 能用（实测办公模板就加载了 3 个 `.gif`） | 体积大、边缘有锯齿，只做小动效 |
| **Lottie**（`lottie-miniprogram`） | ✅ 但要 canvas 2d、基础库 2.9.0+、库约 50KB | 复杂矢量动效唯一可行解 |

**所以「矢量图标 + 动画」在小程序里退化成一个很朴素的形式：静态矢量图 + 外层 CSS 动画。**

```css
@keyframes icon-spin { to { transform: rotate(360deg); } }
@keyframes icon-breathe { 0%, 100% { opacity: 1; } 50% { opacity: 0.45; } }

.icon--spin    { animation: icon-spin 0.8s linear infinite; }   /* loading */
.icon--breathe { animation: icon-breathe 1.6s ease-in-out infinite; } /* 骨架屏/录音中 */
```

真实场景里这已经覆盖 90% 需求：loading 旋转、录音呼吸、红点脉冲、骨架屏闪烁、按钮按下缩放。真正需要 Lottie 的是「路径变形」「多图层时序动画」这类，比如支付成功的小动画、AI 生成中的粒子效果。

**判断标准**：如果动效只是「转、闪、缩、淡」，用 CSS；一旦涉及「形状变化」或「分层时序」，再上 Lottie。

---

## 五、图标库怎么选（含版权）

你之前定的规矩是：**MIT / Apache-2.0 可以闭源商用，GPL 系不行。** 按这个筛：

| 图标库 | 许可 | 数量 | 风格 | 适合 |
|---|---|---|---|---|
| **Remix Icon** | **Apache-2.0** | 2900+ | line + **fill 双套** | ⭐ 最贴实测（面性为主），国内文档最全 |
| **Lucide** | ISC | 1400+ | 1.5–2px 细描边 | 工具类、SaaS 风 |
| **Tabler Icons** | MIT | 5700+ | 2px 描边 | 覆盖面最广 |
| **Phosphor** | MIT | 9000+ | 6 种字重 | 需要粗细层次时 |
| **Heroicons** | MIT | 300+ | outline/solid | Tailwind 项目，量少但精致 |
| **Feather** | MIT | 280+ | 2px 细线 | 极简风 |
| 阿里 iconfont | ⚠️ **图标由用户上传，版权不明** | — | 混杂 | 内部项目可以，**对外商用有侵权风险** |

**结论：优先 Remix Icon 的 `fill` 版本。** 理由有两条，都是实测推出来的：

1. 实测 fill:stroke = 3:1，面性图标为主
2. Remix Icon 是 Apache-2.0，只需保留 NOTICE，可以闭源商用；iconfont 上的图标没有明确授权链，给甲方交付时容易被追问

如果甲方指定要用 iconfont，**做法是只把它当「素材来源」，把选定图标下载成 SVG 后自己转 mask**，而不是直接引用它们的字体文件 —— 这样版权责任和体积都可控。

---

## 六、五条落地纪律

1. **一个项目只用一套图标库、一种风格。** 不要一处面性一处线性，混着用立刻显廉价。
2. **图标尺寸只取四档**：`--icon-hero` 64rpx / `--icon-md` 48rpx / `--icon-sm` 32rpx / `--icon-inline` 24rpx。禁止出现 44rpx、52rpx 这种自创值。
3. **不给图标单独写色值。** 用 `.icon--main` / `.icon--muted` / `.icon--brand` / `.icon--inverse` 四个类，或直接靠父级继承。这一条是「全站同色调」能不能守住的关键。
4. **图标视觉重量要配文字。** 48rpx（24px）图标配 28rpx（14px）正文；32rpx 图标配 24rpx 辅助文字。图标比文字高太多会显得头重。
5. **不用 emoji 当图标。** 各机型字形不同、无法改色、无法对齐基线。`lint.py` 里已有这条规则（`forbid_emoji`）。

---

## 七、和 tokens.json 的对应

| tokens 字段 | 含义 |
|---|---|
| `icons.size_rpx` | 四档尺寸：hero 64 / md 48 / sm 32 / inline 24 |
| `icons.style` | `filled` —— 优先面性图标库 |
| `icons.color_policy` | 只允许四类色 |
| `icons.why_one_color` | 用 `currentColor` 继承，不单独配色 |

---

## 附：渲染验证

`tests/icon-demo.html` 是这套方案的实测页，用浏览器打开就能看到：

| 验证项 | 结果 |
|---|---|
| 同一份 SVG 四种颜色（`currentColor` 生效） | ✅ 黑/灰/蓝/白同时渲染 |
| 尺寸四档 32 / 24 / 16 / 12px | ✅ 实测 DOM 尺寸精确匹配 |
| 图标 + 文字间隙 | ✅ |
| CSS 动画作用在容器上 | ✅ |
| **`#` 未编码的对照** | ✅ **渲染成空白**，同位置编码后正常 |
| 反白（压在主色块上） | ✅ |

> 注意 demo 用 `<span>` 写（浏览器验证用），小程序里换成 `<view>`，class 完全一致。
> **没验证到的**：真机上的 mask 渲染差异 —— iOS/Android 两端 webview 内核不同，
> 上线前必须在真机看一眼，尤其是「安卓低端机上 mask 是否模糊」这一项。

## 附：这一节的证据来源

- 探测脚本：`scripts/distill/probe-icon.js`（串行导航，按 `.screen-viewport` 定位画布，统计 svg 数量/尺寸/fill/stroke/字体）
- 原始数据：`probe-icon.json`（14 页 / 6 模板）
- 覆盖行业：电商、教育 ×2、医疗健康、办公、生活、政务
- **没测到的**：空状态大图标尺寸（样本页里没有空状态）、图标在真机上的 mask 渲染差异（需真机验证 iOS/Android 两端）
