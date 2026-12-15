const { chromium } = require('D:/prompt-optimizer/node_modules/playwright');
(async () => {
  const b = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = b.contexts()[0];
  const p = await ctx.newPage();
  await p.setViewportSize({ width: 400, height: 1400 });
  await p.goto('file:///D:/wb-catch/skills/modao-mp-ui/tests/icon-demo.html', { waitUntil: 'load' });
  await p.waitForTimeout(600);
  // 量一下每个图标实际渲染出来的尺寸，确认 mask 生效
  const r = await p.evaluate(() => {
    const out = [];
    document.querySelectorAll('.icon').forEach(el => {
      const cs = getComputedStyle(el);
      const mi = cs.maskImage || cs.webkitMaskImage || '';
      out.push({
        cls: el.className.replace('icon ', ''),
        w: Math.round(el.getBoundingClientRect().width),
        h: Math.round(el.getBoundingClientRect().height),
        color: cs.backgroundColor,
        maskOK: mi.includes('data:') || mi.includes('url'),
      });
    });
    return out;
  });
  console.log(JSON.stringify(r, null, 0));
  await p.screenshot({ path: 'icon-demo.png', fullPage: true });
  console.log('shot ok');
  await p.close(); await b.close();
})();
