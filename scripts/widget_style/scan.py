"""线上 {{#widget:style}} 摸底：逐处抽出 CSS，判断能不能搬进 TemplateStyles。

数据来自线上库（见 README「怎么跑」）：
  reports/widget-style/pages.jsonl     直接调用 #widget:style 的页面（最新版本正文）
  reports/widget-style/embedded.jsonl  这些页面被多少页嵌入（templatelinks）

两步：
  uv run --with mwparserfromhell --with tinycss2 python scripts/widget_style/scan.py extract
      -> reports/widget-style/calls.jsonl、sanitize-in.jsonl
  （沙箱 php 容器里用 TemplateStyles 清洗 sanitize-in.jsonl -> sanitize-out.jsonl）
  uv run --with mwparserfromhell --with tinycss2 python scripts/widget_style/scan.py report
      -> reports/widget-style/scan.md、calls-classified.jsonl
"""

from __future__ import annotations

import collections
import hashlib
import json
import re
import sys
from pathlib import Path

import mwparserfromhell as mwp
import tinycss2

OUT = Path("reports/widget-style")
NS = {
    0: "",
    1: "讨论:",
    2: "用户:",
    3: "用户讨论:",
    4: "PRTS:",
    8: "MediaWiki:",
    10: "模板:",
    274: "微件:",
    828: "模块:",
    3000: "泰拉大典:",
    3002: "样板:",
}

CALL_NAME = re.compile(r"^\s*#widget\s*:\s*style\s*$", re.I)
COMMENT = re.compile(r"<!--.*?(?:-->|$)", re.S)
# 页面范围外的元素：TemplateStyles 会在选择器前加 .mw-parser-output，这些就再也选不中了
OUTSIDE_ID = re.compile(
    r"#(content|bodyContent|mw-content-text|firstHeading|siteSub|contentSub2?|catlinks|footer\b[\w-]*|"
    r"mw-head\b[\w-]*|mw-panel|mw-navigation|left-navigation|right-navigation|p-[\w-]+|ca-[\w-]+|"
    r"pt-[\w-]+|n-[\w-]+|siteNotice|mw-page-base|mw-head-base|globalWrapper|mw-mf-[\w-]+|"
    r"mw-indicator[\w-]*|vector-[\w-]+|mw-sidebar[\w-]*|mw-teleport-target|"
    r"mw-data-after-content|toc)\b"
)
OUTSIDE_CLASS = re.compile(
    r"\.(mw-body\b(?!-content)[\w-]*|mw-body-content|mw-page-title[\w-]*|firstHeading|mw-first-heading|"
    r"vector-[\w-]+|mw-indicators?|catlinks|mw-footer[\w-]*|mw-header|mw-portlet[\w-]*|mw-wiki-logo|"
    r"mw-logo[\w-]*|header-container|branding-box|minerva[\w-]*|page-actions-menu|"
    r"oo-ui-[\w-]+|mw-mmv-[\w-]+|mwe-popups[\w-]*|ui-dialog[\w-]*|tippy-[\w-]+|"
    r"citizen-[\w-]+|ak-(?:header|footer|sidebar|nav|toc|page|topbar|layout|main)[\w-]*|"
    r"toc\b|tocnumber|toctext|sitenotice|mw-dismissable-notice)"
)
# 挂在 <html> / <body> 上的类；TemplateStyles 只认「html / body 元素开头」才提到包装类前面
ROOT_CLASS = re.compile(
    r"^\s*\.(skin-[\w-]+|client-[\w-]+|mediawiki|page-[\w-]+|ns-[\w-]+|action-[\w-]+|rootpage-[\w-]+|"
    r"mw-hide-empty-elt|ltr|rtl|sitedir-[\w-]+|vector-feature-[\w-]+|theme-[\w-]+|"
    r"skin-theme-clientpref-[\w-]+|mw-mf[\w-]*|night|dark)\b"
)


def full_title(ns: int, title: str) -> str:
    return NS.get(ns, f"{ns}:") + title.replace("_", " ")


def region_mask(text: str) -> list[tuple[int, int, str]]:
    out = []
    for tag in ("noinclude", "includeonly", "onlyinclude"):
        for m in re.finditer(rf"<{tag}\s*>(.*?)(?:</{tag}\s*>|$)", text, re.S | re.I):
            out.append((m.start(), m.end(), tag))
    return out


BOT_BLOCK = re.compile(
    r"/\* theme:begin.*?/\* theme:end [\w-]+ \*/|/\* theme-os:begin.*?/\* theme-os:end \*/",
    re.S,
)
DYN = re.compile(r"\{\{\{[^{}]*?\}\}\}|\{\{(?:[^{}]|\{(?!\{)|\}(?!\}))*?\}\}")


def placeholders(css: str) -> tuple[str, list[str]]:
    """把模板参数 / 模板 / 解析器函数换成占位符（由内到外反复替换）。"""
    found: list[str] = []
    prev = None
    while prev != css:
        prev = css

        def sub(m: re.Match) -> str:
            found.append(m.group(0))
            return f"__DYN{len(found) - 1}__"

        css = DYN.sub(sub, css)
    return css, found


def dyn_kind(chunk: str) -> str:
    if chunk.startswith("{{{"):
        return "参数"
    m = re.match(r"\{\{\s*(#?[^:|}]+)", chunk)
    name = (m.group(1).strip() if m else "?").lower()
    if name.startswith("#"):
        return name
    if name in (
        "filepath",
        "fullurl",
        "localurl",
        "pagename",
        "fullpagename",
        "basepagename",
        "subpagename",
        "rootpagename",
        "urlencode",
        "anchorencode",
        "lc",
        "uc",
        "lcfirst",
        "ucfirst",
    ):
        return name + ":"
    return "模板"


def dyn_positions(css_ph: str) -> dict[int, str]:
    """占位符出现在选择器 / 属性值 / 整条规则哪里（粗略的块栈扫描）。"""
    pos: dict[int, str] = {}
    stack: list[str] = []
    seg_start = 0
    i = 0
    while i < len(css_ph):
        c = css_ph[i]
        if c == "{":
            prelude = css_ph[seg_start:i].strip()
            stack.append("group" if prelude.startswith("@") else "decl")
            for m in re.finditer(r"__DYN(\d+)__", prelude):
                pos.setdefault(
                    int(m.group(1)), "at-rule" if prelude.startswith("@") else "选择器"
                )
            seg_start = i + 1
        elif c == "}":
            seg = css_ph[seg_start:i]
            if stack and stack[-1] == "decl":
                for m in re.finditer(r"__DYN(\d+)__", seg):
                    pos.setdefault(int(m.group(1)), "属性值")
            else:
                for m in re.finditer(r"__DYN(\d+)__", seg):
                    pos.setdefault(int(m.group(1)), "整条规则")
            if stack:
                stack.pop()
            seg_start = i + 1
        elif c == ";" and stack and stack[-1] == "decl":
            seg = css_ph[seg_start:i]
            for m in re.finditer(r"__DYN(\d+)__", seg):
                pos.setdefault(int(m.group(1)), "属性值")
            seg_start = i + 1
        i += 1
    for m in re.finditer(r"__DYN(\d+)__", css_ph[seg_start:]):
        pos.setdefault(
            int(m.group(1)), "属性值" if stack and stack[-1] == "decl" else "整条规则"
        )
    return pos


def selectors_of(css: str) -> list[str]:
    sels: list[str] = []

    def walk(rules):
        for r in rules:
            if r.type == "qualified-rule":
                prelude = tinycss2.serialize(r.prelude)
                sels.extend(s.strip() for s in split_top(prelude) if s.strip())
            elif (
                r.type == "at-rule"
                and r.content is not None
                and r.lower_at_keyword in ("media", "supports")
            ):
                walk(
                    tinycss2.parse_rule_list(
                        r.content, skip_whitespace=True, skip_comments=True
                    )
                )

    walk(tinycss2.parse_stylesheet(css, skip_whitespace=True, skip_comments=True))
    return sels


def split_top(prelude: str) -> list[str]:
    out, depth, cur = [], 0, ""
    for ch in prelude:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return out


def selector_flags(sel: str) -> set[str]:
    flags = set()
    s = re.sub(r"__DYN\d+__", "x", sel)
    if OUTSIDE_ID.search(s) or OUTSIDE_CLASS.search(s):
        flags.add("正文外")
    if re.search(r"(^|[\s>+~])\.mw-parser-output\b", s):
        flags.add("写了.mw-parser-output")
    if ROOT_CLASS.search(s):
        flags.add("根类没写html/body")
    if re.search(r":root\b", s):
        flags.add(":root")
    if (
        re.match(r"^\s*(html|body)\s*$", s)
        or (re.match(r"^\s*(html|body)\s*[.#:\[]", s)
        and not re.search(r"\s", s.strip()))
    ):
        flags.add("只选html/body")
    return flags


def extract() -> None:
    rows = [json.loads(line) for line in open(OUT / "pages.jsonl")]
    embedded = {
        (int(r["ns"]), r["title"]): int(r["embedded_in"])
        for r in map(json.loads, open(OUT / "embedded.jsonl"))
    }
    calls, san_in = [], []
    for r in rows:
        ns, title, text = int(r["ns"]), r["title"], r["text"]
        if title.endswith(
            (".css", ".js")
        ):  # 不是 wikitext（如 sanitized-css 页的注释里提到了微件）
            continue
        code = mwp.parse(text, skip_style_tags=True)
        regions = region_mask(text)
        cursor = 0
        idx = 0
        for t in code.filter_templates(recursive=True):
            if not CALL_NAME.match(str(t.name)):
                continue
            raw = str(t)
            at = text.find(raw, cursor)
            if at < 0:
                at = text.find(raw)
            cursor = max(cursor, at + 1)
            where = sorted({tag for s, e, tag in regions if s <= at < e})
            anc = [
                a for a in code.get_ancestors(t) if isinstance(a, mwp.nodes.Template)
            ]
            conditional = [str(a.name).strip()[:20] for a in anc]
            style_params = [
                p for p in t.params if p.showkey and str(p.name).strip() == "style"
            ]
            other = [
                str(p.name).strip()[:30]
                for p in t.params
                if not (p.showkey and str(p.name).strip() == "style")
            ]
            rec = {
                "id": f"{r['page_id']}#{idx}",
                "page_id": int(r["page_id"]),
                "ns": ns,
                "title": full_title(ns, title),
                "rev": int(r["rev"]),
                "embedded_in": embedded.get((ns, title), 0),
                "offset": at,
                "name": str(t.name).strip(),
                "regions": where,
                "inside": conditional,
                "other_params": other,
                "n_style_params": len(style_params),
            }
            idx += 1
            if not style_params:
                rec.update(css="", dynamic=[], kind="无style参数")
                calls.append(rec)
                continue
            css = str(style_params[-1].value)
            css = (
                COMMENT.sub("", css).replace("{{!}}", "|").replace("{{=}}", "=").strip()
            )
            css_ph, dyn = placeholders(css)
            pos = dyn_positions(css_ph)
            rec["css"] = css
            rec["bytes"] = len(css.encode())
            rec["dynamic"] = [
                {"src": d[:120], "kind": dyn_kind(d), "pos": pos.get(i, "?")}
                for i, d in enumerate(dyn)
            ]
            rec["has_script_word"] = "script" in css
            rec["has_lt"] = "<" in css
            rec["urls"] = re.findall(r"url\(\s*['\"]?([^'\")]*)", css)
            try:
                sels = selectors_of(css_ph)
            except Exception as e:
                sels = []
                rec["parse_error"] = str(e)
            rec["selectors"] = sels
            rec["sel_flags"] = sorted({f for s in sels for f in selector_flags(s)})
            rec["outside_selectors"] = [
                s for s in sels if "正文外" in selector_flags(s)
            ][:20]
            rec["hash"] = hashlib.sha1(re.sub(r"\s+", "", css).encode()).hexdigest()[
                :12
            ]
            rec["unbalanced"] = css_ph.count("{") != css_ph.count("}")
            calls.append(rec)
            # 动态部分换成一个合法的占位值再清洗，看静态骨架能不能过；
            # 机器人生成的暗色区块（theme:begin…end / theme-os:begin…end）与手写部分分开清洗
            probe = re.sub(r"__DYN\d+__", "red", css_ph) if dyn else css
            bot = "\n".join(m.group(0) for m in BOT_BLOCK.finditer(probe))
            human = BOT_BLOCK.sub("", probe).strip()
            rec["bot_bytes"] = len(bot.encode())
            rec["human_bytes"] = len(human.encode())
            san_in.append({"id": rec["id"] + "|h", "css": human})
            if bot:
                san_in.append({"id": rec["id"] + "|b", "css": bot})
    with open(OUT / "calls.jsonl", "w") as f:
        for c in calls:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    with open(OUT / "sanitize-in.jsonl", "w") as f:
        for s in san_in:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    print(f"{len(rows)} 页，{len(calls)} 处调用，{len(san_in)} 段送清洗")


# ------------------------------------------------------------------ report

# 清洗报错 -> 原因标签；第二项是档位：A 机械改写，B 改站点配置后可搬，C 要重写
TIER = {
    "写了.mw-parser-output": "A",
    "根类没写html/body": "A",
    "语法错误": "A",
    ":root": "A",
    "-webkit-overflow-scrolling": "A",
    "-ms-overflow-style": "A",
    "overflow:-moz-scrollbars-none": "A",
    "url:media.prts.wiki": "B",
    "url:/images/ 相对路径": "B",
    "pointer-events": "B",
    "scrollbar-width": "B",
    "text-underline-offset": "B",
    "background-position-y": "B",
    "text-decoration 简写带粗细": "B",
}
TIER_NAME = {"A": "改几处即可搬", "B": "改站点配置后可搬", "C": "要重写"}


def err_snippet(css: str, e: list) -> str:
    lines = re.split(r"\r\n|\r|\n|\f", css)
    if e[1] < 1 or e[1] > len(lines):
        return ""
    off = sum(len(line) + 1 for line in lines[: e[1] - 1]) + e[2] - 1
    return css[off : off + 300]


def tags_for(css: str, errors: list) -> list[str]:
    tags = []
    for e in errors:
        code, s = e[0], err_snippet(css, e)
        if code == "unrecognized-property":
            m = re.match(r"\s*([-\w]+)", s)
            name = m.group(1) if m else "?"
            tags.append("CSS变量声明(--x:)" if name.startswith("--") else name)
        elif code == "bad-value-for-property":
            v = s.split(";")[0].split("}")[0]
            if "url(" in v:
                u = re.search(r"url\(\s*['\"]?([^'\")]*)", v).group(1)
                if u in ("red", ""):
                    tags.append("url:{{filepath}}/参数")
                elif re.match(r"(https?:)?//media\.prts\.wiki/", u):
                    tags.append("url:media.prts.wiki")
                elif re.match(r"/?images/", u):
                    tags.append("url:/images/ 相对路径")
                else:
                    tags.append(
                        "url:外站 "
                        + (re.match(r"(?:https?:)?//([^/]+)", u) or [None, u[:20]])[1]
                    )
            elif "var(" in v:
                tags.append(f"var()用在{e[3]}")
            elif re.search(r"\d(cqw|cqh|cqi|cqmin|svh|dvh|lvh)\b", v):
                tags.append("容器/视口新单位")
            elif e[3] == "overflow" and "-moz-scrollbars" in v:
                tags.append("overflow:-moz-scrollbars-none")
            elif e[3] == "text-decoration":
                tags.append("text-decoration 简写带粗细")
            elif e[3] in ("src", "font-family"):
                tags.append("@font-face 外链字体")
            else:
                tags.append(f"值不认:{e[3]}")
        elif code == "invalid-selector-list":
            sel = s.split("{")[0]
            hit = False
            for pat, tag in (
                (r":is\(", ":is()"),
                (r":has\(", ":has()"),
                (r":where\(", ":where()"),
                (r"\s[iIsS]\s*\]", "属性选择器带 i 标志"),
                (r"::-webkit-", "::-webkit-*"),
                (r"::-moz-", "::-moz-*"),
                (r":focus-within", ":focus-within"),
                (r":not\([^)]*[\s>+~]", ":not(复杂选择器)"),
                (r"^\s*,", "语法错误"),
            ):
                if re.search(pat, sel):
                    tags.append(tag)
                    hit = True
            if not hit:
                tags.append("选择器不认:" + re.sub(r"\s+", " ", sel)[:40])
        elif code == "unrecognized-rule":
            tags.append("@" + (re.match(r"@([-\w]+)", s) or [None, "?"])[1])
        elif (
            code.startswith("unexpected")
            or code.startswith("expected")
            or code.startswith("bad-")
        ):
            tags.append("语法错误")
        else:
            tags.append(code)
    return tags


def report() -> None:
    calls = [json.loads(line) for line in open(OUT / "calls.jsonl")]
    sin = {r["id"]: r["css"] for r in map(json.loads, open(OUT / "sanitize-in.jsonl"))}
    sout = {r["id"]: r for r in map(json.loads, open(OUT / "sanitize-out.jsonl"))}
    embed = collections.defaultdict(set)
    for r in map(json.loads, open(OUT / "embedded-pairs.jsonl")):
        embed[int(r["target"])].add(int(r["src"]))

    for c in calls:
        hid = c["id"] + "|h"
        human = sin.get(hid, "")
        errs = sout[hid]["errors"] if hid in sout else []
        tags = tags_for(human, errs)
        try:
            sels = selectors_of(human) if human else []
        except Exception:
            sels = []
        flags = sorted({f for s in sels for f in selector_flags(s)})
        tags += [
            f
            for f in flags
            if f in ("写了.mw-parser-output", "根类没写html/body", ":root")
        ]
        if c.get("unbalanced"):
            tags.append("语法错误")
        c["tags"] = sorted(set(tags))
        c["outside"] = "正文外" in flags
        c["outside_selectors"] = [s for s in sels if "正文外" in selector_flags(s)][:8]
        bid = c["id"] + "|b"
        c["bot_tags"] = (
            sorted(set(tags_for(sin[bid], sout[bid]["errors"]))) if bid in sout else []
        )

        if c.get("kind") == "无style参数" or "selector" in c["other_params"]:
            bucket = "无效调用"
        elif c["ns"] in (2, 3):
            bucket = "用户页"
        elif not human and c.get("bot_bytes"):
            bucket = "只有机器人暗色块"
        elif c["outside"]:
            bucket = "正文外"
        elif c["dynamic"]:
            bucket = "动态"
        elif not c["tags"]:
            bucket = "原样可搬"
        else:
            tiers = {TIER.get(t, "C") for t in c["tags"]}
            bucket = TIER_NAME["C" if "C" in tiers else "B" if "B" in tiers else "A"]
        c["bucket"] = bucket
        c["reach"] = sorted({c["page_id"]} | embed.get(c["page_id"], set()))

    with open(OUT / "calls-classified.jsonl", "w") as f:
        for c in calls:
            c2 = {k: v for k, v in c.items() if k not in ("css", "selectors", "reach")}
            c2["reach_n"] = len(c["reach"])
            f.write(json.dumps(c2, ensure_ascii=False) + "\n")

    order = [
        "原样可搬",
        "改几处即可搬",
        "改站点配置后可搬",
        "要重写",
        "动态",
        "正文外",
        "只有机器人暗色块",
        "无效调用",
        "用户页",
    ]
    out = []
    w = out.append
    pages = {c["page_id"] for c in calls}
    reach_all = set().union(*(set(c["reach"]) for c in calls))
    w("# 线上 `{{#widget:style}}` 摸底\n")
    w(
        f'直接调用 **{len(calls)} 处 / {len(pages)} 页**；算上嵌入（templatelinks），实际渲染出 `<style class="WidgetStyle">` 的页面 **{len(reach_all)}** 个。\n'
    )
    w("## 分档\n")
    w(
        "一处调用落一档（按表里顺序取第一个符合的）。「波及页」= 调用所在页 + 嵌入它的页，去重。\n"
    )
    w("| 档 | 处 | 页 | 波及页 | CSS 字节 |")
    w("| --- | ---: | ---: | ---: | ---: |")
    for b in order:
        cs = [c for c in calls if c["bucket"] == b]
        if not cs:
            continue
        reach = set().union(*(set(c["reach"]) for c in cs))
        w(
            f"| {b} | {len(cs)} | {len({c['page_id'] for c in cs})} | {len(reach)} | {sum(c.get('bytes', 0) for c in cs):,} |"
        )
    w("")
    w("## 卡在哪（手写部分，不含机器人暗色块）\n")
    w("| 原因 | 档 | 处 | 波及页 |")
    w("| --- | --- | ---: | ---: |")
    tagc = collections.defaultdict(list)
    for c in calls:
        if c["bucket"] in ("无效调用", "用户页"):
            continue
        for t in c["tags"]:
            tagc[t].append(c)
    for t, cs in sorted(
        tagc.items(),
        key=lambda kv: -len(set().union(*(set(c["reach"]) for c in kv[1]))),
    ):
        reach = set().union(*(set(c["reach"]) for c in cs))
        w(f"| {t} | {TIER.get(t, 'C')} | {len(cs)} | {len(reach)} |")
    w("")
    w("## 影响面最大的（波及 ≥ 5 页）\n")
    w("| 页面 | 处 | 波及页 | 档 | 原因 | 动态部分 |")
    w("| --- | ---: | ---: | --- | --- | --- |")
    by_page = collections.defaultdict(list)
    for c in calls:
        by_page[c["page_id"]].append(c)
    for cs in sorted(by_page.values(), key=lambda cs: -len(cs[0]["reach"])):
        if len(cs[0]["reach"]) < 5:
            break
        buckets = "、".join(b for b in order if any(c["bucket"] == b for c in cs))
        tags = "、".join(sorted({t for c in cs for t in c["tags"]})) or "—"
        dyn = (
            "、".join(
                sorted({f"{d['kind']}@{d['pos']}" for c in cs for d in c["dynamic"]})
            )
            or "—"
        )
        w(
            f"| {cs[0]['title']} | {len(cs)} | {len(cs[0]['reach'])} | {buckets} | {tags} | {dyn} |"
        )
    w("")
    w("## 动态\n")
    w("| 页面 | 波及页 | 动态部分 |")
    w("| --- | ---: | --- |")
    for c in sorted(
        (c for c in calls if c["bucket"] == "动态"), key=lambda c: -len(c["reach"])
    ):
        dyn = "<br>".join(
            f"`{d['src'][:60]}` · {d['kind']} · {d['pos']}" for d in c["dynamic"][:4]
        )
        if len(c["dynamic"]) > 4:
            dyn += f"<br>…共 {len(c['dynamic'])} 处"
        w(f"| {c['title']} | {len(c['reach'])} | {dyn.replace('|', '¦')} |")
    w("")
    w("## 正文外\n")
    for c in (c for c in calls if c["bucket"] == "正文外"):
        w(
            f"- {c['title']}（波及 {len(c['reach'])}）：`"
            + "`、`".join(c["outside_selectors"][:5])
            + "`"
        )
    w("")
    bots = [c for c in calls if c.get("bot_bytes")]
    w("## 机器人写的暗色块\n")
    btc = collections.Counter(t for c in bots for t in c["bot_tags"])
    w(
        f"{len(bots)} 处调用带 `theme:begin` / `theme-os:begin` 区块，共 {sum(c['bot_bytes'] for c in bots):,} 字节。清洗报错："
        + "、".join(f"{t} ×{n}" for t, n in btc.most_common())
        + "\n"
    )
    dup = collections.defaultdict(list)
    for c in calls:
        if c.get("hash") and c.get("bytes", 0) > 40:
            dup[c["hash"]].append(c)
    dups = [v for v in dup.values() if len({c["page_id"] for c in v}) > 1]
    w("## 同一段 CSS 复制到多页\n")
    for v in sorted(dups, key=lambda v: -len(v)):
        w(
            f"- {len(v)} 处、{v[0]['bytes']} 字节："
            + "、".join(sorted({c["title"] for c in v})[:8])
        )
    w("")
    w("## 无效调用\n")
    for c in (c for c in calls if c["bucket"] == "无效调用"):
        why = (
            "旧版 selector= 参数（2020-06 起微件只认 style=）"
            if "selector" in c["other_params"]
            else "没有 style= 参数"
        )
        w(f"- {c['title']}：{why}")
    w("")
    w("## 现成的 bug\n")
    for c in calls:
        if c.get("unbalanced"):
            w(
                f"- {c['title']}：CSS 花括号不配平（多半是结尾写成 `}}}}}}`，最后一个 `}}` 被吐进正文）"
            )
    (OUT / "scan.md").write_text("\n".join(out) + "\n")
    print((OUT / "scan.md").read_text()[:200])


if __name__ == "__main__":
    {"extract": extract, "report": report}[sys.argv[1]]()
