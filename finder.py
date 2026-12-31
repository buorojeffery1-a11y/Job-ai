"""Find new Freelancer.com projects, save them to Supabase, notify on Telegram.

Read-only on Freelancer: it never bids or logs in. Standard library only.
"""
import json
import os
import time
import urllib.parse
import urllib.request

API = "https://www.freelancer.com/api/projects/0.1/projects/active/"
SEARCHES = ["web scraping", "data entry"]  # edit: what your agent can do
# A job must mention at least one of these...
NEED = ["scrap", "data entry", "data extraction", "excel", "spreadsheet", "copy typ"]
# ...and none of these.
SKIP = ["phone call", "video call", "on-site", "onsite", "commission", "voice",
        "sales", "site verification"]
HOURS = 6  # keep the same as the schedule in the workflow


def get_json(url, data=None, headers=None):
    req = urllib.request.Request(
        url, data=data, headers={"User-Agent": "job-ai/0.1", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def find_jobs():
    cutoff = time.time() - HOURS * 3600
    jobs = {}
    for query in SEARCHES:
        params = urllib.parse.urlencode({"query": query, "limit": 50, "compact": "true"})
        for p in get_json(f"{API}?{params}")["result"]["projects"]:
            text = f"{p.get('title', '')} {p.get('preview_description', '')}".lower()
            if (p.get("time_submitted", 0) >= cutoff
                    and any(w in text for w in NEED)
                    and not any(w in text for w in SKIP)):
                jobs[p["id"]] = p
    return sorted(jobs.values(), key=lambda p: p["time_submitted"], reverse=True)


def row(p):
    budget = p.get("budget") or {}
    return {
        "id": p["id"],
        "title": p.get("title") or "Untitled",
        "budget_min": budget.get("minimum"),
        "budget_max": budget.get("maximum"),
        "currency": (p.get("currency") or {}).get("code"),
        "job_type": p.get("type"),
        "url": f"https://www.freelancer.com/projects/{p.get('seo_url')}",
    }


def save(rows):
    """Store rows and return only those not seen before."""
    base = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_KEY")
    if not (base and key and rows):
        return rows
    headers = {"apikey": key, "Content-Type": "application/json",
               "Prefer": "resolution=ignore-duplicates,return=representation"}
    if key.startswith("eyJ"):  # older JWT-style keys
        headers["Authorization"] = f"Bearer {key}"
    url = f"{base.rstrip('/')}/rest/v1/jobs?on_conflict=id"
    return get_json(url, data=json.dumps(rows).encode(), headers=headers)


def send(r):
    text = (f"{r['title']}\n{r['budget_min']}-{r['budget_max']} "
            f"{r['currency']} ({r['job_type']})\n{r['url']}")
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not (token and chat):
        print(text + "\n")
        return
    body = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
    get_json(f"https://api.telegram.org/bot{token}/sendMessage", data=body)
    time.sleep(1)


if __name__ == "__main__":
    new = save([row(p) for p in find_jobs()])
    print(f"{len(new)} new matching jobs")
    for job in new[:15]:
        send(job)
