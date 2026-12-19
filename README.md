# LearnLoop

**LearnLoop is a free, open-source community + classroom platform** — a
clean-room clone of Skool (skool.com), built to match the original's level
first, then go further. One place for a discussion feed, courses, a calendar
with live calls, points and levels, and paid memberships. No monthly fee,
no cut of your sales.

Not affiliated with, endorsed by, or sponsored by Skool. "Skool" is a
trademark of its owner; LearnLoop is an independent project that is
compatible with the same idea: community + classroom + calendar + payments.

## What it does (72 Skool features, 62 done, 10 as labelled BYOK slots)

- **Community** — groups, discussion feed, threaded comments, likes,
  categories (max 10), pinned posts (max 3), sorting (Default / New / Top
  week / Top month), polls, photos/videos/GIFs, embeds, mentions, follows,
  member profiles with a 30-day activity chart.
- **Classroom** — unlimited courses, modules, up to 200 lessons per course,
  video/text/file lessons, transcripts (searchable), progress tracking,
  drip unlock, level unlock, Buy Now one-time course sales.
- **Calendar & live calls** — events (30 min–24 h, daily/weekly/monthly/yearly
  repeats), RSVP, Random Hangouts, webinars, and a call room that joins your
  Jitsi / Google Meet / Zoom link.
- **Gamification** — 1 point per like received, Skool's exact level ladder
  (L1 0, L2 5, L3 20, L4 65, L5 155, L6 515, L7 2015, L8 8015, L9 33015),
  custom level names, daily/weekly/all-time leaderboards.
- **Memberships & payments** — free, subscription (monthly/yearly + trial),
  freemium, tiers, one-time; member affiliates + 40% auto-affiliate;
  Growth Boost; reviews; roles (owner/billing/admin/moderator); AutoMod;
  membership questions; invite links; map tab; plugins (AutoDM, Zapier,
  webhooks, onboarding/cancellation video, Google Ads).
- **Plus, beyond Skool** — quizzes on lessons with certificates, scheduled
  posts, a public API (`/api/v1/`), a custom-domain slot, and every
  Pro-gated Skool feature free.
- **Discovery, search, metrics** — public group directory, one-box search
  across posts/lessons/members, and a metrics dashboard (members, MRR,
  About conversion, retention, traffic sources).

Self-score vs the original: **9/10** — see COMPARISON.md.

## Run it (one command)

```bash
pip install -r requirements.txt
python seed.py     # demo data: group "The Maker Loop", a course, posts, events
python app.py      # http://127.0.0.1:5000
```

Demo logins: `owner@demo.local / demo1234` (group owner) and
`member@demo.local / demo1234`. No build step, no Node, no Docker, no paid
keys. Python 3.11/3.12, Flask + SQLite only.

## Tests

```bash
python -m pytest tests/ -q   # 42 tests, all passing (offline)
```

## Bring-your-own-key slots (free by default, never faked)

- **Payments:** Settings → Payments takes your own Stripe keys. Default mode
  is `test`: purchases are recorded, no real charge is ever made.
- **Live calls:** add a Jitsi / Meet / Zoom link to an event. LearnLoop
  schedules the call and tracks RSVPs; the video itself is hosted by your
  provider.
- **Email:** broadcasts, digests and event reminders are generated and kept
  in Settings → Email log. Add your own SMTP host in Settings to actually
  send them.
- **Video hosting:** lesson videos are links/embeds (YouTube, Vimeo, Loom,
  Wistia) or a file URL. There is no hosted transcoding pipeline in this
  offline build.

## Not yet tested — you can test it yourself

- Live video calls on a real network/hardware (Jitsi/Meet/Zoom link joining,
  screen share, recording download).
- Live Stripe payments with real keys (only test-mode purchases were run).
- Real email delivery via your own SMTP host (only the email log was verified).
- Native mobile app: there is none — the web app is responsive and works on
  phones, but no iOS/Android build exists yet.
- Per-member timezone display beyond UTC (stored as UTC, shown with a UTC label).

## Files

- `app.py` — the whole app (Flask + SQLite)
- `seed.py` — demo data
- `templates/`, `static/style.css` — pages and styling (no CDN, works offline)
- `tests/` — pytest suite
- `RESEARCH_ORIGINAL.md` — the original's exact feature list with sources
- `BLUEPRINT.md` — architecture and module map
- `COMPARISON.md` — feature-by-feature comparison and self-score

## Licence

MIT — see LICENSE.
