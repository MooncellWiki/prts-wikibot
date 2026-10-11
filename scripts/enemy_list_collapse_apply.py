"""模板:登场敌人 在 Arknights 以外的皮肤上点不开：
把 微件:AkComponents（migration/paradox/）和 模板:登场敌人（migration/enemy-list-collapse/）写回线上。

模板 10-09 起改成设计系统的可折叠面板（.ak-panel--collapsible is-collapsed），开合脚本只在
Arknights 皮肤的 skins.arknights.scripts 里；其他皮肤上页面里的 Cbox2 经 微件:AkComponents
加载了组件样式（收起时 .ak-panel__body 藏起来），却没有人接点击，面板一直收着。
微件在其他皮肤上补同一条点击开合；模板根节点标 ak-host、写一次 {{#widget:AkComponents}}，
页面上没有 Cbox2 时也能拿到组件样式和这条脚本。

整页覆盖（源文件是唯一来源）。先写微件再写模板，模板刷新嵌入页时微件已就位。
每页只在还是盘点时那一版（PAGES 里的修订号）时才改，别人动过就停下来人工看。
见 migration/enemy-list-collapse/README.md。

    uv run python scripts/enemy_list_collapse_apply.py --dry-run   # 只打印 diff
    uv run python scripts/enemy_list_collapse_apply.py             # 线上落地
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

MIGRATION = Path(__file__).resolve().parents[1] / "migration"
DOC = "prts-skin-migration/migration/enemy-list-collapse/README.md"
# (标题, 源文件, 盘点时的线上版本, 编辑摘要)
PAGES = [
    (
        "微件:AkComponents",
        MIGRATION / "paradox" / "微件_AkComponents.wiki",
        432681,
        "其他皮肤上补可折叠面板（.ak-panel--collapsible）的点击开合，"
        "同 Arknights 皮肤 interactive.js 的那一条——"
        "样式由本微件加载、开合脚本却只在 Arknights 皮肤里，面板一直收着点不开。"
        f"见 {DOC}",
    ),
    (
        "模板:登场敌人",
        MIGRATION / "enemy-list-collapse" / "模板_登场敌人.wiki",
        440740,
        "修复 Arknights 以外的皮肤上「作战环境&敌人一览表」点不开："
        "根节点加 ak-host、写一次 {{#widget:AkComponents}}，"
        "其他皮肤上由微件加载组件样式并接管面板开合；版面与参数不变。"
        f"见 {DOC}",
    ),
]
# 写完后清解析缓存、方便马上复测的页面（其余嵌入页由模板改动自动排的 htmlCacheUpdate 刷新）
SAMPLES = [
    "模板:登场敌人",
    "喧闹法则",
    "火蓝之心",
    "生于黑夜",
]


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "-c", "--config", type=Path, help="换配置文件，如 config.sandbox.toml"
    )
    ap.add_argument(
        "--any-base",
        action="store_true",
        help="不核对底稿版本（沙箱的修订号和线上对不上）",
    )
    ns = ap.parse_args()

    cfg = load_config(ns.config)
    print(f"目标站点：{cfg.api_url}")
    async with Wiki(
        cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run
    ) as wiki:
        await wiki.login(*get_settings().require_credentials())
        todo = []
        for title, src, base, summary in PAGES:
            page = await wiki.read(title)
            if page.missing:
                raise SystemExit(f"{title} 不存在")
            new = src.read_text(encoding="utf-8").rstrip("\n")
            if page.content == new:
                print(f"  = {title}: 已是目标内容，跳过")
                continue
            if page.revid != base and not ns.any_base:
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
