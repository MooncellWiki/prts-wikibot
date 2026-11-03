"""N2 的新版干员导航沙箱模块（Cargo 版）review 后的小修，写回 `模块:N2/sandbox/Operatorlist`。

只改不影响输出的三处：先按 charIndex 过滤再建子职业分组；当前页职业改用集合，不再拼字符串
再 find；去掉重复的 Navbox/styles.css（模块:Navbox 渲染最外层时自己会带）。
子职业顺序按码点排（定了，不跟旧版把「调度者」手动放最后）；查询失败沿用 Scribunto 的行内报错，没动。

写入前用 Scribunto 控制台跑改后的代码（只执行不保存），写入后用真实 #invoke，
都在几个样本页上和现行 `{{干员导航}}`（SMW 版）逐分支比对名单与展开状态。

    uv run python scripts/operatorlist_sandbox_apply.py --dry-run
    uv run python scripts/operatorlist_sandbox_apply.py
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

SRC = (
    Path(__file__).resolve().parents[1]
    / "migration"
    / "operatorlist"
    / "模块_N2_sandbox_Operatorlist.lua"
)
TITLE = "模块:N2/sandbox/Operatorlist"
BASE_REVID = 447783  # review 时看的版本；之后 N2 改过就停下，不覆盖
SUMMARY = (
    "review 小修（输出不变）：先过滤 charIndex 再建分组；当前页职业改用集合；"
    "去掉重复的 Navbox/styles.css（模块:Navbox 顶层已输出）"
)
# 普通干员 / 卫戍协议变体（charIndex=-1）/ 同名多形态 / 非干员页
SAMPLES = ["克洛丝", "Sharp(卫戍协议)", "阿米娅(近卫)", "首页"]

GROUP_RE = re.compile(
    r'<th[^>]*class="navbox-group"[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>', re.S
)
CHILD_RE = re.compile(
    r'class="nowraplinks collapsible (collapsed|uncollapsed) navbox-subgroup"'
    r'.*?class="navbox-title"[^>]*>(.*?)</th>',
    re.S,
)
TAG_RE = re.compile(r"<[^>]+>")


def text(html: str) -> str:
    return TAG_RE.sub("", html).strip()


def summarize(html: str) -> tuple[list[tuple[str, list[str]]], list[str]]:
    """(各子职业分组及名单, 展开的职业)。"""
    groups = [
        (text(g), [text(li) for li in re.findall(r"<li[^>]*>(.*?)</li>", lst, re.S)])
        for g, lst in GROUP_RE.findall(html)
    ]
    expanded = [
        text(t)[-2:] for state, t in CHILD_RE.findall(html) if state == "uncollapsed"
    ]
    return groups, expanded


def compare(sample: str, old_html: str, new_html: str) -> bool:
    (og, oe), (ng, ne) = summarize(old_html), summarize(new_html)
    ok = bool(og) and dict(og) == dict(ng) and oe == ne
    print(
        f"  {'✔' if ok else '✘'} {sample}：{len(ng)} 个分组，展开 {ne or '无'}", end=""
    )
    if [g for g, _ in og] != [g for g, _ in ng]:
        moved = [(a, b) for (a, _), (b, _) in zip(og, ng) if a != b]
        print(f"；分组顺序与旧版不同（码点序）：{moved}", end="")
    print()
    if not ok:
        for g in sorted(set(dict(og)) | set(dict(ng))):
            if dict(og).get(g) != dict(ng).get(g):
                print(f"      {g}: 旧 {dict(og).get(g)} / 新 {dict(ng).get(g)}")
        if oe != ne:
            print(f"      展开：旧 {oe} / 新 {ne}")
    return ok


async def console_render(wiki: Wiki, code: str, sample: str) -> str:
    """用控制台跑未保存的模块代码，把当前页伪装成 sample，再整段解析成 HTML。

    控制台里改 mw.title.getCurrentTitle 传不进模块（模块环境里的 mw 是另一份，也没有 getfenv），
    所以只在送进控制台的这份代码里加个设标题的钩子，写到 wiki 上的代码不带它。
    """
    call = "mw.title.getCurrentTitle()"
    assert code.count(call) == 1 and code.count("local p = {}") == 1
    hooked = code.replace(
        "local p = {}",
        "local p = {}\nlocal testTitle\nfunction p._setTitle(t) testTitle = t end",
        1,
    ).replace(call, f"(testTitle and mw.title.new(testTitle) or {call})", 1)
    question = f"p._setTitle({sample!r})\nprint(p.main(mw.getCurrentFrame()))"
    res = await wiki.post(
        action="scribunto-console",
        title=TITLE,
        content=hooked,
        question=question,
        clear="1",
        token=await wiki._token(),  # noqa: SLF001
    )
    if res.get("type") != "normal":
        raise SystemExit(f"控制台执行出错（{sample}）：{res.get('message') or res}")
    return await wiki.parse(res["print"], sample)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ns = ap.parse_args()

    code = SRC.read_text(encoding="utf-8")
    cfg = load_config(None)
    async with Wiki(
        cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run
    ) as wiki:
        await wiki.login(*get_settings().require_credentials())

        page = await wiki.read(TITLE)
        if page.missing:
            raise SystemExit(f"{TITLE} 不存在")
        if page.content.strip() == code.strip():
            print(f"= {TITLE} 已是目标内容，只做写入后复核")
        elif page.revid != BASE_REVID:
            raise SystemExit(
                f"{TITLE} 当前修订 {page.revid}，不是 review 时的 {BASE_REVID}（N2 又改过），"
                "先把源文件同步成现网再跑"
            )
        else:
            print("写入前：控制台跑改后的代码，对比现行 {{干员导航}}")
            olds = {s: await wiki.parse("{{干员导航}}", s) for s in SAMPLES}
            results = [
                compare(s, olds[s], await console_render(wiki, code, s))
                for s in SAMPLES
            ]
            if not all(results):
                raise SystemExit("改后的输出和旧版对不上，不写入")

            diff = difflib.unified_diff(
                page.content.splitlines(),
                code.splitlines(),
                f"{TITLE} (r{page.revid})",
                f"{TITLE} (new)",
                lineterm="",
                n=1,
            )
            print("\n".join(diff))
            if ns.dry_run:
                print(f"[dry-run] 不写入 {TITLE}")
                return
            await wiki.edit(TITLE, code, SUMMARY, baserevid=page.revid, bot=False)
            print(f"✔ {TITLE} 已写入")

        print("写入后：真实 #invoke 对比现行 {{干员导航}}")
        results = []
        for s in SAMPLES:
            old_html = await wiki.parse("{{干员导航}}", s)
            new_html = await wiki.parse("{{#invoke:N2/sandbox/Operatorlist|main}}", s)
            results.append(compare(s, old_html, new_html))
            styles = new_html.count("<style")
            if styles != 1:
                print(f"      ✘ Navbox/styles.css 输出了 {styles} 次（应为 1）")
                results.append(False)
        if not all(results):
            raise SystemExit("写入后复核没过，见上")


if __name__ == "__main__":
    asyncio.run(main())
