import os
import re
import ssl
import smtplib
from datetime import datetime
from email.message import EmailMessage

from authlib.integrations.flask_client import OAuth
from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, url_for)
from flask_login import (LoginManager, UserMixin, current_user, login_user,
                         logout_user)
from flask_sqlalchemy import SQLAlchemy
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()
login_manager = LoginManager()
oauth = OAuth()
auth = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TOKEN_MAX_AGE = 60 * 60 * 24  # verification links last 24 hours


# ---------------------------------------------------------------- model
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255))          # empty for Google-only accounts
    verified = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@login_manager.unauthorized_handler
def unauthorized():
    if request.path == "/get":                          # chat request from the page
        return "Please sign in again.", 401
    return redirect(url_for("auth.login", next=request.path))


# ---------------------------------------------------------------- setup
def init_auth(app):
    app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
    app.config.setdefault("SQLALCHEMY_DATABASE_URI", "sqlite:///users.db")
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please sign in to use the chatbot."
    oauth.init_app(app)

    if os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET"):
        oauth.register(
            name="google",
            client_id=os.environ["GOOGLE_CLIENT_ID"],
            client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile"},
        )

    app.register_blueprint(auth)
    with app.app_context():
        db.create_all()


@auth.app_context_processor
def inject_flags():
    return {"google_enabled": "google" in oauth._clients}


# -------------------------email--------------------------------------- 
def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="email-verify")

def send_email(to, subject, body):
    print("DEBUG host=", repr(os.getenv("MAIL_SERVER")),
          "port=", repr(os.getenv("MAIL_PORT")),
          "user=", repr(os.getenv("MAIL_USERNAME")),
          "pw_set=", bool(os.getenv("MAIL_PASSWORD")))
    host = os.getenv("MAIL_SERVER")
    if not host:
        print(f"\n[DEV EMAIL] To: {to}\nSubject: {subject}\n{body}\n")
        return

    port = int(os.getenv("MAIL_PORT", "587"))
    user = os.environ["MAIL_USERNAME"]
    password = os.environ["MAIL_PASSWORD"]

    msg = EmailMessage()
    msg["From"] = os.getenv("MAIL_FROM") or user
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)

    ctx = ssl.create_default_context()

    if port == 465:
        # Implicit TLS for port 465
        with smtplib.SMTP_SSL(host, port, context=ctx, timeout=20) as s:
            s.login(user, password)
            s.send_message(msg)
    else:
        # STARTTLS for port 587
        with smtplib.SMTP(host, port, timeout=20) as s:
            s.ehlo()
            s.starttls(context=ctx)
            s.ehlo()
            # s.set_debuglevel(1)
            s.login(user, password)
            s.send_message(msg)


def send_verification(user):
    token = _serializer().dumps(user.email)
    link = url_for("auth.verify", token=token, _external=True)
    body = (f"Hello {user.name},\n\n"
            f"Please confirm your email to activate your eCHIS Assistant account:\n{link}\n\n"
            "This link is valid for 24 hours. If you did not create an account, ignore this email.")
    try:
        send_email(user.email, "Verify your eCHIS Assistant account", body)
        return True
    except Exception as e:
        print("Email error:", e)
        return False

# ---------------------------------------------------------------- routes
@auth.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("chatBot"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        error = None
        if not name or len(name) > 80:
            error = "Please enter your name."
        elif not EMAIL_RE.match(email):
            error = "Please enter a valid email address."
        elif len(pw) < 8:
            error = "Password must be at least 8 characters."
        elif pw != confirm:
            error = "Passwords do not match."
        if error:
            flash(error, "danger")
            return render_template("register.html", name=name, email=email)

        user = User.query.filter_by(email=email).first()
        if user and user.verified:
            flash("An account with this email already exists. Please sign in.", "danger")
            return render_template("register.html", name=name, email=email)
        if not user:
            user = User(name=name, email=email, password_hash=generate_password_hash(pw))
            db.session.add(user)
            db.session.commit()
        # An existing unverified account keeps its original password;
        # we only send the link again.
        if send_verification(user):
            flash("Almost done! We sent a verification link to your email.", "success")
        else:
            flash("Account created, but the email could not be sent. Use 'Resend' below.", "danger")
        return redirect(url_for("auth.login"))
    return render_template("register.html")


@auth.route("/verify/<token>")
def verify(token):
    try:
        email = _serializer().loads(token, max_age=TOKEN_MAX_AGE)
    except SignatureExpired:
        flash("This link has expired. Please request a new one.", "danger")
        return redirect(url_for("auth.resend"))
    except BadSignature:
        flash("This verification link is not valid.", "danger")
        return redirect(url_for("auth.login"))
    user = User.query.filter_by(email=email).first()
    if user and not user.verified:
        user.verified = True
        db.session.commit()
    flash("Email verified. You can now sign in.", "success")
    return redirect(url_for("auth.login"))

@auth.route("/resend", methods=["GET", "POST"])
def resend():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = User.query.filter_by(email=email).first()
        if user and not user.verified:
            send_verification(user)
        flash("If an unverified account exists for that email, a new link was sent.", "success")
        return redirect(url_for("auth.login"))
    return render_template("resend.html")

@auth.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("chatBot"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and user.password_hash and check_password_hash(user.password_hash, pw):
            if not user.verified:
                flash("Please verify your email first. Check your inbox, or resend the link.", "danger")
                return render_template("login.html", email=email, show_resend=True)
            login_user(user, remember=bool(request.form.get("remember")))
            nxt = request.args.get("next", "")
            if nxt.startswith("/") and not nxt.startswith("//"):
                return redirect(nxt)
            return redirect(url_for("chatBot"))
        flash("Incorrect email or password.", "danger")
        return render_template("login.html", email=email)
    return render_template("login.html")

@auth.route("/logout")
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("auth.login"))
# ---------------------------------------------------------------- Google
@auth.route("/login/google")
def google_login():
    if "google" not in oauth._clients:
        flash("Google sign-in is not set up yet.", "danger")
        return redirect(url_for("auth.login"))
    return oauth.google.authorize_redirect(url_for("auth.google_callback", _external=True))


@auth.route("/login/google/callback")
def google_callback():
    try:
        token = oauth.google.authorize_access_token()
    except Exception as e:
        print("Google error:", e)
        flash("Google sign-in failed. Please try again.", "danger")
        return redirect(url_for("auth.login"))

    info = token.get("userinfo") or {}
    email = (info.get("email") or "").lower()
    if not email or not info.get("email_verified"):
        flash("Your Google email is not verified.", "danger")
        return redirect(url_for("auth.login"))

    user = User.query.filter_by(email=email).first()
    if not user:
        user = User(name=info.get("name") or email.split("@")[0], email=email, verified=True)
        db.session.add(user)
    elif not user.verified:
        # Google has proven who owns this email. Remove any password that was
        # set before verification, so nobody else can use it.
        user.verified = True
        user.password_hash = None
    db.session.commit()
    login_user(user)
    return redirect(url_for("chatBot"))