// 泰拉人名录立绘新版截图：演练页（scripts/npc_portrait_sandbox_apply.py 建的）× 皮肤 / 宽度 × 主题。
// 先在 prts-widgets 里 `pnpm dev`（8080），演练页的 Widget:NpcPortrait/dev 从本地 Vite 加载入口。
//   node scripts/npc_portrait_shots.mjs [标签]     # -> reports/npc-portrait/shots/<条目>-<皮肤>-<宽度>-<主题>-<标签>.png
//   SKINS=arknights THEMES=day node …               # 只截其中几项
//   LIVE=1 node … live                              # 上线后看现网 泰拉大典:角色/其他（生产微件，不连 Vite），只展开要截的几个条目
// 同时核对：展开之前不拉 character.json 和立绘；展开后每个占位都换成了查看器；页面没有脚本错误。
import { createRequire } from 'node:module';
import { mkdirSync } from 'node:fs';
const require = createRequire('/Users/starheart/Documents/Mooncell/prts-design/package.json');
const { chromium } = require('@playwright/test');

const label = process.argv[2] ?? 'dev';
const USER = process.env.WIKI_BOT ?? 'BotCathPalug';
const LIVE = process.env.LIVE === '1';
const TITLE = LIVE ? '泰拉大典:角色/其他' : `用户:${USER}/泰拉人名录立绘测试`;
const SHOTS = ['博士', '梵里妮', '惟任刑警', '坎诺特', 'Aya', '黎'];
const ENVS = [['arknights', 1280], ['arknights', 390], ['vector', 1280], ['minerva', 390]].filter(
  ([s]) => !process.env.SKINS || process.env.SKINS.split(',').includes(s),
);
const THEMES = (process.env.THEMES ?? 'day,night').split(',');
const OUT = 'reports/npc-portrait/shots';
mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({
  channel: 'chrome',
  // 公网页面加载 localhost 的 Vite：关掉本地网络访问的权限提示
  args: ['--disable-features=LocalNetworkAccessChecks,PrivateNetworkAccessRespectPreflightResults'],
});
const isTorappu = (url) => url.startsWith('https://torappu.prts.wiki/');
const summary = [];

for (const [skin, width] of ENVS) {
  for (const mode of THEMES) {
    const ctx = await browser.newContext({
      viewport: { width, height: 900 },
      deviceScaleFactor: width < 500 ? 2 : 1,
      serviceWorkers: 'block',
      colorScheme: mode === 'day' ? 'light' : 'dark',
    });
    const page = await ctx.newPage();
    const errors = [];
    const torappu = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('console', (m) => m.type() === 'warning' && m.text().includes('NpcPortrait') && errors.push(m.text()));
    page.on('request', (r) => isTorappu(r.url()) && torappu.push(r.url()));

    await page.goto(
      `https://prts.wiki/w/${encodeURIComponent(TITLE)}?useskin=${skin}${LIVE ? '' : '&vitePort=8080'}&_r=${Date.now()}`,
      { waitUntil: 'networkidle', timeout: 120000 },
    );
    await page.evaluate((m) => {
      const h = document.documentElement;
      for (const c of [...h.classList]) if (c.startsWith('skin-theme-clientpref-')) h.classList.remove(c);
      h.classList.add('skin-theme-clientpref-' + m);
    }, mode);
    await page.addStyleTag({ content: '*,*::before,*::after{transition:none!important;animation:none!important}' });
    // Minerva 把 h2 小节收起来了，先全部展开
    await page.evaluate(() => document.querySelectorAll('.collapsible-heading:not(.open-block)').forEach((h) => h.click()));
    const before = torappu.length;
    const placeholders = await page.locator('.npc-portrait').count();

    // 展开条目：演练页全展开；现网只展开要截的那几个（全展开会拉几百张原图）
    await page.evaluate((names) => {
      for (const t of document.querySelectorAll('table.mw-collapsible.mw-collapsed')) {
        const th = t.querySelector('th')?.cloneNode(true);
        th?.querySelector('.mw-collapsible-toggle')?.remove();
        if (names && !names.includes(th?.textContent.trim())) continue;
        t.querySelector('.mw-collapsible-toggle')?.click();
      }
    }, LIVE ? SHOTS : null);
    // 查看器只在占位进入视口附近时挂载：逐个滚过去
    if (LIVE) {
      for (const name of SHOTS) {
        await page.locator(`table:has(th:text-is("${name}"))`).first().scrollIntoViewIfNeeded();
        await page.waitForTimeout(150);
      }
    } else {
      const tables = page.locator('table.mw-collapsible');
      for (let i = 0; i < (await tables.count()); i++) {
        await tables.nth(i).scrollIntoViewIfNeeded();
        await page.waitForTimeout(150);
      }
    }
    await page.waitForLoadState('networkidle');
    const mounted = await page.locator('.npc-portrait .npc-portrait-viewer').count();

    // 梵里妮：切到第二个立绘的第三个表情，确认能切
    const fan = page.locator('table:has(th:text-is("梵里妮"))');
    await fan.scrollIntoViewIfNeeded();
    await fan.locator('[aria-label="立绘"] button').nth(1).click();
    await fan.locator('[aria-label="表情"] button').nth(2).click();
    await page.waitForLoadState('networkidle');
    await page.waitForTimeout(300);
    const fanFace = await fan.locator('.npc-portrait-viewer__face').getAttribute('src').catch(() => null);

    for (const name of SHOTS) {
      const table = page.locator(`table:has(th:text-is("${name}"))`).first();
      await table.scrollIntoViewIfNeeded();
      await page.waitForLoadState('networkidle');
      await page.waitForTimeout(200);
      await table.screenshot({ path: `${OUT}/${name}-${skin}-${width}-${mode}-${label}.png` });
    }
    summary.push({
      skin, width, mode, placeholders, mounted,
      torappuBeforeExpand: before,
      characterJson: torappu.filter((u) => u.endsWith('/character.json')).length,
      torappuImages: torappu.filter((u) => u.endsWith('.png')).length,
      fanFace, errors,
    });
    await ctx.close();
  }
}
await browser.close();
console.log(JSON.stringify(summary, null, 1));
