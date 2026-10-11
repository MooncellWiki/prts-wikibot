// {{#widget:style}} 搬进 TemplateStyles 前后：把样本页正文里每个元素的位置、尺寸和相关计算样式全记下来，
// 改前改后各跑一次，再用 scripts/widget_style_diff.py 逐元素比对。配合 scripts/widget_style_apply.py，
// 见 migration/widget-style/README.md。
//   node scripts/widget_style_measure.mjs before [http://localhost:8080]   # -> reports/widget-style/measure-before.json
//   node scripts/widget_style_measure.mjs after  [http://localhost:8080]
//   EXTRA=1 node scripts/widget_style_measure.mjs before-extra …          # 补量旧版 Vector 1280
//   SIMULATE=1 node scripts/widget_style_measure.mjs minerva https://m.prts.wiki
//       # 沙箱没装 Minerva：在线上移动版只读模拟，同一次加载里先量「前」，把七段微件样式换成 TemplateStyles
//       # 清洗后的样子（reports/widget-style/ts-sanitized.jsonl）再量「后」-> measure-minerva-{before,after}.json
//   ONLY=夜刀,黑角 …                                                       # 只量其中几页
// 每页按皮肤 × 宽度各加载一次，在页面里切 html 上的 skin-theme-clientpref-* 类量浅色 / 暗色。
import { createRequire } from 'node:module';
import { writeFileSync, mkdirSync, readFileSync } from 'node:fs';
const require = createRequire('/Users/starheart/Documents/Mooncell/prts-design/package.json');
const { chromium } = require('@playwright/test');

const label = process.argv[2];
const base = process.argv[3] ?? 'http://localhost:8080';
if (!label) throw new Error('用法：node scripts/widget_style_measure.mjs <before|after> [站点]');

// 每个模板挑两页（人员档案 / 干员密录在同一批干员页上，模组页也带这两个）
const ALL_PAGES = [
  '0-1 坍塌', '4-9 彻入骨髓', // 敌方情报
  'DM-8 离散/敌方情报pro', // 敌方情报pro
  '源石虫', '猎狗', // 敌人信息/levelcontent
  '至纯源石', '龙门币', // 道具信息
  '夜刀', '黑角', // 人员档案、干员密录
  '夜烟', '杰西卡', // 模组（+ 人员档案、干员密录）
];
const PAGES = process.env.ONLY ? process.env.ONLY.split(',') : ALL_PAGES;
const SIMULATE = process.env.SIMULATE === '1';
// EXTRA=1 换成补充的一组：旧版 Vector（沙箱没装 Minerva，useskin=minerva 会回落到默认皮肤）
// SIMULATE=1：移动版域名本身就出 Minerva，不带 useskin
const ENVS = SIMULATE ? [
  ['', 390],
] : process.env.EXTRA === '1' ? [
  ['vector', 1280],
] : [
  ['arknights', 1280],
  ['arknights', 390],
  ['vector-2022', 1280],
];
const THEMES = ['day', 'night'];
// 七段 CSS 里写到的属性，外加盒模型
const PROPS = [
  'display', 'position', 'color', 'background-color', 'background-image', 'background-size', 'background-attachment',
  'box-shadow', 'border-top-color', 'border-top-width', 'transform', 'text-indent', 'white-space', 'font-weight',
  'margin-top', 'margin-bottom', 'margin-left', 'margin-right', 'padding-top', 'padding-left',
  'width', 'min-width', 'max-width', 'height', 'max-height', 'overflow-x', 'overflow-y', 'flex-grow', 'flex-basis',
];
const UA = SIMULATE
  ? 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
  : 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36';

// SIMULATE 用：七段 CSS 的源文件（认出页面上对应的 WidgetStyle）与清洗后的样子
// prepend 的两个样式页在线上的当前修订：模拟时加到它们的 <style> 开头（= 并到样式页最前面）
const PREPEND_REV = { '模板_模组_styles.prepend.css': 429566, '模板_敌人信息_levelcontent_styles.prepend.css': 432708 };
// 人员档案那段选不中任何元素，直接删掉调用：模拟时只去掉，不补样式
const DEAD = ['span#Clerk-Files a.image img{transform:rotate(270deg);}'];
const BLOCKS = SIMULATE ? [
  ...readFileSync('reports/widget-style/ts-sanitized.jsonl', 'utf8').trim().split('\n').map((line) => {
    const { id, value } = JSON.parse(line);
    return { id, css: value, source: readFileSync(`migration/widget-style/${id}`, 'utf8'), tsRev: PREPEND_REV[id] ?? null };
  }),
  ...DEAD.map((css, i) => ({ id: `dead-${i}`, css: null, source: css, tsRev: null })),
] : [];

// ---- 页面里跑的函数 ----

function setTheme(mode) {
  const html = document.documentElement;
  for (const c of [...html.classList]) if (c.startsWith('skin-theme-clientpref-')) html.classList.remove(c);
  html.classList.add('skin-theme-clientpref-' + mode);
}

function snapshot(props) {
  const root = document.querySelector('#mw-content-text .mw-parser-output');
  if (!root) return { error: 'no content' };
  const skip = new Set(['STYLE', 'LINK', 'SCRIPT', 'META', 'NOSCRIPT']);
  // 微件的 <style> 外面那层空 <p>：改后没了，跳过它免得序号错位
  const wrapper = (el) => el.tagName === 'P' && !el.textContent.trim() &&
    [...el.children].every((c) => skip.has(c.tagName));
  const table = new Map();
  const els = [];
  const top = root.getBoundingClientRect().top + scrollY;
  const left = root.getBoundingClientRect().left;
  for (const el of root.querySelectorAll('*')) {
    if (skip.has(el.tagName) || wrapper(el) || el.closest('style, script')) continue;
    const cs = getComputedStyle(el);
    const key = props.map((p) => cs.getPropertyValue(p)).join('\u0001');
    if (!table.has(key)) table.set(key, table.size);
    const r = el.getBoundingClientRect();
    const cls = typeof el.className === 'string' ? el.className.trim().split(/\s+/).slice(0, 2).join('.') : '';
    els.push([
      el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (cls ? '.' + cls : ''),
      Math.round(r.left - left), Math.round(r.top + scrollY - top), Math.round(r.width), Math.round(r.height),
      table.get(key),
    ]);
  }
  return {
    els, styles: [...table.keys()].map((k) => k.split('\u0001')),
    pageH: document.documentElement.scrollHeight, pageW: document.documentElement.scrollWidth,
    widgetStyles: document.querySelectorAll('style.WidgetStyle').length,
    templateStyles: document.querySelectorAll('style[data-mw-deduplicate]').length,
  };
}

// 改后的样子：页面上属于这七段的 WidgetStyle 换成清洗后的 <style>（DEAD 里的直接去掉）。只装着微件样式的那层 <p> 一起去掉
// （TemplateStyles 的输出不包 <p>）；同一段在页面上出现多次的，只有第一次留样式（TemplateStyles 去重）
function simulate(blocks) {
  const sq = (s) => s.replace(/\s+/g, '').replace('-webkit-overflow-scrolling:touch;', '');
  const seen = new Set();
  const hits = {};
  for (const w of [...document.querySelectorAll('style.WidgetStyle')]) {
    const b = blocks.find((x) => sq(x.source) === sq(w.textContent));
    if (!b) continue;
    hits[b.id] = (hits[b.id] ?? 0) + 1;
    const p = w.parentElement;
    const alone = p.tagName === 'P' && [...p.childNodes].every((n) => n === w || (n.nodeType === 3 && !n.textContent.trim()));
    const anchor = alone ? p : w;
    if (b.css !== null && !seen.has(b.id)) {
      seen.add(b.id);
      if (b.tsRev) {
        // 并到已有样式页最前面：直接改那个 <style> 的内容，不多插元素（多一个兄弟会扰乱 :nth-child 之类的选择器）
        const ts = document.querySelector(`style[data-mw-deduplicate="TemplateStyles:r${b.tsRev}"]`);
        if (!ts) return { error: `页面上没有 TemplateStyles:r${b.tsRev}` };
        ts.textContent = b.css + '\n' + ts.textContent;
      } else {
        const s = document.createElement('style');
        s.textContent = b.css;
        anchor.before(s);
      }
    }
    anchor.remove();
  }
  return { hits };
}

// MobileFrontend 把章节折起来（display:none），全部展开再量
async function expandSections(page) {
  await page.evaluate(() => document.querySelectorAll('.collapsible-heading:not(.open-block)').forEach((h) => h.click()));
  await page.waitForTimeout(300);
}

// ---- 驱动 ----

const browser = await chromium.launch();
const runs = SIMULATE ? ['before', 'after'] : [null];
const outs = Object.fromEntries(runs.map((r) => [r, { label: r ? `${label}-${r}` : label, base, props: PROPS, pages: {} }]));
for (const title of PAGES) {
  for (const [skin, width] of ENVS) {
    const ctx = await browser.newContext({
      viewport: { width, height: 900 }, userAgent: UA, deviceScaleFactor: 1,
      ...(SIMULATE ? { isMobile: true, hasTouch: true } : {}),
    });
    const page = await ctx.newPage();
    const query = skin ? `useskin=${skin}&` : '';
    const url = `${base}/w/${encodeURIComponent(title.replace(/ /g, '_')).replace(/%2F/g, '/')}?${query}wsm=${Date.now()}`;
    await page.goto(url, { waitUntil: 'load', timeout: 120000 });
    await page.waitForTimeout(1500);
    if (SIMULATE) {
      // 同一次加载里「前」「后」切主题的先后不同，颜色过渡会被拍在半路，关掉
      await page.addStyleTag({ content: '*, *::before, *::after { transition: none !important; animation: none !important; }' });
      await expandSections(page);
    }
    for (const run of runs) {
      if (run === 'after') {
        const r = await page.evaluate(simulate, BLOCKS);
        console.log(`${title} · 模拟：${r.error ?? JSON.stringify(r.hits)}`);
        await page.waitForTimeout(300);
      }
      for (const theme of THEMES) {
        await page.evaluate(setTheme, theme);
        await page.waitForTimeout(200);
        const snap = await page.evaluate(snapshot, PROPS);
        outs[run].pages[`${title}|${skin || 'mobile'}|${width}|${theme}`] = snap;
        console.log(`${title} · ${skin || 'mobile'} ${width} ${theme}${run ? ` ${run}` : ''}: ${snap.error ?? `${snap.els.length} 个元素，WidgetStyle ${snap.widgetStyles}，TemplateStyles ${snap.templateStyles}，页高 ${snap.pageH}`}`);
      }
    }
    await ctx.close();
  }
}
await browser.close();
mkdirSync('reports/widget-style', { recursive: true });
for (const o of Object.values(outs)) writeFileSync(`reports/widget-style/measure-${o.label}.json`, JSON.stringify(o));
