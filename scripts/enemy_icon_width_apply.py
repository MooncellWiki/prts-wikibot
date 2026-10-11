"""敌人头像被挤小：只改样式，不改模板。

`模板:敌人头像` 的外壳 `<div class="enemyicon">` 是按内容收缩的 inline-block，图的 `max-width:100%` 以外壳为参照，
算最小宽度时计 0（同 item-icon-shrink），表格一挤头像就缩：关卡页敌方情报 50 → 最小 14px。

`微件:Enemyiconstyle`（`模板:敌人头像` 每次都加载）末尾加一条，按调用方表格的类名限定，外壳 `width:max-content`、按图的原宽占位：

- `.stage-enemy-table`：只有 `模板:敌方情报` 用；`.enemy-info-common`：只有 `模板:敌人信息/common2` 用；
  `.logo-top`：`模板:敌方情报pro` 和 `EnemyDataMini` 系列共用（后者本来就没缩，加了没变化）——查自沙箱库全文。
- `登场敌人`、`集成战略` 等固定布局的表（`table-layout:fixed`，格子本来就窄）不在这几个类里，维持原样，头像不会伸出格子。
- 和「模板加 `定宽=1` 参数、外壳行内写宽度」那版预演结果逐项相同，Minerva 也一起好；`max-width:none` 在 Minerva 上不生效，没选。
- `特殊敌方情报` 的表没有类名，管不到（3 页）。

见 migration/story-play-button/README.md「敌人头像」。

    uv run python scripts/enemy_icon_width_apply.py --dry-run
    uv run python scripts/enemy_icon_width_apply.py
    uv run python scripts/purge_embeddedin.py 模板:敌人头像      # 微件不登记模板链接，按 模板:敌人头像 的嵌入页清缓存
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config  # noqa: E402
from wikibot.wiki import Wiki  # noqa: E402

TITLE = "微件:Enemyiconstyle"
SUMMARY = (
    "敌方情报 / 敌人信息 / 敌方情报pro 表里的敌人头像被挤小（关卡页 50 → 最小 14px）：外壳按图的原宽占位（width:max-content），"
    "按这几个表格的类名限定，固定布局的表不受影响。见 prts-skin-migration/migration/story-play-button/README.md"
)
# 微件每个头像都输出一份，注释写短
RULE = """
  /* 外壳按图的原宽占位：图的 max-width:100% 以外壳为参照，表格一挤头像就缩。只管这几个表，固定布局的表不动 */
  .stage-enemy-table .enemyicon,
  .enemy-info-common .enemyicon,
  .logo-top .enemyicon {
    width: max-content;
  }
"""


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("-c", "--config", type=Path)
    ns = ap.parse_args()
    cfg = load_config(ns.config)
    print(f"目标站点：{cfg.api_url}")
    async with Wiki(cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run) as wiki:
        await wiki.login(*get_settings().require_credentials())
        page = await wiki.read(TITLE)
        if page.missing:
            raise SystemExit(f"{TITLE} 不存在")
        if ".stage-enemy-table .enemyicon" in page.content:
            print(f"  = {TITLE}: 已是目标状态，跳过")
            return
        if page.content.count("</style>") != 1:
            raise SystemExit(f"{TITLE} 里的 </style> 不是正好一处，人工看一下")
        new = page.content.replace("</style>", RULE + "</style>")
        diff = difflib.unified_diff(page.content.split("\n"), new.split("\n"), f"{TITLE} (old)", f"{TITLE} (new)", lineterm="", n=1)
        print("\n".join(diff))
        if ns.dry_run:
            print(f"  [dry-run] {TITLE}（r{page.revid}）")
            return
        await wiki.edit(TITLE, new, SUMMARY, baserevid=page.revid, nocreate=True)
        print(f"  ✔ {TITLE} 已写入（原 rev {page.revid}）")


if __name__ == "__main__":
    asyncio.run(main())
