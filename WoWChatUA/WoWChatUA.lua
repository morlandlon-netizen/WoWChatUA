local MAX_LEN = 280
local COLS = 112
local ROWS = 8
local CELL_SIZE = 3
local ROW0_DATA_CELLS = 106
local ROW_N_DATA_CELLS = 111

local cfg = {
    sendLoot = true,
    sendAllChatFrame = true,
    showQuickBar = true,
    roleIdx = 1,
    quickBarPos = nil,
}

local function SaveDB()
    WoWChatUADB = WoWChatUADB or {}
    WoWChatUADB.sendLoot = cfg.sendLoot
    WoWChatUADB.sendAllChatFrame = cfg.sendAllChatFrame
    WoWChatUADB.showQuickBar = cfg.showQuickBar
    WoWChatUADB.roleIdx = cfg.roleIdx
    WoWChatUADB.quickBarPos = cfg.quickBarPos
end

local bridge = CreateFrame("Frame", "WoWChatUABridge", UIParent)
bridge:SetIgnoreParentScale(true)
bridge:SetFrameStrata("TOOLTIP")
bridge:SetFrameLevel(9999)
bridge:SetSize(COLS * CELL_SIZE, ROWS * CELL_SIZE)

local function UpdateBridgeAnchorAndScale()
    local _, screenHeight = GetPhysicalScreenSize()
    if screenHeight and screenHeight > 0 then
        bridge:SetScale(768 / screenHeight)
    end
    bridge:ClearAllPoints()
    local anchor = ChatFrame1 or UIParent
    bridge:SetPoint("TOPLEFT", anchor, "TOPLEFT", 4, -4)
end
UpdateBridgeAnchorAndScale()

local grid = {}
for row = 0, ROWS - 1 do
    grid[row] = {}
    for col = 0, COLS - 1 do
        local tex = bridge:CreateTexture(nil, "OVERLAY")
        tex:SetSize(CELL_SIZE, CELL_SIZE)
        tex:SetPoint("TOPLEFT", bridge, "TOPLEFT", col * CELL_SIZE, -row * CELL_SIZE)
        if tex.SetSnapToPixelGrid then tex:SetSnapToPixelGrid(true) end
        if tex.SetTexelSnappingBias then tex:SetTexelSnappingBias(0) end
        tex:SetColorTexture(0, 0, 0, 1)
        grid[row][col] = tex
    end
end

grid[0][0]:SetColorTexture(0, 1, 0, 1)
grid[0][1]:SetColorTexture(1, 0, 1, 1)
grid[0][COLS - 1]:SetColorTexture(0, 1, 1, 1)

local ROW_ANCHOR_COLORS = { { 1, 1, 0 }, { 0, 1, 1 }, { 1, 0, 1 } }
for row = 1, ROWS - 1 do
    local c = ROW_ANCHOR_COLORS[((row - 1) % 3) + 1]
    grid[row][0]:SetColorTexture(c[1], c[2], c[3], 1)
end

local STATE_COLORS = {
    { 1, 0, 0 }, { 0, 0, 1 }, { 1, 1, 0 },
    { 0, 1, 1 }, { 1, 0, 1 }, { 1, 1, 1 },
}
local stateIdx = 0

local CHANNEL_IDS = {
    CHAT_MSG_LOOT = 0,
    CHAT_MSG_MONEY = 0,
    CHAT_MSG_SYSTEM = 0,
    CHAT_MSG_COMBAT_XP_GAIN = 0,
    CHAT_MSG_COMBAT_FACTION_CHANGE = 0,
    CHAT_MSG_SKILL = 0,
    CHAT_MSG_SAY = 1,
    CHAT_MSG_EMOTE = 1,
    CHAT_MSG_TEXT_EMOTE = 1,
    CHAT_MSG_MONSTER_SAY = 1,
    CHAT_MSG_MONSTER_EMOTE = 1,
    CHAT_MSG_MONSTER_WHISPER = 1,
    CHAT_MSG_YELL = 2,
    CHAT_MSG_MONSTER_YELL = 2,
    CHAT_MSG_PARTY = 3,
    CHAT_MSG_PARTY_LEADER = 3,
    CHAT_MSG_GUILD = 4,
    CHAT_MSG_OFFICER = 4,
    CHAT_MSG_WHISPER = 5,
    CHAT_MSG_WHISPER_INFORM = 5,
    CHAT_MSG_CHANNEL = 6,
    CHAT_MSG_RAID = 7,
    CHAT_MSG_RAID_LEADER = 7,
    CHAT_MSG_RAID_WARNING = 7,
    CHAT_MSG_INSTANCE_CHAT = 7,
    CHAT_MSG_INSTANCE_CHAT_LEADER = 7,
}

local HIGH_PRIORITY_CH = { [3] = true, [4] = true, [5] = true, [7] = true }

local CLASS_CODES = {
    WARRIOR = "WA", PALADIN = "PA", HUNTER = "HU", ROGUE = "RO",
    PRIEST = "PR", SHAMAN = "SH", MAGE = "MA", WARLOCK = "WL",
    DRUID = "DR", DEATHKNIGHT = "DK", MONK = "MO", DEMONHUNTER = "DH",
}

local HEX_TO_RARITY = {
    ["9d9d9d"] = "0", ["ffffff"] = "1", ["1eff00"] = "2", ["0070dd"] = "3",
    ["a335ee"] = "4", ["ff8000"] = "5", ["e6cc80"] = "6", ["00ccff"] = "7",
    ["ffff00"] = "q", ["ffd100"] = "q",
}

local function BitToVal(num, bitPos)
    return (math.floor(num / (2 ^ bitPos)) % 2 == 1) and 1 or 0
end

local function SetDataCell(k, r, g, b)
    if k < ROW0_DATA_CELLS then
        grid[0][4 + k]:SetColorTexture(r, g, b, 1)
    else
        local rem = k - ROW0_DATA_CELLS
        local row = 1 + math.floor(rem / ROW_N_DATA_CELLS)
        local col = 1 + (rem % ROW_N_DATA_CELLS)
        if row < ROWS then
            grid[row][col]:SetColorTexture(r, g, b, 1)
        end
    end
end

-- Безпечна обрізка UTF-8, щоб не розрізати 2-байтові літери кирилиці навпіл
local function SafeUtf8Truncate(str, maxBytes)
    if #str <= maxBytes then
        return str
    end
    local limit = maxBytes - 3
    if limit < 1 then
        return ""
    end
    local i = limit
    while i > 0 do
        local b = string.byte(str, i)
        if b < 128 then
            break
        elseif b >= 192 then
            i = i - 1
            break
        end
        i = i - 1
    end
    return str:sub(1, i) .. "..."
end

local function CleanWoWMarkup(msg)
    local clean = tostring(msg or "")
    clean = clean:gsub("|cnIQ(%d):|H.-|h%[(.-)%]|h|r", "~%1[%2]")
    clean = clean:gsub("|cnIQ(%d):%[(.-)%]", "~%1[%2]")
    clean = clean:gsub("|c%x%x(%x%x%x%x%x%x)|H.-|h%[(.-)%]|h|r", function(hex, name)
        local code = HEX_TO_RARITY[string.lower(hex)] or "1"
        return "~" .. code .. "[" .. name .. "]"
    end)
    clean = clean:gsub("|c%x%x(%x%x%x%x%x%x)%[(.-)%]|r", function(hex, name)
        local code = HEX_TO_RARITY[string.lower(hex)] or "1"
        return "~" .. code .. "[" .. name .. "]"
    end)
    clean = clean:gsub("|H.-|h%[(.-)%]|h", "~q[%1]")
    clean = clean:gsub("|H.-|h(.-)|h", "%1")
    clean = clean:gsub("|cn[^:]+:", "")
    clean = clean:gsub("|c%x%x%x%x%x%x%x%x", "")
    clean = clean:gsub("|r", "")
    clean = clean:gsub("|T.-|t", "")
    clean = clean:gsub("|A.-|a", "")
    clean = clean:gsub("^%s+", ""):gsub("%s+$", "")
    return clean
end

local function EncodePacket(channelId, text)
    text = SafeUtf8Truncate(text, MAX_LEN)
    stateIdx = (stateIdx % #STATE_COLORS) + 1
    local c = STATE_COLORS[stateIdx]
    grid[0][2]:SetColorTexture(c[1], c[2], c[3], 1)

    grid[0][3]:SetColorTexture(
        BitToVal(channelId, 2),
        BitToVal(channelId, 1),
        BitToVal(channelId, 0),
        1
    )

    local len = math.min(#text, MAX_LEN)
    for i = 1, MAX_LEN do
        local byteVal = (i <= len) and string.byte(text, i) or 0
        local baseK = (i - 1) * 3
        SetDataCell(baseK,     BitToVal(byteVal, 7), BitToVal(byteVal, 6), BitToVal(byteVal, 5))
        SetDataCell(baseK + 1, BitToVal(byteVal, 4), BitToVal(byteVal, 3), BitToVal(byteVal, 2))
        SetDataCell(baseK + 2, BitToVal(byteVal, 1), BitToVal(byteVal, 0), 0)
    end
end

-- Пріоритетна черга: Шепіт / Група / Гільдія / Рейд завжди йдуть першими
local highQueue = {}
local lowQueue = {}
local elapsedAcc = 0
local playerSent = false

local function EnqueuePacket(chId, text, forceHigh)
    if forceHigh or HIGH_PRIORITY_CH[chId] then
        table.insert(highQueue, { ch = chId, text = text })
        if #highQueue > 40 then
            table.remove(highQueue, 1)
        end
    else
        table.insert(lowQueue, { ch = chId, text = text })
        while #lowQueue > 15 do
            table.remove(lowQueue, 1)
        end
    end
end

local recentSent = {}
local function MarkRecent(rawClean)
    local norm = rawClean:gsub("~[0-7q]%[", "["):lower()
    recentSent[norm] = GetTime()
end

local function IsRecentlySent(rawClean)
    local now = GetTime()
    local norm = rawClean:gsub("~[0-7q]%[", "["):lower()
    for k, ts in pairs(recentSent) do
        if now - ts > 2.5 then
            recentSent[k] = nil
        elseif norm == k or (#k >= 4 and norm:find(k, 1, true)) then
            return true
        end
    end
    return false
end

local lastInfoText = ""
local lastInfoTime = 0
local lastInfoCount = 1

local function FormatRepeatedInfo(clean)
    local now = GetTime()
    if clean == lastInfoText and (now - lastInfoTime) <= 6.0 then
        lastInfoCount = lastInfoCount + 1
        lastInfoTime = now
        return clean .. " (x" .. lastInfoCount .. ")"
    else
        lastInfoText = clean
        lastInfoTime = now
        lastInfoCount = 1
        return clean
    end
end

local function IsFormattedChatLine(clean)
    local noRarity = clean:gsub("^~[0-7q]", "")
    if noRarity:match("^%[%d+%.") then return true end
    if noRarity:match("^%[(Party|Party Leader|Guild|Officer|Raid|Raid Leader|Raid Warning|Instance|Whisper)%]") then
        return true
    end
    return false
end

local ROLE_PRESETS = {
    {
        role = "ДД",
        phrases = {
            { label = "Сек",   text = "One sec pls" },
            { label = "Готов", text = "Ready!" },
            { label = "Адди!", text = "Adds / Patrol! Careful!" },
            { label = "Хіл!",  text = "Need heal!" },
            { label = "Мана",  text = "OOM, mana break pls" },
            { label = "Рес",   text = "Res pls" },
            { label = "ГГ",    text = "Thanks for the group, gg!" },
        },
    },
    {
        role = "Танк",
        phrases = {
            { label = "Пулю",  text = "Pulling now!" },
            { label = "Череп", text = "Focus skull pls!" },
            { label = "Агро",  text = "Wait a sec for threat pls" },
            { label = "Мана?", text = "Healer mana ok? Ready?" },
            { label = "Адди!", text = "Patrol / Adds! Careful!" },
            { label = "Сек",   text = "One sec pls" },
            { label = "ГГ",    text = "Thanks for the run, gg!" },
        },
    },
    {
        role = "Хіл",
        phrases = {
            { label = "Мана",  text = "OOM, mana break pls!" },
            { label = "П'ю",   text = "Drinking, wait a sec!" },
            { label = "Стоп",  text = "Wait, don't pull yet!" },
            { label = "Дисп",  text = "Dispelled / cleansing!" },
            { label = "Рес",   text = "Resurrecting, wait pls" },
            { label = "Готов", text = "Mana full, ready!" },
            { label = "ГГ",    text = "Thanks for the group, gg!" },
        },
    },
}

local function SendQuickChat(text)
    local chatType = "SAY"
    if IsInRaid and IsInRaid() then
        chatType = "RAID"
    elseif IsInGroup and IsInGroup() then
        chatType = "PARTY"
    end
    SendChatMessage(text, chatType)
end

local quickBar = CreateFrame("Frame", "WoWChatUAQuickBar", UIParent, "BackdropTemplate")
quickBar:SetFrameStrata("HIGH")
quickBar:SetSize(382, 24)
quickBar:SetPoint("BOTTOMLEFT", UIParent, "BOTTOMLEFT", 14, 248)
quickBar:SetMovable(true)
quickBar:EnableMouse(true)
quickBar:SetClampedToScreen(true)
quickBar:RegisterForDrag("LeftButton")

local function SaveQuickBarPos()
    local point, _, relPoint, x, y = quickBar:GetPoint()
    if point and relPoint then
        cfg.quickBarPos = { point = point, relPoint = relPoint, x = x, y = y }
        SaveDB()
    end
end

quickBar:SetScript("OnDragStart", function(self) self:StartMoving() end)
quickBar:SetScript("OnDragStop", function(self) self:StopMovingOrSizing(); SaveQuickBarPos() end)

if quickBar.SetBackdrop then
    quickBar:SetBackdrop({
        bgFile = "Interface\\Buttons\\WHITE8X8",
        edgeFile = "Interface\\Buttons\\WHITE8X8",
        edgeSize = 1,
    })
    quickBar:SetBackdropColor(0.06, 0.05, 0.04, 0.88)
    quickBar:SetBackdropBorderColor(0.54, 0.42, 0.22, 0.95)
end

local handle = CreateFrame("Button", nil, quickBar, "BackdropTemplate")
handle:SetSize(18, 18)
handle:SetPoint("LEFT", quickBar, "LEFT", 4, 0)
if handle.SetBackdrop then
    handle:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 1 })
    handle:SetBackdropColor(0.24, 0.18, 0.10, 0.95)
    handle:SetBackdropBorderColor(0.54, 0.42, 0.22, 0.9)
end
local hText = handle:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
hText:SetPoint("CENTER", handle, "CENTER", 0, 0)
hText:SetText("::")
hText:SetTextColor(1, 0.82, 0)
handle:RegisterForDrag("LeftButton")
handle:SetScript("OnDragStart", function() quickBar:StartMoving() end)
handle:SetScript("OnDragStop", function() quickBar:StopMovingOrSizing(); SaveQuickBarPos() end)

local roleBtn = CreateFrame("Button", nil, quickBar, "BackdropTemplate")
roleBtn:SetSize(38, 18)
roleBtn:SetPoint("LEFT", quickBar, "LEFT", 25, 0)
if roleBtn.SetBackdrop then
    roleBtn:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 1 })
    roleBtn:SetBackdropColor(0.28, 0.20, 0.08, 0.95)
    roleBtn:SetBackdropBorderColor(0.75, 0.58, 0.25, 1)
end
local roleText = roleBtn:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
roleText:SetPoint("CENTER", roleBtn, "CENTER", 0, 0)
roleText:SetTextColor(1, 0.92, 0.5)

local phraseButtons = {}
local xOffset = 66
for i = 1, 7 do
    local btn = CreateFrame("Button", nil, quickBar, "BackdropTemplate")
    btn:SetSize(42, 18)
    btn:SetPoint("LEFT", quickBar, "LEFT", xOffset, 0)
    if btn.SetBackdrop then
        btn:SetBackdrop({ bgFile = "Interface\\Buttons\\WHITE8X8", edgeFile = "Interface\\Buttons\\WHITE8X8", edgeSize = 1 })
        btn:SetBackdropColor(0.18, 0.14, 0.09, 0.95)
        btn:SetBackdropBorderColor(0.45, 0.35, 0.18, 0.9)
    end
    local fs = btn:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    fs:SetPoint("CENTER", btn, "CENTER", 0, 0)
    fs:SetTextColor(1, 0.82, 0)
    btn.labelFS = fs
    btn.phraseText = ""

    btn:RegisterForDrag("LeftButton")
    btn:SetScript("OnDragStart", function() if IsShiftKeyDown() then quickBar:StartMoving() end end)
    btn:SetScript("OnDragStop", function() quickBar:StopMovingOrSizing(); SaveQuickBarPos() end)
    btn:SetScript("OnEnter", function(self)
        if self.SetBackdropColor then self:SetBackdropColor(0.32, 0.24, 0.13, 1) end
        GameTooltip:SetOwner(self, "ANCHOR_TOP")
        GameTooltip:SetText(self.phraseText, 1, 1, 1)
        GameTooltip:Show()
    end)
    btn:SetScript("OnLeave", function(self)
        if self.SetBackdropColor then self:SetBackdropColor(0.18, 0.14, 0.09, 0.95) end
        GameTooltip:Hide()
    end)
    btn:SetScript("OnClick", function(self)
        if not IsShiftKeyDown() and self.phraseText ~= "" then
            SendQuickChat(self.phraseText)
        end
    end)

    phraseButtons[i] = btn
    xOffset = xOffset + 45
end

local function ApplyRolePreset()
    local idx = tonumber(cfg.roleIdx) or 1
    if idx < 1 or idx > #ROLE_PRESETS then idx = 1 end
    cfg.roleIdx = idx
    local preset = ROLE_PRESETS[idx]
    roleText:SetText(preset.role)
    for i, btn in ipairs(phraseButtons) do
        local p = preset.phrases[i]
        btn.labelFS:SetText(p.label)
        btn.phraseText = p.text
    end
end
ApplyRolePreset()

roleBtn:SetScript("OnClick", function()
    cfg.roleIdx = (cfg.roleIdx % #ROLE_PRESETS) + 1
    ApplyRolePreset()
    SaveDB()
end)

local optPanel = CreateFrame("Frame", "WoWChatUAOptionsPanel")
optPanel.name = "WoWChatUA"

local title = optPanel:CreateFontString(nil, "ARTWORK", "GameFontNormalLarge")
title:SetPoint("TOPLEFT", 16, -16)
title:SetText("WoWChatUA — Перекладач чату")

local sub = optPanel:CreateFontString(nil, "ARTWORK", "GameFontHighlightSmall")
sub:SetPoint("TOPLEFT", title, "BOTTOMLEFT", 0, -6)
sub:SetText("Налаштування теми, шрифту та прозорості відкриваються через F9 -> ⚙ на самому оверлеї.")

local function MakeCheckbox(label, yOff, initialVal, onChange)
    local cb = CreateFrame("CheckButton", nil, optPanel, "InterfaceOptionsCheckButtonTemplate")
    cb:SetPoint("TOPLEFT", 16, yOff)
    cb.Text:SetText(" " .. label)
    cb:SetChecked(initialVal)
    cb:SetScript("OnClick", function(self)
        onChange(self:GetChecked() and true or false)
        SaveDB()
    end)
    return cb
end

local cbQuick = MakeCheckbox("Показувати панель швидких фраз у бою", -52, cfg.showQuickBar, function(val)
    cfg.showQuickBar = val
    if val then quickBar:Show() else quickBar:Hide() end
end)

local cbAll = MakeCheckbox("Перехоплювати решту повідомлень із чату (аддони, система)", -80, cfg.sendAllChatFrame, function(val)
    cfg.sendAllChatFrame = val
end)

local cbLoot = MakeCheckbox("Передавати лут і системні повідомлення", -108, cfg.sendLoot, function(val)
    cfg.sendLoot = val
end)

local resetBtn = CreateFrame("Button", nil, optPanel, "UIPanelButtonTemplate")
resetBtn:SetSize(220, 24)
resetBtn:SetPoint("TOPLEFT", 18, -148)
resetBtn:SetText("Скинути позицію панелі фраз")
resetBtn:SetScript("OnClick", function()
    cfg.quickBarPos = nil
    quickBar:ClearAllPoints()
    quickBar:SetPoint("BOTTOMLEFT", UIParent, "BOTTOMLEFT", 14, 248)
    quickBar:Show()
    cfg.showQuickBar = true
    cbQuick:SetChecked(true)
    SaveDB()
end)

if Settings and Settings.RegisterCanvasLayoutCategory then
    local category = Settings.RegisterCanvasLayoutCategory(optPanel, "WoWChatUA")
    Settings.RegisterAddOnCategory(category)
elseif InterfaceOptions_AddCategory then
    InterfaceOptions_AddCategory(optPanel)
end

local function ApplySavedState()
    cbQuick:SetChecked(cfg.showQuickBar)
    cbAll:SetChecked(cfg.sendAllChatFrame)
    cbLoot:SetChecked(cfg.sendLoot)
    if cfg.showQuickBar then quickBar:Show() else quickBar:Hide() end
    if cfg.quickBarPos and cfg.quickBarPos.point then
        quickBar:ClearAllPoints()
        quickBar:SetPoint(
            cfg.quickBarPos.point,
            UIParent,
            cfg.quickBarPos.relPoint or cfg.quickBarPos.point,
            cfg.quickBarPos.x or 14,
            cfg.quickBarPos.y or 248
        )
    end
    ApplyRolePreset()
end

local listener = CreateFrame("Frame")
for ev, _ in pairs(CHANNEL_IDS) do
    listener:RegisterEvent(ev)
end
listener:RegisterEvent("ADDON_LOADED")
listener:RegisterEvent("PLAYER_ENTERING_WORLD")
listener:RegisterEvent("DISPLAY_SIZE_CHANGED")
listener:RegisterEvent("UI_SCALE_CHANGED")

listener:SetScript("OnEvent", function(self, event, msg, author, ...)
    if event == "ADDON_LOADED" then
        if msg == "WoWChatUA" then
            WoWChatUADB = WoWChatUADB or {}
            if WoWChatUADB.sendLoot ~= nil then cfg.sendLoot = WoWChatUADB.sendLoot end
            if WoWChatUADB.sendAllChatFrame ~= nil then cfg.sendAllChatFrame = WoWChatUADB.sendAllChatFrame end
            if WoWChatUADB.showQuickBar ~= nil then cfg.showQuickBar = WoWChatUADB.showQuickBar end
            if WoWChatUADB.roleIdx ~= nil then cfg.roleIdx = WoWChatUADB.roleIdx end
            if WoWChatUADB.quickBarPos ~= nil then cfg.quickBarPos = WoWChatUADB.quickBarPos end
            ApplySavedState()
        end
        return
    end

    if event == "DISPLAY_SIZE_CHANGED" or event == "UI_SCALE_CHANGED" then
        UpdateBridgeAnchorAndScale()
        return
    end

    if event == "PLAYER_ENTERING_WORLD" then
        UpdateBridgeAnchorAndScale()
        if not playerSent then
            playerSent = true
            local pName = UnitName("player")
            if pName and pName ~= "" then
                EnqueuePacket(0, "@PLAYER:" .. pName, true)
            end
        end
        return
    end

    if not msg or msg == "" then return end
    local chId = CHANNEL_IDS[event]
    if chId == nil then return end
    if chId == 0 and not cfg.sendLoot then return end

    local clean = CleanWoWMarkup(msg)
    if clean == "" then return end

    MarkRecent(clean)

    local payload
    if chId == 0 then
        payload = FormatRepeatedInfo(clean)
    elseif event == "CHAT_MSG_TEXT_EMOTE" or event == "CHAT_MSG_MONSTER_EMOTE" then
        payload = clean
    else
        local shortAuthor = (author and author:match("^([^-]+)")) or author or ""
        local classPrefix = ""
        local guid = select(10, ...)
        if guid and type(guid) == "string" and guid ~= "" and GetPlayerInfoByGUID then
            local ok, _, engClass = pcall(GetPlayerInfoByGUID, guid)
            if ok and engClass and CLASS_CODES[engClass] then
                classPrefix = "^" .. CLASS_CODES[engClass] .. "^"
            end
        end
        local outPrefix = (event == "CHAT_MSG_WHISPER_INFORM") and "@OUT:" or ""
        payload = (shortAuthor ~= "") and (outPrefix .. classPrefix .. shortAuthor .. ": " .. clean) or clean
    end

    EnqueuePacket(chId, payload, false)
end)

if ChatFrame1 and hooksecurefunc then
    hooksecurefunc(ChatFrame1, "AddMessage", function(self, text, ...)
        if not cfg.sendAllChatFrame or not text or type(text) ~= "string" then return end
        if text:find("[WoWChatUA]", 1, true) then return end
        local clean = CleanWoWMarkup(text)
        clean = clean:gsub("^%d%d:%d%d%s+", "")
        if clean == "" or IsFormattedChatLine(clean) or IsRecentlySent(clean) then return end
        MarkRecent(clean)
        EnqueuePacket(0, FormatRepeatedInfo(clean), false)
    end)
end

listener:SetScript("OnUpdate", function(self, elapsed)
    if #highQueue == 0 and #lowQueue == 0 then
        elapsedAcc = 0.16
        return
    end
    elapsedAcc = elapsedAcc + elapsed
    if elapsedAcc >= 0.16 then
        elapsedAcc = 0
        local item
        if #highQueue > 0 then
            item = table.remove(highQueue, 1)
        else
            item = table.remove(lowQueue, 1)
        end
        EncodePacket(item.ch, item.text)
    end
end)

SLASH_WOWCHATUA1 = "/ua"
SlashCmdList["WOWCHATUA"] = function()
    if quickBar:IsShown() then
        quickBar:Hide()
        cfg.showQuickBar = false
        cbQuick:SetChecked(false)
        SaveDB()
        print("|cffffd100[WoWChatUA]|r Панель швидких фраз сховано (/ua — показати).")
    else
        quickBar:Show()
        cfg.showQuickBar = true
        cbQuick:SetChecked(true)
        SaveDB()
        print("|cffffd100[WoWChatUA]|r Панель швидких фраз показано.")
    end
end

print("|cffffd100[WoWChatUA]|r |cff00ff00Чат-міст v2.0 активовано!|r")
