# Register the "SignalUsDropCal" scheduled task: every Beijing weekday 08:40 and 09:10 (before the open).
# Run once (normal PowerShell):
#   powershell -ExecutionPolicy Bypass -File D:\signal-monitor\tasks\setup_usdrop.ps1
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Definition
$script = Join-Path $here "run_usdrop.ps1"
$taskName = "SignalUsDropCal"
$offset = [System.TimeZoneInfo]::Local.GetUtcOffset((Get-Date))

$bjNow = (Get-Date).ToUniversalTime().AddHours(8)
$days = ((1 - [int]$bjNow.DayOfWeek) + 7) % 7
$triggers = @()
$desc = @()
foreach ($hm in @(@(8, 40), @(9, 10))) {
    $bjMon = $bjNow.Date.AddDays($days).AddHours($hm[0] + $hm[1] / 60)
    $localDays = @()
    for ($i = 0; $i -lt 5; $i++) { $localDays += $bjMon.AddDays($i).AddHours(-8).Add($offset).DayOfWeek }
    $local = $bjMon.AddHours(-8).Add($offset)
    $triggers += New-ScheduledTaskTrigger -Weekly -DaysOfWeek $localDays -At $local.ToString("HH:mm")
    $desc += ("Beijing Mon-Fri " + $hm[0] + ":" + ("{0:D2}" -f $hm[1]) + " == local " + ($localDays -join ",") + " " + $local.ToString("HH:mm"))
}
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`""
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $triggers -Settings $settings `
    -Description "Reminder calendar: US overnight drop by market stage" -Force | Out-Null

$desc | ForEach-Object { Write-Host $_ }
Write-Host ("Registered '" + $taskName + "'.")
