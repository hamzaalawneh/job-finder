"""Read open jobs from public job-board endpoints.

Each fetcher returns a list of dicts with the same keys:
id, title, company, location, url, posted
"""
import html as html_lib
import json
import re
import urllib.parse
import urllib.request

TIMEOUT = 20


def _get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "job-finder/0.1"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.load(resp)


def fetch_greenhouse(company):
    data = _get_json(
        f"https://boards-api.greenhouse.io/v1/boards/{company['slug']}/jobs"
    )
    return [
        {
            "id": f"greenhouse:{company['slug']}:{j['id']}",
            "title": j["title"].strip(),
            "company": company["name"],
            "location": (j.get("location") or {}).get("name", "").strip(),
            "url": j["absolute_url"],
            "posted": (j.get("updated_at") or "")[:10],
        }
        for j in data["jobs"]
    ]


def fetch_lever(company):
    data = _get_json(f"https://api.lever.co/v0/postings/{company['slug']}?mode=json")
    return [
        {
            "id": f"lever:{company['slug']}:{j['id']}",
            "title": j["text"].strip(),
            "company": company["name"],
            "location": (j.get("categories") or {}).get("location", "") or "",
            "url": j["hostedUrl"],
            "posted": "",
        }
        for j in data
    ]


def fetch_ashby(company):
    data = _get_json(
        f"https://api.ashbyhq.com/posting-api/job-board/{company['slug']}"
    )
    return [
        {
            "id": f"ashby:{company['slug']}:{j['id']}",
            "title": j["title"].strip(),
            "company": company["name"],
            "location": j.get("location") or "",
            "url": j["jobUrl"],
            "posted": (j.get("publishedAt") or "")[:10],
        }
        for j in data["jobs"]
    ]


def fetch_workable(company):
    data = _get_json(
        f"https://apply.workable.com/api/v1/widget/accounts/{company['slug']}"
        "?details=true"
    )
    return [
        {
            "id": f"workable:{company['slug']}:{j['shortcode']}",
            "title": j["title"].strip(),
            "company": company["name"],
            "location": ", ".join(
                p for p in (j.get("city"), j.get("country")) if p
            ),
            "url": j.get("url") or j.get("shortlink"),
            "posted": (j.get("published_on") or j.get("created_at") or "")[:10],
        }
        for j in data["jobs"]
    ]


def fetch_pinpoint(company):
    data = _get_json(f"https://{company['slug']}.pinpointhq.com/postings.json")
    jobs = []
    for j in data["data"]:
        loc = j.get("location") or {}
        # The feed gives the city and a short label like "KSA" separately.
        location = ", ".join(p for p in (loc.get("city"), loc.get("name")) if p)
        jobs.append(
            {
                "id": f"pinpoint:{company['slug']}:{j['id']}",
                "title": j["title"].strip(),
                "company": company["name"],
                "location": location,
                "url": j["url"],
                "posted": "",  # the feed has no posted date
            }
        )
    return jobs


def _get_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": "job-finder/0.1"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def fetch_inspire(company):
    """Inspire for Solutions Development (inspirejo.com).

    Reads the live list on its vacancies page (robots.txt allows it). Titles
    sometimes name the place ("... in Amman"); the page says its other
    full-time roles are at the Amman head office, so that is the default.
    The page shows no posted dates.
    """
    base = f"https://{company['slug']}/"
    page = _get_text(base + "vacancies")
    jobs, seen_urls = [], set()
    for href, inner in re.findall(
        r'<a[^>]+href="([^"]*vacancies/[^"]+)"[^>]*>(.*?)</a>', page, re.S
    ):
        title = re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", inner))).strip()
        url = urllib.parse.urljoin(base, href)
        if not title or url in seen_urls:
            continue
        seen_urls.add(url)
        low = title.lower()
        if "egypt" in low or "cairo" in low:
            location = "Cairo, Egypt"
        elif "ksa" in low or "riyadh" in low:
            location = "Riyadh, KSA"
        else:
            location = "Amman, Jordan"
        jobs.append(
            {
                "id": f"inspire:{url.rsplit('/', 1)[-1].removesuffix('.html')}",
                "title": title,
                "company": company["name"],
                "location": location,
                "url": url,
                "posted": "",
            }
        )
    return jobs


FETCHERS = {
    "inspire": fetch_inspire,
    "pinpoint": fetch_pinpoint,
    "workable": fetch_workable,
    "greenhouse": fetch_greenhouse,
    "lever": fetch_lever,
    "ashby": fetch_ashby,
}


def fetch_company(company):
    return FETCHERS[company["platform"]](company)
