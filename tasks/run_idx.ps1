# Reminder calendar: after each close, save SSE / ChiNext / STAR daily changes for the day-detail popup.
$repo = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Definition)
Set-Location $repo
$py = "C:\Users\cindy\AppData\Local\Programs\Python\Python312\python.exe"
$env:PYTHONUTF8 = "1"
& $py "engine\idx_cal.py" *>> "cache\idx_task.log"
