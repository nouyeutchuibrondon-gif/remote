try:
    # Load .env early so other modules (blueprints) can read env vars at import time.
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    # python-dotenv is optional; if it's not installed, we fall back to
    # standard environment variables (expecting the caller to export them).
    pass

from flask import Flask, json, request, abort, session
from werkzeug.exceptions import HTTPException
try:
    from flask_session import Session
except Exception:
    # In some setups the runtime folder for server-side sessions is named
    # `flask_session` and can shadow the installed `Flask-Session` package.
    # Try to locate the installed package in site-packages and load it
    # directly if the normal import failed.
    import importlib.util
    import importlib
    import os
    import sys
    import site

    Session = None

    # candidate site-packages directories to search
    candidates = []
    try:
        candidates.extend(site.getsitepackages())
    except Exception:
        pass
    # also include common sys.path entries
    candidates.extend(p for p in sys.path if p)

    for base in candidates:
        try:
            candidate = os.path.join(base, "flask_session")
            if not os.path.isdir(candidate):
                continue

            # Prefer package __init__.py, otherwise look for session.py
            init_py = os.path.join(candidate, "__init__.py")
            session_py = os.path.join(candidate, "session.py")
            module_file = init_py if os.path.exists(init_py) else session_py if os.path.exists(session_py) else None

            if not module_file:
                continue

            spec = importlib.util.spec_from_file_location("_flask_session_site", module_file)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            if hasattr(module, "Session"):
                Session = getattr(module, "Session")
                break
        except Exception:
            continue

    if Session is None:
        # re-raise the original import error for visibility
        raise
from flask_cors import CORS
from redis import Redis
from datetime import timedelta
from os import environ

# Try to load .env automatically if python-dotenv is installed. This is
# convenient for local development so users can put env values in
# backend/.env instead of exporting them manually.
try:
    # local import — optional
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass
from sqlalchemy import desc

from models import APIResponse
from database_models import db, Lock, User
from blueprints.auth import auth_blueprint
from decorators.auth import authenticated

app = Flask(__name__)

INSECURE = environ.get("INSECURE", "").lower() in ("1", "true", "yes")
# FRONTEND_URL may be unset in some dev setups. Keep it as None when not set
# but avoid passing None into flask_cors which expects an iterable/string.
FRONTEND_URL = environ.get("FRONTEND_URL")

MYSQL_USER = environ.get("MYSQL_USER", "remote_door_lock")
MYSQL_PASSWORD = environ.get("MYSQL_PASSWORD", "password")
MYSQL_HOST = environ.get("MYSQL_HOST", "127.0.0.1")
MYSQL_DATABASE = environ.get("MYSQL_DATABASE", "remote_door_lock")

DATABASE_TYPE = "sqlite"  # Force SQLite for development

app.config["SESSION_TYPE"] = "filesystem"
# app.config["SESSION_REDIS"] = None  # Disabled for filesystem session
# We'll set SESSION_COOKIE_SAMESITE and SESSION_COOKIE_SECURE after
# evaluating whether we're in an INSECURE development mode so that
# cross-origin cookies can work during local testing when needed.
app.config["SESSION_PERMANENT"] = True
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=24)

if DATABASE_TYPE == "mysql":
    pass  # MySQL disabled for development
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///remote_door_lock.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

if INSECURE:
    # Allow all origins for local/insecure development and allow cookies to
    # be sent cross-site during development.
    CORS(app, supports_credentials=True)
    # Permit cross-site cookies for dev (may be restricted by browsers);
    # this maximizes the chance session cookies are sent when frontend is
    # on a different origin during development.
    app.config["SESSION_COOKIE_SAMESITE"] = None
    app.config["SESSION_COOKIE_SECURE"] = False
else:
    # In production (not INSECURE) we want cookies to be Secure and
    # same-site strict by default.
    app.config["SESSION_COOKIE_SECURE"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Strict"

    # If FRONTEND_URL is provided, restrict CORS to it. If not provided,
    # fall back to allowing credentials from any origin to avoid passing
    # None into flask-cors which causes a TypeError.
    if FRONTEND_URL:
        CORS(app, resources={r"/*": {"origins": FRONTEND_URL}})
    else:
        # Conservative fallback for production-ish setups
        CORS(app, supports_credentials=True)

db.init_app(app)

with app.app_context():
    db.create_all()

Session(app)


# all error pages are now JSON instead of HTML
@app.errorhandler(HTTPException)
def handle_exception(e):
    response = e.get_response()

    response.data = json.dumps(
        APIResponse(
            code=e.code, name=e.name, description=e.description, response={}
        ).__dict__
    )

    response.content_type = "application/json"
    return response, e.code


@app.route("/api/lock", methods=["GET", "POST"])
def lock():
    @authenticated
    def _post():
        content = request.json

        if "locked" not in content:
            abort(400, "missing variable locked in request json")

        update = Lock(email=session["google_email"], toggle=content["locked"])

        db.session.add(update)
        db.session.commit()

    if request.method == "POST":
        _post()

    # determine value
    last = db.session.query(Lock).order_by(Lock.id.desc()).first()
    locked = False if not last else last.toggle
    last_updated = None if not last else str(last.time_created)
    changed_by = None if not last else last.email

    return APIResponse(
        response={
            "locked": locked,
            "last_updated": last_updated,
            "changed_by": changed_by,
        }
    ).serialize()


@app.route("/api/history", methods=["GET"])
@authenticated
def history():
    log = [
        {
            "id": record.id,
            "email": record.email,
            "toggle": record.toggle,
            "time_created": str(record.time_created),
            "time_updated": str(record.time_updated),
        }
        for record in Lock.query.order_by(desc(Lock.id)).limit(20).all()
    ]

    return APIResponse(response={"log": log}).serialize()


@app.route("/api/user", methods=["POST", "GET", "DELETE"])
@authenticated
def user():
    if request.method == "POST":
        content = request.json

        if "email" not in content:
            abort(400, "missing key email")

        user = User(email=content["email"])

        db.session.add(user)
        db.session.commit()

    if request.method == "DELETE":
        content = request.json

        if "email" not in content:
            abort(400, "missing key email")

        user = User.query.filter_by(email=content["email"]).all()

        if len(user) != 1:
            abort(404, "user does not exist")

        user = user[0]

        db.session.delete(user)
        db.session.commit()

    users = [
        {
            "id": record.id,
            "email": record.email,
            "time_created": str(record.time_created),
            "time_updated": str(record.time_updated),
        }
        for record in User.query.all()
    ]

    return APIResponse(response={"users": users}).serialize()


app.register_blueprint(auth_blueprint, url_prefix="/api/auth")

# Development helper: create a dev-only login route so local testing can
# authenticate without going through Google OAuth. This route is only
# added when INSECURE is True to avoid accidentally exposing it in prod.
if INSECURE:
    @app.route("/api/auth/dev-login", methods=["POST"])
    def dev_login():
        content = request.json or {}
        email = content.get("email")

        if not email:
            abort(400, "missing key email")

        user = User.query.filter_by(email=email).first()
        if not user:
            abort(404, "user does not exist")

        session["authenticated"] = True
        session["google_email"] = user.email
        session["google_name"] = user.email
        session["google_picture_url"] = ""

        return APIResponse(response={"authenticated": True, "email": user.email}).serialize()

if __name__ == "__main__":
    app.run(host="0.0.0.0")
