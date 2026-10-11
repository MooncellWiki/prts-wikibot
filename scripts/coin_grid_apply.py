"""藏钱木盒的通宝表不按表格排，放不下就换行，不再横滑。

`岁的界园志异/藏钱木盒` 的「通宝目录」（`岁的界园志异` 用 `#lsth` 嵌这一节）和普通 / 稀有 / 绝世通宝三张大表，每行 10 枚通宝，
每枚是 54px 的定宽块（`{{UnlockMobileImg|.coppernav}}` 让图不缩），按表格要 730px 宽，正文栏窄于这个宽度（手机、640–约 900
的视口）就得横滑，第四步给它们包了横滑外壳。

- 新建 `模板:岁的界园志异/藏钱木盒/styles.css`（源文件 migration/mobile-table/模板_岁的界园志异_藏钱木盒_styles.css）：
  各宽度都改成网格流式排列，每格至少 70px，放不下就换行（正文栏够 730px 时一行 10 枚，同原来的表格）；
  补位的空格子隐藏；随盒赠钱的分组标签排成 1:4:5 的图例，通宝下沿画同色的线（`ro5-coin-groups`）。
  第一版（10-05 上午）只在 <640 排成固定 5 列，640–约 900 仍要横滑，随后整页换成这一版；
  再补图例格 `white-space: normal`（Minerva 的单元格不折行，「大炎通宝」撑出 18px）。
- 「升级通宝」那张（缩进里的 5 列表，中间一行是箭头）列对齐就是信息，不换行，只收窄格子内边距。
- 页面：样式标签放进「通宝目录」一节（嵌入时一起带过去），表格加 `ro5-coin-grid` / `ro5-coin-groups` / `ro5-coin-tight` 类；
  这几个类名只在这里用，`coppernav` 别的页面（佚散思维辑录、引擎配件目录）也在用，不碰。

横滑外壳留着：表格不再超宽时外壳不起作用；旧皮肤不认这些类，渲染不变。见 migration/mobile-table/README.md「第十步」。

    uv run python scripts/coin_grid_apply.py --dry-run
    uv run python scripts/coin_grid_apply.py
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

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "migration" / "mobile-table" / "模板_岁的界园志异_藏钱木盒_styles.css"
PAGE = "岁的界园志异/藏钱木盒"
STYLES = "模板:岁的界园志异/藏钱木盒/styles.css"
README = "见 prts-skin-migration/migration/mobile-table/README.md"
SUMMARY = {
    STYLES: "藏钱木盒的通宝表：各宽度都改成网格流式排列，放不下就换行，不再横滑（正文栏够宽时一行 10 枚，同原来的表格）；"
    "随盒赠钱的分组标签改成图例 + 通宝下沿同色线。" + README,
    PAGE: "通宝表引入 岁的界园志异/藏钱木盒/styles.css、加类：通宝放不下就换行，不再横滑。" + README,
}

TS_TAG = '<templatestyles src="岁的界园志异/藏钱木盒/styles.css" />'
NAV_SUB = '{| class="wikitable mw-collapsible mw-collapsed prts-table-dark" style="width:100%;background-color:#464646;margin:0;display:table;"'
BIG = '{| class="wikitable coppernav mw-collapsible mw-collapsible-dark mw-collapsible-title-center ro5-fragment-nav prts-table-dark" style="white-space:normal;width:min(730px, 100%);background:#464646;'
UPGRADE = (
    '{| class="wikitable coppernav mw-collapsible-dark ro5-fragment-nav prts-table-dark" style="width:100px;background:#464646;'
    'text-align:center;display:table;margin:0;--color-base: #fff;"\n!colspan=5|{{color|DeepGray|升级通宝}}'
)
GROUPS_OLD = 'prts-table-dark ro5-coin-grid" style="width:100%;background-color:#464646;margin:0;display:table;"\n!colspan=10 style="text-align:left;"|[[岁的界园志异/藏钱木盒#随盒赠钱|'
# (旧, 新, 命中次数)；新的已经在页面里就跳过这一条
EDITS = [
    ("==通宝目录==\n{{UnlockMobileImg|.coppernav}}\n", f"==通宝目录==\n{{{{UnlockMobileImg|.coppernav}}}}{TS_TAG}\n", 1),
    (NAV_SUB, NAV_SUB.replace("prts-table-dark", "prts-table-dark ro5-coin-grid", 1), 5),
    (BIG, BIG.replace("prts-table-dark", "prts-table-dark ro5-coin-grid", 1), 3),
    (UPGRADE, UPGRADE.replace("prts-table-dark", "prts-table-dark ro5-coin-tight", 1), 1),
    # 随盒赠钱：上一条加上 ro5-coin-grid 之后再补分组类
    (GROUPS_OLD, GROUPS_OLD.replace("ro5-coin-grid", "ro5-coin-grid ro5-coin-groups", 1), 1),
]


def rewrite(text: str) -> str:
    for old, new, count in EDITS:
        if new in text:
            continue
        n = text.count(old)
        if n != count:
            raise SystemExit(f"{PAGE}：应出现 {count} 次，实际 {n} 次：{old[:60]}")
        text = text.replace(old, new)
    return text


def show_diff(title: str, old: str, new: str) -> None:
    diff = difflib.unified_diff(old.split("\n"), new.split("\n"), f"{title} (old)", f"{title} (new)", lineterm="", n=0)
    print("\n".join(line[:240] for line in diff))


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--emit", type=Path, help="把改前 / 改后的页面 wikitext 写到这个目录（隐含 --dry-run）")
    ap.add_argument("-c", "--config", type=Path, help="换配置文件，如 config.sandbox.toml")
    ns = ap.parse_args()
    dry_run = ns.dry_run or ns.emit is not None

    cfg = load_config(ns.config)
    print(f"目标站点：{cfg.api_url}")
    async with Wiki(cfg.api_url, cfg.user_agent, cfg.client, dry_run=dry_run) as wiki:
        await wiki.login(*get_settings().require_credentials())
        styles, page = await wiki.read(STYLES), await wiki.read(PAGE)
        if page.missing:
            raise SystemExit(f"{PAGE} 不存在")
        css = CSS.read_text(encoding="utf-8").strip() + "\n"
        new_page = rewrite(page.content)
        if ns.emit:
            for sub, text in (("before", page.content), ("after", new_page)):
                (ns.emit / sub).mkdir(parents=True, exist_ok=True)
                (ns.emit / sub / "藏钱木盒.wiki").write_text(text, encoding="utf-8")
        changed = False
        # 样式页先于页面：页面先加了类、样式还没到时没有影响
        for target, new in ((styles, css), (page, new_page)):
            if not target.missing and target.content.strip() == new.strip():
                print(f"  = {target.title}: 已是目标状态，跳过")
                continue
            show_diff(target.title, "" if target.missing else target.content, new)
            changed = True
            if dry_run:
                print(f"  [dry-run] {target.title}（r{target.revid}）")
                continue
            await wiki.edit(
                target.title,
                new,
                SUMMARY[target.title],
                baserevid=None if target.missing else target.revid,
                nocreate=not target.missing,
            )
            print(f"  ✔ {target.title} 已写入")
        if changed and not dry_run:
            purged = await wiki.purge([PAGE, "岁的界园志异"], forcelinkupdate=False)
            print(f"  ✔ 已清 {purged} 页的解析缓存")


if __name__ == "__main__":
    asyncio.run(main())
