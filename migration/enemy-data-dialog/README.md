# 敌人页弹窗在其他皮肤上点不开（`enemy-data-dialog`）

2026-10-12 · `微件:AkComponents` r440779（源文件 `../paradox/微件_AkComponents.wiki`）+
`微件:EnemyDataController` r441024（源文件 `微件_EnemyDataController.wiki`）· 脚本 `scripts/enemy_data_dialog_apply.py`

状态：**已上线**（2026-10-12 23:10，BotCathPalug）。

## 问题

编辑反馈：「AkComponents 无法影响动态生成的 ak 组件，jq 动态搭建的 dialog，class 是添加了的，但是没有效果」。

Enko 10-12 把 `微件:EnemyDataController`（`模板:敌人信息/common2` 第 2 行调用，1832 个敌人页）的三个旧弹窗
（`.EnemyRankModal` 自画遮罩）换成设计系统的对话框：`$(function(){…})` 里用 jQuery 建
`<dialog class="ak-dialog ak-host">` 插到 `<body>` 最前，开关靠 `data-dialog-open` / `data-dialog-close`，
「关于技能」里两个页签用 `.ak-tabs[data-tabs]`（r441022 只有 `ak-dialog`，r441024 加了 `ak-host`）。

线上实测（圣徒瓦列里奥）：

| | Arknights 皮肤 | 旧 Vector（匿名访客默认皮肤） |
| --- | --- | --- |
| 对话框样式 | ✅ | ✅（`ak-scope` 已加上，手动 `showModal()` 与 Arknights 浅色一致） |
| 点「关于技能 / 天赋」、点八项属性评级 | 弹出 | **没反应** |
| 页签「概述 / 表内属性」 | 切换 | **不切换** |
| 右上角 × | 关闭 | **关不掉**（只有 Esc） |

## 原因

- `data-dialog-open` / `data-dialog-close` / `.ak-tabs[data-tabs]` 只是标记，开合由 Arknights 皮肤
  `skins.arknights.scripts` 的 `interactive.js` 在 document 上代理点击。其他皮肤不加载这个模块（`registered`）。
- `微件:AkComponents` 在其他皮肤上只加载样式模块、给 `.ak-host` 加 `ak-scope`、补可折叠面板一条（`../enemy-list-collapse/`），
  没有页签和对话框——之前用它的模板（悖论模拟、登场敌人、Cbox2、Pathnav2）都用不到。
- 所以「class 加上了没效果」：样式那半是生效的，没人在点击时调 `showModal()`。

另外两处：

1. 对话框能拿到 `ak-scope` 靠时序。`$('.ak-host').addClass('ak-scope')` 只跑一次、要等两个样式模块从网络加载完，
   EnemyDataController 只等 jQuery，平时先建好。反过来时对话框会命中微件自己的
   `.client-js body:not(.skin-arknights) .ak-host:not(.ak-scope){visibility:hidden;animation:ak-host-reveal 0s 3s forwards}`
  （特指度高过 `.ak-dialog[open]` 的进场动画），每次打开都要 3 秒才出内容——`<dialog>` 从 `display:none` 出来时动画重新计时。
2. 三个标题 `<h2>` 的 id 与所在 `<dialog>` 相同（`#enemy-skill-modal` 碰巧选中排在前面的对话框），是无效 HTML。

## 改法

**`微件:AkComponents`**（只改其他皮肤分支，Arknights 皮肤上照旧第一行返回）：

- document 的点击代理里，照 `interactive.js` 补页签（点哪个哪个 `is-active` + `aria-selected`，
  同 `data-tabs` 的 `.ak-tabpanel` 只留 `data-tab` 对得上的）与对话框（`[data-dialog-open]` → `showModal()`，
  `[data-dialog-close]` → 关掉所在 `<dialog>`），与原有的面板一条合成一个监听。都挂在 document 上，脚本后建的组件也管得到。
- 打开对话框时，若样式已加载完（`ready`，在加 `ak-scope` 的那次回调里置位）且对话框带 `ak-host`，先补 `ak-scope`，消掉上面的时序依赖。
- `<noinclude>` 说明同步。

**`微件:EnemyDataController`**：三个 `<h2>` 的 id 改成 `<对话框 id>-title`，对话框加 `aria-labelledby` 指向它
（设计系统 `site/components/dialog.md`：标题作 `aria-labelledby`）。其余逐字不变。改前查过模板 `敌人信息/common2`、
`敌人信息/levelcontent` 及两份 styles.css，没有引用这几个 id 的。

## 上线记录

2026-10-12（UTC+8）：

| 时间 | 页面 | 修订 | 输出 |
| --- | --- | --- | --- |
| 23:10:27 | `微件:AkComponents` | r440779 → r441027 | `reports/enemy-data-dialog/live-run.log` |
| 23:10:32 | `微件:EnemyDataController` | r441024 → r441028 | 同上 |

再预演 0 页要改。微件不进 templatelinks，改完不会自动刷新嵌入页：脚本清了圣徒瓦列里奥、源石虫，
随后 `purge_embeddedin.py 模板:敌人信息/common2` 清了其余敌人页（`reports/enemy-data-dialog/purge-common2.log`）。
`微件:AkComponents` 的其他调用方（悖论模拟、登场敌人、Cbox2、Pathnav2）只用到面板一条，行为没变，没另外清，随解析缓存过期换新。

线上复测（圣徒瓦列里奥，URL 加随机参数绕过 CDN；上线前先把新代理注入现网页面点过一遍）：

| 皮肤 | 结果 |
| --- | --- |
| 旧 Vector（默认） | 真实点击：「关于技能」弹出、`dialog "关于敌方技能" modal`（名字来自 `aria-labelledby`）；「表内属性」页签切换；× 关闭；点「防御力」弹出「敌方属性：防御力」+ 评级表；Esc 关闭；「关于天赋」开 / 关；控制台无新报错 |
| Vector 2022 | 开 / 页签 / 关正常，`ak-scope` 在、可见 |
| Arknights | 无回退：开 / 页签 / 关 / 评级弹窗正常，id 不再重复 |

回滚：`微件:AkComponents` 恢复到 r440779、`微件:EnemyDataController` 恢复到 r441024，再清一遍敌人页缓存。
