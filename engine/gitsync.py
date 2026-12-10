"""推送到 GitHub：失败自动重试 + 下次运行补推。

2026-12-10 加：当天 14:38 本机连不上 github.com（21 秒超时），原来的重试是立刻连试 3 次，
网络一断就全部失败，盘中提示算好了却一直没发布。现在：
  push_retry()  失败后等 15s/30s/60s/120s/240s 再试（共约 8 分钟），每次先 pull --rebase；
  catch_up()    本地有没推上去的提交就补推——run.py 每 5 分钟跑一次时先调用它，
                所以即使 8 分钟都不通，网络一恢复下一轮也会自动发出去。
"""
import os
import subprocess
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WAITS = (15, 30, 60, 120, 240)


def git(*args):
    return subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, text=True, encoding="utf-8")


def wait_lock(max_s=300):
    """别的任务正在提交时等它（最多 5 分钟）"""
    lock = os.path.join(ROOT, ".git", "index.lock")
    t = time.time()
    while os.path.exists(lock) and time.time() - t < max_s:
        time.sleep(5)


def ahead():
    """本地比 GitHub 多几个提交（按上次联网时记下的远端位置算，不需要联网）"""
    r = git("rev-list", "--count", "@{u}..HEAD")
    try:
        return int(r.stdout.strip())
    except ValueError:
        return 0


def push_retry(log, msg, waits=WAITS):
    r = git("push")
    if r.returncode == 0:
        log("已推送：%s" % msg); return True
    for i, w in enumerate(waits):
        log("推送失败，%d 秒后第 %d 次重试：%s" % (w, i + 1, (r.stderr or "").strip()[-160:]))
        time.sleep(w)
        wait_lock()
        git("pull", "--rebase", "--autostash")
        r = git("push")
        if r.returncode == 0:
            log("已推送（第 %d 次重试）：%s" % (i + 1, msg)); return True
    log("推送失败，留到下次运行补推：%s" % (r.stderr or "").strip()[-300:])
    return False


def catch_up(log):
    n = ahead()
    if n:
        log("发现 %d 个提交还没推到 GitHub，补推" % n)
        wait_lock()
        git("pull", "--rebase", "--autostash")
        return push_retry(log, "补推 %d 个提交" % n, waits=(15, 30))
    return True
