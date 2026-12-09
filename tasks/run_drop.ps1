# Reminder calendar: Shanghai index big-drop check (14:40 intraday guess, 15:30 close confirm); updates data/calendar.json and pushes.
$repo = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Definition)
Set-Location $repo
$py = "C:\Users\cindy\AppData\Local\Programs\Python\Python312\python.exe"
$env:PYTHONUTF8 = "1"
& $py "engine\drop_cal.py" *>> "cache\drop_task.log"
