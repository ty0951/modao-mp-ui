// collect5.js —— 最终提取器：几何法测间距/边距/组件尺寸
// 关键结论（已实测）：画布 .screen-viewport = 375×812，1:1 不缩放；图层全为绝对定位，
// 因此"间距"只能靠几何（块级元素按 y 排序求间隙），不能靠 DOM 的 gap/padding。
const { chromium } = require('D:/prompt-optimizer/node_modules/playwright');
const fs = require('fs');

const EXTRACT = () => {
  // 页面里同时存在多个画布（含一张"所有页的长画布"），必须按位置挑当前屏：
  // 视口内（0<=y<900）、高度 > 400、文本非空的 .rResCanvas
  const pick = () => {
    const vps = [...document.querySelectorAll('.screen-viewport')];
    const cands = [...document.querySelectorAll('.rResCanvas')].map(el => {
      const b = el.getBoundingClientRect();
      return { el, b, txt: (el.innerText || '').replace(/\s/g, '').length };
    }).filter(o => o.b.height > 400 && o.txt > 8 && o.b.top > -20 && o.b.top < 900);
    if (cands.length) return cands[0].el;
    // 兜底：文本最长的 .rResCanvas
    let best = null;
    [...document.querySelectorAll('.rResCanvas')].forEach(el => {
      const t = (el.innerText || '').length;
      if (!best || t > best.t) best = { el, t };
    });
    return best ? best.el : null;
  };
  const root = pick();
  if (!root) return { err: 'no-canvas' };
  // 画布左边界与宽度取手机屏（.screen-viewport）——它的宽度恒为设备逻辑宽 375
  const vpEl = [...document.querySelectorAll('.screen-viewport')].find(e => e.getBoundingClientRect().width > 300);
  const vpRect = vpEl ? vpEl.getBoundingClientRect() : root.getBoundingClientRect();
  const vpX = vpRect.left, vpW = Math.round(vpRect.width) || 375;
  const rb = vpRect;
  const W = vpW, H = Math.round(rb.height) > 400 ? Math.round(rb.height) : 812;
  const S = 1; // 实测 1:1

  const M = { colors: {}, fonts: {}, radii: {}, shadows: {}, borders: {}, lineHeights: {}, weights: {}, bgColors: {}, borderColors: {}, pad: {} };
  const gaps = {}, btnH = {}, rowH = {}, inputH = {}, ratioB = {}, pair = {}, textLen = {}, cardPad = {}, edgeL = {}, edgeR = {}, barHm = {};
  const bump = (m, k, label) => { if (!k || k === 'none' || k === 'normal' || k === '0px' || k === 'auto') return; m[k] = m[k] || { n: 0, where: label }; m[k].n++; };

  const items = [];
  const blocks = [];   // 原始块几何，离线判定用
  let count = 0;

  root.querySelectorAll('*').forEach(el => {
    const tag = el.tagName;
    if (/^(SCRIPT|STYLE|svg|path|use|BR|IMG)$/.test(tag)) return;
    const cs = getComputedStyle(el);
    const b = el.getBoundingClientRect();
    const w = b.width / S, h = b.height / S;
    if (w < 1 || h < 1) return;
    if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0) return;
    count++;
    const label = ((typeof el.className === 'string' ? el.className : '').split(' ')[0] || tag).slice(0, 22);
    const txt = el.children.length === 0 ? (el.textContent || '').trim() : '';

    if (txt.length > 0) {
      bump(M.colors, cs.color, label);
      bump(M.fonts, cs.fontSize, label);
      bump(M.weights, cs.fontWeight, label);
      bump(M.lineHeights, cs.lineHeight, label);
      bump(pair, cs.fontSize + ' / ' + cs.fontWeight, label);
      const fs0 = parseFloat(cs.fontSize);
      const bucket = txt.length <= 4 ? 'short' : txt.length <= 12 ? 'mid' : 'long';
      (textLen[bucket] = textLen[bucket] || {})[fs0] = (textLen[bucket][fs0] || 0) + 1;
    }
    const bg = cs.backgroundColor;
    const hasBg = bg && bg !== 'rgba(0, 0, 0, 0)' && bg !== 'transparent';
    if (hasBg) bump(M.bgColors, bg, label);
    const rad = parseFloat(cs.borderTopLeftRadius) || 0;
    if (cs.borderRadius && cs.borderRadius !== '0px') bump(M.radii, cs.borderRadius, label);
    if (cs.boxShadow && cs.boxShadow !== 'none') bump(M.shadows, cs.boxShadow.slice(0, 58), label);
    const bw = parseFloat(cs.borderTopWidth) || 0;
    const hasBd = bw > 0 && cs.borderTopStyle !== 'none' && cs.borderTopStyle !== 'initial';
    if (hasBd) { bump(M.borders, bw + ' ' + cs.borderTopColor, label); bump(M.borderColors, cs.borderTopColor, label); }
    const pads = ['Top', 'Right', 'Bottom', 'Left'].map(s => parseFloat(cs['padding' + s]) || 0);
    pads.forEach(v => { if (v > 0) bump(M.pad, v + 'px', label); });

    const innerTxt = (el.innerText || '').trim();
    if (hasBg && (rad > 0 || hasBd) && h >= 28 && h <= 60 && w >= 56 && innerTxt.length > 0 && innerTxt.length <= 12) bump(btnH, Math.round(h), label);
    if (w >= 300 && h >= 40 && h <= 88 && (hasBg || hasBd)) bump(rowH, Math.round(h), label);
    if (hasBd && h >= 30 && h <= 56 && w >= 120) bump(inputH, Math.round(h), label);
    if (rad > 0 && h > 16) bump(ratioB, String(Math.round((rad / (h / 2)) * 10) / 10), label);
    if (w > 280 && h > 40 && (hasBg || hasBd)) {
      const p = pads[1];
      if (p > 0 && p < 40) bump(cardPad, p + 'px', label);
    }
    // 左右边距：宽块距画布左右边
    if (w > 180 && h > 20 && (hasBg || hasBd || rad > 0)) {
      const l = Math.round(b.left - vpX);
      const r = Math.round(vpX + W - b.right);
      if (l >= 0 && l < W * 0.35) bump(edgeL, l + 'px', label);
      if (r >= 0 && r < W * 0.35) bump(edgeR, r + 'px', label);
    }
    // 底部条（含 tabBar / 底部操作栏）
    const topRel = b.top - rb.top;
    if (topRel > H * 0.72 && h >= 40 && h <= 110 && w > W * 0.85) bump(barHm, Math.round(h), label);

    items.push({ x: b.left / S, y: b.top / S, w, h, hasBg, hasBd, rad, txtLen: innerTxt.length, fs: parseFloat(cs.fontSize) || 0, topRel: topRel / S });
    // 候选块：有一定面积、含文字或有底色/边框/圆角
    if (blocks.length < 320 && h >= 18 && h <= 140 && w >= 60 && (innerTxt.length > 0 || hasBg || hasBd)) {
      blocks.push({
        h: Math.round(h), w: Math.round(w),
        l: Math.round(b.left - vpX), t: Math.round(topRel),
        bg: hasBg ? 1 : 0, bd: hasBd ? 1 : 0, rad: Math.round(rad),
        n: Math.min(innerTxt.length, 40), tag: tag.toLowerCase()
      });
    }
  });

  // --- 模块间距：几何法（块级元素按 y 排序，合并重叠后求相邻间隙） ---
  const gblocks = items.filter(o => o.w >= W * 0.5 && o.h >= 16 && (o.hasBg || o.hasBd || o.rad > 0 || o.txtLen > 3))
    .map(o => ({ top: Math.round(o.topRel), bot: Math.round(o.topRel + o.h) }))
    .sort((a, b) => a.top - b.top);
  const merged = [];
  gblocks.forEach(b => {
    const last = merged[merged.length - 1];
    if (last && b.top <= last.bot + 1) { last.bot = Math.max(last.bot, b.bot); }
    else merged.push({ ...b });
  });
  for (let i = 1; i < merged.length; i++) {
    const g = merged[i].top - merged[i - 1].bot;
    if (g > 0 && g <= 72) bump(gaps, g, 'geo');
  }

  // --- 文本行节奏：文本元素 y 坐标相邻差 ---
  const textTops = {};
  const tt = items.filter(o => o.txtLen > 0 && o.fs > 0).map(o => Math.round(o.topRel)).sort((a, b) => a - b);
  const ttm = [];
  tt.forEach(v => { const l = ttm[ttm.length - 1]; if (l && Math.abs(v - l) <= 2) return; ttm.push(v); });
  for (let i = 1; i < ttm.length; i++) { const d = ttm[i] - ttm[i - 1]; if (d > 0 && d <= 64) bump(textTops, d, 'txt'); }

  // --- 安全区 ---
  let firstTop = null, barH = null, barBottom = null;
  const rel = items.map(o => ({ top: Math.round(o.topRel), h: o.h, w: o.w })).filter(o => o.top + o.h > 0 && o.top < H);
  const tops = rel.filter(o => o.top >= 0 && o.h >= 6).map(o => o.top);
  if (tops.length) firstTop = Math.min(...tops);
  const bars = rel.filter(o => o.top > H * 0.72 && o.h >= 38 && o.h <= 120 && o.w > W * 0.85);
  if (bars.length) {
    const last = bars.sort((a, b) => (b.top + b.h) - (a.top + a.h))[0];
    barH = Math.round(last.h);
    barBottom = Math.round(H - (last.top + last.h));
  }

  const top = (m, n) => Object.entries(m).sort((a, b) => b[1].n - a[1].n).slice(0, n).map(([value, v]) => ({ value, count: v.n, where: v.where }));
  return {
    counted: count, canvas: { w: W, h: H },
    text: (root.innerText || '').replace(/\s+/g, ' ').slice(0, 90),
    colors: top(M.colors, 20), fonts: top(M.fonts, 14), weights: top(M.weights, 5),
    lineHeights: top(M.lineHeights, 8), bgColors: top(M.bgColors, 16),
    radius: top(M.radii, 10), shadow: top(M.shadows, 5), border: top(M.borders, 8),
    borderColors: top(M.borderColors, 6), padding: top(M.pad, 12), cardPadding: top(cardPad, 8),
    gaps: top(gaps, 18), buttonHeights: top(btnH, 8), rowHeights: top(rowH, 8),
    inputHeights: top(inputH, 6), radiusRatio: top(ratioB, 6), fontPair: top(pair, 10),
    edgeLeft: top(edgeL, 6), edgeRight: top(edgeR, 6), bottomBarH: top(barHm, 5), textTops: top(textTops, 14),
    textByLen: textLen, safe: { firstTop, barH, barBottom }, blocks
  };
};

(async () => {
  const harvestFile = process.argv[2];
  const outFile = process.argv[3];
  const MAX_PAGES = +(process.argv[4] || 16);
  const WAIT = +(process.argv[5] || 3500);

  const harvest = JSON.parse(fs.readFileSync(harvestFile, 'utf8'));
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const page = await ctx.newPage();
  await page.setViewportSize({ width: 1500, height: 1000 });

  const partFile = outFile.replace(/\.json$/, '.part.json');
  let prevMap = {};
  if (fs.existsSync(partFile)) {
    try { prevMap = JSON.parse(fs.readFileSync(partFile, 'utf8')); console.log('续跑：已有 ' + Object.keys(prevMap).length + ' 页'); } catch (e) {}
  }
  const out = [];
  let done = 0, total = 0;
  harvest.forEach(t => { total += Math.min(t.screens.length, MAX_PAGES); });
  console.log(`模板 ${harvest.length} 个 / 计划 ${total} 页`);

  for (const t of harvest) {
    const screens = t.screens.slice(0, MAX_PAGES);
    const pages = [];
    const name = (t.title === '发布作品' ? t.listTxt || t.projectId : t.title).slice(0, 34);
    console.log(`\n▶ [${t.industry}] ${name} (共${t.screens.length}页/采${screens.length})`);
    for (let i = 0; i < screens.length; i++) {
      const s = screens[i];
      const key = t.projectId + '|' + s.cid;
      if (prevMap[key]) { pages.push(prevMap[key]); done++; continue; }
      const url = `https://modao.cc/p2mkt_view/${t.projectId}?view_mode=device&screen=${s.cid}&canvasId=${t.canvasId}&device=iphone_11_pro&orientation=portrait`;
      try {
        await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 32000 });
        await page.waitForFunction(() => {
          const b = (document.body.innerText || '').replace(/\s/g, '');
          return b.length > 40;
        }, { timeout: 12000 }).catch(() => {});
        await page.waitForTimeout(WAIT);
        const d = await page.evaluate(EXTRACT);
        if (d.err) { console.log(`   ✗ ${s.name} ${d.err}`); continue; }
        d.name = s.name; d.cid = s.cid;
        pages.push(d); done++;
        prevMap[key] = d;
        fs.writeFileSync(partFile, JSON.stringify(prevMap), 'utf8');
        console.log(`   ✓ ${String(i + 1).padStart(2)} ${s.name.padEnd(13)} 元素${String(d.counted).padStart(4)} ${d.canvas.w}×${d.canvas.h} 间${String((d.gaps || []).length).padStart(2)} 钮${String((d.buttonHeights || []).length).padStart(2)} 行${String((d.rowHeights || []).length).padStart(2)} 边${String((d.edgeLeft || []).length).padStart(2)}`);
      } catch (e) {
        console.log(`   ✗ ${s.name} ${e.message.split('\n')[0].slice(0, 48)}`);
      }
    }
    out.push({ industry: t.industry, title: name, projectId: t.projectId, totalScreens: t.screens.length, pages });
    fs.writeFileSync(outFile, JSON.stringify(out, null, 1), 'utf8');
    console.log(`  → 累计 ${done}/${total}`);
  }
  console.log(`\n完成 ${done} 页 / ${out.length} 模板 → ${outFile}`);
  await page.close();
  await browser.close();
})();
