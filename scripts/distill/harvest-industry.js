// harvest-industry.js —— 按「行业」筛选逐个抓到 projectId / canvasId / 页面清单
// 每个行业点开前 N 张卡片，读详情页预览 frame
// 用法: node harvest-industry.js <每行业卡片数> <输出json>
const { chromium } = require('D:/prompt-optimizer/node_modules/playwright');
const fs = require('fs');

const INDUSTRIES = ['电商', '教育', '医疗健康', '旅游', '办公', '文化娱乐', '社交', '生活', '体育运动', '金融理财', '物联网', 'AI'];

const sleep = ms => new Promise(r => setTimeout(r, ms));

(async () => {
  const perInd = +(process.argv[2] || 1);
  const outFile = process.argv[3] || 'D:/wb-catch/_modao_shot/harvest.json';

  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const list = ctx.pages().find(p => p.url().includes('/workspace/community'));
  if (!list) { console.log('no community tab'); await browser.close(); return; }
  await list.bringToFront();
  await list.reload({ waitUntil: 'domcontentloaded' });
  await sleep(3500);

  let all = [];
  try { all = JSON.parse(fs.readFileSync(outFile, 'utf8')); } catch (e) {}
  const seen = new Set(all.map(x => x.projectId));

  // 先确保平台=小程序
  const clickTag = async (groupId, label) => {
    const box = await list.evaluate(({ gi, lb }) => {
      const bars = [...document.querySelectorAll('.tag-bar-title')];
      const bar = bars.find(b => (b.innerText || '').trim() === gi);
      if (!bar) return null;
      // tag-bar-title 的下一个兄弟容器里找 tag-item
      const wrap = bar.parentElement;
      const items = [...wrap.querySelectorAll('.tag-item')].filter(n => (n.innerText || '').trim() === lb);
      if (!items.length) return null;
      const el = items[0];
      el.scrollIntoView({ block: 'center' });
      const r = el.getBoundingClientRect();
      return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
    }, { gi: groupId, lb: label });
    if (!box) return false;
    await list.mouse.click(box.x, box.y);
    await sleep(3600);
    return true;
  };

  console.log('平台→小程序:', await clickTag('平台', '小程序'));

  for (const ind of INDUSTRIES) {
    console.log(`\n======== 行业: ${ind} ========`);
    const ok = await clickTag('行业', ind);
    if (!ok) { console.log('  跳过（标签未找到）'); continue; }
    await list.evaluate(() => window.scrollTo(0, 0));
    await sleep(1500);

    const cards = await list.evaluate(() => [...document.querySelectorAll('.template-item')].map((el, i) => ({
      i, txt: (el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 100)
    })));
    console.log('  卡片数:', cards.length);
    if (!cards.length) continue;

    for (const c of cards.slice(0, perInd)) {
      const pos = await list.evaluate((idx) => {
        const el = document.querySelectorAll('.template-item')[idx];
        if (!el) return null;
        el.scrollIntoView({ block: 'center' });
        const r = el.getBoundingClientRect();
        return { x: r.x + r.width / 2, y: r.y + Math.min(55, r.height / 2) };
      }, c.i);
      if (!pos) continue;
      await sleep(600);

      let tab = null;
      try {
        const before = ctx.pages().length;
        await list.mouse.click(pos.x, pos.y);
        for (let w = 0; w < 22; w++) {
          await sleep(400);
          if (ctx.pages().length > before) { tab = ctx.pages()[ctx.pages().length - 1]; break; }
        }
        if (!tab) { console.log(`    ✗ 未开详情: ${c.txt.slice(0, 34)}`); continue; }
        await tab.bringToFront();
        await tab.waitForLoadState('domcontentloaded').catch(() => {});
        await sleep(6200);

        const meta = await tab.evaluate(() => ({
          url: location.href,
          body: (document.body.innerText || '').replace(/\n{2,}/g, '\n').slice(0, 1200)
        }));
        const frame = tab.frames().find(f => f.url().includes('p2mkt_view'));
        if (!frame) { console.log(`    ✗ 无预览 frame: ${c.txt.slice(0, 30)}`); }
        let info = { projectId: '', canvasId: '', device: '', screens: [] };
        if (frame) {
          const u = frame.url();
          info.projectId = (u.match(/p2mkt_view\/([a-z0-9]+)/) || [])[1] || '';
          info.canvasId = (u.match(/canvasId=([^&]+)/) || [])[1] || '';
          info.device = (u.match(/device=([^&]+)/) || [])[1] || '';
          info.screens = await frame.evaluate(() => {
            const seen = new Set(); const out = [];
            document.querySelectorAll('li[data-cid]').forEach(li => {
              const cid = li.getAttribute('data-cid');
              const nm = li.querySelector('.screen-name');
              let name = (nm ? nm.innerText : li.innerText || '').trim().replace(/\s+/g, ' ');
              if (!cid || seen.has(cid) || !name || name.length > 26) return;
              seen.add(cid); out.push({ name, cid });
            });
            return out;
          });
        }
        const title = (meta.body.split('\n')[0] || '').trim();
        const pages = (meta.body.match(/页面数量：\n?(\d+)页/) || [])[1] || '';
        const rec = { industry: ind, listTxt: c.txt, title, projectId: info.projectId, canvasId: info.canvasId, device: info.device, pageCount: pages, screens: info.screens, detailUrl: meta.url };
        if (rec.projectId && rec.screens.length && !seen.has(rec.projectId)) {
          all.push(rec); seen.add(rec.projectId);
          console.log(`    ✓ ${rec.title.slice(0, 24).padEnd(26)} 页${String(rec.screens.length).padStart(4)}/${rec.pageCount} dev=${rec.device} pid=${rec.projectId}`);
        } else {
          console.log(`    ✗ 记录失败: ${rec.title.slice(0, 26)} pid=${rec.projectId} screens=${rec.screens.length}`);
        }
      } catch (e) {
        console.log(`    ✗ ${e.message.split('\n')[0].slice(0, 60)}`);
      } finally {
        if (tab) await tab.close().catch(() => {});
        await list.bringToFront();
        await sleep(600);
      }
      fs.writeFileSync(outFile, JSON.stringify(all, null, 1), 'utf8');
    }
  }

  console.log(`\n累计 ${all.length} 个模板 → ${outFile}`);
  all.forEach(a => console.log(` ${a.industry.padEnd(6)} ${String(a.screens.length).padStart(4)}页  ${a.title.slice(0, 34)}`));
  await browser.close();
})();
