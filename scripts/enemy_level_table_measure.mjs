// 敌人页每级数据按皮肤二选一前后：把样本页里每一级的表格单元格 / 卡片元素的位置、尺寸和颜色记下来，
// 改前改后各量一次，再用 scripts/enemy_level_table_diff.py 逐项比对。配合 scripts/enemy_level_table_apply.py，
// 见 migration/enemy-level-table/README.md。
//   node scripts/enemy_level_table_measure.mjs <标签> [站点]       # -> reports/enemy-level-table/measure-<标签>.json
//   SKINS=vector,vector-2022 node … table-before                   # 只量其中几种皮肤（默认全部）
//   SIMULATE=1 node … minerva-after https://m.prts.wiki             # 沙箱没装 Minerva：在线上移动版只读模拟，
//       把正文里每一级换成沙箱的渲染结果（reports/enemy-level-table/parsed/<标签>/<页面>.html，
//       由 enemy_level_table_diff.py parse 存下；PARSED=<标签> 换一份）再量
// 每页按皮肤 × 宽度各加载一次，在页面里切 html 上的 skin-theme-clientpref-* 类量浅色 / 暗色 / 自动偏好 + 系统暗色。
import { createRequire } from 'node:module';
import { writeFileSync, mkdirSync, readFileSync, existsSync } from 'node:fs';
const require = createRequire('/Users/starheart/Documents/Mooncell/prts-design/package.json');
const { chromium } = require('@playwright/test');

const label = process.argv[2];
const base = process.argv[3] ?? 'http://localhost:8080';
if (!label) throw new Error('用法：node scripts/enemy_level_table_measure.mjs <标签> [站点]');

// 无技能 / 有技能 + 天赋 + 技力槽 + 额外抗性 + 领袖 / 多级 + reindex / 新敌人 / 目标价值 0
const PAGES = (process.env.ONLY ?? '源石虫,蔓德拉,杜卡雷，“君主之红”,圣徒瓦列里奥,阵地击球手').split(',');
const SIMULATE = process.env.SIMULATE === '1';
const ALL_ENVS = SIMULATE ? [['minerva', 390]] : [
  ['arknights', 1280],
  ['arknights', 390],
  ['vector', 1280],
  ['vector', 390],
  ['vector-2022', 1280],
];
const SKINS = process.env.SKINS?.split(',');
const ENVS = ALL_ENVS.filter(([skin]) => !SKINS || SKINS.includes(skin));
const THEMES = ['day', 'night', 'os-dark'];
const UA = SIMULATE
  ? 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
  : 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36';
const OUT = 'reports/enemy-level-table';
mkdirSync(`${OUT}/shots`, { recursive: true });

function setTheme(mode) {
  const html = document.documentElement;
  for (const c of [...html.classList]) {
    if (c.startsWith('skin-theme-clientpref-')) html.classList.remove(c);
  }
  html.classList.add('skin-theme-clientpref-' + (mode === 'os-dark' ? 'os' : mode));
}

// 每一级是一块：表格版 = table.enemy-info-level + 紧跟的技能表；卡片版 = .enemy-info-level.ak-card。只量看得见的
function measure() {
  const r0 = (el, o) => { const r = el.getBoundingClientRect(); return [Math.round(r.x - o.x), Math.round(r.y - o.y), Math.round(r.width), Math.round(r.height)]; };
  const style = (el) => { const s = getComputedStyle(el); return [s.backgroundColor, s.backgroundImage === 'none' ? '' : s.backgroundImage.slice(0, 40), s.color, s.fontSize, s.fontWeight, s.borderTopColor, s.outlineStyle, s.filter]; };
  const text = (el) => el.innerText.trim().replace(/\s+/g, ' ').slice(0, 16);
  const blocks = [];
  for (const root of document.querySelectorAll('.mw-parser-output .enemy-info-level')) {
    if (!root.offsetParent && getComputedStyle(root).position !== 'fixed') continue;
    const o = root.getBoundingClientRect();
    if (root.tagName === 'TABLE') {
      const skills = root.nextElementSibling?.tagName === 'TABLE' ? root.nextElementSibling : null;
      const items = [];
      for (const [ti, tb] of [[0, root], [1, skills]]) {
        if (!tb) continue;
        for (const c of tb.querySelectorAll(':scope > tbody > tr > th, :scope > tbody > tr > td')) {
          const subs = [...c.querySelectorAll('.statusRankText, .enemy-info-level-side-tag, img, .prts-enemy-level-about, .mc-tooltips')]
            .map((s) => [s.className.split(' ')[0] || s.tagName, ...r0(s, c.getBoundingClientRect()), ...style(s)]);
          items.push([ti, c.tagName, text(c), ...r0(c, o), ...style(c), subs]);
        }
      }
      const bottom = (skills ?? root).getBoundingClientRect().bottom;
      blocks.push({ kind: 'table', w: Math.round(o.width), h: Math.round(bottom - o.y), items });
    } else {
      const items = [...root.querySelectorAll('*')].filter((e) => e.getClientRects().length)
        .map((e) => [e.tagName, (e.className.baseVal ?? e.className).split(' ')[0], ...r0(e, o), ...style(e)]);
      blocks.push({ kind: 'card', w: Math.round(o.width), h: Math.round(o.height), items });
    }
  }
  return {
    pageHeight: document.documentElement.scrollHeight,
    pageWidth: document.documentElement.scrollWidth,
    tables: document.querySelectorAll('.mw-parser-output table.enemy-info-level').length,
    cards: document.querySelectorAll('.mw-parser-output .enemy-info-level.ak-card').length,
    blocks,
  };
}

// SIMULATE：沙箱渲染结果（reports/enemy-level-table/parsed/<标签>/<页面>.html）里的每一级换进线上页面——
// 一级 = 正文顶层的 .enemy-info-level 连同紧跟的兄弟（改前：等级表 + 技能表；改后：卡片 + 表格外壳），
// levelcontent 的样式（TemplateStyles、旧模板 {{#widget:style}}、微件:EnemyDataController 输出的 <style>）一并换掉
function inject(html) {
  const doc = new DOMParser().parseFromString(html, 'text/html');
  const fresh = [...doc.querySelectorAll('.mw-parser-output > .enemy-info-level')];
  const live = [...document.querySelectorAll('.mw-parser-output .enemy-info-level.ak-card')];
  if (fresh.length !== live.length) return `级数对不上：渲染结果 ${fresh.length}，线上 ${live.length}`;
  live.forEach((card, i) => {
    card.replaceWith(document.importNode(fresh[i], true), document.importNode(fresh[i].nextElementSibling, true));
  });
  const ours = (s) => /diff_block|enemy-info-level|statusRank/.test(s.textContent);
  for (const s of [...document.querySelectorAll('.mw-parser-output style')].filter(ours)) s.remove();
  const styles = [...doc.querySelectorAll('style')].filter(ours);
  if (!styles.length) return '渲染结果里没有 levelcontent 的样式';
  for (const s of styles) document.querySelector('.mw-parser-output').prepend(document.importNode(s, true));
  // 后插进来的格子微件没加过评级字母：照微件的写法补上（不挂点击）
  for (const c of document.querySelectorAll('.mw-parser-output table .statusRanked')) {
    const v = c.querySelector('.statusValue');
    const s = document.createElement('span');
    s.className = 'statusRankText';
    s.textContent = v.dataset.status;
    c.append(s);
  }
  return 'ok';
}

const browser = await chromium.launch({ channel: 'chrome' });
const result = {};
for (const [skin, width] of ENVS) {
  const ctx = await browser.newContext({
    viewport: { width, height: 900 },
    userAgent: UA,
    deviceScaleFactor: 1,
    isMobile: width < 500 && SIMULATE,
  });
  const page = await ctx.newPage();
  for (const title of PAGES) {
    const url = SIMULATE
      ? `${base}/w/${encodeURIComponent(title)}?_r=${Date.now()}`
      : `${base}/w/${encodeURIComponent(title)}?useskin=${skin}&_r=${Date.now()}`; // _r 绕过线上 CDN 缓存
    await page.goto(url, { waitUntil: 'networkidle', timeout: 120000 }).catch(() => {});
    await page.addStyleTag({ content: '*,*::before,*::after{transition:none!important;animation:none!important}' });
    if (SIMULATE) {
      const file = `${OUT}/parsed/${process.env.PARSED ?? label}/${title}.html`;
      if (!existsSync(file)) throw new Error(`缺 ${file}`);
      const ok = await page.evaluate(inject, readFileSync(file, 'utf8'));
      if (ok !== 'ok') throw new Error(`${title}: ${ok}`);
      // 移动版的章节默认收起（hidden="until-found"），全部展开，不然级别量出来都是 0
      await page.evaluate(() => document.querySelectorAll('.collapsible-block[hidden]').forEach((b) => b.removeAttribute('hidden')));
    }
    for (const mode of THEMES) {
      await page.emulateMedia({ colorScheme: mode === 'day' ? 'light' : 'dark' });
      await page.evaluate(setTheme, mode);
      await page.waitForTimeout(150);
      const key = `${title}|${skin}|${width}|${mode}`;
      result[key] = await page.evaluate(measure);
      const first = page.locator('.mw-parser-output .enemy-info-level').filter({ visible: true }).first();
      if (await first.count()) {
        await first.scrollIntoViewIfNeeded();
        await page.screenshot({ path: `${OUT}/shots/${title}-${skin}-${width}-${mode}-${label}.png`, fullPage: false });
      }
      console.log(key, result[key].tables, 'tables /', result[key].cards, 'cards, visible blocks', result[key].blocks.map((b) => b.kind).join(','));
    }
  }
  await ctx.close();
}
await browser.close();
writeFileSync(`${OUT}/measure-${label}.json`, JSON.stringify(result));
console.log(`-> ${OUT}/measure-${label}.json`);
