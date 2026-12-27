# Govt IT Job Tracker (free, runs on its own)

Checks **Alljobs by Teletalk** every night at 9:30 PM (Dhaka time), finds IT government posts at **grade 13 or higher** (grades 9–13, plus higher posts like Programmer), and:

- updates a **dashboard** (free GitHub Pages site) with deadline, grade and a one-tap **Apply** button
- sends a **phone push** (free ntfy app) and an **email** (your Gmail) when a new post appears, and again when a deadline is 3 days and 1 day away
- keeps an **application kit** in the dashboard: your standard details, each with a Copy button, so you fill the Teletalk forms quickly
- includes a free public **Photo & Signature Maker** (`docs/photo.html`): anyone can make a 300×300 photo (under 100 KB) and a 300×80 signature (under 60 KB), or a custom size. It runs entirely in the visitor's browser — no photo is ever uploaded. Share `https://srs014.github.io/govt-job-tracker/photo.html` with anyone.

Cost: **৳0**. No Claude subscription, no server. You only pay each job's official application fee through Teletalk.

---

## One-time setup (about 15 minutes)

### 1. Create the repository
1. Sign in to GitHub → **New repository** → name it `govt-job-tracker` → **Public** → Create.
2. Click **uploading an existing file** and drag in everything from this folder (keep the folders: `.github`, `docs`, `scraper`). Commit.
   - The `.github` folder is hidden on some computers. If it doesn't upload, create the file manually: **Add file → Create new file**, name it `.github/workflows/check-jobs.yml` and paste the contents.

### 2. Turn on the dashboard
**Settings → Pages →** Source: *Deploy from a branch* → Branch: `main`, folder: `/docs` → Save.
Your dashboard: `https://srs014.github.io/govt-job-tracker/` (add it to your phone's home screen).

Then **Settings → Secrets and variables → Actions → Variables tab → New variable**: `DASHBOARD_URL` = that link (so alerts open the dashboard).

### 3. Phone push (free)
1. Install the **ntfy** app (Play Store / App Store).
2. Tap **+**, subscribe to a hard-to-guess topic name, e.g. `sohan-govtjobs-7x29k` (anyone who knows the name can read it, so make it unique).
3. In GitHub: **Settings → Secrets and variables → Actions → Secrets → New secret**: `NTFY_TOPIC` = that topic name.

### 4. Email (free)
1. In your Google account: turn on **2-Step Verification**, then search **App passwords** → create one named "job tracker" → copy the 16-letter password.
2. Add three GitHub secrets:
   - `GMAIL_USER` = your Gmail address
   - `GMAIL_APP_PASSWORD` = the 16-letter app password
   - `EMAIL_TO` = where to send alerts (can be the same Gmail)

### 5. First run
**Actions** tab → enable workflows if asked → **Check govt IT jobs → Run workflow**. In ~2 minutes the dashboard updates. After that it runs every night by itself.

---

## Daily use
1. Push or email arrives → tap it → dashboard opens.
2. Tap **Circular** to check eligibility, **Apply** to open the Teletalk form.
3. Fill the form using **My application kit** (Copy buttons), upload photo + signature, submit.
4. Pay the fee by Teletalk SMS (the form shows the exact SMS format).
5. Tap **Mark applied** — it moves to the *Applied* tab. Download your admit card later from the same Teletalk link.

## Change what it looks for
Edit `scraper/config.json` on GitHub (pencil icon):
- `search_keywords` — words searched on Teletalk
- `it_title_pattern` — which post titles count as IT
- `max_grade` — 13 means grade 13 or better
- `grade_rules` — typical grade per post name. Grades are a guide only; always confirm in the circular. Posts with no rule show "Grade: check circular".

## Good to know
- If Teletalk changes its website layout, the check may find 0 jobs. The dashboard's "Last checked" line shows the count; if it stays at 0 for several days, the page parsing in `scraper/scrape.py` needs updating.
- GitHub may pause scheduled runs if the repository has no activity for 60 days. The nightly job-list update counts as activity, so it keeps itself alive; if it ever pauses, press **Run workflow** once.
- Captcha, photo upload and fee payment stay manual — Teletalk requires you to do those yourself.
- Your kit details are stored only in your phone/computer's browser, never on GitHub.
