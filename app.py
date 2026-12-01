from dotenv import load_dotenv
load_dotenv() # must run before the modules below read .env

import os

from flask import Flask, render_template, request
from flask_login import current_user, login_required
from flask_wtf.csrf import CSRFProtect

from src.auth import init_auth
from src.rag import ask

app = Flask(__name__)

from telegram_webhook import bp as telegram_bp
app.register_blueprint(telegram_bp)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(BASE_DIR, "instance"), exist_ok=True)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(BASE_DIR, "instance", "users.db")

init_auth(app)                     # database, login manager, Google, auth routes
# CSRFProtect(app)                   # protects every POST (forms and the chat request)
csrf = CSRFProtect(app)
csrf.exempt(telegram_bp)

@app.route("/")
@login_required
def chatBot():
    return render_template("chatBot.html")


@app.route("/get", methods=["GET", "POST"])
@login_required
def chat():
    msg = request.form["msg"]
    lang = request.form.get("lang", "en")
    print(f"Question:", msg)
    try:
        return ask(msg, lang)
    except Exception as e:
        print("Error:", e)
        return "Sorry, I can't answer right now. Please try again in a moment."

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
