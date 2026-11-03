"""泰拉人名录立绘新版的站内演练：不碰 `模板:角色考据` 和 泰拉大典:角色/其他，只写机器人自己的用户页和 /dev 微件。

1. `Widget:NpcPortrait/dev`：prts-widgets 的标准调试页（从本地 Vite 加载入口，`pnpm dev` 后带 `?vitePort=` 打开）。
2. `用户:<机器人>/角色考据`：新版 `模板:角色考据`，只是把 `{{#widget:NpcPortrait}}` 换成 `/dev`。
3. `用户:<机器人>/泰拉人名录立绘测试`：从现网页面挑几类典型条目，改用上面的沙箱模板。
4. 整页（516 个条目）换成沙箱模板后 `action=parse` 一次，只读，量解析时间、数占位。

    uv run python scripts/npc_portrait_sandbox_apply.py --dry-run
    uv run python scripts/npc_portrait_sandbox_apply.py
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config  # noqa: E402
from wikibot.wiki import Wiki  # noqa: E402

DIR = Path(__file__).resolve().parents[1] / "migration" / "npc-portrait"
PAGE = "泰拉大典:角色/其他"
DEV_WIDGET = "Widget:NpcPortrait/dev"
SUMMARY = "泰拉人名录立绘新版演练（prts-skin-migration/migration/npc-portrait）"

# 覆盖几类情况：手写 wiki 文件、多张全身图、多表情组、表情名带尾点、按文件名排除、键名有大写、# 号文件名、无立绘
SAMPLES = [
    "博士", "可露希尔", "梵里妮", "惟任刑警", "坎诺特", "腐败骑士", "凋零骑士",
    "Aya", "说书人", "甘比诺", "黎",
]


def entry_block(text: str, name: str) -> str:
    """`=== 名字 ===`（艺人一节是四级标题）起到下一个标题前的整段。"""
    m = re.search(rf"^(={{3,4}}) {re.escape(name)} \1\n.*?(?=^=|\Z)", text, re.S | re.M)
    if not m:
        raise SystemExit(f"{PAGE} 里找不到条目 {name}")
    return m.group(0)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ns = ap.parse_args()

    cfg = load_config(None)
    async with Wiki(cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run) as wiki:
        user = await wiki.login(*get_settings().require_credentials())
        user = user.split("@")[0]
        sandbox_template = f"用户:{user}/角色考据"
        test_page = f"用户:{user}/泰拉人名录立绘测试"

        template = (DIR / "模板_角色考据.wiki").read_text()
        assert template.count("{{#widget:NpcPortrait}}") == 1
        sandbox = template.replace("{{#widget:NpcPortrait}}", "{{#widget:NpcPortrait/dev}}")
        dev_widget = (DIR / "微件_NpcPortrait_dev.wiki").read_text()

        page = await wiki.read(PAGE)
        call = re.compile(r"\{\{角色考据\|")
        swap = f"{{{{{sandbox_template}|"
        blocks = []
        for name in SAMPLES:
            block = call.sub(swap, entry_block(page.content, name))
            if name == "博士":
                # 新参数：不是解包资源的图手写文件名
                block = block.replace("|姓名=博士\n", "|姓名=博士\n|文件=Npc doctor.png\n", 1)
            blocks.append(block)
        test = (
            f"本页用 [[{sandbox_template}]] 演练泰拉人名录立绘新版，条目取自 [[{PAGE}]]（rev {page.revid}）。"
            "本地 <code>pnpm dev</code> 后打开 <code>?vitePort=8080</code>。\n\n" + "\n".join(blocks)
        )

        for title, text in [(DEV_WIDGET, dev_widget), (sandbox_template, sandbox), (test_page, test)]:
            current = await wiki.read(title)
            if not current.missing and current.content.strip() == text.strip():
                print(f"  = {title}: 已是目标状态")
                continue
            print(f"  {'+' if current.missing else '~'} {title}（{len(text)} 字节）")
            if not ns.dry_run:
                await wiki.edit(title, text, SUMMARY, baserevid=current.revid or None, nocreate=False)

        if ns.dry_run:
            return
        # 整页换成沙箱模板解析一次（只读）
        full = call.sub(swap, page.content)
        t0 = time.time()
        data = await wiki.post(
            action="parse", title=PAGE, text=full, contentmodel="wikitext", prop="text|limitreportdata"
        )
        report = {x["name"]: x for x in data["parse"]["limitreportdata"]}
        html = data["parse"]["text"]
        print(
            f"  整页（rev {page.revid}）用新模板解析：往返 {time.time() - t0:.2f} s，"
            f"walltime {report['limitreport-walltime']['0']} s，cputime {report['limitreport-cputime']['0']} s"
        )
        print(
            f"  占位 {html.count('class=\"npc-portrait\"')} 个，暂无立绘 {html.count('该角色暂无剧情立绘')} 个，"
            f"<img> {html.count('<img')} 个，微件加载片段 {html.count('data-prts-vite')} 处，"
            f"HTML {len(html.encode()) / 1024 / 1024:.2f} MB"
        )


if __name__ == "__main__":
    asyncio.run(main())
