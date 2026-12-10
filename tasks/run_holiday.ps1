# Reminder calendar: weekly refresh of short-holiday pre-day alerts (ChiNext down risk), from the Sina trade calendar.
$repo = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Definition)
Set-Location $repo
$py = "C:\Users\cindy\AppData\Local\Programs\Python\Python312\python.exe"
$env:PYTHONUTF8 = "1"
& $py "engine\holiday_cal.py" *>> "cache\holiday_task.log"
