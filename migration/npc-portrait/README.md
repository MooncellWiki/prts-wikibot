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
