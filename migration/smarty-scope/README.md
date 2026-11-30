# 微件的 Smarty `scope="global"` 防重（`smarty-scope`）

2026-11-08 · 线上扫描（prts web pod 里跑维护脚本：`微件` 命名空间 495 页；全站 83115 页正文找调用方）·
改法 `post-config.smarty-scope.php` · 验证 `scope_test.py`（经 API）、`multi_parse.php`（进程内）

状态：`微件:EventTimeline` 已改 `data-mw-deduplicate` 上线（r448927，见 `migration/event-timeline/README.md`）；
其余 14 个**等站点配置钩子上线**（`docker-config` 的 `k8s/overlays/prts/post-config.php`，未改、未推）。

## 问题

微件用这套写法保证「一页里样式 / 脚本只输出一次」：

```
<!--{assign var=xxxCount value=($xxxCount|default:0)+1 scope="global"}--><!--{if ($xxxCount)<2}--> …样式 / 脚本… <!--{/if}-->
```

Widgets 每次 `{{#widget:}}` 新建一个 `Smarty`（`mw/extensions/Widgets/WidgetRenderer.php`），`scope="global"` 写进的是静态属性
`Smarty::$global_tpl_vars`（`vendor/smarty/smarty/libs/Smarty.class.php:162`），跟着整个 PHP 请求走，不是跟着一次解析走。
一次请求解析多个页面时，第一页以后的页面整段缺失，结果还存进解析缓存：

- API `purge` 带 `forcelinkupdate`（本仓库 `Wiki.purge` 的默认）一次给多个标题；
- 其他一次请求里解析多页的路径（维护脚本、批量渲染）。

普通浏览是一次请求解析一页，所以平时看不出来。微件不进 `templatelinks`，坏掉的缓存页也不会因为改微件而重新解析。

## 盘点（线上 2026-11-08）

15 个微件用了 `scope="global"`（别的 Smarty 跨调用状态 `{counter}` `{cycle}` `$smarty.*` 都没有）：

| 微件 | 守住的 | 调用方（嵌入页数） | 一页最多调用 |
| --- | --- | --- | --- |
| AkComponents | 样式 171 B + 脚本 2.0 KB | 模板:Cbox2/core（8363）、Pathnav2（7259）、敌人信息/levelcontent（1877）、悖论模拟（319）、登场敌人（119） | 约 15 |
| SkinGallery | 样式 9.5 KB + 脚本 4.0 KB（两段守卫） | 模板:时装回廊/半身像（39） | **538**（时装回廊），中位 13 |
| CharShow | 样式 4.3 KB + 脚本 1.0 KB | 模板:CharShow（16） | 20 |
| EnemyDataController | 样式 1.2 KB + 脚本 15.7 KB | 模板:敌人信息/common2（1880） | 1 |
| CollapsibleTables.js | `mw.loader.load('ext.gadget.collapsibleTables')` | 模板:Navbox（10314） | 多个 |
| SkinSwitchLink | 样式 + 脚本 | MediaWiki:Sitenotice top / Sitenotice mobile | 1 |
| SkinSwitch | 样式 + 脚本 | 无 | — |
| NoReferer | `<meta>` + 脚本 | 模板:NoReferer（65） | 1～2 |
| MathJax4 | 配置脚本 + 外链 | 27 个页面正文直接调 | 1 |
| SideBarPic | 样式 + 脚本 | 模板:替换侧边栏底图（30 个用户页） | ≤3 |
| Html5media | 外链 + 脚本 | 模板:微博（44） | — |
| EnemyPage | 样式 13.6 KB | 无（enemy-page 第一版回滚后留下的） | — |
| AudioPlayer | 内联脚本 + 两个外链 | 两个用户沙盒 | 1 |
| LangSwitcher | 外链 + 脚本 | 一个用户沙盒 | 3 |
| EventTimeline | 样式 2.4 KB | 模板:活动时间轴（4） | 1～2 |

「一页最多调用」是抽样页面 HTML 里数每次调用都有的标记（时装回廊 数 `.charskinbtn-container`）。

## 为什么不全换 `data-mw-deduplicate`

- 核心的 `DeduplicateStyles` 只认 `<style>`。15 个里 11 个守的是脚本或「样式 + 脚本」。
- 去重发生在**输出**阶段：解析缓存里存的是每次调用的全文（Widgets 的 `widgetReplacements` 扩展数据里还有一份）。
  SkinGallery 在 时装回廊 538 次 × 9.5 KB 样式 ≈ 5 MB，每次输出页面还要对 537 份逐个过 Remex。
  脚本改成每次都输出、靠 JS 判重，体积问题一样（538 × 4 KB），还要把每段脚本改成能重复执行。
- 在调用方模板里用 Variables 判重（enemy-page 第二版这么做的）能做到每次解析一份，但要改调用方：
  AkComponents 的 6 个调用模板里 Cbox2/core、Pathnav2 各七八千页；MathJax4 是 27 个页面正文直接调；还有两条 Sitenotice。

EventTimeline 每页一两次、只有样式，适合 `data-mw-deduplicate`，已换。

## 改法：站点配置里把 `scope="global"` 收窄到一次解析

`post-config.smarty-scope.php`：给 `{{#widget:}}` 包一层，调用前把 `Smarty::$global_tpl_vars` 换成**这次解析**
（`$parser->getOutput()`，一次解析一个 `ParserOutput`）存下的那份，调用后存回去、清空。`WeakMap` 以 `ParserOutput` 为键，解析结束就释放。

- 微件一行不用改，15 个（连同以后新写的）一起好；同一次解析里照旧只输出一次，不多一个字节。
- 必须用 `$wgExtensionFunctions` + `HookContainer::register`：`HookContainer::getHandlers()` 按
  `$wgHooks` → 扩展 → `register()` 的顺序跑（`includes/HookContainer/HookContainer.php:517`），
  写进 `$wgHooks['ParserFirstCallInit']` 的会被 Widgets 自己的 `setFunctionHook('widget', …)` 盖掉。
- 别的 Parser 实例的解析（如 Sitenotice 单独解析）有自己的 `ParserOutput`，各输出一份——和现在跨请求时一样。
- 只放进 prts 的 overlay，mooncell / fgo 不受影响（那两个站没扫）。回滚：删掉这段。

## 验证（本地沙箱，钩子加在沙箱 `etc/post-config.php`，测完已撤）

**经 API**（`scope_test.py`）：合成微件 `微件:ScopeTest`，5 个页面各调 3 次，一次 purge 带 `forcelinkupdate` 全部解析，再看页面 HTML
（`Rendering was triggered because: api-purge`，即看的就是 purge 那次的结果）：

| | 第 1 页 | 第 2～4 页 | 每页计数 |
| --- | --- | --- | --- |
| 不加钩子 | 1 style 1 script | **0** | 4、5、6 … 接着上一页数 |
| 加钩子 | 1 style 1 script | 1 style 1 script | 每页 1、2、3 |

**进程内、真实微件**（`multi_parse.php`，一个进程里依次解析 6 个真实页面，数原始输出）：

| 页面 | 不加钩子 | 加钩子 |
| --- | --- | --- |
| 时装回廊/时代 | SkinGallery 脚本 1 | 同左 |
| 阵地击人手 | AkComponents 样式 1 脚本 1、Navbox 加载 1 | 同左 |
| 鼎丰楼茶室 | **无** | AkComponents 样式 1 脚本 1 |
| 魔王 | **无** | AkComponents 1 / 1、Navbox 加载 1 |
| 泥岩(敌方) | **AkComponents 无** | AkComponents 1 / 1、Navbox 加载 1 |
| 磨难14-20 列王行迹 | **无** | AkComponents 1 / 1、Navbox 加载 1 |

（经 API purge 真实页面做不了对照：这些页面的解析缓存键带 `MyVarLoggedIn=no` 等，机器人 purge 存的那份匿名浏览用不上，浏览时重新解析。）

顺带看到的核心行为，与本改动无关：同一页里**参数完全相同**的两次模板调用，第二次直接复用第一次的展开
（`PPTemplateFrame_Hash::cachedExpand`），连微件占位符一起，所以守住的那段会出两次（合成测试第 5 页：计数 1、1、2）。

## 上线

1. `post-config.smarty-scope.php` 去掉开头两行，追加到 `docker-config` 的 `k8s/overlays/prts/post-config.php` 末尾；推送后 Argo CD 同步，web pod 滚动更新。
2. 不用改微件、不用清缓存：之后的每次解析都对；以前批量 purge 留下的缺样式缓存页随解析缓存过期（86400 s）或下次编辑恢复。
3. 上线后本仓库的 purge 不用再逐个、不带 `forcelinkupdate`。
4. 沙箱 `scripts/sync-config.sh` 同步一次。

## 顺带发现、没动的

- `CharShow` 与 `SkinGallery` 共用 `skinGalleryCount`（抄过来没改名）：两个都用的页面，后出现的那个缺样式和脚本。钩子管不到，要改名。
- `SkinSwitch` 与 `SkinSwitchLink` 共用 `skinSwitchCount`：两个脚本都在 document 上接 `.skin-switch` 的点击，共用计数正好不会切两次，留着。
- `Html5media`、`SideBarPic` 在 RLQ 的函数形式里用 `$`（`docs/微件jQuery依赖盘点.md` 的同类问题）。
