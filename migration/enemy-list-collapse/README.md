# 登场敌人：其他皮肤上「作战环境&敌人一览表」点不开（`enemy-list-collapse`）

2026-10-11 · `模板:登场敌人` r440740 → 源文件 `模板_登场敌人.wiki`，`微件:AkComponents` r432681 → `../paradox/微件_AkComponents.wiki` ·
脚本 `scripts/enemy_list_collapse_apply.py`

状态：**已上线**（2026-10-11 12:48，BotCathPalug）

## 问题

现网反馈「活动页面下的“作战环境&敌人一览表”在旧版皮肤下无法展开」：活动页「关卡信息」一节的表只有 Arknights 皮肤点得开，
旧 Vector / Vector 2022 / 手机版点了没反应。

10-09 起（Enko r440174、NAAKII r440740）模板从 `wikitable mw-collapsible mw-collapsed`（MW 核心的 jquery.makeCollapsible，各皮肤都有）
改成设计系统的可折叠面板 `.ak-panel.ak-panel--collapsible.is-collapsed`。两半分在不同的地方：

| | 在哪 | 其他皮肤上 |
| --- | --- | --- |
| 收起样式 `.ak-panel--collapsible.is-collapsed > .ak-panel__body { display: none }` | `skins.arknights.components`（`components/panel.css`） | 活动页几乎都有 `{{Cbox2}}`，经 `微件:AkComponents` 加载了这个模块——**有** |
| 点标题栏切 `is-collapsed` | `skins.arknights.scripts`（`interactive.js`），只在 Arknights 皮肤加载 | **没有** |

所以其他皮肤上面板一直收着、点了不动。页面上没有 Cbox2 时则反过来：组件样式没加载，面板是没样式的散排、始终展开。

线上复现（`喧闹法则?useskin=vector`）：`skins.arknights.components` ready、`skins.arknights.scripts` registered（未加载），
点标题前后 `.ak-panel__body` 都是 `display: none`。

## 改法

- **`微件:AkComponents`**：非 Arknights 皮肤那段脚本里补一条 document 级点击委托，与 `interactive.js` 同一条——
  点 `.ak-panel--collapsible > .ak-panel__head` 切换父节点的 `is-collapsed`，`[data-no-toggle]`（prts-widgets 的 Vue 组件自管状态）里的不管。
  Arknights 皮肤上脚本第一行就返回，不会切两次。一页只输出一份，所以也只绑一次。以后别的模板用可折叠面板，写了这个微件就各皮肤都能开合
- **`模板:登场敌人`**：根节点加 `ak-host`、开头写一次 `{{#widget:AkComponents}}`（同 Cbox2 / 悖论模拟 / Pathnav2）。
  不靠页面上恰好有 Cbox2：组件样式、`ak-scope` 作用域和开合脚本都由自己带。其余（`{{#widget:style}}`、参数、结构）一字不动

其他皮肤上面板拿到 `ak-scope` 后排版基线换成设计系统的（字体、正文 16px），与 Arknights 皮肤上一致，面板高度多 8px；Arknights 皮肤上无变化。

## 验证（线上）

上线前在线上页面里注入同一段脚本试过（旧 Vector：点标题 / 标题文字 / `<big>` 都能开合）。上线后（URL 加随机参数绕过 CDN）：

| 页面 | 皮肤 | 结果 |
| --- | --- | --- |
| 喧闹法则 | 旧 Vector | `ak-scope` 已加、可见；点击 `none → block → none → block`；13 个敌人头像；页面里只有一份微件脚本 |
| 火蓝之心 | Vector 2022 | `ak-scope` 已加；点击 `none → block → none` |
| 生于黑夜 | Arknights | `skins.arknights.scripts` ready，点一次切一次（`none → block → none`），没有被切两次 |
| 喧闹法则 | Minerva（m.prts.wiki） | `ak-scope` 已加；点开后手机版头像（`.enemy-sm`）13 个，面板 468px 不溢出 |

截图：`build/shots/enemy-list-collapse-live-{vector,minerva}.png`。

## 落地

```bash
uv run python scripts/enemy_list_collapse_apply.py --dry-run   # 两页 diff
uv run python scripts/enemy_list_collapse_apply.py
```

改模板会自动排 `htmlCacheUpdate` 刷新嵌入页（111 页），重新解析时拿到新微件；匿名访客另受 CDN 缓存影响（最多一小时）。
微件改动本身不刷新别的页面，其他用到它的页面（Cbox2 等）下次重新解析时带上这条脚本，它们没有可折叠面板，无影响。

回滚：`模板:登场敌人` 恢复到 r440740、`微件:AkComponents` 恢复到 r432681。

### 上线记录

2026-10-11（UTC+8），`reports/enemy-list-collapse/live-run.log`：

| 时间 | 页面 | 修订 |
| --- | --- | --- |
| 12:48:08 | `微件:AkComponents` | r432681 → r440779 |
| 12:48:13 | `模板:登场敌人` | r440740 → r440780 |

purge 了 模板:登场敌人、喧闹法则、火蓝之心、生于黑夜，其余靠自动排的 `htmlCacheUpdate`。
