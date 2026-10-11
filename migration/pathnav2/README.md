# Pathnav2 改用设计系统路径条（`pathnav2`）

2026-10-05 · `模板:Pathnav2` r401994 → 源文件 `模板_Pathnav2.wiki`，`模板:Pathnav2/doc` r34881 → `模板_Pathnav2_doc.wiki` ·
脚本 `scripts/pathnav2_apply.py`；组件样式随皮肤发版：prts-design v0.1.28 → Skin:Arknights 2a9ff24 → 镜像 v1.43.9-51

状态：**已上线**（2026-10-05 10:01，BotCathPalug；皮肤 v1.43.9-51 先于模板上线）。

## 问题

`{{Pathnav2|关卡一览}}` 是条目正文第一行的「首页 · 所属一览 · 本页」，线上 embeddedin 7066 页（7048 个主名字空间）。
它还是 Vector 时期的写法：

- 十几个绝对定位的 `<div>` 拼出来——左右定死的 `left:22px` / `left:102px`、所属一览一格 `width:68px`、两条 `skewX` 斜杠拼箭头
- `nomobile` / `nodesktop` 双份渲染（`nomobile-nodesktop响应式迁移方案.md` B 类，相似度 0.98）
- 白字靠 `模板:Pathnav2/styles.css`（从 Vector.css 分流来的）、暗色靠同一张表里按 `[style*="left:16px"]` 一条条 `!important` 压回去
- 开头一个 `#switch` 把 `干员图鉴` / `svt` / `ce` / `cc` … 交给 `模板:Pathnav2/core`（FGO 时期的 SMW 上一个 / 下一个导航），
  不填参数时也走这条

设计系统的替身是路径条 `.ak-pathnav`（prts-design 34f4642，`components/pathnav.css`；干员页、关卡页样例正文第一行），
材质取自游戏左上角的顶部菜单：首页、所属一览两块 `#313131` 深色板，板间一道黑缝，板尾箭头压一道主色，本页是浅底文字。

## 改法

### 皮肤：组件进 `skins.arknights.components`

`pathnav.css` 在 v0.1.27 之后才进 prts-design，线上皮肤里没有，所以发了一版：

| 仓库 | 提交 | 内容 |
| --- | --- | --- |
| prts-design | 6282da5 `release: v0.1.28`（tag `v0.1.28`） | 只改三个包的版本号；npm 发布成功 |
| mediawiki-skins-Arknights | 2a9ff24 | `sync-design-system.sh` 同步到 6282da5：新增 `components/pathnav.css`（skin.json 列进 components）、`forced-colors.css` 的路径条一段 |
| mw | 75a4b1fe19a（tag `v1.43.9-51`） | 更新 `skins/Arknights` 子模块；Actions 构建镜像成功 |
| docker-config | c1ee901 | prts / fgo / mooncell 的 mw、caddy 镜像改成 v1.43.9-51 |

jiaxing 上 `docker pull` 了两个 -51 镜像，容器由用户在 Portainer 上换。

### 模板：照设计稿输出 `.ak-pathnav`，各皮肤统一

整条写在一行里（否则解析器会给里面的 `<span>` 包上 `<p>`），结构与设计稿逐元素相同：

```
div.ak-pathnav.ak-not-prose.ak-host.prts-pathnav2.navigation-not-searchable[role=navigation][aria-label=所在位置]
├─ span.ak-pathnav__home > [[首页]]         文字当无障碍名，图标由组件 CSS 画
├─ span.ak-pathnav__up   > [[{{{1}}}]]      不填 1 就没有这一块
└─ span.ak-pathnav__here   {{{2}}} 或 {{PAGENAME}}
{{#widget:AkComponents}}
```

- **参数不变**：`1` 所属一览（线上全部调用都只填了它：关卡一览 / 干员一览 / 家具一览 / 敌人一览 / 重启锚点 / id来源 / Default），
  `2` 本页显示名（没人用，留着）
- **FGO 分支去掉**：沙箱库全量扫描 + 线上 embeddedin 里沙箱库解释不了的 140 页逐页取正文，没有一处传 `svt` / `ce` / `cc` /
  `英灵图鉴` / `活动一览` 之类的值；不填参数的只有旧 `/doc`。`模板:Pathnav2/core` 及其子页不再被调用，页面留着
- **`ak-not-prose`**：`templates.md` 的规则，组件不吃正文排版
- **`navigation-not-searchable`**：照旧，搜索索引不收这一行
- **`prts-pathnav2`**：留给页面 / 站点样式单独调整的钩子（同 `prts-cbox2` / `prts-paradox`）
- **不再引用 `模板:Pathnav2/styles.css`**：旧类名一个都不输出，那张表整页作废（页面留着，回滚时还用得上）

### 其他皮肤：`微件:AkComponents`

同 Cbox2 / 悖论模拟：外层标 `ak-host`、写一次 `{{#widget:AkComponents}}`。Vector / Vector 2022 / Minerva 上用 JS 加载
`skins.arknights.components` + `skins.arknights.fonts`，加载完给 `.ak-host` 加 `ak-scope`；Arknights 上脚本第一行就返回。
已经用了 Cbox2 / 悖论模拟的页面早就加载这两个模块，一页里写多次也只输出一份；其余页面（多是关卡页）在其他皮肤上多加载这两个模块。

**微件写在条的后面，不能写在前面**：微件输出的 `<style>` / `<script>` 被解析器包进一个空的 `<p>`，写在前面时这个 0 高的段落的
下外边距（Arknights 上 16px）落在路径条上方，条往下挪 16px（沙箱实测：192 → 208px）；写在后面时它与条自己的 16px 下外边距折叠，
条与下面的内容之间仍是 16px。

### 考虑过的另一种：只换 Arknights、其他皮肤不变

解析缓存各皮肤共用，模板输出不能按皮肤分叉，要让其他皮肤逐像素不变只能两种条都输出：旧条原样保留、前面加新条，
`Pathnav2/styles.css` 里 `body.skin-arknights .pathnav2.navigation-not-searchable { display: none !important }`（旧条行内写着
`display:block`；`模板:Navigator/default` 照抄的灰色条没有 `navigation-not-searchable`，不会误藏）+
`body:not(.skin-arknights) .prts-pathnav2 { display: none }`。沙箱上做出来并对照线上验证过（其他皮肤上旧条宽高、配色、与下文间距
和线上完全一致），但要长期背着两份 DOM，按用户意见改成直接替换、各皮肤统一新样式。

## 验证

### 沙箱

本地 `../mediawiki-skins-Arknights` 就是沙箱挂进去的皮肤，同步后沙箱的 `skins.arknights.components` 里有 `.ak-pathnav`（20 处）。
`config.sandbox.toml --any-base` 写入模板与文档后 purge。

| 页面 | 皮肤 / 主题 / 宽度 | 结果 |
| --- | --- | --- |
| 银灰（干员一览） | Arknights 1440 浅色 / 暗色 | 条 187×32，两块板 `#313131` 白字，本页浅色 `#f5f5f5` / 暗色 `#232425`，与设计稿干员页样例一致；条顶紧贴正文顶 |
| 银灰 | Arknights 390 | 加高到 36px（组件的手机档） |
| 银灰 | 旧 Vector / Vector 2022 1440 | 加上 `ak-scope`，与 Arknights 浅色同一个样子 |
| A-3 最后的炎魔（关卡一览） | 同上五种 | 同上，本页名完整 |
| 纸箱小凳（家具一览，经 `模板:家具信息`） | 同上五种 | 同上 |
| 重启锚点/外勤储备中心（长页名子页面） | Arknights 320 | 条撑满正文栏 296px，本页名省略号收尾，页面不横向溢出 |
| 模板:Pathnav2（文档里的示例） | 同上五种 | 同上 |

旧 Vector 在 320px 宽时正文栏本身只剩 95px、整页溢出到 406px（Vector 自己的版式），条不超出正文栏。

### 线上

上线后 URL 加随机参数绕过 CDN，4 个抽样页（银灰、A-3 最后的炎魔、纸箱小凳、重启锚点/外勤储备中心）× 7 种环境，28 组全部是新条、没有旧条残留：

| 皮肤 / 主题 / 宽度 | 结果 |
| --- | --- |
| Arknights 1440 浅色 / 暗色 | `display:flex`，32px 高，两块板 `#313131`，本页浅色 `#f5f5f5` / 暗色 `#232425`；条顶紧贴正文顶，与下文间距 16px |
| Arknights 390 | 36px 高，页面不横向溢出 |
| 旧 Vector 1440 浅色 / 系统暗色 | 加上 `ak-scope`，与 Arknights 浅色一致（旧 Vector 钉亮色，同悖论模拟） |
| Vector 2022 1440 系统暗色 | 同上（匿名用户是 `clientpref-day`） |
| Minerva（m.prts.wiki）390 | 加上 `ak-scope`，36px 高、与 Arknights 手机档一致，不溢出 |

没 purge 的 `1-7 暴君`、`陈` 用 API parse 取到的也已是新条。

截图：`build/shots/pathnav-*.png`（沙箱）、`build/shots/pathnav-live-*.png`（线上）。

## 旧样式的残留

站内还写着 `.pathnav2*` 的：`MediaWiki:Vector.css` / `Mobile.css` 的 `.pathnav2-center a` 白字、`Gadget-7thStyle2022.css` 的
`body.skin-vector-2022 .pathnav2 …`。**不删**：`模板:Navigator/default` 照抄了一份灰色的 Pathnav2（同样的类名），还靠它们。
`vector_split_apply.py` 的 pathnav2 一步（给 `Pathnav2/styles.css` 补白字）已撤，否则重跑会把旧规则写回那张作废的表。

## 落地

```bash
uv run python scripts/pathnav2_apply.py --dry-run   # 文档 + 模板两页的 diff
uv run python scripts/pathnav2_apply.py
```

脚本先问源站（load.php 加随机参数绕过 CDN 的 5 分钟缓存）皮肤里有没有 `.ak-pathnav`，没有就停；两页各自核对还是盘点时的版本。
改的是模板，线上会自动排 `htmlCacheUpdate` 刷新 7066 个嵌入页；脚本另外 purge 5 个抽样页。匿名访客另受 CDN 缓存影响（最多一小时）。

回滚：`模板:Pathnav2` 恢复到 r401994、`模板:Pathnav2/doc` 恢复到 r34881（旧模板引用的 `Pathnav2/styles.css` 没动过）。
皮肤里多一个没人用的组件无害，不用回滚镜像。

### 上线记录

2026-10-05（UTC+8）。容器换到 v1.43.9-51 后第一次空跑被挡下：脚本查皮肤时拿到的是 CDN 上缓存的旧 load.php（age 189s），
改成加随机参数直接问源站后通过。

| 时间 | 页面 | 修订 | 输出 |
| --- | --- | --- | --- |
| 10:01:21–27 | `模板:Pathnav2/doc` | r34881 → r434632 | `reports/pathnav2/live-run.log` |
| 同上 | `模板:Pathnav2` | r401994 → r434633 | 同上 |

脚本随后 purge 了 5 个抽样页，其余嵌入页靠自动排的 `htmlCacheUpdate`。
