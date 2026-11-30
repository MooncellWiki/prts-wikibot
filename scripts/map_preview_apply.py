"""统一两套关卡模板的地图限宽；先写 TemplateStyles，再写地图单元格。

uv run python scripts/map_preview_apply.py --dry-run
uv run python scripts/map_preview_apply.py

底稿、目标内容见 migration/map-preview。只接受底稿或已更新的内容，防止覆盖新编辑。
"""

# ruff: noqa: T201 -- 此脚本的标准输出是供审核的 diff 和发布进度。

from __future__ import annotations

import argparse
import asyncio
import difflib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config
from wikibot.wiki import Wiki

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "migration/map-preview"
STYLE = "模板:关卡信息/地图行/styles.css"
TEMPLATES = {
    "模板:关卡信息/地图行": "地图行.wiki",
    "模板:区块化关卡信息": "区块化关卡信息.wiki",
}
SUMMARY = (
    "统一地图预览的响应式适配：地图单元格引用共享 TemplateStyles，"
    "覆盖默认地图和特殊地图，移除默认图片重复的行内限宽；不影响地图区域外图片。"
)


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    cfg = load_config()
    print(f"目标站点：{cfg.api_url}")
    async with Wiki(cfg.api_url, cfg.user_agent, cfg.client) as wiki:
        await wiki.login(*get_settings().require_credentials())
        todo = []
        for title, filename in {STYLE: "styles.css", **TEMPLATES}.items():
            page = await wiki.read(title)
            new = (SOURCE / filename).read_text(encoding="utf-8")
            if not page.missing and page.content.strip() == new.strip():
                print(f"= {title}：已是目标内容")
                continue
            if title == STYLE:
                if not page.missing:
                    raise SystemExit(f"{title} 已有其他内容，停止")
            elif page.missing or page.content != (
                SOURCE / "before" / filename
            ).read_text(encoding="utf-8"):
                raise SystemExit(f"{title} 与底稿不同，停止")
            todo.append((page, new))

        for page, new in todo:
            print(
                "\n".join(
                    difflib.unified_diff(
                        page.content.splitlines(),
                        new.splitlines(),
                        f"{page.title} (before)",
                        f"{page.title} (after)",
                        lineterm="",
                        n=1,
                    )
                )
            )
        if args.dry_run:
            print(f"[dry-run] {len(todo)} 页待更新")
            return

        receipt = []
        for page, new in todo:
            if page.missing:
                result = await wiki.post(
                    action="edit",
                    title=page.title,
                    text=new,
                    summary=SUMMARY,
                    token=await wiki._token(),
                    createonly="1",
                    contentmodel="sanitized-css",
                    bot="1",
                    **{"assert": "bot"},
                )
                if result.get("edit", {}).get("result") != "Success":
                    raise SystemExit(f"样式页写入失败：{result}")
            else:
                result = await wiki.edit(
                    page.title,
                    new,
                    SUMMARY,
                    baserevid=page.revid,
                    nocreate=True,
                )
            receipt.append(result["edit"])
            print(f"已更新 {page.title}：r{result['edit'].get('newrevid')}")
        output = ROOT / "reports/map-preview"
        output.mkdir(parents=True, exist_ok=True)
        if receipt:
            (output / "edits.json").write_text(
                json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

        # 即使上一次更新后中断，也可以重跑完成缓存刷新。
        affected = set(TEMPLATES)
        for title in TEMPLATES:
            async for ref in wiki.iter_embeddedin(title):
                affected.add(ref.title)
        titles = sorted(affected)
        purged = 0
        for start in range(0, len(titles), 20):
            purged += await wiki.purge(
                titles[start : start + 20], forcelinkupdate=False
            )
            if start % 200 == 0:
                print(f"刷新解析缓存：{purged}/{len(titles)}", flush=True)
        print(f"已刷新 {purged}/{len(titles)} 页的解析缓存")


if __name__ == "__main__":
    asyncio.run(main())
