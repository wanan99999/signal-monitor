# Register the "SignalFomc0Cal" scheduled task: every Monday 08:25 Beijing time.
# Run once (normal PowerShell):
#   powershell -ExecutionPolicy Bypass -File D:\signal-monitor\tasks\setup_fomc0.ps1
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Definition
$script = Join-Path $here "run_fomc0.ps1"
$taskName = "SignalFomc0Cal"
$offset = [System.TimeZoneInfo]::Local.GetUtcOffset((Get-Date))

$bjNow = (Get-Date).ToUniversalTime().AddHours(8)
$days = ((1 - [int]$bjNow.DayOfWeek) + 7) % 7
$bjMon = $bjNow.Date.AddDays($days).AddHours(8 + 25 / 60)
$local = $bjMon.AddHours(-8).Add($offset)

$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $local.DayOfWeek -At $local.ToString("HH:mm")
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`""
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "Reminder calendar: weekly Fed decision-day info refresh" -Force | Out-Null

Write-Host ("Beijing Monday 08:25 == local " + $local.DayOfWeek + " " + $local.ToString("HH:mm"))
Write-Host ("Registered '" + $taskName + "'.")
