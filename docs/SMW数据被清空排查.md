# SMW 语义数据被清空排查（首页亮点干员「和弦」没有星级）

状态：**根因已查明，已知受影响页面全部修好；配置还没改，按 §5 选方案。首页卡片改读 Cargo 的草稿在本地，未上线（§5.5）**（2026-10-20）

> 数据源：线上 `jiaxing`（只读：生产库 SMW 表与 binlog 10-13 ~ 10-20、Loki 里 `prts-caddy-1` 的访问日志、
> `prts.runJob` 的 journal、pod 内 `maintenance/run.php eval` 只读取 memcached）· 本地 `mw`（MW 1.43、SMW 7.3.0、Cargo 源码）· API
>
> 时间一律 CST（binlog、journal 都是 CST）；MW 里存的 `page_touched` 之类是 UTC，比 CST 慢 8 小时。

## 0. 结论

| 问题 | 答案 |
| --- | --- |
| 现象 | 首页「亮点干员 · 凭证兑换」的和弦卡片没有星级和职业图标、底色发灰。和弦页源码里 `\|稀有度=4` 都在，但 SMW 里这一页**一个属性都没有**，连分类都没有 |
| 根因 | SMW 的「清缓存后自动刷新」：`WikiPage::doPurge()` 时 SMW 在 memcached 里留一个标记（不过期），**之后第一次网页端、以这一页为标题的解析**，不管解析的是不是整页，都把自己的语义数据当整页数据**强制写入**。下一次解析如果只是一个片段，这一页的 SMW 数据就整个被片段的数据替换 |
| 片段解析从哪来 | 外部爬虫 / LLM 工具按章节读页面（`action=parse&page=X&section=N`，`deepseek-harness`、一个 `curl` 脚本）；编辑者的脚本「编辑 → 清缓存 → 解析章节」；**打开编辑页**（`MediaWiki:Edittools` 以该页标题解析）；本仓库的 `wikibot.parse(text, title)` 同理 |
| 为什么集中在干员页 | ① BotPtilopsis 保存「后勤技能一览/store」时，Cargo 反向链接一次清掉约 600 个页面的缓存，所有干员页同时带上标记；② 干员页都有编辑保护，**SMW 7.0 起**有编辑保护的页面任何解析都满足写入条件，空解析也行。PRTS 是 09-27 从 6.0.1 升到 7.3.0 的 |
| 影响 | binlog 只留 7 天（10-13 起），这段时间里查到 16 页出现过大批删除、没有写回：7 页 10-20 手动修复；其余 9 页现在数据完整，其中 7 页是后来的整页浏览写回的，2 页没核对来源。修复后主命名空间已没有「SMW 分类比 MW 分类少」的页面 |
| 现在还有风险吗 | 有。机制没变，下次保存 `/store`（BotPtilopsis 每次更新数据都会）又会给约 600 页打上标记，章节爬虫还在跑 |
| 建议 | **方案 A**：prts 的 `post-config.php` 加一行 `$smwgAutoRefreshOnPurge = false;`，再在 `MediaWiki:Common.js` 让「刷新」按钮带上 `forcelinkupdate`。不重建镜像，删掉这一行就回滚。方案 B 是给 SMW 打补丁（§5.2） |
| 全换 Cargo / 重新搭？ | 重新搭没用，代码一样。全换 Cargo 能绕开这个问题，但要动 1,096 个属性、260 多个模板，还会带来新问题；方案 A 关掉以后 SMW 在这一点上已经和 Cargo 一样。不建议为这个问题迁移（§5.4）。首页卡片已经单独改读 Cargo，草稿在本地（§5.5） |

## 1. 现象与初步排查

`模板:首页/亮点干员卡` 的星级和职业图标靠 `{{#show:{{{1}}}|?稀有度}}`、`?职业` 从 SMW 实时取，取不到就不输出（给刚建页、还没进 SMW 的干员留的退路），
`data-rarity` 为空，底色就成了灰的。和弦出现在「凭证兑换」里，是因为当前常驻标准寻访的 `商店兑换干员` 写的是「斥罪, 和弦」，这个 `#ask` 不经过 `[[分类:干员]]`。

`[[和弦]]|?稀有度|?职业|?分类` 全是空的；同一卡池的斥罪完整。MW 的「分类:干员」有 463 页，SMW 里有稀有度的只有 458 页，
缺的是 **Mon3tr、佩佩、和弦、妮芙、谜图**。这几页单独解析没有报错，也没超限。

10-20 08:48 用 `action=purge&forcelinkupdate=1` 重刷了这 5 页，SMW 数据都回来了，再清了首页缓存，卡片正常。

## 2. 机制（SMW 7.3.0）

### 2.1 写标记：`ArticlePurge`

`extensions/SemanticMediaWiki/src/MediaWiki/Hooks/ArticlePurge.php`：

```php
public function onArticlePurge( $wikiPage ) {
	$articleID = $wikiPage->getTitle()->getArticleID();
	if ( $articleID > 0 ) {
		$this->cache->set(
			smwfCacheKey( self::CACHE_NAMESPACE, $articleID ),   // 'smw:arc'
			$this->settings->get( 'smwgAutoRefreshOnPurge' )      // 默认 true
		);
	}
	…
```

键是 `<wikiid>:smw:arc:md5(page_id)`，存在 SMW 的 ObjectCache（线上是 `MemcachedPeclBagOStuff`），**没有 TTL**，被下一次解析消费之前一直在。

调 `doPurge()` 的地方（`ArticlePurge` 只由它触发）：

| 来源 | 说明 |
| --- | --- |
| `action=purge`（页面上的「刷新」、API） | 人手或脚本清缓存 |
| Cargo `CargoBackLinks::purgePagesThatQueryThisPage()` | 保存一个页面时，把「Cargo 查询结果里含这个页面」的所有页面逐个 `doPurge()`。**所有干员页都有一条 `cargo_backlinks` 指向「后勤技能一览/store」** |
| SMW `ParserCachePurgeJob` | 在 CLI 里跑，紧接着自己重新解析，标记在 CLI 里被删掉，不会留下 |
| `SpecialUpload`、`maintenance/purgePage.php` | 上传文件；每小时的 `prts.purge` 定时任务清 `首页` 和 4 个 `MediaWiki:` 页面 |

### 2.2 消费标记：`ParserAfterTidy`

`src/MediaWiki/Hooks/ParserAfterTidy.php`，每次解析结束都会走：

1. `canPerformUpdate()`：命名空间启用了语义、不是特殊页、**不是界面消息解析**（`getInterfaceMessage()`），并且满足下面任一条：
   解析结果里有分类 / 媒体链接 / 显示标题 / 语义数据 / defaultsort，**或者页面有编辑保护**（`isProtected( $title, 'edit' )`）。
2. `performUpdate()`：只要这次解析跑过 `InTextAnnotationParser`（任何内容解析都会），就进 `checkPurgeRequest()`。
3. `checkPurgeRequest()`：标记存在就删掉；**CLI 里到此为止**；网页端则 `OPT_FORCED_UPDATE` + `updateStore( true )`，
   把**这次解析**得到的 SemanticData 作为整页数据写进库。

整个过程不检查「这次解析是不是整页、是不是当前版本」。

### 2.3 哪些解析是「片段」

| 请求 | 实际解析的内容 | Parser 的修订号 |
| --- | --- | --- |
| 浏览页面 / 清缓存后浏览 / `forcelinkupdate` | 整页 | 最新修订 ✅ |
| `api.php?action=parse&page=X&section=N` | 只有第 N 节（`ApiParse::getParsedContent` 取节，`$rev = null`） | null |
| `api.php?action=parse&title=X&text=…` | 任意片段（本仓库 `wikibot/wiki.py` 的 `Wiki.parse()` 就是这个） | null |
| `index.php?title=X&action=edit` | `MediaWiki:Edittools`：`EditPage.php:3734` 用 `msg('edittools')->inContentLanguage()->parse()`，`inContentLanguage()` 把它变成非界面消息，标题取 `$wgTitle` = X | null |
| 编辑预览、章节预览 | 编辑框里的内容（这次没观察到） | null |

### 2.4 SMW 7.0 让干员页更容易中招

SMW 7.0.0 发布说明：修掉了 `ParserAfterTidy` 里 `'edit '` 多一个空格的笔误，此前编辑保护检查一页都匹配不上，
修好后「edit-protected pages once again trigger continued post-parse processing」。
干员页都是 `edit=autoconfirmed`，所以从 7.0 起，**对干员页的任何解析，哪怕一个分类、一个属性都没有，都会消费标记并写库**，
打开编辑页就能把整页清空（Mon3tr 就是这样）。mw 仓库 `1349f4691eb`（09-27）把 SMW 从 6.0.1 升到 7.3.0。

同一个文件里已经有一段 #5923 的防护（DPL、TabberNeue 这类克隆解析器再进 `Parser::parse()` 时，内层解析不消费标记），
说明上游知道「局部 ParserOutput 消费标记」这一类问题，但只处理了嵌套解析。

## 3. 证据

binlog 是 ROW 格式、FULL 行镜像，能精确看到每个事务删了哪些行、由哪个连接（thread）做的；再用时间去 Loki 里对访问日志。
排查方法和脚本见附录。

### 3.1 10-16：干员页

| 时间 | 事件 | 来源 |
| --- | --- | --- |
| 16:36:04 | BotPtilopsis 保存「后勤技能一览/store」（rev 441333，198 KB） | recentchanges |
| 16:36:06–21 | Cargo 重存 `building_skill2` 720 行 | binlog thread 30846151 |
| 16:36:28–29 | **同一个保存请求**逐页 `UPDATE page`（`doPurge`）**609 页**，所有干员页都在里面 | binlog thread 30846094，也就是插入修订的那个连接 |
| 16:37:12–34 | 又一轮，**585 页** | binlog thread 30848082 |
| 16:37:07 | `deepseek-harness` 并发 5 个 `section=2`：电弧、信仰搅拌机、珊比、望、机械师 → 5 页各删 135–142 行 | Loki + binlog |
| 16:39:08 | `deepseek-harness` `section=1` 安洁莉娜 → 只剩信息框那一节的数据（8 个分类剩 4 个） | 同上 |
| 16:47:17 | 雷狼龙S空爆被清空 | binlog（触发请求没有逐一核对） |
| 17:04:35 | `curl/8.5.0` 逐页 `section=10`：逻各斯 → 17:04:36 清空 | 同上 |
| 17:04:58 | `curl` 谜图 `section=10` → **17:04:59 清空** | 同上 |
| 17:05:51 | `curl` 和弦 `section=10` → **17:05:52 清空** | 同上 |
| 17:16:08 | 一位手机用户打开 `index.php?title=Mon3tr&action=edit` → **17:16:09 清空**（主体删 139 行，连分类在内一行不剩） | 同上 |
| 17:44:25 | `deepseek-harness` 妮芙 `section=7` → 同一秒清空 | 同上 |
| 17:45:26 | `deepseek-harness` 佩佩 `section=7` → 同一秒清空 | 同上 |

几点旁证：

- 同一个 `curl` 也解析了芬、安比尔、玫兰莎、克洛丝、清流的第 10 节，这几页没事，它们的标记在那之前已经被正常浏览用掉了。
  谜图 17:05:17 又被解析了一次第 11 节，也没事，标记已经被第 10 节那次用掉了。
- 清空事务的提交时间都落在请求返回后 0.1 s 左右，符合 MW 返回响应之后才跑的延迟更新。
- 同一时段 CLI 的 `runJobs.php`（每分钟一次，`prts.runJob` journal）没有跑过这些页面，排除了任务队列。
- 这几页 10-16 当天的 `page_touched` 就是 SMW 清空时顺手写的，不是 htmlCacheUpdate。

### 3.2 10-20：沉沦者的黑流树海

FireflySentinel 的脚本（UA `prts-scripts/1.0 direct-mediawiki-api`）：

| 时间 | 请求 |
| --- | --- |
| 04:50:17 | 读第 7 节源码 |
| 04:50:18 | POST 编辑（6.2 s，thread 37671143，SMW 只更新了修改时间，数据完整） |
| 04:50:25 | POST，响应 156 B：从顺序和大小**推断**是 `action=purge`（POST 正文没进日志） |
| 04:50:26.083 | `action=parse&page=沉沦者的黑流树海&section=7&prop=text`，0.337 s |
| 04:50:26.52 | thread 37671213 提交：删 5 条文本、4 条时间、5 个分类、2 个查询，2 个查询子对象标成 `:smw-delete`，一行没写 |

## 4. 影响范围与修复情况

binlog 只能追到 10-13。用附录 A.3 的扫描把这 7 天里「SMW 属性表大量删除、几乎没写回」的事务全找出来，落到页面级主体是 25 个，逐个核对现状：

| 页面 | 清空时间 | 触发 | 现状 |
| --- | --- | --- | --- |
| 谜图、和弦、Mon3tr、妮芙、佩佩 | 10-16 | 见 §3.1 | 10-20 08:48 `forcelinkupdate` 修复 |
| 安洁莉娜 | 10-16 16:39 | `deepseek-harness` `section=1` | 10-20 09:08 修复（148 行，分类 8/8） |
| 沉沦者的黑流树海 | 10-20 04:50 | 编辑者脚本 | 10-20 09:08 修复（17 行，分类 5/5） |
| 信仰搅拌机、望、机械师、珊比、电弧、雷狼龙S空爆、逻各斯 | 10-16 | 见 §3.1 | 自然恢复：16:37:34 第二轮清缓存又打了标记，之后的整页浏览把数据写了回去 |
| 罗德岛基建/制造站、卡池一览/寻访概率提升 | 10-15、10-19 | 没有核对（分别删了 20、10 行） | 现在数据量正常 |
| 其余 9 个 | — | — | 现在的行数不少于当时被删的一半，没逐个看来源，多半是编辑时正常删了属性 |

同一时间段还有 5 页（丰川祥子、予愿安洁莉娜、可露希尔、结城理、玛露西尔）被 `deepseek-harness` 解析过第 1 节，扫描阈值没抓到；单独核对过，现在也都完整。

两点说明：

- **半清空不容易看出来。** 安洁莉娜被清了一半以后，星级、职业都在，首页看不出问题，但 `[[分类:拥有专属模组的干员]]` 之类的查询会少它一个。
- **10-13 以前的情况查不到。** 只能用分类数比对（附录 A.1）兜底：10-20 修完后，主命名空间没有「SMW 分类比 MW 分类少」的页面。

10-20 09:10 用附录 A.2 查了一遍 memcached，还没被消费的标记只有 8 个：4 个文件页（编辑者脚本上传的图）和
`MediaWiki:MFSidebar` / `MenuSidebar` / `Sitenotice` / `Sitenotice_mobile`（每小时定时清缓存的那几页，MediaWiki 命名空间没开语义，标记永远不会被用掉，也不会出事）。

## 5. 怎么改

### 5.1 方案 A（推荐）：关掉 `$smwgAutoRefreshOnPurge`

**改哪里**：`/home/prts/etc/post-config.php`（宿主机 hostPath 挂进 pod 的 `/srv/etc`，不在 git 里，不用重建镜像），末尾加：

```php
# 清缓存不再让「下一次解析」强制改写 SMW 数据：章节解析、打开编辑页这类片段解析
# 会把整页语义数据换成片段的数据。SMW 照常由编辑、refreshLinks 任务、purge&forcelinkupdate 更新。
# 见 prts-skin-migration/docs/SMW数据被清空排查.md
$smwgAutoRefreshOnPurge = false;
```

照那个目录的惯例先备份：`cp post-config.php post-config.php.bak-<日期>-smw-autorefresh`。
fgo / mooncell 也装了 SMW，机制一样，但这次没查它们。如果要三站一起改，就写进 mw 镜像的 `LocalSettings.php`，要重建镜像、走 ArgoCD。

**改了之后**：

| 操作 | 现在 | 改后 |
| --- | --- | --- |
| 普通清缓存（页面上的「刷新」、API `action=purge`、Cargo 反向链接、`purgePage.php`） | 清解析缓存，并让下一次解析强制改写 SMW | **只清解析缓存** |
| `purge&forcelinkupdate=1` | LinksUpdate → SMW `LinksUpdateComplete` 写库 | 不变 |
| 编辑、refreshLinks 任务 | 同上 | 不变 |
| SMW 依赖查询过期时的自动刷新（`PostProcHandler` 的 `.page-purge`） | 自带 `data-forcelinkupdate` | 不变 |
| `ParserCachePurgeJob` | CLI 里本来就不写 | 不变 |

**代价**：SMW 在每页「更多」菜单里加的「刷新」（`#ca-purge`，模块 `ext.smw.purge`）发的是普通 `action=purge`，
改后它只清解析缓存，不再刷 SMW 数据。补救：`ext.smw.util.purge.js` 点击时读的是链接上的 `data-forcelinkupdate`，
在 `MediaWiki:Common.js` 加一行就能让它走 LinksUpdate：

```js
$( function () {
	$( '#ca-purge a' ).attr( 'data-forcelinkupdate', '1' );
} );
```

Arknights 皮肤用核心的 portlet 数据渲染，菜单项 id 应当还是 `ca-purge`，没在登录状态下实测过，上线前确认一下。
`forcelinkupdate` 受 `linkpurge` 限速，正常点按钮碰不到。

**改之前留下的标记**：改后 `ArticlePurge` 写进去的是 `false`，不再触发；改之前写的 `true` 仍会被消费一次。
现在只有上面那 8 个，都不会出事。但如果改配置前 `/store` 又被保存一次，会再多出约 600 个，所以上线后用 A.2 再查一遍，
有残留的话用 A.2 末尾的删除版清掉。

**验证**：

1. A.2 查一个刚清过缓存的测试页，标记值应为 `false`。
2. 在用户页建一个测试页，分两节，第 1 节放分类，第 2 节放 `{{#set:…}}`。依次执行：清缓存 → `action=parse&page=…&section=2`，
   确认 SMW 数据还在。改配置前做同样的步骤应当能复现被清空（想先确认机制的话可以做）。

**回滚**：删掉那一行，60 秒内生效。

### 5.2 方案 B：给 SMW 打补丁（保留「清缓存就刷新 SMW」）

在 `ParserAfterTidy::checkPurgeRequest()` 消费标记之前，只接受**当前版本的整页解析**，其它解析不删标记，留给下一次整页解析：

```php
$key = smwfCacheKey( ArticlePurge::CACHE_NAMESPACE, $title->getArticleID() );

if ( $this->cache->get( $key ) ) {
	// 章节解析、text+title 解析、编辑页的 Edittools、预览都没有修订号，不能拿它们的数据当整页写库
	$revId = $parser->getRevisionId();
	if ( $revId === null || $revId !== $title->getLatestRevID() ) {
		return null;
	}
	$this->cache->delete( $key );
	…
```

- 能挡住：§2.3 表里所有修订号为 null 的情况，也就是这次看到的全部来源。
- 挡不住：`action=parse&oldid=<最新修订号>&section=N`（指定了修订号再取一节）。
- 维护成本：SMW 是 composer 装的（`composer.local.json` 的 `mediawiki/semantic-media-wiki: ~7.3.0`）。
  要照 `edwardspec/mediawiki-aws-s3` 的做法（`package` 仓库指向 MooncellWiki fork 的 zip，版本号 `0.13.1-p1`）
  维护一个 `7.3.0-p1`，以后每次升级 SMW 都要重新核对。补丁没有写测试，也没有实测。
- 可以顺手给上游提一个 issue，#5923 只处理了嵌套解析。

### 5.3 不推荐单独用的做法

| 做法 | 为什么不够 |
| --- | --- |
| `$wgCargoIgnoreBacklinks = true` | 不再一次清 600 页，但干员页上 Cargo 查出来的后勤技能，在 `/store` 更新后就不会刷新了；章节解析 + 手动清缓存照样会出事 |
| 给标记加 TTL | 只是缩短窗口；章节爬虫 0.1 秒就能赶上 |
| 只改本仓库 `wikibot.parse()` 的标题 | 只管得了我们自己。方案 A、B 任一上线后它本来就不会出事 |

### 5.4 全换 Cargo，或者重新搭一套 SMW + Cargo？

**重新搭没用。** 问题出在 SMW 7.3 的代码路径（§2），不是数据坏了，也不是装坏了。新装的 SMW 照样会在「清缓存 + 片段解析」之后把整页数据换掉。
坏掉的数据已经修好，重建没有可修的东西。

**全换 Cargo 能绕开这个问题。** Cargo 只在三种情况下写库，每次都是整页重新解析保存的那个版本：

- 页面保存：`CargoHooks::onPageSaveComplete`，先删本页的行，再整页解析；
- 「重建数据」：`CargoPopulateTableJob`；
- ApprovedRevs 审核。

`#cargo_store` 会检查 `CargoStore::$settings['origin']`，没设就不写，所以浏览、清缓存、API 解析、打开编辑页都碰不到 Cargo 的数据。

**但规模很大**（10-20 生产库）：

| 项 | 数量 |
| --- | ---: |
| 有使用的 SMW 自定义属性 | 1,096 |
| 用 `#ask` / `#show` 的模板 | 142 |
| 写 SMW 注释（`#set` / `#subobject` / `[[x::y]]`）的模板 | 120 |
| Lua 模块：查询 / 写注释 | 2 / 10 |
| 含查询的主命名空间页面（几乎都经由模板） | 9,179 |
| 正文里直接写 `#ask`·`#show` / `#set`·`#subobject` 的页面 | 93 / 232 |
| SMW 子对象 | 11,680 |
| 现有 Cargo | 13 张表、6,576 页；14 个模板写、18 个模板查 |

用到的结果格式有 ul、template、plainlist、count、list、array、table；分类查询、属性链、子对象查询都要改写成 Cargo 的 join。

**换过去以后的新问题：**

- **模板改了 Cargo 不会自动跟上。** refreshLinks 不写 Cargo，只能对整张表「重建数据」。PRTS 大部分数据经模板写入（CharinfoV2 之类），现在 SMW 靠 refreshLinks 自动跟上。
- **查询结果的新鲜度靠 Cargo 反向链接清缓存**，也就是这次一次清 600 页的那个机制。
- **Cargo 也会丢数据，只是方式不同。** 保存时先删本页的行再写回。「后勤技能一览/store」那次保存从提交到清完缓存约 25 秒，
  删 720 行后逐行写回（720 个事务）；这一页 10-09 的历史里有「修复Cargo存储」「真实编辑触发Cargo重存」。
  请求超时会不会把它截在半路，没有核实。

**结论：** 这个问题用 §5.1 一行配置就能关掉。关掉以后 SMW 也只在整页解析时写库（编辑、refreshLinks、`forcelinkupdate`），
在这一点上和 Cargo 一样。不值得为它做全量迁移。以后真要迁（查询性能、表格型数据），按数据域一块一块迁。

### 5.5 首页卡片改读 Cargo（草稿，未上线）

把 `模板:首页/亮点干员卡/sandbox` 的星级和职业改成从 Cargo 的 `chara` 表取，以后 SMW 再出问题，首页卡片也不受影响。
只改了本仓库的 `migration/mainpage/templates/模板_首页_亮点干员卡_sandbox.wiki`，没有推到 wiki。
改之前这个文件和线上的 sandbox、正式模板逐字相同（去掉名字栏那次改动已经上线，只是没提交），所以本地的差异 = 已上线未提交的那部分 + 这次的 Cargo 改动。

- **数据**：`chara` 有 463 行，`rarity` 和 SMW 的 `稀有度` 一样从 0 算，`profession` 和 `职业` 取值相同。10-20 全量比对，0 处不同。
  SMW 被清空期间 Cargo 不受影响（和弦在 Cargo 里一直是 4 / 术师）。
- **写法**：两次 `#cargo_query`（`format=list|no html|default=`）存进 `#vardefine`，其余结构不动。
  - 按 `_pageName` 匹配，不用 `cn`：「暮落」和「暮落(集成战略)」的 `cn` 相同。
  - 不写 `limit`：结果条数等于 `limit` 时，Cargo 会在后面追加「更多结果」链接。
  - `default=` 必须写，否则查不到时会输出「没有结果」。
  - `no html` 必须写，否则结果是 strip marker，`#expr` 算不了。
- **验证**：在一个不存在的标题下（文章 ID 为 0，不会碰到任何页面的标记）把新旧两版各渲染一遍。7 种情况的 HTML 逐字节相同：
  普通卡、暮落两条、模组卡（`elite=2`、`&#35;` 锚点、名字带「·」）、时装卡、中坚角标、不存在的干员。
  20 张卡的解析 CPU：新版 0.16 s，旧版（`#show`）0.34–0.44 s。
- **副作用**：首页会对查到的干员页记 `cargo_backlinks`，以后这些干员页保存时，Cargo 会清首页的缓存。首页本来每小时就清一次，不增加风险。
- **不在范围内**：卡片名单本身（今天生日、近期新增、凭证兑换）还是 SMW 的 `#ask`，这里没动。
- **上线**：先推 sandbox 组，看 `首页/sandbox`；再推正式组，清首页缓存。

## 6. 巡检与修复

- **发现**：A.1 的分类数比对（只看 `SMW 分类 < MW 分类`），或者照附录跑一遍 binlog 扫描。
- **修复**：对页面 `action=purge&forcelinkupdate=1`（`wikibot.Wiki.purge(titles, forcelinkupdate=True)`）。
  这样走的是 LinksUpdate，同一个请求里就做整页解析，`doPurge` 留下的标记也会被这次整页解析用掉，不会留尾巴。之后再清一下引用它的页面（比如首页）。
- **修完以后，查询结果最长还会旧 24 小时。** `$smwgQueryResultCacheLifetime = 86400`，查询结果在 memcached 里缓存 24 小时；
  页面被清空时从结果里「掉出去」，修好写回以后，这条缓存不会因此失效。
  10-20 修完 5 个干员之后，`[[分类:干员]]|limit=500` 仍然只返回 458 个，改成 `limit=499`（换一个缓存键）就是 463 个。
  wiki 上用到这类查询的页面清一次缓存就好（`$smwgQueryResultCacheRefreshOnPurge` 默认开着，清缓存会让这一页的查询结果缓存失效，方案 A 不影响它）；
  外部通过 API 查的，最多等 24 小时。
- 需要的话可以把 A.1 做成定时任务。

## 7. 顺带发现，还没处理

- 主命名空间有 104 页（多数是敌人页、关卡页）**SMW 的分类比 MW 多**，例如 战术防御者 MW 4 个、SMW 5 个。看起来是分类删掉以后 SMW 没跟着删，和这次不是一回事。
- 能天使在 `smw_object_ids` 里有两条「同命名空间、同标题、无子对象」的记录，其中一条 `smw_touched` 是 1970 年、挂着 4 行数据。
- 本地 `mw` 仓库的 `LocalSettings.php` 和线上镜像里的不一致：线上多了 `$wgRequestTimeLimit = 25` 那一段，本地多了 VisualEditor 的注释。改 `LocalSettings.php` 之前先对齐。

## 附录：查询与脚本

库名 `ak`，表前缀 `ak`。宿主机上 `mysql` 直接能连，以下都是只读操作。

### A.1 SMW 分类比 MW 少的页面

```sql
select p.page_title, c.n_cl, coalesce(s.n_inst, 0) n_inst, o.smw_touched
from akpage p
join (select cl_from, count(*) n_cl from akcategorylinks group by cl_from) c on c.cl_from = p.page_id
left join aksmw_object_ids o on o.smw_namespace = p.page_namespace and o.smw_title = p.page_title
                             and o.smw_iw = '' and o.smw_subobject = ''
left join (select s_id, count(*) n_inst from aksmw_fpt_inst group by s_id) s on s.s_id = o.smw_id
where p.page_namespace = 0 and p.page_is_redirect = 0 and coalesce(s.n_inst, 0) < c.n_cl
order by o.smw_touched desc;
```

分类页（ns 14）不能这么比：SMW 把分类页的上级分类存在 `_SUBC`，不在 `_INST`。模板命名空间没开语义，本来就没有 SMW 数据。

### A.2 memcached 里还没被消费的标记

```sh
kubectl -n prts exec -i deploy/web -c php -- php maintenance/run.php eval <<'EOF'
$cache = \SMW\Services\ServicesFactory::getInstance()->getObjectCache();
$dbr = \MediaWiki\MediaWikiServices::getInstance()->getConnectionProvider()->getReplicaDatabase();
$res = $dbr->newSelectQueryBuilder()->select( [ 'page_id', 'page_namespace', 'page_title' ] )
	->from( 'page' )->caller( 'smw-arc-check' )->fetchResultSet();
$map = [];
foreach ( $res as $r ) {
	$map[ smwfCacheKey( \SMW\MediaWiki\Hooks\ArticlePurge::CACHE_NAMESPACE, (int)$r->page_id ) ] = "$r->page_namespace:$r->page_title";
}
$pending = [];
foreach ( array_chunk( array_keys( $map ), 500 ) as $chunk ) {
	foreach ( $cache->getMulti( $chunk ) as $k => $v ) {
		if ( $v ) { $pending[$k] = $map[$k]; }
	}
}
echo count( $pending ), "\n", implode( "\n", $pending ), "\n";
// 清残留：确认列表之后再取消下一行注释
// foreach ( array_keys( $pending ) as $k ) { $cache->delete( $k ); }
EOF
```

### A.3 binlog 里找「清空」事务

binlog 在 `/var/lib/mysql/binlog.*`，保留 7 天（`binlog_expire_logs_seconds = 604800`），每个文件约 100 MB，
用 `ls -l --time-style=full-iso` 按修改时间对时段。`wipescan.py` 从解码输出里找「SMW 属性表对同一个 `s_id` 至少删 3 行、写回不到删除量 1/4」的事务：

```python
# wipescan.py：读 mysqlbinlog --base64-output=DECODE-ROWS -v 的输出
import sys, re, collections
fname = sys.argv[1]
ts = th = None; op = None; want = False
dels = collections.Counter(); ins = collections.Counter()
SKIP = { 'aksmw_fpt_mdat', 'aksmw_object_ids', 'aksmw_object_aux', 'aksmw_prop_stats', 'aksmw_query_links', 'aksmw_ft_search' }
for l in open( sys.stdin.fileno(), encoding='utf-8', errors='replace' ):
    if l.startswith( '#2' ):
        m = re.search( r'^#(\d+ +\d+:\d+:\d+) .*Query\s+thread_id=(\d+)', l )
        if m: ts, th = m.group( 1 ), m.group( 2 )
    elif l.startswith( 'BEGIN' ):
        dels.clear(); ins.clear()
    elif l.startswith( 'COMMIT' ):
        for sid, n in dels.items():
            if n >= 3 and ins.get( sid, 0 ) * 4 < n:
                print( fname, ts, th, sid, n, ins.get( sid, 0 ), flush=True )
        dels.clear(); ins.clear()
    elif l.startswith( '### DELETE FROM `ak`.`aksmw_' ) or l.startswith( '### INSERT INTO `ak`.`aksmw_' ):
        want = l.split( '`' )[3] not in SKIP
        op = 'D' if l.startswith( '### DELETE' ) else 'I'
    elif want and l.startswith( '###   @1=' ):
        ( dels if op == 'D' else ins )[ l.strip()[6:] ] += 1
        want = False
```

```sh
# 8 路并行，低优先级，69 个文件约 2 分钟
ls /var/lib/mysql/binlog.0* | xargs -P 8 -I{} sh -c \
  'nice -n 19 ionice -c3 mysqlbinlog --base64-output=DECODE-ROWS -v {} 2>/dev/null | python3 wipescan.py $(basename {})' > wipes.txt
```

输出的 `@1=<s_id>` 去 `aksmw_object_ids` 查标题，只看 `smw_subobject = ''` 的主体，再按 §4 的方法核对现状
（各 `aksmw_di_*` / `aksmw_fpt_*` 表按 `s_id` 计数，和同类健康页面比，约 140 行）。
找到时间后，用 `mysqlbinlog --start-datetime/--stop-datetime` 取那几秒看完整事务和 thread。

### A.4 Loki 对访问日志

Loki 在 `telemetry` 命名空间，ClusterIP 服务 `loki:3100`，宿主机上可以直接 curl。prts 的访问日志标签是 `{container="prts-caddy-1"}`，JSON 每行一个请求：

```sh
L=$(kubectl -n telemetry get svc loki -o jsonpath='{.spec.clusterIP}')
S=$(date -d '2026-10-16 17:04:50 CST' +%s)000000000; E=$(date -d '2026-10-16 17:05:00 CST' +%s)000000000
curl -s -G "http://$L:3100/loki/api/v1/query_range" \
  --data-urlencode 'query={container="prts-caddy-1"} |~ "action=parse"' \
  --data-urlencode "start=$S" --data-urlencode "end=$E" --data-urlencode limit=5000
```

中文标题在 URI 里是百分号编码，按标题筛的时候用编码后的串（`|~ "%E5%92%8C%E5%BC%A6"`）。POST 的正文不进日志。
pod 自己的日志（`kubectl logs`）只留几个小时，要查更早的得用 Loki。
