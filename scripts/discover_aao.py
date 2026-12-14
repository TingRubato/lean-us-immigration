"""[INPUT]: USCIS B5 index and official PDF responses.
[OUTPUT]: Validated document names, dates and PDF bytes in memory.
[POS]: Network boundary for the independent AAO collector.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
from datetime import datetime
import hashlib
import re
import subprocess
import time

from aao import BASE, ORDERS
from monitor import fetch, SourceError

INDEX = ("https://www.uscis.gov/administrative-appeals/aao-decisions/"
         "aao-non-precedent-decisions?uri_1=18&items_per_page=50")
LINK = re.compile('href="' + re.escape(BASE.removeprefix("https://www.uscis.gov"))
                  + r'([0-9]{4})/([A-Z]{3}[0-9]{6}_[0-9]{2}B5203\.pdf)"')


def discover(pages, year=None):
    index = INDEX
    if year is not None:
        page, _ = fetch(dict(source_id="aao-b5", format="html", canonical_url=INDEX,
                             identity_terms=["Non-Precedent Decisions"]))
        form = re.search(r'<select[^>]*name="y"[^>]*>(.*?)</select>', page.decode(), re.S)
        option = re.search(r'<option value="([0-9]+)"[^>]*>\s*' + str(year) + r'\s*</option>',
                           form[1] if form else "")
        if not option:
            raise SourceError(f"AAO index lacks year {year}")
        index += f"&y={option[1]}"

    seen = set()
    for page in range(pages):
        time.sleep(1)
        raw, _ = fetch(dict(source_id="aao-b5", format="html",
                            canonical_url=index + f"&page={page}",
                            identity_terms=["Non-Precedent Decisions"]))
        text = raw.decode()
        links = LINK.findall(text)
        if not links or not any(name not in seen for _, name in links):
            raise SourceError("Missing or repeated B5 index page")
        for folder_year, name in links:
            day = datetime.strptime(name[:9], "%b%d%Y").date()
            if folder_year != str(day.year) or (year is not None and day.year != year):
                raise SourceError("Inconsistent B5 year")
            if name not in seen:
                seen.add(name)
                yield name, day.isoformat()
        if year is not None:
            counter = re.search(r'view__counter-text">[0-9]+ - ([0-9]+)</span> of ([0-9]+)', text)
            if counter and counter[1] == counter[2]:
                return


def download(name, day, *, strict_identity=True):
    time.sleep(1)
    terms = ["Administrative Appeals Office"] if strict_identity else []
    raw, _ = fetch(dict(source_id=name, format="pdf", canonical_url=BASE + day[:4] + "/" + name,
                        identity_terms=terms))
    return raw


def extract(name, day, raw, stamp):
    """Return controlled labels only. Ambiguous headers and orders need review."""
    text = subprocess.run(["pdftotext", "-", "-"], input=raw, capture_output=True,
                          timeout=20, check=True).stdout.decode()
    pages = [" ".join(p.lower().split()) for p in text.split("\f")]
    header = pages[0][:750].replace("sept.", "sep.").replace(" ,", ",")
    date = datetime.fromisoformat(day)
    pattern = rf"date: (?:{date:%b}|{date:%B})\.? 0?{date.day}, {date.year}"
    if ("non-precedent decision" not in header or "administrative appeals office" not in header
            or not re.search(pattern.lower(), header)):
        raise ValueError("header")
    if not re.search(r"form [i1]-140.{0,125}national interest waiver", header):
        raise ValueError("scope")
    orders = {}
    order_page = None
    for i, page in enumerate(pages, 1):
        for part in re.split(r"\border:\s*", page)[1:]:
            if part.startswith("the decision is withdrawn. the matter is remanded") and not orders:
                orders["appeal"] = "remanded"
                order_page = i
                continue
            match = re.match(r"the (appeal|motion to reopen|motion to reconsider) is (dismissed|sustained|granted)\.", part)
            if not match:
                raise ValueError("order")
            field = match[1].split()[-1]
            if field in orders:
                raise ValueError("duplicate order")
            orders[field] = match[2]
            order_page = i
    proc = next((p for p, fields in ORDERS.items() if fields == orders.keys()), None)
    if not proc:
        raise ValueError("procedure")
    appeal = proc == "appeal"
    if not re.search("appeal of " if appeal else "motions? on ", header):
        raise ValueError("posture")

    def locate(pattern):
        return next((i for i in range(order_page, 0, -1)
                     if re.search(pattern, pages[i-1])), None) if appeal else None

    negative = r"\bthe petitioner has not (?:established|demonstrated|shown) "
    importance = locate(negative + r"(?:the national importance of|that (?:the |his |her )?proposed endeavor (?:has|is of) national importance)")
    first = locate(r"\bthe petitioner has not (?:met|satisfied) the (?:requisite )?first prong of (?:the )?dhanasar")
    unknown = "unclear" if appeal else None
    return dict(document=name, decision_date=day, retrieved_at=stamp,
                sha256=hashlib.sha256(raw).hexdigest(), authority="aao_non_precedent",
                review_status="pending", proceeding=proc, order_page=order_page,
                appeal=orders.get("appeal"), reopen=orders.get("reopen"),
                reconsider=orders.get("reconsider"), eb2=unknown, eb2_page=None,
                national_importance="not_established" if importance else unknown,
                first_prong="not_established" if first else unknown, finding_page=importance,
                prong_two=unknown, prong_three=unknown, analysis_page=first,
                coding="pattern_v1")
