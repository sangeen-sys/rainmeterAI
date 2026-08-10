function Initialize()
    state = false
end

function Toggle()

    if state == false then
        state = true

        SKIN:Bang('!SetVariable', 'AIState', 'Online')
        SKIN:Bang('!SetVariable', 'StatusColor', '80,255,80')
        SKIN:Bang('!SetVariable', 'ButtonText', 'Disable')

    else

        state = false

        SKIN:Bang('!SetVariable', 'AIState', 'Offline')
        SKIN:Bang('!SetVariable', 'StatusColor', '255,80,80')
        SKIN:Bang('!SetVariable', 'ButtonText', 'Enable')

    end

    SKIN:Bang('!UpdateMeter', 'Status')
    SKIN:Bang('!UpdateMeter', 'EnableText')
    SKIN:Bang('!Redraw')

end