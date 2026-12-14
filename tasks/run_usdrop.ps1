# Reminder calendar: each Beijing weekday morning, mark US overnight drops (S&P 500 or Nasdaq down 1%+) by market stage.
$repo = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Definition)
Set-Location $repo
$py = "C:\Users\cindy\AppData\Local\Programs\Python\Python312\python.exe"
$env:PYTHONUTF8 = "1"
& $py "engine\usdrop_cal.py" *>> "cache\usdrop_task.log"
