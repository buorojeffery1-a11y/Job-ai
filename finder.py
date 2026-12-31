"""Find new Freelancer.com projects and send matches to Telegram.

Read-only: it never bids or logs in. Uses only the Python standard library.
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


def get_json(url, data=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": "job-ai/0.1"})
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


def describe(p):
    budget = p.get("budget") or {}
    code = (p.get("currency") or {}).get("code", "")
    return (f"{p.get('title')}\n"
            f"{budget.get('minimum')}-{budget.get('maximum')} {code} ({p.get('type')})\n"
            f"https://www.freelancer.com/projects/{p.get('seo_url')}")


def send(text):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not (token and chat):
        print(text + "\n")
        return
    body = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
    get_json(f"https://api.telegram.org/bot{token}/sendMessage", data=body)
    time.sleep(1)


if __name__ == "__main__":
    found = find_jobs()
    print(f"{len(found)} new matching jobs")
    for job in found[:15]:
        send(describe(job))
