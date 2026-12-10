# Register the "SignalHolidayCal" scheduled task: every Friday 18:30 Beijing time.
# Run once (normal PowerShell):
#   powershell -ExecutionPolicy Bypass -File D:\signal-monitor\tasks\setup_holiday.ps1
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Definition
$script = Join-Path $here "run_holiday.ps1"
$taskName = "SignalHolidayCal"
$offset = [System.TimeZoneInfo]::Local.GetUtcOffset((Get-Date))

# next Friday 18:30 Beijing (UTC+8), converted to local time
$utcNow = (Get-Date).ToUniversalTime()
$bjNow = $utcNow.AddHours(8)
$days = ((5 - [int]$bjNow.DayOfWeek) + 7) % 7
$bjFri = $bjNow.Date.AddDays($days).AddHours(18.5)
$local = $bjFri.AddHours(-8).Add($offset)

$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $local.DayOfWeek -At $local.ToString("HH:mm")
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`""
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "Reminder calendar: weekly short-holiday pre-day refresh" -Force | Out-Null

Write-Host ("Machine timezone : " + [System.TimeZoneInfo]::Local.Id + " (UTC" + $offset.ToString() + ")")
Write-Host ("Beijing Friday 18:30 == local " + $local.DayOfWeek + " " + $local.ToString("HH:mm"))
Write-Host ("Registered '" + $taskName + "'.")
