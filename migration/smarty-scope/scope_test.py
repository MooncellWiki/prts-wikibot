"""沙箱：Smarty scope="global" 按解析隔离的验证（只打本地沙箱 localhost:8080）。

微件:ScopeTest 用 Smarty 全局计数守住一段 <style> + <script>，每次调用另外输出一个 .st-call 标记。
5 个页面各调 3 次（第 5 页经模板嵌套调用），一次 purge 带 forcelinkupdate 全部解析（同一个 PHP 请求），
再逐页取页面 HTML 数：每页应该是 3 个 .st-call、1 个 style、1 份 script（stRuns 在一份脚本里出现两次）。
不加 post-config.smarty-scope.php 时第 2 页起 style / script 都是 0、计数接着上一页往下数。
第 5 页的两次 {{ScopeTest/tpl}} 参数相同，核心 PPTemplateFrame_Hash::cachedExpand 直接复用第一次的展开
（连微件的占位符一起），所以计数是 1、1、2、守住的那段出两次——与本改动无关，原样如此。

    WIKI_USERNAME=… WIKI_PASSWORD=… uv run python migration/smarty-scope/scope_test.py --setup
"""

import asyncio
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from wikibot.config import get_settings, load_config
from wikibot.wiki import Wiki

REPO = Path(__file__).resolve().parents[2]
WIDGET = (
    '<includeonly><!--{assign var=scopeTestCount value=($scopeTestCount|default:0)+1 scope="global"}-->'
    "<!--{if ($scopeTestCount)<2}--><style>.st-call{color:red}</style><script>window.stRuns=(window.stRuns||0)+1;</script><!--{/if}-->"
    '<span class="st-call" data-n="<!--{$scopeTestCount}-->"></span></includeonly>'
)
PAGES = {
    f"ScopeTest/{i}": "{{#widget:ScopeTest}}\n{{#widget:ScopeTest}}\n{{#widget:ScopeTest}}"
    for i in range(1, 5)
}
PAGES["ScopeTest/5"] = (
    "{{ScopeTest/tpl}}\n{{ScopeTest/tpl}}\n{{#invoke:ScopeTest|main}}"
)
EXTRA = {
    "模板:ScopeTest/tpl": "{{#widget:ScopeTest}}",
    "模块:ScopeTest": "local p = {}\nfunction p.main(frame) return frame:callParserFunction('#widget', 'ScopeTest') end\nreturn p",
}


def count(title):
    u = "http://localhost:8080/index.php?title=" + urllib.parse.quote(title)
    h = urllib.request.urlopen(u).read().decode()
    body = h[h.index('id="mw-content-text"') :]
    return (
        len(re.findall(r'class="st-call"', body)),
        len(re.findall(r"\.st-call\{color:red\}", body)),
        len(re.findall(r"window\.stRuns", body)),
        re.findall(r'data-n="(\d+)"', body),
    )


async def main(setup):
    cfg = load_config(REPO / "config.sandbox.toml")
    async with Wiki(cfg.api_url, cfg.user_agent, cfg.client) as wiki:
        await wiki.login(*get_settings().require_credentials())
        if setup:
            for t, c in {"微件:ScopeTest": WIDGET, **EXTRA, **PAGES}.items():
                await wiki.edit(t, c, "scope 试验", nocreate=False, bot=False)
        n = await wiki.purge(list(PAGES), forcelinkupdate=True)
        print("purged in one request:", n)
    for t in PAGES:
        calls, style, script, counters = count(t)
        print(f"{t} calls={calls} style={style} script={script} counters={counters}")


asyncio.run(main("--setup" in sys.argv))
