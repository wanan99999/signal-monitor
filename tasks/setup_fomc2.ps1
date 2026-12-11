# Register the "SignalFomc2Cal" scheduled task: every Beijing weekday 15:40 (after the close).
# Run once (normal PowerShell):
#   powershell -ExecutionPolicy Bypass -File D:\signal-monitor\tasks\setup_fomc2.ps1
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Definition
$script = Join-Path $here "run_fomc2.ps1"
$taskName = "SignalFomc2Cal"
$offset = [System.TimeZoneInfo]::Local.GetUtcOffset((Get-Date))

# Beijing Mon..Fri 15:40 converted to local weekdays/time
$bjNow = (Get-Date).ToUniversalTime().AddHours(8)
$days = ((1 - [int]$bjNow.DayOfWeek) + 7) % 7
$bjMon = $bjNow.Date.AddDays($days).AddHours(15 + 40 / 60)
$localDays = @()
for ($i = 0; $i -lt 5; $i++) { $localDays += $bjMon.AddDays($i).AddHours(-8).Add($offset).DayOfWeek }
$local = $bjMon.AddHours(-8).Add($offset)

$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $localDays -At $local.ToString("HH:mm")
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`""
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "Reminder calendar: Fed decision 2nd-day alert in SSE uptrend" -Force | Out-Null

Write-Host ("Beijing Mon-Fri 15:40 == local " + ($localDays -join ",") + " " + $local.ToString("HH:mm"))
Write-Host ("Registered '" + $taskName + "'.")
