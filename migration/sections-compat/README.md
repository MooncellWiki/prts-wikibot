# 章节折叠上线前的 wiki 侧兼容

皮肤 a9063ee（同步设计系统到 347735e）接入了上游的章节折叠 `sections.js`：`.mw-parser-output` 顶层每个 `.mw-heading2`
之后、下一个之前的内容包进紧跟着的 `section.ak-section`。**任何宽度都包**，桌面 / 平板只是不出开关（阅读设置
`ak-sections-on` 默认只在 ≤639 开）。所以凡是「从 h2 沿兄弟往后找」或「从内容往前找兄弟 h2」的脚本、`.mw-parser-output > …`
的子选择器，皮肤一上线在所有宽度上都会碰到新结构。现网皮肤目前是 v0.1.31（e62eef0，镜像 v1.43.9-55），还没有包节。

脚本 `scripts/sections_compat_apply.py`，整页覆盖、核对底稿修订号。

## 扫描

沙箱库（生产备份）的 模板 / 微件 / 模块 / 站点 CSS·JS 与本仓库 `migration/` 里的文件，找
`.mw-parser-output >`、`h2` / `.mw-heading` 后面跟 `+` / `~`、遍历 `.mw-parser-output` 子元素、`querySelectorAll('h2')` 之类：

| 位置 | 结论 |
| --- | --- |
| `微件:ListOrderToggle` | **section 模式会坏**，已修，见下 |
| `微件:MarkerFilter`（10 个肉鸽 / 卫戍协议图鉴页） | 不用改。沙箱库里是旧版（r416202，靠 `.mw-headline` 找标题），现网 r420910 已经按 `.mw-heading2` 块找标题、条目遇 h2 块即止；从标题块往后找到下一个匹配标题，包节后中间就是那个 section，整块判断、整块隐藏，结果与不包节时一致（见验证） |
| `MediaWiki:Gadget-7thStyle2022.css:790` `.mw-parser-output > .nomobile > h2` | 只限 `skin-vector-2022`，不管 |
| 设计系统 `base/typography.css` `.mw-parser-output p:last-child { margin-bottom: 0 }` | 包节后每节最后一段也命中，但它与下一个 h2 的上边距本来就折叠，看不出差别 |

别的没有依赖顶层结构的写法。**沙箱库落后于现网**（MarkerFilter 就差了一版），扫出来的要拿现网的源码再看一遍。

## 微件:ListOrderToggle

section 模式（`{{#widget:ListOrderToggle|section=…}}`）从每个排序锚点往前找同级兄弟，碰到指定的 h2 才算本节。
包节以后 h2 在 section 外面，锚点往前找到 section 开头也碰不到，条目一个都收不到，按钮点了没反应。
用到 section 模式的只有 `个人头像一览`（「特殊获取」「活动头像」两处）；`首页场景一览`、`个人名片一览` 是 following 模式，
页面没有顶层 `==` 标题，`sections.js` 不包，不受影响。

改法：

- `inSection(node, h)`：h 后面紧跟着 `section.ak-section` 时，本节的条目就是它的直接子元素（`node.parentNode === sec`，
  与原来「同级兄弟」的语义一致）；否则照旧往前找兄弟。现网皮肤还没包节时行为不变。
- `place()`：重排时插回标记**当前**所在的父节点，不用第一次点击时记下的那个——先点、后包节时节点被搬进 section，旧的父节点已经不对。

验证（现网 `个人头像一览`，注入皮肤仓库里的 `sections.js` 模拟包节，`ak-sections-on` 设成 all）：

| 情形 | 旧脚本 | 新脚本 |
| --- | --- | --- |
| 包节 | 两处都点了没反应 | 两处倒序、再点恢复 |
| 不包节（现网现状） | 正常 | 两处倒序、再点恢复 |
| 先点一次、再包节 | — | 不报错，之后照常倒序 / 恢复 |

`首页场景一览`、`个人名片一览`（following 模式）推完各点两次，倒序、恢复正常。`首页场景一览` 加载时有一条
`Cannot read properties of null (reading 'classList')`，来自 APlayer（`aplayer@1.10.1`），Vector 2022 下一样，与本改动无关。

MarkerFilter 同样注入 `sections.js` 量过：`岁的界园志异/珍玩集册`、`水月与深蓝之树/生物制品陈设` 各点 4 种标记，
「编号. / No.」标题的隐藏与本节有没有可见条目逐个对得上（错 0），别的标题没被藏，再点一次清得干净；包节与不包节结果完全相同。

## 推送

| 页面 | 新 rev | 回滚到 |
| --- | --- | --- |
| `微件:ListOrderToggle` | 440810 | 429555 |

微件不进 templatelinks，改了不会自动刷新嵌入页，脚本推完清了 `个人头像一览`、`首页场景一览`、`个人名片一览` 的解析缓存。

## 还没解决的

- **正文没法关折叠**：`data-ak-sections="off"` 要写在 `.mw-parser-output` 本身，`.ak-no-sections` 走 `closest()` 只看自身和祖先，
  wikitext 都写不到。哪个页面要关（工具页、版面特殊的活动页），得在上游 `sections.js` 或皮肤里加开关（认正文顶层的标记元素，或魔术字），已报给用户。
- **收起时初始化量尺寸的微件**：收起的节是 `hidden="until-found"`（`content-visibility: hidden`），SpineViewer、BlockStageMapViewer、SkinGallery
  这类初始化时量宽高的，若所在的节默认收起可能量到 0。默认是展开，只影响在阅读设置里选了「收起」的人；皮肤上线后在这几页上量一遍。
