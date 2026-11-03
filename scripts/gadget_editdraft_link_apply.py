"""小工具「编辑草稿本地保存工具2.0」（EditDraft）的说明链接改到萌娘百科的新页面。

MediaWiki:Gadget-EditDraft 里的说明链接指向 萌娘百科:编辑草稿本地保存工具。萌娘百科在
2020-04-18 把它移到了 Help:编辑草稿本地保存工具，2020-07-02 又批量删除了留下的重定向，
所以参数设置里点进去是「此页面不存在」。这里只换链接目标，链接文字和其余说明不动；
URL 照原文写成百分号编码。

幂等：已是目标状态就跳过。

    uv run python scripts/gadget_editdraft_link_apply.py --dry-run               # 只打印 diff
    uv run python scripts/gadget_editdraft_link_apply.py -c config.sandbox.toml  # 沙箱演练
    uv run python scripts/gadget_editdraft_link_apply.py                         # 线上落地
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config
from wikibot.wiki import Wiki

SCRIPT = "prts-skin-migration/scripts/gadget_editdraft_link_apply.py"
SUMMARY = (
    "EditDraft 说明链接改到萌娘百科新页面 Help:编辑草稿本地保存工具"
    "（原 萌娘百科:编辑草稿本地保存工具 已移动，重定向已删）。见 " + SCRIPT
)

TITLE = "MediaWiki:Gadget-EditDraft"
OLD = "https://zh.moegirl.org.cn/" + quote("萌娘百科:编辑草稿本地保存工具", safe=":")
NEW = "https://zh.moegirl.org.cn/" + quote("Help:编辑草稿本地保存工具", safe=":")


def rewrite(text: str) -> str:
    if NEW in text:
        return text
    n = text.count(OLD)
    if n != 1:
        raise SystemExit(f"{TITLE}: 期望出现 1 次，实际 {n} 次：{OLD}")
    return text.replace(OLD, NEW)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("-c", "--config", type=Path, help="换配置文件，如 config.sandbox.toml")
    ns = ap.parse_args()

    cfg = load_config(ns.config)
    print(f"目标站点：{cfg.api_url}")
    async with Wiki(cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run) as wiki:
        await wiki.login(*get_settings().require_credentials())
        page = await wiki.read(TITLE)
        if page.missing:
            raise SystemExit(f"{TITLE} 不存在")
        new = rewrite(page.content)
        if page.content.strip() == new.strip():
            print(f"  = {TITLE}: 已是目标状态，跳过")
            return
        diff = difflib.unified_diff(
            page.content.split("\n"), new.split("\n"), f"{TITLE} (old)", f"{TITLE} (new)", lineterm="", n=0
        )
        print("\n".join(diff))
        if ns.dry_run:
            print(f"  [dry-run] {TITLE}（r{page.revid}）")
            return
        await wiki.edit(TITLE, new, SUMMARY, baserevid=page.revid, nocreate=True)
        print(f"  ✔ {TITLE} 已写入")


if __name__ == "__main__":
    asyncio.run(main())
