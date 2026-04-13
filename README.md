# Job Search Automation

Semi-automated job search pipeline for DevOps / Platform / Cloud / SRE roles.

Runs every morning, searches 4 job boards, scores each job with Claude AI, **detects the role archetype** (SRE, Platform, Cloud Engineer, etc.), adapts your resume and generates a proof-point cover letter — then sends a Telegram digest with everything ready. **You apply manually** using the prepared files.

---

## What It Does

1. **Searches** LinkedIn, Indeed, We Work Remotely, and Dice for remote US jobs posted in the last 3 days
2. **Filters** blacklisted companies and clearance/citizenship-required jobs before any AI calls
3. **Scores** each job 0-100 with Claude AI (Haiku model — fast and cheap) — skips anything below your threshold (default 70)
4. **Detects the archetype** — identifies the role type (Platform Engineer, SRE, Cloud Engineer, DevOps, Infrastructure, Automation) to frame the resume differently per role
5. **Adapts** your resume summary and bullets using the archetype framing (no fabrication — only expands on skills you listed)
6. **Generates** a PDF resume + PDF cover letter per job, with proof point mapping (JD requirement → specific CV bullet)
7. **Uploads** files to Google Drive automatically
8. **Syncs** all jobs to a Google Sheets spreadsheet (Applications + Settings + Blacklist tabs)
9. **Sends a Telegram digest** at end of run: job title, company, job URL, Drive links
10. **Deduplicates** — never prepares the same job or company twice

You get a Telegram message every morning listing what's ready to apply to with direct links.

---

## Requirements

- **Python 3.10+** (3.12 recommended)
- **Anthropic API key** — [console.anthropic.com](https://console.anthropic.com)
- Works on **Mac** (visible browser) and **Ubuntu server** (headless)

---

## Setup (one-time, ~20 minutes)

### Step 0 — Set up a Hetzner VPS (server only)

If you're running this on a server, Hetzner Cloud is a good choice. The script runs fine on their smallest instance.

1. Go to [console.hetzner.cloud](https://console.hetzner.cloud) → **New Project**
2. Click **Add Server**:
   - **Location**: choose any (e.g. Ashburn, US)
   - **Image**: Ubuntu 24.04
   - **Type**: Shared vCPU → **CX22** (2 vCPU, 4 GB RAM) — minimum recommended
   - **SSH keys**: add your public key (`~/.ssh/id_rsa.pub`) so you can log in without a password
   - **Name**: give it a name (e.g. `job-search`)
3. Click **Create & Buy** (~€4/month)
4. Wait ~30 seconds → copy the server's **IP address**
5. Connect via SSH:
   ```bash
   ssh root@<your-server-ip>
   ```
6. Update the system:
   ```bash
   apt update && apt upgrade -y
   ```

Your server is ready. Continue with Step 1 below.

---

### Step 1 — Clone and install

**On Ubuntu server — install system dependencies first:**
```bash
sudo apt update && sudo apt install -y python3 python3-venv python3-pip python3.12-venv
```

> If `python3.12-venv` fails (older Ubuntu), try `python3-venv` instead.

**Then on any OS:**
```bash
git clone https://github.com/yourusername/job-search-automation.git
cd job-search-automation
bash setup.sh
```

Creates a virtual environment, installs dependencies, downloads Chromium.

---

### Step 2 — Add your API key

```bash
cp .env.example .env
nano .env   # or: open .env (Mac)
```

Required:
```
ANTHROPIC_API_KEY=sk-ant-your-key-here
```

---

### Step 3 — Fill in your resume

```bash
nano resume/base_resume.json
```

Edit with your real name, contact info, skills, experience, education, certifications.

> `resume/base_resume.json` is listed in `.gitignore` — it will never be committed to git. It stays local to your machine/server only.

---

### Step 4 — Log in to LinkedIn and Indeed (saves cookies)

> **This step requires a Mac or desktop with a display.** The browser must be visible for Google login. You cannot run `--login` on a headless server.

```bash
source .venv/bin/activate
python main.py --login
```

A browser window opens. Click **Sign in with Google**, log in, press ENTER.
Cookies are saved to `cookies/`. You only need to do this once (LinkedIn ~1 year, Indeed ~30 days).

**If running on a server:** run `--login` on your Mac first, then copy cookies:
```bash
scp cookies/linkedin.json cookies/indeed.json user@yourserver:/path/to/app/cookies/
```

---

### Step 5 — Set up Google Drive and Sheets (optional but recommended)

#### 5a — Create a Google Cloud project

1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Click the project selector at the top → **New Project**
3. Give it a name (e.g. `Job Search Bot`) → **Create**
4. Make sure the new project is selected in the top bar

#### 5b — Configure the OAuth consent screen

> This step is required before you can create credentials. Google shows this screen to users when they authorize your app.

1. In the left menu: **APIs & Services → OAuth consent screen**
2. Choose **External** → **Create**
3. Fill in the required fields:
   - **App name**: `Job Search Bot` (or anything)
   - **User support email**: your Gmail address
   - **Developer contact information**: your Gmail address
4. Click **Save and Continue** (skip Scopes — click Save and Continue again)
5. On the **Test users** screen: click **+ Add Users** → add your Gmail address → **Save and Continue**
6. Click **Back to Dashboard**

> You do not need to publish the app. Keep it in **Testing** mode — it works fine for personal use.

#### 5c — Enable the APIs

1. **APIs & Services → Library**
2. Search **Google Drive API** → Enable
3. Search **Google Sheets API** → Enable

#### 5d — Create OAuth credentials

1. **APIs & Services → Credentials → Create Credentials → OAuth 2.0 Client IDs**
2. Application type: **Desktop app**
3. Name: anything (e.g. `Job Search Client`)
4. Click **Create** → **Download JSON**
5. Save the downloaded file as:
   ```
   credentials/google_credentials.json
   ```

#### 5e — Enable in `.env`

```
GOOGLE_DRIVE_ENABLED=true
GOOGLE_SHEETS_ENABLED=true
```

#### 5f — Authorize (one-time, interactive)

```bash
source .venv/bin/activate
python auth_google_drive.py   # → browser opens → sign in → saves credentials/token.json
python main.py --dry-run      # → browser opens → sign in → saves credentials/sheets_token.json
```

> The script uses **two separate OAuth tokens**: `credentials/token.json` (Drive) and `credentials/sheets_token.json` (Sheets). Both must be authorized before running unattended.

> **Existing spreadsheet:** If you already have a "Job Applications" sheet, paste its ID (from the URL) into `credentials/sheets_id.txt` to prevent the script from creating a new one:
> ```bash
> echo "your-sheet-id-here" > credentials/sheets_id.txt
> ```

---

### Step 6 — Enable headless mode (server only)

On a server there is no display, so the browser must run headlessly:
```bash
echo '{"browser": {"headless": true}}' > user_config.json
```

Or set `headless = TRUE` in the **Settings tab** of your Google Sheet.

> Note: Google Sheets settings override `user_config.json`. If your sheet has `headless = FALSE`, the server run will fail.

---

### Step 7 — Test it

```bash
source .venv/bin/activate
python main.py --dry-run
```

Finds 1 job, scores it, detects the archetype, adapts your resume, generates a PDF resume + PDF cover letter.
No DB write, no Drive upload. Check `output/` to see the generated files.

---

### Step 8 — Set up Telegram bot (recommended)

**2-minute setup:**
1. Telegram → search **@BotFather** → `/newbot` → follow prompts → copy the **token**
2. Send any message to your new bot
3. Open in browser: `https://api.telegram.org/bot<TOKEN>/getUpdates` → find `"chat":{"id": <NUMBER>}`
4. Add to `.env`:
   ```
   TELEGRAM_BOT_TOKEN=123456:ABCdef...
   TELEGRAM_CHAT_ID=123456789
   SCHEDULER_SERVICE_NAME=jobsearch-scheduler   # name of your systemd service (see Step 9)
   ```

---

### Step 9 — Run as systemd services (server only)

Two services are needed: one for the scheduler (daily runs) and one for the Telegram bot.

Replace `/path/to/app` and `youruser` with your actual values (e.g. `/root/job-search-automation` and `root`).

**Scheduler service:**
```bash
sudo nano /etc/systemd/system/jobsearch-scheduler.service
```
```ini
[Unit]
Description=Job Search Automation Scheduler
After=network.target

[Service]
Type=simple
User=youruser
WorkingDirectory=/path/to/app
ExecStart=/path/to/app/.venv/bin/python scheduler.py
Restart=on-failure
RestartSec=60

[Install]
WantedBy=multi-user.target
```

**Telegram bot service:**
```bash
sudo nano /etc/systemd/system/jobsearch-bot.service
```
```ini
[Unit]
Description=Job Search Telegram Bot
After=network.target

[Service]
Type=simple
User=youruser
WorkingDirectory=/path/to/app
ExecStart=/path/to/app/.venv/bin/python telegram_bot.py
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**Enable and start both:**
```bash
sudo systemctl daemon-reload
sudo systemctl enable jobsearch-scheduler jobsearch-bot
sudo systemctl start  jobsearch-scheduler jobsearch-bot
sudo systemctl status jobsearch-scheduler jobsearch-bot

# View logs
journalctl -u jobsearch-scheduler -f
journalctl -u jobsearch-bot -f
```

---

## Daily Usage

```bash
# Full prepare run (default) — find, score, generate, notify
python main.py

# Limit to one platform
python main.py --linkedin
python main.py --indeed

# Just score — no file generation
python main.py --search-only

# Test dry run — 1 job, generates files, no DB/Drive (use before enabling service)
python main.py --dry-run

# Show stats
python main.py --stats

# Generate and open HTML report
python main.py --report

# Push company blacklist from config.py → Google Sheets (overwrites Blacklist tab)
python main.py --sync-blacklist

# Add any missing setting rows to Google Sheets Settings tab (preserves existing values)
python main.py --sync-settings
```

---

## Telegram Bot Commands

| Command | What it does |
|---------|-------------|
| `/run` | Start a full job search now |
| `/stop` | Stop the current run (works whether started by you or the scheduler) |
| `/scheduler stop` | Disable the daily auto-run (won't run tomorrow) |
| `/scheduler start` | Re-enable the daily auto-run |
| `/status` | Is the scheduler and job search running? |
| `/applied DraftKings` | Mark a job as applied → updates DB + Google Sheets (status + applied date) |
| `/stats` | Application statistics |
| `/test` | Dry run — 1 job, generates files, no DB write |
| `/helpjob` | Full command list |

> After you send `/scheduler stop`, the daily run is disabled until you send `/scheduler start`. You can still trigger a run manually with `/run` at any time.

> The `/applied` command is important — it enables email response matching for that job, and updates Google Sheets with the date you applied.

---

## Google Sheets Control Panel

When `GOOGLE_SHEETS_ENABLED=true`, the script creates a **"Job Applications"** spreadsheet with three tabs:

| Tab | Purpose |
|-----|---------|
| **Applications** | All jobs: title, company, score, status, found date, Drive links |
| **Settings** | All config — edit values in the sheet, script reads them before each run |
| **Blacklist** | Company blacklist — add/remove entries |

**Settings tab — editable keys:**

| Key | Default | Description |
|-----|---------|-------------|
| `min_relevance_score` | 70 | Jobs below this score are skipped |
| `posted_within_days` | 3 | Look back N days when searching |
| `digest_lookback_days` | 7 | Days of prepared jobs shown in morning digest |
| `run_at` | 08:00 | Daily run time (HH:MM 24h, local timezone) |
| `job_titles` | DevOps Engineer, ... | Comma-separated titles to search |
| `linkedin_enabled` | TRUE | Enable/disable each platform |
| `linkedin_max_jobs` | 30 | Max jobs to scrape per run |
| *(same for indeed, dice, weworkremotely)* | | |
| `headless` | FALSE | **Must be TRUE on servers** |
| `skip_days` | Sunday, Monday | Days to skip running — comma-separated day names |
| `job_title_blacklist` | clearance, principal, staff engineer, director, ... | Comma-separated — skip job if title contains any of these |
| `job_description_blacklist` | security clearance, us citizen only, ... | Comma-separated phrases — skip job if description contains any |

Config priority (highest → lowest): **Google Sheets → user_config.json → config.py defaults**

---

## How AI Works

### Scoring (Claude Haiku — cheap and fast)
Every scraped job is scored 0-100. Jobs below your threshold (default 70) are skipped. Haiku is used here because scoring is a simple yes/no task — no need for the expensive Opus model.

### Archetype Detection + Resume Adaptation (Claude Sonnet)
Before adapting the resume, Claude identifies the **role archetype**:
- **Platform Engineer** — developer productivity, internal tooling, Kubernetes as a platform, self-service CI/CD
- **SRE** — uptime SLOs, incident response, MTTR reduction, on-call, reliability metrics
- **Cloud Engineer** — cloud architecture, migrations, cost optimization, multi-cloud
- **DevOps Engineer** — CI/CD pipelines, deployment automation, release velocity, toil reduction
- **Infrastructure Engineer** — core systems, networking, capacity planning, servers at scale
- **Automation Engineer** — scripting, workflow automation, eliminating repetitive work

The archetype changes how the same experience is framed on the resume. Example — "Set up Prometheus monitoring":
- For **SRE** → *"Built alerting that reduced incident detection time from 15 min to 2 min"*
- For **Platform** → *"Deployed shared observability stack adopted by all engineering teams"*
- For **Cloud** → *"Implemented cloud-native monitoring across AWS and Azure environments"*

The AI expands on skills you listed but **never invents** new ones.

Banned words in all output: *leveraged, spearheaded, orchestrated, synergies, cutting-edge, innovative, passionate, driven, robust, seamlessly*. Em-dashes (—) are stripped from all generated text.

### Cover Letter — Proof Point Mapping
Paragraph 2 of every cover letter directly maps JD requirements to your experience:

> *"You need someone who manages Kubernetes at scale — in my current role I manage clusters across 3 environments with 200+ pods, handling upgrades, resource limits, and RBAC policies."*

Claude identifies 2 key requirements from the job description and finds the matching bullet from your resume for each. The result is specific and evidence-based, not generic.

---

## Job Title Blacklist

Jobs are automatically skipped (before any AI calls) if the title contains:

| Category | Blacklisted terms |
|----------|-------------------|
| Security clearance | clearance, cleared, secret, top secret, ts/sci, polygraph |
| Too senior | principal, staff engineer, staff SRE, staff devops, staff platform, staff infrastructure, director, VP, head of, engineering manager |

**To edit:** update the `job_title_blacklist` row in the **Settings tab** of Google Sheets — changes take effect on the next run. Or edit `JOB_TITLE_BLACKLIST` in `config.py` (requires `--sync-settings` to push to Sheets).

Description-level filtering also skips any job that mentions security clearance requirements or US citizenship requirements in the body text.

---

## Company Blacklist

Blacklisted companies are skipped before any AI calls (no API cost).

| Group | Includes |
|-------|---------|
| iManage | iManage, RAVN, Closing Folders, Interwoven |
| Everbridge | Everbridge, xMatters, NC4, Techwan, Anvil International, Connexient, SnapComms |
| Relativity | Relativity, kCura, Relativity ODA, Relativity Trace |
| Sears | Sears, Sears Holdings, Sears Roebuck, Kmart |
| Kohl's | Kohl's, Kohls |

**To add more:** edit the **Blacklist tab** in Google Sheets directly — it's the authoritative source.
To push `config.py` changes to Sheets: `python main.py --sync-blacklist`

---

## Running Multiple Independent Instances

Two people on the same server, each with their own resume, credentials, and Telegram bot:

```bash
git clone https://github.com/yourusername/job-search-automation.git ~/job-search-alice
git clone https://github.com/yourusername/job-search-automation.git ~/job-search-bob

cd ~/job-search-alice && bash setup.sh
cd ~/job-search-bob   && bash setup.sh
```

Each instance has completely separate:
- `.env` — different API keys, Telegram bots, Drive folders
- `resume/base_resume.json` — different person's resume (gitignored, stays local)
- `cookies/` — different LinkedIn/Indeed sessions
- `credentials/` — different Google OAuth tokens
- `jobs.db` — separate job history

**Dashboard ports** — set different ports in each `.env`:
```
# alice/.env
DASHBOARD_PORT=5050
SCHEDULER_SERVICE_NAME=jobsearch-alice-scheduler

# bob/.env
DASHBOARD_PORT=5051
SCHEDULER_SERVICE_NAME=jobsearch-bob-scheduler
```

**Systemd services** — one pair per instance:
```bash
# Create jobsearch-alice-scheduler.service and jobsearch-alice-bot.service
# with WorkingDirectory pointing to ~/job-search-alice
# (same format as Step 9 above)
sudo systemctl enable jobsearch-alice-scheduler jobsearch-alice-bot
sudo systemctl start  jobsearch-alice-scheduler jobsearch-alice-bot
```

**Stagger run times** — both instances use Playwright (~400 MB RAM each), so don't run them at the same time. Set different `run_at` in each instance's Google Sheets Settings tab.

**Updating code** — both instances use the same `main` branch. To update:
```bash
cd ~/job-search-alice && git pull
cd ~/job-search-bob   && git pull
# restart services
sudo systemctl restart jobsearch-alice-scheduler jobsearch-alice-bot
sudo systemctl restart jobsearch-bob-scheduler   jobsearch-bob-bot
```

---

## Dashboard (local Settings UI)

Alternative to Google Sheets — local web UI:

```bash
source .venv/bin/activate
python dashboard.py          # http://localhost:5050
```

Set `DASHBOARD_PORT=5050` in `.env` to make the port persistent.

| Tab | What you can do |
|-----|----------------|
| **Applications** | Live table from the database |
| **Settings** | Edit all config + blacklist — click Save |

---

## Email Response Checking

Checks your inbox after every run. Uses Claude to classify replies and updates Google Sheets.

| Response type | What happens |
|--------------|-------------|
| Interview invite / follow-up / positive | Telegram alert + Google Sheets updated |
| Rejection | Google Sheets updated, no Telegram |
| Auto-reply / unrelated | Ignored |

> Requires job status = `applied` in the database. Set it by sending `/applied CompanyName` to your Telegram bot after you submit an application.

### Yahoo Mail
```
EMAIL_CHECK_ENABLED=true
EMAIL_ADDRESS=you@yahoo.com
EMAIL_APP_PASSWORD=xxxx-xxxx-xxxx-xxxx
# IMAP host/port default to Yahoo — can omit
```
Yahoo Mail → Settings → Security → Generate app password → choose "Other app"

### Gmail
```
EMAIL_CHECK_ENABLED=true
EMAIL_ADDRESS=you@gmail.com
EMAIL_APP_PASSWORD=xxxx-xxxx-xxxx-xxxx
EMAIL_IMAP_HOST=imap.gmail.com
EMAIL_IMAP_PORT=993
```
Google Account → Security → 2-Step Verification → App Passwords → generate one

> Gmail also requires IMAP enabled: Gmail Settings → See all settings → Forwarding and POP/IMAP → Enable IMAP

### Outlook / Hotmail
```
EMAIL_CHECK_ENABLED=true
EMAIL_ADDRESS=you@outlook.com
EMAIL_APP_PASSWORD=your-password
EMAIL_IMAP_HOST=outlook.office365.com
EMAIL_IMAP_PORT=993
```

---

## File Structure

```
job-search-automation/
├── main.py                    # Entry point — all run modes
├── config.py                  # Defaults + COMPANY_BLACKLIST + JOB_TITLE_BLACKLIST
├── user_config.json           # Your overrides (written by dashboard) — not in git
├── dashboard.py               # Local web UI: Applications + Settings
├── database.py                # SQLite job tracking
├── reporter.py                # HTML report generator
├── scheduler.py               # Daily auto-run with missed-run detection
├── telegram_bot.py            # Telegram bot: /run /stop /scheduler /applied /stats
├── telegram_notifier.py       # Telegram outgoing notifications
├── google_drive.py            # Google Drive uploader
├── google_sheets.py           # Google Sheets tracker + config reader
├── pdf_generator.py           # Resume + cover letter → PDF via Playwright
├── email_checker.py           # Check inbox for job responses
├── auth_google_drive.py       # One-time Google Drive authorization
│
├── ai/
│   ├── job_matcher.py         # Score jobs 0-100 (Claude Haiku)
│   ├── resume_adapter.py      # Archetype detection + resume adaptation (Claude Opus)
│   └── cover_letter.py        # Proof point cover letter generation (Claude Opus)
│
├── scrapers/
│   ├── base_scraper.py        # Playwright base: human delays, cookies
│   ├── linkedin.py            # LinkedIn search
│   ├── indeed.py              # Indeed search
│   ├── weworkremotely.py      # We Work Remotely
│   └── dice.py                # Dice.com
│
├── resume/
│   ├── base_resume.json       # Your resume data — edit this (gitignored)
│   ├── template.html          # Resume PDF template (Jinja2)
│   └── cover_letter_template.html  # Cover letter PDF template
│
├── credentials/               # OAuth tokens — not committed to git
├── cookies/                   # Browser sessions — not committed to git
├── output/                    # Generated PDFs and cover letters
├── reports/                   # HTML reports
├── logs/                      # Run logs
├── jobs.db                    # SQLite database
│
├── .env                       # Your secrets — not committed to git
├── .env.example               # Template
├── requirements.txt
├── setup.sh
└── README.md
```

---

## Troubleshooting

**`setup.sh` fails: `ensurepip is not available`**
→ `sudo apt install python3.12-venv` then re-run `bash setup.sh`

**`ANTHROPIC_API_KEY not set`**
→ Open `.env` and add your key from [console.anthropic.com](https://console.anthropic.com)

**Server: `Looks like you launched a headed browser without having a XServer`**
→ Headless mode is not enabled:
```bash
echo '{"browser": {"headless": true}}' > user_config.json
```
Or set `headless = TRUE` in your Google Sheet's Settings tab. Note: Google Sheets overrides `user_config.json`, so check the sheet if the problem persists.

**Script creates a new Google Sheet instead of using your existing one**
→ Save the existing sheet ID to `credentials/sheets_id.txt`:
```bash
echo "your-sheet-id-here" > credentials/sheets_id.txt
```
Get the ID from the URL: `docs.google.com/spreadsheets/d/<ID>/edit`

**Google Drive: `EOF when reading a line` / authorization loop**
→ Run `python auth_google_drive.py` interactively (not in background) to complete OAuth

**OAuth consent screen: "Access blocked — app has not completed verification"**
→ You need to add yourself as a test user. Go to Google Cloud Console → APIs & Services → OAuth consent screen → Test users → Add your Gmail. The app does not need to be published for personal use.

**🔐 LinkedIn/Indeed session expired (Telegram notification)**
→ `python main.py --login` on your Mac (needs a display), then copy cookies to server:
```bash
scp cookies/linkedin.json cookies/indeed.json user@server:/path/to/app/cookies/
```

**PDF not generated**
→ `source .venv/bin/activate && playwright install chromium`

**On server: Playwright deps missing**
→ `sudo .venv/bin/playwright install-deps chromium`

**Google Drive / Sheets: `credentials/google_credentials.json not found`**
→ Download OAuth 2.0 Desktop JSON from Google Cloud Console and save to that path

**Telegram: no messages received**
→ Send at least one message to your bot first; check token and chat ID in `.env`

**`/scheduler stop` or `/scheduler start` not working**
→ Check `SCHEDULER_SERVICE_NAME` in `.env` — it must match the exact systemd service name (e.g. `jobsearch-scheduler`). Verify with `systemctl status <name>`.

**All jobs skipped**
→ Lower `min_relevance_score` in Google Sheets Settings tab or `user_config.json` (default: 70)

**Dashboard won't open**
→ `source .venv/bin/activate && python dashboard.py`; check `DASHBOARD_PORT` in `.env`

**Two instances conflict**
→ Set different `DASHBOARD_PORT` and `SCHEDULER_SERVICE_NAME` in each instance's `.env`; stagger `run_at` times

---

## Security

- `.env` — in `.gitignore`, never committed
- `credentials/` — OAuth tokens, in `.gitignore`
- `cookies/` — browser sessions, in `.gitignore`
- `resume/base_resume.json` — personal resume data, in `.gitignore`
- `user_config.json` — personal settings, in `.gitignore`
- No passwords stored — only session cookies and OAuth tokens

---

## Uninstall — Remove Everything from the Server

```bash
# 1. Stop and disable services (adjust names to match yours)
sudo systemctl stop jobsearch-scheduler jobsearch-bot
sudo systemctl disable jobsearch-scheduler jobsearch-bot
sudo rm /etc/systemd/system/jobsearch-scheduler.service
sudo rm /etc/systemd/system/jobsearch-bot.service
sudo systemctl daemon-reload

# 2. Delete the application directory
rm -rf /path/to/app

# 3. Remove Playwright browser cache (~300 MB)
rm -rf ~/.cache/ms-playwright

# 4. Remove Python package cache (optional)
rm -rf ~/.cache/pip
```

> If you authorized Google Drive/Sheets, revoke access at:
> **myaccount.google.com → Security → Third-party apps with account access**
> Find your GCP project name and click "Remove access".
