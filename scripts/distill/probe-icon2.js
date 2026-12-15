const { chromium } = require('D:/prompt-optimizer/node_modules/playwright');
const fs = require('fs');

const PROBE = () => {
  const vps = [...document.querySelectorAll('.screen-viewport')];
  const vpEl = vps.find(e => e.getBoundingClientRect().width > 300);
  const vpRect = vpEl ? vpEl.getBoundingClientRect() : document.body.getBoundingClientRect();
  const scope = vpEl || document.body;

  const out = {};

  // 1. 标签统计
  out.svg = scope.querySelectorAll('svg').length;
  out.img = scope.querySelectorAll('img').length;
  out.useTag = scope.querySelectorAll('use').length;
  out.iTag = scope.querySelectorAll('i').length;

  // 2. img 的 src 前 12 个
  out.imgSrcs = [...scope.querySelectorAll('img')].slice(0, 12).map(e => {
    const s = e.getAttribute('src') || '';
    const b = e.getBoundingClientRect();
    return { s: s.slice(0, 90), w: Math.round(b.width), h: Math.round(b.height), alt: e.alt || '' };
  });

  // 3. background-image 里带 url 的元素
  const bgs = [];
  scope.querySelectorAll('*').forEach(el => {
    const cs = getComputedStyle(el);
    const bi = cs.backgroundImage || '';
    if (!bi || bi === 'none') return;
    const m = bi.match(/url\(["']?(.+?)["']?\)/);
    if (!m) return;
    const b = el.getBoundingClientRect();
    if (b.width < 8 || b.height < 8) return;
    bgs.push({ u: m[1].slice(0, 80), w: Math.round(b.width), h: Math.round(b.height) });
  });
  out.bgImages = bgs.slice(0, 16);
  out.bgImageCount = bgs.length;

  // 4. svg 的填充色
  const fills = {};
  scope.querySelectorAll('svg, svg *').forEach(el => {
    const f = getComputedStyle(el).fill;
    if (f && f !== 'none') fills[f] = (fills[f] || 0) + 1;
  });
  out.svgFills = Object.entries(fills).sort((a, b) => b[1] - a[1]).slice(0, 8);

  // 4b. svg 尺寸分布（真实图标尺寸档位）
  const sizes = {};
  scope.querySelectorAll('svg').forEach(el => {
    const b = el.getBoundingClientRect();
    const w = Math.round(b.width), h = Math.round(b.height);
    if (w < 6 || h < 6) return;
    const k = Math.min(w, h) + 'x' + Math.max(w, h);
    sizes[k] = (sizes[k] || 0) + 1;
  });
  out.svgSizes = Object.entries(sizes).sort((a, b) => b[1] - a[1]).slice(0, 12);
  // 4c. svg 是 fill 还是 stroke
  let filled = 0, stroked = 0;
  scope.querySelectorAll('svg path, svg circle, svg rect').forEach(el => {
    const cs = getComputedStyle(el);
    if (cs.fill && cs.fill !== 'none') filled++;
    if (cs.stroke && cs.stroke !== 'none') stroked++;
  });
  out.svgStyle = { filled, stroked };

  // 5. 字体：页面加载了哪些
  out.fonts = [...document.fonts].map(f => f.family + ' ' + f.weight + ' ' + f.status).slice(0, 12);
  const fams = {};
  scope.querySelectorAll('*').forEach(el => {
    const f = getComputedStyle(el).fontFamily || '';
    fams[f] = (fams[f] || 0) + 1;
  });
  out.fontFamilies = Object.entries(fams).sort((a, b) => b[1] - a[1]).slice(0, 6);

  // 6. 资源请求类型分布
  const res = performance.getEntriesByType('resource');
  const byExt = {};
  res.forEach(r => {
    const u = r.name.split('?')[0];
    const ext = (u.match(/\.([a-z0-9]{2,5})$/i) || [, 'noext'])[1].toLowerCase();
    byExt[ext] = (byExt[ext] || 0) + 1;
  });
  out.resExt = Object.entries(byExt).sort((a, b) => b[1] - a[1]).slice(0, 10);
  out.resImg = res.filter(r => /\.(png|svg|jpe?g|webp|gif)$/i.test(r.name.split('?')[0]))
    .slice(0, 20).map(r => r.name.replace(/^https?:\/\//, '').slice(0, 70));

  return out;
};

(async () => {
  const harvest = JSON.parse(fs.readFileSync('harvest2.json', 'utf8'));
  // 取 4 个差异大的行业，每个 2 页
  const pick = ['电商', '医疗健康', '办公', '政务', '教育', '生活'];
  const targets = harvest.filter(t => pick.includes(t.industry));

  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const page = await ctx.newPage();
  await page.setViewportSize({ width: 1500, height: 1000 });

  const results = [];
  for (const t of targets) {
    for (const s of t.screens.slice(0, 2)) {
      const url = `https://modao.cc/p2mkt_view/${t.projectId}?view_mode=device&screen=${s.cid}&canvasId=${t.canvasId}&device=iphone_11_pro&orientation=portrait`;
      try {
        await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 30000 });
        await page.waitForFunction(() => (document.body.innerText || '').replace(/\s/g, '').length > 40, { timeout: 12000 }).catch(() => {});
        await page.waitForTimeout(2000);
        const d = await page.evaluate(PROBE);
        d.industry = t.industry; d.page = s.name;
        results.push(d);
        console.log(`✓ ${t.industry} / ${s.name} | svg=${d.svg} img=${d.img} bg=${d.bgImageCount}`);
      } catch (e) {
        console.log(`✗ ${t.industry} / ${s.name} ${e.message.split('\n')[0].slice(0, 40)}`);
      }
    }
  }
  fs.writeFileSync('probe-icon.json', JSON.stringify(results, null, 1), 'utf8');
  console.log('写入 probe-icon.json', results.length, '页');
  await page.close();
  await browser.close();
})();
