# Reminder calendar: weekly refresh of month-start alerts (SSE up chance), from the Sina trade calendar.
$repo = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Definition)
Set-Location $repo
$py = "C:\Users\cindy\AppData\Local\Programs\Python\Python312\python.exe"
$env:PYTHONUTF8 = "1"
& $py "engine\month_cal.py" *>> "cache\month_task.log"
