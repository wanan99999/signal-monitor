# Register the "SignalDelivCal" scheduled task: every Monday 08:30 Beijing time.
# Run once (normal PowerShell):
#   powershell -ExecutionPolicy Bypass -File D:\signal-monitor\tasks\setup_deliv.ps1
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Definition
$script = Join-Path $here "run_deliv.ps1"
$taskName = "SignalDelivCal"
$offset = [System.TimeZoneInfo]::Local.GetUtcOffset((Get-Date))

# next Monday 08:30 Beijing (UTC+8), converted to local time
$utcNow = (Get-Date).ToUniversalTime()
$bjNow = $utcNow.AddHours(8)
$days = ((1 - [int]$bjNow.DayOfWeek) + 7) % 7
$bjMon = $bjNow.Date.AddDays($days).AddHours(8.5)
$local = $bjMon.AddHours(-8).Add($offset)

$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $local.DayOfWeek -At $local.ToString("HH:mm")
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`""
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "Reminder calendar: weekly index-futures delivery day refresh" -Force | Out-Null

Write-Host ("Machine timezone : " + [System.TimeZoneInfo]::Local.Id + " (UTC" + $offset.ToString() + ")")
Write-Host ("Beijing Monday 08:30 == local " + $local.DayOfWeek + " " + $local.ToString("HH:mm"))
Write-Host ("Registered '" + $taskName + "'.")
