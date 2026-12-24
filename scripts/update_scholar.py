"""Fetch total citations and number of publications from a Google Scholar profile
and save them in scholar.json for the website.

Runs once a day from .github/workflows/update-scholar.yml.
- If the repository has a SERPAPI_KEY secret, SerpApi's Google Scholar Author API is used
  (most reliable; the free plan covers a daily run).
- Otherwise the public profile page is read directly. Google sometimes blocks this
  from GitHub's servers; when that happens the previous numbers are kept.
Only the Python standard library is used.
"""
import datetime
import json
import os
import re
import sys
import urllib.parse
import urllib.request

SCHOLAR_ID = os.environ.get("SCHOLAR_ID", "m25uMjgAAAAJ")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scholar.json")


def get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def from_serpapi(key):
    q = urllib.parse.urlencode({"engine": "google_scholar_author", "author_id": SCHOLAR_ID,
                                "hl": "en", "num": 100, "api_key": key})
    data = json.loads(get("https://serpapi.com/search.json?" + q))
    if "error" in data:
        raise RuntimeError("SerpApi: " + data["error"])
    citations = int(data["cited_by"]["table"][0]["citations"]["all"])
    publications = len(data.get("articles", []))
    return citations, publications


def parse_profile_html(html):
    if "gsc_rsb_std" not in html:
        raise RuntimeError("profile page not returned (probably blocked or a CAPTCHA)")
    cells = re.findall(r'class="gsc_rsb_std">(\d+)<', html)
    citations = int(cells[0])                     # first cell of the table = total citations ("All")
    publications = len(re.findall(r'class="gsc_a_tr"', html))
    return citations, publications


def from_profile_page():
    url = ("https://scholar.google.com/citations?" +
           urllib.parse.urlencode({"user": SCHOLAR_ID, "hl": "en", "cstart": 0, "pagesize": 100}))
    html = get(url, {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
                     "Accept-Language": "en-US,en;q=0.9"})
    return parse_profile_html(html)


def main():
    key = os.environ.get("SERPAPI_KEY", "").strip()
    try:
        citations, publications = from_serpapi(key) if key else from_profile_page()
    except Exception as e:  # keep the old numbers rather than breaking the site
        print("Could not update Google Scholar stats:", e)
        return 0
    if publications <= 0:
        print("No publications found; keeping the old numbers.")
        return 0
    data = {"citations": citations, "publications": publications,
            "updated": datetime.date.today().isoformat()}
    with open(OUT, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    print("Saved:", data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
