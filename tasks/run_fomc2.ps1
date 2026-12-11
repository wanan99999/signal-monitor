# Reminder calendar: after each close, mark the 2nd trading day after a Fed decision red when SSE was in an uptrend.
$repo = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Definition)
Set-Location $repo
$py = "C:\Users\cindy\AppData\Local\Programs\Python\Python312\python.exe"
$env:PYTHONUTF8 = "1"
& $py "engine\fomc2_cal.py" *>> "cache\fomc2_task.log"
