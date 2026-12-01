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


def fetch_zoho(company):
    """Zoho Recruit career sites (e.g. statusneo.zohorecruit.in).

    The page embeds every job as JSON, so read it from there.
    """
    base = f"https://{company['slug']}"
    page = html_lib.unescape(_get_text(f"{base}/jobs/Careers"))
    decoder = json.JSONDecoder()
    jobs, pos = [], 0
    while True:
        start = page.find('{"Remote_Job"', pos)
        if start < 0:
            break
        try:
            rec, pos = decoder.raw_decode(page, start)
        except ValueError:
            pos = start + 1
            continue
        if not rec.get("Publish", True):
            continue
        title = (rec.get("Posting_Title") or "").strip()
        if not title:
            continue
        slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-")
        location = ", ".join(p for p in (rec.get("City"), rec.get("Country")) if p)
        location = location or company.get("default_location", "")
        jobs.append(
            {
                "id": f"zoho:{company['slug']}:{rec['id']}",
                "title": title,
                "company": company["name"],
                "location": location,
                "url": f"{base}/jobs/Careers/{rec['id']}/{slug}?source=CareerSite",
                "posted": (rec.get("Date_Opened") or "")[:10],
            }
        )
    return jobs


def fetch_datasack(company):
    """Datasack (datasack.in/career): jobs are accordion items on one WordPress page.

    There is no link per job, so every card links to the career page.
    """
    url = f"https://{company['slug']}/career/"
    page = _get_text(url)
    jobs = []
    for title, body in re.findall(
        r'class="elementor-toggle-title"[^>]*>(.*?)</a>(.*?)(?=elementor-toggle-item|$)',
        page,
        re.S,
    ):
        title = re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", title))).strip()
        loc = re.search(r"Location:\s*<span[^>]*>(.*?)</span>", body, re.S)
        if not title or not loc:
            continue
        location = re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", loc.group(1)))).strip()
        slug = re.sub(r"[^a-z0-9]+", "-", f"{title}-{location}".lower()).strip("-")
        jobs.append(
            {
                "id": f"datasack:{slug}",
                "title": title,
                "company": company["name"],
                "location": location,
                "url": url,
                "posted": "",
            }
        )
    return jobs


def fetch_talentbrew(company):
    """PwC Middle East (careers.pwc.com). robots.txt allows /search-jobs.

    The search page is plain HTML with one link per job; the link starts with the
    city ("/job/Amman-..."), which is used as the location.
    """
    base = f"https://{company['slug']}"
    places = {
        "Amman": "Amman, Jordan",
        "Riyadh": "Riyadh, Saudi Arabia",
        "Jeddah": "Jeddah, Saudi Arabia",
        "Dammam": "Dammam, Saudi Arabia",
    }
    jobs, seen_ids = [], set()
    for query_city in ("Amman", "Riyadh"):
        page = _get_text(
            f"{base}/search-jobs?k=engineer&l={urllib.parse.quote(query_city)}"
        )
        for href, inner in re.findall(r'<a href="(/job/[^"]+)"[^>]*>(.*?)</a>', page, re.S):
            path = html_lib.unescape(href)
            city = path[len("/job/"):].split("-", 1)[0]
            if city not in places:
                continue  # the search also returns other cities
            num = re.search(r"/(\d+)/?$", path)
            if not num or num.group(1) in seen_ids:
                continue
            seen_ids.add(num.group(1))
            title = re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", inner))).strip()
            if not title:
                continue
            jobs.append(
                {
                    "id": f"pwc:{num.group(1)}",
                    "title": title,
                    "company": company["name"],
                    "location": places[city],
                    "url": base + path,
                    "posted": "",
                }
            )
    return jobs


FETCHERS = {
    "talentbrew": fetch_talentbrew,
    "zoho": fetch_zoho,
    "datasack": fetch_datasack,
    "inspire": fetch_inspire,
    "pinpoint": fetch_pinpoint,
    "workable": fetch_workable,
    "greenhouse": fetch_greenhouse,
    "lever": fetch_lever,
    "ashby": fetch_ashby,
}


def fetch_company(company):
    return FETCHERS[company["platform"]](company)
