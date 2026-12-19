# LearnLoop — Blueprint

Free clean-room clone of Skool (see RESEARCH_ORIGINAL.md, 72 features).
MIT licence, own code, no Skool branding. Name: **LearnLoop**.

## Stack

- Python 3.11/3.12, Flask 3 + SQLite (stdlib `sqlite3`), Jinja2 templates,
  no other runtime dependency. `pip install -r requirements.txt` then
  `python app.py`. One command, no build step, no Node, no Docker needed.
- `app.py` — all routes + helpers (single-file app on purpose: easy to audit).
- `learnloop.db` — SQLite file created on first run (or `seed.py` for demo).
- `seed.py` — seeds one demo group ("The Maker Loop") with a course,
  posts, members, events, so the app is demonstrable offline.
- `templates/` — Jinja2 pages sharing `base.html`; `static/style.css` —
  one small stylesheet, no CDN, works fully offline.
- `tests/test_learnloop.py` — pytest, Flask test client, no network.

## Module map (original feature -> build module)

| Original area | LearnLoop module (in app.py) | Notes |
|---|---|---|
| Groups, About, Discovery | `groups` table, `/`, `/g/<slug>/about`, `/create-group`, `/discover` | public listing, eligibility fields (description, cover) |
| Feed: posts/comments/likes | `posts`, `comments`, `likes` tables; `/g/<slug>/` feed, post detail | threaded comments, like toggles |
| Categories | `categories` table, max 10, admin-only flag | feed filter + sort (New/Top week/Top month) |
| Pins | `posts.pinned`, max 3 feed pins, 12 per course page | admin pin/unpin |
| Media in posts | `posts.media_type/url`, poll JSON | photo/video/GIF/poll, embeds (YouTube/Vimeo/Loom links) |
| Mentions, follow | `@username` parsed to profile links; `follows` table | |
| Profiles | `/u/<username>`, bio, activity chart data, stats | per-group level shown |
| Chat/DMs | `messages` table; `/g/<slug>/chat` inbox + thread | per-group on/off setting |
| Notifications | `notifications` table; bell dropdown, per-group prefs | in-app; email = logged broadcast outbox (no SMTP needed) |
| Digests & reminders | `email_log` table; digest builder + 24h event reminders | generated, viewable in Settings > Email log |
| Email broadcasts | `/g/<slug>/broadcast` — one click, writes to `email_log` | no lists/tags, like the original |
| Search | `/g/<slug>/search` — posts, comments, lessons, members | single box |
| Classroom | `courses`, `modules`, `lessons` tables | 200-page cap enforced |
| Video lessons | `lessons.video_url` (upload path or YouTube/Vimeo/Loom/Wistia embed) + transcript field | captions note in UI |
| Progress | `lesson_progress` table; per-member % per course | |
| Drip / level unlock / Buy Now | `courses.drip_days`, `courses.required_level`, `courses.price_cents` + `purchases` | access check on every lesson view |
| Calendar | `events` table; recurrence daily/weekly/monthly/yearly; 30 min–24 h | timezone-aware display (member tz setting) |
| RSVP | `rsvps` table | Going/Maybe/Not going |
| Live calls | `/g/<slug>/call/<event_id>` — scheduled-call room: Jitsi/Meet/Zoom link slot + in-app room page, screen-share note, record flag, 14-day recording expiry | BYOK: no fake "working" call — room joins the configured provider link; if none configured, shows setup instructions |
| Random Hangout | instant event creation (`is_hangout`) | |
| Webinars | `events.is_webinar`, one-to-many mode | Pro-equivalent flag in settings (free here) |
| Gamification | `points` derived from likes; `LEVELS` ladder exactly Skool's (0/5/20/65/155/515/2015/8015/33015); custom level names in settings | per-group points |
| Leaderboard | daily/weekly/all-time views | admins hidden, like Skool |
| Memberships | `memberships` table: free / subscription monthly-yearly (+7d trial) / freemium / tiers / one-time | BYOK Stripe slot in settings (keys never stored in repo; test-mode flag only) |
| Affiliates | `affiliates` table; 40% auto-affiliate record; member referral links | recorded, payouts are BYOK |
| Growth Boost | `groups.growth_boost` toggle; 30% commission note | |
| Metrics | `/g/<slug>/metrics` — members, MRR, About conversion, retention, traffic sources | computed from local tables |
| Reviews | `reviews` table; prompt after 30 days for paying members; shown on About | |
| Roles | `memberships.role`: owner / billing / admin / moderator / member | enforced by decorators |
| AutoMod | `automod` flag; simple risk heuristics (links, caps, repeat posts) queue to admin review | |
| Map | `groups.map_enabled`; `users.location` shown on Members map list | |
| Plugins | settings toggles: membership questions (up to 3), AutoDM welcome, Zapier webhook URL, onboarding video, cancellation video, Google Ads ID, Links, instant approval | all free in LearnLoop (Pro-gated in Skool) |
| Ownership transfer | settings action, owner-only | |
| Invites | `/g/<slug>/invite` — invite link + code, join via code | |
| i18n | `users.language` (11 languages listed in settings; UI strings in English + language picker stored per user) | full translation is a BYOK/community slot; picker + stored preference implemented |
| Mobile app | responsive CSS (mobile-first layout) | native app is physical-only: cannot be built/tested offline here |

## Beyond the original (match-first, then better — Denny's rule)

- **Quizzes** on lessons (`quizzes` table) + **certificates** (`certificates`
  table, printable page) — Skool has neither.
- **Scheduled posts** (`posts.scheduled_at`, published by sweep on request)
  — Skool has none.
- **Public API** (`/api/v1/groups`, `/api/v1/groups/<slug>/posts`,
  `/api/v1/groups/<slug>/courses`) — Skool has no public API docs.
- **Custom domain slot** in group settings (stored, shown on About).
- All Pro-gated Skool features (custom URL, affiliates, webinars, plugins,
  ownership transfer) are free in LearnLoop.

## Data model (SQLite)

users, groups, memberships, categories, posts, comments, likes, courses,
modules, lessons, lesson_progress, quizzes, quiz_attempts, certificates,
events, rsvps, messages, notifications, follows, reviews, purchases,
affiliates, email_log, invites, settings (per-group JSON).

## BYOK slots (never paid, never faked as working)

- Stripe keys (settings > Payments): test-mode only, checkout records a
  `purchases` row in "test" mode; live charge needs the owner's own keys.
- Live calls: Jitsi/Meet/Zoom link per event; room page embeds nothing and
  fakes nothing — it links out and records attendance.
- AI features: none in v1; transcript/caption generation is a documented slot.
- Email sending: no SMTP configured; broadcasts/digests/reminders are
  generated into `email_log` and viewable — real sending needs the owner's
  SMTP keys (BYOK).

## Testing

pytest suite covers: auth, group CRUD, feed CRUD + likes + pins + categories,
comments, classroom + drip/level/buy-now gating, progress, quizzes +
certificates, calendar + RSVP + recurrence, leaderboard math + exact level
ladder, memberships + purchases (test mode), chat, search, notifications,
broadcasts, metrics, roles enforcement, API, scheduled posts. Demo run:
`python seed.py && python app.py`, curl key pages, verify 200s.
