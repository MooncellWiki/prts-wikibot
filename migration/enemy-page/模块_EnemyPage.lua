--[[
模块:EnemyPage —— 敌人页在 Arknights 皮肤上的新版数据区（设计稿：prts-design preview/enemy*.html）。

  {{#invoke:EnemyPage|head|level=…|rush=…}}
      模板:敌人信息/common2 调用：图鉴卡（头像 / 名字 / 地位 / 键值 / 描述 / 能力 / 出场关卡 / 相关敌人）。
      其余参数直接读 common2 收到的参数；level / rush 是 common2 已经查好的两个 #ask 结果（ul 格式）。
  {{#invoke:EnemyPage|level}}
      模板:敌人信息/levelcontent 调用，排在它的 #vardefine / 技能循环之后：数值全部读模板已定义好的变量（Variables），
      在编辑写的「级别N」章节里原地输出这一级的「级别信息」「属性」「技能与天赋」三张表。

组：同一敌人的若干级别。index=0 或带 reindex 的那一级起新组（reindex 原本就是「不和上一级比」）；组里第一级以后的各级，
与第一级不同的值标出来（强调色 + 角标、变了的芯片带角标并在气泡里给第一级的值、新出现的技能带「新增」）。
第一级的章节名（「级别0」→「级别 0」，「RANK Ⅰ」照写）取自页面正文，用在气泡里；取不到时写「级别 N」。

只管新皮肤：旧皮肤看的表格仍由两个模板自己输出，两版由样式页按 body 上的皮肤类二选一；样式在 微件:EnemyPage，
评级弹窗的交互在 微件:EnemyDataController；悬停说明都走现网的 mc-tooltips（同 {{Popup}}）。
评级阈值同 微件:EnemyDataController 的 statusRankData，改阈值两边都要改。
见 prts-skin-migration/migration/enemy-page/README.md
]]

local p = {}

local ustr = mw.ustring

local function trim(s)
	return mw.text.trim(s or '')
end

local function var(frame, name)
	return trim(frame:callParserFunction('#var', name))
end

local function setvar(frame, name, value)
	frame:callParserFunction('#vardefine', name, value)
end

-- 属性里放的纯文本：去掉 strip marker / 标签 / 链接语法，再转义
local function plain(s)
	s = mw.text.killMarkers(s or '')
	s = s:gsub('%[%[[^%]|]-|([^%]]-)%]%]', '%1'):gsub('%[%[([^%]]-)%]%]', '%1')
	s = s:gsub('<[^>]->', ''):gsub("'''?", '')
	return mw.text.encode(trim(s))
end

local function attr(s)
	return mw.text.encode(s or '')
end

-- 悬停说明一律照现网 {{Popup}} / {{术语}} 的结构：.mc-tooltips 的第一个子元素是触发点，第二个是藏起来的内容，
-- 站点脚本 Tooltip.js（static.prts.wiki/widgets）把内容挂到 body 上用 tippy 显示（日间 light-border / 夜间 dark-border），
-- 不会被表格的横滑容器裁掉。trigger 默认 mouseenter focus；触发点自己能点（评级字母开对话框）时不要 click
local function mcTip(trigger, content, opts)
	opts = opts or {}
	return '<span class="mc-tooltips">' .. trigger .. '<span style="display:none" data-size="' .. (opts.size or 350) .. '"'
		.. (opts.trigger and (' data-trigger="' .. opts.trigger .. '"') or '')
		.. (opts.interactive and ' data-interactive="true"' or '') .. ' data-append-to="body">' .. content .. '</span></span>'
end

local function isEmpty(s)
	s = trim(s)
	return s == '' or s == '—' or s == '-' or s == '/'
end

local function isZero(s)
	s = trim(s)
	return isEmpty(s) or tonumber(s) == 0 or s == '无'
end

-- 两个值算不算一样：数字按数值比（1.0 = 1），其余按去空白后的文本比
local function same(a, b)
	a, b = trim(a), trim(b)
	if a == b then
		return true
	end
	local na, nb = tonumber(a), tonumber(b)
	return na ~= nil and na == nb
end

------------------------------------------------------------------------
-- 评级（阈值同 微件:EnemyDataController 的 statusRankData）
------------------------------------------------------------------------
local LADDER = { 'E', 'D', 'C', 'B', 'B+', 'A', 'A+', 'S', 'S+', 'SS' }
local RES = { 0, 1, 10, 20, 30, 50, 60, 70, 80, 90 }
local GRADE = {
	hp = { '生命值', { 0, 1000, 3500, 5000, 8000, 12000, 25000, 100000, 250000, 500000 } },
	atk = { '攻击力', { 0, 200, 300, 500, 700, 1000, 1500, 2000, 3000, 5000 } },
	def = { '防御力', { 0, 100, 200, 500, 800, 1000, 1200, 2000, 3000, 5000 } },
	res = { '法术抗性', RES },
	movespeed = { '移动速度', { 0, 0.3, 0.5, 0.7, 0.9, 1.0, 1.2, 1.5, 1.8, 2.0 } },
	eres = { '元素抗性', RES },
	epres = { '损伤抵抗', RES },
	-- 攻击间隔越短越高：低于第 i 档阈值即得第 i 档（SS … E）
	atkspeed = { '攻击间隔', { 0.5, 0.8, 1.0, 1.2, 1.7, 2.6, 3.5, 5.0, 6.9, 999999 }, true },
}

local function grade(stat, value)
	local g = GRADE[stat]
	local n = tonumber(trim(value))
	if not g or not n then
		return nil
	end
	local th = g[2]
	if g[3] then
		for i, t in ipairs(th) do
			if n < t then
				return LADDER[#LADDER + 1 - i]
			end
		end
		return LADDER[1]
	end
	local idx = 1
	for i, t in ipairs(th) do
		if n >= t then
			idx = i
		end
	end
	return LADDER[idx]
end

------------------------------------------------------------------------
-- 页面正文里每一级前面的章节标题
------------------------------------------------------------------------
local CALL_PREFIXES = { [''] = true, ['模板:'] = true, ['template:'] = true, ['Template:'] = true }

local function levelLabels()
	local content = mw.title.getCurrentTitle():getContent()
	if not content then
		return {}   -- 取不到正文（编辑预览时 MW 会给出正在编辑的那份，一般不会走到这里）
	end
	content = content:gsub('<!%-%-.-%-%->', '')
	local marks = {}
	local pos = 1
	for line in (content .. '\n'):gmatch('([^\n]*)\n') do
		local eq, text = line:match('^(==+)%s*(.-)%s*%1%s*$')
		if eq then
			table.insert(marks, { pos, 'h', text })
		end
		local from = 1
		while true do
			local s, e = line:find('敌人信息/levelcontent', from, true)
			if not s then
				break
			end
			local before = line:sub(1, s - 1):match('{{%s*([^{}|]-)%s*$')
			if before and CALL_PREFIXES[before] then
				table.insert(marks, { pos + s, 'c' })
			end
			from = e + 1
		end
		pos = pos + #line + 1
	end
	table.sort(marks, function(a, b)
		return a[1] < b[1]
	end)
	local labels, head = {}, nil
	for _, m in ipairs(marks) do
		if m[2] == 'h' then
			head = m[3]
		else
			table.insert(labels, head or false)
			head = nil   -- 一个标题下有两级时，第二级没有自己的标题
		end
	end
	return labels
end

local function normLabel(text)
	if not text or text:find('{{', 1, true) then
		return nil   -- 标题里有模板：源码里看不出展开后是什么，退回「级别 N」
	end
	local s = plain(text)
	if s == '' then
		return nil
	end
	local n = s:match('^级别%s*(%d+)$')
	if n then
		return '级别 ' .. n
	end
	return s
end

------------------------------------------------------------------------
-- 单元格
------------------------------------------------------------------------
local function diffAttrs(classes, diff, baseLabel)
	if diff then
		table.insert(classes, 'is-diff')
	end
	return #classes > 0 and (' class="' .. table.concat(classes, ' ') .. '"') or ''
end

local function srDiff(diff, baseLabel)
	return diff and ('<span class="ak-sr-only">（与' .. attr(baseLabel) .. '不同）</span>') or ''
end

-- 数值格：值居中，评级字母（按钮）落在左上角
local function statCell(value, base, baseLabel, stat)
	local diff = base ~= nil and not same(value, base)
	local classes = {}
	if isZero(value) then
		table.insert(classes, 'is-zero')
	end
	local shown = isEmpty(value) and '—' or value
	if base ~= nil and not diff and not isEmpty(base) then
		shown = base   -- 沿用上一级的值经 SMW 查回来会变样（1.0 → 1）：数值相同就照第一级的写法，免得看着像变了
	end
	local out = { '<td', diffAttrs(classes, diff, baseLabel), '><span class="en-cell"><span class="en-val">', shown, srDiff(diff, baseLabel), '</span>' }
	local letter = stat and grade(stat, value)
	if letter then
		local tip = GRADE[stat][1] .. '评级 ' .. letter .. '，点击看分档阈值'
		table.insert(out, mcTip('<span class="en-grade" role="button" tabindex="0" data-stat="' .. stat .. '" data-value="'
			.. attr(trim(value)) .. '" aria-label="' .. tip .. '">' .. letter .. '</span>', tip))
	end
	table.insert(out, '</span></td>')
	return table.concat(out)
end

local function textCell(value, base, baseLabel, extra)
	local diff = base ~= nil and not same(value, base)
	local classes = { extra }
	if isEmpty(value) then
		table.insert(classes, 'is-zero')
	end
	local shown = isEmpty(value) and '<span class="en-val">—</span>' or value
	return '<td' .. diffAttrs(classes, diff, baseLabel) .. '>' .. shown .. srDiff(diff, baseLabel) .. '</td>'
end

------------------------------------------------------------------------
-- 本级的数据（读模板定义好的变量）
------------------------------------------------------------------------
local RESIST = {
	{ '沉默抗性', '沉默' }, { '眩晕抗性', '晕眩', 'ba.stun' }, { '沉睡抗性', '沉睡', 'ba.sleep' }, { '冻结抗性', '冻结', 'ba.frozen' },
	{ '浮空抗性', '浮空', 'ba.levitate' }, { '战栗抗性', '战栗', 'ba.tremble' }, { '恐惧抗性', '恐惧', 'ba.fear' },
	{ '麻痹抗性', '麻痹', 'ba.palsy' }, { '诱导抗性', '诱导', 'ba.attract' }, { '传送抗性', '传送' }, { '缚地抗性', '缚地', 'ba.groundbind' },
}
local FIELDS = {
	'名称', '地位', '种类', '攻击方式', '行动方式', '描述',
	'最大生命值', '攻击力', '防御力', '法术抗性', '攻击间隔', '移动速度',
	'攻击范围半径', '重量等级', '元素抗性', '损伤抵抗', '基础嘲讽等级', '目标价值',
	'生命恢复速度', '初始技力', '技力上限', '技力槽回复类型', '技力回复速度', '天赋',
}

local function readLevel(frame)
	local d = {}
	for _, f in ipairs(FIELDS) do
		d[f] = var(frame, f)
	end
	local has = {}
	for _, r in ipairs(RESIST) do
		if var(frame, r[1]) ~= '无' and var(frame, r[1]) ~= '' then
			table.insert(has, r[2])
		end
	end
	d.resist = table.concat(has, ',')
	d.skills = {}
	local i = 0
	while true do
		local name = var(frame, '技能' .. i)
		if name == '' then
			break
		end
		table.insert(d.skills, {
			name = name,
			init = var(frame, '技能' .. i .. '初始'),
			cd = var(frame, '技能' .. i .. '消耗'),
			sp = var(frame, '技能' .. i .. '技力'),
			effect = var(frame, '技能' .. i .. '效果'),
		})
		i = i + 1
	end
	return d
end

local SP_TYPE = {
	['自动回复'] = { '', '随时间自动回复技力' },
	['攻击回复'] = { ' ak-sp--attack', '每次攻击回复 1 点技力' },
	['受击回复'] = { ' ak-sp--hit', '每次受到攻击回复 1 点技力' },
	['被动回复'] = { ' ak-sp--passive-recovery', '仅在特殊条件下回复技力' },
}

local function spText(d)
	if d['技力槽回复类型'] == '' then
		return nil
	end
	local t = SP_TYPE[d['技力槽回复类型']] or { ' ak-sp--passive', '' }
	local rate = ''
	local r = d['技力回复速度']
	if d['技力槽回复类型'] == '自动回复' then
		rate = ' <span class="en-sp__rate">' .. r .. ' SP/s</span>'
	elseif d['技力槽回复类型'] == '攻击回复' and not same(r, '1') then
		rate = ' <span class="en-sp__rate">' .. r .. ' SP/击</span>'
	end
	local chipHtml = '<span class="ak-sp' .. t[1] .. '">' .. d['技力槽回复类型'] .. '</span>'
	return '<span class="en-val en-sp__n">' .. d['初始技力'] .. ' / ' .. d['技力上限'] .. '</span>'
		.. (t[2] ~= '' and mcTip(chipHtml, t[2]) or chipHtml) .. rate
end

local function resistHtml(frame, list, extra)
	local out = {}
	for name in (list or ''):gmatch('[^,]+') do
		local term
		for _, r in ipairs(RESIST) do
			if r[2] == name and r[3] then
				term = frame:expandTemplate { title = '术语', args = { r[3], name } }
			end
		end
		table.insert(out, '<span class="en-res">' .. (term or name) .. '</span>')
	end
	if trim(extra) ~= '' then
		table.insert(out, '<span class="en-res en-res--extra"><span class="en-res__label">额外持有</span>' .. extra .. '</span>')
	end
	return table.concat(out)
end

------------------------------------------------------------------------
-- 组内的行与表
------------------------------------------------------------------------

-- 表头术语：现网旧表格这四处是 {{popup}}（点击 / 悬停 / 聚焦出说明，点一下钉住），这里照样带 click
local function tip(label, text)
	return mcTip('<span class="ak-term">' .. label .. '</span>', text, { trigger = 'click mouseenter focus', interactive = true })
end

local INFO_HEAD = '<tr class="en-head-row"><th scope="col">名称</th><th scope="col">地位</th><th scope="col">种类</th><th scope="col">'
	.. tip('攻击方式', '常规认知上的攻击方式，本质是一个标签，与实现层面是否真的进行此类攻击无关；守林人、棘刺会检测这个标签。与普通攻击的攻击途径不一致时站内另行说明')
	.. '</th><th scope="col">行动方式</th><th scope="col" class="en-desc-cell">描述</th></tr>'
local B1_HEAD = '<tr class="en-head-row"><th scope="col">生命值</th><th scope="col">攻击力</th><th scope="col">防御力</th>'
	.. '<th scope="col">法术<wbr>抗性</th><th scope="col">攻击<wbr>间隔</th><th scope="col">移动<wbr>速度</th></tr>'
local B2_HEAD = '<tr class="en-head-row"><th scope="col">'
	.. tip('攻击<wbr>半径', '如无特殊说明，没有攻击半径时只进行阻挡攻击；有攻击半径时未被阻挡也能普通攻击')
	.. '</th><th scope="col">重量<wbr>等级</th><th scope="col">元素<wbr>抗性</th><th scope="col">损伤<wbr>抵抗</th><th scope="col">'
	.. tip('基础嘲讽<wbr>等级', '以属性值写入的嘲讽等级，实际嘲讽等级要算上自身所受效果；范围 −2 ～ 2')
	.. '</th><th scope="col">' .. tip('目标<wbr>价值', '到达自身路径终点退场时，通常扣除的关卡生命值') .. '</th></tr>'
local B3_HEAD = '<tr class="en-head-row"><th scope="col">生命自回<wbr>速度</th>'
	.. '<th scope="col" colspan="3" class="en-wide">异常抗性</th><th scope="col" colspan="2" class="en-wide">技力</th></tr>'

local function rows(frame, d, b, baseLabel, extraResist, baseExtra)
	-- b = 组里第一级（本级就是第一级时为 nil：不比）
	local function bv(f)
		return b and b[f] or nil
	end
	local info = '<tr>'
		.. textCell(d['名称'], bv('名称'), baseLabel)
		.. textCell(d['地位'], bv('地位'), baseLabel)
		.. textCell(d['种类'], bv('种类'), baseLabel)
		.. textCell(d['攻击方式'], bv('攻击方式'), baseLabel)
		.. textCell(d['行动方式'], bv('行动方式'), baseLabel)
		.. textCell(d['描述'], bv('描述'), baseLabel, 'en-desc-cell')
		.. '</tr>'
	local b1 = '<tr>'
		.. statCell(d['最大生命值'], bv('最大生命值'), baseLabel, 'hp')
		.. statCell(d['攻击力'], bv('攻击力'), baseLabel, 'atk')
		.. statCell(d['防御力'], bv('防御力'), baseLabel, 'def')
		.. statCell(d['法术抗性'], bv('法术抗性'), baseLabel, 'res')
		.. statCell(d['攻击间隔'], bv('攻击间隔'), baseLabel, 'atkspeed')
		.. statCell(d['移动速度'], bv('移动速度'), baseLabel, 'movespeed')
		.. '</tr>'
	local b2 = '<tr>'
		.. statCell(d['攻击范围半径'], bv('攻击范围半径'), baseLabel)
		.. statCell(d['重量等级'], bv('重量等级'), baseLabel)
		.. statCell(d['元素抗性'], bv('元素抗性'), baseLabel, 'eres')
		.. statCell(d['损伤抵抗'], bv('损伤抵抗'), baseLabel, 'epres')
		.. statCell(d['基础嘲讽等级'], bv('基础嘲讽等级'), baseLabel)
		.. statCell(d['目标价值'], bv('目标价值'), baseLabel)
		.. '</tr>'
	-- 杂项：生命自回 · 异常抗性（含「额外持有」）· 技力
	local resDiff = b ~= nil and (d.resist ~= b.resist or not same(extraResist, baseExtra))
	local res = resistHtml(frame, d.resist, extraResist)
	local resCell = '<td colspan="3"' .. diffAttrs(res == '' and { 'en-wide', 'is-zero' } or { 'en-wide' }, resDiff, baseLabel) .. '>'
		.. (res == '' and '<span class="en-val">无</span>' or res) .. srDiff(resDiff, baseLabel) .. '</td>'
	local sp = spText(d)
	local spDiff = b ~= nil and not same(sp or '', spText(b) or '')
	local spCell = '<td colspan="2"' .. diffAttrs(sp and { 'en-wide' } or { 'en-wide', 'is-zero' }, spDiff, baseLabel) .. '>'
		.. (sp and ('<span class="en-sp">' .. sp .. '</span>') or '<span class="en-val">—</span>') .. srDiff(spDiff, baseLabel) .. '</td>'
	local b3 = '<tr>' .. statCell(d['生命恢复速度'], bv('生命恢复速度'), baseLabel) .. resCell .. spCell .. '</tr>'
	return info, b1, b2, b3
end

local function levelTables(info, b1, b2, b3)
	return '<div class="en-group">'
		.. '<div class="ak-table-scroll en-scroll"><table class="ak-table en-stats en-info"><caption class="en-caption">级别信息</caption>'
		.. INFO_HEAD .. info .. '</table></div>'
		.. '<div class="ak-table-scroll en-scroll en-attrs">'
		.. '<table class="ak-table en-stats en-band"><caption class="en-caption">属性</caption>' .. B1_HEAD .. b1 .. '</table>'
		.. '<table class="ak-table en-stats en-band">' .. B2_HEAD .. b2 .. '</table>'
		.. '<table class="ak-table en-stats en-band en-band--misc">' .. B3_HEAD .. b3 .. '</table>'
		.. '</div></div>'
end

------------------------------------------------------------------------
-- 技能与天赋
------------------------------------------------------------------------
-- 「坍塌<br>[第二形态]」「冰环[重生]」：名字与绑定的模式分开（模式可以有几个）
local function splitSkillName(name)
	local parts, modes = {}, {}
	for part in (name .. '<br>'):gmatch('(.-)<br%s*/?>') do
		part = trim(part)
		local m = part:match('^%[([^%[%]]+)%]$') or ustr.match(part, '^［(.+)］$')
		if m then
			table.insert(modes, m)
		elseif part ~= '' then
			local n2, m2 = part:match('^(.-[^%[])%[([^%[%]]+)%]$')
			if n2 then
				table.insert(parts, trim(n2))
				table.insert(modes, m2)
			else
				table.insert(parts, part)
			end
		end
	end
	return table.concat(parts, ' '), modes
end

-- 「技能与天赋」问号 = 一个 {{Popup}}：图标照 {{Popup}} 的 mdi help-circle-outline、颜色 var(--darkblue)，多给了 role / tabindex 让键盘能聚焦；
-- 说明同设计稿 preview/enemy*.html（旧皮肤的表格仍开 微件:EnemyDataController 的对话框，文案在 common2）
local HELP_SKILL = '<span class="en-help-p"><b>冷却与技力。</b><span class="ak-sp-init"><span class="en-sp-label">初始冷却</span>60</span> 是技能第一次就绪要等的秒数，'
	.. '<span class="ak-sp-dur"><span class="en-sp-label">冷却</span>50</span> 是之后每次释放后再就绪的秒数，'
	.. '<span class="ak-sp-cost"><span class="en-sp-label">技力</span>5</span> 是触发一次要消耗的技力；「60 / 50」这样写的是不同形态各自的值。'
	.. '名字下面的［第一形态］是技能绑定的模式，只在该模式下冷却和触发。省略冷却的技能不会自动触发；只写技力的技能冷却完成后还要攒够技力才触发。</span>'
	.. '<span class="en-help-p"><b>技能的默认行为。</b>自动触发会占用攻击间隔，可被[[异常效果#缴械|缴械]]干扰；多个技能同时就绪时按优先级，优先级相同随机；'
	.. '能重生的敌人重生后重置全部冷却。如无特殊说明，技能可被沉默、只选一个对立阵营的目标、优先仇恨最高者、可对空。</span>'
local HELP_TALENT = '<span class="en-help-p"><b>天赋与能力的数值计算顺序。</b>基础属性改变 → 直接加算 → 直接乘算 → 最终加算 → 最终乘算。如无特殊说明，天赋不可被沉默。</span>'

local function spValue(s)
	s = trim(s)
	if isEmpty(s) then
		return nil
	end
	return (s:gsub('%s*/%s*', ' / '))
end

local function chip(cls, label, value, baseValue, baseLabel, compare)
	if not value then
		return ''
	end
	local html = '<span class="' .. cls .. '"><span class="en-sp-label">' .. label .. '</span>' .. value .. '</span>'
	if compare and not same(value, baseValue or '') then
		local t = baseLabel .. '：' .. (baseValue or '无')
		html = mcTip('<span class="en-chg">' .. html .. '<span class="ak-sr-only">（' .. attr(plain(t)) .. '）</span></span>', attr(plain(t)))
	end
	return html
end

local function skillTable(d, b, baseLabel)
	local out = {}
	local baseByName = {}
	if b then
		for _, s in ipairs(b.skills or {}) do
			baseByName[plain(s.name)] = s
		end
	end
	for _, s in ipairs(d.skills) do
		local name, modes = splitSkillName(s.name)
		local bs = b and baseByName[plain(s.name)]
		local isNew = b ~= nil and bs == nil
		local th = { '<th scope="row"><span class="en-skill__name">', name, '</span>' }
		if isNew then
			table.insert(th, '<span class="ak-tag ak-tag--sm ak-tag--accent-soft en-new">新增</span>')
		end
		for _, m in ipairs(modes) do
			table.insert(th, '<span class="en-skill__mode">' .. m .. '</span>')
		end
		local cmp = bs ~= nil
		local stats = chip('ak-sp-init', '初始冷却', spValue(s.init), bs and spValue(bs.init), baseLabel, cmp)
			.. chip('ak-sp-dur', '冷却', spValue(s.cd), bs and spValue(bs.cd), baseLabel, cmp)
			.. chip('ak-sp-cost', '技力', (not isZero(s.sp)) and spValue(s.sp) or nil, bs and (not isZero(bs.sp)) and spValue(bs.sp) or nil, baseLabel, cmp)
		if stats ~= '' then
			table.insert(th, '<span class="en-skill__stats">' .. stats .. '</span>')
		end
		table.insert(th, '</th>')
		table.insert(out, '<tr>' .. table.concat(th) .. '<td>' .. s.effect .. '</td></tr>')
	end
	local help = function(label, text)
		return mcTip('<span class="mdi mdi-help-circle-outline en-help" style="color:var(--darkblue, #4487DF);" role="button" tabindex="0" aria-label="'
			.. label .. '怎么读"></span>', text, { trigger = 'click mouseenter focus', interactive = true })
	end
	if #d.skills == 0 then
		if d['天赋'] == '' then
			return '<p class="en-empty">该敌人没有技能与天赋。</p>'
		end
		-- 只有天赋：标题直接写「天赋与能力」，表里不再套一行同名的表头；问号只讲天赋那一段
		return '<table class="ak-table en-skills en-skills--talent"><caption class="en-caption">天赋与能力' .. help('天赋与能力', HELP_TALENT)
			.. '</caption><tr class="en-talent"><td>' .. d['天赋'] .. '</td></tr></table>'
	end
	if d['天赋'] ~= '' then
		table.insert(out, '<tr class="en-talent"><th scope="row"><span class="en-skill__name">天赋与能力</span></th><td>'
			.. d['天赋'] .. '</td></tr>')
	end
	return '<table class="ak-table en-skills"><caption class="en-caption">技能与天赋' .. help('技能与天赋', HELP_SKILL .. HELP_TALENT)
		.. '</caption>' .. table.concat(out, '\n') .. '</table>'
end

------------------------------------------------------------------------
-- {{#invoke:EnemyPage|level}}
------------------------------------------------------------------------
function p.level(frame)
	local args = frame:getParent().args
	local index = trim(args.index)
	local reindex = trim(args.reindex)
	local extraResist = trim(args['抗性覆写'])

	local calls = (tonumber(var(frame, 'en-calls')) or 0) + 1
	setvar(frame, 'en-calls', tostring(calls))
	local k = tonumber(var(frame, 'en-groups')) or 0
	local first = k == 0 or reindex ~= '' or index == '0'
	if first then
		k = k + 1
		setvar(frame, 'en-groups', tostring(k))
	end
	local key = 'en-g' .. k

	local d = readLevel(frame)
	d.extra = extraResist

	-- 组里第一级：记下它的数值和章节名，后面各级拿来比
	local b, baseLabel = nil, nil
	if first then
		setvar(frame, key .. '-base', mw.text.jsonEncode(d))
		setvar(frame, key .. '-label', normLabel(levelLabels()[calls]) or '级别 0')
	else
		b = mw.text.jsonDecode(var(frame, key .. '-base'))
		baseLabel = var(frame, key .. '-label')
	end

	local info, b1, b2, b3 = rows(frame, d, b, baseLabel, extraResist, b and b.extra or '')
	return levelTables(info, b1, b2, b3) .. skillTable(d, b, baseLabel)
end

------------------------------------------------------------------------
-- {{#invoke:EnemyPage|head|level=…|rush=…}}
------------------------------------------------------------------------
-- 只在最外层的 <br> 处断行：{{术语}} 的气泡内容里也有 <br>，不能从中间拆开
local function splitTopBr(s)
	local VOID = { br = true, wbr = true, img = true, hr = true }
	local lines, buf, depth, i = {}, {}, 0, 1
	while i <= #s do
		local lt = s:find('<', i, true)
		if not lt then
			table.insert(buf, s:sub(i))
			break
		end
		table.insert(buf, s:sub(i, lt - 1))
		local whole, close, name = s:match('^(<(/?)(%a+)[^>]*>)', lt)
		if not whole then
			table.insert(buf, '<')
			i = lt + 1
		else
			name = name:lower()
			if name == 'br' and depth == 0 then
				table.insert(lines, table.concat(buf))
				buf = {}
			else
				if not VOID[name] and not whole:match('/>$') then
					depth = math.max(0, depth + (close == '/' and -1 or 1))
				end
				table.insert(buf, whole)
			end
			i = lt + #whole
		end
	end
	table.insert(lines, table.concat(buf))
	return lines
end

local function abilityList(text)
	text = trim(text)
	if isEmpty(text) then
		return nil
	end
	local items = {}
	for _, line in ipairs(splitTopBr(text)) do
		line = trim(line)
		if line ~= '' then
			local mode = line:match('^<span style="color:%s*#[Ff][Ff]4[Ff]0[Bb];?">(.-)</span>$')
				or line:match("^'''(.-)'''$")
			if mode and not mode:find('<', 1, true) then
				table.insert(items, '<li class="en-ability__mode">' .. mode .. '</li>')
			else
				line = ustr.gsub(line, '^·%s*', '')
				line = ustr.gsub(line, '^(【[^】]+】)', '<b>%1</b>')
				table.insert(items, '<li>' .. line .. '</li>')
			end
		end
	end
	return '<ul class="en-ability">' .. table.concat(items) .. '</ul>'
end

-- #ask format=ul 的结果里的链接：[[:页面|文字]]
local function askLinks(ul, strip)
	local out = {}
	for target, text in (ul or ''):gmatch('%[%[:?([^%]|]+)|?([^%]]*)%]%]') do
		text = text ~= '' and text or target
		if strip then
			text = text:gsub('/敌袭记录$', ''):gsub('/战争浪潮$', '')
		end
		table.insert(out, '[[:' .. target .. '|' .. text .. ']]')
	end
	return out
end

local STAGES_SHOWN = 12

local function linkList(links, id)
	if #links <= STAGES_SHOWN then
		return '<span class="en-links">' .. table.concat(links) .. '</span>'
	end
	local short = {}
	for i = 1, STAGES_SHOWN do
		short[i] = links[i]
	end
	local t = 'mw-customtoggle-' .. id .. '-short mw-customtoggle-' .. id .. '-full'
	return '<span class="mw-collapsible" id="mw-customcollapsible-' .. id .. '-short"><span class="en-links">' .. table.concat(short)
		.. '</span><span class="en-more ' .. t .. '" role="button" tabindex="0">展开全部 ' .. #links .. ' 个</span></span>'
		.. '<span class="mw-collapsible mw-collapsed" id="mw-customcollapsible-' .. id .. '-full"><span class="en-links">' .. table.concat(links)
		.. '</span><span class="en-more ' .. t .. '" role="button" tabindex="0">收起</span></span>'
end

local RANK = { ['精英'] = 'elite', ['领袖'] = 'boss' }

function p.head(frame)
	local a = frame:getParent().args
	local function arg(k)
		return trim(a[k])
	end
	local name = arg('名称')
	local shown = arg('显示名') ~= '' and arg('显示名') or name
	local index = arg('index')
	local rank = arg('地位级别')
	local noIcon = arg('无头像')
	local out = {}

	local rankKey = index ~= '' and RANK[rank] or nil
	table.insert(out, '<div class="en-head"' .. (rankKey and (' data-rank="' .. rankKey .. '"') or '') .. '>')

	-- 头像：无头像=exist 是「有没用上的头像」，默认放占位图，点标签换成那张
	local file = '文件:头像_敌人_' .. name .. '.png'
	local function avatar(f, link)
		return '[[' .. f .. '|120px|link=' .. link .. '|alt=]]'
	end
	local code = index ~= '' and ('<span class="en-avatar__code" aria-label="图鉴编号 ' .. attr(index) .. '">' .. index .. '</span>') or ''
	if noIcon == 'exist' then
		table.insert(out, '<span class="en-avatar"><span class="mw-collapsible" id="mw-customcollapsible-en-icon">'
			.. avatar('文件:无图片占位符.png', file) .. '</span><span class="mw-collapsible mw-collapsed" id="mw-customcollapsible-en-icon">'
			.. avatar(file, file) .. '</span>' .. code .. '</span>')
	elseif noIcon ~= '' then
		table.insert(out, '<span class="en-avatar">' .. avatar('文件:无图片占位符.png', '') .. code .. '</span>')
	else
		table.insert(out, '<span class="en-avatar">' .. avatar(file, file) .. code .. '</span>')
	end

	-- 右栏：名字 + 标签 · 键值 · 描述
	table.insert(out, '<div class="en-main"><div class="en-title"><span class="en-name">' .. shown .. '</span>')
	if rankKey then
		table.insert(out, '<span class="ak-tag en-rank">' .. rank .. '</span>')
	end
	if arg('非常规敌人') ~= '' then
		table.insert(out, mcTip('<span class="ak-tag ak-tag--warning">非常规敌人</span>',
			'这类敌人通常不具有图鉴，即使有完整的图鉴也不会出现在游戏内的【敌方档案库】或【敌方情报】中'))
	end
	local camp = arg('阵营')
	if camp ~= '' and camp ~= '敌方' then
		table.insert(out, '<span class="ak-tag ak-tag--outline">' .. camp .. '</span>')
	end
	if noIcon == 'exist' then
		table.insert(out, '<span class="ak-tag ak-tag--outline en-icon-toggle mw-customtoggle-en-icon" role="button" tabindex="0">有未使用的头像，点击切换</span>')
	end
	table.insert(out, '</div>')

	if index ~= '' then
		local kv = {}
		local function item(k, v)
			table.insert(kv, '<div><dt>' .. k .. '</dt><dd>' .. v .. '</dd></div>')
		end
		item('种类', arg('种类') ~= '' and arg('种类') or '—')
		if not rankKey then
			item('地位级别', rank ~= '' and rank or '—')
		end
		local dmg = arg('伤害类型')
		local atk = arg('攻击方式') ~= '' and arg('攻击方式') or '—'
		item('攻击性', atk .. ((dmg ~= '' and dmg ~= '无') and (' ' .. dmg) or ''))
		item('行动方式', arg('行动方式') ~= '' and arg('行动方式') or '地面')
		local ev = arg('登场活动')
		if ev ~= '' then
			local t = mw.title.new(ev)
			item('登场活动', (t and t.exists) and ('[[' .. ev .. ']]') or ev)
		end
		table.insert(out, '<dl class="ak-kv ak-kv--inline">' .. table.concat(kv) .. '</dl>')
		local desc = arg('描述')
		if desc == '' or desc == '-' then
			table.insert(out, '<div class="en-desc"><i>没有描述。</i></div>')
		else
			table.insert(out, '<div class="en-desc">' .. frame:extensionTag('poem', desc) .. '</div>')
		end
	else
		table.insert(out, '<div class="en-desc"><i>该敌人不具有图鉴。</i></div>')
	end
	table.insert(out, '</div>')

	-- 能力：一行一条；有修正版时默认看修正版，可切回原文
	if index ~= '' then
		local raw = abilityList(arg('能力'))
		local fix = abilityList(arg('能力修正'))
		if fix then
			table.insert(out, '<div class="en-ability-box"><div class="mw-collapsible" id="mw-customcollapsible-en-ability">' .. fix
				.. '</div><div class="mw-collapsible mw-collapsed" id="mw-customcollapsible-en-ability">' .. (raw or '—') .. '</div>'
				.. '<span class="en-more mw-customtoggle-en-ability" role="button" tabindex="0">'
				.. '<span class="mw-collapsible" id="mw-customcollapsible-en-ability">已按实际表现修正，看游戏内原文</span>'
				.. '<span class="mw-collapsible mw-collapsed" id="mw-customcollapsible-en-ability">这是游戏内原文，看修正版</span></span></div>')
		elseif raw then
			table.insert(out, '<div class="en-ability-box">' .. raw .. '</div>')
		end
	end

	-- 出场关卡 / 出场敌袭 / 相关敌人：无框的键值两行，紧跟能力
	local stages = askLinks(frame.args.level)
	local rush = askLinks(frame.args.rush, true)
	local rel = arg('相关敌人')
	local dl = {}
	if #stages > 0 then
		table.insert(dl, '<dt>出场关卡</dt><dd>' .. linkList(stages, 'en-stages') .. '</dd>')
	end
	if #rush > 0 then
		table.insert(dl, '<dt>出场敌袭</dt><dd>' .. linkList(rush, 'en-rush') .. '</dd>')
	end
	if rel ~= '' then
		table.insert(dl, '<dt>相关敌人</dt><dd>' .. rel .. '</dd>')
	end
	if #dl > 0 then
		table.insert(out, '<dl class="ak-kv en-stages">' .. table.concat(dl) .. '</dl>')
	end
	table.insert(out, '</div>')
	return table.concat(out)
end

-- 测试用
p._grade = grade
p._splitTopBr = splitTopBr
p._abilityList = abilityList
p._splitSkillName = splitSkillName
p._askLinks = askLinks

return p
