import os
import base64
import json
import sys
import threading
import time
import subprocess

INTERVAL = 120
REMOTE = "origin"
BRANCH = "main"
GITHUB_URL = ""

class Watcher:
    def __init__(self, url, interval, remote, branch):
        self.url = url
        self.interval = interval
        self.remote = remote
        self.branch = branch

        self.watching = False

        self._thread = None
        self._stop_flag = threading.Event()

    def worker(self, url, interval, remote, branch):
        subprocess.run(["git", "fetch", remote], check=True)

        result = subprocess.run(
            ["git", "rev-list", "--count", f"{branch}..{remote}/{branch}"],
            capture_output=True,
            text=True,
            check=True
        )

        behind_by = int(result.stdout.strip())
        if behind_by == 0:
            print("Up to date.")
        else:
            subprocess.run(["systemctl", "stop", "asterisk-helper"], check=True)
            subprocess.run(["systemctl", "stop", "asterisk"], check=True)
            subprocess.run(["git", "pull"], check=True)

            subprocess.run(["rm", "-f", "/etc/asterisk/extensions.conf"], check=True)
            subprocess.run(["cp", "./config/extensions.conf", "/etc/asterisk/"], check=True)

            subprocess.run(["rm", "-f", "/etc/asterisk/pjsip.conf"], check=True)
            subprocess.run(["cp", "./config/pjsip.conf", "/etc/asterisk/"], check=True)
            
            subprocess.run(["rm", "-f", "/etc/asterisk/http.conf"], check=True)
            subprocess.run(["cp", "./config/http.conf", "/etc/asterisk/"], check=True)
            
            subprocess.run(["systemctl", "start", "asterisk"], check=True)
            subprocess.run(["systemctl", "start", "asterisk-helper"], check=True)

            subprocess.run(["asterisk", "-rx", "dialplan reload"], check=True)

    def start(self):
        if self._thread is None or not self._thread.is_alive():
            self._stop_flag.clear()
            self._thread = threading.Thread(
                target=self.worker,
                args=(self.url, self.interval, self.remote, self.branch),
                daemon=True
            )
            self._thread.start()
            self.watching = True
            print("Watching for changes")

    def stop(self):
        self._stop_flag.set()
        self.watching = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        
        print("DEBUG: watchdog stopped")

if __name__ == "__main__":
    watcher = Watcher(GITHUB_URL, INTERVAL, REMOTE, BRANCH)
    watcher.start()

    print("Watchdog is running...")
    try:
        while True:
            time.sleep(5)
    except KeyboardInterrupt:
        print("stopping tracker...")
        watcher.stop()