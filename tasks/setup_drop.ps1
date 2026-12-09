# Register the "SignalDropCal" scheduled task (reminder calendar big-drop check).
# Beijing times: 14:40 (intraday guess) and 15:30 (close confirm).
# Run once (normal PowerShell):
#   powershell -ExecutionPolicy Bypass -File D:\signal-monitor\tasks\setup_drop.ps1
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Definition
$script = Join-Path $here "run_drop.ps1"
$taskName = "SignalDropCal"
$offset = [System.TimeZoneInfo]::Local.GetUtcOffset((Get-Date))

$times = @("14:40", "15:30")
$triggers = @()
$local = @()
foreach ($t in $times) {
    $p = $t.Split(":")
    $bj = (Get-Date -Hour ([int]$p[0]) -Minute ([int]$p[1]) -Second 0)
    $lt = $bj.AddHours(-8).Add($offset)
    $triggers += New-ScheduledTaskTrigger -Daily -At $lt.ToString("HH:mm")
    $local += ($t + " -> " + $lt.ToString("HH:mm"))
}
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`""
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $triggers -Settings $settings `
    -Description "Reminder calendar: Shanghai index big-drop check" -Force | Out-Null

Write-Host ("Machine timezone : " + [System.TimeZoneInfo]::Local.Id + " (UTC" + $offset.ToString() + ")")
Write-Host ("Beijing -> local : " + ($local -join ", "))
Write-Host ("Registered '" + $taskName + "'.")
