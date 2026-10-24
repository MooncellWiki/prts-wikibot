# 敌人页每级数据：旧皮肤照旧看表格（`enemy-level-table`）

2026-10-17 · `模板:敌人信息/levelcontent` r441162 + `模板:敌人信息/levelcontent/styles.css` r441031
（源文件 `模板_敌人信息_levelcontent.wiki`、`模板_敌人信息_levelcontent_styles.css`）·
脚本 `scripts/enemy_level_table_apply.py`（写入）+ `scripts/enemy_level_table_measure.mjs` / `scripts/enemy_level_table_diff.py`（改前改后逐项比对）

状态：**已上线**（2026-10-17 16:55，BotCathPalug），见文末「上线记录」。

## 问题

`模板:敌人信息/levelcontent` 是敌人页每个「级别 N」那一块（嵌入 1800 多页）。Enko 10-07 / 10-12 把它从 wikitable
改成设计系统的卡片（`.ak-card` / `.ak-attrs` / `.ak-tag`，r441021，CCl4 随后补回文案 r441129 / r441162），
技能 / 天赋的长说明从表头气泡挪进 `微件:EnemyDataController` 建的对话框（文案在 `模板:敌人信息/common2` 里藏着的几个 div）。

模板开头的 `{{#widget:AkComponents}}` 在其他皮肤上也加载组件样式，所以旧 Vector（匿名访客默认皮肤）、Vector 2022、Minerva
看到的也成了卡片，没有按新旧皮肤分开。同时表格用的样式被一起删掉了：

- `levelcontent/styles.css` 10-07 从 3055 字节（FireflySentinel 的暗色适配 + 本仓库 `theme_apply.py` 的 `enemy-level-diff` / 自动偏好分支）
  换成 379 字节的新版，表格的暗色规则全没了（10-07 到 10-12 之间表格还在线上，暗色下已经没有适配）
- `微件:EnemyDataController` 10-12 删掉了表格用的几条：评级字母贴格子左上角、`.statusRanked` 的 `overflow: hidden`、
  地位有变更时图标反白（`.class_rank_changed img`）、目标价值表头的蓝 / 红底、窄屏（≤500px）表头缩字号（`.narrowTitle`）、
  `td.statusRanked:hover` 压过皮肤行悬停的那条

## 改法

解析缓存不分皮肤，wikitext 里判断不了当前皮肤，所以两版都输出，由 body 上的皮肤类二选一（同 `模板:首页/旧版`、`模板:页面迭代`）。

**`模板:敌人信息/levelcontent`**：

- 卡片一字不动，外层只多一个类 `prts-enemy-level-card`
- 卡片后面接回原来的表格，外包 `<div class="prts-enemy-level-table">`。底稿是 Enko 改卡片前最后一版表格（r440977，含 CCl4 10-12 的文案），再改：
  - 去掉 `ak-compact`（Enko 10-07 加的，只在设计系统的表格样式里有用，其他皮肤上本来不生效）
  - 气泡文案与卡片一致：攻击方式、攻击半径、基础嘲讽等级、目标价值四处换成卡片里的最新文案；卡片里去掉的地位、描述、移动速度三处气泡也去掉
    （移动速度的说明在点数值格弹出的评级对话框里）
  - 技能 / 天赋表头的长气泡、技能表三个列头的气泡换成一个问号（`.open-about-skill` / `.open-about-talent`，样子同原来的气泡问号），
    点开的是卡片「关于技能 / 关于能力」按钮开的同一个对话框（概述 + 表内属性两个页签）。文案只在 common2 维护一份
  - 不再 `#ask` / `#subobject`：技能循环只读卡片那段已经定义好的变量（`技能N`、`技能N初始` …），所以表格必须排在卡片后面；
    SMW 子对象照旧只由卡片那段写一次
- 开头加一段注释说明两版、改文案要两边都改

**`模板:敌人信息/levelcontent/styles.css`**：

- `body.skin-arknights .prts-enemy-level-table, body:not(.skin-arknights) .prts-enemy-level-card { display: none }`。样式在模板开头引入，排在两版之前，不会先露一下再被藏
- 上面列的表格样式原样找回，全部限在 `.prts-enemy-level-table` 里，碰不到卡片：微件现在把 `.statusRankText` 摆在卡片属性格正中，这里改回左上角
- 卡片 10-12 加的暗色变更格（半透明白底 + 描边）会落到表格的变更格上，表格里改回原来的深底、不描边
- 主题适配的 `enemy-level-diff` 区块照 `theme_apply.py` 的格式放回（重跑那一步是空操作）
- 末尾自动偏好（`skin-theme-clientpref-os`）分支由 `wikibot.theme_os.add_os_branch` 生成。原来卡片那段手写的 `@media (prefers-color-scheme: dark)`
  里写的是 `-night`（与外面那条重复，`-os` 用户没有覆盖到），删掉，换成生成的——**卡片在「自动 + 系统暗色」下的变更格从 `#2f2f2f` 变成与暗色一致的半透明白底**，这是本次唯一碰到卡片外观的地方

全部过了 TemplateStyles 自己的清洗器（`scripts/widget_style/ts_sanitize.php`，沙箱 php 容器里跑），0 报错。

`微件:EnemyDataController` 不用改：评级、对话框开关都是按类名找元素，藏着的那一版也会被处理一遍，无害。
`registLifePoint` 用 `$('.enemyLifeDeduct-value[data-index=…]').text()` 取目标价值，两版各一个时文本拼成 `"22"` / `"00"`，
正负与是否为 0 不变，判定结果不变（实测：五个样本页目标价值 1 / 2，表头都是 `danger`，与原来的表格一致；
目标价值 0 的 `“两栖号”船车` 两版都是 `safe`）。

## 验证

`enemy_level_table_measure.mjs` 记下每一级表格的每个单元格（位置、尺寸、底色、字色、字号、字重、边框、描边、滤镜，连同格子里的评级字母 / 图标 / 气泡）
和卡片的每个元素，`enemy_level_table_diff.py diff` 逐项比对。样本 5 页：源石虫（无技能）、蔓德拉（技能 + 天赋 + 技力槽 + 额外抗性 + 领袖）、
杜卡雷，“君主之红”（4 级、`reindex`）、圣徒瓦列里奥（最新的敌人）、阵地击球手。每页 × 皮肤 / 宽度 × 浅色 / 暗色 / 自动偏好 + 系统暗色。

沙箱先 `--sync-live --sync-only` 同步成线上，量三个状态：

| 状态 | 沙箱上的版本 | 量的皮肤 |
| --- | --- | --- |
| 原来的表格 `table-before` | levelcontent r421469（Enko 动之前）+ styles r432708 + 微件 r432707 | 旧 Vector 1280 / 390、Vector 2022 1280 |
| 现在的卡片 `card-before` | 线上当前（r441162 / r441031 / r441216） | Arknights 1280 / 390 |
| 改后 `after` | 源文件 | 全部 |

| 比对 | 结果 |
| --- | --- |
| Arknights 1280 / 390，卡片 | 浅色、暗色 **逐元素完全一致**，页高不变；只有自动偏好 + 系统暗色下变更格换成暗色的样子（见上） |
| 旧 Vector 1280 / 390、Vector 2022 1280，表格 | 所有单元格位置、尺寸、颜色、字号与原来的表格一致，页高不变。差别只有上面说的气泡：地位 / 描述 / 移动速度 / 三个列头少了问号，攻击半径多了问号（r440977 就有），技能 / 天赋表头的问号换成开对话框的那个 |
| Vector 2022 暗色，目标价值表头 | 字色 `#f8f9fa` → `#ff9d9d`：原来 FireflySentinel 写的扣血红字被 7thStyle2022 小工具的 `table.wikitable th:not([style*="color"])`（0,5,4）压住，现在多一层类（0,6,2）赢了，是原规则本来的意思 |

截图 `reports/enemy-level-table/shots/<页面>-<皮肤>-<宽度>-<主题>-<标签>.png`。

**Minerva**：沙箱没装，在线上 m.prts.wiki 只读模拟——`enemy_level_table_diff.py parse` 存下沙箱两个状态的渲染结果，
`SIMULATE=1` 把线上页面里每一级换成原来的表格 / 改后的卡片 + 表格（连同 levelcontent 与微件的 `<style>`），章节全部展开后量。
改前改后同上：位置、尺寸、颜色一致，差别只有气泡。

**点击**（线上只读，`DOMContentLoaded` 之前把每一级换成改后的渲染结果，页面自己的 EnemyDataController / AkComponents 照常跑，真实点击）：
蔓德拉在旧 Vector 1280、Vector 2022 1280、Minerva 390 上，技能表头问号 → 「关于敌人技能」、天赋表头问号 → 「关于敌人的天赋与能力」、
最大生命值格 → 「敌人属性：生命值」+ 评级表（当前档高亮），× 都关得掉，控制台无报错。

体积：表格那份让页面 HTML 多 2.5%（源石虫）到 10%（杜卡雷，4 级）；表格不跑 `#ask`，解析时间基本不变。

## 上线

```bash
uv run python scripts/enemy_level_table_apply.py --dry-run   # 看 diff，核对底稿还是 r441031 / r441162
uv run python scripts/enemy_level_table_apply.py
```

先写样式页再写模板（模板先上的话，样式到位前 Arknights 皮肤下两版会一起露出来）。模板改完，1800 多页由 htmlCacheUpdate 任务陆续重新解析，
脚本只清了 5 个样本页；要快可以跑 `scripts/purge_embeddedin.py 模板:敌人信息/levelcontent`。主域匿名页面另受 CDN 缓存（最多 5 h）。

底稿被人改过脚本会停下：站内编辑还在改卡片，把他们的改动合进源文件（卡片那段照搬、文案改动同步到表格那段）、更新 `PAGES` 里的修订号再跑。

回滚：两页分别恢复到 r441031 / r441162。

## 上线记录

2026-10-17（UTC+8），上线前 `--dry-run` 核对底稿仍是 r441031 / r441162：

| 时间 | 页面 | 修订 | 输出 |
| --- | --- | --- | --- |
| 16:55:27 | `模板:敌人信息/levelcontent/styles.css` | r441031 → r441633 | `reports/enemy-level-table/live-run.log` |
| 16:55:32 | `模板:敌人信息/levelcontent` | r441162 → r441634 | 同上 |

写完回读两页，与源文件逐字一致。脚本清了 5 个样本页；其余嵌入页靠模板改动触发的 htmlCacheUpdate，没另外跑 `purge_embeddedin.py`——
几分钟后抽查没清过的萨卡兹术师、猎狗、碎骨、法术大师A2、“两栖号”船车，匿名不带参数的 URL（CDN MISS）已经是新版。

线上复测（URL 加随机参数绕过 CDN，不注入任何东西）：

| 检查 | 结果 |
| --- | --- |
| 5 个样本页 × Arknights 1280 / 390、旧 Vector 1280 / 390、Vector 2022 1280 × 三种主题（`measure-live.json`） | Arknights 只看得见卡片，其他皮肤只看得见表格，级数都对 |
| 蔓德拉、圣徒瓦列里奥 × 旧 Vector 1280 / Vector 2022 1280 / Minerva 390（m.prts.wiki）真实点击 | 技能 / 天赋表头问号开对应对话框、评级格开「敌人属性：生命值」、× 都关得掉；评级字母 16 个、目标价值表头 `danger`；无页面报错 |
| 蔓德拉 Arknights 1280 | 卡片的「关于技能」「关于能力」、评级格照旧开关 |

与沙箱 `after` 的逐项比对差在图标宽度（线上 MDI 字体加载出来，问号 0 → 18px）和正文上方内容不同带来的纵向偏移，不是本次改动。

## 没做的 / 要告诉编辑的

- **改文案要改两处**：卡片和表格各一份（模板开头的注释写了）。新皮肤成为默认、旧皮肤退役时，删掉 `<div class="prts-enemy-level-table">…</div>` 整段和 styles.css 里 `.prts-enemy-level-table` 的规则即可
- 表格里的问号和卡片的「关于技能」按钮一样，只能点、不能用键盘打开（`<span>` / `<div>`，没有 tabindex）
- Minerva 上对话框里列表的圆点掉到了对话框左边框外面（截图 `shots/click-蔓德拉-minerva-技能问号.png`）。卡片的按钮打开的是同一个对话框，与本次改动无关，没动
- `theme_apply.py` 的 `enemy_level` 一步还会往 `微件:EnemyDataController` 写 `enemy-rank` 区块（`.EnemyRankModal` 等，旧弹窗已经没有了），重跑前要先改那一步
