"""微件:需要我帮你PRTS么 去掉 jQuery，修好整页点不动的问题。

原脚本整段放在 `RLQ.push(function () { … $(document).ready(…) })` 里。RLQ 的函数形式在 mw 就绪时就跑，
那时 jQuery 多半还没加载，每次都报 `$ is not defined`：「搜索」生成不了地址，打开分享地址也不演示。
改成纯 JS、DOMContentLoaded 挂交互；只有加载 OOUI 样式那一句留在 RLQ。HTML 与 <style> 逐字不变。

顺带：
- 「复制」按钮原先靠 data-clipboard-target 等全站 ClipboardJS，现在没人接（copyUrl 小工具只绑 .copyUrl），
  改用 navigator.clipboard，退回 execCommand。
- 箭头位置按它实际的定位参照系算（原先按 #mw-content-text 偏移再减 23px、手机上取 0 的经验值）。
- 分享地址从第一个 & 起丢掉（原先只认 &tdsourcetag）；剩下的带 = 就不演示，
  免得 ?useformat=mobile 之类被当成问题。
- 最后一句「这对你而言就是这么困难么？」用 createElement 建，脚本里不再有 </strong>。
- 跳转搜索用 wgScript，不写死 https://prts.wiki。

见 migration/need-prts/README.md。

    uv run python scripts/need_prts_apply.py --dry-run   # 只打印 diff
    uv run python scripts/need_prts_apply.py             # 线上落地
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
DOC = "prts-skin-migration/migration/need-prts/README.md"
# (标题, 源文件, 盘点时的线上版本, 编辑摘要)
PAGES = [
    (
        "微件:需要我帮你PRTS么",
        MIGRATION / "need-prts" / "微件_需要我帮你PRTS么.wiki",
        191521,
        "去掉 jQuery 改纯 JS：原脚本在 RLQ 函数里用 $，那时 jQuery 还没加载，每次报 $ is not defined，"
        "整页点不动、分享地址也不演示。顺带修好「复制」按钮，箭头按实际定位算，"
        "地址里的 &… 后缀与 ?useformat= 之类不再当成问题。HTML 与样式不变。"
        f"见 {DOC}",
    ),
]
SAMPLES = ["需要我帮你PRTS么"]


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
            print(f"  ✔ 已清 {purged} / {len(SAMPLES)} 个页面的解析缓存")


if __name__ == "__main__":
    asyncio.run(main())
