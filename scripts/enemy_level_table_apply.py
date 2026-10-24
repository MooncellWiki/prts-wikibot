"""敌人页每级数据（模板:敌人信息/levelcontent）在 Arknights 以外的皮肤上照旧显示原来的表格。

10-07 / 10-12 Enko 把 levelcontent 从 wikitable 改成设计系统的卡片（ak-card / ak-attrs / ak-tag），
{{#widget:AkComponents}} 在其他皮肤上也加载组件样式，于是旧 Vector / Vector 2022 / Minerva 也成了卡片；
表格用的样式（暗色、评级字母位置、目标价值底色、窄屏表头）同时从 levelcontent/styles.css 和
微件:EnemyDataController 里删掉了。

解析缓存不分皮肤，所以两版都输出：卡片照旧（只加 .prts-enemy-level-card），后面接原来的表格
（.prts-enemy-level-table，读卡片已定义的变量，不再 #ask / #subobject），styles.css 按 body 上的皮肤类藏掉一版，
并找回表格的样式（限在 .prts-enemy-level-table 里）。

整页覆盖（源文件 migration/enemy-level-table/ 是唯一来源）。每页只在还是盘点时那一版（PAGES 里的修订号）时才改，
别人动过就停下来人工看——站内编辑在改卡片，要把他们的改动合进源文件再跑。先写样式页再写模板：
模板先上的话，样式到位前 Arknights 皮肤下会两版一起露出来。见 migration/enemy-level-table/README.md。

    uv run python scripts/enemy_level_table_apply.py -c config.sandbox.toml --sync-live --sync-only   # 沙箱：只同步，量改前
    uv run python scripts/enemy_level_table_apply.py -c config.sandbox.toml --sync-live   # 沙箱演练
    uv run python scripts/enemy_level_table_apply.py --dry-run                            # 只打印 diff
    uv run python scripts/enemy_level_table_apply.py                                      # 线上落地
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config
from wikibot.wiki import Wiki

LIVE_API = "https://prts.wiki/api.php"
SRC = Path(__file__).resolve().parents[1] / "migration" / "enemy-level-table"
DOC = "prts-skin-migration/migration/enemy-level-table/README.md"
# (标题, 源文件, 盘点时的线上版本, 编辑摘要)。样式页在前
PAGES = [
    (
        "模板:敌人信息/levelcontent/styles.css",
        SRC / "模板_敌人信息_levelcontent_styles.css",
        441031,
        "按皮肤二选一：Arknights 皮肤看卡片，其他皮肤（旧 Vector / Vector 2022 / Minerva）看原来的表格；"
        "找回表格的样式（暗色、评级字母、目标价值底色、窄屏表头），限在 .prts-enemy-level-table 里；"
        f"卡片暗色补自动偏好（os）分支。见 {DOC}",
    ),
    (
        "模板:敌人信息/levelcontent",
        SRC / "模板_敌人信息_levelcontent.wiki",
        441162,
        "卡片后面接回原来的表格（文案同卡片，技能 / 天赋的说明点问号开对话框），"
        "由 styles.css 按皮肤二选一：Arknights 以外的皮肤照旧看表格。卡片只加了 .prts-enemy-level-card。"
        f"见 {DOC}",
    ),
]
# 沙箱演练前要同步成线上正文的页：两个目标（盘点时那一版）、它们依赖的模板 / 微件、抽样页
SYNC = [
    "模板:敌人信息/common2",
    "模板:敌人信息/common2/styles.css",
    "微件:EnemyDataController",
    "微件:AkComponents",
    "模板:Popup",
]
# 写完后清解析缓存、方便马上复测的页面（其余嵌入页靠模板改动触发的 htmlCacheUpdate）
SAMPLES = [
    "源石虫",
    "蔓德拉",
    "杜卡雷，“君主之红”",
    "圣徒瓦列里奥",
    "阵地击球手",
]


async def sync_live(wiki: Wiki, cfg, dry_run: bool) -> None:
    """沙箱库比线上旧：目标页写成盘点时的线上版本，依赖页与抽样页写成线上当前正文。"""
    async with Wiki(LIVE_API, cfg.user_agent, cfg.client, dry_run=True) as live:
        wanted: list[tuple[str, str, int]] = []
        for title, _, base, _ in PAGES:
            data = await live.get(
                action="query",
                prop="revisions",
                revids=str(base),
                rvprop="content",
                rvslots="main",
                formatversion="2",
            )
            content = data["query"]["pages"][0]["revisions"][0]["slots"]["main"][
                "content"
            ]
            wanted.append((title, content, base))
        for title in [*SYNC, *SAMPLES]:
            src = await live.read(title)
            if src.missing:
                raise SystemExit(f"线上没有 {title}")
            wanted.append((title, src.content, src.revid))
        for title, content, revid in wanted:
            dst = await wiki.read(title)
            if not dst.missing and dst.content == content:
                print(f"  = {title}: 已与线上 r{revid} 一致")
                continue
            if dry_run:
                print(f"  [dry-run] {title}: 同步成线上 r{revid}")
                continue
            await wiki.edit(
                title,
                content,
                f"同步线上 r{revid}（沙箱演练用）",
                baserevid=None if dst.missing else dst.revid,
                nocreate=False,
            )
            print(f"  ✔ {title}: 同步成线上 r{revid}")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "-c", "--config", type=Path, help="换配置文件，如 config.sandbox.toml"
    )
    ap.add_argument(
        "--sync-live",
        action="store_true",
        help="沙箱：先把目标页、依赖页、抽样页同步成线上正文（隐含 --any-base）",
    )
    ap.add_argument(
        "--sync-only",
        action="store_true",
        help="配合 --sync-live：只同步、不写目标页（量「改前」用）",
    )
    ap.add_argument(
        "--any-base",
        action="store_true",
        help="不核对底稿版本（沙箱的修订号和线上对不上）",
    )
    ns = ap.parse_args()

    cfg = load_config(ns.config)
    print(f"目标站点：{cfg.api_url}")
    if ns.sync_live and cfg.api_url == LIVE_API:
        raise SystemExit("--sync-live 只用于沙箱：目标站点已经是线上")
    async with Wiki(
        cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run
    ) as wiki:
        await wiki.login(*get_settings().require_credentials())
        if ns.sync_live:
            await sync_live(wiki, cfg, ns.dry_run)
            if ns.sync_only:
                return
        todo = []
        for title, src, base, summary in PAGES:
            page = await wiki.read(title)
            if page.missing:
                raise SystemExit(f"{title} 不存在")
            new = src.read_text(encoding="utf-8").rstrip("\n")
            if page.content == new:
                print(f"  = {title}: 已是目标内容，跳过")
                continue
            if page.revid != base and not (ns.any_base or ns.sync_live):
                raise SystemExit(
                    f"{title} 现在是 r{page.revid}，不是盘点时的 r{base}，人工看一下"
                )
            todo.append((page, new, summary))
        for page, new, summary in todo:
            title = page.title
            diff = difflib.unified_diff(
                page.content.split("\n"),
                new.split("\n"),
                f"{title} (old)",
                f"{title} (new)",
                lineterm="",
                n=2,
            )
            print("\n".join(diff))
            if ns.dry_run:
                print(f"  [dry-run] {title}（r{page.revid}）")
                continue
            await wiki.edit(title, new, summary, baserevid=page.revid, nocreate=True)
            print(f"  ✔ {title} 已写入（原 r{page.revid}）")
        if todo and not ns.dry_run:
            purged = await wiki.purge(SAMPLES, forcelinkupdate=False)
            print(f"  ✔ 已清 {purged} / {len(SAMPLES)} 个抽样页的解析缓存")


if __name__ == "__main__":
    asyncio.run(main())
