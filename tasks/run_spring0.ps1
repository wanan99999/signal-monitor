# Reminder calendar: weekly refresh of Spring Festival info items (info only, no up/down call).
$repo = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Definition)
Set-Location $repo
$py = "C:\Users\cindy\AppData\Local\Programs\Python\Python312\python.exe"
$env:PYTHONUTF8 = "1"
& $py "engine\spring0_cal.py" *>> "cache\spring0_task.log"
