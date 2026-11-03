-- 模板:剧情立绘 的 DPL 取图条件（titlematch）。
--
-- 原来用 titleregexp：DPL 生成不带锚点的 page_title REGEXP，每次都要把文件名字空间的标题扫一遍，
-- 泰拉大典:角色/其他 一页 358 次，整页解析 39 秒，超过网页请求 25 秒的上限。
-- 这里改成前缀 titlematch（page_title LIKE '前缀%'），走 (page_namespace, page_title) 索引。
--
-- DPL 会把 titlematch 里的空格转成 \_（字面下划线），所以前缀里的下划线一律写成空格：
-- 直接写下划线会被当成 LIKE 的单字符通配符，索引只能用到第一个下划线之前。
--
-- 见 prts-skin-migration/migration/npc-portrait/README.md
local GetNpcKey = require('Module:GetNpcKey')

local p = {}

-- 原正则 key\.png$|key[_\-\$].*\.png$ 的四种结尾
local SUFFIXES = { '.png', ' %.png', '-%.png', '$%.png' }

local function prefixOf(key)
	key = mw.text.trim(key):gsub('_', ' ')
	if key == '' then
		return nil
	end
	-- 显式 id 有的已经写成文件名前缀（id=Avg avg npc 245）；剧情 key 本身都是小写开头
	if key:find('^Avg ') or key:find('^Npc ') then
		return key
	end
	if key == 'doctor' then
		return 'Npc doctor'
	end
	return 'Avg ' .. key
end

-- 逗号分隔的 key 列表 → titlematch 值（模式之间用 | 分隔，DPL 按 OR 处理）
function p._titlematch(ids)
	local patterns = {}
	for _, key in ipairs(mw.text.split(ids or '', ',', true)) do
		local prefix = prefixOf(key)
		if prefix then
			for _, suffix in ipairs(SUFFIXES) do
				patterns[#patterns + 1] = prefix .. suffix
			end
		end
	end
	return table.concat(patterns, '|')
end

-- {{#invoke:剧情立绘|titlematch|id=key1,key2}}，id 为空时按 {{{1}}}（角色名）查 Module:GetNpcKeyData
function p.titlematch(frame)
	local args = frame.args
	local ids = mw.text.trim(args.id or '')
	if ids == '' then
		ids = GetNpcKey.getRaw(mw.text.trim(args[1] or '')) or ''
	end
	return p._titlematch(ids)
end

return p
