const { chromium } = require(process.env.PW || 'playwright');
const { pathToFileURL } = require('url');

// 每个用例 = 一份「不带 preset」的页面 + 一份「带 preset」的页面
const CASES = [
  { name: 'WeUI 按钮',      sel: '.weui-btn_primary',    a: 'weui-base.html',            b: 'weui-preset.html' },
  { name: 'WeUI + 主题属性', sel: '.weui-btn_primary',    a: 'weui-attr-base.html',       b: 'weui-attr-preset.html' },
  { name: 'Vant 按钮',      sel: '.van-button--primary', a: 'vant-base.html',            b: 'vant-preset.html' },
  { name: 'TDesign 按钮',   sel: '.t-button--primary',   a: 'tdesign-base.html',         b: 'tdesign-preset.html' },
  { name: 'TDesign 无主题块', sel: '.t-button--primary',  a: 'tdesign-notheme-nopreset.html', b: 'tdesign-notheme-preset.html' },
];

(async () => {
  const browser = await chromium.connectOverCDP('http://127.0.0.1:9222');
  const ctx = browser.contexts()[0];
  const page = await ctx.newPage();
  await page.emulateMedia({ colorScheme: 'light' });
  await page.setViewportSize({ width: 420, height: 260 });

  const read = async (file, sel) => {
    await page.goto(pathToFileURL(__dirname + '/' + file).href, { waitUntil: 'load' });
    await page.waitForTimeout(150);
    return await page.evaluate((s) => {
      const el = document.querySelector(s);
      if (!el) return { err: 'no element' };
      const cs = getComputedStyle(el);
      return { bg: cs.backgroundColor, radius: cs.borderRadius };
    }, sel);
  };

  const rows = [];
  for (const c of CASES) {
    const a = await read(c.a, c.sel);
    const b = await read(c.b, c.sel);
    rows.push({ name: c.name, before: a, after: b, changed: JSON.stringify(a) !== JSON.stringify(b) });
  }

  for (const r of rows) {
    console.log(
      (r.changed ? '✓' : '·') + ' ' + r.name.padEnd(18) +
      ' 前 ' + (r.before.bg || '?').padEnd(22) + ' 后 ' + (r.after.bg || '?').padEnd(22) +
      ' 圆角 ' + (r.before.radius || '?') + ' → ' + (r.after.radius || '?')
    );
  }
  console.log('\n生效用例 ' + rows.filter(r => r.changed).length + '/' + rows.length);

  await page.close();
  await browser.close();
})();
