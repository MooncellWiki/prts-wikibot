"""手机上撑宽页面的第二轮（全站扫描复测后剩下的，第九步「全站复测」那张表）。

按组写，每组写完清缓存：

- misc：零散单页。能自然换行的不包外壳——ORACLE 两页地址栏样式的等宽长网址 `overflow-wrap:anywhere`；两张 OST 曲目表作者列
  `David Lin/Erik Castro/…` 在 `/` 后加 `<wbr>`；争锋频道两页写死的 `calc(750px…)` 改 `min(750px, 100%)`；感谢庆典的 `white-space: pre`
  改 `pre-line`；CORRUPT.REC 的 600px 图片限宽；Holy Knight Light 的 poem 用全角空格对齐、行尾伸出（`overflow-x:clip`）；
  愚人节活动一排图标 `flex-wrap`；落叶逐火 `width:100%` 带内边距的按钮 `box-sizing`；部署费用的行内公式 `\\left\\lfloor` 整组不能断行，
  改 `\\lfloor`。表格包外壳的 13 页走第四步的流水线（`build/mts-r2/run_apply.py`），不在这里。
- tpl：模板 / 模块生成的宽表包 `ak-table-scroll`：`模板:敌方情报2`（9 个测试关卡）、`模板:推荐间隔`、`模板:衍生作品信息`（封面格的 tabber
  页签不换行）、`模块:CollectGoalTable`（道具图标不再缩小后 5 档的表放不下）。
- tables：能放下就不横滑——`模板:召唤物信息` 头像 tabber 的页签手机上换行；家具收藏包「收藏包内容」、活动页「关卡信息」两种手写表
  手机上收窄格子左右内边距（图标尺寸不动），表格加类、样式放在样式页。
- widgets：`微件:BilibiliVideo` 写死 760×480 的视频框手机上等比缩小；危机合约 / 尖灭测试任务地图的两个共享样式微件，新皮肤下地图在正文栏里横滑。
  Widgets 不登记模板链接，改完要按用到它的页面清缓存。

见 migration/mobile-table/README.md「第九步」。

    uv run python scripts/mobile_overflow_round2_apply.py --group misc --dry-run
    uv run python scripts/mobile_overflow_round2_apply.py --group misc
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config  # noqa: E402
from wikibot.wiki import Wiki  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
README = "见 prts-skin-migration/migration/mobile-table/README.md"
GROUPS = json.loads((ROOT / "build" / "round2" / "groups.json").read_text(encoding="utf-8"))

WRAP_OPEN = '<div class="ak-table-scroll">'
WRAP_CLOSE = "</div>"
T_OPEN = ("<includeonly>{|", f"<includeonly>{WRAP_OPEN}\n{{|")
T_CLOSE = ("|}</includeonly>", f"|}}\n{WRAP_CLOSE}</includeonly>")

S_WRAP = "手机上撑宽页面：内容改成能换行，不再撑宽。"
S_TABLE = "手机上撑宽页面的表格包横滑外壳（ak-table-scroll，旧皮肤不认这个类，渲染不变）。"
S_PAD = "手机上撑宽页面：表格加类，<640 收窄格子左右内边距就放得下（图标尺寸不动，桌面不变）。"
S_TABBER = "手机上召唤物头像的页签不换行、把表格撑宽：页签包一层，<640 允许换行。"
S_BILI = "视频框写死 760×480，手机上把整页撑宽：最宽 100%，支持 aspect-ratio 的浏览器按原比例缩小高度（桌面不变）。"
S_MAP = "新皮肤下任务地图写死宽度、把手机整页撑宽：地图在正文栏里横向滚动（旧皮肤不变）。"

ADDR = '<div style="max-width: 700px; background: #2f2f2f; color: white; font-family: monospace;">'
ADDR_NEW = ADDR.replace('font-family: monospace;"', 'font-family: monospace; overflow-wrap:anywhere;"')


def wbr_authors(text: str) -> tuple[str, int]:
    """「曲目」表作者列里的 / 后加 <wbr>（只动第三格，别的格子、表外不碰）。"""
    a = text.index("{|", text.index("曲目"))
    b = text.index("\n|}", a)
    lines, n = [], 0
    for line in text[a:b].split("\n"):
        if line.startswith("|") and not line.startswith(("|-", "|+")) and "||" in line:
            cells = line.split("||")
            if len(cells) >= 4 and "/" in cells[2] and "<wbr>" not in cells[2]:
                n += cells[2].count("/")
                cells[2] = cells[2].replace("/", "/<wbr>")
                line = "||".join(cells)
        lines.append(line)
    return text[:a] + "\n".join(lines) + text[b:], n


Edit = tuple[str, str | Callable[[str], tuple[str, int]], str | None, int]

# 页面 → [(摘要, 旧（或改写函数）, 新, 命中次数)]
MISC: dict[str, list[Edit]] = {
    "ORACLE DATABASE/index/pv2": [(S_WRAP, ADDR, ADDR_NEW, 3)],
    "ORACLE DATABASE/index/WHY SO MYSTERIOUS": [(S_WRAP, ADDR, ADDR_NEW, 1)],
    "火山旅梦OST": [(S_WRAP, wbr_authors, None, 11)],
    "音律联觉原声EP": [(S_WRAP, wbr_authors, None, 4)],
    "争锋频道/路人信息": [(S_WRAP, "calc(750px", "calc(min(750px, 100%)", 2)],
    "争锋频道/分配规则": [(S_WRAP, "calc(750px", "calc(min(750px, 100%)", 2)],
    "感谢庆典": [(S_WRAP, "white-space: pre;", "white-space: pre-line;", 5)],
    # 同款红字，视频框修好之后才露出来（复测时找到的）
    "主线“靶向药物”开启纪念限时活动（Part.1）": [(S_WRAP, "white-space: pre;", "white-space: pre-line;", 3)],
    "骑兵与猎人/活动公告": [(S_WRAP, "white-space: pre;", "white-space: pre-line;", 3)],
    "15-19 直至，此刻/CORRUPT.REC": [
        (
            S_WRAP,
            "{{#widget:Torappu|src=map_preview/main_15-17.png|width=600}}",
            "{{#widget:Torappu|src=map_preview/main_15-17.png|width=600|css=max-width:100%;height:auto}}",
            1,
        )
    ],
    # 全角空格对齐的诗，折行处行尾的全角空格伸出行框（只在 Chromium 上）
    "Holy Knight Light": [(S_WRAP, "<poem>", '<poem style="overflow-x:clip">', 1)],
    "愚人节活动": [
        (
            S_WRAP,
            '<div style="display: flex;justify-content: center;align-items: flex-end;">',
            '<div style="display: flex;justify-content: center;align-items: flex-end;flex-wrap:wrap;">',
            1,
        )
    ],
    "落叶逐火": [
        (S_WRAP, "width: 100%; display: inline-block;", "width: 100%; box-sizing: border-box; display: inline-block;", 2)
    ],
    # \left…\right 整组不能断行（349px，比缩进后的栏宽宽）；去掉后 MathJax 能在组内折行
    "部署费用": [
        (
            S_WRAP,
            r"\left\lfloor\min(\text{部署费用（属性）}\times\text{返还倍率},\text{返还上限})\right\rfloor",
            r"\lfloor\min(\text{部署费用（属性）}\times\text{返还倍率},\text{返还上限})\rfloor",
            1,
        )
    ],
}

TPL: dict[str, list[Edit]] = {
    "模板:敌方情报2": [
        (S_TABLE, T_OPEN[0], T_OPEN[1], 1),
        (S_TABLE, "|}{{#widget:style|style=#EnemyCE", f"|}}\n{WRAP_CLOSE}{{{{#widget:style|style=#EnemyCE", 1),
    ],
    "模板:推荐间隔": [(S_TABLE, T_OPEN[0], T_OPEN[1], 1), (S_TABLE, T_CLOSE[0], T_CLOSE[1], 1)],
    "模板:衍生作品信息": [
        (S_TABLE, T_OPEN[0], T_OPEN[1], 1),
        (S_TABLE, "|}[[分类:衍生作品]]</includeonly>", f"|}}\n{WRAP_CLOSE}[[分类:衍生作品]]</includeonly>", 1),
    ],
    "模块:CollectGoalTable": [
        (
            S_TABLE,
            'table.insert(res_table, string.format("\\n{|class=\\"%s\\" ", table_class))',
            'table.insert(res_table, string.format("\\n<div class=\\"ak-table-scroll\\">\\n{|class=\\"%s\\" ", table_class))',
            1,
        ),
        (S_TABLE, 'table.insert(res_table, "|}")', 'table.insert(res_table, "|}\\n</div>")', 1),
    ],
}

SUMMON_CSS = """/* 头像 tabber 的页签：皮肤给页签 flex:none + nowrap，几个页签加起来比正文栏宽，跨 4 列的头像格把整张表撑宽。
 * 手机上页签换行，长页签名在页签里折行。见 prts-skin-migration/migration/mobile-table/README.md 第九步 */
@media (max-width: 639px) {
	body.skin-arknights .prts-summon-avatar .tabber__tabs {
		flex-wrap: wrap;
	}

	body.skin-arknights .prts-summon-avatar .tabber__tab {
		flex-shrink: 1;
		white-space: normal;
	}
}
"""
FURN_CSS = """/* 家具收藏包「收藏包内容」：一行 5 个 50px 家具图标（微件的 <img>，不会缩），加上皮肤单元格的左右内边距比正文栏宽。
 * 手机上收窄左右内边距，图标尺寸不动。见 prts-skin-migration/migration/mobile-table/README.md 第九步 */
@media (max-width: 639px) {
	body.skin-arknights .prts-furniture-pack > tbody > tr > td,
	body.skin-arknights .prts-furniture-pack > tbody > tr > th {
		padding-left: 2px;
		padding-right: 2px;
	}
}
"""
EVENT_CSS = """/* 活动页「关卡信息」表：三列 75px 的 {{关卡报酬}} 图标（道具图标不再缩小之后）加上内边距比正文栏宽。
 * 手机上收窄左右内边距，图标尺寸不动。见 prts-skin-migration/migration/mobile-table/README.md 第九步 */
@media (max-width: 639px) {
	body.skin-arknights .event-stage-table > tbody > tr > td,
	body.skin-arknights .event-stage-table > tbody > tr > th {
		padding-left: 2px;
		padding-right: 2px;
	}
}

"""
OS_MARK = "/* theme-os:begin 自动偏好（跟随系统暗色）。由上方 night 规则机械生成，勿手改 */"
FURN_OLD = '{| class="wikitable mw-collapsible mw-collapsed" style="display:table;text-align:center;width:min(600px, 100%)"'
FURN_NEW = (
    '<templatestyles src="家具收藏包/styles.css" />\n'
    '{| class="wikitable mw-collapsible mw-collapsed prts-furniture-pack" style="display:table;text-align:center;width:min(600px, 100%)"'
)
EVENT_OLD_1 = '{| class="wikitable" style="white-space:normal;display:table;text-align:center;"'
EVENT_OLD_2 = '{| class="wikitable" style="white-space:normal;display:table;"'

TABLES: dict[str, list[Edit]] = {
    "模板:召唤物信息": [
        (
            S_TABBER,
            "{{#if:{{{头像tabber|}}}|{{{头像tabber|}}}|[[文件:头像 召唤物 {{{中文名称|}}}.png|150px]]}}",
            '{{#if:{{{头像tabber|}}}|<templatestyles src="召唤物信息/styles.css" /><div class="prts-summon-avatar">{{{头像tabber|}}}</div>'
            "|[[文件:头像 召唤物 {{{中文名称|}}}.png|150px]]}}",
            1,
        )
    ],
    "模板:活动信息/styles.css": [(S_PAD, OS_MARK, EVENT_CSS + OS_MARK, 1)],
    **{t: [(S_PAD, FURN_OLD, FURN_NEW, 1)] for t in GROUPS["furn"]},
    **{
        t: [(S_PAD, EVENT_OLD_1 if t == "乌萨斯的孩子们" else EVENT_OLD_2,
             (EVENT_OLD_1 if t == "乌萨斯的孩子们" else EVENT_OLD_2).replace('class="wikitable"', 'class="wikitable event-stage-table"'), 1)]
        for t in GROUPS["event"]
    },
}
# 新建的样式页：样式页先于引用它的页面写
NEW_PAGES = {
    "tables": {
        "模板:召唤物信息/styles.css": (SUMMON_CSS, S_TABBER),
        "模板:家具收藏包/styles.css": (FURN_CSS, S_PAD),
    }
}

BILI_OLD = '" style="<!--{$css|regex_replace:"/(script|<script)/":""}-->" >\n</iframe></includeonly>'
_N = '|regex_replace:"/[^0-9.]/":""}-->'
BILI_NEW = (
    f'" style="--prts-bili-ratio:<!--{{$width{_N}/<!--{{$height{_N};--prts-bili-height:<!--{{$height{_N}px;'
    'max-width:100%;<!--{$css|regex_replace:"/(script|<script)/":""}-->" >\n</iframe>'
    # 比例与高度上限走行内变量；height:auto 只在认 aspect-ratio 的浏览器里生效，不认的（iOS 14 及以前）退回原高度，不会被压成 150px
    "<style>@supports (aspect-ratio: 1) { .prts-bili-video { height: auto; max-height: var(--prts-bili-height); "
    "aspect-ratio: var(--prts-bili-ratio); } }</style></includeonly>"
)
MAP_CSS = (ROOT / "build" / "residual" / "map-proto-crisis.css").read_text(encoding="utf-8").rstrip("\n")
ACT38_CSS = (ROOT / "build" / "residual" / "map-proto-act38.css").read_text(encoding="utf-8").rstrip("\n")
WIDGETS: dict[str, list[Edit]] = {
    "微件:BilibiliVideo": [
        (S_BILI, "<includeonly><iframe src=", '<includeonly><iframe class="prts-bili-video" src=', 1),
        (S_BILI, BILI_OLD, BILI_NEW, 1),
    ],
    "微件:Crisis v2 season 1 1 css": [(S_MAP, "</style>", f"\n{MAP_CSS}\n</style>", 1)],
    "微件:Act38 map css": [(S_MAP, "</style>", f"\n{ACT38_CSS}\n</style>", 1)],
}

EDIT_GROUPS = {"misc": MISC, "tpl": TPL, "tables": TABLES, "widgets": WIDGETS}
# 改模板 / 样式页后要清的嵌入页（按模板取 embeddedin）；改微件后要清的页面（微件不登记链接，另列）
PURGE_EMBEDDED = {
    "tpl": ["模板:敌方情报2", "模板:推荐间隔", "模板:衍生作品信息", "模块:CollectGoalTable"],
    "tables": ["模板:召唤物信息", "模板:活动信息/styles.css"],
    "widgets": ["模板:活动信息/info", "模板:微博", "模板:Bili"],
}
PURGE_EXTRA = {"misc": ["游戏数据基础"], "widgets": GROUPS["map"]}  # 部署费用由 游戏数据基础 嵌入


def rewrite(title: str, content: str, edits: list[Edit]) -> tuple[str, list[str]]:
    applied: list[str] = []
    for summary, old, new, count in edits:
        if callable(old):
            content2, n = old(content)
            if n == 0:
                continue  # 已改过
        else:
            if new is not None and new in content and old not in content.replace(new, ""):
                continue  # 已改过
            n = content.count(old)
            content2 = content.replace(old, new or "")
        if n != count:
            raise SystemExit(f"{title}：应命中 {count} 次，实际 {n} 次（{str(old)[:50]}），人工看一下")
        content = content2
        if summary not in applied:
            applied.append(summary)
    return content, applied


def show_diff(title: str, old: str, new: str) -> None:
    diff = difflib.unified_diff(old.split("\n"), new.split("\n"), f"{title} (old)", f"{title} (new)", lineterm="", n=0)
    print("\n".join(line[:200] for line in diff))


async def run_group(wiki: Wiki, group: str, *, dry_run: bool) -> list[str]:
    wrote: list[str] = []
    for title, (text, summary) in NEW_PAGES.get(group, {}).items():
        page = await wiki.read(title)
        if not page.missing and page.content.strip() == text.strip():
            print(f"  = {title}: 已是目标状态，跳过")
            continue
        show_diff(title, "" if page.missing else page.content, text)
        if dry_run:
            print(f"  [dry-run] {title}（{'新建' if page.missing else f'r{page.revid}'}）")
            continue
        await wiki.edit(title, text, summary + README, baserevid=None if page.missing else page.revid, nocreate=not page.missing)
        print(f"  ✔ {title} 已写入")
        wrote.append(title)
    for title, edits in EDIT_GROUPS[group].items():
        page = await wiki.read(title)
        if page.missing:
            raise SystemExit(f"{title} 不存在")
        content, applied = rewrite(title, page.content, edits)
        if not applied:
            print(f"  = {title}: 已是目标状态，跳过")
            continue
        show_diff(title, page.content, content)
        if dry_run:
            print(f"  [dry-run] {title}（r{page.revid}）")
            continue
        try:
            await wiki.edit(title, content, "".join(applied) + README, baserevid=page.revid, nocreate=True)
        except Exception as e:  # 大页面保存可能超时但服务器已存上，重跑会显示「已是目标状态」
            print(f"  ! {title}: {type(e).__name__} {e}")
            continue
        print(f"  ✔ {title} 已写入（原 rev {page.revid}）")
        wrote.append(title)
    return wrote


async def purge_group(wiki: Wiki, group: str, wrote: list[str]) -> None:
    titles: list[str] = list(wrote) + PURGE_EXTRA.get(group, [])
    for tpl in PURGE_EMBEDDED.get(group, []):
        titles += [ref.title async for ref in wiki.iter_embeddedin(tpl)]
    if group == "widgets":
        titles += [t.replace("_", " ") for ns, t in json.loads(Path("/tmp/bili-db.json").read_text()) if ns == 0]
    titles = list(dict.fromkeys(titles))
    n = 0
    for i in range(0, len(titles), 20):
        n += await wiki.purge(titles[i : i + 20], forcelinkupdate=False)
    print(f"  ✔ 已清 {n} / {len(titles)} 页的解析缓存")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True, choices=list(EDIT_GROUPS))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("-c", "--config", type=Path)
    ns = ap.parse_args()
    cfg = load_config(ns.config)
    print(f"目标站点：{cfg.api_url} · 组 {ns.group}")
    async with Wiki(cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run) as wiki:
        await wiki.login(*get_settings().require_credentials())
        wrote = await run_group(wiki, ns.group, dry_run=ns.dry_run)
        if not ns.dry_run:
            await purge_group(wiki, ns.group, wrote)


if __name__ == "__main__":
    asyncio.run(main())
