"""后勤技能一览切到 prts-widgets 的 BaseSkillList：所有皮肤同时切，不留旧版。

前提：prts-widgets 的 BaseSkillList 已合入 main、CI 已把 `Widget:BaseSkillList` 更新成带构建产物的版本——
脚本先检查这一点，没部署就不写（页面一换，没有微件就什么都不剩）。

1. `后勤技能一览`：整页换成 参阅 + `{{#widget:BaseSkillList}}`，去掉暗色补丁、MathJax4 和 `{{:后勤技能一览/store}}`。
2. 10 个设施页：`{{#lsth:后勤技能一览/store|<设施>}}` → `{{#widget:BaseSkillList|room=<设施>}}`，章节标题不动。
   贸易站前面多一行 `{{#Widget:MathJax4}}`，一起换掉：页面上的公式都在这张表里，微件自己会载入 MathJax。

3. `游戏数据基础/en`、`/jp`：`后勤技能一览#训练室` 这个章节锚点没了，改成微件的筛选链接 `#room=1-TRAINING`。

`后勤技能一览/store` 留着：`#cargo_store` 只在那一页自己解析时才写库，别的页面不嵌它也不影响 building_skill2。

    uv run python scripts/base_skill_list_apply.py --dry-run
    uv run python scripts/base_skill_list_apply.py --only 贸易站
    uv run python scripts/base_skill_list_apply.py
    uv run python scripts/base_skill_list_apply.py --purge   # prts-widgets 发新版之后换包

`{{#widget:}}` 不进 templatelinks：微件更新不会让嵌入它的页面失效，页面的解析缓存里还是旧包地址，要 purge 才换。
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config  # noqa: E402
from wikibot.wiki import Wiki  # noqa: E402

DIR = Path(__file__).resolve().parents[1] / "migration" / "base-skill-list"
WIDGET = "Widget:BaseSkillList"
LIST_PAGE = "后勤技能一览"
ROOMS = ("控制中枢", "发电站", "制造站", "贸易站", "宿舍", "加工站", "办公室", "训练室", "回收站", "会客室")
README = "见 prts-skin-migration/migration/base-skill-list/README.md"
LIST_SUMMARY = f"改用 Widget:BaseSkillList，所有皮肤同步切换；Cargo 存储仍在 后勤技能一览/store。{README}"
ROOM_SUMMARY = f"技能表改用 Widget:BaseSkillList（只看本设施），所有皮肤同步切换。{README}"
ANCHOR_PAGES = ("游戏数据基础/en", "游戏数据基础/jp")
ANCHOR_OLD = "[[后勤技能一览#训练室|"
ANCHOR_NEW = "[[后勤技能一览#room=1-TRAINING|"
ANCHOR_SUMMARY = f"后勤技能一览换成微件后没有章节锚点了，链接改成筛选到训练室。{README}"


def room_page(room: str) -> str:
    return f"罗德岛基建/{room}"


def swap_room(text: str, room: str, title: str, revid: int) -> str:
    """把设施页里的技能表换成微件；MathJax4 只给这张表用，有的话一起换掉。"""
    old = re.compile(r"(?:\{\{#Widget:MathJax4\}\}\n)?\{\{#lsth:后勤技能一览/store\|" + room + r"\}\}")
    new_text, n = old.subn(f"{{{{#widget:BaseSkillList|room={room}}}}}", text)
    if n != 1 or "MathJax4" in new_text or "#lsth" in new_text:
        raise SystemExit(f"{title} 的写法和脚本里记的不一样了（rev {revid}），人工看一下")
    return new_text


def show_diff(title: str, old: str, new: str) -> None:
    diff = difflib.unified_diff(
        old.split("\n"), new.split("\n"), f"{title} (old)", f"{title} (new)", lineterm="", n=0
    )
    print("\n".join(line[:200] for line in diff))


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", choices=ROOMS, help="只切这一个设施页（先上一页验证用）")
    ap.add_argument("--purge", action="store_true", help="不改页面，只清嵌入微件的页面的解析缓存")
    ns = ap.parse_args()

    cfg = load_config(None)
    old_list = (DIR / "后勤技能一览.old.wiki").read_text()
    new_list = (DIR / "后勤技能一览.wiki").read_text()

    async with Wiki(cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run) as wiki:
        await wiki.login(*get_settings().require_credentials())

        if ns.purge:
            titles = [LIST_PAGE, *map(room_page, ROOMS)]
            print(f"  ✔ 已清 {await wiki.purge(titles, forcelinkupdate=False)} / {len(titles)} 个页面的解析缓存")
            return

        widget = await wiki.read(WIDGET)
        if widget.missing or not re.search(r"/BaseSkillList\.[\w-]+\.js", widget.content):
            raise SystemExit(f"{WIDGET} 还没有构建产物，等 prts-widgets 的 CI 部署之后再跑")
        print(f"  ✔ {WIDGET} 已部署（rev {widget.revid}）")

        edits: list[tuple[str, str, str, str, int]] = []
        for room in (ns.only,) if ns.only else ROOMS:
            title = room_page(room)
            page = await wiki.read(title)
            if page.missing:
                raise SystemExit(f"{title} 不存在")
            if f"{{{{#widget:BaseSkillList|room={room}}}}}" in page.content:
                print(f"  = {title}: 已是目标状态")
                continue
            text = swap_room(page.content, room, title, page.revid)
            edits.append((title, page.content, text, ROOM_SUMMARY, page.revid))

        if not ns.only:
            page = await wiki.read(LIST_PAGE)
            if page.content.strip() == new_list.strip():
                print(f"  = {LIST_PAGE}: 已是目标状态")
            elif page.content.strip() != old_list.strip():
                raise SystemExit(f"{LIST_PAGE} 在 rev {page.revid} 被改过，和脚本记的旧版对不上，人工看一下")
            else:
                edits.append((LIST_PAGE, page.content, new_list, LIST_SUMMARY, page.revid))

            for title in ANCHOR_PAGES:
                page = await wiki.read(title)
                if ANCHOR_NEW in page.content and ANCHOR_OLD not in page.content:
                    print(f"  = {title}: 已是目标状态")
                elif page.content.count(ANCHOR_OLD) != 1:
                    raise SystemExit(f"{title} 里找不到唯一的旧链接（rev {page.revid}），人工看一下")
                else:
                    text = page.content.replace(ANCHOR_OLD, ANCHOR_NEW)
                    edits.append((title, page.content, text, ANCHOR_SUMMARY, page.revid))

        for title, old, new, summary, revid in edits:
            show_diff(title, old, new)
            if ns.dry_run:
                print(f"  [dry-run] {title}（原 rev {revid}）")
                continue
            await wiki.edit(title, new, summary, baserevid=revid, nocreate=True)
            print(f"  ✔ {title} 已写入（原 rev {revid}）")


if __name__ == "__main__":
    asyncio.run(main())
