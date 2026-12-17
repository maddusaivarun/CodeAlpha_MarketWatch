"""Exercise the installed app without modifying the user's portfolio or chats."""
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parent
os.chdir(root)
market = Path("tracker.py").exists()
sample = "AAPL\n2\nTSLA\n3\ndone\n" if market else "hello\nbye\n"
result = subprocess.run([sys.executable, "tracker.py" if market else "chatbot.py"],
                        input=sample, text=True, capture_output=True, check=True)
assert ("$1,110" if market else "Goodbye!") in result.stdout
print(platform.platform(), "Offline assignment passed.")
with tempfile.TemporaryDirectory() as folder:
    port = "18866" if market else "18865"
    env = dict(os.environ, DATA_DIR=folder, PORT=port, BIND="127.0.0.1", APP_PASSWORD="",
               OPEN_BROWSER="0", TELEGRAM_BOT_TOKEN="", TELEGRAM_CHAT_ID="",
               OPENAI_API_KEY="", TWELVE_DATA_KEY="")
    server = subprocess.Popen([sys.executable, "app.py"], env=env)
    try:
        for attempt in range(30):
            if server.poll() is not None:
                raise RuntimeError("Server failed to start.")
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as response:
                    assert json.load(response)["running"]
                break
            except OSError:
                time.sleep(0.4)
        else:
            raise RuntimeError("Server not reachable.")
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as response:
            assert b"<title>" in response.read()
        print("Local web server and HTML delivery passed.")
    finally:
        server.terminate()
        server.wait()
