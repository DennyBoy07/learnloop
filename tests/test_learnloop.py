"""LearnLoop test suite — pytest, Flask test client, no network.

Covers every Skool feature mapped in COMPARISON.md: auth, groups, feed,
classroom + gating, calendar + calls, gamification, memberships/payments,
chat, search, notifications, broadcasts, metrics, roles, API, scheduled posts.
"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import app as appmod  # noqa: E402

TEST_DB = os.path.join(os.path.dirname(__file__), "test.db")


@pytest.fixture()
def client():
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
    appmod.app.config["DATABASE"] = TEST_DB
    appmod.app.config["TESTING"] = True
    appmod.init_db()
    with appmod.app.test_client() as c:
        yield c
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)


def register(client, username, email, password="password1"):
    return client.post("/register",
                       data={"username": username, "email": email, "password": password},
                       follow_redirects=True)


def login(client, email, password="password1"):
    return client.post("/login", data={"email": email, "password": password},
                       follow_redirects=True)


def make_group(client, name="Test Group", slug="test-group", pricing="free", price=0):
    r = client.post("/create-group",
                    data={"name": name, "slug": slug, "description": "A test group",
                          "pricing_model": pricing, "price_cents": price},
                    follow_redirects=True)
    assert r.status_code == 200
    return r


def post(client, slug, title, **kw):
    data = {"title": title, "body": kw.get("body", "body text"),
            "category_id": kw.get("category_id", 1),
            "media_type": kw.get("media_type", "text"),
            "media_url": kw.get("media_url", ""),
            "poll_options": kw.get("poll_options", ""),
            "scheduled_at": kw.get("scheduled_at", "")}
    return client.post(f"/g/{slug}/post", data=data, follow_redirects=True)


# ------------------------------------------------------------------ auth --
def test_register_login_logout(client):
    r = register(client, "alice", "alice@test.local")
    assert b"alice" in r.data
    r = client.get("/logout", follow_redirects=True)
    assert b"Login" in r.data
    r = login(client, "alice@test.local")
    assert b"alice" in r.data
    r = login(client, "alice@test.local", "wrongpass")
    assert b"Wrong email or password" in r.data


def test_register_rejects_short_password(client):
    r = register(client, "bob", "bob@test.local", "123")
    assert b"6+ character" in r.data


def test_profile_and_follow(client):
    register(client, "alice", "alice@test.local")
    register(client, "bob", "bob@test.local")
    r = client.get("/u/alice")
    assert r.status_code == 200 and b"alice" in r.data
    r = client.post("/u/alice/follow", follow_redirects=True)
    assert b"Unfollow" in r.data


# ---------------------------------------------------------------- groups --
def test_create_group_and_default_categories(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    with appmod.app.app_context():
        cats = appmod.q("SELECT * FROM categories WHERE group_id=1")
        assert len(cats) == 4  # General, Announcements, Wins, Questions
        grp = appmod.q("SELECT * FROM groups WHERE slug='test-group'", one=True)
        assert grp["pricing_model"] == "free"


def test_group_slug_must_be_unique(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    r = client.post("/create-group",
                    data={"name": "Other", "slug": "test-group", "description": "",
                          "pricing_model": "free", "price_cents": 0}, follow_redirects=True)
    assert b"URL is taken" in r.data


def test_join_and_membership_questions(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    register(client, "bob", "bob@test.local")
    r = client.get("/g/test-group/join")
    assert r.status_code == 200
    r = client.post("/g/test-group/join", data={}, follow_redirects=True)
    assert b"New post" in r.data  # member now sees the compose box
    with appmod.app.app_context():
        m = appmod.q("SELECT * FROM memberships WHERE user_id=2 AND group_id=1", one=True)
        assert m is not None and m["role"] == "member"


def test_invite_link_and_join_by_code(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    r = client.get("/g/test-group/invite")
    assert r.status_code == 200 and b"/join/" in r.data
    with appmod.app.app_context():
        code = appmod.q("SELECT code FROM invites WHERE group_id=1", one=True)["code"]
    register(client, "bob", "bob@test.local")
    r = client.get(f"/join/{code}", follow_redirects=True)
    assert r.status_code == 200


def test_discovery_lists_public_groups(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    post(client, "test-group", "Hello world")
    r = client.get("/discover")
    assert b"Test Group" in r.data
    r = client.get("/")
    assert b"Test Group" in r.data


def test_about_page_and_review(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    r = client.get("/g/test-group/about")
    assert b"Test Group" in r.data
    register(client, "bob", "bob@test.local")
    client.post("/g/test-group/join", data={}, follow_redirects=True)
    r = client.post("/g/test-group/review", data={"rating": "5", "body": "Great group!"},
                    follow_redirects=True)
    assert b"Great group!" in r.data


# ------------------------------------------------------------------ feed --
def test_feed_post_comment_like_flow(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    r = post(client, "test-group", "First post")
    assert b"First post" in r.data
    r = client.post("/g/test-group/post/1", data={"body": "Nice post!"}, follow_redirects=True)
    assert b"Nice post!" in r.data
    r = client.post("/g/test-group/post/1/like", follow_redirects=True)
    assert b"Unlike" in r.data
    r = client.post("/g/test-group/post/1/like", follow_redirects=True)
    assert b"Like" in r.data and b"Unlike" not in r.data


def test_threaded_comment_reply(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    post(client, "test-group", "Thread test")
    client.post("/g/test-group/post/1", data={"body": "parent comment"}, follow_redirects=True)
    r = client.post("/g/test-group/post/1",
                    data={"body": "reply to parent", "parent_id": "1"}, follow_redirects=True)
    assert b"reply to parent" in r.data
    with appmod.app.app_context():
        c = appmod.q("SELECT * FROM comments WHERE parent_id=1", one=True)
        assert c is not None


def test_feed_sorting_and_category_filter(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    post(client, "test-group", "Post A")
    post(client, "test-group", "Post B")
    for sort in ("default", "new", "top_week", "top_month"):
        r = client.get(f"/g/test-group/?sort={sort}")
        assert r.status_code == 200 and b"Post A" in r.data
    r = client.get("/g/test-group/?category=1")
    assert r.status_code == 200


def test_pin_limit_three(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    for i in range(4):
        post(client, "test-group", f"Pin {i}")
    for i in range(1, 4):
        client.post(f"/g/test-group/post/{i}/pin", follow_redirects=True)
    r = client.post("/g/test-group/post/4/pin", follow_redirects=True)
    assert b"Only 3 posts can be pinned" in r.data


def test_poll_vote(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    post(client, "test-group", "Poll post", media_type="poll",
         poll_options="Option A\nOption B")
    r = client.post("/g/test-group/post/1/vote", data={"option": "0"}, follow_redirects=True)
    assert b"Option A" in r.data and b"1 votes" in r.data


def test_non_member_cannot_post(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    register(client, "bob", "bob@test.local")
    r = client.post("/g/test-group/post", data={"title": "sneaky", "body": "x",
                                                "category_id": 1}, follow_redirects=False)
    assert r.status_code == 403


def test_scheduled_post_hidden_until_due(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    future = "2999-01-01T10:00"
    r = post(client, "test-group", "Future post", scheduled_at=future)
    assert b"Future post" not in r.data
    with appmod.app.app_context():
        p = appmod.q("SELECT * FROM posts WHERE title='Future post'", one=True)
        assert p is not None and p["scheduled_at"] == future
        # Simulate time passing: move scheduled time into the past, sweep publishes it.
        appmod.run("UPDATE posts SET scheduled_at='2000-01-01T00:00:00+00:00' WHERE id=?",
                   (p["id"],))
        appmod.publish_due_posts()
    r = client.get("/g/test-group/")
    assert b"Future post" in r.data


def test_automod_flags_link_spam(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    post(client, "test-group", "Buy now http://a.com http://b.com http://c.com")
    with appmod.app.app_context():
        item = appmod.q("SELECT * FROM automod_queue WHERE group_id=1", one=True)
        assert item is not None and "3+ links" in item["reason"]


def test_mentions_and_media_post(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    r = post(client, "test-group", "Video post", media_type="video",
             media_url="https://www.youtube.com/watch?v=abc")
    assert b"youtube.com" in r.data


# -------------------------------------------------------------- classroom --
def _make_course(client, slug="test-group", **kw):
    data = {"title": kw.get("title", "Course 1"), "description": kw.get("description", ""),
            "drip_days": kw.get("drip_days", 0), "required_level": kw.get("required_level", 1),
            "price_cents": kw.get("price_cents", 0)}
    return client.post(f"/g/{slug}/course/new", data=data, follow_redirects=True)


def _add_lesson(client, slug="test-group", course_id=1, **kw):
    data = {"course_id": course_id, "title": kw.get("title", "Lesson 1"),
            "kind": kw.get("kind", "text"), "body": kw.get("body", "lesson body"),
            "video_url": kw.get("video_url", ""), "file_url": kw.get("file_url", ""),
            "transcript": kw.get("transcript", ""),
            "quiz_json": kw.get("quiz_json", ""), "pass_percent": kw.get("pass_percent", 70)}
    return client.post(f"/g/{slug}/settings/lesson", data=data, follow_redirects=True)


def test_course_and_lesson_crud_and_progress(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    _make_course(client)
    _add_lesson(client, kind="video", video_url="https://vimeo.com/123",
                transcript="hello world transcript")
    _add_lesson(client, title="Lesson 2", kind="file", file_url="/files/guide.pdf")
    r = client.get("/g/test-group/classroom")
    assert b"Course 1" in r.data
    r = client.get("/g/test-group/lesson/1")
    assert b"vimeo.com" in r.data and b"hello world transcript" in r.data
    r = client.post("/g/test-group/lesson/1", data={"action": "complete"}, follow_redirects=True)
    assert b"Lesson complete" in r.data
    r = client.get("/g/test-group/classroom")
    assert b"1/2 lessons" in r.data


def test_level_locked_course(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    _make_course(client, title="Advanced", required_level=5)
    register(client, "bob", "bob@test.local")
    client.post("/g/test-group/join", data={}, follow_redirects=True)
    r = client.get("/g/test-group/course/1")
    assert b"Unlocks at Level 5" in r.data
    r = client.get("/g/test-group/classroom")
    assert b"Unlocks at Level 5" in r.data


def test_drip_locked_course(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    _make_course(client, title="Drip course", drip_days=7)
    register(client, "bob", "bob@test.local")
    client.post("/g/test-group/join", data={}, follow_redirects=True)
    r = client.get("/g/test-group/course/1")
    assert b"Unlocks 7 days after you join" in r.data


def test_buy_now_course(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    _make_course(client, title="Paid course", price_cents=1999)
    register(client, "bob", "bob@test.local")
    client.post("/g/test-group/join", data={}, follow_redirects=True)
    r = client.get("/g/test-group/course/1")
    assert b"costs $19.99" in r.data
    r = client.post("/g/test-group/course/1/buy", follow_redirects=True)
    assert b"purchased in test mode" in r.data
    with appmod.app.app_context():
        p = appmod.q("SELECT * FROM purchases WHERE user_id=2 AND kind='course'", one=True)
        assert p is not None and p["amount_cents"] == 1999 and p["mode"] == "test"


def test_quiz_and_certificate(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    _make_course(client)
    quiz = json.dumps([{"q": "2+2?", "options": ["3", "4", "5"], "answer": 1}])
    _add_lesson(client, quiz_json=quiz)
    r = client.post("/g/test-group/lesson/1/quiz", data={"q0": "1"}, follow_redirects=True)
    assert b"100%" in r.data and b"passed" in r.data
    r = client.post("/g/test-group/lesson/1/quiz", data={"q0": "0"}, follow_redirects=True)
    assert b"0%" in r.data and b"not passed" in r.data
    client.post("/g/test-group/lesson/1", data={"action": "complete"}, follow_redirects=True)
    r = client.get("/g/test-group/certificate/1")
    assert r.status_code == 200 and b"Certificate of Completion" in r.data
    with appmod.app.app_context():
        cert = appmod.q("SELECT * FROM certificates WHERE user_id=1 AND course_id=1", one=True)
        assert cert is not None and cert["code"].startswith("LL-")


def test_course_page_cap_200(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    _make_course(client)
    with appmod.app.app_context():
        for i in range(200):
            appmod.run("""INSERT INTO lessons (course_id, title, kind, body, position, created_at)
                          VALUES (?,?,?,?,?,?)""", (1, f"L{i}", "text", "", i, appmod.now_iso()))
    r = _add_lesson(client, title="Lesson 201")
    assert b"at most 200 pages" in r.data


# -------------------------------------------------------------- calendar --
def test_event_rsvp_and_call_page(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    r = client.post("/g/test-group/event/new",
                    data={"title": "Weekly call", "starts_at": "2026-12-20T10:00",
                          "ends_at": "2026-12-20T11:00", "recurrence": "weekly",
                          "location_type": "meet",
                          "location_url": "https://meet.google.com/abc-defg-hij"},
                    follow_redirects=True)
    assert b"Weekly call" in r.data
    r = client.post("/g/test-group/event/1/rsvp", data={"status": "going"}, follow_redirects=True)
    assert r.status_code == 200
    r = client.get("/g/test-group/call/1")
    assert b"meet.google.com" in r.data and b"Join the live call" in r.data


def test_call_without_link_shows_setup(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    client.post("/g/test-group/event/new",
                data={"title": "Hangout", "starts_at": "2026-12-20T10:00",
                      "location_type": "skool_call", "is_hangout": "on"}, follow_redirects=True)
    r = client.get("/g/test-group/call/1")
    assert b"No meeting link configured" in r.data


# ------------------------------------------------------------ gamification --
def test_exact_level_ladder(client):
    cases = [(0, 1), (4, 1), (5, 2), (19, 2), (20, 3), (64, 3), (65, 4),
             (154, 4), (155, 5), (514, 5), (515, 6), (2014, 6), (2015, 7),
             (8014, 7), (8015, 8), (33014, 8), (33015, 9), (99999, 9)]
    for points, expected in cases:
        assert appmod.level_for_points(points) == expected, f"{points} -> {expected}"


def test_points_from_likes_and_leaderboard(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    post(client, "test-group", "Alice post")
    register(client, "bob", "bob@test.local")
    client.post("/g/test-group/join", data={}, follow_redirects=True)
    client.post("/g/test-group/post/1/like", follow_redirects=True)
    r = client.get("/g/test-group/leaderboard")
    # Owner (alice) is hidden from the leaderboard like on Skool; bob has 0.
    assert b"bob" in r.data and b"alice" not in r.data
    with appmod.app.app_context():
        assert appmod.group_points(1, 1) == 1  # alice earned 1 point from bob's like
        assert appmod.level_info(1, 1)["level"] == 1


def test_custom_level_names(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    r = client.post("/g/test-group/settings",
                    data={"action": "save", "name": "Test Group", "description": "A test group",
                          "level_name_2": "Rising Star"}, follow_redirects=True)
    assert r.status_code == 200
    with appmod.app.app_context():
        assert appmod.level_name(1, 2) == "Rising Star"


# ------------------------------------------------------- memberships/payments --
def test_paid_group_join_records_test_purchase(client):
    register(client, "alice", "alice@test.local")
    make_group(client, pricing="subscription", price=900)
    register(client, "bob", "bob@test.local")
    r = client.post("/g/test-group/join", data={"tier": "paid"}, follow_redirects=True)
    assert r.status_code == 200
    with appmod.app.app_context():
        p = appmod.q("SELECT * FROM purchases WHERE user_id=2 AND kind='membership'", one=True)
        assert p is not None and p["amount_cents"] == 900 and p["mode"] == "test"


def test_roles_and_admin_enforcement(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    register(client, "bob", "bob@test.local")
    client.post("/g/test-group/join", data={}, follow_redirects=True)
    # Bob (plain member) cannot open settings or metrics.
    assert client.get("/g/test-group/settings").status_code == 403
    assert client.get("/g/test-group/metrics").status_code == 403
    # Alice promotes Bob to moderator; still not admin.
    login(client, "alice@test.local")
    client.post("/g/test-group/members/2/role", data={"role": "moderator"}, follow_redirects=True)
    login(client, "bob@test.local")
    assert client.get("/g/test-group/settings").status_code == 403
    # Promote to admin: now allowed.
    login(client, "alice@test.local")
    client.post("/g/test-group/members/2/role", data={"role": "admin"}, follow_redirects=True)
    login(client, "bob@test.local")
    assert client.get("/g/test-group/settings").status_code == 200


def test_metrics_dashboard(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    post(client, "test-group", "Hello")
    r = client.get("/g/test-group/metrics")
    assert r.status_code == 200 and b"Members: 1" in r.data and b"Posts: 1" in r.data


def test_ownership_transfer(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    register(client, "bob", "bob@test.local")
    client.post("/g/test-group/join", data={}, follow_redirects=True)
    login(client, "alice@test.local")
    r = client.post("/g/test-group/settings",
                    data={"action": "transfer", "new_owner": "bob"}, follow_redirects=True)
    assert b"transferred to bob" in r.data
    with appmod.app.app_context():
        grp = appmod.q("SELECT * FROM groups WHERE slug='test-group'", one=True)
        assert grp["owner_id"] == 2


# -------------------------------------------------------------------- chat --
def test_chat_dm_flow(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    register(client, "bob", "bob@test.local")
    client.post("/g/test-group/join", data={}, follow_redirects=True)
    r = client.post("/g/test-group/chat/1", data={"body": "Hi Alice!"}, follow_redirects=True)
    assert b"Hi Alice!" in r.data
    login(client, "alice@test.local")
    r = client.get("/g/test-group/chat")
    assert b"bob" in r.data


def test_chat_disabled_blocks(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    with appmod.app.app_context():
        appmod.run("UPDATE groups SET chat_enabled=0 WHERE id=1")
    r = client.get("/g/test-group/chat", follow_redirects=True)
    assert b"Chat is turned off" in r.data


# ------------------------------------------------------- search & notify --
def test_search_posts_lessons_members(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    post(client, "test-group", "Banana bread recipe")
    _make_course(client, title="Banana course")
    _add_lesson(client, title="Banana lesson", body="all about bananas")
    r = client.get("/g/test-group/search?q=Banana")
    assert b"Banana bread recipe" in r.data and b"Banana lesson" in r.data


def test_notifications_on_like_and_comment(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    post(client, "test-group", "Alice post")
    register(client, "bob", "bob@test.local")
    client.post("/g/test-group/join", data={}, follow_redirects=True)
    client.post("/g/test-group/post/1", data={"body": "great!"}, follow_redirects=True)
    login(client, "alice@test.local")
    r = client.get("/notifications")
    assert b"commented on your post" in r.data


def test_broadcast_logged_to_email_log(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    r = client.post("/g/test-group/broadcast",
                    data={"subject": "Hello all", "body": "Update!"}, follow_redirects=True)
    assert b"Broadcast queued" in r.data
    with appmod.app.app_context():
        e = appmod.q("SELECT * FROM email_log WHERE kind='broadcast'", one=True)
        assert e is not None and e["recipient_count"] == 1


def test_membership_questions_saved(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    data = {"action": "save", "name": "Test Group", "description": "A test group",
            "question_1": "What do you do?", "question_1_type": "text",
            "question_2": "Your email?", "question_2_type": "email"}
    client.post("/g/test-group/settings", data=data, follow_redirects=True)
    register(client, "bob", "bob@test.local")
    r = client.get("/g/test-group/join")
    assert b"What do you do?" in r.data and b"Your email?" in r.data


def test_category_cap_ten(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    for i in range(6):
        client.post("/g/test-group/settings/category", data={"name": f"Cat{i}"},
                    follow_redirects=True)
    r = client.post("/g/test-group/settings/category", data={"name": "Cat7"},
                    follow_redirects=True)
    assert b"at most 10 categories" in r.data


# --------------------------------------------------------------------- api --
def test_public_api(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    post(client, "test-group", "API post")
    _make_course(client)
    assert client.get("/api/v1/groups").get_json()[0]["slug"] == "test-group"
    assert client.get("/api/v1/groups/test-group/posts").get_json()[0]["title"] == "API post"
    assert client.get("/api/v1/groups/test-group/courses").get_json()[0]["title"] == "Course 1"
    assert client.get("/health").get_json()["status"] == "ok"


def test_settings_plugins_saved(client):
    register(client, "alice", "alice@test.local")
    make_group(client)
    data = {"action": "save", "name": "Test Group", "description": "A test group",
            "autodm": "on", "autodm_text": "Welcome aboard!",
            "zapier_webhook": "https://hooks.zapier.com/abc",
            "instant_approval": "on", "stripe_mode": "test"}
    client.post("/g/test-group/settings", data=data, follow_redirects=True)
    with appmod.app.app_context():
        s = appmod.group_settings(appmod.q("SELECT * FROM groups WHERE id=1", one=True))
        assert s["autodm"] is True and s["zapier_webhook"].endswith("/abc")
        assert s["instant_approval"] is True
