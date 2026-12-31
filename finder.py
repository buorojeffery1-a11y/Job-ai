"""Find new Freelancer.com projects, rank them, draft a bid, save and notify.

Read-only on Freelancer: it never bids or logs in. Standard library only.
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request

API = "https://www.freelancer.com/api/projects/0.1/projects/active/"
SEARCHES = ["web scraping", "data entry"]  # edit: what your agent can do
# Words that show a job fits, with points for ranking
NEED = {"scrap": 3, "data extraction": 3, "data entry": 2, "excel": 2,
        "spreadsheet": 2, "copy typ": 1}
SKIP = ["phone call", "video call", "on-site", "onsite", "commission", "voice",
        "sales", "site verification"]
RESTRICTED = re.compile(
    r"\b(malaysians|indians|pakistanis|bangladeshis|filipinos|americans|"
    r"residents|locals|citizens)\s+only\b")
HOURS = 24  # wider than the schedule; the database ignores repeats


def get_json(url, data=None, headers=None):
    req = urllib.request.Request(
        url, data=data, headers={"User-Agent": "job-ai/0.1", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def score(text):
    """0 means skip; higher means a better fit."""
    if any(w in text for w in SKIP) or RESTRICTED.search(text):
        return 0
    return sum(points for word, points in NEED.items() if word in text)


def draft(text):
    """A starting bid to edit. It claims no experience you have not shown."""
    if "scrap" in text or "data extraction" in text:
        task, ask = "collect the data", "the source websites and the fields you need"
    else:
        task, ask = "enter and organise the data", "a sample file and the format you want"
    return (f"Hello, I can help {task} for this project. Could you share {ask}? "
            "I can do a small sample first so you can check the quality.")


def find_jobs():
    cutoff = time.time() - HOURS * 3600
    jobs = {}
    seen_total = 0
    for query in SEARCHES:
        params = urllib.parse.urlencode({"query": query, "limit": 50, "compact": "true"})
        projects = get_json(f"{API}?{params}")["result"]["projects"]
        seen_total += len(projects)
        for p in projects:
            text = f"{p.get('title', '')} {p.get('preview_description', '')}".lower()
            points = score(text)
            if p.get("time_submitted", 0) >= cutoff and points:
                budget = p.get("budget") or {}
                jobs[p["id"]] = {
                    "id": p["id"],
                    "title": p.get("title") or "Untitled",
                    "budget_min": budget.get("minimum"),
                    "budget_max": budget.get("maximum"),
                    "currency": (p.get("currency") or {}).get("code"),
                    "job_type": p.get("type"),
                    "url": f"https://www.freelancer.com/projects/{p.get('seo_url')}",
                    "score": points,
                    "draft": draft(text),
                }
    print(f"Checked {seen_total} listings, {len(jobs)} fit")
    return sorted(jobs.values(), key=lambda j: j["score"], reverse=True)


def save(rows):
    """Store rows and return only those not seen before."""
    base = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_KEY")
    if not (base and key and rows):
        print("Not saving: no key or no rows")
        return rows
    headers = {"apikey": key, "Content-Type": "application/json",
               "Prefer": "resolution=ignore-duplicates,return=representation"}
    if key.startswith("eyJ"):  # older JWT-style keys
        headers["Authorization"] = f"Bearer {key}"
    url = f"{base.rstrip('/')}/rest/v1/jobs?on_conflict=id"
    return get_json(url, data=json.dumps(rows).encode(), headers=headers)


def send(j):
    text = (f"{j['title']}\n{j['budget_min']}-{j['budget_max']} "
            f"{j['currency']} ({j['job_type']})\n{j['url']}\n\nDraft:\n{j['draft']}")
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not (token and chat):
        print(text + "\n")
        return
    body = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
    get_json(f"https://api.telegram.org/bot{token}/sendMessage", data=body)
    time.sleep(1)


if __name__ == "__main__":
    new = save(find_jobs())
    print(f"{len(new)} new matching jobs")
    for job in sorted(new, key=lambda j: j["score"], reverse=True)[:15]:
        send(job)
