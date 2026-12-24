"""Web server: register, login, play.  Run: python app.py  ->  http://127.0.0.1:5000
Owner: Umaima.  The game itself lives in engine.py; this file only connects it to the browser.
"""
import atexit
import secrets
import threading
import time
from functools import wraps
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory, session

import db
from engine import Game

BASE = Path(__file__).parent
IDLE_SECONDS = 30 * 60          # an idle player's sandbox is deleted after this
MAX_LINE = 300                  # longest command accepted
MAX_FAILS, FAIL_WINDOW = 5, 300  # login throttle: 5 failures per 5 minutes

app = Flask(__name__, static_folder=str(BASE / "static"), static_url_path="/static")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  MAX_CONTENT_LENGTH=16 * 1024)


def _secret_key():
    """Kept in a git-ignored file so logins survive a server restart."""
    f = BASE / ".secret_key"
    if not f.exists():
        f.write_text(secrets.token_hex(32))
    return f.read_text().strip()


app.secret_key = _secret_key()
db.init_db()

_games = {}                      # user id -> {"game": Game, "last": time}
_lock = threading.RLock()
_fails = {}


# ---------- helpers ----------
def err(msg, code):
    return jsonify({"error": msg}), code


def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if "uid" not in session:
            return err("Please log in first.", 401)
        return fn(*a, **kw)
    return wrapper


def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@app.before_request
def only_json_posts():
    # A plain cross-site HTML form cannot send JSON, so this blocks forged posts.
    if request.method == "POST" and request.path.startswith("/api/") and not request.is_json:
        return err("Send JSON.", 415)


def _throttled(key):
    now = time.time()
    _fails[key] = [t for t in _fails.get(key, []) if now - t < FAIL_WINDOW]
    return len(_fails[key]) >= MAX_FAILS


def _reap():
    """Delete sandboxes of idle players (called on every request, under the lock)."""
    now = time.time()
    for uid in [u for u, e in _games.items() if now - e["last"] > IDLE_SECONDS]:
        _drop(uid)


def _drop(uid):
    entry = _games.pop(uid, None)
    if entry:
        db.save_progress(uid, entry["game"].export())
        entry["game"].close()


def shutdown_games():
    with _lock:
        for uid in list(_games):
            _drop(uid)


atexit.register(shutdown_games)


# ---------- pages ----------
@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


# ---------- accounts ----------
@app.post("/api/register")
def register():
    d = body()
    try:
        uid = db.create_user(d.get("username"), d.get("password"))
    except ValueError as e:
        return err(str(e), 400)
    session.clear()
    session["uid"] = uid
    return jsonify({"username": db.get_username(uid)})


@app.post("/api/login")
def login():
    d = body()
    name = d.get("username") if isinstance(d.get("username"), str) else ""
    key = (request.remote_addr, name.lower())
    if _throttled(key):
        return err("Too many failed logins. Wait a few minutes.", 429)
    uid = db.check_login(name, d.get("password"))
    if uid is None:
        _fails.setdefault(key, []).append(time.time())
        return err("Wrong username or password.", 401)
    session.clear()
    session["uid"] = uid
    return jsonify({"username": db.get_username(uid)})


@app.post("/api/logout")
def logout():
    uid = session.get("uid")
    if uid is not None:
        with _lock:
            _drop(uid)
    session.clear()
    return jsonify({"ok": True})


@app.get("/api/me")
def me():
    uid = session.get("uid")
    name = db.get_username(uid) if uid is not None else None
    if name is None:
        session.clear()
        return jsonify({"logged_in": False})
    return jsonify({"logged_in": True, "username": name})


# ---------- game ----------
@app.post("/api/start")
@login_required
def start():
    uid = session["uid"]
    with _lock:
        _reap()
        resumed = uid in _games
        if not resumed:
            saved = db.load_progress(uid)
            if saved and saved.get("finished"):
                saved = None                    # a finished game starts over
            resumed = saved is not None
            _games[uid] = {"game": Game(saved=saved), "last": time.time()}
        entry = _games[uid]
        entry["last"] = time.time()
        g = entry["game"]
        db.save_progress(uid, g.export())
        return jsonify({"intro": g.intro(), "prompt": g.prompt(), "state": g.snapshot(),
                        "resumed": resumed, "username": db.get_username(uid)})


@app.post("/api/command")
@login_required
def command():
    uid = session["uid"]
    line = body().get("line")
    if not isinstance(line, str):
        return err("Missing command.", 400)
    if len(line) > MAX_LINE:
        return err("That line is too long.", 400)
    with _lock:
        _reap()
        entry = _games.get(uid)
        if entry is None:
            return err("No game running. Start again.", 409)
        entry["last"] = time.time()
        g = entry["game"]
        was_finished = g.finished
        result = g.run(line)
        db.save_progress(uid, g.export())
        if g.finished and not was_finished:
            db.record_score(uid, g.state.elapsed(), g.state.hints_used)
    return jsonify(result)


@app.post("/api/restart")
@login_required
def restart():
    uid = session["uid"]
    with _lock:
        entry = _games.pop(uid, None)
        if entry:
            entry["game"].close()
        db.clear_progress(uid)
    return jsonify({"ok": True})


@app.get("/api/leaderboard")
def leaderboard():
    return jsonify({"scores": db.top_scores(10)})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)     # localhost only
