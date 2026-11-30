"""微件:EventTimeline（活动时间轴横幅）去掉 jQuery，改成纯 JS，并修掉同一微件里另外两处隐患。

起因：11-08 手机版（Minerva）「沉沦者的黑流树海」页面上，横幅的 JS 源码当正文露了出来。
MobileFrontend 用 libxml 重新解析页面，脚本里 `$('<div …></div>')` 的 `</div>` 对上了外层打开的
div.mw-parser-output，libxml 就在那里把 <script> 连同外层元素一起关掉，后半段 JS 变成正文。
Enko 07:15 已把 `></div>` 改成 ` />` 止血；这里按要求整体去掉 jQuery：

- DOM 一律 createElement 建，脚本里没有「</ + 字母」；DOMContentLoaded 初始化，不再走 RLQ / jQuery。
- tippy6 先判断存在再用（原先没有它会在布局前抛错，整条横幅空白）；只给本横幅的时点挂提示（原先是全页 .eb-node）。
- 客制化 <style> 每个横幅一份（id 带容器 id），同页多个横幅不互相覆盖。
- ResizeObserver 盯时间轴宽度：横幅在 模板:限时显示duo 的隐藏 span 里，初始化时可能量到 0。

第二版（r448705 之后）：<style> 的去重从 Smarty 全局变量换成 data-mw-deduplicate，交给核心的 DeduplicateStyles
（每次输出页面时同一页只留第一份）。Smarty 的 scope="global" 是进程级静态变量，一次请求解析多个页面
（如 API purge 带 forcelinkupdate）时第一个之后的页面整段样式缺失。嵌入页仍逐个清、不带 forcelinkupdate：
同页别的微件（AkComponents 等）还在用 Smarty 计数。

整页覆盖（源文件是唯一来源）。只在线上还是盘点时那一版（PAGES 里的修订号）时才改，别人动过就停下来人工看。
微件不进 templatelinks，改完要清嵌入页的解析缓存：这里逐个清 模板:活动时间轴 的嵌入页。
见 migration/event-timeline/README.md。

    uv run python scripts/event_timeline_apply.py --dry-run   # 只打印 diff
    uv run python scripts/event_timeline_apply.py             # 线上落地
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
DOC = "prts-skin-migration/migration/event-timeline/README.md"
# (标题, 源文件, 盘点时的线上版本, 编辑摘要)。第一版 r448695 → r448705（去 jQuery），第二版 r448705 → 去重换 data-mw-deduplicate
PAGES = [
    (
        "微件:EventTimeline",
        MIGRATION / "event-timeline" / "微件_EventTimeline.wiki",
        448705,
        "样式去重从 Smarty 全局计数换成 data-mw-deduplicate（核心 DeduplicateStyles，同一页只留第一份）："
        "Smarty 的 scope=global 是进程级静态变量，一次请求解析多个页面时第一页以后都缺样式。CSS 与脚本不变。"
        f"见 {DOC}",
    ),
]
# 模板:活动时间轴 的嵌入页。逐个清（forcelinkupdate=False，只作废缓存，访问时各自单独解析）。
SAMPLES = [
    "集成战略",
    "沉沦者的黑流树海",
    "危机合约",
    "PRTS:练习条目",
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
            purged = 0
            for sample in SAMPLES:
                purged += await wiki.purge([sample], forcelinkupdate=False)
            print(f"  ✔ 已清 {purged} / {len(SAMPLES)} 个嵌入页的解析缓存")


if __name__ == "__main__":
    asyncio.run(main())
