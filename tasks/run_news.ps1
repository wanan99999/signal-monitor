# Reminder calendar: check CLS telegraph for PBoC reverse-repo announcements, update data\calendar.json and push.
$repo = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Definition)
Set-Location $repo
$py = "C:\Users\cindy\AppData\Local\Programs\Python\Python312\python.exe"
$env:PYTHONUTF8 = "1"
& $py "engine\news_cal.py" *>> "cache\news_task.log"
