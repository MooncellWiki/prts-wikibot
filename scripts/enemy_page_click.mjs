// 敌人页新版的交互抽查：悬停说明（mc-tooltips，现网 Tooltip.js 的 tippy）、评级字母（点击 / 键盘）开评级对话框、
// 出场关卡「展开全部」、能力的修正 / 原文切换。沙箱的 HeadScript 要和现网一样加载 static.prts.wiki/widgets/production/Tooltip.js。
//   node scripts/enemy_page_click.mjs [站点] [皮肤]      # 默认沙箱、arknights
import { createRequire } from 'node:module';
const require = createRequire('/Users/starheart/Documents/Mooncell/prts-design/package.json');
const { chromium } = require('@playwright/test');
const base = process.argv[2] ?? 'http://localhost:8080';
const skin = process.argv[3] ?? 'arknights';
const browser = await chromium.launch({ channel: 'chrome' });
// 沙箱从 localhost 加载 static.prts.wiki 的模块脚本会被 CORS 拦下，service worker 里还可能缓存着旧版：
// 屏蔽 service worker，Tooltip.js 换成现网当前那份（每次运行先抓），补上 CORS 头
const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, serviceWorkers: 'block' });
const TOOLTIP = 'https://static.prts.wiki/widgets/production/Tooltip.js';
const tooltipJs = await (await fetch(TOOLTIP)).text();
await ctx.route(TOOLTIP, (r) => r.fulfill({ body: tooltipJs, contentType: 'text/javascript', headers: { 'access-control-allow-origin': '*' } }));
const page = await ctx.newPage();
const errors = [];
page.on('pageerror', (e) => errors.push(e.message));
const go = async (t, w = 1280) => {
  await page.setViewportSize({ width: w, height: 900 });
  await page.goto(`${base}/w/${encodeURIComponent(t)}?useskin=${skin}&_r=${Date.now()}`, { waitUntil: 'networkidle', timeout: 120000 }).catch(() => {});
};
const open = () => page.evaluate(() => [...document.querySelectorAll('dialog[open]')].map((d) => d.id + '：' + (d.querySelector('.ak-dialog__title')?.textContent ?? '')));
const close = async () => { await page.keyboard.press('Escape'); await page.evaluate(() => document.activeElement?.blur()); await page.mouse.move(5, 5); await page.waitForTimeout(250); };
const report = (name, ok, extra = '') => console.log(`${ok ? '✔' : '✘'} ${name} ${extra}`);
// 看得见的 tippy 气泡：文字、主题、是否整块在视口里
const tips = () => page.evaluate(() => [...document.querySelectorAll('[data-tippy6-root] .tippy6-box')]
  .filter((b) => b.closest('[data-tippy6-root]').style.visibility !== 'hidden' && getComputedStyle(b).opacity !== '0')
  .map((b) => { const r = b.getBoundingClientRect(); return { text: b.textContent.trim().slice(0, 24), theme: b.dataset.theme,
    inView: r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight, inBody: b.closest('.mw-parser-output') === null }; }));

await go('圣徒瓦列里奥');
report('Tooltip.js 已加载（window.tippy6）', await page.evaluate(() => typeof window.tippy6 === 'function'));
report('新版里没有 data-ak-tip', (await page.locator('.en-head [data-ak-tip], .en-group [data-ak-tip], .en-level [data-ak-tip]').count()) === 0);

// 属性 / 级别信息表不跟着整行悬停变底色（每张表只有一行值；手机上一行是一整列）
const cell = page.locator('.en-band').first().locator('td').nth(2);
const bg0 = await cell.evaluate((e) => getComputedStyle(e).backgroundColor);
await cell.hover(); await page.waitForTimeout(150);
const bg1 = await cell.evaluate((e) => getComputedStyle(e).backgroundColor);
report('属性表悬停不变底色', bg0 === bg1, `${bg0} → ${bg1}`);
await page.mouse.move(5, 5);

// 「技能与天赋」问号 = {{Popup}}：图标是 mdi help-circle-outline（颜色 var(--darkblue)），悬停出说明，点一下钉住
const help = page.locator('.en-skills caption .en-help').first();
const icon = await help.evaluate((e) => { const b = getComputedStyle(e, '::before'); return { font: b.fontFamily, glyph: b.content.codePointAt(1)?.toString(16), w: Math.round(e.getBoundingClientRect().width), color: getComputedStyle(e).color, darkblue: getComputedStyle(document.body).getPropertyValue('--darkblue').trim() }; });
report('问号图标是 mdi help-circle-outline', icon.font.includes('Material Design Icons') && icon.glyph === 'f0625' && icon.w > 0, JSON.stringify(icon));
await help.hover();
await page.waitForTimeout(400);
let t = await tips();
report('问号悬停 → 说明气泡', t.some((x) => x.text.startsWith('冷却与技力')), JSON.stringify(t));
await help.click();
await page.mouse.move(5, 5);
await page.waitForTimeout(400);
t = await tips();
report('问号点击后移开仍在（钉住）', t.some((x) => x.text.startsWith('冷却与技力')), JSON.stringify(t));
report('点问号不开对话框', (await open()).length === 0, JSON.stringify(await open()));
await page.mouse.click(5, 5);
await page.waitForTimeout(300);

// 表头术语：最右一列「目标价值」的气泡整块在视口里、挂在 body 上（不被横滑容器裁掉）
const term = page.locator('.en-band').nth(1).locator('.en-head-row .ak-term').last();
await term.scrollIntoViewIfNeeded();
await term.hover();
await page.waitForTimeout(400);
t = await tips();
report('「目标价值」表头气泡没被裁', t.some((x) => x.text.startsWith('到达自身路径终点') && x.inView && x.inBody), JSON.stringify(t));
await term.click();
await page.mouse.move(5, 5);
await page.waitForTimeout(400);
t = await tips();
report('表头术语点一下钉住（同旧皮肤的 {{popup}}）', t.some((x) => x.text.startsWith('到达自身路径终点')), JSON.stringify(t));
await page.mouse.click(5, 5);
await page.waitForTimeout(300);

// 评级字母：悬停出说明，点击开评级对话框；变了的格子上不再另有气泡
const grade = page.locator('.en-level').nth(1).locator('.en-band').first().locator('.en-grade').first();
await grade.hover();
await page.waitForTimeout(400);
t = await tips();
report('级别 1 生命值评级悬停 → 只有一个气泡', t.length === 1 && t[0].text.startsWith('生命值评级'), JSON.stringify(t));
await grade.click();
await page.waitForTimeout(300);
let o = await open();
report('点评级字母 → 评级对话框', o.some((s) => s.startsWith('enemy-data-rank-table-modal：敌人属性：生命值')), JSON.stringify(o));
await close();
await page.locator('.en-band').nth(1).locator('.en-grade').first().focus();
await page.keyboard.press('Enter');
await page.waitForTimeout(300);
o = await open();
report('键盘 Enter → 评级对话框（元素抗性）', o.some((s) => s.includes('元素抗性')), JSON.stringify(o));
await close();

// 技力回复方式芯片
await page.locator('.en-band--misc .ak-sp').first().hover();
await page.waitForTimeout(400);
t = await tips();
report('「攻击回复」芯片悬停 → 说明', t.some((x) => x.text.startsWith('每次攻击回复')), JSON.stringify(t));
// 变了的技力芯片（级别 1 的「审判」）
await page.locator('.en-level').nth(1).locator('.en-chg').first().hover();
await page.waitForTimeout(400);
t = await tips();
report('变了的芯片悬停 → 第一级的值', t.some((x) => x.text.startsWith('级别 0：')), JSON.stringify(t));
await page.mouse.move(5, 5);
await page.waitForTimeout(300);

// 夜间主题：气泡用 dark-border
await page.evaluate(() => { const h = document.documentElement; for (const c of [...h.classList]) if (c.startsWith('skin-theme-clientpref-')) h.classList.remove(c); h.classList.add('skin-theme-clientpref-night'); });
await page.mouse.click(5, 5);
await page.waitForTimeout(300);
await page.locator('.en-band').nth(1).locator('.en-head-row .ak-term').first().hover();
await page.waitForTimeout(400);
t = await tips();
report('夜间主题 → dark-border', t.some((x) => x.theme === 'dark-border'), JSON.stringify(t));
await page.mouse.move(5, 5);

// 兜底：微件:EnemyPage 的样式没到时（这里把它从页面上删掉），Arknights 皮肤上回到原来的表格、新版整块藏起
const fallback = await page.evaluate(() => {
  const st = [...document.querySelectorAll('style')].find((e) => e.textContent.includes('body.skin-arknights .en-head { display: grid; }'));
  if (!st) return 'no-widget-style';
  st.remove();
  const shown = (s) => [...document.querySelectorAll(s)].filter((e) => e.offsetParent !== null).length;
  return { newHead: shown('.en-head'), newLevel: shown('.en-level'), oldCommon: shown('.enemy-info-common'), oldTable: shown('.prts-enemy-level-table') };
});
report('样式没到 → 回到原来的表格', fallback.newHead === 0 && fallback.newLevel === 0 && fallback.oldCommon === 1 && fallback.oldTable >= 1, JSON.stringify(fallback));
await go('圣徒瓦列里奥');

const vis = () => page.evaluate(() => [...document.querySelectorAll('.en-ability-box > .mw-collapsible')].map((e) => e.offsetParent !== null));
const before = await vis();
await page.locator('.en-ability-box .en-more').click();
await page.waitForTimeout(200);
const after = await vis();
report('能力 修正 → 原文', JSON.stringify(before) === '[true,false]' && JSON.stringify(after) === '[false,true]', `${JSON.stringify(before)} → ${JSON.stringify(after)}`);

await go('源石虫');
const n = () => page.evaluate(() => [...document.querySelectorAll('.en-stages .en-links')].filter((e) => e.offsetParent).map((e) => e.children.length));
const n0 = await n();
await page.locator('.en-stages .en-more').first().click();
await page.waitForTimeout(200);
const n1 = await n();
report('出场关卡 展开全部', n0[0] === 12 && n1[0] > 12, `${JSON.stringify(n0)} → ${JSON.stringify(n1)}`);

// 只有天赋、没有技能（“弹跳独轮车”）：标题是「天赋与能力」，表里直接是正文，问号只讲天赋那一段
await go('“弹跳独轮车”');
const talent = await page.evaluate(() => { const t = document.querySelector('.en-skills--talent'); return t && { caption: t.querySelector('caption').textContent.trim(), rows: t.querySelectorAll('tr').length, th: t.querySelectorAll('th').length }; });
report('只有天赋 → 标题「天赋与能力」、无表头列', talent && talent.caption.startsWith('天赋与能力') && talent.rows === 1 && talent.th === 0, JSON.stringify(talent));
await page.locator('.en-skills--talent caption .en-help').hover();
await page.waitForTimeout(400);
t = await tips();
report('只有天赋时问号只讲天赋', t.length === 1 && t[0].text.startsWith('天赋与能力的数值计算顺序'), JSON.stringify(t));
await page.mouse.move(5, 5);
const kw = await page.evaluate(() => { const s = document.querySelector('.en-info span[style*="00FFFF" i]'); return s && { color: getComputedStyle(s).color, weight: getComputedStyle(s).fontWeight }; });
report('描述里的青色关键词改成 --ak-rt-kw', kw && kw.color !== 'rgb(0, 255, 255)' && kw.weight === '600', JSON.stringify(kw));
report('单级：表里没有级别列', (await page.locator('.en-level .en-lv').count()) === 0);

// 手机宽度：问号点一下出气泡，整块在视口里
await go('圣徒瓦列里奥', 390);
await page.locator('.en-skills caption .en-help').first().click();
await page.waitForTimeout(400);
t = await tips();
report('390 宽问号点开 → 气泡在视口里', t.some((x) => x.text.startsWith('冷却与技力') && x.inView), JSON.stringify(t));
await page.mouse.click(5, 5);
// 手机宽度：描述格是一个块（不是正文和 span 各成一列）
await go('“弹跳独轮车”', 390);
const desc = await page.evaluate(() => { const td = document.querySelector('.en-info td.en-desc-cell'); const r = td.getBoundingClientRect(); return { display: getComputedStyle(td).display, w: Math.round(r.width), h: Math.round(r.height) }; });
report('390 宽描述格是块、正常折行', desc.display === 'block' && desc.h < 90, JSON.stringify(desc));
// 手机两列：属性第一段 6 个字段排成 3 行（生命值 | 攻击力 同一行）
const pair = await page.evaluate(() => { const th = [...document.querySelectorAll('.en-band')][0].querySelectorAll('.en-head-row > th'); const a = th[0].getBoundingClientRect(), b = th[1].getBoundingClientRect(), c = th[2].getBoundingClientRect(); return { sameRow: Math.abs(a.top - b.top) < 2, nextRow: c.top > a.top + 10, left: Math.round(a.left), right: Math.round(b.left) }; });
report('390 宽属性两两并排', pair.sameRow && pair.nextRow && pair.right > pair.left, JSON.stringify(pair));
console.log('页面报错：', errors);
await browser.close();
