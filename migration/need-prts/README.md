# 需要我帮你PRTS么 去 jQuery（`need-prts`）

2026-11-08 · `微件:需要我帮你PRTS么` r191521（源文件 `微件_需要我帮你PRTS么.wiki`）· 脚本 `scripts/need_prts_apply.py`

状态：**已上线**（2026-11-08 16:05 UTC+8，BotCathPalug，r448706）。

## 问题

[需要我帮你PRTS么](https://prts.wiki/w/需要我帮你PRTS么)（仿 LMGTFY 的恶搞页，`{{#Widget:需要我帮你PRTS么}}` 唯一调用方）整页点不动：
输入问题按「搜索」不出分享地址，打开分享地址也不演示。控制台每次 `Uncaught ReferenceError: $ is not defined`（沙箱复现）。

## 原因

脚本整段写在 `(window.RLQ=window.RLQ||[]).push(function () { … $(document).ready(…) })` 里。RLQ 的**函数**形式在
startup 模块跑完、`mw` 就绪时就执行，不等任何模块；jQuery 是 ResourceLoader 的基础模块，这时多半还没加载
（`docs/微件jQuery依赖盘点.md` §7.1）。数组形式 `['jquery', fn]` 才会等。

## 改法

只换 `<script>`，HTML（OOUI 搜索框、`#instructions`、`#link`、`#arrow`）与 `<style>` 逐字不变。

- 纯 JS，`DOMContentLoaded` 挂交互。加载 OOUI 样式的 `mw.loader.load([...])` 要用 `mw`，单独留在 RLQ 函数里（这一句原来就能跑）。
- 行为照旧：「搜索」或回车生成 `<当前页>?<encodeURIComponent(问题)>` 并选中；「预览」跳过去；
  打开分享地址后 1 秒开始演示：箭头 2 秒移到输入框 → 逐字（200ms）输入 → 箭头 1 秒移到「搜索」→
  「这对你而言就是这么困难么？」→ 2 秒后跳 `特殊:搜索`。动画用 rAF + 与 jQuery 相同的 swing 缓动。
- 顺带：
  - 「复制」：原先只有 `data-clipboard-target`，等全站 ClipboardJS 来接，现在没人接（copyUrl 小工具只绑 `.copyUrl`）。
    改用 `navigator.clipboard.writeText`，不行退回 `execCommand('copy')`，成功后提示「地址已复制」。
  - 箭头位置：原先用 `#mw-content-text` 偏移再减 23px、手机上取 0 的经验值；现在按箭头的 `offsetParent` 换算目标中心点。
  - 地址解析：从第一个 `&` 起丢掉（原先只认 QQ 的 `&tdsourcetag`）；剩下的带 `=` 就不演示——分享地址经过
    `encodeURIComponent` 不会有裸 `=`，带 `=` 的是 `?useformat=mobile` 之类。`decodeURIComponent` 失败时用原文。
  - 回车判断加 `!e.isComposing`，输入法选字的回车不触发。
  - 最后一句用 `createElement('strong')`，脚本里不再有 `</strong>`。
  - 跳转用 `mw.config.get('wgScript')`，不写死 `https://prts.wiki/index.php`。

## 验证

本地沙箱：

- 旧版：`$ is not defined`，点「搜索」无反应。
- 新版 旧 Vector 1280px：回车生成地址并选中；「复制」→「地址已复制」；OOUI 三个模块 `ready`，按钮样式正常。
- 新版 演示（`?源石&tdsourcetag=…`）：四步文案依次出现；第一段动画结束时箭头尖在输入框中心 (525,471)，
  第二段在「搜索」按钮中心 (874,471)，像素级吻合；输入框为「源石」；最后跳到 `特殊:搜索&search=源石`。
- 新版 Minerva 412px（`?源石&useformat=mobile`）：同上，箭头尖依次落在 (178,374)、(367,374)，即输入框与按钮中心。
- `?useformat=mobile`：不演示。

## 上线记录

2026-11-08 16:05（UTC+8）：`微件:需要我帮你PRTS么` r448706（原 r191521），清 需要我帮你PRTS么 的解析缓存。

上线后复核：`prts.wiki` 旧 Vector 回车出地址、「复制」→「地址已复制」，无 `$ is not defined`；
`m.prts.wiki/w/需要我帮你PRTS么?源石` 演示四步，箭头尖依次落在输入框 (181,366)、按钮 (370,366) 中心，
最后经站点反爬验证（sisyphus.prts.wiki）跳到 `特殊:搜索&search=源石`。
