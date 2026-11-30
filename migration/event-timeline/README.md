# 活动时间轴横幅去 jQuery（`event-timeline`）

2026-11-08 · `微件:EventTimeline` r448695（源文件 `微件_EventTimeline.wiki`）· 脚本 `scripts/event_timeline_apply.py`

状态：**已上线**（2026-11-08 16:05 UTC+8，BotCathPalug，r448705；17:33 样式去重换成 `data-mw-deduplicate`，r448927）。

## 问题

用户反馈截图（15:03，UTC+8）：手机版（Minerva）「沉沦者的黑流树海」页面顶部，横幅的 JS 源码当正文显示出来
（`window !== 'undefined' && window.removeEventListener) { … console.warn('[event-banner] 数据警告：', data.warnings); } }); }])`），
下面才是「解锁条件」。桌面版正常。

调用链：`沉沦者的黑流树海` → `{{限时显示duo|content={{#lst:集成战略|集成战略开头}}}}` → `模板:活动时间轴` →
`{{#widget:EventTimeline|id=is}}`。模板与微件都是 Enko 11-08 当天新建的。嵌入 `模板:活动时间轴` 的还有
`集成战略`、`危机合约`、`PRTS:练习条目`。

## 原因

MobileFrontend 的 `MobileFormatter` 继承 `HtmlFormatter`，`getDoc()` 用 PHP `DOMDocument::loadHTML`（libxml 2.9.14）
重新解析整页正文；桌面版不过这一步。libxml 的 HTML 解析器在 `<script>` 里看到 `</x>`：

- 外层没有打开的 `x` 元素：把 `</x>` 当错误丢掉，脚本其余照旧（字符串字面量被改，JS 一般还能跑）；
- 外层有打开的 `x`：在那里关掉 `<script>` 和到 `x` 为止的所有元素，**后面的 JS 变成正文**。

r448676（截图时的线上版）用 `$('<div class="eb-info info"></div>')` 建 DOM，`</div>` 对上了外层的
`div.mw-parser-output`。本地沙箱复现（`ET测试/old?useformat=mobile`）：

```
var $stage = $('<div class="eb-info info"></script></span></section></div>');
var $title = $('<div class="eb-title"></div>'); …   ← 从这里起是正文
```

脚本从 27210 字截成 17436 字。Enko 07:15（r448693）把 `></div>` 全改成 ` />` 后已不再截断（截图之后 12 分钟）。

## 改法

按要求整体去掉 jQuery，行为对齐 r448695：

- DOM 全用 `createElement` 建，脚本（含注释）里没有「`</` + 字母」；`DOMContentLoaded` 初始化，不再走 `RLQ` / `jquery`。
  原先第一行 `RLQ.push(["mw"])` 是无效条目，一并去掉。
- `tippy6` 来自 `<head>` 里的 `https://static.prts.wiki/widgets/production/Tooltip.js`（HeadScript，`type="module"`，
  在 `DOMContentLoaded` 前执行）。先判断存在再用：原先没有它时 `tippy6(...)` 在布局前抛错，整条横幅只剩标题。
- 提示框内容用 DOM 建（时间、`<br>`、文字），不拼 HTML 字符串；只给本横幅的 `.eb-node` 挂（原先 `$('.eb-node')` 是全页）。
- 客制化 `<style>` 的 id 带容器 id（`event-banner-custom-style-event-timeline-is`），同页多个横幅不互相覆盖。
- `ResizeObserver` 盯 `.eb-timeline` 宽度：横幅在 `模板:限时显示duo` 的 `display:none` span 里，由 `微件:限时显示js`
  稍后放出来，初始化时可能量到 0；从 0 变成有宽度时立刻重排，其余宽度变化 120ms 防抖。没有 `ResizeObserver` 时退回 `resize`。
- `$id` 改用 `escape:'javascript'`（原 `regex_replace` 只去掉 `script` 字样）。
- 线上 HTML 过阿里云 CDN（Tengine）时内联脚本会被压缩（去注释、合并空白，`action=parse` 输出里看不到），语句一律写分号。

`EventBanner.read / create / formatTime / formatDuration` 与 `window.eventBanner` 的接口不变，
去掉的只有 `options.jQuery` / `options.$`。

`<style>` 的去重：r448705 保留了 Enko 的 Smarty 全局计数（`{assign … scope="global"}`），r448927 换成
`<style data-mw-deduplicate="Widget:EventTimeline">`，每次调用都输出，由核心输出阶段
`includes/OutputTransform/Stages/DeduplicateStyles.php` 在同一页里只留第一份、其余换成
`<link rel="mw-deduplicated-inline-style">`（`ParserOutput.php` 的 `deduplicateStyles` 选项，默认开；TemplateStyles 也靠它）。
CSS 一字未改。

换掉的原因：Smarty 把 `scope="global"` 存在静态属性 `Smarty::$global_tpl_vars`（Widgets 每次调用新建一个 `Smarty`，
`WidgetRenderer.php`），它跟着整个 PHP 请求走、不是跟着一次解析走。一次请求解析多个页面（API `purge` 带
`forcelinkupdate`，本仓库 `Wiki.purge` 的默认）时，第一个之后的页面缺整段样式，且结果进解析缓存
（沙箱复现：一次 purge 9 个页面，只有第一个有样式）。换成 `data-mw-deduplicate` 后沙箱同样一次 purge 5 个页面：
每页 1 份 `<style>`；同页两个横幅时 1 份 `<style>` + 1 个 `<link>`，两个都有样式；桌面、手机一样。

这个微件每页只调一两次，每次都输出样式不占地方。调用多的微件（如 `微件:SkinGallery`，时装回廊 一页 538 次）不能照搬：
去重发生在输出阶段，解析缓存里存的是每次调用的全文。全站 Smarty 计数的盘点与处理见 `migration/smarty-scope/README.md`。

嵌入页仍逐个清、不带 `forcelinkupdate`：同页别的微件（`AkComponents` 等）还在用 Smarty 计数。

## 验证

本地沙箱（`ET测试/*`；旧版作 `微件:EventTimeline/jq`、`模板:活动时间轴/jq` 对照）：

- **Minerva 412px**，「集成战略开头」原数据：标题、提示、倒计时、轴宽 356px、5 个时点位置与类名、斜纹段、填充宽度与 jQuery 版逐项一致。
- **旧 Vector 1280px**，合成数据（`pre`、`unknown`、`minor`、`important`、`end`、`///normal`）：固定 7 个时刻
  （未开始、各阶段、`is-soon`、`is-imminent`、结束后）逐个 `setClock`，全部状态与 jQuery 版逐字节相同。
- 外层先隐藏、初始化量到 0、再放出来：60ms 内重排回正确位置。
- 同页两个横幅：各自渲染，各自一份客制化样式。
- 没有 `tippy6`：照常渲染（jQuery 版这时整条横幅空白）。
- 接上线上 `Tooltip.js`（本地起带 CORS 的副本，在 `readyState=interactive` 时执行，模拟 module 脚本时序）：
  `DOMContentLoaded` 时 `tippy6` 已就绪，5 个时点都挂上，内容为两行「2026-12-01 04:00:00 / 12月更新」
  （r448695 之前是字面的 `<br>`，Enko r448695 改 `.html()` 修了，这里同效果）。
- PHP `DOMDocument::loadHTML` 解析新版输出：脚本完整，无 JS 漏成正文。

## 上线记录

2026-11-08（UTC+8）：

| 时间 | 页面 | 修订 | 输出 |
| --- | --- | --- | --- |
| 15:4x | 集成战略、危机合约、PRTS:练习条目 | — | 先逐个 purge：它们的解析缓存还是 07:15 修复前的版本，手机上仍漏 JS |
| 16:05 | 微件:EventTimeline | r448705（原 r448695） | 写入；逐个清 4 个嵌入页（不带 forcelinkupdate） |
| 17:33 | 微件:EventTimeline | r448927（原 r448705） | 样式去重换 `data-mw-deduplicate`；逐个清 4 个嵌入页 |

上线后复核：

- `m.prts.wiki`（真实手机流量）4 个嵌入页均为新版、无漏出、样式在；浏览器实测 集成战略：时点位置与沙箱一致，
  5 个提示框都挂上，内容两行；控制台无本微件报错。
- `prts.wiki` 旧 Vector：危机合约 实测正常。
- 残留缓存：`prts.wiki/w/…?useformat=mobile` 这类非规范地址 MediaWiki purge 不会清，CDN 上还是 07:15 前的坏版本，
  `s-maxage` 18000 自然过期；`prts.wiki/w/沉沦者的黑流树海` 桌面版 Varnish（mc-cache-id 28248385 41521539）
  两次 purge 都没清掉，仍是 r448695 的 jQuery 版（不坏），约 12:25 UTC 过期——purge 为何对这条 URL 不生效没查。
- 压缩兼容：把两段脚本去掉全部注释、压成一行，`node --check` 通过。
- r448927 复核：`prts.wiki`、`m.prts.wiki` 上 4 个嵌入页各 1 个横幅、1 份 `<style data-mw-deduplicate="Widget:EventTimeline">`，
  无旧样式、无 JS 漏出；`prts.wiki/w/沉沦者的黑流树海` 这次也刷新了（Last-Modified 09:34 UTC）。
