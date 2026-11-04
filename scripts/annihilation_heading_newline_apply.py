"""剿灭关卡页 `{{剿灭作战进度奖励}}` 后面的标题没被解析，正文里直接露出 `==注释与链接==`。

2026-06-22 FireflySentinel 的「抽出剿灭作战进度奖励表模板」把各页的 `==作战进度奖励==` 到表格结尾 `|}`
换成了 `{{剿灭作战进度奖励|100=…|400=…}}`（标题和表格挪进了模板），替换时把 `|}` 后面的换行一起吃掉了，
页面上成了 `}}==注释与链接==`。标题不在行首就不算标题，剿灭页底部的「注释与链接」变成了一行普通文字。

2026-11-04 线上 embeddedin 36 页，35 页中招：33 页粘的是 `==注释与链接==`，
`哥伦比亚 “离心率”实验室` 粘的是 `==环境调控装置==`，`维多利亚 燃烧街区` 粘的是 `==地图装置==`；
`米诺斯 灰石剧场` 当时就是好的。逐页对过那次编辑的 diff，除了这个换行没有吃掉别的内容。

只改一处：调用的闭合 `}}` 后面同一行紧跟 `==…==` 标题时，补回那个换行（原来就是一个换行，不加空行）。
模板本身不动——在模板末尾垫换行会给本来就好的页面多出一个空行。

幂等：`}}` 后面已经换行的页面跳过。

    uv run python scripts/annihilation_heading_newline_apply.py --dry-run               # 只打印 diff
    uv run python scripts/annihilation_heading_newline_apply.py -c config.sandbox.toml  # 沙箱演练
    uv run python scripts/annihilation_heading_newline_apply.py                         # 线上落地
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config
from wikibot.wiki import Wiki

SCRIPT = "prts-skin-migration/scripts/annihilation_heading_newline_apply.py"
SUMMARY = (
    "补回 2026-06-22「抽出剿灭作战进度奖励表模板」时吃掉的换行，"
    "{{剿灭作战进度奖励}} 后面的标题重新按标题解析。见 " + SCRIPT
)

TEMPLATE = "模板:剿灭作战进度奖励"
CALL = re.compile(r"\{\{\s*(?:(?:模板|Template|template):\s*)?剿灭作战进度奖励\s*[|}]")
# 紧跟在 }} 后面、占满本行剩下部分的 ==标题==
GLUED_HEADING = re.compile(r"(={2,6})[^=\n]+\1[ \t]*(?=\n|$)")


def _call_end(text: str, start: int) -> int:
    """从 `{{` 起配对大括号，返回调用闭合 `}}` 之后的位置。配不上返回 -1。"""
    depth, i = 0, start
    while i < len(text):
        if text.startswith("{{", i):
            depth += 1
            i += 2
        elif text.startswith("}}", i):
            depth -= 1
            i += 2
            if depth == 0:
                return i
        else:
            i += 1
    return -1


def rewrite(text: str) -> str:
    out, pos = [], 0
    for m in CALL.finditer(text):
        if m.start() < pos:  # 嵌在上一个调用的参数里，不会出现，出现了也不碰
            continue
        end = _call_end(text, m.start())
        if end < 0:
            raise ValueError(
                f"{{{{剿灭作战进度奖励}}}} 的大括号配不上（偏移 {m.start()}）"
            )
        out.append(text[pos:end])
        if GLUED_HEADING.match(text, end):
            out.append("\n")
        pos = end
    out.append(text[pos:])
    return "".join(out)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "-c", "--config", type=Path, help="换配置文件，如 config.sandbox.toml"
    )
    ns = ap.parse_args()

    cfg = load_config(ns.config)
    print(f"目标站点：{cfg.api_url}")
    async with Wiki(
        cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run
    ) as wiki:
        await wiki.login(*get_settings().require_credentials())
        titles = [
            ref.title async for ref in wiki.iter_embeddedin(TEMPLATE) if ref.ns == 0
        ]
        print(f"{TEMPLATE} 被 {len(titles)} 个条目嵌入")
        changed = 0
        for title in sorted(titles):
            page = await wiki.read(title)
            if page.missing:
                print(f"  = {title}: 不存在，跳过")
                continue
            new = rewrite(page.content)
            if new == page.content:
                print(f"  = {title}: 标题已在行首，跳过")
                continue
            diff = difflib.unified_diff(
                page.content.split("\n"),
                new.split("\n"),
                f"{title} (old)",
                f"{title} (new)",
                lineterm="",
                n=0,
            )
            print("\n".join(diff))
            changed += 1
            if ns.dry_run:
                print(f"  [dry-run] {title}（r{page.revid}）")
                continue
            await wiki.edit(
                title, new, SUMMARY, baserevid=page.revid, minor=True, nocreate=True
            )
            print(f"  ✔ {title} 已写入")
        print(f"\n共 {changed} 页{'待改' if ns.dry_run else '已改'}")


if __name__ == "__main__":
    asyncio.run(main())
