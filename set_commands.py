import os, requests
from dotenv import load_dotenv
load_dotenv()
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]

r = requests.post(f"https://api.telegram.org/bot{TOKEN}/setMyCommands", json={"commands": [
    {"command": "start", "description": "Start / ጀምር / Jalqabi"},
    {"command": "language", "description": "Language / ቋንቋ / Afaan"},
    {"command": "help", "description": "Help / እገዛ / Gargaarsa"},
]})
print(r.json())