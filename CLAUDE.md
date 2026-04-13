# Job Search Automation — Claude Context

This file helps Claude understand the project instantly in a new session.

## What This Project Does

Semi-automated job search pipeline for a DevOps engineer:
1. Scrapes LinkedIn, Indeed, We Work Remotely, Dice for remote US jobs (last 3 days)
2. Filters blacklisted companies before scoring (no API calls wasted)
3. Scores each job 0-100 using Claude (`claude-opus-4-6` with adaptive thinking)
4. Adapts the resume to match each job description (no fabrication — only expands on skills listed)
5. Generates a PDF resume + cover letter per job
6. Uploads files to Google Drive
7. Syncs to Google Sheets (Applications + Settings + Blacklist tabs)
8. Sends a Telegram morning digest with all prepared jobs + Drive links
9. **No auto-apply** — user applies manually using the generated files

## Key Files

| File | Purpose |
|------|---------|
| `main.py` | Entry point. Modes: prepare (default), dry_run, search_only |
| `config.py` | All config + `COMPANY_BLACKLIST` + `is_blacklisted()` + user_config.json merging |
| `user_config.json` | User overrides written by dashboard — not in git |
| `dashboard.py` | Local HTTP server (port from `DASHBOARD_PORT` env var, default 5050) |
| `database.py` | SQLite via `Database` class. `Job` dataclass is the central data object |
| `reporter.py` | HTML report generator — 2 tabs: Applications and Settings snapshot |
| `ai/job_matcher.py` | Scores jobs 0-100 with Claude |
| `ai/resume_adapter.py` | Rewrites summary/bullets to match job. Uses archetype detection |
| `ai/cover_letter.py` | Streams cover letter generation with strict language rules |
| `pdf_generator.py` | Renders `resume/template.html` (Jinja2) → Playwright PDF |
| `scrapers/base_scraper.py` | Playwright base: human delays, cookie persistence, anti-bot evasion |
| `scrapers/linkedin.py` | LinkedIn search (no apply) |
| `scrapers/indeed.py` | Indeed search (no apply) |
| `scrapers/weworkremotely.py` | We Work Remotely (no login required) |
| `scrapers/dice.py` | Dice.com scraper (no apply) |
| `google_sheets.py` | Syncs jobs to Google Sheets; reads Settings + Blacklist tabs at startup |
| `email_checker.py` | Checks inbox for job response emails |
| `scheduler.py` | Runs `main.py --prepare` daily via `schedule` library |
| `google_drive.py` | Uploads PDFs, cover letters, reports to Google Drive |
| `telegram_notifier.py` | Sends Telegram messages — morning digest, login alerts, errors |
| `resume/base_resume.json` | Your resume data — fill in your own info (gitignored, never committed) |
| `resume/template.html` | Jinja2 HTML template → PDF |

## Candidate Profile

Fill in `resume/base_resume.json` with your own data. The file is gitignored and never committed.

Expected fields: name, title, email, phone, location, linkedin, github, summary, skills (categorized), experience, education, certifications.

**Language style**: Simple, clear English. No buzzwords. Use "built", "set up", "managed", "deployed", not "leveraged", "spearheaded", "orchestrated"

## Company Blacklist

Defined in `config.py` as `COMPANY_BLACKLIST: dict[str, list[str]]`.
The `is_blacklisted(company)` function returns `(bool, group_name)`.
Checked at the very start of `process_job()` — before any AI calls.

**Authoritative source: Google Sheets Blacklist tab** (script reads from Sheets at startup; config.py is the fallback default).
To push config.py changes to Sheets: `python main.py --sync-blacklist`

Current blacklisted groups: (empty by default — configure via Google Sheets Blacklist tab or config.py)

## User Config Override System

- `config.py` defines defaults in `SEARCH_CONFIG`, `PLATFORMS`, `SCHEDULER_CONFIG`, `BROWSER_CONFIG`
- At the bottom of `config.py`, `_load_user_config()` reads `user_config.json` and merges overrides
- `dashboard.py` writes `user_config.json` when the user clicks Save
- Config priority (highest → lowest): Google Sheets Settings tab → user_config.json → config.py defaults

## AI Usage (all in `ai/`)

- **job_matcher.py**: Uses `claude-haiku-4-5` (fast, cheap). Returns `(score: float, reason: str)`.
- **resume_adapter.py**: Uses `claude-sonnet-4-6`. Detects role archetype first, then adapts summary and skills. Returns `(resume_dict, archetype_str)`. NEVER invents new jobs, companies, or certs.
- **cover_letter.py**: Uses `claude-sonnet-4-6`. Streams text. 3 paragraphs, ~250 words. Proof point mapping in paragraph 2. Banned word list enforced in prompt.

## Run Modes

| Mode | Flag | Description |
|------|------|-------------|
| `prepare` | (none) or `--prepare` | Default: find → score → adapt → PDF → Drive → Sheets → Telegram digest |
| `dry_run` | `--dry-run` | 1 job, generate files, no DB write, no Drive upload |
| `search_only` | `--search-only` | Score all jobs, no file generation |

Platform filter flags: `--linkedin`, `--indeed`, `--dice`, `--weworkremotely`

## Timezone

All timestamps use the configured timezone via `config.now()` (returns `datetime.now(TIMEZONE)`).
- `TIMEZONE` env var controls it (default: `America/Chicago`)
- `schedule` library runs on system UTC clock — `scheduler.py` converts local time to UTC via `_to_utc_time()`
- Never call `datetime.now()` directly — always use `from config import now` then `now()`

## Browser Automation

- Playwright (async), `headless=False` by default on Mac, `headless=True` required on servers
- Login: Google OAuth only — browser opens, user clicks "Sign in with Google", cookies saved to `cookies/`
- Anti-bot: custom user-agent, `--disable-blink-features=AutomationControlled`, human delays
- Cookie persistence: per-platform JSON files in `cookies/`
- **Session expiry**: when cookies expire, Telegram notification is sent with instructions to refresh

## Data Flow

```
search_jobs() → blacklist_check() → score_job() → adapt_resume()
             → generate_cover_letter() → generate_pdf()
             → upload to Drive → save_drive_links() → update Sheets
             → mark_prepared() → [end of run] → notify_daily_digest()
```

## Database (database.py)

Job statuses: `found` | `skipped` | `prepared` | `applied` (manual) | `rejected` | `error`

Key methods:
- `save_job(job)` — insert or update
- `update_status(job, status, **kwargs)` — update status + optional fields
- `save_drive_links(job, resume_link, cl_link)` — store Drive URLs in SQLite
- `get_prepared_jobs(days)` — return prepared jobs from last N days (for digest)
- `is_seen(platform, job_id)` — dedup check
- `company_applied(company)` — skip if already applied to this company

## Google Sheets Columns (Applications tab)

A=Job Title, B=Company, C=Platform, D=Score, E=Status, F=Applied Date,
G=Resume Link, H=Cover Letter Link, I=Email Response, J=Job URL,
K=Last Updated, L=Found At, M=_key (hidden)

## Dashboard (dashboard.py)

- Port: `DASHBOARD_PORT` env var (default 5050) — change per instance for multi-instance setups
- `GET /` → dashboard HTML with live SQLite data
- `GET /api/config` → returns `user_config.json`
- `POST /api/config` → saves to `user_config.json`

## Running

```bash
source .venv/bin/activate
python main.py --dry-run          # Safe test: 1 job, generate files, no DB write
python main.py                    # Full prepare run (default)
python main.py --linkedin         # Prepare, LinkedIn only
python main.py --search-only      # Score only, no files
python main.py --stats            # Print stats table
python main.py --report           # Generate + open HTML report
python main.py --login            # Log in to LinkedIn/Indeed, save cookies
python main.py --sync-blacklist   # Push config.py COMPANY_BLACKLIST → Google Sheets
python main.py --sync-settings    # Add missing settings rows to Google Sheets (preserves existing values)
python dashboard.py               # Open local web dashboard
python scheduler.py               # Daily auto-run at 08:00 (prepare mode)
python scheduler.py --now         # Run immediately, then schedule daily
python scheduler.py --startup     # Boot mode: detect missed run
```

## Multi-Instance Setup

Each instance lives in its own directory with its own `.env`, `cookies/`, `credentials/`,
`jobs.db`, and `user_config.json`. Set different `DASHBOARD_PORT` in each `.env` and
stagger `run_at` times by 30+ minutes.

## Telegram Bot Commands (telegram_bot.py)

Run alongside scheduler as `jobsearch-bot` systemd service.

| Command | Handler | Description |
|---------|---------|-------------|
| `/applied CompanyName` | `handle_applied()` | Marks job applied in DB + syncs Status/Applied Date to Sheets |
| `/run` | `handle_run()` | Starts `main.py` (prepare mode); sends done notification via thread |
| `/test` | `handle_test()` | Starts `main.py --dry-run` |
| `/stop` | `handle_stop()` | Terminates running process (bot-started or scheduler-started) |
| `/scheduler stop\|start` | `handle_scheduler()` | Stops/starts the systemd scheduler service |
| `/stats` | `handle_stats()` | DB stats summary |
| `/status` | `handle_status()` | Shows if main.py and scheduler are running |
| `/reset` | `handle_reset()` | Clears Applications tab in Sheets + resets jobs.db (with confirmation) |

## Services (systemd)

Two services run on the server:
- `jobsearch-scheduler` — runs `scheduler.py` (daily run at configured time)
- `jobsearch-bot` — runs `telegram_bot.py` (polling loop for commands)

## Credentials Files

| File | Purpose |
|------|---------|
| `credentials/google_credentials.json` | OAuth 2.0 client secret from Google Cloud |
| `credentials/token.json` | Drive OAuth token (generated by `auth_google_drive.py`) |
| `credentials/sheets_token.json` | Sheets OAuth token (generated on first run) |
| `credentials/sheets_id.txt` | Spreadsheet ID — set manually to use existing sheet |
| `credentials/ats_passwords.json` | ATS login credentials (if used) |

## Email Checker

Env vars: `EMAIL_CHECK_ENABLED`, `EMAIL_ADDRESS`, `EMAIL_APP_PASSWORD`, `EMAIL_IMAP_HOST` (default: `imap.mail.yahoo.com`), `EMAIL_IMAP_PORT` (default: `993`).
Only matches emails from companies where DB status = `applied`. Set via `/applied` bot command.

## Common Issues

- **`ANTHROPIC_API_KEY` not set**: Add to `.env`
- **Headless error on server**: Set `{"browser": {"headless": true}}` in `user_config.json`
- **Wrong sheet loaded**: Put correct sheet ID in `credentials/sheets_id.txt`
- **Session expired (Telegram message)**: `python main.py --login` on Mac, copy cookies to server
- **Google Drive auth**: Run `python auth_google_drive.py` interactively once
- **PDF broken**: `source .venv/bin/activate && playwright install chromium`
- **Dashboard won't start**: `source .venv/bin/activate && python dashboard.py`
- **Port conflict**: Set `DASHBOARD_PORT=5051` in `.env`
- **Scheduler wrong time**: Reads `run_at` from Google Sheets at startup; uses `_to_utc_time()` to convert local→UTC
- **`now` not defined in Sheets**: `google_sheets.py` imports `now` from `config` at module level (fixed)

## What NOT to Change Without Asking

- Resume data in `base_resume.json` — personal data, treat as authoritative
- Language rules in `cover_letter.py` — simple English, no buzzwords
- `COMPANY_BLACKLIST` entries — edit only when user requests exclusions
