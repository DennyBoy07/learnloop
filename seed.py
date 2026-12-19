"""Seed LearnLoop with demo data: one group, one course, posts, members, events.

Run:  python seed.py   (uses LEARNLOOP_DB or ./learnloop.db)
Demo logins: owner@demo.local / demo1234, member@demo.local / demo1234
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from app import app, init_db, run, q, now_iso  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402


def main():
    init_db()
    with app.app_context():
        if q("SELECT id FROM groups WHERE slug='maker-loop'", one=True):
            print("Demo data already seeded.")
            return
        owner = run("INSERT INTO users (username, email, password_hash, created_at)"
                    " VALUES (?,?,?,?)",
                    ("denny", "owner@demo.local", generate_password_hash("demo1234"), now_iso()))
        member = run("INSERT INTO users (username, email, password_hash, created_at)"
                     " VALUES (?,?,?,?)",
                     ("riya", "member@demo.local", generate_password_hash("demo1234"), now_iso()))
        gid = run("""INSERT INTO groups (name, slug, description, cover_emoji, owner_id,
                     pricing_model, price_cents, created_at)
                     VALUES (?,?,?,?,?,?,?,?)""",
                  ("The Maker Loop", "maker-loop",
                   "A free community for makers learning to build in public — "
                   "discussions, courses, live calls and a leaderboard.",
                   "🛠️", owner, "freemium", 900, now_iso()))
        for uid, role in ((owner, "owner"), (member, "member")):
            run("INSERT INTO memberships (user_id, group_id, role, joined_at) VALUES (?,?,?,?)",
                (uid, gid, role, now_iso()))
        cats = {}
        for i, name in enumerate(["General", "Announcements", "Wins", "Questions"]):
            cats[name] = run("INSERT INTO categories (group_id, name, position) VALUES (?,?,?)",
                             (gid, name, i))
        posts = [
            ("Welcome to The Maker Loop 👋", "Introduce yourself: what are you building this week?",
             "Announcements", "text", "", True),
            ("My first win: shipped my side project", "After 3 weekends of work, v1 is live. Ask me anything!",
             "Wins", "text", "", False),
            ("What should our next live call cover?", "Vote below — or suggest a topic in the comments.",
             "Questions", "poll", "", False),
        ]
        post_ids = []
        for title, body, cat, mtype, murl, pinned in posts:
            poll = json.dumps(["Pricing", "Marketing", "Building in public", "Hiring"]) \
                if mtype == "poll" else "[]"
            pid = run("""INSERT INTO posts (group_id, author_id, category_id, title, body,
                         media_type, media_url, poll_options, pinned, published_at, created_at)
                         VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                      (gid, owner if pinned else member, cats[cat], title, body,
                       mtype, murl, poll, int(pinned), now_iso(), now_iso()))
            post_ids.append(pid)
        run("INSERT INTO comments (post_id, author_id, body, created_at) VALUES (?,?,?,?)",
            (post_ids[0], member, "Hey! I'm Riya — building a habit tracker. Excited to be here.", now_iso()))
        run("INSERT INTO comments (post_id, author_id, body, created_at) VALUES (?,?,?,?)",
            (post_ids[1], owner, "Congrats! What was the hardest part?", now_iso()))
        # Likes -> member earns points (1 per like received)
        run("INSERT INTO likes (user_id, target_type, target_id, created_at) VALUES (?,?,?,?)",
            (owner, "post", post_ids[1], now_iso()))
        run("INSERT INTO likes (user_id, target_type, target_id, created_at) VALUES (?,?,?,?)",
            (owner, "post", post_ids[0], now_iso()))
        # Course: 1 module, 3 lessons (text, video, file) + quiz on lesson 2
        cid = run("""INSERT INTO courses (group_id, title, description, required_level, created_at)
                     VALUES (?,?,?,?,?)""",
                  (gid, "Build in Public 101",
                   "Ship something small every week — and tell people about it.", 1, now_iso()))
        mid = run("INSERT INTO modules (course_id, title, position) VALUES (?,?,?)",
                  (cid, "Week 1 — Start", 0))
        l1 = run("""INSERT INTO lessons (course_id, module_id, title, kind, body, position, created_at)
                    VALUES (?,?,?,?,?,?,?)""",
                 (cid, mid, "Pick one tiny idea", "text",
                  "A good first project fits on one line. Write yours down before you build anything.", 0, now_iso()))
        l2 = run("""INSERT INTO lessons (course_id, module_id, title, kind, body, video_url,
                    transcript, position, created_at) VALUES (?,?,?,?,?,?,?,?,?)""",
                 (cid, mid, "Ship v0.1 in a weekend", "video",
                  "Watch the walkthrough, then ship your own v0.1.",
                  "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                  "Welcome to the walkthrough. In this lesson we ship version zero point one in a weekend.", 1, now_iso()))
        run("INSERT INTO quizzes (lesson_id, title, questions, pass_percent) VALUES (?,?,?,?)",
            (l2, "Quiz: Ship v0.1 in a weekend",
             json.dumps([{"q": "What should v0.1 include?",
                          "options": ["Every feature you can think of", "The smallest thing people can use", "A perfect design"],
                          "answer": 1},
                         {"q": "How long should v0.1 take?",
                          "options": ["A weekend", "Six months", "Until it is perfect"],
                          "answer": 0}]), 70))
        run("""INSERT INTO lessons (course_id, module_id, title, kind, body, file_url, position, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (cid, mid, "Launch checklist (PDF)", "file",
             "Work through the checklist before you announce.", "/static/launch-checklist.pdf", 2, now_iso()))
        run("INSERT INTO lesson_progress (user_id, lesson_id, completed_at) VALUES (?,?,?)",
            (member, l1, now_iso()))
        # Calendar: weekly call + a webinar
        start = (datetime.now(timezone.utc) + timedelta(days=2)).replace(minute=0, second=0, microsecond=0)
        run("""INSERT INTO events (group_id, title, description, starts_at, ends_at, recurrence,
                 location_type, location_url, created_by, created_at)
                 VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (gid, "Weekly build call", "Show what you shipped, get feedback.",
             start.isoformat(), (start + timedelta(hours=1)).isoformat(), "weekly",
             "skool_call", "", owner, now_iso()))
        run("""INSERT INTO events (group_id, title, description, starts_at, ends_at, recurrence,
                 location_type, location_url, is_webinar, created_by, created_at)
                 VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (gid, "Pricing your first product", "One-to-many webinar on pricing.",
             (start + timedelta(days=5)).isoformat(), (start + timedelta(days=5, hours=1)).isoformat(),
             "none", "meet", "https://meet.google.com/demo-room", 1, owner, now_iso()))
        run("INSERT INTO invites (group_id, code, created_by, created_at) VALUES (?,?,?,?)",
            (gid, "maker-loop", owner, now_iso()))
        print("Seeded: group 'maker-loop' (The Maker Loop), course, 3 posts, 2 members, 2 events.")
        print("Log in as owner@demo.local / demo1234 or member@demo.local / demo1234.")


if __name__ == "__main__":
    main()
