import os
import asyncio
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
from telegram.constants import ChatAction
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters,
)

load_dotenv()
from src.rag import ask,clean_markdown

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]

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

def get_lang(context: ContextTypes.DEFAULT_TYPE) -> str:
    return context.user_data.get("lang", "en")

def language_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("English", callback_data="lang:en"),
        InlineKeyboardButton("አማርኛ", callback_data="lang:am"),
        InlineKeyboardButton("Afaan Oromoo", callback_data="lang:om"),
    ]])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if "lang" not in context.user_data:
        await update.message.reply_text(
            "Please choose your language / እባክዎ ቋንቋዎን ይምረጡ / Maaloo afaan filadhaa:",
            reply_markup=language_keyboard(),
        )
    else:
        await update.message.reply_text(TEXT[get_lang(context)]["welcome"])

async def language(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        TEXT[get_lang(context)]["pick"], reply_markup=language_keyboard()
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(TEXT[get_lang(context)]["help"])

async def set_language(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    code = query.data.split(":")[1]
    if code not in TEXT:
        return
    context.user_data["lang"] = code
    await query.edit_message_text(TEXT[code]["saved"])
    await query.message.reply_text(TEXT[code]["welcome"])

async def answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(context)
    await update.message.chat.send_action(ChatAction.TYPING)
    try:
        reply = await asyncio.to_thread(ask, update.message.text, lang)
        reply = clean_markdown(reply)
    except Exception as e:
        print("Error:", e)
        reply = TEXT[lang]["typing_error"]

    for i in range(0, len(reply), 4000):  # Telegram limit is 4096 characters
        await update.message.reply_text(reply[i:i + 4000])

async def post_init(app):
    await app.bot.set_my_commands([
        BotCommand("start", "Start / ጀምር / Jalqabi"),
        BotCommand("language", "Language / ቋንቋ / Afaan"),
        BotCommand("help", "Help / እገዛ / Gargaarsa"),
    ])

def main():
    app = ApplicationBuilder().token(TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("language", language))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CallbackQueryHandler(set_language, pattern=r"^lang:"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, answer))
    print("Telegram bot running...")
    app.run_polling()

if __name__ == "__main__":
    main()