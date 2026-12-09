# Register the "SignalNewsCal" scheduled task (reminder calendar news check).
# Beijing times: 08:40, 17:10, 17:40, 18:30, 21:00 (PBoC reverse-repo notices usually come out around 17:00).
# Run once (normal PowerShell):
#   powershell -ExecutionPolicy Bypass -File D:\signal-monitor\tasks\setup_news.ps1
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Definition
$script = Join-Path $here "run_news.ps1"
$taskName = "SignalNewsCal"
$offset = [System.TimeZoneInfo]::Local.GetUtcOffset((Get-Date))

$times = @("08:40", "17:10", "17:40", "18:30", "21:00")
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
    -Description "Reminder calendar: PBoC reverse-repo news check" -Force | Out-Null

Write-Host ("Machine timezone : " + [System.TimeZoneInfo]::Local.Id + " (UTC" + $offset.ToString() + ")")
Write-Host ("Beijing -> local : " + ($local -join ", "))
Write-Host ("Registered '" + $taskName + "'.")
