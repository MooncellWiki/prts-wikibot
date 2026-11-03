local p = {}
local cargo = mw.ext.cargo

local PROFESSIONS = {
    '先锋', '近卫', '重装', '狙击',
    '术师', '医疗', '辅助', '特种'
}
local QUERY_LIMIT = 5000
local OPERATOR_LIMIT = 100

local function buildData(title)
    local rows = cargo.query('chara',
        'chara._pageName=page,chara.profession=profession,'
            .. 'chara.subProfession=subclass,chara.rarity=rarity,'
            .. 'chara.charIndex=charIndex',
        { limit = QUERY_LIMIT }
    )
    if #rows >= QUERY_LIMIT then
        error('干员数据达到单次查询上限，请提高模块 QUERY_LIMIT 及站点 Cargo 查询上限。')
    end

    local data, current = {}, {}
    for _, profession in ipairs(PROFESSIONS) do
        data[profession] = { subclasses = {}, groups = {} }
    end

    for _, row in ipairs(rows) do
        local profession = mw.text.trim(row.profession or '')
        local subclass = mw.text.trim(row.subclass or '')
        local category = data[profession]
        if row.page == title.prefixedText then
            current[#current + 1] = profession
        end
        if category and subclass ~= '' then
            local group = category.groups[subclass]
            if not group then
                group = { operators = {}, seen = {} }
                category.groups[subclass] = group
                category.subclasses[#category.subclasses + 1] = subclass
            end
            local index = tonumber(row.charIndex)
            if index and index >= 1 and not group.seen[row.page] then
                group.seen[row.page] = true
                group.operators[#group.operators + 1] = {
                    page = row.page,
                    rarity = tonumber(row.rarity) or -1,
                    index = index
                }
            end
        end
    end

    for _, profession in ipairs(PROFESSIONS) do
        local category = data[profession]
        table.sort(category.subclasses)
        for _, subclass in ipairs(category.subclasses) do
            table.sort(category.groups[subclass].operators, function(a, b)
                if a.rarity ~= b.rarity then
                    return a.rarity > b.rarity
                end
                if a.index ~= b.index then
                    return a.index < b.index
                end
                return a.page < b.page
            end)
        end
    end
    return data, table.concat(current, ',')
end

local function operatorList(operators)
    if #operators == 0 then
        return ''
    end
    local list = mw.html.create('ul')
    for i = 1, math.min(#operators, OPERATOR_LIMIT) do
        local page = operators[i].page
        list:tag('li'):wikitext('[[:' .. page .. '|' .. page .. ']]')
    end
    return tostring(list)
end

local function subclassLink(frame, subclass)
    local label = frame:expandTemplate {
        title = 'Color', args = { '#000', subclass }
    }
    return '[[干员一览#?subProfession=1-' .. subclass .. '|' .. label .. ']]'
end

function p.main(frame)
    local title = mw.title.getCurrentTitle()
    local data, professionText = buildData(title)
    local outer = {
        state = 'uncollapsed',
        name = title.text,
        title = '[[干员一览]]',
        titlestyle = 'font-size:86%;',
        class = 'navigation-not-searchable',
        listclass = 'hlist'
    }

    for professionIndex, profession in ipairs(PROFESSIONS) do
        local child = {
            [1] = 'child',
            navbar = 'plain',
            title = profession,
            titlestyle = 'font-size:72%;',
            state = professionText:find(profession, 1, true)
                and 'uncollapsed' or 'collapsed'
        }
        local category = data[profession]
        for subclassIndex, subclass in ipairs(category.subclasses) do
            child['group' .. subclassIndex] = subclassLink(frame, subclass)
            child['list' .. subclassIndex] = operatorList(
                category.groups[subclass].operators
            )
        end
        outer['list' .. professionIndex] = frame:expandTemplate {
            title = 'Navbox', args = child
        }
    end

    local styles = frame:extensionTag {
        name = 'templatestyles', args = { src = 'Navbox/styles.css' }
    }
    return styles .. frame:expandTemplate { title = 'Navbox', args = outer }
end

return p