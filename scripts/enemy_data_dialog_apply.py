"""敌人页的「关于技能 / 天赋」与属性评级弹窗在 Arknights 以外的皮肤上点不开：
把 微件:AkComponents（migration/paradox/）和 微件:EnemyDataController（migration/enemy-data-dialog/）写回线上。

10-12 起 微件:EnemyDataController 用 jQuery 建三个 <dialog class="ak-dialog ak-host">，靠 data-dialog-open /
data-dialog-close / .ak-tabs[data-tabs] 开合、切页签。这几条点击代理只在 Arknights 皮肤的 skins.arknights.scripts 里，
微件:AkComponents 在其他皮肤上只加载了样式、补了可折叠面板一条，默认皮肤（旧 Vector）上点了没反应。
微件补上页签与对话框的代理，打开时给样式加载完以后才建的 .ak-host 对话框补 ak-scope；
EnemyDataController 的三个标题 <h2> 原先与对话框同 id，改成 <id>-title 并作对话框的 aria-labelledby。

整页覆盖（源文件是唯一来源）。每页只在还是盘点时那一版（PAGES 里的修订号）时才改，别人动过就停下来人工看。
微件不进 templatelinks，改完不会自动刷新嵌入页：这里只清抽样页，其余跑
`uv run python scripts/purge_embeddedin.py 模板:敌人信息/common2`。
见 migration/enemy-data-dialog/README.md。

    uv run python scripts/enemy_data_dialog_apply.py --dry-run   # 只打印 diff
    uv run python scripts/enemy_data_dialog_apply.py             # 线上落地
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
DOC = "prts-skin-migration/migration/enemy-data-dialog/README.md"
# (标题, 源文件, 盘点时的线上版本, 编辑摘要)
PAGES = [
    (
        "微件:AkComponents",
        MIGRATION / "paradox" / "微件_AkComponents.wiki",
        440779,
        "其他皮肤上补页签（.ak-tabs[data-tabs]）与对话框（data-dialog-open / data-dialog-close）的点击代理，"
        "同 Arknights 皮肤 interactive.js 的那几条；样式加载完以后才建的 .ak-host 对话框打开时补 ak-scope。"
        "敌人页的技能 / 天赋 / 评级弹窗在旧 Vector 上点了没反应。"
        f"见 {DOC}",
    ),
    (
        "微件:EnemyDataController",
        MIGRATION / "enemy-data-dialog" / "微件_EnemyDataController.wiki",
        441024,
        "三个对话框标题 <h2> 原先与对话框同 id，改成 <id>-title 并作对话框的 aria-labelledby；其余不变。"
        f"见 {DOC}",
    ),
]
# 写完后清解析缓存、方便马上复测的页面（其余嵌入页用 purge_embeddedin.py 清）
SAMPLES = [
    "圣徒瓦列里奥",
    "源石虫",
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
