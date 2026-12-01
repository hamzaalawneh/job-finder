"""Fetch jobs, keep matching Riyadh jobs, and build the web page (site/index.html)."""
import json
import re
from datetime import date, datetime

from fetchers import fetch_company
from seen import load_seen, save_seen
from webpage import build_page, write_site


def _has_word(text, words):
    """True if any word/phrase appears in text as a whole word (so 'ui' won't match 'build')."""
    return any(re.search(rf"\b{re.escape(w)}\b", text) for w in words)


def matches(job, config):
    title = job["title"].lower()
    location = job["location"].lower()
    if not any(w in location for w in config["location_contains"]):
        return False
    if _has_word(title, config["title_exclude"]):
        return False
    return _has_word(title, config["title_include"])


def main():
    with open("companies.json") as f:
        companies = json.load(f)
    with open("config.json") as f:
        config = json.load(f)
    seen = load_seen()  # {job id: date first seen}
    today = date.today()

    jobs_now = []
    statuses = []
    for company in companies:
        try:
            jobs = fetch_company(company)
        except Exception as e:  # one broken company must not stop the rest
            statuses.append(f"{company['name']}: FAILED ({e})")
            continue
        kept = [j for j in jobs if matches(j, config)]
        statuses.append(f"{company['name']}: {len(jobs)} jobs, {len(kept)} match")
        jobs_now.extend(kept)

    for j in jobs_now:
        seen.setdefault(j["id"], today.isoformat())
    first_seen = {j["id"]: date.fromisoformat(seen[j["id"]]) for j in jobs_now}

    updated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    page = build_page(jobs_now, first_seen, statuses, today, updated_at)
    path = write_site(page)
    save_seen(seen)
    print(f"Wrote {path} with {len(jobs_now)} job(s).")
    for s in statuses:
        print(" ", s)


if __name__ == "__main__":
    main()
