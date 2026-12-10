# Reminder calendar: weekly refresh of index-futures delivery days (re-check holidays/postponements, add new months).
$repo = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Definition)
Set-Location $repo
$py = "C:\Users\cindy\AppData\Local\Programs\Python\Python312\python.exe"
$env:PYTHONUTF8 = "1"
& $py "engine\deliv_cal.py" *>> "cache\deliv_task.log"
