"""Fetch jobs, keep matching Riyadh jobs, and build the web page (site/index.html).

Also reports whether the job list changed since the last published page, so the
workflow can skip publishing when nothing is new.
"""
import hashlib
import json
import os
import re
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from fetchers import fetch_company
from seen import load_seen, save_seen
from webpage import build_page, write_site

JORDAN = ZoneInfo("Asia/Amman")
STATE_FILE = "state.json"


def _has_word(text, words):
    """True if any word/phrase appears in text as a whole word (so 'ui' won't match 'build')."""
    return any(re.search(rf"\b{re.escape(w)}\b", text) for w in words)


def section_for(job, config):
    """Return the name of the section (e.g. "Saudi Arabia") a job belongs to, or None."""
    title = job["title"].lower()
    location = job["location"].lower()
    if _has_word(title, config["title_exclude"]):
        return None
    if not _has_word(title, config["title_include"]):
        return None
    for section in config["sections"]:
        if _has_word(location, section["location_contains"]):
            return section["name"]
    return None


def load_state(path=STATE_FILE):
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def set_output(name, value):
    """Tell the GitHub workflow a result (no-op when running on your own computer)."""
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a") as f:
            f.write(f"{name}={value}\n")


def main():
    with open("companies.json") as f:
        companies = json.load(f)
    with open("config.json") as f:
        config = json.load(f)
    seen = load_seen()  # {job id: date first seen}
    now = datetime.now(JORDAN)
    today = now.date()

    jobs_now = []
    statuses = []
    failed = 0
    for company in companies:
        try:
            jobs = fetch_company(company)
        except Exception as e:  # one broken company must not stop the rest
            statuses.append(f"{company['name']}: FAILED ({e})")
            failed += 1
            continue
        kept = []
        for j in jobs:
            name = section_for(j, config)
            if name:
                j["section"] = name
                kept.append(j)
        statuses.append(f"{company['name']}: {len(jobs)} jobs, {len(kept)} match")
        jobs_now.extend(kept)

    for s in statuses:
        print(" ", s)
    if failed == len(companies):
        # Don't wipe the published page because of a network problem.
        print("Every company failed; keeping the old page.", file=sys.stderr)
        set_output("changed", "false")
        sys.exit(1)

    for j in jobs_now:
        seen.setdefault(j["id"], today.isoformat())
    save_seen(seen)
    first_seen = {j["id"]: datetime.fromisoformat(seen[j["id"]]).date() for j in jobs_now}
    sections = [
        (s["name"], [j for j in jobs_now if j["section"] == s["name"]])
        for s in config["sections"]
    ]

    def render(changed_at):
        return build_page(
            sections,
            first_seen,
            statuses,
            today,
            f"{changed_at} Jordan time",
            config.get("manual_links", []),
        )

    # The page is rebuilt with the last "changed" time. If it differs from the
    # page published last time (new job, new design, ...), stamp it with now.
    state = load_state()
    page = render(state.get("changed_at") or now.strftime("%Y-%m-%d %H:%M"))
    digest = hashlib.sha256(page.encode()).hexdigest()
    changed = digest != state.get("hash")
    if changed:
        changed_at = now.strftime("%Y-%m-%d %H:%M")
        page = render(changed_at)
        with open(STATE_FILE, "w") as f:
            json.dump(
                {"hash": hashlib.sha256(page.encode()).hexdigest(), "changed_at": changed_at},
                f,
                indent=2,
            )
    path = write_site(page)
    set_output("changed", "true" if changed else "false")
    print(f"Wrote {path} with {len(jobs_now)} job(s); list changed: {changed}.")


if __name__ == "__main__":
    main()
