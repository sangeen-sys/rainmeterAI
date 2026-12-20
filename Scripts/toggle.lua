function Initialize()
    state = false
    lastQuestion = ""
    lastResponse = ""
    lastDocCount = ""
    responseLines = {}
    scrollOffset = 1
    visibleLines = 8
    Refresh()
end

function Update()
    Refresh()
    return 0
end

local function ReadFile(path)
    local f = io.open(path, "r")
    if not f then
        return nil
    end
    local content = f:read("*all")
    f:close()
    if content then
        content = content:gsub("\r\n", "\n"):gsub("%s+$", "")
    end
    return content
end

local function WrapLines(text, maxChars)
    local lines = {}
    if not text or text == "" then
        return lines
    end
    for rawLine in (text .. "\n"):gmatch("([^\n]*)\n") do
        if #rawLine <= maxChars then
            table.insert(lines, rawLine)
        else
            local current = ""
            for word in rawLine:gmatch("%S+") do
                if current == "" then
                    current = word
                elseif #current + 1 + #word <= maxChars then
                    current = current .. " " .. word
                else
                    table.insert(lines, current)
                    current = word
                end
            end
            if current ~= "" then
                table.insert(lines, current)
            end
        end
    end
    return lines
end

local function RenderResponse()
    local total = #responseLines
    if total == 0 then
        return
    end
    local maxStart = math.max(1, total - visibleLines + 1)
    if scrollOffset < 1 then
        scrollOffset = 1
    elseif scrollOffset > maxStart then
        scrollOffset = maxStart
    end

    local slice = {}
    local lastIdx = math.min(total, scrollOffset + visibleLines - 1)
    for i = scrollOffset, lastIdx do
        table.insert(slice, responseLines[i])
    end

    SKIN:Bang('!SetVariable', 'ResponseText', table.concat(slice, "\n"))
    if total > visibleLines then
        local page = math.ceil(scrollOffset / visibleLines)
        local pages = math.ceil(total / visibleLines)
        SKIN:Bang('!SetVariable', 'ScrollInfo', string.format("%d/%d", page, pages))
    else
        SKIN:Bang('!SetVariable', 'ScrollInfo', '')
    end
    SKIN:Bang('!UpdateMeter', 'ResponseText')
    SKIN:Bang('!UpdateMeter', 'ScrollInfo')
end

function ScrollUp()
    if #responseLines <= visibleLines then
        return
    end
    scrollOffset = math.max(1, scrollOffset - 2)
    RenderResponse()
    SKIN:Bang('!Redraw')
end

function ScrollDown()
    if #responseLines <= visibleLines then
        return
    end
    local maxStart = math.max(1, #responseLines - visibleLines + 1)
    scrollOffset = math.min(maxStart, scrollOffset + 2)
    RenderResponse()
    SKIN:Bang('!Redraw')
end

local function CountDocuments(chunksPath)
    local content = ReadFile(chunksPath)
    if not content or content == "" then
        return "0"
    end
    local seen = {}
    local count = 0
    for src in content:gmatch('"source"%s*:%s*"([^"]+)"') do
        if not seen[src] then
            seen[src] = true
            count = count + 1
        end
    end
    return tostring(count)
end

function SaveQuestionFromVar()
    local q = SKIN:GetVariable('QuestionText') or ''
    q = q:gsub("^%s+", ""):gsub("%s+$", "")
    if q == "" then
        SKIN:Bang('!SetVariable', 'QuestionText', 'Click here to type...')
        return
    end
    lastQuestion = q
    local basePath = SKIN:GetVariable('CURRENTPATH')
    local f = io.open(basePath .. 'backend\\data\\question.txt', 'w')
    if f then
        f:write(q)
        f:close()
    end
end

function Refresh()
    local basePath = SKIN:GetVariable('CURRENTPATH')
    local changed = false

    local q = ReadFile(basePath .. 'backend\\data\\question.txt')
    if q and q ~= "" and q ~= lastQuestion then
        lastQuestion = q
        SKIN:Bang('!SetVariable', 'QuestionText', q)
        SKIN:Bang('!UpdateMeter', 'QuestionText')
        changed = true
    end

    local resp = ReadFile(basePath .. 'backend\\data\\response.txt')
    if resp and resp ~= "" and resp ~= lastResponse then
        lastResponse = resp
        responseLines = WrapLines(resp, 46)
        scrollOffset = 1
        RenderResponse()
        changed = true
    end

    local docCount = CountDocuments(basePath .. 'backend\\data\\metadata\\chunks.json')
    if docCount ~= lastDocCount then
        lastDocCount = docCount
        SKIN:Bang('!SetVariable', 'DocumentCount', docCount)
        SKIN:Bang('!UpdateMeter', 'DocCount')
        changed = true
    end

    if changed then
        SKIN:Bang('!Redraw')
    end
end

local function RunScript(scriptName, args)
    local basePath = SKIN:GetVariable('CURRENTPATH')
    local progPath = SKIN:GetVariable('PROGRAMPATH')
    local configName = SKIN:GetVariable('CURRENTCONFIG')
    local pythonExe = basePath .. 'backend\\.Ragvenv\\Scripts\\pythonw.exe'
    local scriptPath = basePath .. 'backend\\' .. scriptName
    local cmd = string.format(
        '["%s" "%s" %s "--rainmeter" "%sRainmeter.exe" "--config" "%s"]',
        pythonExe, scriptPath, args, progPath, configName
    )
    SKIN:Bang(cmd)
end

function Toggle()

    if state == false then
        state = true

        SKIN:Bang('!SetVariable', 'AIState', 'Online')
        SKIN:Bang('!SetVariable', 'StatusColor', '80,255,80')
        SKIN:Bang('!SetVariable', 'ButtonText', 'Disable')
        lastResponse = ""
        SKIN:Bang('!SetVariable', 'ResponseText', 'Starting server...')
        SKIN:Bang('!SetVariable', 'ScrollInfo', '')
        RunScript('rag.py', '"--serve"')

    else

        state = false

        SKIN:Bang('!SetVariable', 'AIState', 'Offline')
        SKIN:Bang('!SetVariable', 'StatusColor', '255,80,80')
        SKIN:Bang('!SetVariable', 'ButtonText', 'Enable')
        RunScript('rag.py', '"--shutdown"')

    end

    SKIN:Bang('!UpdateMeter', 'Status')
    SKIN:Bang('!UpdateMeter', 'EnableText')
    SKIN:Bang('!UpdateMeter', 'ResponseText')
    SKIN:Bang('!UpdateMeter', 'ScrollInfo')
    SKIN:Bang('!Redraw')

end

function Ask()
    if state == false then
        SKIN:Bang('!SetVariable', 'ResponseText', 'AI is Offline. Click Enable first.')
        SKIN:Bang('!UpdateMeter', 'ResponseText')
        SKIN:Bang('!Redraw')
        return
    end

    lastResponse = ""
    responseLines = {}
    scrollOffset = 1
    SKIN:Bang('!SetVariable', 'ResponseText', 'Thinking...')
    SKIN:Bang('!SetVariable', 'ScrollInfo', '')
    SKIN:Bang('!UpdateMeter', 'ResponseText')
    SKIN:Bang('!UpdateMeter', 'ScrollInfo')
    SKIN:Bang('!Redraw')
    RunScript('rag.py', '"--ask"')
end

function AddPDF()
    if state == false then
        SKIN:Bang('!SetVariable', 'ResponseText', 'AI is Offline. Click Enable first.')
        SKIN:Bang('!UpdateMeter', 'ResponseText')
        SKIN:Bang('!Redraw')
        return
    end

    lastResponse = ""
    responseLines = {}
    scrollOffset = 1
    SKIN:Bang('!SetVariable', 'ResponseText', 'Selecting PDF...')
    SKIN:Bang('!SetVariable', 'ScrollInfo', '')
    SKIN:Bang('!UpdateMeter', 'ResponseText')
    SKIN:Bang('!UpdateMeter', 'ScrollInfo')
    SKIN:Bang('!Redraw')
    RunScript('picker.py', '"--mode" "pdf"')
end

function AddFolder()
    if state == false then
        SKIN:Bang('!SetVariable', 'ResponseText', 'AI is Offline. Click Enable first.')
        SKIN:Bang('!UpdateMeter', 'ResponseText')
        SKIN:Bang('!Redraw')
        return
    end

    lastResponse = ""
    responseLines = {}
    scrollOffset = 1
    SKIN:Bang('!SetVariable', 'ResponseText', 'Selecting folder...')
    SKIN:Bang('!SetVariable', 'ScrollInfo', '')
    SKIN:Bang('!UpdateMeter', 'ResponseText')
    SKIN:Bang('!UpdateMeter', 'ScrollInfo')
    SKIN:Bang('!Redraw')
    RunScript('picker.py', '"--mode" "folder"')
end

function SelectModel()
    RunScript('picker.py', '"--mode" "model"')
end

function ClearDatabase()
    lastQuestion = ""
    lastResponse = ""
    lastDocCount = "0"
    responseLines = {}
    scrollOffset = 1
    SKIN:Bang('!SetVariable', 'QuestionText', 'Click here to type...')
    SKIN:Bang('!SetVariable', 'ResponseText', 'Waiting for response...')
    SKIN:Bang('!SetVariable', 'DocumentCount', '0')
    SKIN:Bang('!SetVariable', 'ScrollInfo', '')
    SKIN:Bang('!UpdateMeter', 'QuestionText')
    SKIN:Bang('!UpdateMeter', 'ResponseText')
    SKIN:Bang('!UpdateMeter', 'DocCount')
    SKIN:Bang('!UpdateMeter', 'ScrollInfo')
    SKIN:Bang('!Redraw')
    RunScript('rag.py', '"--clear"')
end