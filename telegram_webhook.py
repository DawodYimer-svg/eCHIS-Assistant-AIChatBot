import os, threading, queue, sqlite3, requests
from flask import Blueprint, request, abort
from src.rag import ask, clean_markdown

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}"
DB_PATH = os.path.join(BASE_DIR, "telegram_users.db")

bp = Blueprint("telegram", __name__)

TEXT = {
    "en": {
        "pick": "Please choose your language:",
        "welcome": "Hello! I'm the eCHIS Assistant. Ask me anything about eCHIS.",
        "saved": "Language set to English.",
        "typing_error": "Sorry, I can't answer right now. Please try again in a moment.",
        "help": "Send me a question and I'll answer it.\n/language - change language\n/help - show this message",
    },
    "am": {
        "pick": "እባክዎ ቋንቋዎን ይምረጡ፦",
        "welcome": "ሰላም! እኔ የeCHIS ረዳት ነኝ። ስለ eCHIS ማንኛውንም ነገር ይጠይቁኝ።",
        "saved": "ቋንቋ ወደ አማርኛ ተቀይሯል።",
        "typing_error": "ይቅርታ፣ አሁን መልስ መስጠት አልቻልኩም። እባክዎ ትንሽ ቆይተው እንደገና ይሞክሩ።",
        "help": "ጥያቄዎን ይላኩልኝ፣ እመልስልዎታለሁ።\n/language - ቋንቋ ቀይር\n/help - ይህን መልእክት አሳይ",
    },
    "om": {
        "pick": "Maaloo afaan keessan filadhaa:",
        "welcome": "Akkam! Ani gargaaraa eCHIS dha. Waa'ee eCHIS wanta barbaaddan na gaafadhaa.",
        "saved": "Afaan gara Afaan Oromootti jijjiirameera.",
        "typing_error": "Dhiifama, amma deebii kennuu hin dandeenye. Maaloo yeroo muraasa booda irra deebi'aa yaalaa.",
        "help": "Gaaffii keessan naaf ergaa, ani deebisa.\n/language - afaan jijjiiri\n/help - ergaa kana mul'isi",
    },
}

LANG_KEYBOARD = {"inline_keyboard": [[
    {"text": "English", "callback_data": "lang:en"},
    {"text": "አማርኛ", "callback_data": "lang:am"},
    {"text": "Afaan Oromoo", "callback_data": "lang:om"},
]]}

# ---------- storage (survives restarts) ----------
def _db():
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.execute("CREATE TABLE IF NOT EXISTS users (chat_id INTEGER PRIMARY KEY, lang TEXT)")
    return con

def get_lang(chat_id):
    con = _db()
    row = con.execute("SELECT lang FROM users WHERE chat_id=?", (chat_id,)).fetchone()
    con.close()
    return row[0] if row else None

def set_lang(chat_id, lang):
    con = _db()
    con.execute("INSERT OR REPLACE INTO users (chat_id, lang) VALUES (?, ?)", (chat_id, lang))
    con.commit()
    con.close()

# ---------- Telegram helper ----------
def tg(method, **payload):
    try:
        return requests.post(f"{API}/{method}", json=payload, timeout=30)
    except Exception as e:
        print("Telegram API error:", method, e, flush=True)

# ---------- update handling ----------
def handle_message(msg):
    chat_id = msg["chat"]["id"]
    text = (msg.get("text") or "").strip()
    if not text:
        return
    lang = get_lang(chat_id)

    if text.startswith("/"):
        cmd = text.split()[0].split("@")[0].lower()
        if cmd == "/start":
            if lang is None:
                tg("sendMessage", chat_id=chat_id,
                   text="Please choose your language / እባክዎ ቋንቋዎን ይምረጡ / Maaloo afaan filadhaa:",
                   reply_markup=LANG_KEYBOARD)
            else:
                tg("sendMessage", chat_id=chat_id, text=TEXT[lang]["welcome"])
        elif cmd == "/language":
            tg("sendMessage", chat_id=chat_id, text=TEXT[lang or "en"]["pick"],
               reply_markup=LANG_KEYBOARD)
        elif cmd == "/help":
            tg("sendMessage", chat_id=chat_id, text=TEXT[lang or "en"]["help"])
        return

    lang = lang or "en"
    tg("sendChatAction", chat_id=chat_id, action="typing")
    try:
        reply = clean_markdown(ask(text, lang))
    except Exception as e:
        print("Error:", e,  flush=True)
        reply = TEXT[lang]["typing_error"]
    if not reply:
        reply = TEXT[lang]["typing_error"]
    for i in range(0, len(reply), 4000):          # Telegram limit is 4096
        tg("sendMessage", chat_id=chat_id, text=reply[i:i + 4000])

def handle_callback(cq):
    tg("answerCallbackQuery", callback_query_id=cq["id"])
    data = cq.get("data", "")
    if not data.startswith("lang:"):
        return
    code = data.split(":")[1]
    if code not in TEXT:
        return
    msg = cq["message"]
    chat_id = msg["chat"]["id"]
    set_lang(chat_id, code)
    tg("editMessageText", chat_id=chat_id, message_id=msg["message_id"],
       text=TEXT[code]["saved"])
    tg("sendMessage", chat_id=chat_id, text=TEXT[code]["welcome"])

def handle_update(update):
    try:
        if "callback_query" in update:
            handle_callback(update["callback_query"])
        elif "message" in update:
            handle_message(update["message"])
    except Exception as e:
        print("handle_update failed:", e, flush=True)

# ---------- single worker thread (low process/thread limits) ----------
_q = queue.Queue(maxsize=50)
_seen = []                      # recent update_ids, to ignore Telegram retries
_worker = None
_lock = threading.Lock()

def _worker_loop():
    while True:
        handle_update(_q.get())

def _ensure_worker():
    global _worker
    with _lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_worker_loop, daemon=True)
            _worker.start()

@bp.route("/telegram/<token>", methods=["POST"])
def webhook(token):
    if token != TOKEN:
        abort(404)
    update = request.get_json(silent=True) or {}
    uid = update.get("update_id")
    print("TG update received:", uid, flush=True)
    if uid in _seen:
        return "ok"
    _seen.append(uid)
    del _seen[:-200]
    try:
        handle_update(update)          # runs now, not in a background thread
    except Exception as e:
        print("TG handler error:", repr(e), flush=True)
    print("TG update done:", uid, flush=True)
    return "ok"