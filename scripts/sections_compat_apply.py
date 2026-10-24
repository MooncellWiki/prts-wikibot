"""皮肤的章节折叠（sections.js）上线前，先把会被它弄坏的 wiki 侧写法改好：
把 微件:ListOrderToggle（migration/sections-compat/）写回线上。

sections.js 把 .mw-parser-output 顶层每个 h2 之后的内容包进紧跟着的 section.ak-section（任何宽度都包，
桌面只是不出开关）。ListOrderToggle 的 section 模式从排序锚点往前找同级的 h2，包节以后 h2 在
section 外面、找不到，按钮点了没反应（个人头像一览 的「特殊获取」「活动头像」两处）。新写法两种
结构都认，现网皮肤还没包节时照旧可用；顺带让重排插回标记当前所在的父节点，先点、后包节也不会出错。

整页覆盖（源文件是唯一来源）。只在还是盘点时那一版（PAGES 里的修订号）时才改，别人动过就停下来人工看。
见 migration/sections-compat/README.md。

    uv run python scripts/sections_compat_apply.py --dry-run   # 只打印 diff
    uv run python scripts/sections_compat_apply.py             # 线上落地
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
DOC = "prts-skin-migration/migration/sections-compat/README.md"
# (标题, 源文件, 盘点时的线上版本, 编辑摘要)
PAGES = [
    (
        "微件:ListOrderToggle",
        MIGRATION / "sections-compat" / "微件_ListOrderToggle.wiki",
        429555,
        "section 模式兼容 Arknights 皮肤的章节折叠：h2 之后的内容被包进 section.ak-section 时，"
        "本节的条目就是它的直接子元素（原先往前找同级 h2，包节后找不到、点了没反应）；"
        f"没包节时照旧。见 {DOC}",
    ),
]
# 微件不进 templatelinks，改了不会自动刷新嵌入页：用到它的页面逐个清解析缓存
SAMPLES = [
    "个人头像一览",
    "首页场景一览",
    "个人名片一览",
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
            print(f"  ✔ 已清 {purged} / {len(SAMPLES)} 个嵌入页的解析缓存")


if __name__ == "__main__":
    asyncio.run(main())
