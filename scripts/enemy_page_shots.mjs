// 敌人页新版截图：样本页 × 皮肤 / 宽度 × 主题，截正文（.mw-parser-output）整块。配合 scripts/enemy_page_apply.py，见 migration/enemy-page/README.md。
//   node scripts/enemy_page_shots.mjs <标签> [站点]            # -> reports/enemy-page/shots/<页面>-<皮肤>-<宽度>-<主题>-<标签>.png
//   ONLY=圣徒瓦列里奥,源石虫 SKINS=arknights THEMES=day node …   # 只截其中几项
import { createRequire } from 'node:module';
import { mkdirSync } from 'node:fs';
const require = createRequire('/Users/starheart/Documents/Mooncell/prts-design/package.json');
const { chromium } = require('@playwright/test');

const label = process.argv[2] ?? 'after';
const base = process.argv[3] ?? 'http://localhost:8080';
const PAGES = (process.env.ONLY ?? '圣徒瓦列里奥,源石虫,蔓德拉,杜卡雷，“君主之红”,“Touch”，再生之流,阵地击球手,落石,“弹跳独轮车”').split(',');
const ENVS = [['arknights', 1280], ['arknights', 390], ['vector', 1280]].filter(([s]) => !process.env.SKINS || process.env.SKINS.split(',').includes(s));
const THEMES = (process.env.THEMES ?? 'day,night').split(',');
const OUT = 'reports/enemy-page/shots';
mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ channel: 'chrome' });
// 同 enemy_page_click.mjs：沙箱从 localhost 加载 static.prts.wiki 的模块脚本会被 CORS 拦下，Tooltip.js 换成现网当前那份、补上 CORS 头
const TOOLTIP = 'https://static.prts.wiki/widgets/production/Tooltip.js';
const tooltipJs = await (await fetch(TOOLTIP)).text();
for (const [skin, width] of ENVS) {
  const ctx = await browser.newContext({ viewport: { width, height: 900 }, deviceScaleFactor: width < 500 ? 2 : 1, serviceWorkers: 'block' });
  await ctx.route(TOOLTIP, (r) => r.fulfill({ body: tooltipJs, contentType: 'text/javascript', headers: { 'access-control-allow-origin': '*' } }));
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  for (const title of PAGES) {
    await page.goto(`${base}/w/${encodeURIComponent(title)}?useskin=${skin}&_r=${Date.now()}`, { waitUntil: 'networkidle', timeout: 120000 }).catch(() => {});
    await page.addStyleTag({ content: '*,*::before,*::after{transition:none!important;animation:none!important}' });
    // 窄屏的章节默认收起：全部展开再截
    await page.evaluate(() => document.querySelectorAll('.ak-section[hidden]').forEach((s) => s.removeAttribute('hidden')));
    for (const mode of THEMES) {
      await page.emulateMedia({ colorScheme: mode === 'day' ? 'light' : 'dark' });
      await page.evaluate((m) => {
        const h = document.documentElement;
        for (const c of [...h.classList]) if (c.startsWith('skin-theme-clientpref-')) h.classList.remove(c);
        h.classList.add('skin-theme-clientpref-' + m);
      }, mode);
      await page.waitForTimeout(200);
      const el = page.locator('.mw-parser-output').first();
      const safe = title.replace(/[“”，\/]/g, '_');
      await el.screenshot({ path: `${OUT}/${safe}-${skin}-${width}-${mode}-${label}.png` }).catch((e) => console.log('shot failed', title, e.message));
      const sw = await page.evaluate(() => document.documentElement.scrollWidth);
      console.log(`${title} ${skin} ${width} ${mode} scrollWidth=${sw}`);
    }
  }
  if (errors.length) console.log(skin, width, 'page errors:', errors.slice(0, 5));
  await ctx.close();
}
await browser.close();
