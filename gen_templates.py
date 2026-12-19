import os
T = os.path.expanduser("~/workspace/learnloop/templates")
os.makedirs(T, exist_ok=True)

def w(name, s):
    open(os.path.join(T, name), "w").write(s)

w("base.html", """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{% block title %}LearnLoop{% endblock %} — LearnLoop</title>
<link rel="stylesheet" href="/static/style.css"></head>
<body><header><a class="logo" href="/">🔁 LearnLoop</a>
<nav><a href="/discover">Discover</a>
{% if current_user %}<a href="/notifications">🔔 Notifications{% if unread_count %} ({{ unread_count }}){% endif %}</a>
<a href="/u/{{ current_user.username }}">{{ current_user.username }}</a>
<a href="/create-group">+ New Group</a><a href="/logout">Logout</a>
{% else %}<a href="/login">Login</a><a href="/register">Sign up</a>{% endif %}</nav></header>
<main>{% with msgs = get_flashed_messages() %}{% if msgs %}<div class="flash">{% for m in msgs %}<p>{{ m }}</p>{% endfor %}</div>{% endif %}{% endwith %}
{% block content %}{% endblock %}</main>
<footer><p>LearnLoop — free, open-source community + classroom platform (MIT). Not affiliated with Skool.</p></footer>
</body></html>""")

w("index.html", """{% extends "base.html" %}{% block title %}Discover groups{% endblock %}
{% block content %}<h1>Learn, together.</h1>
<p>Free communities with a discussion feed, Classroom courses, calendar &amp; live calls, points and levels — no monthly fee, no cut of your sales.</p>
{% if not groups %}<p>No public groups yet. <a href="/create-group">Create the first one</a>.</p>{% endif %}
<div class="cards">{% for g in groups %}<div class="card">
<div class="cover">{{ g.cover_emoji }}</div><h2><a href="/g/{{ g.slug }}/">{{ g.name }}</a></h2>
<p>{{ g.description }}</p>
<p class="meta">{{ stats[g.id].members }} members · {{ stats[g.id].posts }} posts · {{ stats[g.id].courses }} courses · {% if g.pricing_model == 'free' %}Free{% else %}${{ '%.2f'|format(g.price_cents/100) }}{% endif %}</p>
<p><a class="btn" href="/g/{{ g.slug }}/about">About &amp; join</a></p></div>{% endfor %}</div>
{% endblock %}""")

w("discover.html", """{% extends "base.html" %}{% block title %}Discover{% endblock %}
{% block content %}<h1>Discover groups</h1>
<p>Groups with a description, members and activity show up here.</p>
<div class="cards">{% for g in groups %}<div class="card"><div class="cover">{{ g.cover_emoji }}</div>
<h2><a href="/g/{{ g.slug }}/">{{ g.name }}</a></h2><p>{{ g.description }}</p>
<p><a class="btn" href="/g/{{ g.slug }}/about">About &amp; join</a></p></div>
{% else %}<p>No groups meet the Discovery bar yet.</p>{% endfor %}</div>{% endblock %}""")

w("register.html", """{% extends "base.html" %}{% block title %}Sign up{% endblock %}
{% block content %}<h1>Create your account</h1>
<form method="post"><label>Username <input name="username" required></label>
<label>Email <input name="email" type="email" required></label>
<label>Password (6+ chars) <input name="password" type="password" required></label>
<button class="btn">Sign up</button></form>{% endblock %}""")

w("login.html", """{% extends "base.html" %}{% block title %}Login{% endblock %}
{% block content %}<h1>Login</h1>
<form method="post"><label>Email <input name="email" type="email" required></label>
<label>Password <input name="password" type="password" required></label>
<button class="btn">Login</button></form>{% endblock %}""")

w("profile.html", """{% extends "base.html" %}{% block title %}{{ user.username }}{% endblock %}
{% block content %}<h1>{{ user.username }}</h1>
<p>{{ user.bio or "No bio yet." }}{% if user.location %} · 📍 {{ user.location }}{% endif %} · 🌐 {{ user.language }}</p>
{% if current_user and current_user.id != user.id %}
<form method="post" action="/u/{{ user.username }}/follow"><button class="btn">{% if following %}Unfollow{% else %}Follow{% endif %}</button></form>{% endif %}
<h2>Activity (last 30 days)</h2><div class="activity">{% for day, n in activity.items() %}
<span class="day{% if n %} on{% endif %}" title="{{ day }}: {{ n }} posts"></span>{% endfor %}</div>
<h2>Groups</h2><ul>{% for g in groups %}<li><a href="/g/{{ g.slug }}/">{{ g.name }}</a> ({{ g.role }})</li>{% else %}<li>No groups yet.</li>{% endfor %}</ul>
<h2>Recent posts</h2><ul>{% for p in posts %}<li><a href="/g/{{ p.slug }}/post/{{ p.id }}">{{ p.title }}</a> — {{ p.gname }}</li>{% else %}<li>No posts yet.</li>{% endfor %}</ul>
{% endblock %}""")

w("create_group.html", """{% extends "base.html" %}{% block title %}Create a group{% endblock %}
{% block content %}<h1>Create a group</h1>
<form method="post"><label>Group name <input name="name" required></label>
<label>URL slug <input name="slug" placeholder="my-group"></label>
<label>Description <textarea name="description"></textarea></label>
<label>Pricing model <select name="pricing_model">
<option value="free">Free</option><option value="subscription">Subscription</option>
<option value="freemium">Freemium</option><option value="tiers">Tiers</option>
<option value="one-time">One-time payment</option></select></label>
<label>Price (cents, 0 = free) <input name="price_cents" type="number" value="0"></label>
<button class="btn">Create group</button></form>{% endblock %}""")

w("group.html", """{% extends "base.html" %}{% block title %}{{ grp.name }}{% endblock %}
{% block content %}<h1>{{ grp.cover_emoji }} {{ grp.name }}</h1>
<nav class="tabs"><a href="/g/{{ grp.slug }}/">Community</a><a href="/g/{{ grp.slug }}/classroom">Classroom</a>
<a href="/g/{{ grp.slug }}/calendar">Calendar</a><a href="/g/{{ grp.slug }}/leaderboard">Leaderboard</a>
<a href="/g/{{ grp.slug }}/members">Members</a><a href="/g/{{ grp.slug }}/chat">Chat</a>
<a href="/g/{{ grp.slug }}/about">About</a>
{% if role in ('owner','admin') %}<a href="/g/{{ grp.slug }}/settings">Settings</a><a href="/g/{{ grp.slug }}/metrics">Metrics</a>{% endif %}</nav>
{% if level %}<p class="meta">You are Level {{ level.level }} ({{ level.level_name }}) · {{ level.points }} points{% if level.next_points %} · {{ level.next_points - level.points }} to Level {{ level.level + 1 }}{% endif %}</p>{% endif %}
{% if is_member %}<form method="post" action="/g/{{ grp.slug }}/post" class="compose">
<h3>New post</h3><input name="title" placeholder="Title" required>
<textarea name="body" placeholder="Share something..."></textarea>
<label>Category <select name="category_id">{% for c in categories %}<option value="{{ c.id }}">{{ c.name }}</option>{% endfor %}</select></label>
<label>Media <select name="media_type"><option value="text">Text</option><option value="photo">Photo</option><option value="video">Video</option><option value="gif">GIF</option><option value="poll">Poll</option></select></label>
<input name="media_url" placeholder="Media / embed URL (YouTube, Vimeo, image...)">
<input name="poll_options" placeholder="Poll options, one per line">
<label>Schedule for later (optional) <input name="scheduled_at" type="datetime-local"></label>
<button class="btn">Post</button></form>
{% else %}<p><a class="btn" href="/g/{{ grp.slug }}/join">Join this group to post</a></p>{% endif %}
<p>Sort: <a href="?sort=default">Default</a> · <a href="?sort=new">New</a> · <a href="?sort=top_week">Top this week</a> · <a href="?sort=top_month">Top this month</a>
{% for c in categories %} · <a href="?category={{ c.id }}">{{ c.name }}</a>{% endfor %}</p>
{% for p in posts %}<article class="post">{% if p.pinned %}📌 Pinned · {% endif %}
<h3><a href="/g/{{ grp.slug }}/post/{{ p.id }}">{{ p.title }}</a></h3>
<p class="meta">by {{ p.author }} · {{ p.cat_name or 'General' }} · ❤️ {{ p.likes }} · 💬 {{ p.comments }} · {{ p.published_at[:10] }}</p>
<p>{{ p.body[:300] }}</p>
{% if p.media_type == 'poll' %}📊 Poll — vote on the post page{% endif %}
{% if p.media_url %}<p>🔗 <a href="{{ p.media_url }}">{{ p.media_url }}</a></p>{% endif %}
</article>{% else %}<p>No posts yet — be the first.</p>{% endfor %}
{% endblock %}""")

w("about.html", """{% extends "base.html" %}{% block title %}About {{ grp.name }}{% endblock %}
{% block content %}<h1>{{ grp.cover_emoji }} {{ grp.name }}</h1><p>{{ grp.description }}</p>
<p class="meta">{{ members }} members · {% if grp.pricing_model == 'free' %}Free to join{% else %}Paid — ${{ '%.2f'|format(grp.price_cents/100) }}{% endif %}{% if grp.custom_url %} · skool-style URL: /{{ grp.custom_url }}{% endif %}{% if grp.custom_domain %} · Custom domain: {{ grp.custom_domain }}{% endif %}</p>
{% if not is_member %}<p><a class="btn" href="/g/{{ grp.slug }}/join">Join {{ grp.name }}</a></p>{% else %}<p><a class="btn" href="/g/{{ grp.slug }}/">Go to the group</a></p>{% endif %}
<h2>Reviews</h2>{% for r in reviews %}<p>⭐ {{ r.rating }}/5 — {{ r.username }}: {{ r.body }}</p>{% else %}<p>No reviews yet.</p>{% endfor %}
{% if is_member %}<form method="post" action="/g/{{ grp.slug }}/review"><label>Your rating <select name="rating"><option>5</option><option>4</option><option>3</option><option>2</option><option>1</option></select></label>
<input name="body" placeholder="What do you think?"><button class="btn">Leave a review</button></form>{% endif %}
{% endblock %}""")

w("join.html", """{% extends "base.html" %}{% block title %}Join {{ grp.name }}{% endblock %}
{% block content %}<h1>Join {{ grp.name }}</h1>
<p>{% if grp.pricing_model == 'free' %}This group is free to join.{% else %}Pricing: {{ grp.pricing_model }} — ${{ '%.2f'|format(grp.price_cents/100) }} (test mode, BYOK Stripe).{% endif %}</p>
<form method="post">{% for q in questions %}<label>{{ q.question }} <input name="q{{ q.id }}" {% if q.field_type=='email' %}type="email"{% endif %}></label>{% endfor %}
{% if grp.pricing_model in ('subscription','freemium','tiers','one-time') %}<label>Tier <select name="tier"><option value="free">Free</option><option value="paid">Paid</option></select></label>{% endif %}
<button class="btn">Join</button></form>{% endblock %}""")

w("invite.html", """{% extends "base.html" %}{% block title %}Invite — {{ grp.name }}{% endblock %}
{% block content %}<h1>Invite people to {{ grp.name }}</h1>
<p>Share this link: <code>/join/{{ invite.code }}</code></p><p>Uses so far: {{ invite.uses }}</p>
<p><a href="/g/{{ grp.slug }}/">Back to group</a></p>{% endblock %}""")

w("post.html", """{% extends "base.html" %}{% block title %}{{ post.title }}{% endblock %}
{% block content %}<h1>{{ post.title }}</h1>
<p class="meta">by <a href="/u/{{ post.author }}">{{ post.author }}</a> · {{ post.created_at[:16] }} · ❤️ {{ likes }}</p>
<p>{{ post.body }}</p>
{% if post.media_url %}<p>🔗 <a href="{{ post.media_url }}">{{ post.media_url }}</a></p>{% endif %}
{% if poll %}<form method="post" action="/g/{{ grp.slug }}/post/{{ post.id }}/vote">
{% for opt in poll %}<label><input type="radio" name="option" value="{{ loop.index0 }}"> {{ opt }} ({{ votes.get(loop.index0, 0) }} votes)</label><br>{% endfor %}
<button class="btn">Vote</button></form>{% endif %}
{% if is_member %}<form method="post" action="/g/{{ grp.slug }}/post/{{ post.id }}/like"><button class="btn">{% if liked %}Unlike ❤️{% else %}Like ❤️{% endif %}</button></form>
{% if role in ('owner','admin','moderator') %}<form method="post" action="/g/{{ grp.slug }}/post/{{ post.id }}/pin"><button class="btn">{% if post.pinned %}Unpin{% else %}Pin to feed{% endif %}</button></form>{% endif %}
<h3>Comments</h3>
<form method="post"><textarea name="body" placeholder="Write a comment..." required></textarea><button class="btn">Comment</button></form>
{% endif %}
{% for c in comments %}<div class="comment"><b>{{ c.author }}</b> · {{ c.created_at[:16] }}<p>{{ c.body }}</p>
{% if is_member %}<form method="post" action="/g/{{ grp.slug }}/comment/{{ c.id }}/like"><button>❤️ Like</button></form>
<form method="post"><input type="hidden" name="parent_id" value="{{ c.id }}"><input name="body" placeholder="Reply..." required><button>Reply</button></form>{% endif %}
</div>{% else %}<p>No comments yet.</p>{% endfor %}
<p><a href="/g/{{ grp.slug }}/">← Back to {{ grp.name }}</a></p>{% endblock %}""")

w("broadcast.html", """{% extends "base.html" %}{% block title %}Broadcast — {{ grp.name }}{% endblock %}
{% block content %}<h1>Email broadcast</h1><p>Send a post to every member's inbox in one click. No lists or tags — everyone gets it (like Skool).</p>
<form method="post"><label>Subject <input name="subject" required></label>
<textarea name="body" placeholder="Your message..." required></textarea><button class="btn">Send broadcast</button></form>{% endblock %}""")

w("classroom.html", """{% extends "base.html" %}{% block title %}Classroom — {{ grp.name }}{% endblock %}
{% block content %}<h1>Classroom — {{ grp.name }}</h1>
{% if role in ('owner','admin') %}<form method="post" action="/g/{{ grp.slug }}/course/new" class="compose">
<input name="title" placeholder="New course title" required>
<input name="description" placeholder="Description">
<label>Drip (days after joining) <input name="drip_days" type="number" value="0"></label>
<label>Required level <input name="required_level" type="number" value="1" min="1" max="9"></label>
<label>Buy Now price (cents, 0 = free) <input name="price_cents" type="number" value="0"></label>
<button class="btn">Create course</button></form>{% endif %}
{% for c in courses %}<div class="card"><h2><a href="/g/{{ grp.slug }}/course/{{ c.course.id }}">{{ c.course.title }}</a></h2>
<p>{{ c.course.description }}</p>
{% if c.allowed %}<p class="meta">Progress: {{ c.done }}/{{ c.total }} lessons ({{ c.pct }}%)</p>
{% else %}<p class="meta">🔒 {{ c.reason }}</p>{% endif %}</div>{% else %}<p>No courses yet.</p>{% endfor %}
{% endblock %}""")

w("course.html", """{% extends "base.html" %}{% block title %}{{ course.title }}{% endblock %}
{% block content %}<h1>{{ course.title }}</h1><p>{{ course.description }}</p>
{% if not allowed %}<p class="flash">🔒 {{ reason }}</p>
{% if course.price_cents > 0 %}<form method="post" action="/g/{{ grp.slug }}/course/{{ course.id }}/buy"><button class="btn">Buy this course — ${{ '%.2f'|format(course.price_cents/100) }} (test mode)</button></form>{% endif %}
{% else %}
{% if role in ('owner','admin') %}<form method="post" action="/g/{{ grp.slug }}/settings/lesson" class="compose">
<h3>Add a lesson</h3><input type="hidden" name="course_id" value="{{ course.id }}">
<input name="title" placeholder="Lesson title" required>
<label>Kind <select name="kind"><option value="text">Text</option><option value="video">Video</option><option value="file">File / resource</option></select></label>
<textarea name="body" placeholder="Lesson text..."></textarea>
<input name="video_url" placeholder="Video URL (YouTube / Vimeo / Loom / Wistia / upload link)">
<input name="file_url" placeholder="File / resource URL">
<textarea name="transcript" placeholder="Transcript (makes the video searchable)"></textarea>
<textarea name="quiz_json" placeholder='Optional quiz JSON: [{"q":"...","options":["a","b"],"answer":0}]'></textarea>
<button class="btn">Add lesson</button></form>{% endif %}
{% for m in modules %}<h3>📁 {{ m.title }}</h3>{% endfor %}
<ul>{% for l in lessons %}<li>{% if l.id in done_ids %}✅{% else %}⬜{% endif %} <a href="/g/{{ grp.slug }}/lesson/{{ l.id }}">{{ l.title }}</a> ({{ l.kind }})</li>{% else %}<li>No lessons yet.</li>{% endfor %}</ul>
{% if pinned %}<h3>Pinned to this course</h3><ul>{% for p in pinned %}<li><a href="/g/{{ grp.slug }}/post/{{ p.id }}">{{ p.title }}</a></li>{% endfor %}</ul>{% endif %}
{% endif %}<p><a href="/g/{{ grp.slug }}/classroom">← Classroom</a></p>{% endblock %}""")

w("lesson.html", """{% extends "base.html" %}{% block title %}{{ lesson.title }}{% endblock %}
{% block content %}<h1>{{ lesson.title }}</h1><p class="meta">{{ course.title }} · {{ lesson.kind }}</p>
{% if lesson.video_url %}<p>🎬 Video: <a href="{{ lesson.video_url }}">{{ lesson.video_url }}</a></p>{% endif %}
{% if lesson.file_url %}<p>📎 Resource: <a href="{{ lesson.file_url }}">{{ lesson.file_url }}</a></p>{% endif %}
<div>{{ lesson.body }}</div>
{% if lesson.transcript %}<details><summary>Transcript</summary><p>{{ lesson.transcript }}</p></details>{% endif %}
{% if quiz %}<h3>Quiz: {{ quiz.title }}</h3>
<form method="post" action="/g/{{ grp.slug }}/lesson/{{ lesson.id }}/quiz">
{% set qs = quiz.questions | tojson | safe %}{% for q in quiz.questions|tojson|loads %}
<p><b>{{ loop.index }}. {{ q.q }}</b><br>
{% for opt in q.options %}<label><input type="radio" name="q{{ loop.index0 }}" value="{{ loop.index0 }}"> {{ opt }}</label><br>{% endfor %}</p>
{% endfor %}<button class="btn">Submit quiz</button></form>
{% for a in attempts %}<p>Attempt: {{ a.score_percent }}% — {% if a.passed %}passed{% else %}not passed{% endif %} ({{ a.created_at[:10] }})</p>{% endfor %}
{% endif %}
{% if completed %}<p>✅ Lesson complete.</p>{% else %}
<form method="post"><input type="hidden" name="action" value="complete"><button class="btn">Mark as complete</button></form>{% endif %}
<p><a href="/g/{{ grp.slug }}/course/{{ course.id }}">← {{ course.title }}</a></p>{% endblock %}""")

w("certificate.html", """{% extends "base.html" %}{% block title %}Certificate — {{ course.title }}{% endblock %}
{% block content %}<div class="cert"><h1>Certificate of Completion</h1>
<p>This certifies that</p><h2>{{ user.username }}</h2><p>completed</p><h2>{{ course.title }}</h2>
<p>in {{ grp.name }} · {{ cert.issued_at[:10] }}</p><p class="meta">Code: {{ cert.code }}</p></div>{% endblock %}""")

w("calendar.html", """{% extends "base.html" %}{% block title %}Calendar — {{ grp.name }}{% endblock %}
{% block content %}<h1>Calendar — {{ grp.name }}</h1>
<p class="meta">Times shown in your timezone: {{ tz }}</p>
{% if role in ('owner','admin','moderator') %}<form method="post" action="/g/{{ grp.slug }}/event/new" class="compose">
<input name="title" placeholder="Event title" required>
<input name="starts_at" type="datetime-local" required>
<input name="ends_at" type="datetime-local">
<label>Repeat <select name="recurrence"><option value="none">Does not repeat</option><option value="daily">Daily</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option><option value="yearly">Yearly</option></select></label>
<label>Location <select name="location_type"><option value="skool_call">LearnLoop Call (built-in)</option><option value="zoom">Zoom</option><option value="meet">Google Meet</option><option value="in_person">In person</option></select></label>
<input name="location_url" placeholder="Meeting link (Zoom / Meet / Jitsi URL)">
<label><input type="checkbox" name="is_webinar"> Webinar (one-to-many)</label>
<label><input type="checkbox" name="is_hangout"> Random Hangout (go live now)</label>
<button class="btn">Add event</button></form>{% endif %}
{% for e in events %}<div class="card"><h3>{{ e.title }}{% if e.is_webinar %} 🎥 Webinar{% endif %}{% if e.is_hangout %} 🔴 Live now{% endif %}</h3>
<p class="meta">{{ e.starts_at[:16] }} → {{ e.ends_at[:16] }} · repeats: {{ e.recurrence }} · {{ e.location_type }}</p>
<p>{{ e.description }}</p>
<p><a class="btn" href="/g/{{ grp.slug }}/call/{{ e.id }}">Join call</a></p>
<form method="post" action="/g/{{ grp.slug }}/event/{{ e.id }}/rsvp"><select name="status">
<option value="going" {% if my_rsvps.get(e.id)=='going' %}selected{% endif %}>Going</option>
<option value="maybe" {% if my_rsvps.get(e.id)=='maybe' %}selected{% endif %}>Maybe</option>
<option value="not_going" {% if my_rsvps.get(e.id)=='not_going' %}selected{% endif %}>Not going</option>
</select><button>RSVP</button></form></div>{% else %}<p>No events yet.</p>{% endfor %}
{% endblock %}""")

w("call.html", """{% extends "base.html" %}{% block title %}Live call — {{ event.title }}{% endblock %}
{% block content %}<h1>🔴 {{ event.title }}</h1>
<p class="meta">{{ event.starts_at[:16] }} · {{ going }} going · {{ event.location_type }}{% if event.is_webinar %} · Webinar (one-to-many){% endif %}</p>
{% if event.location_url %}<p><a class="btn" href="{{ event.location_url }}">Join the live call ↗</a></p>
<p>Calls run on your provider (Jitsi / Meet / Zoom) via the link above — LearnLoop schedules the call and tracks who joins; the video itself is hosted by your provider (bring-your-own link).</p>
{% else %}<p><b>No meeting link configured yet.</b> The group admin can add a Jitsi, Google Meet or Zoom link in the event. A free Jitsi room can be created at meet.jit.si — paste its link as the event's meeting link.</p>
<p>This is a real scheduled call slot, not a fake in-app video call: live video on a real network is a physical test (see README, "not yet tested").</p>{% endif %}
{% if event.recording_url %}<p>📼 Recording: <a href="{{ event.recording_url }}">{{ event.recording_url }}</a> (available until {{ event.recording_expires[:10] }})</p>{% endif %}
<p><a href="/g/{{ grp.slug }}/calendar">← Calendar</a></p>{% endblock %}""")

w("leaderboard.html", """{% extends "base.html" %}{% block title %}Leaderboard — {{ grp.name }}{% endblock %}
{% block content %}<h1>Leaderboard — {{ grp.name }}</h1>
<p>Points: 1 per like received on a post or comment. Levels 1–9 (Skool's ladder). Admins and owners don't appear, like on Skool.</p>
<p>Period: <a href="?period=all">All-time</a> · <a href="?period=weekly">Weekly</a> · <a href="?period=daily">Daily</a> (showing {{ period }})</p>
{% if my_level %}<p class="meta">You: Level {{ my_level.level }} ({{ my_level.level_name }}) · {{ my_level.points }} points</p>{% endif %}
<ol>{% for r in rows %}<li><b>{{ r.username }}</b> — Level {{ r.level }} ({{ r.level_name }}) · {{ r.points }} points</li>{% else %}<li>No ranked members yet.</li>{% endfor %}</ol>
{% endblock %}""")

w("members.html", """{% extends "base.html" %}{% block title %}Members — {{ grp.name }}{% endblock %}
{% block content %}<h1>Members — {{ grp.name }}</h1>
<form method="get"><input name="q" value="{{ search }}" placeholder="Search members..."><button>Search</button></form>
<ul>{% for m in members %}<li><a href="/u/{{ m.username }}">{{ m.username }}</a> · Level {{ m.level }} · {{ m.points }} pts · {{ m.role }} · {{ m.tier }}{% if m.location %} · 📍 {{ m.location }}{% endif %}
{% if role in ('owner','admin') %}<form method="post" action="/g/{{ grp.slug }}/members/{{ m.id }}/role" style="display:inline"><select name="role"><option value="member">member</option><option value="moderator">moderator</option><option value="admin">admin</option><option value="billing">billing</option></select><button>Set role</button></form>{% endif %}</li>
{% else %}<li>No members found.</li>{% endfor %}</ul>{% endblock %}""")

w("chat.html", """{% extends "base.html" %}{% block title %}Chat — {{ grp.name }}{% endblock %}
{% block content %}<h1>Chat — {{ grp.name }}</h1>
{% if other %}<h2>Conversation with {{ other.username }}</h2>
<div class="thread">{% for m in thread %}<p><b>{{ 'You' if m.sender_id == current_user.id else other.username }}</b> · {{ m.created_at[:16] }}<br>{{ m.body }}</p>{% else %}<p>No messages yet.</p>{% endfor %}</div>
<form method="post"><textarea name="body" placeholder="Write a message..." required></textarea><button class="btn">Send</button></form>
<p><a href="/g/{{ grp.slug }}/chat">← Inbox</a></p>
{% else %}<h2>Inbox</h2><ul>{% for p in partners %}<li><a href="/g/{{ grp.slug }}/chat/{{ p.id }}">{{ p.username }}</a></li>{% else %}<li>No conversations yet.</li>{% endfor %}</ul>
<h2>Start a chat</h2><ul>{% for m in members %}<li><a href="/g/{{ grp.slug }}/chat/{{ m.id }}">{{ m.username }}</a></li>{% endfor %}</ul>{% endif %}
{% endblock %}""")

w("search.html", """{% extends "base.html" %}{% block title %}Search — {{ grp.name }}{% endblock %}
{% block content %}<h1>Search {{ grp.name }}</h1>
<form method="get"><input name="q" value="{{ q }}" placeholder="Search posts, lessons, members..."><button>Search</button></form>
<h2>Posts</h2><ul>{% for p in results.posts %}<li><a href="/g/{{ grp.slug }}/post/{{ p.id }}">{{ p.title }}</a> — {{ p.author }}</li>{% else %}<li>—</li>{% endfor %}</ul>
<h2>Lessons</h2><ul>{% for l in results.lessons %}<li>{{ l.title }} ({{ l.course }})</li>{% else %}<li>—</li>{% endfor %}</ul>
<h2>Members</h2><ul>{% for m in results.members %}<li><a href="/u/{{ m.username }}">{{ m.username }}</a></li>{% else %}<li>—</li>{% endfor %}</ul>
{% endblock %}""")

w("notifications.html", """{% extends "base.html" %}{% block title %}Notifications{% endblock %}
{% block content %}<h1>Notifications</h1>
<ul>{% for n in notes %}<li>{{ n.created_at[:16] }} — {{ n.text }} {% if n.link %}<a href="{{ n.link }}">Open</a>{% endif %}</li>{% else %}<li>No notifications.</li>{% endfor %}</ul>{% endblock %}""")

w("metrics.html", """{% extends "base.html" %}{% block title %}Metrics — {{ grp.name }}{% endblock %}
{% block content %}<h1>Metrics — {{ grp.name }}</h1>
<ul><li>Members: {{ members }}</li><li>MRR (recorded, test mode): ${{ '%.2f'|format(mrr/100) }}</li>
<li>Posts: {{ posts }}</li><li>Lessons completed: {{ lessons_done }}</li>
<li>Reviews: {{ reviews }}{% if avg_rating %} · avg {{ '%.1f'|format(avg_rating) }}/5{% endif %}</li>
<li>Traffic sources — invites: {{ traffic.invites }} · affiliates: {{ traffic.affiliates }} · discovery: {{ traffic.discovery }}</li></ul>
{% endblock %}""")

w("settings.html", """{% extends "base.html" %}{% block title %}Settings — {{ grp.name }}{% endblock %}
{% block content %}<h1>Settings — {{ grp.name }}</h1>
<form method="post">
<h2>General</h2>
<label>Name <input name="name" value="{{ grp.name }}"></label>
<label>Description <textarea name="description">{{ grp.description }}</textarea></label>
<label>Custom URL (like Skool Pro) <input name="custom_url" value="{{ grp.custom_url }}" placeholder="my-group"></label>
<label>Custom domain (beyond Skool — your own domain) <input name="custom_domain" value="{{ grp.custom_domain }}" placeholder="community.example.com"></label>
<label><input type="checkbox" name="growth_boost" {% if grp.growth_boost %}checked{% endif %}> Growth Boost (30% commission only when LearnLoop brings a member)</label>
<label><input type="checkbox" name="map_enabled" {% if grp.map_enabled %}checked{% endif %}> Show member map tab</label>
<label><input type="checkbox" name="chat_enabled" {% if grp.chat_enabled %}checked{% endif %}> Chat enabled</label>
<label>Posting unlocks at level <input name="require_level_to_post" type="number" value="{{ grp.require_level_to_post }}" min="1" max="9"></label>
<label>Chat unlocks at level <input name="require_level_to_chat" type="number" value="{{ grp.require_level_to_chat }}" min="1" max="9"></label>
<h2>Level names</h2>
{% for i in range(1,10) %}<label>Level {{ i }} <input name="level_name_{{ i }}" value="{{ level_names.get(i|string, level_defaults[i]) }}"></label>{% endfor %}
<h2>Payments (BYOK Stripe — test mode by default, no real charges)</h2>
<label>Stripe publishable key <input name="stripe_publishable_key" value="{{ grp.stripe_publishable_key }}" placeholder="pk_test_..."></label>
<label>Mode <select name="stripe_mode"><option value="test" {% if grp.stripe_mode=='test' %}selected{% endif %}>test</option><option value="live" {% if grp.stripe_mode=='live' %}selected{% endif %}>live (your own keys)</option></select></label>
<h2>Plugins</h2>
<label><input type="checkbox" name="autodm" {% if settings.get('autodm') %}checked{% endif %}> AutoDM — welcome new members automatically</label>
<input name="autodm_text" value="{{ settings.get('autodm_text','') }}" placeholder="Welcome message">
<label>Zapier webhook URL <input name="zapier_webhook" value="{{ settings.get('zapier_webhook','') }}"></label>
<label>Generic webhook URL <input name="webhook_url" value="{{ settings.get('webhook_url','') }}"></label>
<label>Onboarding video URL <input name="onboarding_video" value="{{ settings.get('onboarding_video','') }}"></label>
<label>Cancellation video URL <input name="cancellation_video" value="{{ settings.get('cancellation_video','') }}"></label>
<label>Google Ads ID <input name="google_ads_id" value="{{ settings.get('google_ads_id','') }}"></label>
<label><input type="checkbox" name="instant_approval" {% if settings.get('instant_approval') %}checked{% endif %}> Instant approval of join requests</label>
<label>SMTP host (BYOK, for real email sending) <input name="smtp_host" value="{{ settings.get('smtp_host','') }}" placeholder="smtp.example.com"></label>
<h2>Membership questions (up to 3)</h2>
{% for i in range(1,4) %}<label>Question {{ i }} <input name="question_{{ i }}" value="{{ questions[i-1].question if questions|length >= i else '' }}"></label>{% endfor %}
<button class="btn">Save settings</button></form>
<h2>Categories (max {{ 10 }})</h2><ul>{% for c in categories %}<li>{{ c.name }}{% if c.admin_only %} (admins only){% endif %}</li>{% endfor %}</ul>
<form method="post" action="/g/{{ grp.slug }}/settings/category"><input name="name" placeholder="New category" required><label><input type="checkbox" name="admin_only"> Admins only</label><button>Add category</button></form>
<h2>AutoMod review queue</h2><ul>{% for item in queue %}<li>Post {{ item.post_id }} — {{ item.reason }}
<form method="post" action="/g/{{ grp.slug }}/settings/automod/{{ item.id }}"><button name="action" value="approve">Approve</button><button name="action" value="remove">Remove post</button></form></li>{% else %}<li>Queue empty.</li>{% endfor %}</ul>
<h2>Email log (broadcasts, digests, reminders)</h2><ul>{% for e in email_log %}<li>{{ e.created_at[:16] }} — {{ e.kind }}: {{ e.subject }} ({{ e.recipient_count }} recipients)</li>{% else %}<li>No emails logged yet.</li>{% endfor %}</ul>
<h2>Transfer ownership</h2>
<form method="post"><input type="hidden" name="action" value="transfer"><input name="new_owner" placeholder="New owner's username" required><button class="btn">Transfer group</button></form>
<p><a class="btn" href="/g/{{ grp.slug }}/broadcast">Send an email broadcast</a> · <a class="btn" href="/g/{{ grp.slug }}/invite">Invite link</a></p>
{% endblock %}""")

print("templates written:", len(os.listdir(T)))
