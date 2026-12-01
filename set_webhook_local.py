# TUNNEL = "https://echis.jucbmp.org"
import os, requests
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
DOMAIN = "https://echis.jucbmp.org"      # no trailing slash

api = f"https://api.telegram.org/bot{TOKEN}"

r = requests.post(f"{api}/setWebhook",
                  json={"url": f"{DOMAIN}/telegram/{TOKEN}",
                        "drop_pending_updates": True},
                  timeout=30)
print("setWebhook:", r.json())

info = requests.get(f"{api}/getWebhookInfo", timeout=30).json()["result"]
url = info.get("url", "")
print("webhook url:", url.split("/telegram/")[0] + ("/telegram/<token hidden>" if url else "  (EMPTY)"))
print("pending updates:", info.get("pending_update_count"))
print("last error:", info.get("last_error_message", "none"))