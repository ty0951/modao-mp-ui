// getcids2.js —— 从详情页的预览 iframe 抓取所有页面 id
// 用法: node getcids2.js <URL片段> <输出json>
const { chromium } = require('D:/prompt-optimizer/node_modules/playwright');

(async () => {
  const frag = process.argv[2];
  const out = process.argv[3];
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const page = ctx.pages().find(p => p.url().includes(frag));
  if (!page) { console.log('未找到标签页', frag); await browser.close(); return; }
  await page.bringToFront();
  await page.waitForTimeout(2000);

  // 找预览 iframe
  const frames = page.frames().filter(f => f.url().includes('p2mkt_view'));
  console.log('预览 iframe 数:', frames.length);
  if (!frames.length) { console.log('未找到预览 iframe'); await browser.close(); return; }

  const f = frames[0];
  const src = f.url();
  const base = new URL(src);
  const projectId = base.pathname.split('/').pop();
  const canvasId = base.searchParams.get('canvasId');
  const device = base.searchParams.get('device') || 'iphone_11_pro';
  console.log('projectId:', projectId, '| canvasId:', canvasId, '| device:', device);

  const list = await f.evaluate(() => {
    const seen = new Set();
    const out = [];
    document.querySelectorAll('li[data-cid]').forEach(li => {
      const cid = li.getAttribute('data-cid');
      const nameEl = li.querySelector('.screen-name');
      let name = (nameEl ? nameEl.innerText : li.innerText || '').trim().replace(/\s+/g, ' ');
      if (!cid || !name || name.length > 26) return;
      if (seen.has(cid)) return;
      seen.add(cid);
      out.push({ name, cid });
    });
    return out;
  });

  console.log('页面数:', list.length);
  list.forEach((x, i) => console.log(`  ${String(i + 1).padStart(2)}. ${x.name.padEnd(20)} ${x.cid}`));

  require('fs').writeFileSync(out, JSON.stringify({ projectId, canvasId, device, screens: list }, null, 1), 'utf8');
  console.log('\n已写入', out);

  await browser.close();
})();
