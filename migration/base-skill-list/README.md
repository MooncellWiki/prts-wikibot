# 后勤技能一览切到 BaseSkillList（`base-skill-list`）

2026-11-06 · `后勤技能一览` r406224 → 源文件 `后勤技能一览.wiki`（旧版存 `后勤技能一览.old.wiki`）、10 个设施页 ·
脚本 `scripts/base_skill_list_apply.py`

状态：**已上线**（2026-11-06 22:21，BotCathPalug）

## 改法

prts-widgets#447（`0f667cb`）合入后，`Widget:BaseSkillList` 已带构建产物。所有皮肤同时切，不留旧版，也没有按皮肤分流。

- **`后勤技能一览`**：整页换成 参阅 + `{{#widget:BaseSkillList}}`。去掉 `{{#widget:style}}` 暗色补丁（补的是旧表格和 tippy）、
  `{{#Widget:MathJax4}}`、`{{:后勤技能一览/store}}`。旧页面没有分类，不会丢
- **10 个设施页**：`{{#lsth:后勤技能一览/store|<设施>}}` → `{{#widget:BaseSkillList|room=<设施>}}`，章节标题不动
- **`罗德岛基建/贸易站`**：唯一多一行 `{{#Widget:MathJax4}}` 的设施页，一起换掉。页面上的 4 处公式都在这张表的备注里
  （雪雉那两条技能的 `\( … \)`），表外没有；微件读到备注里有公式时自己载入 MathJax（`math.ts`）。
  r448223 删掉「赤金交付数的数学期望」之后，表外就没有公式了
- **`后勤技能一览/store` 留着**：`模板:后勤技能信息/store` 只在 `{{PAGENAME}}` 等于这一页时才 `#cargo_store`，
  别的页面不嵌它不影响 `building_skill2`（720 行）

- **`游戏数据基础/en`、`/jp`**：`[[后勤技能一览#训练室|…]]` 这个章节锚点没了，改成微件的筛选链接 `#room=1-TRAINING`

设施页里的微件不读也不写地址栏（`Main.vue` 的 `if (!store.room)`），不会和 tabber 的 `#xxx-0` 抢 hash。

## 验证（线上）

先切贸易站，四种皮肤都过了再切其余 10 页。URL 加随机参数绕过 CDN。

| 页面 | 皮肤 | 结果 |
| --- | --- | --- |
| 贸易站 | Arknights / 旧 Vector / Vector 2022 / Minerva | 96 行；4 处公式排好，没有残留 `\(`；无横向溢出（Minerva 390px 章节展开后） |
| 后勤技能一览 | Arknights / 旧 Vector / Vector 2022 / Minerva | 10 组、778 条；组头可开合；Minerva 上贸易站组 4 处公式排好 |
| 10 个设施页 | Arknights | 90 / 42 / 113 / 96 / 88 / 109 / 47 / 110 / 6 / 77，合计 778；章节标题都在 |
| 后勤技能一览`#room=1-TRAINING` | Arknights | 只剩训练室一组，110 行 |

`embeddedin 后勤技能一览/store` 已是 0。控制台只有统计脚本（gtag、百度）连不上，与微件无关。

## 回滚

`后勤技能一览.old.wiki` 是旧版全文。设施页的上一版：控制中枢 r443018、发电站 r443332、制造站 r443512、贸易站 r448223、
宿舍 r443528、加工站 r442212、办公室 r443516、训练室 r443519、回收站 r444130、会客室 r443515。
`游戏数据基础/en` r434007、`游戏数据基础/jp` r431218。

## 遗留

- `{{#widget:}}` 不进 templatelinks，`pnpm run update` 也不 purge：prts-widgets 发新版后这 11 个页面的解析缓存里还是旧包地址，
  要跑 `scripts/base_skill_list_apply.py --purge` 才换（2026-11-06 去掉手机版 FILTER 时踩到）
- `后勤技能一览/store` 里 `<includeonly>` 的表头表尾、`模板:后勤技能信息/store` 的查询分支已经没人用，可以另找时间清掉
