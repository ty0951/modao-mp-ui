// harvest2.js —— 补采：漏掉的行业 + 指定详情页模板
// 用法: node harvest2.js fill|urls <输出json>
const { chromium } = require('D:/prompt-optimizer/node_modules/playwright');
const fs = require('fs');
const sleep = ms => new Promise(r => setTimeout(r, ms));

const OUT = process.argv[3] || 'D:/wb-catch/_modao_shot/harvest2.json';
const MODE = process.argv[2] || 'fill';
const MISSING = (process.argv[4] || '文化娱乐,社交,金融理财,物联网').split(',');
const URLS = [
  { industry: '电商', detailUrl: 'https://modao.cc/com24/details/mtke7ye9d5vp8l6w' },      // 租房/电商旧样本，补 canvasId
  { industry: '政务', detailUrl: 'https://modao.cc/com24/details/mtkjmkr3mjy982je' },
  { industry: '教育', detailUrl: 'https://modao.cc/com24/details/mtkfcf3nzxn63crx' }
];

async function readDetail(ctx, url) {
  const tab = await ctx.newPage();
  try {
    await tab.goto(url, { waitUntil: 'domcontentloaded', timeout: 40000 });
    await sleep(6500);
    const meta = await tab.evaluate(() => ({
      url: location.href,
      body: (document.body.innerText || '').replace(/\n{2,}/g, '\n').slice(0, 1500)
    }));
    const frame = tab.frames().find(f => f.url().includes('p2mkt_view'));
    if (!frame) return null;
    const u = frame.url();
    const lines = meta.body.split('\n').map(s => s.trim());
    // 标题 = 日期行前一行
    let title = '';
    const di = lines.findIndex(l => /^\d{4}\/\d{1,2}\/\d{1,2}$/.test(l));
    if (di > 0) title = lines[di - 1];
    if (!title) title = lines[2] || '';
    const screens = await frame.evaluate(() => {
      const seen = new Set(); const out = [];
      document.querySelectorAll('li[data-cid]').forEach(li => {
        const cid = li.getAttribute('data-cid');
        const nm = li.querySelector('.screen-name');
        const name = (nm ? nm.innerText : li.innerText || '').trim().replace(/\s+/g, ' ');
        if (!cid || seen.has(cid) || !name || name.length > 26) return;
        seen.add(cid); out.push({ name, cid });
      });
      return out;
    });
    return {
      title,
      projectId: (u.match(/p2mkt_view\/([a-z0-9]+)/) || [])[1] || '',
      canvasId: (u.match(/canvasId=([^&]+)/) || [])[1] || '',
      device: (u.match(/device=([^&]+)/) || [])[1] || '',
      pageCount: (meta.body.match(/页面数量：\s*\n?\s*(\d+)页/) || [])[1] || '',
      screens, detailUrl: meta.url
    };
  } finally { await tab.close().catch(() => {}); }
}

(async () => {
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  let all = [];
  try { all = JSON.parse(fs.readFileSync(OUT, 'utf8')); } catch (e) {}
  const seen = new Set(all.map(x => x.projectId));

  if (MODE === 'urls') {
    for (const u of URLS) {
      const r = await readDetail(ctx, u.detailUrl);
      if (!r) { console.log('✗ 无预览 frame:', u.detailUrl); continue; }
      if (seen.has(r.projectId)) { console.log('- 已存在:', r.projectId); continue; }
      const rec = { industry: u.industry, ...r };
      all.push(rec); seen.add(r.projectId);
      console.log(`✓ ${u.industry} ${r.title.slice(0, 30)} 页${r.screens.length}/${r.pageCount} dev=${r.device}`);
      fs.writeFileSync(OUT, JSON.stringify(all, null, 1), 'utf8');
    }
  } else {
    const list = ctx.pages().find(p => p.url().includes('/workspace/community'));
    await list.bringToFront();
    await list.reload({ waitUntil: 'domcontentloaded' });
    await sleep(4000);

    const clickTag = async (group, label, tries = 3) => {
      for (let t = 0; t < tries; t++) {
        await list.evaluate(() => window.scrollTo(0, 0));
        await sleep(900);
        const pos = await list.evaluate(({ gi, lb }) => {
          const bar = [...document.querySelectorAll('.tag-bar-title')].find(b => b.innerText.trim() === gi);
          if (!bar) return null;
          const items = [...bar.parentElement.querySelectorAll('.tag-item')].filter(n => n.innerText.trim() === lb);
          if (!items.length) return null;
          const r = items[0].getBoundingClientRect();
          return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
        }, { gi: group, lb: label });
        if (!pos) return false;
        await list.mouse.click(pos.x, pos.y);
        await sleep(3200);
        const active = await list.evaluate((gi) => {
          const bar = [...document.querySelectorAll('.tag-bar-title')].find(b => b.innerText.trim() === gi);
          const act = [...bar.parentElement.querySelectorAll('.tag-item.is-active')].map(n => n.innerText.trim());
          return act;
        }, group);
        if (active.includes(label)) return true;
        console.log(`    重试 ${t + 1}（当前激活 ${active.join('/')}）`);
      }
      return false;
    };

    console.log('平台→小程序:', await clickTag('平台', '小程序'));
    for (const ind of MISSING) {
      console.log(`\n===== ${ind} =====`);
      if (!(await clickTag('行业', ind))) { console.log('  ✗ 筛选失败'); continue; }
      await sleep(1200);
      const pos = await list.evaluate(() => {
        const el = document.querySelectorAll('.template-item')[0];
        if (!el) return null;
        el.scrollIntoView({ block: 'center' });
        const r = el.getBoundingClientRect();
        return { x: r.x + r.width / 2, y: r.y + Math.min(55, r.height / 2) };
      });
      if (!pos) { console.log('  ✗ 无卡片'); continue; }
      await sleep(700);
      const before = ctx.pages().length;
      await list.mouse.click(pos.x, pos.y);
      let tab = null;
      for (let w = 0; w < 22; w++) { await sleep(400); if (ctx.pages().length > before) { tab = ctx.pages()[ctx.pages().length - 1]; break; } }
      if (!tab) { console.log('  ✗ 未打开详情'); continue; }
      await tab.close().catch(() => {});
      // 直接复用 readDetail 更稳
      const dupUrl = ctx.pages().find(p => p.url().includes('/details/'));
      const detailUrl = dupUrl ? dupUrl.url() : '';
      if (dupUrl) await dupUrl.close().catch(() => {});
      if (!detailUrl) { console.log('  ✗ 详情 URL 丢失'); continue; }
      const r = await readDetail(ctx, detailUrl);
      if (!r) { console.log('  ✗ 详情无 frame'); continue; }
      if (seen.has(r.projectId)) { console.log('  - 重复，跳过'); continue; }
      all.push({ industry: ind, ...r }); seen.add(r.projectId);
      console.log(`  ✓ ${r.title.slice(0, 30)} 页${r.screens.length}/${r.pageCount} dev=${r.device}`);
      fs.writeFileSync(OUT, JSON.stringify(all, null, 1), 'utf8');
      await list.bringToFront();
    }
  }

  fs.writeFileSync(OUT, JSON.stringify(all, null, 1), 'utf8');
  console.log(`\n共 ${all.length} 个模板 → ${OUT}`);
  await browser.close();
})();
