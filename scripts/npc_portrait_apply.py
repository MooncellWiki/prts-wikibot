"""泰拉人名录立绘新版上线：`模板:角色考据` 不再调 `{{剧情立绘}}`（DPL），改输出占位，由 prts-widgets 的 NpcPortrait 从 torappu 取图。

前提：prts-widgets 的 NpcPortrait 已合入 main、CI 已把 `Widget:NpcPortrait` 更新成带构建产物的版本——脚本先检查这一点，
没部署就不写（模板一换，没有微件的条目就只剩「立绘加载中…」）。

1. `模板:角色考据`：占位 + 每页只插一次 `{{#widget:NpcPortrait}}`；有 id 时不再白查 GetNpcKey。
2. `模板:角色考据/doc`：补 `文件` 参数，`nottitleregexp` 说明改成按 wiki 文件名匹配。
3. `泰拉大典:角色/其他`：博士的 Npc_doctor.png 不是解包资源，补 `|文件=Npc doctor.png`。
4. purge 页面，读解析报告。

    uv run python scripts/npc_portrait_apply.py --dry-run
    uv run python scripts/npc_portrait_apply.py
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import json
import re
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config  # noqa: E402
from wikibot.wiki import Wiki  # noqa: E402

DIR = Path(__file__).resolve().parents[1] / "migration" / "npc-portrait"
WIDGET = "Widget:NpcPortrait"
TEMPLATE = "模板:角色考据"
DOC = "模板:角色考据/doc"
PAGE = "泰拉大典:角色/其他"
README = "见 prts-skin-migration/migration/npc-portrait/README.md"
TEMPLATE_SUMMARY = (
    "剧情立绘改由前端从 torappu 取图（Widget:NpcPortrait，展开条目时才加载），模板不再跑 DPL；"
    f"表情差分改为编号切换。{README}"
)
DOC_SUMMARY = f"补 文件 参数；nottitleregexp 按 wiki 文件名匹配。{README}"
PAGE_SUMMARY = f"博士：Npc_doctor.png 不是游戏解包资源，用 文件 参数补上（原先由 DPL 按文件名带出）。{README}"

DOC_OLD_ID = (
    "选填，建议仅在角色名未知但拥有立绘的情况下使用该参数，多个 id 请使用半角逗号 <big>''','''</big> 分隔。\n"
)
DOC_NEW_ID = (
    DOC_OLD_ID
    + "\n立绘从游戏解包资源（torappu）读取，读者展开条目时才加载。\n\n"
    "<code><nowiki>文件</nowiki></code>\n\n"
    "选填，额外显示的 wiki 文件（不是游戏解包资源的图），如 <code>Npc doctor.png</code>，"
    "多个用半角逗号分隔，排在剧情立绘后面。\n"
)
DOC_OLD_NTR = (
    "选填，使用[https://www.runoob.com/perl/perl-regular-expressions.html Perl 正则表达式]筛去不匹配的图片。"
)
DOC_NEW_NTR = (
    "选填，正则表达式，按立绘在 wiki 上的文件名筛去不要的立绘，"
    "如 <code>Avg_avg_npc_102_2.png</code>；叠图表情的文件名是 <code>Avg_avg_npc_208_1-1.png</code> 这样，"
    "写 <code>1-</code> 即去掉全部表情。"
)
DOCTOR_OLD = "{{角色考据|姓名=博士\n"
DOCTOR_NEW = "{{角色考据|姓名=博士\n|文件=Npc doctor.png\n"


def show_diff(title: str, old: str, new: str) -> None:
    diff = difflib.unified_diff(
        old.split("\n"), new.split("\n"), f"{title} (old)", f"{title} (new)", lineterm="", n=0
    )
    print("\n".join(line[:300] for line in diff))


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ns = ap.parse_args()

    cfg = load_config(None)
    old_template = (DIR / "模板_角色考据.old.wiki").read_text()
    new_template = (DIR / "模板_角色考据.wiki").read_text()

    async with Wiki(cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run) as wiki:
        await wiki.login(*get_settings().require_credentials())

        widget = await wiki.read(WIDGET)
        deployed = not widget.missing and re.search(r"/NpcPortrait\.[\w-]+\.js", widget.content)
        if not deployed:
            msg = f"{WIDGET} 还没有构建产物（prts-widgets 的 PR 合入、CI 部署之后再跑）"
            if not ns.dry_run:
                raise SystemExit(msg)
            print(f"  ! {msg}")
        else:
            print(f"  ✔ {WIDGET} 已部署（rev {widget.revid}）")

        edits: list[tuple[str, str, str, int]] = []

        template = await wiki.read(TEMPLATE)
        if template.content.strip() == new_template.strip():
            print(f"  = {TEMPLATE}: 已是目标状态")
        elif template.content.strip() != old_template.strip():
            raise SystemExit(f"{TEMPLATE} 在 rev {template.revid} 被改过，和脚本记的旧版对不上，人工看一下")
        else:
            edits.append((TEMPLATE, new_template, TEMPLATE_SUMMARY, template.revid))

        doc = await wiki.read(DOC)
        if "<code><nowiki>文件</nowiki></code>" in doc.content:
            print(f"  = {DOC}: 已是目标状态")
        else:
            if doc.content.count(DOC_OLD_ID) != 1 or doc.content.count(DOC_OLD_NTR) != 1:
                raise SystemExit(f"{DOC} 的写法和脚本里记的不一样了（rev {doc.revid}），人工看一下")
            text = doc.content.replace(DOC_OLD_ID, DOC_NEW_ID).replace(DOC_OLD_NTR, DOC_NEW_NTR)
            edits.append((DOC, text, DOC_SUMMARY, doc.revid))

        page = await wiki.read(PAGE)
        if DOCTOR_NEW in page.content:
            print(f"  = {PAGE}: 博士已有 文件 参数")
        else:
            if page.content.count(DOCTOR_OLD) != 1:
                raise SystemExit(f"{PAGE} 里找不到唯一的博士条目（rev {page.revid}），人工看一下")
            edits.append((PAGE, page.content.replace(DOCTOR_OLD, DOCTOR_NEW), PAGE_SUMMARY, page.revid))

        for title, text, summary, revid in edits:
            current = {TEMPLATE: template, DOC: doc, PAGE: page}[title]
            show_diff(title, current.content, text)
            if ns.dry_run:
                print(f"  [dry-run] {title}（原 rev {revid}）")
                continue
            await wiki.edit(title, text, summary, baserevid=revid, nocreate=True)
            print(f"  ✔ {title} 已写入（原 rev {revid}）")

        if ns.dry_run:
            return
        await wiki.purge([PAGE], forcelinkupdate=True)
        print(f"  ✔ 已清 {PAGE} 的解析缓存")
        titles = [ref.title async for ref in wiki.iter_embeddedin(TEMPLATE) if ref.title != PAGE]
        if titles:
            await wiki.purge(titles, forcelinkupdate=False)
            print(f"  ✔ 已清其余 {len(titles)} 个嵌入页")

    # 匿名读一次，看新的解析报告
    url = f"https://prts.wiki/w/{PAGE}"
    async with httpx.AsyncClient(headers={"User-Agent": cfg.user_agent}, timeout=60) as client:
        html = (await client.get(url, params={"_r": "1"})).text
    m = re.search(r'"wgPageParseReport":(\{.*?\}),"wg', html)
    if m:
        report = json.loads(m.group(1))
        limit = report["limitreport"]
        print(
            f"  解析：walltime {limit['walltime']} s，cputime {limit['cputime']} s；"
            f"缓存 {report['cachereport']}；占位 {html.count('class=\"npc-portrait\"')} 个；"
            f"HTML {len(html.encode()) / 1024 / 1024:.2f} MB"
        )
    else:
        print("  没在页面里找到解析报告，手动看一下")


if __name__ == "__main__":
    asyncio.run(main())
