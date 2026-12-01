# check_webhook.py
import os, requests
from dotenv import load_dotenv
load_dotenv()
t = os.environ["TELEGRAM_BOT_TOKEN"]
info = requests.get(f"https://api.telegram.org/bot{t}/getWebhookInfo", timeout=30).json()["result"]
info["url"] = info.get("url", "")[:45] + "..."      # hide the token
print(info)