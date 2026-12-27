"""Daily check of Alljobs by Teletalk for IT government jobs (grade 13 and above).

Writes docs/jobs.json for the dashboard and sends alerts for new posts and
close deadlines. Runs free on GitHub Actions. All settings live in config.json;
alert channels come from GitHub secrets (all optional).
"""
import asyncio
import json
import os
import re
import smtplib
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from pathlib import Path

from playwright.async_api import async_playwright

BASE = "https://alljobs.teletalk.com.bd"
ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "scraper" / "config.json").read_text(encoding="utf-8"))
DATA_FILE = ROOT / "docs" / "jobs.json"
DHAKA = timezone(timedelta(hours=6))

CARD_JS = """
() => [...document.querySelectorAll('a[href*="jobId="]')]
  .filter(a => a.textContent.trim() === 'Details')
  .map(a => {
    let card = a;
    for (let i = 0; i < 8 && card && !card.innerText.includes('Apply:'); i++) card = card.parentElement;
    if (!card) return null;
    const text = card.innerText;
    const h6 = [...card.querySelectorAll('h6')].map(x => x.innerText.trim());
    const apply = [...card.querySelectorAll('a')].find(x => x.innerText.trim().startsWith('http'));
    const left = text.match(/(\\d+)\\s+days?\\s+left/i);
    return {
      id: (text.match(/GJOB\\d+/) || [null])[0],
      title: (card.querySelector('h3') || {}).innerText?.trim(),
      org: h6[0] || '',
      apply: apply ? apply.href : null,
      details: a.href,
      daysLeft: left ? Number(left[1]) : null,
    };
  })
  .filter(Boolean)
"""
NEXT_PAGE = "ul.pagination li.next a"
MAX_PAGES = 15


def grade_for(title: str):
    t = title.lower()
    for pattern, grade in CONFIG["grade_rules"]:
        if pattern in t:
            return grade
    return None


def wanted(job) -> bool:
    if not job.get("id") or not job.get("title"):
        return False
    if not re.search(CONFIG["it_title_pattern"], job["title"], re.I):
        return False
    g = grade_for(job["title"])
    if g is None:
        return CONFIG["include_unknown_grade"]
    return g <= CONFIG["max_grade"]  # lower number = higher grade


async def scrape():
    found = {}
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        for kw in CONFIG["search_keywords"]:
            url = f"{BASE}/jobs?keyword={urllib.parse.quote(kw)}&orgid=1"
            await page.goto(url, wait_until="networkidle", timeout=60000)
            await page.wait_for_timeout(2500)
            # Results come 20 to a page; the pager is buttons (no URL), so click "next".
            for page_no in range(1, MAX_PAGES + 1):
                cards = await page.evaluate(CARD_JS)
                for job in cards:
                    if wanted(job):
                        found[job["id"]] = job
                nxt = page.locator(NEXT_PAGE)
                if not cards or await nxt.count() == 0 or await nxt.first.get_attribute("aria-disabled") == "true":
                    break
                first = cards[0]["id"]
                await nxt.first.click()
                for _ in range(60):  # wait up to 15 s for the next page's cards
                    await page.wait_for_timeout(250)
                    now = await page.evaluate(CARD_JS)
                    if now and now[0]["id"] != first:
                        break
                else:
                    print(f"'{kw}': page {page_no + 1} did not load, stopping here")
                    break
            print(f"'{kw}': read {page_no} page(s), {len(found)} matching so far")
        for job in found.values():
            job["grade"] = grade_for(job["title"])
            job["deadline"] = None
            try:
                await page.goto(job["details"], wait_until="networkidle", timeout=60000)
                await page.wait_for_selector("text=Application End Date", timeout=15000)
                body = await page.inner_text("body")
                m = re.search(r"Application End Date\s*\n?\s*(\d{4}-\d{2}-\d{2}\s+\d{1,2}:\d{2}\s*[AP]M)", body)
                if m:
                    job["deadline"] = m.group(1)
            except Exception as exc:  # keep the job even if details fail
                print(f"details failed for {job['id']}: {exc}")
        await browser.close()
    return list(found.values())


def notify_push(title, message, click=None):
    topic = os.getenv("NTFY_TOPIC")
    if not topic:
        return
    headers = {"Title": title.encode("utf-8"), "Tags": "briefcase"}
    if click:
        headers["Click"] = click
    req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=message.encode("utf-8"), headers=headers)
    urllib.request.urlopen(req, timeout=20)


def notify_email(subject, body):
    user, pwd = os.getenv("GMAIL_USER"), os.getenv("GMAIL_APP_PASSWORD")
    to = os.getenv("EMAIL_TO") or user
    if not (user and pwd):
        return
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(user, pwd)
        s.send_message(msg)


def line(job):
    grade = f"Grade {job['grade']}" if job.get("grade") else "Grade: check circular"
    return f"• {job['title']} — {job['org']} | {grade} | Deadline {job.get('deadline') or '?'}\n  Apply: {job.get('apply')}"


def main():
    old = {}
    if DATA_FILE.exists():
        old = {j["id"]: j for j in json.loads(DATA_FILE.read_text(encoding="utf-8")).get("jobs", [])}

    today = datetime.now(DHAKA).strftime("%Y-%m-%d")
    jobs = asyncio.run(scrape())
    for job in jobs:
        job["firstSeen"] = old.get(job["id"], {}).get("firstSeen", today)

    new = [j for j in jobs if j["id"] not in old]
    closing = [j for j in jobs if j["id"] in old and j.get("daysLeft") in (1, 3)]

    DATA_FILE.parent.mkdir(exist_ok=True)
    DATA_FILE.write_text(json.dumps({"updated": datetime.now(DHAKA).isoformat(timespec="minutes"),
                                     "jobs": sorted(jobs, key=lambda j: j.get("daysLeft") or 999)},
                                    ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(jobs)} matching jobs, {len(new)} new, {len(closing)} closing soon")

    dashboard = os.getenv("DASHBOARD_URL")
    if new:
        body = "\n".join(line(j) for j in new)
        notify_push(f"{len(new)} new govt IT job(s)", "\n".join(f"{j['title']} — {j['org']}" for j in new),
                    click=dashboard or new[0].get("apply"))
        notify_email(f"[Govt IT Jobs] {len(new)} new post(s)", body + (f"\n\nDashboard: {dashboard}" if dashboard else ""))
    if closing:
        body = "\n".join(line(j) for j in closing)
        notify_push("Deadline soon", "\n".join(f"{j['title']} — {j['daysLeft']} day(s) left" for j in closing),
                    click=dashboard)
        notify_email("[Govt IT Jobs] Deadline reminder", body)


if __name__ == "__main__":
    main()
