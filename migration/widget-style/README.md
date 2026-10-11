# `{{#widget:style}}` 搬进 TemplateStyles：七个大模板（`widget-style`）

2026-10-05 · `模板:敌方情报`、`敌人信息/levelcontent`、`道具信息`、`人员档案`、`模组`、`干员密录`、`敌方情报pro` 及其 `/styles.css`（人员档案没有） ·
脚本 `scripts/widget_style_apply.py`（写入）+ `scripts/widget_style_measure.mjs` / `scripts/widget_style_diff.py`（改前改后逐元素比对）+
`scripts/widget_style/scan.py`、`scripts/widget_style/ts_sanitize.php`（全站摸底）

状态：**沙箱已落地，线上未动**。

| 页面 | 沙箱修订 | 改动 |
| --- | --- | --- |
| `模板:敌方情报/styles.css` | 新建 r420898 | 原样搬来，删掉 `-webkit-overflow-scrolling:touch`；保护同模板（autoconfirmed） |
| `模板:敌方情报` | → r420944 | 调用换成 `<templatestyles src="敌方情报/styles.css" />` |
| `模板:敌人信息/levelcontent/styles.css` | → r420945 | 微件那段并到最前面 |
| `模板:敌人信息/levelcontent` | → r420946 | 删掉调用（开头已引入样式页） |
| `模板:道具信息/styles.css` / `模板:道具信息` | 新建 r420902 / → r420947 | 同敌方情报 |
| `模板:人员档案` | → r420955 | 删掉调用：唯一一条规则选不中任何元素，不建样式页（演练时建过的 `模板:人员档案/styles.css` 已删） |
| `模板:模组/styles.css` / `模板:模组` | → r420949 / → r420950 | 同 levelcontent（微件那段只在规则之间断了行） |
| `模板:干员密录/styles.css` / `模板:干员密录` | 新建 r420908 / → r420951 | 同敌方情报 |
| `模板:敌方情报pro/styles.css` / `模板:敌方情报pro` | 新建 r420910 / → r420952 | 同上 |

沙箱里这几页原来比线上旧，先用 `--sync-live` 同步成线上正文（r420886–r420891）再演练。

## 摸底（2026-10-05，线上库）

Widgets 扩展不写 templatelinks，「链入页面」查不到谁在用，只能扫正文：直接调用 **394 处 / 273 页**（主名字空间 213、模板 37、用户 20、其他 3），
算上嵌入线上 **7609 页**输出 `<style class="WidgetStyle">`。几乎全来自几个模板：敌方情报 3374、敌人信息/common2 1814、敌人信息/levelcontent 1813、
道具信息 1394、人员档案 442、模组 392、干员密录 335、敌方情报pro 175。这一步做的七个（除 common2）覆盖其中 7206 页。

用 TemplateStyles 自己的清洗器（css-sanitizer 6.2.1，与线上同版本；线上 TemplateStyles 配置是默认值）把每段过了一遍。
样式页有一条报错就拒存，所以每条都要先处理：

| 档 | 处 | 页 | 波及页 |
| ---: | ---: | ---: | ---: |
| 原样可搬 | 229 | 170 | 4076 |
| 改几处即可搬 | 21 | 20 | 3432 |
| 改站点配置后可搬 | 5 | 5 | 7 |
| 要重写 | 41 | 39 | 92 |
| 动态（CSS 里有参数 / 模板） | 13 | 13 | 1913 |
| 选正文外的元素 | 7 | 6 | 31 |
| 只有机器人写的暗色块 | 31 | 31 | 34 |
| 无效调用 | 43 | 17 | 17 |

TemplateStyles 不认的：`url()`（默认只放 upload.wikimedia.org）、`--x:` 声明、`var()` 用在颜色和 `calc()` 以外、`:is()` / `:has()` /
`:focus-within`、属性选择器的 ` i`、`::-webkit-scrollbar`、`@container`、嵌套、`pointer-events`、`scrollbar-width`、`text-underline-offset`。
另外它给每条选择器前面加 `.mw-parser-output `，自己写了这个前缀的会变成两层。

顺带发现：8 页的 CSS 结尾写成 `}}}`，最后一个 `}` 被吐进正文（`危机合约/浊燃作战` 等）；43 处还在用 2020-06 就失效的 `selector=` 参数。
逐页明细重跑 `scan.py`（见其文档字符串），出 `reports/widget-style/scan.md`。

## 改法

- 四个没有样式页的（敌方情报、道具信息、干员密录、敌方情报pro）：新建 `模板:X/styles.css`，内容是调用里的 CSS 原样（源文件 `模板_X_styles.css`），
  调用原地换成 `<templatestyles>`。
- `模组`、`敌人信息/levelcontent` 已有样式页，且 `<templatestyles>` 在 `<includeonly>` 开头、不带条件：CSS（源文件 `*_styles.prepend.css`）
  并到样式页**最前面**，删掉调用。原来微件的规则比样式页的低一级特异性，放前面，两边冲突时仍是样式页的赢。
- `人员档案`：微件里只有 `span#Clerk-Files a.image img{transform:rotate(270deg)}`，线上桌面版、移动版都选不中任何元素
  （MediaWiki 新的图片结构没有 `a.image`，是 `span[typeof=mw:File] > a.mw-file-description > img`），改前就没生效。核对内容后整段删掉调用，不建样式页。
- `敌方情报` 删掉 `-webkit-overflow-scrolling:touch`：TemplateStyles 不认，iOS 13 起本来就无效。
- 新样式页的保护跟模板一致（七个里只有 `模板:敌方情报` 有保护：编辑 / 移动 autoconfirmed）。

脚本先比对调用里的 CSS 与源文件（忽略空白），对不上就停；先写样式页再改模板；幂等。写入前 6 份样式页全文都过了清洗器，零报错。

## 验证

`widget_style_measure.mjs` 记下正文里每个元素的位置、尺寸和 29 个计算样式（这七段写到的属性 + 盒模型），改前改后各量一次，
`widget_style_diff.py` 按元素序列对齐比对。样本 11 页，每个模板两页：0-1 坍塌、4-9 彻入骨髓（敌方情报）、DM-8 离散/敌方情报pro、
源石虫、猎狗（levelcontent）、至纯源石、龙门币（道具信息）、夜刀、黑角（人员档案 + 干员密录）、夜烟、杰西卡（模组 + 前两个）。
每页 × 皮肤 / 宽度 × 浅色 / 暗色。

- 沙箱：Arknights 1280 / 390、Vector 2022 1280、旧版 Vector 1280。改前量两遍，66 组完全一致，测量本身没有噪声。
- Minerva：沙箱没装（`useskin=minerva` 回落到默认皮肤），在线上 m.prts.wiki **只读模拟**：同一次加载里先量「前」，
  把页面上这七段 WidgetStyle 换成清洗后的 CSS（人员档案那段直接去掉）再量「后」——只装着样式的 `<p>` 一起去掉，新建样式页的放原位置，
  并入已有样式页的直接加到那个 `<style>` 开头（插新元素会扰乱 `:nth-child` 一类选择器），同页重复的只留第一份；关掉过渡动画（否则切主题后颜色拍在半路）。

页高变化（浅色 / 暗色相同）：

| 页面 | Arknights 1280 | Arknights 390 | Vector 2022 | 旧版 Vector | Minerva 390 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0-1 坍塌 / 4-9 彻入骨髓 | 0 | 0 | 0 | 0 | −6 / −7 |
| DM-8 离散/敌方情报pro | 0 | 0 | 0 | 0 | −13 |
| 源石虫 / 猎狗 | 0 | 0 | −17 | 0 | −32 |
| 至纯源石 | 0 | 0 | 0 | −14 | −7 |
| 龙门币 | **+34** | **+141** | 0 | 0 | −6 |
| 夜刀 / 黑角 | 0 | 0 | −8 | 0 | −16 |
| 夜烟 / 杰西卡 | −6 | −6 | −13 / −12 | 0 | −29 / −30 |

除龙门币外，变化全是**微件那层空 `<p>` 没了**：微件的输出总被包进 `<p>`，TemplateStyles 的 `<style>` 在行首不包；
空段落的外边距在 Vector 2022 / Minerva 下比相邻元素大，去掉后下面的表格 / 卡片上移 4–16px。计算样式没有变化。

**龙门币（`.itemInfo li`）**：「固定掉落」的关卡列表是 `.hlist`。原规则 `.itemInfo li{display:inline-block;margin-left:5px;…}`（0,1,1）
在 Arknights 下一直被皮肤的 `.mw-parser-output .hlist li{display:inline}`（0,2,1）压着，没生效过；加了前缀后同级、样式在后，生效了：
关卡名不再从中间折行（如「16-8 无处可寻」），代价是这块高了 34px（1280）/ 141px（390）。旧版 Vector、Minerva 下这条原本就生效，
改后 Arknights 与它们一致；Vector 2022 下被 `body.skin-vector-2022 .hlist li`（0,2,2）压着，前后都不生效。Minerva 另有下外边距 0 → 1px。
截图：`reports/widget-style/shots/龙门币-{1280,390}-{before,after}.png`。保留，没做回退。

人员档案起初也是搬进样式页（r420904 / r420948），改成直接删调用后重量了嵌着它的 4 页（夜刀、黑角、夜烟、杰西卡）：
与搬进样式页的版本逐元素完全一致（Arknights 1280 / 390、Vector 2022 × 浅 / 暗，24/24），对改前的差异与上表相同；旧版 Vector、Minerva 同。

第一轮沙箱比对被另一个会话同时改 `模板:Pathnav2`（r420893–r420916）污染了面包屑，作废；还原到改前重量，前后两个窗口里都没有别人的编辑。

## 上线

```bash
uv run python scripts/widget_style_apply.py --dry-run   # 看 diff
uv run python scripts/widget_style_apply.py
```

模板改完后 7000 多页靠 htmlCacheUpdate 任务陆续重新解析；要快可以对单个模板跑 `scripts/purge_embeddedin.py`。主域匿名页面另受 CDN 缓存（最多 5 h）。
过渡期一页要么是旧模板（微件）要么是新模板（样式页），不会两样都缺。

## 没做的

- `敌方情报pro` 的 `a.mw-collapsible-text{color:#FFF}` 管的是整页所有折叠按钮，原样搬了。
- `敌人信息/common2`（1814 页）的 CSS 由 `{{#switch}}` + `{{filepath:}}` 拼出，要先改成修饰类，图片还要放开 `$wgTemplateStylesAllowedUrls`，留到下一步。
