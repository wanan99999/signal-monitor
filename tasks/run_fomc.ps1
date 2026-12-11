# Reminder calendar: weekly refresh of Fed (FOMC) decision next-day alerts (SSE down risk), from the Fed calendar + Sina trade calendar.
$repo = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Definition)
Set-Location $repo
$py = "C:\Users\cindy\AppData\Local\Programs\Python\Python312\python.exe"
$env:PYTHONUTF8 = "1"
& $py "engine\fomc_cal.py" *>> "cache\fomc_task.log"
