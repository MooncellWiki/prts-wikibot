# 高调用量模板的排版（`template-modules`）

2026-12-25 · 要写入的页面 `MediaWiki:Arknights.css`（只有 Arknights 皮肤加载） · 脚本 `scripts/template_modules_apply.py` ·
内容来自 [prts-widgets #562](https://github.com/MooncellWiki/prts-widgets/pull/562)

状态：**未上线，沙箱也没有写过，只在本地渲染验证**。

## 问题

调用量超过 500 的 101 个模板里，43 个在新皮肤下还有排版问题，逐个的现状和处理见
[`docs/高调用量模板盘点.md`](../../docs/高调用量模板盘点.md)。归起来是几件事：

- **宽度不齐**：信息表写死了 500 / 567 / 600 / 700 / 800 / 825 / 1000px 七种宽度，同一页里右边缘有好几条，和标题、提示框、Navbox 都对不上。
- **间距和字号各写各的**：`10pt`、`13pt`、`6pt`、`smaller`、`<big>` 混用，模块之间有的贴在一起。
- **窄屏**：敌方情报 16 列的表头一字一行；上一个 / 下一个在手机上整条隐藏；三层分组的 Navbox 把关卡名挤成一字一行，360 宽时还撑宽整页。
- **对比度**：几处字色和底色都写死，最低 1.5:1。

这些样式大多写在行内，散在几十个模板里。这一步**不改模板源码**，在皮肤的站点 CSS 里统一覆盖，撤掉也只动一页。

## 改法

六个文件，各进一个 `layout:begin/end tpl-<名字>` 区块，放在 `theme-os` 之前。互不依赖，可以只上其中几块。

| 区块 | 管哪些模板 | 改什么 |
| --- | --- | --- |
| `info-table` | 普通 / 突袭关卡信息、关卡装置、关卡模组任务、IngameStory、敌人信息、道具信息、家具信息、装置信息、装置技能、装置出场关卡、收藏品/common | 宽度统一到正文栏宽，上下各留 16px；≤1119 表头收紧，≤639 单元格收紧、多列表头 12px；表里折叠按钮的可点范围上下各扩 8px |
| `enemy-table` | 敌方情报 | 表头不折行，排序箭头挪到文字下面；放不下就在表内横滑，名称列固定在左侧；整表标题靠左；打印时放开换行 |
| `idnav` | Navigator/item、Navigator/enemy | 绝对定位的 600px 灰条改成三栏，跟正文同宽，手机上也显示；灰底加深一档；不打印 |
| `navbox` | Navbox 和各「…导航」 | 和正文之间留 16px；≤639 分组套到第三层时，第二层起把名字挪到列表上面 |
| `labels` | 道具图标、物品数量角标、材料消耗、敌人头像、编队单位、技能类型、掉落标签、收藏品/角标、剧情跳转 | 字号归到令牌；小标签统一直角，去掉发光和投影；技能类型的尺寸同 `.ak-sp` |
| `contrast` | 道具信息、收藏品/common、敌人信息/common2、关卡装置、突袭关卡信息、掉落标签、家具信息 | 写死的配色提到 4.5:1，例外见「没解决的」 |

### 为什么放 `MediaWiki:Arknights.css`

- 要盖的多是行内样式，只能按行内写法匹配并加 `!important`。同一种写法散在很多模板里，进各自的 `styles.css` 要抄很多份。
- TemplateStyles 存不下这些规则：css-sanitizer 6.2.1 只在颜色的位置认 `var()`，`margin: var(--ak-space-4) 0`、`font-size: var(--ak-fs-sm)` 会报错拒存；
  `:is()`、`:has()`、`:focus-visible` 也不认。
- 旧 Vector、Vector 2022、Minerva 不加载这一页，保持原样。选择器仍然都以 `.skin-arknights` 开头。

### 和已有几步的关系

- `../navbox-narrow/`：那边「没解决的」第一条（360 / 375 宽下点开剿灭作战的三层分组，最小宽度 359）由 `navbox` 区块解决。`模板:Navbox/styles.css` 不动。
- `../item-icon-shrink/`：关卡装置、装置技能的技能图标不走 `模板:道具图标`，在手机上同样会被挤小，`labels` 区块按同一个办法处理。
- `../widget-style/`：敌方情报、道具信息的样式从微件搬进 TemplateStyles 之后，这里的规则照样有效。两种状态都试过，敌方情报的表逐格位置相同。
- `../enemy-page/`：第二版把旧的敌人信息表藏起来、换成 `ak-table`，这里的规则选不中新表，不冲突。
- `../mobile-table/` 和 `docs/移动端表格问题归类与适配方案.md` §5.2：`模板:敌方情报` 要不要改成属性卡还待定。`enemy-table` 只让现在的横滑能看，定下来换版式时撤掉这一块就行。
- `docs/nomobile-nodesktop响应式迁移方案.md` E 类里的 `Navigator/item`、`Navigator/enemy`：`idnav` 区块让它们在手机上显示出来，模板里的 `nomobile` 没有动。

## 需要定的一件事：信息表的宽度

`../table-fixed-width/` 把 `800px` 改成 `min(800px, 100%)`，桌面渲染不变。`info-table` 区块**会改变桌面渲染**：1280 宽下原来 500 到 1000px 的表都变成正文栏宽，
短内容的表（家具信息）右侧会空一些。换来的是同一页只有一条右边缘。

嫌宽有两种办法：

- 整体限宽：在 `MediaWiki:Arknights.css` 里写 `.skin-arknights { --prts-module-w: 825px }`。
- 不上这一块：`--only enemy-table idnav navbox labels contrast`。

单个表要例外，在它自己的 `style` 里写 `--prts-module-w:600px`。

## 验证

线上页面用 API `action=parse` 取正文，配本地编出的皮肤和线上的 `MediaWiki:Common.css`、`MediaWiki:Arknights.css`（r457413）渲染，没有写过任何 wiki。
页面是下面「上线后看哪些页」那几个加 `11-6`、`集成战略`、`剧情一览`。

| 看什么 | 结果 |
| --- | --- |
| 撑宽整页 | 360 / 390 / 768 / 1120 / 1280 / 1440 宽，除干员页外没有页面横向撑宽。干员页在本地被立绘画布撑宽，改前改后相同 |
| 浏览器 | 14 页 × 360 / 390 / 768 / 1280，Firefox 153、WebKitGTK 2.52 与 Chromium 的模块宽度、位置一致（112 / 112） |
| 其他皮肤 | 强行把这段加到 Vector、Vector 2022、Minerva 的 6 页 × 390 / 1280，截图与加之前逐像素相同 |
| Navbox | `CE-6` 点开保全派驻：导航框宽度 360 视口下 360 → 336，不再伸出正文；整页高度 360 宽 7227 → 4519，390 宽 6819 → 4275。只有两层的关卡页 390 宽 5954 → 6344，高一点 |
| 打印 | 敌方情报 850 → 718px，16 列都能印出来 |
| 脚本 | `tests/test_template_modules.py`：写入、重跑不变、只上一块、撤掉后还原、始终在 `theme-os` 之前 |

**没有验证的**：线上和沙箱；真的 Safari 和 iPhone；折叠、排序是照核心脚本的结果模拟的；材料掉落、剧情导航、模型这些小部件没有运行。

## 上线

```sh
uv run python scripts/template_modules_apply.py --dry-run
uv run python scripts/template_modules_apply.py -c config.sandbox.toml                      # 先上沙箱
uv run python scripts/template_modules_apply.py --only enemy-table idnav navbox             # 建议先上这三块
uv run python scripts/template_modules_apply.py                                             # 再上其余的
uv run python scripts/template_modules_apply.py --remove                                    # 撤掉，加 --only 只撤几块
```

只改站点 CSS，不用清页面的解析缓存，等 ResourceLoader 的缓存过期就生效。

### 上线后看哪些页

这些页合起来用到 101 个模板里的 98 个，剩下的 `寻访信息`、`Ads/normal`、`Ads/mobile` 没有可见输出。

| 页面 | 重点看 | 区块 |
| --- | --- | --- |
| [1-7 暴君](https://prts.wiki/w/1-7_暴君?useskin=arknights)、[1-12 代价](https://prts.wiki/w/1-12_代价?useskin=arknights) | 关卡信息、敌方情报、模组任务、关卡内剧情、装置 | info-table、enemy-table、labels、contrast |
| [CE-6 实验原件押运](https://prts.wiki/w/CE-6_实验原件押运?useskin=arknights) | 手机上展开关卡导航的「保全派驻」 | navbox |
| [源石虫](https://prts.wiki/w/源石虫?useskin=arknights)、[爱国者](https://prts.wiki/w/爱国者?useskin=arknights) | 上一个 / 下一个、能力栏、级别卡片 | idnav、info-table、contrast |
| [源岩](https://prts.wiki/w/源岩?useskin=arknights)、[提纯源岩](https://prts.wiki/w/提纯源岩?useskin=arknights) | 上一个 / 下一个、道具信息的标题、图标数量 | idnav、labels、contrast |
| [大号货架](https://prts.wiki/w/大号货架?useskin=arknights) | 家具信息变宽后的样子 | info-table |
| [盾卫](https://prts.wiki/w/盾卫?useskin=arknights) | 装置信息、装置技能、出场关卡 | info-table、labels |
| [国王的新枪](https://prts.wiki/w/国王的新枪?useskin=arknights) | 收藏品表的标题、角标 | info-table、labels、contrast |
| [陈](https://prts.wiki/w/陈?useskin=arknights)、[阿米娅](https://prts.wiki/w/阿米娅?useskin=arknights) | 各表右边缘对齐 | info-table、labels |
| [0-1 坍塌/BEG](https://prts.wiki/w/0-1_坍塌/BEG?useskin=arknights) | 应该没有变化 | — |

## 会顺带影响到的

- `info-table` 认的是行内的 `width:min(…)`、`max-width:800px`、`max-width:1000px`，条目里手写同样样式的 `wikitable` 也会变成正文宽，
  包括干员页的天赋、属性、潜能等表。单元格里的嵌套表、浮动表、首页 `.mp`、`.ak-not-prose` 里的表不受影响。
- `labels` 认的也是行内写法，干员页的技能类型标签、技能图标会一起变，和关卡页、装置页一致。
- 不支持 `:has()` 的旧浏览器里，只有关卡模组任务那张表保持原宽。

## 没解决的

- 技能类型：白字在绿、黄底上不到 4.5:1。设计系统的 `.ak-sp` 特意保留了这套游戏配色，不动。
- Navbox 标题 3.6:1：`模板:Navbox/styles.css` 里写明是定好的配色，不动。
- 掉落标签「概率掉落」4.3:1，再加深就和「大概率」分不开；敌人信息能力栏的橙字从几乎看不见提到 3.9:1，还差一点。
- `模板:Color`、`模板:敌人导航格式化` 的 `#0098DC`、`#00B0FF` 在白底上是 3.2:1 和 2.4:1。同样的颜色也会写在深色格子里，CSS 分不出来，
  要改模板，换成 `var(--ak-rt-vup)`、`var(--ak-rt-kw)`。
- 模板以后自己改掉行内宽度和定位（信息表的 `width:min(…)`、`Navigator` 的 `position:absolute`）时，对应的区块可以跟着删。
