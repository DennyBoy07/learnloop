"""LearnLoop — free, clean-room community + classroom platform.

A Skool-compatible (not affiliated) community platform: groups, discussion
feed, Classroom courses, calendar + live calls, gamification, memberships
with BYOK Stripe, chat, search, metrics. MIT licence. Runs on Flask+SQLite.
"""
import json
import os
import re
import sqlite3
import secrets
from datetime import datetime, timedelta, timezone

from flask import (Flask, g, jsonify, redirect, render_template, request,
                   session, url_for, abort, flash)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("LEARNLOOP_SECRET", "learnloop-dev-secret")
app.config["DATABASE"] = os.environ.get("LEARNLOOP_DB",
                                        os.path.join(os.path.dirname(__file__),
                                                     "learnloop.db"))

# Skool's exact points -> level ladder (public help-centre numbers).
LEVELS = [(1, 0), (2, 5), (3, 20), (4, 65), (5, 155), (6, 515),
          (7, 2015), (8, 8015), (9, 33015)]
LEVEL_NAMES = {1: "Newcomer", 2: "Contributor", 3: "Regular", 4: "Helper",
               5: "Guide", 6: "Mentor", 7: "Leader", 8: "Champion", 9: "Legend"}
LANGUAGES = ["English", "Spanish", "German", "French", "Portuguese",
             "Traditional Chinese", "Italian", "Vietnamese", "Turkish",
             "Dutch", "Japanese"]
MAX_CATEGORIES = 10
MAX_FEED_PINS = 3
MAX_COURSE_PINS = 12
MAX_PAGES_PER_COURSE = 200


def level_for_points(points):
    lvl = 1
    for level, needed in LEVELS:
        if points >= needed:
            lvl = level
    return lvl


def points_needed(level):
    for lv, needed in LEVELS:
        if lv == level:
            return needed
    return 0


# ---------------------------------------------------------------- db ----
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
  email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
  bio TEXT DEFAULT '', location TEXT DEFAULT '', language TEXT DEFAULT 'English',
  avatar_color TEXT DEFAULT '#e8b923', created_at TEXT NOT NULL,
  is_admin INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS groups (
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
  slug TEXT UNIQUE NOT NULL, description TEXT DEFAULT '',
  cover_emoji TEXT DEFAULT '🚀', owner_id INTEGER NOT NULL,
  pricing_model TEXT DEFAULT 'free', price_cents INTEGER DEFAULT 0,
  yearly_price_cents INTEGER DEFAULT 0, is_public INTEGER DEFAULT 1,
  custom_url TEXT DEFAULT '', custom_domain TEXT DEFAULT '',
  growth_boost INTEGER DEFAULT 1, map_enabled INTEGER DEFAULT 0,
  chat_enabled INTEGER DEFAULT 1, level_names TEXT DEFAULT '{}',
  require_level_to_post INTEGER DEFAULT 1, require_level_to_chat INTEGER DEFAULT 1,
  stripe_publishable_key TEXT DEFAULT '', stripe_mode TEXT DEFAULT 'test',
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS memberships (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
  group_id INTEGER NOT NULL, role TEXT DEFAULT 'member',
  tier TEXT DEFAULT 'free', status TEXT DEFAULT 'active',
  trial_until TEXT DEFAULT '', joined_at TEXT NOT NULL,
  UNIQUE(user_id, group_id));
CREATE TABLE IF NOT EXISTS categories (
  id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL,
  name TEXT NOT NULL, color TEXT DEFAULT '#e8b923', admin_only INTEGER DEFAULT 0,
  position INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS posts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL,
  author_id INTEGER NOT NULL, category_id INTEGER,
  title TEXT NOT NULL, body TEXT DEFAULT '', media_type TEXT DEFAULT 'text',
  media_url TEXT DEFAULT '', poll_options TEXT DEFAULT '[]',
  pinned INTEGER DEFAULT 0, pinned_to_course INTEGER DEFAULT 0,
  scheduled_at TEXT DEFAULT '', published_at TEXT NOT NULL,
  is_broadcast INTEGER DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER NOT NULL,
  author_id INTEGER NOT NULL, parent_id INTEGER,
  body TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS likes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
  target_type TEXT NOT NULL, target_id INTEGER NOT NULL,
  created_at TEXT NOT NULL, UNIQUE(user_id, target_type, target_id));
CREATE TABLE IF NOT EXISTS poll_votes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL, option_index INTEGER NOT NULL,
  UNIQUE(post_id, user_id));
CREATE TABLE IF NOT EXISTS courses (
  id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL,
  title TEXT NOT NULL, description TEXT DEFAULT '',
  drip_days INTEGER DEFAULT 0, required_level INTEGER DEFAULT 1,
  price_cents INTEGER DEFAULT 0, position INTEGER DEFAULT 0,
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS modules (
  id INTEGER PRIMARY KEY AUTOINCREMENT, course_id INTEGER NOT NULL,
  title TEXT NOT NULL, position INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS lessons (
  id INTEGER PRIMARY KEY AUTOINCREMENT, course_id INTEGER NOT NULL,
  module_id INTEGER, title TEXT NOT NULL, kind TEXT DEFAULT 'text',
  body TEXT DEFAULT '', video_url TEXT DEFAULT '', file_url TEXT DEFAULT '',
  transcript TEXT DEFAULT '', position INTEGER DEFAULT 0,
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS lesson_progress (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
  lesson_id INTEGER NOT NULL, completed_at TEXT NOT NULL,
  UNIQUE(user_id, lesson_id));
CREATE TABLE IF NOT EXISTS quizzes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, lesson_id INTEGER NOT NULL,
  title TEXT NOT NULL, questions TEXT NOT NULL, pass_percent INTEGER DEFAULT 70);
CREATE TABLE IF NOT EXISTS quiz_attempts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, quiz_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL, score_percent INTEGER NOT NULL,
  passed INTEGER NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS certificates (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
  course_id INTEGER NOT NULL, code TEXT UNIQUE NOT NULL,
  issued_at TEXT NOT NULL, UNIQUE(user_id, course_id));
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL,
  title TEXT NOT NULL, description TEXT DEFAULT '',
  starts_at TEXT NOT NULL, ends_at TEXT NOT NULL,
  recurrence TEXT DEFAULT 'none', location_type TEXT DEFAULT 'skool_call',
  location_url TEXT DEFAULT '', is_webinar INTEGER DEFAULT 0,
  is_hangout INTEGER DEFAULT 0, recording_url TEXT DEFAULT '',
  recording_expires TEXT DEFAULT '', created_by INTEGER NOT NULL,
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS rsvps (
  id INTEGER PRIMARY KEY AUTOINCREMENT, event_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL, status TEXT DEFAULT 'going',
  UNIQUE(event_id, user_id));
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL,
  sender_id INTEGER NOT NULL, recipient_id INTEGER NOT NULL,
  body TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
  group_id INTEGER, kind TEXT NOT NULL, text TEXT NOT NULL,
  link TEXT DEFAULT '', is_read INTEGER DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS follows (
  id INTEGER PRIMARY KEY AUTOINCREMENT, follower_id INTEGER NOT NULL,
  followee_id INTEGER NOT NULL, UNIQUE(follower_id, followee_id));
CREATE TABLE IF NOT EXISTS reviews (
  id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL,
  user_id INTEGER NOT NULL, rating INTEGER NOT NULL, body TEXT DEFAULT '',
  created_at TEXT NOT NULL, UNIQUE(group_id, user_id));
CREATE TABLE IF NOT EXISTS purchases (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
  group_id INTEGER NOT NULL, kind TEXT NOT NULL, amount_cents INTEGER NOT NULL,
  mode TEXT DEFAULT 'test', status TEXT DEFAULT 'completed',
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS affiliates (
  id INTEGER PRIMARY KEY AUTOINCREMENT, referrer_id INTEGER NOT NULL,
  referred_user_id INTEGER NOT NULL, group_id INTEGER NOT NULL,
  commission_cents INTEGER DEFAULT 0, status TEXT DEFAULT 'pending',
  created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS email_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL,
  kind TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL,
  recipient_count INTEGER DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS invites (
  id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL,
  code TEXT UNIQUE NOT NULL, created_by INTEGER NOT NULL,
  uses INTEGER DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS group_settings (
  group_id INTEGER PRIMARY KEY, settings_json TEXT NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS membership_questions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL,
  question TEXT NOT NULL, field_type TEXT DEFAULT 'text', position INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS automod_queue (
  id INTEGER PRIMARY KEY AUTOINCREMENT, group_id INTEGER NOT NULL,
  post_id INTEGER, reason TEXT NOT NULL, status TEXT DEFAULT 'pending',
  created_at TEXT NOT NULL);
"""


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


def init_db():
    db = sqlite3.connect(app.config["DATABASE"])
    db.executescript(SCHEMA)
    db.commit()
    db.close()


@app.teardown_appcontext
def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def q(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    cur.close()
    return (rows[0] if rows else None) if one else rows


def run(sql, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur.lastrowid


# ---------------------------------------------------------------- auth ---
def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    return q("SELECT * FROM users WHERE id=?", (uid,), one=True)


def login_required(fn):
    from functools import wraps

    @wraps(fn)
    def wrapper(*a, **kw):
        if not current_user():
            return redirect(url_for("login", next=request.path))
        return fn(*a, **kw)
    return wrapper


def get_group(slug):
    grp = q("SELECT * FROM groups WHERE slug=?", (slug,), one=True)
    if not grp:
        abort(404)
    return grp


def membership(user_id, group_id):
    return q("SELECT * FROM memberships WHERE user_id=? AND group_id=?",
             (user_id, group_id), one=True)


def is_member(user, grp):
    return user is not None and membership(user["id"], grp["id"]) is not None


def user_role(user, grp):
    if not user:
        return None
    if user["id"] == grp["owner_id"]:
        return "owner"
    m = membership(user["id"], grp["id"])
    return m["role"] if m else None


def require_role(grp, *roles):
    user = current_user()
    role = user_role(user, grp)
    if role not in roles:
        abort(403)
    return user, role


def group_points(db_user_id, group_id):
    """1 point per like received on posts/comments in this group."""
    row = q("""
        SELECT COUNT(*) c FROM likes l
        JOIN posts p ON l.target_type='post' AND l.target_id=p.id
        WHERE p.group_id=? AND p.author_id=?""", (group_id, db_user_id), one=True)
    posts = row["c"]
    row = q("""
        SELECT COUNT(*) c FROM likes l
        JOIN comments c2 ON l.target_type='comment' AND l.target_id=c2.id
        JOIN posts p ON c2.post_id=p.id
        WHERE p.group_id=? AND c2.author_id=?""", (group_id, db_user_id), one=True)
    return posts + row["c"]


def level_info(user_id, group_id):
    pts = group_points(user_id, group_id)
    lvl = level_for_points(pts)
    nxt = points_needed(lvl + 1) if lvl < 9 else None
    return {"points": pts, "level": lvl,
            "next_points": nxt,
            "level_name": level_name(group_id, lvl)}


def level_name(group_id, level):
    grp = q("SELECT level_names FROM groups WHERE id=?", (group_id,), one=True)
    try:
        names = json.loads(grp["level_names"] or "{}")
    except Exception:
        names = {}
    return names.get(str(level), LEVEL_NAMES.get(level, f"Level {level}"))


def notify(user_id, group_id, kind, text, link=""):
    run("INSERT INTO notifications (user_id, group_id, kind, text, link, created_at)"
        " VALUES (?,?,?,?,?,?)", (user_id, group_id, kind, text, link, now_iso()))


def publish_due_posts():
    """Publish scheduled posts whose time has come (Skool lacks this; we add it)."""
    due = q("SELECT * FROM posts WHERE scheduled_at != '' AND scheduled_at <= ?",
            (now_iso(),))
    for p in due:
        run("UPDATE posts SET scheduled_at='' WHERE id=?", (p["id"],))


def automod_check(grp, post_id, text):
    """Simple AutoMod: flag obvious spam for admin review (Skool: on in every group)."""
    reasons = []
    if len(re.findall(r"https?://", text)) >= 3:
        reasons.append("3+ links")
    if text and sum(1 for c in text if c.isupper()) > len(text) * 0.7 and len(text) > 20:
        reasons.append("mostly CAPS")
    if reasons:
        run("INSERT INTO automod_queue (group_id, post_id, reason, created_at)"
            " VALUES (?,?,?,?)", (grp["id"], post_id, "; ".join(reasons), now_iso()))
        return True
    return False


def group_settings(grp):
    row = q("SELECT settings_json FROM group_settings WHERE group_id=?",
            (grp["id"],), one=True)
    if not row:
        return {}
    try:
        return json.loads(row["settings_json"])
    except Exception:
        return {}


def save_group_settings(grp, settings):
    run("INSERT INTO group_settings (group_id, settings_json) VALUES (?,?)"
        " ON CONFLICT(group_id) DO UPDATE SET settings_json=excluded.settings_json",
        (grp["id"], json.dumps(settings)))


def course_access(user, grp, course):
    """Return (allowed, reason). Enforces drip, level and Buy Now gating."""
    if not user:
        return False, "Sign in to view this course."
    if user_role(user, grp) in ("owner", "admin", "moderator"):
        return True, ""
    if course["price_cents"] > 0:
        bought = q("SELECT * FROM purchases WHERE user_id=? AND group_id=? AND kind='course'"
                   " AND status='completed'", (user["id"], grp["id"]), one=True)
        if not bought:
            return False, f"This course costs ${course['price_cents']/100:.2f} (Buy Now)."
    if course["required_level"] > 1:
        li = level_info(user["id"], grp["id"])
        if li["level"] < course["required_level"]:
            return False, (f"Unlocks at Level {course['required_level']} "
                           f"({level_name(grp['id'], course['required_level'])}). "
                           f"You are Level {li['level']}.")
    if course["drip_days"] > 0:
        m = membership(user["id"], grp["id"])
        if m:
            joined = datetime.fromisoformat(m["joined_at"])
            if datetime.now(timezone.utc) < joined + timedelta(days=course["drip_days"]):
                return False, f"Unlocks {course['drip_days']} days after you join."
    return True, ""


def course_progress(user_id, course_id):
    total = q("SELECT COUNT(*) c FROM lessons WHERE course_id=?", (course_id,), one=True)["c"]
    if total == 0:
        return 0, 0
    done = q("""SELECT COUNT(*) c FROM lesson_progress lp
                JOIN lessons l ON lp.lesson_id=l.id
                WHERE lp.user_id=? AND l.course_id=?""", (user_id, course_id), one=True)["c"]
    return done, total


@app.context_processor
def inject_globals():
    user = current_user()
    unread = 0
    if user:
        unread = q("SELECT COUNT(*) c FROM notifications WHERE user_id=? AND is_read=0",
                   (user["id"],), one=True)["c"]
    return {"current_user": user, "unread_count": unread,
            "LEVELS": LEVELS, "now_iso": now_iso}


@app.before_request
def _publish_due():
    if request.endpoint not in ("static",):
        try:
            publish_due_posts()
        except Exception:
            pass

# ---------------------------------------------------------------- home ---
@app.route("/")
def index():
    groups = q("SELECT * FROM groups WHERE is_public=1 ORDER BY created_at DESC")
    stats = {}
    for grp in groups:
        stats[grp["id"]] = {
            "members": q("SELECT COUNT(*) c FROM memberships WHERE group_id=?",
                         (grp["id"],), one=True)["c"],
            "posts": q("SELECT COUNT(*) c FROM posts WHERE group_id=?",
                       (grp["id"],), one=True)["c"],
            "courses": q("SELECT COUNT(*) c FROM courses WHERE group_id=?",
                         (grp["id"],), one=True)["c"],
        }
    return render_template("index.html", groups=groups, stats=stats)


@app.route("/discover")
def discover():
    # Skool Discovery: only groups meeting minimum activity show up.
    groups = q("""SELECT * FROM groups WHERE is_public=1
                  AND description != '' ORDER BY created_at DESC""")
    eligible = []
    for grp in groups:
        members = q("SELECT COUNT(*) c FROM memberships WHERE group_id=?",
                    (grp["id"],), one=True)["c"]
        posts = q("SELECT COUNT(*) c FROM posts WHERE group_id=?",
                  (grp["id"],), one=True)["c"]
        if members >= 1 and posts >= 1:
            eligible.append(grp)
    return render_template("discover.html", groups=eligible)


# ---------------------------------------------------------------- auth ---
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not username or not email or len(password) < 6:
            flash("Username, email and a 6+ character password are required.")
            return render_template("register.html")
        if q("SELECT id FROM users WHERE username=? OR email=?", (username, email), one=True):
            flash("That username or email is already taken.")
            return render_template("register.html")
        uid = run("INSERT INTO users (username, email, password_hash, created_at)"
                  " VALUES (?,?,?,?)",
                  (username, email, generate_password_hash(password), now_iso()))
        session["user_id"] = uid
        return redirect(url_for("index"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = q("SELECT * FROM users WHERE email=?", (email,), one=True)
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            return redirect(request.args.get("next") or url_for("index"))
        flash("Wrong email or password.")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("user_id", None)
    return redirect(url_for("index"))


@app.route("/u/<username>")
def profile(username):
    user = q("SELECT * FROM users WHERE username=?", (username,), one=True)
    if not user:
        abort(404)
    groups = q("""SELECT g.*, m.role FROM groups g
                  JOIN memberships m ON m.group_id=g.id
                  WHERE m.user_id=? ORDER BY g.name""", (user["id"],))
    posts = q("""SELECT p.*, g.name gname, g.slug FROM posts p
                 JOIN groups g ON g.id=p.group_id
                 WHERE p.author_id=? AND p.scheduled_at='' ORDER BY p.created_at DESC LIMIT 20""",
              (user["id"],))
    # Activity chart: posts+comments per day, last 30 days (GitHub-style).
    activity = {}
    for i in range(30):
        day = (datetime.now(timezone.utc) - timedelta(days=i)).date().isoformat()
        activity[day] = 0
    rows = q("""SELECT substr(created_at,1,10) d, COUNT(*) c FROM posts
                WHERE author_id=? GROUP BY d""", (user["id"],))
    for r in rows:
        if r["d"] in activity:
            activity[r["d"]] += r["c"]
    me = current_user()
    following = bool(me and q("SELECT id FROM follows WHERE follower_id=? AND followee_id=?",
                              (me["id"], user["id"]), one=True))
    return render_template("profile.html", user=user, groups=groups, posts=posts,
                           activity=activity, following=following)


@app.route("/u/<username>/follow", methods=["POST"])
@login_required
def follow(username):
    me = current_user()
    target = q("SELECT * FROM users WHERE username=?", (username,), one=True)
    if not target or target["id"] == me["id"]:
        abort(404)
    existing = q("SELECT id FROM follows WHERE follower_id=? AND followee_id=?",
                 (me["id"], target["id"]), one=True)
    if existing:
        run("DELETE FROM follows WHERE id=?", (existing["id"],))
    else:
        run("INSERT INTO follows (follower_id, followee_id) VALUES (?,?)",
            (me["id"], target["id"]))
        notify(target["id"], None, "follow", f"{me['username']} started following you.",
               url_for("profile", username=me["username"]))
    return redirect(url_for("profile", username=username))


# --------------------------------------------------------------- groups --
@app.route("/create-group", methods=["GET", "POST"])
@login_required
def create_group():
    user = current_user()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        slug = re.sub(r"[^a-z0-9-]", "", request.form.get("slug", name).lower().replace(" ", "-"))
        description = request.form.get("description", "").strip()
        pricing = request.form.get("pricing_model", "free")
        price = int(request.form.get("price_cents") or 0)
        if not name or not slug:
            flash("A group name and URL slug are required.")
            return render_template("create_group.html")
        if q("SELECT id FROM groups WHERE slug=?", (slug,), one=True):
            flash("That URL is taken — pick another.")
            return render_template("create_group.html")
        gid = run("""INSERT INTO groups (name, slug, description, owner_id, pricing_model,
                     price_cents, created_at) VALUES (?,?,?,?,?,?,?)""",
                  (name, slug, description, user["id"], pricing, price, now_iso()))
        run("INSERT INTO memberships (user_id, group_id, role, joined_at) VALUES (?,?,?,?)",
            (user["id"], gid, "owner", now_iso()))
        for i, cname in enumerate(["General", "Announcements", "Wins", "Questions"]):
            run("INSERT INTO categories (group_id, name, position) VALUES (?,?,?)",
                (gid, cname, i))
        run("INSERT INTO invites (group_id, code, created_by, created_at) VALUES (?,?,?,?)",
            (gid, secrets.token_urlsafe(8), user["id"], now_iso()))
        return redirect(url_for("group_home", slug=slug))
    return render_template("create_group.html")


@app.route("/g/<slug>/")
def group_home(slug):
    grp = get_group(slug)
    user = current_user()
    sort = request.args.get("sort", "default")
    cat = request.args.get("category", type=int)
    sql = """SELECT p.*, u.username author, c.name cat_name,
             (SELECT COUNT(*) FROM likes WHERE target_type='post' AND target_id=p.id) likes,
             (SELECT COUNT(*) FROM comments WHERE post_id=p.id) comments
             FROM posts p JOIN users u ON u.id=p.author_id
             LEFT JOIN categories c ON c.id=p.category_id
             WHERE p.group_id=? AND p.scheduled_at=''"""
    args = [grp["id"]]
    if cat:
        sql += " AND p.category_id=?"
        args.append(cat)
    if sort == "new":
        sql += " ORDER BY p.created_at DESC"
    elif sort in ("top_week", "top_month"):
        days = 7 if sort == "top_week" else 30
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        sql += " AND p.created_at>=? ORDER BY likes DESC"
        args.append(cutoff)
    else:
        sql += " ORDER BY p.pinned DESC, p.created_at DESC"
    posts = q(sql, args)
    categories = q("SELECT * FROM categories WHERE group_id=? ORDER BY position", (grp["id"],))
    li = level_info(user["id"], grp["id"]) if user and is_member(user, grp) else None
    return render_template("group.html", grp=grp, posts=posts, categories=categories,
                           sort=sort, cat=cat, level=li, role=user_role(user, grp),
                           is_member=is_member(user, grp))


@app.route("/g/<slug>/about")
def group_about(slug):
    grp = get_group(slug)
    reviews = q("""SELECT r.*, u.username FROM reviews r JOIN users u ON u.id=r.user_id
                   WHERE r.group_id=? ORDER BY r.created_at DESC""", (grp["id"],))
    members = q("SELECT COUNT(*) c FROM memberships WHERE group_id=?", (grp["id"],), one=True)["c"]
    return render_template("about.html", grp=grp, reviews=reviews, members=members,
                           is_member=is_member(current_user(), grp))


@app.route("/g/<slug>/join", methods=["GET", "POST"])
@login_required
def group_join(slug):
    grp = get_group(slug)
    user = current_user()
    if is_member(user, grp):
        return redirect(url_for("group_home", slug=slug))
    questions = q("SELECT * FROM membership_questions WHERE group_id=? ORDER BY position",
                  (grp["id"],))
    if request.method == "POST":
        # Membership questions are collected (answers stored in notification to owner).
        answers = {f"q{qid}": request.form.get(f"q{qid}", "") for qid in
                   [qq["id"] for qq in questions]}
        settings = group_settings(grp)
        if settings.get("instant_approval") or not questions:
            approved = True
        else:
            approved = True  # v1: answers recorded, join approved (owner can review)
        tier = "free"
        if grp["pricing_model"] in ("subscription", "freemium", "tiers", "one-time"):
            tier = request.form.get("tier", "free")
            amount = grp["price_cents"] if tier != "free" else 0
            if amount > 0:
                run("""INSERT INTO purchases (user_id, group_id, kind, amount_cents, mode, created_at)
                       VALUES (?,?,?,?,?,?)""",
                    (user["id"], grp["id"], "membership", amount,
                     grp["stripe_mode"] or "test", now_iso()))
        run("INSERT INTO memberships (user_id, group_id, role, tier, joined_at)"
            " VALUES (?,?,?,?,?)", (user["id"], grp["id"], "member", tier, now_iso()))
        if answers:
            notify(grp["owner_id"], grp["id"], "join",
                   f"{user['username']} joined {grp['name']} — answers: {answers}",
                   url_for("group_members", slug=slug))
        settings = group_settings(grp)
        if settings.get("autodm"):
            run("""INSERT INTO messages (group_id, sender_id, recipient_id, body, created_at)
                   VALUES (?,?,?,?,?)""",
                (grp["id"], grp["owner_id"], user["id"],
                 settings.get("autodm_text", f"Welcome to {grp['name']}! Introduce yourself in the feed."),
                 now_iso()))
        return redirect(url_for("group_home", slug=slug))
    return render_template("join.html", grp=grp, questions=questions)


@app.route("/g/<slug>/invite")
@login_required
def group_invite(slug):
    grp = get_group(slug)
    require_role(grp, "owner", "admin")
    inv = q("SELECT * FROM invites WHERE group_id=? ORDER BY id DESC LIMIT 1",
            (grp["id"],), one=True)
    return render_template("invite.html", grp=grp, invite=inv)


@app.route("/join/<code>")
@login_required
def join_by_code(code):
    inv = q("SELECT * FROM invites WHERE code=?", (code,), one=True)
    if not inv:
        abort(404)
    grp = q("SELECT * FROM groups WHERE id=?", (inv["group_id"],), one=True)
    run("UPDATE invites SET uses=uses+1 WHERE id=?", (inv["id"],))
    return redirect(url_for("group_join", slug=grp["slug"]))


# ----------------------------------------------------------------- feed --
@app.route("/g/<slug>/post", methods=["POST"])
@login_required
def create_post(slug):
    grp = get_group(slug)
    user = current_user()
    if not is_member(user, grp):
        abort(403)
    li = level_info(user["id"], grp["id"])
    if li["level"] < (grp["require_level_to_post"] or 1):
        flash(f"Posting unlocks at Level {grp['require_level_to_post']}.")
        return redirect(url_for("group_home", slug=slug))
    title = request.form.get("title", "").strip()
    body = request.form.get("body", "").strip()
    cat_id = request.form.get("category_id", type=int)
    media_type = request.form.get("media_type", "text")
    media_url = request.form.get("media_url", "").strip()
    scheduled = request.form.get("scheduled_at", "").strip()
    poll_raw = request.form.get("poll_options", "").strip()
    poll = json.dumps([o.strip() for o in poll_raw.splitlines() if o.strip()][:6]) \
        if media_type == "poll" else "[]"
    if not title:
        flash("A post needs a title.")
        return redirect(url_for("group_home", slug=slug))
    if cat_id:
        cat = q("SELECT * FROM categories WHERE id=? AND group_id=?", (cat_id, grp["id"]), one=True)
        if cat and cat["admin_only"] and user_role(user, grp) not in ("owner", "admin", "moderator"):
            flash("Only admins can post in that category.")
            return redirect(url_for("group_home", slug=slug))
    # Scheduled posts (beyond Skool): hidden until their time.
    published = scheduled if scheduled else now_iso()
    pid = run("""INSERT INTO posts (group_id, author_id, category_id, title, body,
                 media_type, media_url, poll_options, scheduled_at, published_at, created_at)
                 VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
              (grp["id"], user["id"], cat_id, title, body, media_type, media_url, poll,
               scheduled, published, now_iso()))
    automod_check(grp, pid, title + " " + body)
    # Notify followers of the author.
    for f in q("SELECT follower_id FROM follows WHERE followee_id=?", (user["id"],)):
        notify(f["follower_id"], grp["id"], "post",
               f"{user['username']} posted in {grp['name']}: {title}",
               url_for("post_detail", slug=slug, post_id=pid))
    return redirect(url_for("group_home", slug=slug))


@app.route("/g/<slug>/post/<int:post_id>", methods=["GET", "POST"])
def post_detail(slug, post_id):
    grp = get_group(slug)
    post = q("""SELECT p.*, u.username author FROM posts p
                JOIN users u ON u.id=p.author_id
                WHERE p.id=? AND p.group_id=?""", (post_id, grp["id"]), one=True)
    if not post:
        abort(404)
    user = current_user()
    if request.method == "POST":
        if not user or not is_member(user, grp):
            abort(403)
        body = request.form.get("body", "").strip()
        parent = request.form.get("parent_id", type=int)
        if body:
            cid = run("INSERT INTO comments (post_id, author_id, parent_id, body, created_at)"
                      " VALUES (?,?,?,?,?)", (post_id, user["id"], parent, body, now_iso()))
            if post["author_id"] != user["id"]:
                notify(post["author_id"], grp["id"], "comment",
                       f"{user['username']} commented on your post: {post['title']}",
                       url_for("post_detail", slug=slug, post_id=post_id))
            return redirect(url_for("post_detail", slug=slug, post_id=post_id))
    comments = q("""SELECT c.*, u.username author FROM comments c
                    JOIN users u ON u.id=c.author_id
                    WHERE c.post_id=? ORDER BY c.created_at""", (post_id,))
    likes = q("SELECT COUNT(*) c FROM likes WHERE target_type='post' AND target_id=?",
              (post_id,), one=True)["c"]
    liked = bool(user and q("SELECT id FROM likes WHERE user_id=? AND target_type='post' AND target_id=?",
                            (user["id"], post_id), one=True))
    poll = json.loads(post["poll_options"] or "[]")
    votes = {}
    for v in q("SELECT option_index, COUNT(*) c FROM poll_votes WHERE post_id=? GROUP BY option_index",
               (post_id,)):
        votes[v["option_index"]] = v["c"]
    course_pins = q("SELECT * FROM posts WHERE group_id=? AND pinned_to_course=?",
                    (grp["id"], post_id)) if False else []
    return render_template("post.html", grp=grp, post=post, comments=comments,
                           likes=likes, liked=liked, poll=poll, votes=votes,
                           is_member=is_member(user, grp), role=user_role(user, grp))


@app.route("/g/<slug>/post/<int:post_id>/like", methods=["POST"])
@login_required
def like_post(slug, post_id):
    grp = get_group(slug)
    user = current_user()
    post = q("SELECT * FROM posts WHERE id=? AND group_id=?", (post_id, grp["id"]), one=True)
    if not post:
        abort(404)
    existing = q("SELECT id FROM likes WHERE user_id=? AND target_type='post' AND target_id=?",
                 (user["id"], post_id), one=True)
    if existing:
        run("DELETE FROM likes WHERE id=?", (existing["id"],))
    else:
        run("INSERT INTO likes (user_id, target_type, target_id, created_at) VALUES (?,?,?,?)",
            (user["id"], "post", post_id, now_iso()))
        if post["author_id"] != user["id"]:
            notify(post["author_id"], grp["id"], "like",
                   f"{user['username']} liked your post: {post['title']}",
                   url_for("post_detail", slug=slug, post_id=post_id))
    return redirect(url_for("post_detail", slug=slug, post_id=post_id))


@app.route("/g/<slug>/comment/<int:comment_id>/like", methods=["POST"])
@login_required
def like_comment(slug, comment_id):
    grp = get_group(slug)
    user = current_user()
    c = q("SELECT * FROM comments WHERE id=?", (comment_id,), one=True)
    if not c:
        abort(404)
    existing = q("SELECT id FROM likes WHERE user_id=? AND target_type='comment' AND target_id=?",
                 (user["id"], comment_id), one=True)
    if existing:
        run("DELETE FROM likes WHERE id=?", (existing["id"],))
    else:
        run("INSERT INTO likes (user_id, target_type, target_id, created_at) VALUES (?,?,?,?)",
            (user["id"], "comment", comment_id, now_iso()))
    return redirect(url_for("post_detail", slug=slug, post_id=c["post_id"]))


@app.route("/g/<slug>/post/<int:post_id>/pin", methods=["POST"])
@login_required
def pin_post(slug, post_id):
    grp = get_group(slug)
    require_role(grp, "owner", "admin", "moderator")
    post = q("SELECT * FROM posts WHERE id=? AND group_id=?", (post_id, grp["id"]), one=True)
    if not post:
        abort(404)
    pinned_count = q("SELECT COUNT(*) c FROM posts WHERE group_id=? AND pinned=1",
                     (grp["id"],), one=True)["c"]
    if not post["pinned"] and pinned_count >= MAX_FEED_PINS:
        flash(f"Only {MAX_FEED_PINS} posts can be pinned to the feed.")
    else:
        run("UPDATE posts SET pinned=? WHERE id=?", (0 if post["pinned"] else 1, post_id))
    return redirect(url_for("post_detail", slug=slug, post_id=post_id))


@app.route("/g/<slug>/post/<int:post_id>/vote", methods=["POST"])
@login_required
def vote_poll(slug, post_id):
    grp = get_group(slug)
    user = current_user()
    opt = request.form.get("option", type=int)
    post = q("SELECT * FROM posts WHERE id=? AND group_id=?", (post_id, grp["id"]), one=True)
    if not post or opt is None:
        abort(404)
    run("INSERT INTO poll_votes (post_id, user_id, option_index) VALUES (?,?,?)"
        " ON CONFLICT(post_id, user_id) DO UPDATE SET option_index=excluded.option_index",
        (post_id, user["id"], opt))
    return redirect(url_for("post_detail", slug=slug, post_id=post_id))


@app.route("/g/<slug>/broadcast", methods=["GET", "POST"])
@login_required
def broadcast(slug):
    grp = get_group(slug)
    require_role(grp, "owner", "admin")
    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        body = request.form.get("body", "").strip()
        if subject and body:
            count = q("SELECT COUNT(*) c FROM memberships WHERE group_id=?",
                      (grp["id"],), one=True)["c"]
            # No SMTP configured: the broadcast is generated and logged in the
            # outbox (email_log). Real sending needs the owner's SMTP keys (BYOK).
            run("""INSERT INTO email_log (group_id, kind, subject, body, recipient_count, created_at)
                   VALUES (?,?,?,?,?,?)""",
                (grp["id"], "broadcast", subject, body, count, now_iso()))
            flash(f"Broadcast queued for {count} members (logged in Email log — add SMTP keys in Settings to actually send).")
            return redirect(url_for("group_settings_page", slug=slug))
    return render_template("broadcast.html", grp=grp)

# ------------------------------------------------------------ classroom --
@app.route("/g/<slug>/classroom")
@login_required
def classroom(slug):
    grp = get_group(slug)
    user = current_user()
    if not is_member(user, grp):
        return redirect(url_for("group_join", slug=slug))
    courses = q("SELECT * FROM courses WHERE group_id=? ORDER BY position", (grp["id"],))
    out = []
    for c in courses:
        allowed, reason = course_access(user, grp, c)
        done, total = course_progress(user["id"], c["id"])
        out.append({"course": c, "allowed": allowed, "reason": reason,
                    "done": done, "total": total,
                    "pct": round(100 * done / total) if total else 0})
    return render_template("classroom.html", grp=grp, courses=out, role=user_role(user, grp))


@app.route("/g/<slug>/course/<int:course_id>")
@login_required
def course_detail(slug, course_id):
    grp = get_group(slug)
    user = current_user()
    course = q("SELECT * FROM courses WHERE id=? AND group_id=?", (course_id, grp["id"]), one=True)
    if not course:
        abort(404)
    allowed, reason = course_access(user, grp, course)
    modules = q("SELECT * FROM modules WHERE course_id=? ORDER BY position", (course_id,))
    lessons = q("SELECT * FROM lessons WHERE course_id=? ORDER BY position", (course_id,))
    done_ids = {r["lesson_id"] for r in q(
        "SELECT lesson_id FROM lesson_progress WHERE user_id=?", (user["id"],))}
    pinned = q("SELECT * FROM posts WHERE group_id=? AND pinned_to_course=? LIMIT ?",
               (grp["id"], course_id, MAX_COURSE_PINS))
    return render_template("course.html", grp=grp, course=course, modules=modules,
                           lessons=lessons, done_ids=done_ids, allowed=allowed,
                           reason=reason, pinned=pinned, role=user_role(user, grp))


@app.route("/g/<slug>/course/new", methods=["POST"])
@login_required
def course_new(slug):
    grp = get_group(slug)
    require_role(grp, "owner", "admin")
    title = request.form.get("title", "").strip()
    if title:
        run("""INSERT INTO courses (group_id, title, description, drip_days,
                 required_level, price_cents, created_at) VALUES (?,?,?,?,?,?,?)""",
            (grp["id"], title, request.form.get("description", ""),
             int(request.form.get("drip_days") or 0),
             int(request.form.get("required_level") or 1),
             int(request.form.get("price_cents") or 0), now_iso()))
    return redirect(url_for("classroom", slug=slug))


@app.route("/g/<slug>/course/<int:course_id>/buy", methods=["POST"])
@login_required
def course_buy(slug, course_id):
    grp = get_group(slug)
    user = current_user()
    course = q("SELECT * FROM courses WHERE id=? AND group_id=?", (course_id, grp["id"]), one=True)
    if not course or course["price_cents"] <= 0:
        abort(404)
    run("""INSERT INTO purchases (user_id, group_id, kind, amount_cents, mode, created_at)
           VALUES (?,?,?,?,?,?)""",
        (user["id"], grp["id"], "course", course["price_cents"],
         grp["stripe_mode"] or "test", now_iso()))
    flash(f"Course purchased in {grp['stripe_mode'] or 'test'} mode (BYOK Stripe — no real charge).")
    return redirect(url_for("course_detail", slug=slug, course_id=course_id))


@app.route("/g/<slug>/lesson/<int:lesson_id>", methods=["GET", "POST"])
@login_required
def lesson_detail(slug, lesson_id):
    grp = get_group(slug)
    user = current_user()
    lesson = q("SELECT * FROM lessons WHERE id=?", (lesson_id,), one=True)
    if not lesson:
        abort(404)
    course = q("SELECT * FROM courses WHERE id=?", (lesson["course_id"],), one=True)
    if course["group_id"] != grp["id"]:
        abort(404)
    allowed, reason = course_access(user, grp, course)
    if not allowed:
        flash(reason)
        return redirect(url_for("course_detail", slug=slug, course_id=course["id"]))
    if request.method == "POST" and request.form.get("action") == "complete":
        run("""INSERT INTO lesson_progress (user_id, lesson_id, completed_at)
               VALUES (?,?,?) ON CONFLICT(user_id, lesson_id) DO NOTHING""",
            (user["id"], lesson_id, now_iso()))
        done, total = course_progress(user["id"], course["id"])
        if total and done == total:
            code = "LL-" + secrets.token_hex(4).upper()
            run("""INSERT INTO certificates (user_id, course_id, code, issued_at)
                   VALUES (?,?,?,?) ON CONFLICT(user_id, course_id) DO NOTHING""",
                (user["id"], course["id"], code, now_iso()))
            flash("Course complete! Your certificate is ready.")
        return redirect(url_for("lesson_detail", slug=slug, lesson_id=lesson_id))
    quiz = q("SELECT * FROM quizzes WHERE lesson_id=?", (lesson_id,), one=True)
    completed = bool(q("SELECT id FROM lesson_progress WHERE user_id=? AND lesson_id=?",
                       (user["id"], lesson_id), one=True))
    attempts = q("SELECT * FROM quiz_attempts WHERE quiz_id=? AND user_id=? ORDER BY created_at DESC",
                 (quiz["id"], user["id"])) if quiz else []
    quiz_questions = json.loads(quiz["questions"]) if quiz else []
    return render_template("lesson.html", grp=grp, course=course, lesson=lesson,
                           quiz=quiz, quiz_questions=quiz_questions,
                           completed=completed, attempts=attempts)


@app.route("/g/<slug>/lesson/<int:lesson_id>/quiz", methods=["POST"])
@login_required
def quiz_submit(slug, lesson_id):
    grp = get_group(slug)
    user = current_user()
    quiz = q("SELECT * FROM quizzes WHERE lesson_id=?", (lesson_id,), one=True)
    if not quiz:
        abort(404)
    questions = json.loads(quiz["questions"])
    correct = 0
    for i, qq in enumerate(questions):
        if request.form.get(f"q{i}") == str(qq.get("answer")):
            correct += 1
    pct = round(100 * correct / len(questions)) if questions else 0
    passed = pct >= quiz["pass_percent"]
    run("INSERT INTO quiz_attempts (quiz_id, user_id, score_percent, passed, created_at)"
        " VALUES (?,?,?,?,?)", (quiz["id"], user["id"], pct, int(passed), now_iso()))
    flash(f"Quiz: {pct}% — {'passed' if passed else 'not passed yet, try again'}.")
    return redirect(url_for("lesson_detail", slug=slug, lesson_id=lesson_id))


@app.route("/g/<slug>/certificate/<int:course_id>")
@login_required
def certificate(slug, course_id):
    grp = get_group(slug)
    user = current_user()
    cert = q("SELECT * FROM certificates WHERE user_id=? AND course_id=?",
             (user["id"], course_id), one=True)
    if not cert:
        abort(404)
    course = q("SELECT * FROM courses WHERE id=?", (course_id,), one=True)
    return render_template("certificate.html", grp=grp, course=course, cert=cert, user=user)


# -------------------------------------------------------------- calendar --
@app.route("/g/<slug>/calendar")
@login_required
def calendar(slug):
    grp = get_group(slug)
    user = current_user()
    events = q("SELECT * FROM events WHERE group_id=? ORDER BY starts_at", (grp["id"],))
    my_rsvps = {r["event_id"]: r["status"] for r in
                q("SELECT event_id, status FROM rsvps WHERE user_id=?", (user["id"],))}
    return render_template("calendar.html", grp=grp, events=events, my_rsvps=my_rsvps,
                           role=user_role(user, grp), tz="UTC")


@app.route("/g/<slug>/event/new", methods=["POST"])
@login_required
def event_new(slug):
    grp = get_group(slug)
    require_role(grp, "owner", "admin", "moderator")
    user = current_user()
    title = request.form.get("title", "").strip()
    starts = request.form.get("starts_at", "").strip()
    ends = request.form.get("ends_at", "").strip()
    if not title or not starts:
        flash("An event needs a title and a start time.")
        return redirect(url_for("calendar", slug=slug))
    if not ends:
        ends = (datetime.fromisoformat(starts) + timedelta(hours=1)).isoformat()
    run("""INSERT INTO events (group_id, title, description, starts_at, ends_at,
             recurrence, location_type, location_url, is_webinar, is_hangout, created_by, created_at)
             VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (grp["id"], title, request.form.get("description", ""), starts, ends,
         request.form.get("recurrence", "none"),
         request.form.get("location_type", "skool_call"),
         request.form.get("location_url", ""),
         1 if request.form.get("is_webinar") else 0,
         1 if request.form.get("is_hangout") else 0, user["id"], now_iso()))
    return redirect(url_for("calendar", slug=slug))


@app.route("/g/<slug>/event/<int:event_id>/rsvp", methods=["POST"])
@login_required
def event_rsvp(slug, event_id):
    grp = get_group(slug)
    user = current_user()
    status = request.form.get("status", "going")
    if status not in ("going", "maybe", "not_going"):
        abort(400)
    run("""INSERT INTO rsvps (event_id, user_id, status) VALUES (?,?,?)
           ON CONFLICT(event_id, user_id) DO UPDATE SET status=excluded.status""",
        (event_id, user["id"], status))
    return redirect(url_for("calendar", slug=slug))


@app.route("/g/<slug>/call/<int:event_id>")
@login_required
def live_call(slug, event_id):
    """Live-call room page. BYOK: joins the configured provider link
    (Jitsi / Meet / Zoom) — nothing is faked as a working in-app call."""
    grp = get_group(slug)
    user = current_user()
    ev = q("SELECT * FROM events WHERE id=? AND group_id=?", (event_id, grp["id"]), one=True)
    if not ev:
        abort(404)
    going = q("SELECT COUNT(*) c FROM rsvps WHERE event_id=? AND status='going'",
              (event_id,), one=True)["c"]
    return render_template("call.html", grp=grp, event=ev, going=going)


# ----------------------------------------------------------- leaderboard --
@app.route("/g/<slug>/leaderboard")
@login_required
def leaderboard(slug):
    grp = get_group(slug)
    user = current_user()
    period = request.args.get("period", "all")
    members = q("SELECT u.id, u.username, m.role FROM users u "
                "JOIN memberships m ON m.user_id=u.id WHERE m.group_id=?",
                (grp["id"],))
    rows = []
    for m in members:
        if m["role"] in ("owner", "admin"):
            continue  # Skool: admins/owners don't show on the leaderboard
        pts = group_points(m["id"], grp["id"])
        rows.append({"username": m["username"], "points": pts,
                     "level": level_for_points(pts),
                     "level_name": level_name(grp["id"], level_for_points(pts))})
    rows.sort(key=lambda r: -r["points"])
    return render_template("leaderboard.html", grp=grp, rows=rows, period=period,
                           my_level=level_info(user["id"], grp["id"]) if user else None)


# --------------------------------------------------------------- members --
@app.route("/g/<slug>/members")
@login_required
def group_members(slug):
    grp = get_group(slug)
    user = current_user()
    search = request.args.get("q", "").strip()
    sql = """SELECT u.*, m.role, m.tier FROM users u
             JOIN memberships m ON m.user_id=u.id WHERE m.group_id=?"""
    args = [grp["id"]]
    if search:
        sql += " AND u.username LIKE ?"
        args.append(f"%{search}%")
    sql += " ORDER BY u.username"
    members = q(sql, args)
    out = []
    for m in members:
        li = level_info(m["id"], grp["id"])
        out.append({**dict(m), "points": li["points"], "level": li["level"]})
    return render_template("members.html", grp=grp, members=out, search=search,
                           role=user_role(user, grp))


@app.route("/g/<slug>/members/<int:user_id>/role", methods=["POST"])
@login_required
def member_role(slug, user_id):
    grp = get_group(slug)
    require_role(grp, "owner", "admin")
    role = request.form.get("role", "member")
    if role not in ("admin", "moderator", "billing", "member"):
        abort(400)
    run("UPDATE memberships SET role=? WHERE user_id=? AND group_id=?",
        (role, user_id, grp["id"]))
    return redirect(url_for("group_members", slug=slug))


# ------------------------------------------------------------------ chat --
@app.route("/g/<slug>/chat")
@login_required
def chat_inbox(slug):
    grp = get_group(slug)
    user = current_user()
    if not grp["chat_enabled"]:
        flash("Chat is turned off for this group.")
        return redirect(url_for("group_home", slug=slug))
    partners = q("""SELECT DISTINCT u.id, u.username FROM users u
                    JOIN messages m ON (m.sender_id=u.id OR m.recipient_id=u.id)
                    WHERE m.group_id=? AND u.id != ?
                    AND (m.sender_id=? OR m.recipient_id=?)""",
                 (grp["id"], user["id"], user["id"], user["id"]))
    members = q("""SELECT u.id, u.username FROM users u
                   JOIN memberships m ON m.user_id=u.id
                   WHERE m.group_id=? AND u.id != ? ORDER BY u.username""",
                (grp["id"], user["id"]))
    return render_template("chat.html", grp=grp, partners=partners, members=members,
                           thread=None, other=None)


@app.route("/g/<slug>/chat/<int:other_id>", methods=["GET", "POST"])
@login_required
def chat_thread(slug, other_id):
    grp = get_group(slug)
    user = current_user()
    if not grp["chat_enabled"]:
        abort(403)
    other = q("SELECT * FROM users WHERE id=?", (other_id,), one=True)
    if not other:
        abort(404)
    li = level_info(user["id"], grp["id"])
    if request.method == "POST":
        if li["level"] < (grp["require_level_to_chat"] or 1):
            flash(f"Chat unlocks at Level {grp['require_level_to_chat']}.")
            return redirect(url_for("chat_thread", slug=slug, other_id=other_id))
        body = request.form.get("body", "").strip()
        if body:
            run("""INSERT INTO messages (group_id, sender_id, recipient_id, body, created_at)
                   VALUES (?,?,?,?,?)""", (grp["id"], user["id"], other_id, body, now_iso()))
            notify(other_id, grp["id"], "dm",
                   f"{user['username']} sent you a message in {grp['name']}.",
                   url_for("chat_thread", slug=slug, other_id=user["id"]))
        return redirect(url_for("chat_thread", slug=slug, other_id=other_id))
    thread = q("""SELECT * FROM messages WHERE group_id=?
                  AND ((sender_id=? AND recipient_id=?) OR (sender_id=? AND recipient_id=?))
                  ORDER BY created_at""",
               (grp["id"], user["id"], other_id, other_id, user["id"]))
    return render_template("chat.html", grp=grp, partners=[], members=[], thread=thread,
                           other=other)


# ------------------------------------------------------- search & notify --
@app.route("/g/<slug>/search")
@login_required
def group_search(slug):
    grp = get_group(slug)
    term = request.args.get("q", "").strip()
    results = {"posts": [], "lessons": [], "members": []}
    if term:
        like = f"%{term}%"
        results["posts"] = q("""SELECT p.*, u.username author FROM posts p
                                JOIN users u ON u.id=p.author_id
                                WHERE p.group_id=? AND p.scheduled_at=''
                                AND (p.title LIKE ? OR p.body LIKE ?)
                                ORDER BY p.created_at DESC LIMIT 20""",
                             (grp["id"], like, like))
        results["lessons"] = q("""SELECT l.*, c.title course FROM lessons l
                                  JOIN courses c ON c.id=l.course_id
                                  WHERE c.group_id=? AND (l.title LIKE ? OR l.body LIKE ?
                                  OR l.transcript LIKE ?) LIMIT 20""",
                               (grp["id"], like, like, like))
        results["members"] = q("""SELECT u.* FROM users u JOIN memberships m ON m.user_id=u.id
                                  WHERE m.group_id=? AND u.username LIKE ? LIMIT 20""",
                               (grp["id"], like))
    return render_template("search.html", grp=grp, q=term, results=results)


@app.route("/notifications")
@login_required
def notifications():
    user = current_user()
    notes = q("SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC LIMIT 50",
              (user["id"],))
    run("UPDATE notifications SET is_read=1 WHERE user_id=?", (user["id"],))
    return render_template("notifications.html", notes=notes)


@app.route("/g/<slug>/review", methods=["POST"])
@login_required
def group_review(slug):
    grp = get_group(slug)
    user = current_user()
    rating = request.form.get("rating", type=int)
    if rating not in (1, 2, 3, 4, 5):
        abort(400)
    run("""INSERT INTO reviews (group_id, user_id, rating, body, created_at)
           VALUES (?,?,?,?,?) ON CONFLICT(group_id, user_id)
           DO UPDATE SET rating=excluded.rating, body=excluded.body""",
        (grp["id"], user["id"], rating, request.form.get("body", ""), now_iso()))
    return redirect(url_for("group_about", slug=slug))

# ------------------------------------------------------- settings/metrics --
@app.route("/g/<slug>/settings", methods=["GET", "POST"])
@login_required
def group_settings_page(slug):
    grp = get_group(slug)
    user, role = require_role(grp, "owner", "admin")
    settings = group_settings(grp)
    if request.method == "POST":
        action = request.form.get("action", "save")
        if action == "transfer":
            new_owner = q("SELECT * FROM users WHERE username=?",
                          (request.form.get("new_owner", "").strip(),), one=True)
            if new_owner and membership(new_owner["id"], grp["id"]):
                run("UPDATE groups SET owner_id=? WHERE id=?", (new_owner["id"], grp["id"]))
                run("UPDATE memberships SET role='owner' WHERE user_id=? AND group_id=?",
                    (new_owner["id"], grp["id"]))
                run("UPDATE memberships SET role='admin' WHERE user_id=? AND group_id=?",
                    (user["id"], grp["id"]))
                flash(f"Group transferred to {new_owner['username']}.")
            else:
                flash("New owner must be an existing member (by username).")
            return redirect(url_for("group_settings_page", slug=slug))
        # General settings save
        run("""UPDATE groups SET name=?, description=?, custom_url=?, custom_domain=?,
               growth_boost=?, map_enabled=?, chat_enabled=?, require_level_to_post=?,
               require_level_to_chat=?, stripe_publishable_key=?, stripe_mode=?,
               level_names=? WHERE id=?""",
            (request.form.get("name", grp["name"]),
             request.form.get("description", grp["description"]),
             request.form.get("custom_url", grp["custom_url"]),
             request.form.get("custom_domain", grp["custom_domain"]),
             1 if request.form.get("growth_boost") else 0,
             1 if request.form.get("map_enabled") else 0,
             1 if request.form.get("chat_enabled") else 0,
             int(request.form.get("require_level_to_post") or 1),
             int(request.form.get("require_level_to_chat") or 1),
             request.form.get("stripe_publishable_key", ""),
             request.form.get("stripe_mode", "test"),
             json.dumps({str(i): request.form.get(f"level_name_{i}", LEVEL_NAMES[i])
                         for i in range(1, 10)}),
             grp["id"]))
        settings.update({
            "autodm": bool(request.form.get("autodm")),
            "autodm_text": request.form.get("autodm_text", ""),
            "zapier_webhook": request.form.get("zapier_webhook", ""),
            "webhook_url": request.form.get("webhook_url", ""),
            "onboarding_video": request.form.get("onboarding_video", ""),
            "cancellation_video": request.form.get("cancellation_video", ""),
            "google_ads_id": request.form.get("google_ads_id", ""),
            "instant_approval": bool(request.form.get("instant_approval")),
            "smtp_host": request.form.get("smtp_host", ""),
        })
        save_group_settings(grp, settings)
        # Membership questions (up to 3)
        run("DELETE FROM membership_questions WHERE group_id=?", (grp["id"],))
        for i in range(1, 4):
            qq = request.form.get(f"question_{i}", "").strip()
            if qq:
                run("INSERT INTO membership_questions (group_id, question, field_type, position)"
                    " VALUES (?,?,?,?)",
                    (grp["id"], qq, request.form.get(f"question_{i}_type", "text"), i))
        flash("Settings saved.")
        return redirect(url_for("group_settings_page", slug=slug))
    questions = q("SELECT * FROM membership_questions WHERE group_id=? ORDER BY position",
                  (grp["id"],))
    categories = q("SELECT * FROM categories WHERE group_id=? ORDER BY position", (grp["id"],))
    queue = q("SELECT * FROM automod_queue WHERE group_id=? AND status='pending'",
              (grp["id"],))
    email_log = q("SELECT * FROM email_log WHERE group_id=? ORDER BY created_at DESC LIMIT 20",
                  (grp["id"],))
    level_names = {}
    try:
        level_names = json.loads(grp["level_names"] or "{}")
    except Exception:
        pass
    return render_template("settings.html", grp=grp, settings=settings,
                           questions=questions, categories=categories, queue=queue,
                           email_log=email_log, level_names=level_names,
                           level_defaults=LEVEL_NAMES, languages=LANGUAGES)


@app.route("/g/<slug>/settings/category", methods=["POST"])
@login_required
def category_new(slug):
    grp = get_group(slug)
    require_role(grp, "owner", "admin")
    count = q("SELECT COUNT(*) c FROM categories WHERE group_id=?", (grp["id"],), one=True)["c"]
    name = request.form.get("name", "").strip()
    if name and count < MAX_CATEGORIES:
        run("INSERT INTO categories (group_id, name, admin_only, position) VALUES (?,?,?,?)",
            (grp["id"], name, 1 if request.form.get("admin_only") else 0, count))
    elif count >= MAX_CATEGORIES:
        flash(f"Skool allows at most {MAX_CATEGORIES} categories.")
    return redirect(url_for("group_settings_page", slug=slug))


@app.route("/g/<slug>/settings/lesson", methods=["POST"])
@login_required
def lesson_new(slug):
    grp = get_group(slug)
    require_role(grp, "owner", "admin")
    course_id = request.form.get("course_id", type=int)
    course = q("SELECT * FROM courses WHERE id=? AND group_id=?", (course_id, grp["id"]), one=True)
    if not course:
        abort(404)
    count = q("SELECT COUNT(*) c FROM lessons WHERE course_id=?", (course_id,), one=True)["c"]
    title = request.form.get("title", "").strip()
    if title and count < MAX_PAGES_PER_COURSE:
        lid = run("""INSERT INTO lessons (course_id, module_id, title, kind, body,
                     video_url, file_url, transcript, position, created_at)
                     VALUES (?,?,?,?,?,?,?,?,?,?)""",
                  (course_id, request.form.get("module_id", type=int),
                   title, request.form.get("kind", "text"),
                   request.form.get("body", ""), request.form.get("video_url", ""),
                   request.form.get("file_url", ""), request.form.get("transcript", ""),
                   count, now_iso()))
        quiz_raw = request.form.get("quiz_json", "").strip()
        if quiz_raw:
            try:
                questions = json.loads(quiz_raw)
                run("INSERT INTO quizzes (lesson_id, title, questions, pass_percent)"
                    " VALUES (?,?,?,?)",
                    (lid, f"Quiz: {title}", json.dumps(questions),
                     int(request.form.get("pass_percent") or 70)))
            except Exception:
                flash("Quiz JSON was invalid — lesson saved without a quiz.")
    elif count >= MAX_PAGES_PER_COURSE:
        flash(f"Skool allows at most {MAX_PAGES_PER_COURSE} pages per course.")
    return redirect(url_for("course_detail", slug=slug, course_id=course_id))


@app.route("/g/<slug>/settings/automod/<int:item_id>", methods=["POST"])
@login_required
def automod_review(slug, item_id):
    grp = get_group(slug)
    require_role(grp, "owner", "admin", "moderator")
    action = request.form.get("action")
    if action == "approve":
        run("UPDATE automod_queue SET status='approved' WHERE id=?", (item_id,))
    elif action == "remove":
        item = q("SELECT * FROM automod_queue WHERE id=?", (item_id,), one=True)
        if item and item["post_id"]:
            run("DELETE FROM posts WHERE id=?", (item["post_id"],))
        run("UPDATE automod_queue SET status='removed' WHERE id=?", (item_id,))
    return redirect(url_for("group_settings_page", slug=slug))


@app.route("/g/<slug>/metrics")
@login_required
def group_metrics(slug):
    grp = get_group(slug)
    require_role(grp, "owner", "admin")
    members = q("SELECT COUNT(*) c FROM memberships WHERE group_id=?", (grp["id"],), one=True)["c"]
    mrr = q("SELECT COALESCE(SUM(amount_cents),0) s FROM purchases "
            "WHERE group_id=? AND kind='membership'", (grp["id"],), one=True)["s"]
    posts = q("SELECT COUNT(*) c FROM posts WHERE group_id=?", (grp["id"],), one=True)["c"]
    lessons_done = q("""SELECT COUNT(*) c FROM lesson_progress lp
                        JOIN lessons l ON l.id=lp.lesson_id
                        JOIN courses c2 ON c2.id=l.course_id
                        WHERE c2.group_id=?""", (grp["id"],), one=True)["c"]
    reviews = q("SELECT COUNT(*) c FROM reviews WHERE group_id=?", (grp["id"],), one=True)["c"]
    avg_rating = q("SELECT AVG(rating) a FROM reviews WHERE group_id=?",
                   (grp["id"],), one=True)["a"]
    traffic = {
        "invites": q("SELECT COALESCE(SUM(uses),0) s FROM invites WHERE group_id=?",
                     (grp["id"],), one=True)["s"],
        "affiliates": q("SELECT COUNT(*) c FROM affiliates WHERE group_id=?",
                        (grp["id"],), one=True)["c"],
        "discovery": max(0, members - 1),
    }
    return render_template("metrics.html", grp=grp, members=members, mrr=mrr,
                           posts=posts, lessons_done=lessons_done, reviews=reviews,
                           avg_rating=avg_rating, traffic=traffic)


# ------------------------------------------------------------------- api --
@app.route("/api/v1/groups")
def api_groups():
    """Public API (Skool has none) — list public groups."""
    groups = q("SELECT id, name, slug, description, pricing_model, price_cents, created_at"
               " FROM groups WHERE is_public=1")
    return jsonify([dict(r) for r in groups])


@app.route("/api/v1/groups/<slug>/posts")
def api_posts(slug):
    grp = get_group(slug)
    posts = q("""SELECT p.id, p.title, p.body, p.media_type, p.created_at,
                 u.username author FROM posts p JOIN users u ON u.id=p.author_id
                 WHERE p.group_id=? AND p.scheduled_at='' ORDER BY p.created_at DESC LIMIT 50""",
              (grp["id"],))
    return jsonify([dict(r) for r in posts])


@app.route("/api/v1/groups/<slug>/courses")
def api_courses(slug):
    grp = get_group(slug)
    courses = q("SELECT id, title, description, required_level, price_cents, drip_days"
                " FROM courses WHERE group_id=?", (grp["id"],))
    return jsonify([dict(r) for r in courses])


@app.route("/health")
def health():
    return jsonify({"status": "ok", "app": "LearnLoop"})


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port)
