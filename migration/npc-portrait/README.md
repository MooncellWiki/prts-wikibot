# 泰拉人名录剧情立绘（`npc-portrait`）

2026-10-30 · `模板:剧情立绘`、`模块:剧情立绘`、`模板:角色考据` · 脚本 `scripts/npc_portrait_stopgap_apply.py`（止血）

## 问题

[泰拉大典:角色/其他](https://prts.wiki/w/泰拉大典:角色/其他)（泰拉人名录）10-27 并入剧情角色一览的内容后涨到 348 KB、516 个
`{{角色考据}}`，整页解析 walltime 39.3 s / CPU 16.3 s，96.6% 在 358 次 `{{剧情立绘}}` 里。站点 `$wgRequestTimeLimit = 25`、
FPM `request_terminate_timeout = 30`：网页请求里做整页解析的路径（保存后跳回、整页预览、purge、缓存过期后的首次访问）都会 5xx。

`{{剧情立绘}}` 每次一个 DPL：`titleregexp=key\.png$|key[_\-\$].*\.png$`。DPL 生成不带锚点的 `page_title REGEXP`，用不上
`(page_namespace, page_title)` 索引，每次扫完文件名字空间约 4.2 万个标题。DPL 还把解析缓存期压到 3600 s，页面每小时重解析一次。

对照：剧情角色一览 444 KB、576 个角色、761 张图，文件名写死不走 DPL，整页 1.75 s、缓存 24 h。慢的不是页面长度。

## 止血（已上线）

| 时间 | 页面 | 修订 | 改动 |
| --- | --- | --- | --- |
| 21:24 | `模块:剧情立绘` | 新建 r444450 | 按 key 生成 titlematch 前缀 |
| 21:24 | `模板:剧情立绘` | r444347 → r444451 | `titleregexp` → `titlematch={{#invoke:剧情立绘\|titlematch\|…}}`；随后 purge 了 16 个嵌入页 |

titlematch 是 `page_title LIKE '前缀%'`，走索引。每个 key 四个前缀，对应原正则的四种结尾：
`Avg key.png`、`Avg key %.png`、`Avg key-%.png`、`Avg key$%.png`（`doctor` 是 `Npc doctor`；显式 `id=Avg avg npc 245` 本身就是前缀）。
**下划线一律写成空格**：DPL 把 titlematch 里的空格转成 `\_`（字面下划线）；直接写下划线会被当成 LIKE 的单字符通配符，
索引只能用到第一个下划线之前。

上线前没保存任何东西先验了一遍（`scribunto-console` 跑未保存的模块生成全部 titlematch，再整批 `action=parse` 358 个 DPL）：

- 511 个条目里 510 个取到的文件和现网逐个一致；希尔多出 `Avg_avg_npc_248.png`，原正则同样匹配（缓存版渲染之后才传的）。
- 先期 5 个 key 的对照：REGEXP 0.43–1.17 s，LIKE 0.06–0.11 s，文件相同（44 个）。

上线后（缓存 20261030132453）：

| | 之前 | 之后 |
| --- | ---: | ---: |
| walltime | 39.3 s | 11.4 s |
| CPU | 16.3 s | 10.1 s |
| `模板:剧情立绘` 合计 | 36.4 s | 9.0 s |
| 立绘 tab | 3059 | 3060 |
| 解析缓存期 | 3600 s | 3600 s（DPL 仍在） |

剩下的 10 s 基本是 3060 张图 + tabber 的渲染，和 DPL 的缓存期一起由下面的新版去掉。

## 新版：立绘改由前端从 torappu 取图（已上线）

| 时间 | 页面 | 修订 | 改动 |
| --- | --- | --- | --- |
| 22:12 | prts-widgets | [#451](https://github.com/MooncellWiki/prts-widgets/pull/451) 合入 3485d8f | NpcPortrait 入口。部署 job 第一次连 prts.wiki 超时（构建、上传 OSS 已成功，没改到任何 Widget 页），重跑失败 job 后通过 |
| 22:17 | `Widget:NpcPortrait` | 新建 r444459（CI） | 构建产物 |
| 22:18 | `模板:角色考据` | r444346 → r444482 | 占位 + 每页一次 `{{#widget:NpcPortrait}}` |
| 22:18 | `模板:角色考据/doc` | r395796 → r444483 | `文件` 参数、`nottitleregexp` 说明 |
| 22:18 | `泰拉大典:角色/其他` | r444198 → r444484 | 博士补 `|文件=Npc doctor.png`；随后 purge 本页与其余 5 个嵌入页 |

上线后（缓存 20261030141855）：

| | 原来 | 止血 | 新版 |
| --- | ---: | ---: | ---: |
| walltime | 39.3 s | 11.4 s | **1.72 s** |
| CPU | 16.3 s | 10.1 s | 1.67 s |
| 解析缓存期 | 3600 s（transient） | 3600 s（transient） | 86400 s |
| HTML | 3.95 MB | 3.95 MB | 0.99 MB |
| 立绘 | 3060 个 tabber 面板 | 同左 | 358 个占位，展开才加载 |

现网浏览器核对（`LIVE=1 node scripts/npc_portrait_shots.mjs live`，只展开 6 个样本条目）：Arknights 1280 / 390、Vector、Minerva × 日 / 夜都挂上、无脚本错误；
展开前 torappu 请求 0 个（Minerva 不折叠，视口里两个照常加载），`character.json` 一次，表情切换正常。

演练用的 `用户:BotCathPalug/角色考据`、`用户:BotCathPalug/泰拉人名录立绘测试` 可以删；`Widget:NpcPortrait/dev` 是 prts-widgets 的标准调试页，留着。

`模板:角色考据` 不再调 `{{剧情立绘}}`，改输出占位：

```html
<div class="npc-portrait" data-keys="doctor,avg_npc_048,avg_npc_1360" data-exclude="" data-files="Npc doctor.png" data-name="博士">立绘加载中…</div>
```

每页只插一次 `{{#widget:NpcPortrait}}`（Variables 守卫；放在占位后面，放 `{|` 前面会把表格语法打断）。
prts-widgets 的 NpcPortrait 在占位进入视口时挂载——条目默认折叠，所以读者展开时才拉 `avg/character.json`（gzip 约 130 KB，整页一份）和图片：

- 独立全身图各一个「立绘N」，叠图角色每个表情组一个，组内表情用编号切换。原来 3088 个 tab（梵里妮一人 52 个）→ 622 个立绘。
- 外观用 PRTS Design 组件（`AkTabs` 下划线页签切立绘、`AkChip` 单选芯片切表情、`AkSpinner` / `AkEmpty` / `AkButton`，根节点 `AkScope`）；Vector / Minerva 上第一个条目挂载前经 RLQ 加载 `skins.arknights.components`。页签一行不换行、宽度不往外撑（否则窄屏表格的立绘列被撑到 300px），溢出时横向滚动。
- 叠图按底图原始尺寸把脸叠在 `faceRect` 上，和 StoryPlayer 的 canvas 合成一致。
- `nottitleregexp` 照旧对 wiki 文件名匹配（叠图表情 `Avg_<base>-<表情>.png`，其余 `Avg_<名字>.png`，`#` 换成 `-`；现网 3031 个立绘文件对上 3030 个）。
- `文件=` 补 wiki 上手写的图：只有博士的 `Npc_doctor.png` 不是解包资源。
- `character.json` 的键被 `parseCharacterMap` 折成小写，key 按小写比，资源路径保留原始大小写（`npc_2001_Aya_1`）。

### 核对

- 现网 358 个有 key 的条目，355 个与 DPL 取到的图逐个一致；博士靠 `文件=`；惟任刑警、蕾缪安是 torappu 多出 wiki 没传的表情（惟任刑警的表情名带尾点 `2$1.`，torappu 上确有其图）。
- 整页（rev 444198）换成新模板 `action=parse` 一次：**walltime 1.96 s / CPU 1.91 s**，358 个占位、158 个「暂无剧情立绘」、微件片段 1 处、HTML 3.95 MB → 1.05 MB。没有 DPL，解析缓存期回到站点默认。
- 演练页 `用户:BotCathPalug/泰拉人名录立绘测试`（`scripts/npc_portrait_sandbox_apply.py`，用 `Widget:NpcPortrait/dev` 从本地 Vite 加载）× Arknights 1280 / 390、Vector 1280、Minerva 390 × 日 / 夜（`scripts/npc_portrait_shots.mjs`，截图在 `reports/npc-portrait/shots/`）：11 个占位全部挂上；折叠时 torappu 请求 0 个（Minerva 不折叠，视口里那两个照常加载）；`character.json` 只拉一次；表情切换正常；无脚本错误。
- 一次 Vector 截图里叠图底图（1.29 MB 原图）没加载出来，查得 URL 正常、其余各次都正常，按偶发超时处理：主图加载失败时显示「立绘加载失败 / 重试」，不再露出破图。

### 上线步骤（已执行）

1. prts-widgets 合入 `feat/npc-portrait`，CI 构建、上传 OSS 并把 `Widget:NpcPortrait` 更新成带产物的版本。
2. `uv run python scripts/npc_portrait_apply.py`：先检查 `Widget:NpcPortrait` 已部署，再改 `模板:角色考据`（r444346）、`模板:角色考据/doc`（r395796），给博士补 `|文件=Npc doctor.png`，purge 后读解析报告。

`模板:剧情立绘` / `模块:剧情立绘` 留着：几个用户页还在用（止血版，已走索引）。

### 遗留

- **原图体积**：torappu 只有原图（`x-oss-process` 被忽略）。单图 1024² 约 170 KB，叠图底图 1196² 约 460 KB–1.3 MB + 脸 256² 约 110 KB；wiki 300px 缩略图约 47 KB。展开一个条目的流量是原来的 4–12 倍。建议解包流水线出缩略图（如 480px webp，同 CharacterPreview 的 `MAX_EDGE`），`resolveStoryCharacterAssetByKey` 之外换一个地址即可。
- `模块:GetNpcKeyData` 有 60 个重复的角色名（煌、芙兰卡、雷蛇……），Lua 里后写的覆盖先写的。
