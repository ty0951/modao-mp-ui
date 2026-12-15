# 蒸馏脚本（从墨刀成品页反推设计 token）

一套脚本，把墨刀素材广场里的小程序成品原型，逐个页面读出真实设计值。
产出喂给 `tokens.json`，是 v0.4.0 全部数值的来源。

## 前置条件

1. Chrome 以调试端口启动，并**已登录墨刀**：
   ```
   chrome.exe --remote-debugging-port=9222
   ```
2. Node 环境有 playwright（本机在 `D:/prompt-optimizer/node_modules/playwright`，
   脚本里是绝对路径 require，换机要改）。
3. **确认没有残留的 node 进程**再去跑 —— 上一轮残留进程会把新结果覆盖成旧数据。

## 四步流水线

```bash
# 1) 按行业抓模板清单（拿到 projectId / canvasId / 全部页面 cid）
node harvest-industry.js 1 harvest.json
#    → 每个行业点开使用量最高的 1 个模板
#    → 参数 1 表示每行业取 1 个；输出含 screens 数组

# 2) 补采：指定详情页 URL，或补漏掉的行业
node harvest2.js urls harvest2.json              # 抓 URLS 常量里列出的模板
node harvest2.js fill harvest2.json "其它,社交"   # 按行业名补

# 3) 逐页提取（串行，不能并发）
node collect10.js harvest2.json full10.json 10 1500
#    参数：清单 / 输出 / 每模板页数 / 每页额外等待 ms
#    产出每页的：字号、文字色、背景色、描边、圆角、阴影、行高、字重、
#    候选块几何（blocks，离线判定组件尺寸用）、安全区

# 4) 聚合分析
python analyze6.py full10.json analysis10.json   # 跨模板覆盖数、色板、字阶、圆角、行高
python analyze7.py full10.json                   # 导航栏 / tabBar / 胶囊比例 / 各模板指纹
```

## 三个必须知道的坑

### 页面里有多个画布，选错就拿到别的页

预览页 DOM 同时存在：当前屏 `.rResCanvas`、一张 **391×2500 的「所有页长画布」**、若干缩略图。
按「文本最多的容器」挑，永远挑到那张长画布 —— 结果是**每一页测出来的数据完全一样**。

`collect10.js` 的判据：`.rResCanvas` 中 **y 在视口内（-20 ~ 900）、高 > 400、文本非空**的第一个。
画布宽与左边界另取 `.screen-viewport`（恒为设备逻辑宽 375）。

### 并发会让所有页面读到同一屏

同时开 5 个标签页并行抓，所有页都返回第一屏内容；单页串行即恢复。
推测 SPA 用 localStorage 存「当前选中屏」，多标签互相覆盖。**这条踩过两次，别再试并发。**

### 图层全是绝对定位，`padding` 和 `gap` 测不出区块间距

墨刀导出的图层是 `position:absolute` 的一堆盒子，区块之间没有 DOM 间距概念，
能测到的 padding 全是文字节点的行内边距（14px / 1.5px 这类）。

`collect10.js` 改用几何法：宽 ≥ 300px 的块按 top 排序、合并重叠、求相邻间隙。
即便如此数据依旧稀疏 —— 说明**这批原型本身没有栅格**，不是测法问题。

## 验证与耗时

- 实测 10 模板 × 10 页 = 100 页，串行约 4–5 分钟
- 抽检方法：同一模板不同页的 `text` 字段必须不同，`canvas` 必须是 375×812
- 如果所有页 `text` 相同 → 画布选错了，回去看第一节

## 图标专项探测（probe-icon.js）

`collect10.js` 扫的是「块」，图标被墨刀渲成 60px 以下的盒子，全被过滤掉了。
要看图标必须单独探：`probe-icon.js` 直接数 `svg` / `img` / `background-image`，
并统计 svg 的渲染尺寸、`fill` vs `stroke`、`fill` 色值、加载的字体。

```bash
node probe-icon.js    # 6 模板 x 2 页，串行，输出 probe-icon.json
```

结论（14 页 / 282 个 svg）见 `refs/icons.md`。关键几条：

- 图标全是**内联 svg**，`<use>` 引用 0 个，图标字体 0 家
- fill 374 次 / stroke 126 次 —— 面性为主
- 尺寸主力 24–25px，其次 18–21px、13–15px、10px
- **fill 色值只有四类**：白 146、墨色 306、灰阶 240、品牌色每家 1 个，零杂色

一个坑：`document.fonts` 里会出现 Font Awesome 5，那是**墨刀编辑器自己的 UI**，
`status` 全是 `unloaded`，别误判成「模板用了图标字体」。

## 诊断脚本（一次性用，放在项目工作目录）

`probe-*.js` 系列用于确认环境：画布定位（`probe-pick.js`）、zoom 比例（`probe-scale.js`）、
screen 参数是否生效（`probe-screen.js`）、列表页筛选状态（`probe-filter.js`）。
不在本目录内，需要时从 `D:\wb-catch\_modao_shot\` 取。
