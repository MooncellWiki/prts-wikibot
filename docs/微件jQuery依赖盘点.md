# 微件 jQuery 依赖盘点

> 数据源：现网 495 个微件的最新正文（API 拉取，2026-11-08 UTC）· 调用量：现网全文搜索 `"#widget:名字"` + 调用模板的 `embeddedin`（2026-11-08）·
> 实测：现网 `useformat=desktop` / `useformat=mobile` 对比，Playwright Chromium · libxml 行为：本地沙箱 php 8.3 / libxml 2.9.14 复现
>
> 起因：`微件:EventTimeline` 在 Minerva 上把整段 JS 当正文露出来（[沉沦者的黑流树海](https://prts.wiki/w/沉沦者的黑流树海)），用户问「能不能不用 jQuery，所有只依赖 jQuery 的微件能不能都迁到纯 JS」。
> EventTimeline 本身另行重写，本文只盘点其余微件。

## 0. 结论

| 类 | 个数 | 说明 |
| --- | ---: | --- |
| 有 `<script>` 的微件 | 324 / 495 | |
| 真用到 jQuery 的 | **52** | 另 11 个是误报（§5） |
| └ 在用、只依赖 jQuery（§2） | **20** | 都能迁；简单 14、中等 5，另 EventTimeline 1 个另行重写 |
| └ 在用、还依赖别的 RL 模块 / 外部库（§3） | **6** | 其中 AkComponents、Mpstyle/newskin 只有一行 jQuery，顺手可去；另 4 个（OOUI、makeCollapsible / tablesorter、4.7k 行剧情模拟器、自带 jQuery 2.0）**不建议** |
| └ 沙箱 / 测试 / 只在用户页 / 没人调用（§4） | **26** | 不迁；其中几个建议直接清掉 |

一句话：**「只依赖 jQuery」的在用微件（20 个，含另行重写的 EventTimeline）都能迁到纯 JS，难度不大；但迁完页面照样加载 jQuery，省不下体积。**
真正的收益是摆脱「RLQ 里 jQuery 到没到」的时序问题，以及借重写把 `<script>` 里的 `</…>` 清掉（§6）。后者是现网移动端正在发生的 bug，比去 jQuery 急。

顺手查出三类现网 bug（详见 §6、§7）：

1. **`<script>` 里写 `</标签>`，Minerva 上整段 JS 露成正文**（EventTimeline 那个）。全站 32 个微件有这种写法，按调用位置分「必坏 / 静默删掉闭合标签」。
   EventTimeline 已经修好，但 **[集成战略](https://prts.wiki/w/集成战略)、[危机合约](https://prts.wiki/w/危机合约) 两页的解析缓存还是修之前的版本，手机上仍在漏**。微件不进 templatelinks，要手动 purge。
2. **`RLQ.push(function () { $(…) })`（函数形式）跑的时候 jQuery 多半还没到**，实测 6 次里 5 次 `jQuery` 是 `undefined`。
   [需要我帮你PRTS么](https://prts.wiki/w/需要我帮你PRTS么) 每次都报 `$ is not defined`。同类在用的还有 Html5media、SideBarPic。
3. **3 个微件自己再从 CDN 拉一份 jQuery**（XbEvent 3.6.0、Charinfo 2.0.0、Hydrogina/picopen 1.8.0），会把 MediaWiki 的全局 `$` / `jQuery` 换掉。

## 1. 口径与前提

### 1.1 jQuery 每个皮肤、每个页面都会加载

不管 Arknights、Vector 还是 Minerva，MediaWiki 1.43 的 ResourceLoader 每次加载模块都会**先带上 `jquery` 和 `mediawiki.base`**：

- `mw/includes/ResourceLoader/StartUpModule.php:306`：`getBaseModules()` 返回 `[ 'jquery', 'mediawiki.base' ]`
- `mw/resources/src/startup/mediawiki.loader.js:504-506`：`resolve()` 开头 `// Always load base modules`，`var resolved = baseModules.slice();`
- `mw/resources/Resources.php:162`：`mediawiki.base` 依赖 `jquery`

实测（§7 的探针）桌面、手机两边 `['jquery', fn]` 回调里 `typeof jQuery` 都是 `function`。
所以**把微件改成纯 JS 不会让页面少加载任何东西**。收益只在两点：

- 不用再关心 RLQ 里 jQuery 到没到（函数形式、`DOMContentLoaded`、裸写都可能早于 jQuery，见 §7）；
- 用 `document.createElement` 建节点，不再往 `<script>` 里写 HTML 字符串，顺带消掉 §6 的 `</` 隐患。

### 1.2 什么算「只依赖 jQuery」

jQuery 加上 `mw.config` / `mw.loader` 这些 base 里一定有的东西，算只依赖 jQuery。
另外 `load` 了 OOUI、`mediawiki.api`、`jquery.makeCollapsible`、`skins.arknights.*` 之类模块的，归 §3：
这些模块本身就依赖 jQuery，单把微件改成纯 JS 意义不大。

### 1.3 使用量怎么数

微件不进 templatelinks，`Special:WhatLinksHere` 看不到。这里用现网全文搜索找直接写 `{{#widget:X` 的页面，
调用方是模板的再数模板的 `embeddedin`（主名字空间）。
多个模板嵌入同一页面时会重复计数，所以数字是**上限**；搜索按前缀匹配，`X/子页` 的调用已人工剔掉。

## 2. 在用、只依赖 jQuery（可迁）

按主名字空间使用量排序。「jQuery 用到的」是按调用次数归纳的主要用法。

| 微件 | 用途 / 调用方 | 使用量（主） | jQuery 用到的 | 其他依赖 | 难度 | 备注 |
| --- | --- | ---: | --- | --- | --- | --- |
| Passages switch | 「切换显示」复选框；模板:技能2 / 天赋列表3 / 收藏品/common/主题 / `*` `+` `R*` 等 14 个模板 + 15 页直接调 | ≈2180 | 只有 `.css('display')` 两句，在 `onchange` 里 | 无 | 简单 | 初始化已经是原生 `DOMContentLoaded`；`$` 只在用户点击时用，不受时序影响。输出里还带了一对 `<body>`，可一起去掉 |
| EnemyDataController | 敌人页数据对话框；模板:敌人信息/common2 | ≈1863 | 大量 `$('<…>')` 建节点、`.append` / `.text` / `.eq` / `.attr`，约 400 行 | 无（RLQ 数组形式） | 中等 | Enko 维护，本仓库 `enemy_data_dialog_apply.py` 也改过它。评级字符串写了 24 处 `<sub>+</sub>`，手机上 `</sub>` 被静默删掉（§6，目前无可见影响） |
| Subname | 标题副标题；模板:副标题 | ≈414 | `$('<div …>').appendTo/prependTo('#firstHeading')` 三处 | `mw.config` | 简单 | 本仓库 migration/subname 写的；闭合标签已写成 `<\/div>`，没有 `</` 隐患 |
| MemoryMedalCatcher | 干员密录里的蚀刻章悬浮说明；模板:干员密录 | ≈340 | `$.post('/index.php', {title:'光荣之路/data', action:'raw'})`、`.each` / `.html` / `.children` | 无 | 中等 | `$.post` 换 `fetch`（其实应是 GET：`action=raw` 不需要 POST） |
| NoReferer | 给 http 外链图片补 `referrerpolicy=no-referrer`；模板:NoReferer | ≈54 | `$(() => …)`、两处 `.each` | `mediawiki.Uri`（`mw.loader.using`） | 简单 | `mw.Uri` 换原生 `URL`，迁完零依赖 |
| SkinGallery | 时装回廊半身像卡片的悬停效果；模板:时装回廊/半身像 | ≈35 | `$('body').on('mouseover' / 'mousemove', '.skinwrapper', …)` 委托、`.index`、`.css` | 无 | 简单 | 委托换 `addEventListener` + `closest` |
| AKCollapse | 折叠面板（集成战略各主题页「本主题下的独特机制」等）；30 页直接调 | ≈30 | `.slideDown` / `.slideUp` / `.slideToggle`、`.stop(true, true)`、`$('<div/>', {…})` 建按钮 | 无 | 中等 | 难点只在滑动动画：改 CSS `grid-template-rows` 过渡或 Web Animations |
| AKThemeFramework | Arknights 皮肤顶栏主题色（替代 模板:TopbarTheme）；27 页直接调 | ≈27 | `$('head').append('<style>…</style>')`、`.find` / `.css` | 无 | 简单 | 源码注明「请勿随意引用」。`'</style>'` 手机上被删成 `'<style>…'`，jQuery 照样能插，无影响 |
| Html5media | `<video>` 外挂 html5media.js；模板:微博（带视频时） | ≤20 | `$.isArray` 一处 | 外部 `api.html5media.info` | 简单（建议直接删 JS） | 那段 JS 是给 TimedMediaHandler 旧 EmbedPlayer 打的补丁，本站没装 TMH；又是 RLQ 函数形式，`$` 多半未定义，现网大概率直接报错。html5media.js 是 IE 时代的 `<video>` 兜底，可一起去掉，只留 `<video>` |
| ShopList | 商店列表卡片；模板:商店列表 | ≈4 | `$(document.createElement(…))` 建节点、`.css` / `.addClass` / `.html` 约 150 行 | 无 | 简单 | 本来就在用 `createElement`，基本是机械替换 |
| XbEvent | 生息演算事件卡片；沙中之火/事件一览、沙洲遗闻/事件一览、沙中之火/剧情链 | 3 | `.slideUp` / `.slideDown` / `.animate`、`.is(…)`、`mouseenter` | **自己加载 jsdelivr 上的 jQuery 3.6.0** | 中等 | 自带 jQuery 会覆盖全局 `$`（§7.2）。先删 CDN 那行、改 RLQ 数组形式，再谈纯 JS |
| Spoilerhide | 防剧透遮罩；模板:防剧透/after | 3 | 一个 `.on('click')`、`.removeClass` / `.css` | 无 | 简单 | |
| Elcaro | ORACLE DATABASE 解谜页 | 1 | `$(window).width()`、`.click` / `.css` / `.hide` / `.show` | `mw.cookie`（**没声明** `mediawiki.cookie`） | 简单 | `mw.cookie` 能用全凭别的模块先拉了 `mediawiki.cookie`；迁时换 `document.cookie` 或在 RLQ 里声明 |
| Elcaro/exit | 同上，退出按钮 | 1 | `.click` / `.append` / `.css` | `mw.cookie`（同上） | 简单 | 用 `odiv` / `ospan` 再 `replaceAll` 绕 `</div>`，但 `</odiv>` 在手机上照样被删（§6） |
| CardThemePreview | 个人名片主题预览 | 1 | 约 850 行：`$('<…>')` 建节点 67 处、`.css` 49、`.attr` 32、`.append` 28 | 无 | 中等 | 量大但都是机械替换 |
| HomeBGPlayer | 首页场景一览的背景音乐播放器 | 1 | `.each` / `.attr` / `.css`、`$(document.createElement)` | 外部 APlayer（不依赖 jQuery） | 简单 | |
| HomeBGPreview | 首页场景一览的大图 / 视频弹窗 | 1 | `$('<div/>', {…})` 建弹窗、`.click`、`.css` / `.attr` | 无 | 简单 | |
| Range/act38side | 揭幕者们/样片 的攻击范围图 | 1 | `$(createSvg(…))` 包一层再 `.attr` | 无 | 简单 | SVG 本来就是原生 `createElementNS` 建的 |
| 需要我帮你PRTS么 | 同名恶搞搜索页 | 1 | `$(document).ready`、`.on('click' / 'keydown')`、`.val` / `.text` / `.show` | `mw.loader.load` OOUI（脚本只读 PHP OOUI 输入框 `#ooui-php-1` 的值，用不到 OOUI JS） | 简单 | **现网坏的**：RLQ 函数形式，每次加载都报 `$ is not defined`（§7.1） |
| EventTimeline | 活动时间轴；模板:活动时间轴（集成战略、危机合约等，经 `#lst` 进各主题页） | 3 | 约 930 行 | 无 | — | 另行重写，不在本文范围 |

## 3. 在用、还依赖别的模块 / 外部库

| 微件 | 用途 / 调用方 | 使用量（主） | jQuery 用到的 | 其他依赖 | 难度 | 备注 |
| --- | --- | ---: | --- | --- | --- | --- |
| AkComponents | 非 Arknights 皮肤上补页签 / 对话框 / 可折叠面板的点击代理；Cbox2/core、Pathnav2、敌人信息/levelcontent、悖论模拟、登场敌人 | ≈17000（重叠多） | 只有 `$(function () { ready = true; $('.ak-host').addClass('ak-scope'); })` 一行 | `skins.arknights.components`、`skins.arknights.fonts` | 简单（顺手） | 其余已是纯 JS；本仓库 migration/paradox 管这个微件 |
| Mpstyle/newskin | 新版首页 | 首页 + 首页/sandbox | `$(mp).addClass('ak-scope is-ready')` 一行 | `skins.arknights.components`、`mediawiki.user`、`mediawiki.cookie`、外部 Swiper | 简单（顺手） | 本仓库 migration/mainpage 管。`'<b>'+d+'</b>天'`、`'<span class="ak-sr-only">周</span>'` 手机上 `</b>` `</span>` 被删，实测首页手机版显示正常（§6.3） |
| CharEquipSelector | 干员属性表的模组选择下拉；模板:属性 | ≈470 | `.each` / `.html` / `.attr`、`:eq()` 选择器 | **OOUI** `DropdownWidget` / `MenuOptionWidget` | 不建议 | OOUI 本身依赖 jQuery。要去只能连 OOUI 一起换成原生 `<select>`，是 UI 改动不是语法替换 |
| ScenarioSimulator | 剧情模拟器；模板:剧情模拟器 | ≈2323 | 约 4700 行：`.animate` / `.fadeIn` / `.fadeTo` / `.stop` 约 60 处、`.css` 130、`.attr` 70、`.append` 46 | `mw.Api`、`mw.notify`、外部 PreloadJS、krliov.toolbox.js | 不建议 | Krliov 在维护（KrliovBot 11-05 刚改过），动画是核心体验，改写风险大于收益。另：手机版报 `Cannot read properties of null (reading 'setShow')`，与 jQuery 无关，没查 |
| Collapsible-block/lazyload/head | 折叠块懒加载子页面；关卡一览、干员剧情一览、卡池一览/* 等 6 页 + 20 个用户页 | 6 | `$(document).ajaxSuccess`、`$.getScript`、`.makeCollapsible()`、`.tablesorter()` | `mw.Api`、`jquery.makeCollapsible`、`jquery.tablesorter`、`ext.Tabber` | 不建议 | 依赖 jQuery 插件，去不掉。移动端分支还在改 `.section-heading` 等旧 MobileFrontend DOM，本身就该重写 |
| Charinfo | 旧版干员立绘信息卡；模板:Charinfo | 1（凯尔希(回声测试)） | `$(document).ready`、`.html` / `.css` / `.on` | **自己加载 static.prts.wiki 上的 jQuery 2.0.0**、particles.js、SpineRenderer | 不建议 | 实质是测试页。自带 jQuery 会覆盖全局 `$` |

## 4. 沙箱 / 测试 / 只在用户页 / 没人调用

不建议花工夫迁。标「建议清」的是没人用、而且留着会误导抄写的（自带旧版 jQuery、裸写 `$`）。

| 微件 | 调用情况 | 说明 |
| --- | --- | --- |
| Meme-notice | 模板:黑话底**用错时**才输出；对应分类「未正确使用模板的明日方舟黑话·梗·成句页面」现为 0 页 | RLQ 函数形式 + `$`，真触发时多半也跑不起来 |
| SideBarPic | 模板:替换侧边栏底图，30 个用户页 | RLQ 函数形式 + `$`（§7.1），且只认 Vector 的 `#mw-navigation`，其他皮肤上无效 |
| Akstylemenu | 模板:AK样式菜单，用户页 7 处 | RLQ 函数形式 + `$` |
| Scaler | 模板:Scaler，0 主名字空间 | RLQ 函数形式 + `$` |
| SetCharacter / SetCharacterv2 | 模板:干员信息 / 干员信息v2，0 主名字空间 | 旧版干员页；v2 用 `DOMContentLoaded` + `$` |
| Weekly | 模板:关卡开放，0 嵌入 | `window.onload` 里 56 句 `$('#x').text(…)` |
| Semicollapse | 模板:半折叠/after，0 嵌入 | `if (window.jQuery) jQuery(init)`：内联执行时 jQuery 多半没到，等于不初始化 |
| SponsorJS | 0 | |
| LazyloadTrigger | 0 | 裸写 `$`，建议清 |
| BattleIndicator/json | 0 | 裸写 `$`，还带 `</div>`（§6），建议清 |
| Hydrogina/picopen | 0 | 从 `http://code.jquery.com` 拉 jQuery 1.8.0（https 页面上会被混合内容拦掉），建议清 |
| ZheiSandbox2 | 0 | XbEvent 的副本，自带 jQuery 3.6.0，建议清 |
| Garanpage（及 Garanpage/fullPagejs、Garanpage/jq1.11.1 两个库源码页） | 用户:空识珈蓝/uitest | 内联 jQuery 1.11.1 + fullPage.js 插件，1.4 万行 |
| Garansandbox / Garansandbox2 | 用户页 | |
| Home-summons/sandbox | 模板:卡池展示（0 嵌入）、用户页 | |
| 图片轮播 | 用户页 | |
| Rafom | 用户页 | |
| Krliov/test2 | 0 | |
| PropertyCalc/sandbox | 0 | 正式版 微件:PropertyCalc 已是纯 JS |
| EnemyDataController/sandbox | PRTS:练习条目/敌方数据 | |
| Charinfo/sandbox | 模板:Krliov/test0（0 嵌入） | |
| Enkosand | 0 | Enko 的 Vue / Codex 试验 |
| TagSearch | 0（只在两个用户 common.js 里被提到） | OOUI + `mw.Api` |
| VoiceLangSelector | 0 | OOUI |

## 5. 误报（看着像 jQuery，其实不是）

| 微件 | 为什么命中 |
| --- | --- |
| BlockStageMapViewer、GachaSimulator（含 /fork、/sandbox）、MarkerFilter | 正则里的 `$`（`/^up(\d*)$/`），本身是纯 JS |
| MarkedMap | 打包后的 OpenLayers，`$` 是压缩后的函数名 |
| Mpbutton | jQuery 只在注释里，代码已是原生 |
| Garantest1、Garantestfont | `$webfont` 是字体服务的全局对象 |
| MFSidebarGroup | Smarty 变量 `$group.link` |
| XbEvent/choice | 没用 jQuery（`insertAdjacentHTML`），但有 `</` 隐患，见 §6 |

## 6. `<script>` 里的 `</标签>`：Minerva 上 JS 露成正文

### 6.1 机制

MobileFrontend 在输出前把正文 HTML 再解析一遍做变换：
`extensions/MobileFrontend/includes/MobileFormatter.php:26` → `vendor/wikimedia/html-formatter/src/HtmlFormatter.php:120` 的 `DOMDocument::loadHTML()`。
这是 PHP 的 libxml2 HTML4 解析器。线上镜像 `php:8.3.36-fpm`（`mw/docker/php/Dockerfile:5`，Debian bookworm）与沙箱都是 **libxml 2.9.14**。
桌面皮肤（Vector / Arknights）不走这一步，所以只在手机上出问题。

libxml 2.9.14 读 `<script>` 内容时，碰到 `</` 后跟字母就当作结束标签处理（`htmlParseScript`）。之后有两种结果，取决于外面套着什么元素：

- **结束标签名能对上一个外层元素**，而且中间没有「优先级」更高的元素挡着，libxml 就把 `<script>` 连同中间的元素一起闭合，剩下的 JS 变成正文文字。
  这就是 EventTimeline 那次：`$('<div class="eb-info info"></div>')` 里的 `</div>` 闭合到外层，后面的代码全露出来。
- **对不上**，就只报 `Unexpected end tag` 然后丢掉这个标签，`<script>` 继续。JS 还能跑，但字符串被改了：`'<p>' + t + '</p>'` 变成 `'<p>' + t + ''`。

「优先级」是 libxml `htmlAutoCloseOnClose` 的 `htmlEndPriority` 表：div 150，td / th 160，tr 170，thead / tbody / tfoot 180，table 190，其余 100。
一个结束标签只能穿过优先级 ≤ 自己的元素去闭合。沙箱 `DOMDocument::loadHTML` 复现（脚本内容都是 `a("<b>x</…>y");z()`）：

| 外层结构 | 脚本里写的 | 结果 |
| --- | --- | --- |
| `div > section > span > script` | `</div>` | **漏**：script 截在 `x`，`y");z()` 成了正文 |
| `div > table > td > script` | `</div>` | 丢掉标签，script 完整 |
| `div > td > div > script` | `</div>` | **漏** |
| `td > script` | `</td>` | **漏** |
| `p > span > script` | `</span>` | **漏** |
| `span > div > script` | `</span>` | 丢掉标签（被 div 挡住） |
| `p > script` | `</p>` | **漏** |
| `div > script` | `</sub>` | 丢掉标签 |

由此分三档：

- **`</div>`、`</section>`：基本必坏。** 每个微件都在 `div.mw-parser-output` 里，MobileFrontend 还会给每个章节套 `<section>`。只有微件直接放在表格单元格里（中间没有 div）时才逃过。
- **`</span>`、`</p>`、`</td>`、`</li>`、`</a>` 等：看调用位置。** 套在同名元素里就坏，比如 模板:限时显示duo 的 `<span class="TLDcontainer">` 里放了 EventTimeline，wikitext 段落里内联调用时的 `<p>`，以及表格单元格。
- **对不上任何外层元素的**（`</sub>`、`</style>`、`</font>`、`</odiv>` …）：一定被静默删掉，字符串变了。

`</script` 写在 JS 字符串里会让桌面也断，全站没有这种写法。

### 6.2 命中清单（32 个微件）

行号是微件源码的行号。已排除 `<noinclude>` 和 Smarty 标记里的 `<script` 字样。

| 微件 | 主名字空间使用 | 档 | 位置（行：标签） | 说明 |
| --- | ---: | --- | --- | --- |
| XbEvent/choice | 3 | 必坏档但实为丢弃 | 12：`</p>` `</i>` `</span>` `</div>` | 在事件表格的单元格里调用，`</div>` 被 td 挡住。实测沙中之火/事件一览手机版四个闭合标签全被删；片段由 `insertAdjacentHTML` 单独解析会自动补齐，目前无可见影响 |
| BattleIndicator/json | 0 | 必坏 | 103：`</div>` | 没人用 |
| DisabledTiles | 0 | 必坏 | 70–97：`</div>` ×18、`</i>` ×4、`</img>` ×4 | 没人用 |
| Hydrogina/picopen | 0 | 必坏 | 22：`</div>` | 没人用 |
| Garanpage | 0（用户页） | 必坏 | 1335 起：`</div>` ×8、`</table>` `</tbody>` `</a>` 等 35 处 | 内联的 jQuery / fullPage.js 源码 |
| EnemyDataController | 1863 | 丢弃 | 69–124：`</sub>` ×24；另 `</a>` ×2、`</code>` ×1 | 实测 源石虫 手机版 `</sub>` 被删；评级 `B<sub>+` 片段插入时自动补齐，目前看不出差别 |
| ScenarioSimulator | 2323 | 丢弃 | 3457：`replaceAll("</color>","</font>")`；3462、4407：`.replace(/<\/color>/ig, "</font>")` | 实测 0-1 坍塌/BEG 手机版三处都被删。3457 变成 `replaceAll("","")`，3462 / 4407 变成把 `</color>` 换成空串，**推断**手机上 `<color>` 着色会延续到该片段末尾（未实测具体剧情） |
| CharEquipSelector | 470 | 看位置 | 62、75、88、101：`</span>` | 用 `.html()` 插入，片段会自动补齐 |
| PropertyCalc | 470 | 看位置 | 158、160：`</td>` | 实测 Lancet-2 手机版被删；`<td>` 插入时自动补齐 |
| Mpstyle/newskin | 首页 | 看位置 | 540：`</b>` ×3；579：`</span>` | 实测首页手机版被删，但星期表头、倒计时显示正常 |
| AKThemeFramework | 27 | 丢弃 | 195、212：`</style>` | 实测 落叶逐火2026 手机版被删；无影响 |
| 九宫格 | 20 | 看位置 | 46：`</a>` | |
| Elcaro | 1 | 看位置 / 丢弃 | 65：`</span>`；300–374：`</odiv>` ×10 | |
| Elcaro/exit | 1 | 丢弃 | 4：`</odiv>` `</ospan>` | |
| 需要我帮你PRTS么 | 1 | 看位置 | 110：`</strong>` | 这页本来就因 §7.1 跑不起来 |
| Charinfo | 1 | 看位置 | 1275 起：`</a>` ×21 | |
| SetCharacterv2 | 0 | 看位置 | 2495 起：`</a>` ×13 | |
| Charinfo/sandbox | 0 | 看位置 | 1219 起：`</a>` ×13 | |
| EnemyDataController/sandbox | 0 | 丢弃 | 68–123：`</sub>` ×24、`</a>` ×2 | |
| GachaSimulator（及 /fork、/sandbox） | 0 | 看位置 | 346、351：`</a>` `</span>`；546：`</span>`（/fork、/sandbox 行号不同） | |
| ShopItemSelectAll、ShopItemTotalCost | 经 模块:EventShopList（137 页） | — | — | 初扫命中是 Smarty 误判，排除后**无命中** |
| PropertyCalc/sandbox | 0 | 看位置 | 142、144：`</td>` | |
| Akteamsign / Akteamsign/update / AkteamsignLittleEnhance | 用户页 | 看位置 | `</span>` ×1；`</option>` ×5；`</option>` ×4 | |
| PurgeBy | 用户页 | 看位置 | 37、67：`</a>` `</li>` | |
| Krliov/test1、Krliov/test2 | 0 | 看位置 | `</em>` `</span>` `</li>` | |
| Enkosand | 0 | 丢弃 | 85、86：`</g>` `</svg>` | |
| Sandbox2、ZheiSandbox | 0 | 看位置 | `</span>`；`</a>` | |
| EventTimeline | — | — | — | 07:15 那版已改成 `<div … />`，当前源码无命中；但见 §6.3 |

（ShopItemSelectAll / ShopItemTotalCost、EventTimeline 两行只是留作说明，不计入 32 个。）

### 6.3 现网复核

对抽样页面取 `useformat=desktop` / `useformat=mobile` 两份 HTML，逐个对比正文里的内联 `<script>`，再找脚本外像 JS 的文字：

| 页面 | 结果 |
| --- | --- |
| **集成战略**、**危机合约** | **手机版仍在漏**：正文里露出 `');var $countdown =$('` 等 8 段。两页的解析缓存还是 EventTimeline 07:15 之前的版本（集成战略最后编辑 06:42），需要 purge |
| 沉沦者的黑流树海 | 已正常 |
| 源石虫、Lancet-2、0-1 坍塌/BEG、首页、落叶逐火2026、ORACLE DATABASE、沙中之火/事件一览 | 脚本里的闭合标签被删（见 §6.2），脚本外无漏出 |
| 时装回廊、干员预告、音律联觉/熠曲丰碑、光荣之路模拟器、个人名片一览、首页场景一览、揭幕者们/样片、需要我帮你PRTS么 | 与桌面一致 |

### 6.4 写法约定

内联 `<script>` 里不出现 `</` + 字母：

- 建节点用 `document.createElement` / `$('<div>', {…})`，不拼 HTML 字符串；
- 非拼不可时写成 `<\/div>`（JS 里 `\/` 就是 `/`），Subname 就是这么写的；
- 自闭合写法 `$('<div class="x" />')` 也能避开（EventTimeline 07:15 的修法），但只对 jQuery 有效，纯 JS 的 `innerHTML` 不认。

可以考虑给 wikibot 加一条 `detect_only` 规则，扫 `<script>` 里的 `</[A-Za-z]`（记得先剥掉 Smarty `<!--{…}-->`，否则 `regex_replace:"/(script|<script)/"` 会被当成 `<script` 开头）。

## 7. 另两类在用 bug

### 7.1 `RLQ.push(function () { … })` 里用 `$`

`startup.js` 处理 RLQ 时，函数形式的条目**立即执行**（`mw/resources/src/startup/startup.js:141-145`）。那时 base 模块 `jquery` / `mediawiki.base` 还在异步加载。
只有数组形式 `RLQ.push(['jquery', fn])` 会交给 `mw.loader.using`，等 jQuery 到了再跑（`mw/resources/src/mediawiki.base/mediawiki.base.js:901` 起）。

探针：拦截现网 源石虫 的 HTML，在 `</body>` 前插一段，分别记录内联执行时、函数形式回调里、数组形式回调里的 `typeof jQuery`：

| | 内联 | `RLQ.push(fn)` | `RLQ.push(['jquery', fn])` |
| --- | --- | --- | --- |
| 桌面 ×3 | undefined / function / undefined | undefined / function / undefined | function ×3 |
| 手机 ×3 | undefined ×3 | undefined ×3 | function ×3 |

所以函数形式里直接用 `$` 的微件**多数时候在报错**。现网实测 [需要我帮你PRTS么](https://prts.wiki/w/需要我帮你PRTS么) 桌面、手机各两次都是 `$ is not defined`。
在用的同类：**Html5media**（模板:微博带视频时）、**SideBarPic**（30 个用户页）。没人用的：Meme-notice、Akstylemenu、Scaler、SetCharacter、Rafom、PropertyCalc/sandbox。
`DOMContentLoaded` 同理不保证 jQuery 已到，`window.onload` 和用户事件回调里才稳（Passages switch、Weekly 属于后者）。

改成纯 JS 自然就没这个问题；只想最小修，就把函数形式改成 `['jquery', fn]`。

### 7.2 微件自带一份 jQuery

`<script src=".../jquery.min.js">` 会把 `window.$` / `window.jQuery` 换成另一份。RL 模块拿到的是包装函数参数里的 jQuery，不受影响；
但页面上此后用全局 `$` 的代码（别的微件、小工具、用户脚本）拿到的是一份没有 MediaWiki 插件（`makeCollapsible`、`tablesorter`、`textSelection` …）的旧版本。

| 微件 | 版本 | 使用 |
| --- | --- | --- |
| XbEvent | jsdelivr jQuery 3.6.0 | 3 个主名字空间页面 |
| Charinfo | static.prts.wiki jQuery 2.0.0 | 1 个测试页 |
| Hydrogina/picopen | code.jquery.com 1.8.0（http） | 0 |
| ZheiSandbox2 | jsdelivr 3.6.0 | 0 |
| Garanpage | 内联 1.11.1 | 用户页 |

## 8. 建议顺序

1. **马上**：purge 集成战略、危机合约（§6.3），以及其他经 `#lst` 嵌了 `集成战略开头` 段、在 07:15 前解析过的页面。
2. **修现网报错**（顺带去 jQuery）：需要我帮你PRTS么、Html5media（建议直接删掉那两段 JS）、SideBarPic。
3. **去掉自带 jQuery**：XbEvent 删 CDN 那行。
4. **只依赖 jQuery 的在用微件按使用量迁**：Passages switch → Subname → MemoryMedalCatcher → NoReferer → SkinGallery → AKThemeFramework → AKCollapse → Spoilerhide / ShopList / HomeBG* / Range/act38side / Elcaro* → CardThemePreview。
   EnemyDataController、AKCollapse 等是 Enko 近期在改的，先打招呼。迁的时候一并清掉 §6.2 的 `</`。
5. AkComponents、Mpstyle/newskin 各一行，跟着本仓库对应迁移顺手改。
6. **不迁**：CharEquipSelector（OOUI）、Collapsible-block/lazyload/head（jQuery 插件）、ScenarioSimulator（体量与维护方）、Charinfo；§4 的不迁，标「建议清」的找作者确认后删。
