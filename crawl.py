"""collegedoor task: one queue item = one list, page or batch of one source. `payload.kind` picks the fetcher.

    python crawl.py                     # pool mode (env from the runner)
    python crawl.py --local KIND JSON   # one item without the hub, e.g. --local nmc '{"list": "ug", "page": 1}'
"""
import base64
import collections
import hashlib
import io
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote, urlsplit

import requests
from scrape_hub_client import HubClient, LocalHub, ca_bundle, stop_flag, timed_get, timed_post

import parse

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"  # nirfindia.org refuses short UAs
STOP = stop_flag(install=False)


CERTS = Path(__file__).resolve().parent / "certs"   # public intermediates that servers here leave out (www.imu.edu.in: Entrust DV TLS Issuing RSA CA 2)


class Skip(Exception):
    """The item cannot be done now (site error); the hub retries it later."""


def session():
    s = requests.Session()
    s.headers["User-Agent"] = UA
    s.verify = ca_bundle(sorted(CERTS.glob("*.pem")))   # several of these servers do not send their intermediate certificate
    return s


def pause(hub):
    time.sleep(max(2.0, hub.settings.get("delay_ms", 2000) / 1000))


def get(hub, s, url, **kw):
    r = timed_get(hub, s, url, timeout=kw.pop("timeout", 60), **kw)
    if r is None or r.status_code != 200:
        raise Skip(f"HTTP {getattr(r, 'status_code', 'no answer')} {url[:120]}")
    return r


# --- AISHE (pdf.aishe.nic.in). The public page encodes each query value with AES and a passphrase that is in its own
# JavaScript (getEncryptedValue). We do the same encoding; there is no login, key or token.
AISHE = "https://pdf.aishe.nic.in/aisheinstitutemanagement/institutionDirectory%20"
AISHE_LISTS = {"colleges": "getCollegeList", "universities": "getUniversityList", "standalone": "getStandaloneList"}


def aishe_enc(value):
    from cryptography.hazmat.primitives import padding
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    iv, salt = os.urandom(16), os.urandom(32)
    key = hashlib.pbkdf2_hmac("sha1", b"0123456789123456", salt, 1000, 16)   # CryptoJS.PBKDF2 defaults
    pad = padding.PKCS7(128).padder()
    enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    ct = enc.update(pad.update(str(value).encode()) + pad.finalize()) + enc.finalize()
    return quote(base64.b64encode(f"{iv.hex()}::{salt.hex()}::{base64.b64encode(ct).decode()}".encode()).decode(), safe="")


def do_aishe_list(hub, s, p):
    a, y = aishe_enc("ALL"), aishe_enc(p.get("survey_year", 2023))
    url = f"{AISHE}/{AISHE_LISTS[p['list']]}?districtcode={a}&stateCode={a}&typeid={a}&surveyYear={y}&universityId=&universityType="
    yield from parse.aishe_list(get(hub, s, url, timeout=180).text, p["list"])


def do_aishe_programs(hub, s, p):
    for code in p["codes"]:
        if STOP.is_set() or time.time() > DEADLINE:
            raise Skip("time up inside a batch")
        url = (f"{AISHE}/institutes/{aishe_enc(code)}/programs?broadDisciplineCategoryId=&broadDisciplineGroupId="
               f"&levelId=&programId=")
        r = timed_get(hub, s, url, timeout=60)
        if r is None or r.status_code not in (200, 417):   # 417 = "has not yet participated in any DCF survey": no programmes
            raise Skip(f"HTTP {getattr(r, 'status_code', 'no answer')} for {code}")
        yield from parse.aishe_programs(r.text, code)
        pause(hub)


# --- NMC (nmc.org.in): JSON lists of medical colleges and seats
def do_nmc(hub, s, p):
    path = "list" if p["list"] == "ug" else "pg-list"
    url = f"https://nmc.org.in/college-courses/{path}?page={p['page']}&per_page={p['per_page']}"
    yield from parse.nmc(get(hub, s, url, timeout=120).text, p["list"])


# --- NIRF (nirfindia.org): ranking table + each ranked institution's data PDF (placements, median salary, intake)
def do_nirf(hub, s, p):
    year, cat = p["year"], p["category"]
    rows = parse.nirf_ranking(get(hub, s, f"https://www.nirfindia.org/Rankings/{year}/{cat}Ranking.html").text, year, cat)
    for rid, d in rows:
        if not d["pdf_url"]:
            yield rid, d
            continue
        if STOP.is_set() or time.time() > DEADLINE:
            raise Skip("time up inside an item")
        pause(hub)
        r = timed_get(hub, s, d["pdf_url"], timeout=90)
        if r is None or r.status_code != 200 or not r.content.startswith(b"%PDF"):
            d["pdf_status"] = getattr(r, "status_code", None)
            hub.failure("nirf-pdf", rid, f"pdf not loaded: {d['pdf_status']}", url=d["pdf_url"])
            yield rid, d
            continue
        [up] = hub.upload_many([(f"nirf/{year}/{cat}/{d['institute_id']}.pdf", r.content, "application/pdf")])
        d["pdf"] = {"key": up.get("key"), "bytes": len(r.content), "sha256": up.get("sha256")}
        try:
            d.update(parse.nirf_pdf(pdf_text(r.content)))
        except Exception as e:   # a broken PDF keeps the ranking row; the PDF is in the bucket for a re-parse
            d["pdf_error"] = f"{type(e).__name__}: {e}"[:200]
        yield rid, d


def do_nirf_bands(hub, s, p):
    """Rank bands (101-150, 151-200, ...) linked from one ranking page: name, city and state only."""
    year, cat = p["year"], p["category"]
    page = get(hub, s, f"https://www.nirfindia.org/Rankings/{year}/{cat}Ranking.html").text
    for band, name in sorted(parse.nirf_band_links(page, cat).items()):
        pause(hub)
        yield from parse.nirf_band(get(hub, s, f"https://www.nirfindia.org/Rankings/{year}/{name}").text, year, cat, band)


def pdf_text(data):
    import pypdf
    reader = pypdf.PdfReader(io.BytesIO(data))
    return "\n".join(pg.extract_text(extraction_mode="layout") for pg in reader.pages)


def pdftotext(data, mode="-layout", timeout=600):
    """poppler's pdftotext on PDF bytes (-layout keeps table columns aligned; -bbox gives word positions as HTML)."""
    import shutil
    import subprocess
    import tempfile
    if not shutil.which("pdftotext"):
        raise RuntimeError("pdftotext is not installed (poppler-utils)")
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(data); f.flush()
        return subprocess.run(["pdftotext", mode, f.name, "-"], capture_output=True, text=True, timeout=timeout, check=True).stdout


# --- JoSAA (josaa.admissions.nic.in): opening and closing ranks per year and round (ASP.NET form, 7 postbacks)
JOSAA = "https://josaa.admissions.nic.in/applicant/seatmatrix/openingclosingrankarchieve.aspx"
_P = "ctl00$ContentPlaceHolder1$"


def _form(t):
    return {m.group(1): m.group(2) for m in
            re.finditer(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', t)}


def _options(t, name):
    m = re.search(r'name="' + re.escape(_P + name) + r'".*?</select>', t, re.S)
    return re.findall(r'value="([^"]*)"', m.group(0)) if m else []


def do_josaa(hub, s, p):
    import html
    t = get(hub, s, JOSAA).text
    sel = {}
    for name, value in [("ddlYear", str(p["year"])), ("ddlroundno", str(p["round"])), ("ddlInstype", "ALL"),
                        ("ddlInstitute", "ALL"), ("ddlBranch", "ALL"), ("ddlSeatType", "ALL")]:
        if value not in _options(t, name):
            if name in ("ddlYear", "ddlroundno"):
                return   # the year has no such round: done, 0 records
            raise Skip(f"{name}={value} not offered")
        sel[name] = value
        d = {k: html.unescape(v) for k, v in _form(t).items()}
        d.update({_P + k: v for k, v in sel.items()})
        d["__EVENTTARGET"] = "" if name == "ddlSeatType" else _P + name
        if name == "ddlSeatType":
            d[_P + "btnSubmit"] = "Submit"
        pause(hub)
        r = timed_post(hub, s, JOSAA, data=d, timeout=180)
        if r is None or r.status_code != 200:
            raise Skip(f"postback {name}: HTTP {getattr(r, 'status_code', 'no answer')}")
        t = r.text
    yield from parse.josaa(t, p["year"], p["round"])


# --- NAAC (naac.gov.in): the xlsx of valid accreditations; its name has a date, so read the link from the status page
NAAC = "https://naac.gov.in"


def do_naac(hub, s, p):
    page = get(hub, s, NAAC + "/index.php/en/2-uncategorised/32-accreditation-status").text
    m = re.search(r'href="([^"]*Institutions_accredited_by_NAAC_having_valid_accreditation[^"]*\.xlsx)"', page)
    if not m:
        raise Skip("no accreditation xlsx link on the status page")
    url = NAAC + m.group(1) if m.group(1).startswith("/") else m.group(1)
    pause(hub)
    data = get(hub, s, url, timeout=180).content
    hub.upload_many([(f"naac/{url.rsplit('/', 1)[-1]}", data, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")])
    yield from parse.naac(data, url)


# --- UGC (www.ugc.gov.in): universities (JSON) and colleges under 2(f) / 12B (one big HTML table)
def do_ugc(hub, s, p):
    if p["list"] == "universities":
        yield from parse.ugc_universities(get(hub, s, "https://www.ugc.gov.in/universitydetails/Getuniversity_details?unitypeID=0").text)
    else:
        yield from parse.ugc_colleges(get(hub, s, "https://www.ugc.gov.in/colleges", timeout=300).text)


# --- AICTE (facilities.aicte-india.org): approved institutes of one academic year ("1" = all, for every filter)
def do_aicte(hub, s, p):
    url = ("https://facilities.aicte-india.org/dashboard/pages/php/approvedinstituteserver.php?method=fetchdata"
           f"&year={p['year']}&program=1&level=1&institutiontype=1&Women=1&Minority=1&state=1&course=1")
    yield from parse.aicte_institutes(get(hub, s, url, timeout=600).text, p["year"])   # one call took 257 s


def do_aicte_courses(hub, s, p):
    for aid in p["ids"]:
        if STOP.is_set() or time.time() > DEADLINE:
            raise Skip("time up inside a batch")
        url = ("https://facilities.aicte-india.org/dashboard/pages/php/approvedcourse.php?method=fetchdata"
               f"&aicteid={aid}&course=1&year={p['year']}")
        yield from parse.aicte_courses(get(hub, s, url).text, p["year"], aid)
        pause(hub)


# --- Fees. Maharashtra Fee Regulating Authority (mahafra.org; fee API on api.mahafraportal.org)
def do_fra(hub, s, p):
    if p.get("list") == "institutes":
        yield from parse.fra_institutes(get(hub, s, "https://mahafra.org/api/institutes", timeout=120).text)
        return
    for inst in p["ids"]:
        if STOP.is_set() or time.time() > DEADLINE:
            raise Skip("time up inside a batch")
        url = f"https://api.mahafraportal.org/mahadbt/inst_fees_report_api.php?inst_id={inst}&ac_year={p['year']}"
        yield from parse.fra_fees(get(hub, s, url).text, p["year"], inst)   # an empty answer = no fee order for that year
        pause(hub)


# Gujarat Fee Regulatory Committee, technical courses: one POST gives a whole 3-year block (token from the public page)
def do_gujarat_frc(hub, s, p):
    page = get(hub, s, "https://frctech.gujarat.gov.in/FeeStructure").text
    m = re.search(r'name="AntiforgeryFieldname" type="hidden" value="([^"]+)"', page)
    if not m:
        raise Skip("no form token on the fee page")
    pause(hub)
    r = timed_post(hub, s, "https://frctech.gujarat.gov.in/GetAllYearDataF", timeout=180,
                   data={"institute": "", "course": "", "district": "", "iscurrentyear": p["current"], "AntiforgeryFieldname": m.group(1)})
    if r is None or r.status_code != 200:
        raise Skip(f"HTTP {getattr(r, 'status_code', 'no answer')}")
    yield from parse.gujarat_frc(r.text)


# --- Placement figures outside NIRF
WBJEEB = "https://wbjeeb.in/participating-institutions/"


def do_wbjeeb(hub, s, p):
    """One 'Institute profile at a glance' PDF per institute, linked from the participating-institutions page."""
    page = get(hub, s, WBJEEB).text
    for url in sorted(set(re.findall(r'href="(https://wbjeeb\.in/assets/ALPG/[^"]+\.pdf)"', page))):
        if STOP.is_set() or time.time() > DEADLINE:
            raise Skip("time up inside an item")
        rid = "wbjeeb/" + url.split("/ALPG/", 1)[1][:-4]
        pause(hub)
        r = timed_get(hub, s, url, timeout=90)
        if r is None or r.status_code != 200 or not r.content.startswith(b"%PDF"):
            hub.failure("wbjeeb-pdf", rid, f"pdf not loaded: {getattr(r, 'status_code', None)}", url=url)
            continue
        [up] = hub.upload_many([(rid + ".pdf", r.content, "application/pdf")])
        d = {"kind": "wbjeeb-profile", "source_url": url, "pdf": {"key": up.get("key"), "bytes": len(r.content), "sha256": up.get("sha256")},
             "last_modified": r.headers.get("Last-Modified")}
        try:
            text = pdf_text(r.content)
            d.update(parse.wbjeeb_profile(text) if text.strip() else {"pdf_no_text": True})   # a scanned PDF needs OCR
        except Exception as e:
            d["pdf_error"] = f"{type(e).__name__}: {e}"[:200]
        yield rid, d


def do_makaut_placement(hub, s, p):
    """MAKAUT's yearly campus list (placement_YY.pdf). Kept as counts per course and company; student names are dropped."""
    url = f"https://makautwb.ac.in/placement/placement_{p['year'] % 100:02d}.pdf"
    r = timed_get(hub, s, url, timeout=90)
    if r is not None and r.status_code == 404:
        return   # no file for that year under this name
    if r is None or r.status_code != 200 or not r.content.startswith(b"%PDF"):
        raise Skip(f"HTTP {getattr(r, 'status_code', 'no answer')} {url}")
    [up] = hub.upload_many([(f"makaut/placement_{p['year']}.pdf", r.content, "application/pdf")])
    d = parse.makaut_placement(pdf_text(r.content), p["year"])
    yield f"makaut/{p['year']}", {**d, "source_url": url, "aishe_code": "U-0592", "pdf": {"key": up.get("key"), "sha256": up.get("sha256")}}


HSTES = "https://hstes.org.in/PlacementData"
_H = "ctl00$ContentPlaceHolder1$"


def do_hstes(hub, s, p):
    """Haryana HSTES placement table: one ASP.NET postback to pick the course, then one search per session (all institutes)."""
    page = get(hub, s, HSTES).text
    pick = {**_form(page), "__EVENTTARGET": _H + "ddCourse", _H + "ddCourse": p["course"]}
    pause(hub)
    r = timed_post(hub, s, HSTES, data=pick, timeout=90)
    if r is None or r.status_code != 200:
        raise Skip(f"HTTP {getattr(r, 'status_code', 'no answer')} picking course {p['course']}")
    page = r.text
    m = re.search(r'name="' + re.escape(_H + "ddSession") + r'".*?</select>', page, re.S)
    for session in re.findall(r'value="([^"]+)"', m.group(0)) if m else []:
        if STOP.is_set() or time.time() > DEADLINE:
            raise Skip("time up inside an item")
        form = {**_form(page), "__EVENTTARGET": "", _H + "ddCourse": p["course"], _H + "ddSession": session,
                _H + "ddInstType": "'Govt','Aided','Private'", _H + "dddistrict": "All", _H + "ddinstitute": "All",
                _H + "ddBranch": "All", _H + "btnSubmit": "Search"}
        pause(hub)
        r = timed_post(hub, s, HSTES, data=form, timeout=90)
        if r is None or r.status_code != 200:
            raise Skip(f"HTTP {getattr(r, 'status_code', 'no answer')} session {session}")
        yield from parse.hstes(r.text, p["course_name"], session)


# --- College websites: the home page, then one hop to the NAAC / IQAC / NIRF / placement pages it links. NAAC reports (SSR, AQAR)
# and NIRF data PDFs found there are parsed for placement counts. One item = one college, at most SITE_REQUESTS requests.
SITE_REQUESTS = 15
SITE_PAGES = 5            # HTML pages after the home page
SITE_PDFS = 4   # 56,000 sites: keep the bucket (500 GB, half used) in mind
PDF_CAP = 25 * 1024 * 1024


def _rank(link):
    """Lower = fetch first. Only ranks below 9 are fetched as PDFs; NAAC committee lists, minutes and policies are not."""
    hay = f"{link['text']} {link['url']}".lower()
    if re.search(r"aqar|\bssr\b|self[ _%20-]*study", hay):
        return 0
    if link["topic"] in ("nirf", "aishe"):   # aishe: the college's AISHE return (DCF), which has its coordinates
        return 1
    return {"naac": 2, "disclosure": 3, "placement": 4}.get(link["topic"], 9) + (7 if link["pdf"] else 0)


def _site_get(hub, s, url, **kw):
    """timed_get for links found on college pages: a malformed URL ("www..x.in", "[contact-form-7 ...]") -> "bad url", not a crash."""
    try:
        return timed_get(hub, s, url, **kw), None
    except ValueError as e:   # urllib3 LocationParseError and requests InvalidURL are ValueErrors
        return None, f"bad url: {e}"[:120]


def _fetch_pdf(hub, s, url):
    """-> (bytes or None, reason). Streams so a huge file is cut off at PDF_CAP, not loaded."""
    r, bad = _site_get(hub, s, url, timeout=90, stream=True)
    if bad:
        return None, bad
    if r is None or r.status_code != 200:
        return None, f"HTTP {getattr(r, 'status_code', 'no answer')}"
    with r:
        if int(r.headers.get("Content-Length") or 0) > PDF_CAP:
            return None, "too big"
        data = bytearray()
        for chunk in r.iter_content(1 << 16):
            data += chunk
            if len(data) > PDF_CAP:
                return None, "too big"
    return (bytes(data), "ok") if data.startswith(b"%PDF") else (None, "not a pdf")


def do_college_site(hub, s, p):
    code, home = p["aishe_code"], p["url"]
    left, why = [SITE_REQUESTS], [None]

    def page(url):
        if left[0] <= 0 or STOP.is_set() or time.time() > DEADLINE:
            return None
        left[0] -= 1
        pause(hub)
        r, bad = _site_get(hub, s, url, timeout=30)
        if r is None or r.status_code != 200:
            why[0] = bad or (f"HTTP {r.status_code}" if r is not None else "no answer")
            if r is not None and "cf-chl" in r.text[:20000]:
                why[0] = "bot check"   # a gate (lab rule 2): recorded, not passed
            return None
        if "html" not in r.headers.get("Content-Type", "html").lower():
            why[0] = "not html"
            return None
        if not r.encoding or r.encoding.lower() == "iso-8859-1":
            r.encoding = r.apparent_encoding or "utf-8"
        return r

    site = {"kind": "college-site", "aishe_code": code, "url": home}
    r = page(home)
    if r is None:
        hub.failure("site-down", code, f"home page: {why[0]}", url=home)
        yield f"site/{code}", {**site, "status": why[0]}
        return
    site["final_url"] = r.url
    if parse._site_root(urlsplit(r.url).hostname) != parse._site_root(urlsplit(home).hostname) and \
            not parse._site_root(urlsplit(r.url).hostname).endswith("." + parse._site_root(urlsplit(home).hostname)):
        site["status"] = "moved to another site"   # often a lapsed domain; the new site is not the college's
        yield f"site/{code}", site
        return
    links = parse.site_links(r.text, r.url)
    geo = parse.site_geo(r.text)
    contact = next((l for l in links if l["topic"] == "contact" and not l["pdf"]), None)
    if geo is None and contact:   # the campus map is most often on the contact page
        rr = page(contact["url"])
        geo = rr is not None and parse.site_geo(rr.text)
        if geo:
            geo["url"] = contact["url"]
    if geo:
        site["geo"] = geo
    for sub in sorted((l for l in links if not l["pdf"] and _rank(l) < 9), key=_rank)[:SITE_PAGES]:
        rr = page(sub["url"])
        if rr is not None:
            links += [l for l in parse.site_links(rr.text, rr.url) if l["url"] not in {x["url"] for x in links}]
    pdfs = sorted((l for l in links if l["pdf"] and _rank(l) < 9), key=_rank)
    site["pdfs"] = []
    for l in pdfs[:min(SITE_PDFS, left[0])]:
        if STOP.is_set() or time.time() > DEADLINE:
            raise Skip("time up inside an item")
        left[0] -= 1
        pause(hub)
        data, why = _fetch_pdf(hub, s, l["url"])
        seen = {"url": l["url"], "topic": l["topic"], "result": why}
        site["pdfs"].append(seen)
        if data is None:
            continue
        sha = hashlib.sha256(data).hexdigest()
        try:
            text = pdf_text(data)
        except Exception as e:
            seen["result"] = f"pdf error: {type(e).__name__}"[:80]
            continue
        if not text.strip():
            seen["result"] = "scanned"   # needs OCR; the URL is kept so it can be fetched again
            continue
        dcf = parse.dcf_geo(text)
        if dcf:   # not uploaded: only the coordinates are kept (the form names officers with their phone numbers)
            seen["result"] = "aishe-dcf"
            yield f"aishe-dcf/{dcf['aishe_code']}/{sha[:16]}", {"kind": "aishe-dcf", **dcf, "site_code": code, "source_url": l["url"]}
            continue
        naac = parse.naac_report(text)
        nirf = None if naac else ("Sanctioned (Approved) Intake" in text and parse.nirf_pdf(text))
        if not (naac or nirf):
            seen["result"] = "other pdf"
            continue
        kind = naac["kind"] if naac else "nirf-data"
        [up] = hub.upload_many([(f"sites/{code}/{kind}-{sha[:16]}.pdf", data, "application/pdf")])
        seen["result"] = kind
        yield f"{kind}/{code}/{sha[:16]}", {**(naac or {"kind": kind, **nirf}), "aishe_code": code, "source_url": l["url"],
                                            "pdf": {"key": up.get("key"), "bytes": len(data), "sha256": sha}}
    site["links"] = {t: [{"url": l["url"], "text": l["text"]} for l in links if l["topic"] == t][:20] for t, _ in parse.SITE_TOPICS}
    site["requests"] = SITE_REQUESTS - left[0]
    yield f"site/{code}", site


PL_REQUESTS = 8   # pages and PDFs per college


def _read_tables(hub, s, links, first, skip, follow, read_html, read_pdf, redo=False):
    """Fetch a college's links (and the files those pages link to, from follow(text, url)) and read their tables.
    At most PL_REQUESTS fetches. Links that match `first` go first; links that match `skip` are left out. -> (tables, tried)."""
    todo = sorted(links, key=lambda l: not first.search(f"{l.get('text', '')} {l['url']}"))
    todo = [l for l in todo if not skip.search(l["url"])]
    done, shas, found, tried = set(), set(), [], []
    while todo and len(done) < PL_REQUESTS:
        if STOP.is_set() or time.time() > DEADLINE:
            raise Skip("time up inside an item")
        l = todo.pop(0)
        if l["url"] in done:
            continue
        done.add(l["url"])
        hint = f"{l.get('text', '')} {l['url']}"
        pause(hub)
        if urlsplit(l["url"]).path.lower().endswith(".pdf"):
            data, why = _fetch_pdf(hub, s, l["url"])
            if data is None:
                tried.append({"url": l["url"], "result": why})
                continue
            body = data
        else:
            r, bad = _site_get(hub, s, l["url"], timeout=30)
            if r is None or r.status_code != 200:
                tried.append({"url": l["url"], "result": bad or f"HTTP {getattr(r, 'status_code', 'no answer')}"})
                continue
            body = r.content
            if body[:4] != b"%PDF":
                if "html" not in r.headers.get("Content-Type", "html").lower():
                    tried.append({"url": l["url"], "result": "not html"})
                    continue
                if not r.encoding or r.encoding.lower() == "iso-8859-1":
                    r.encoding = r.apparent_encoding or "utf-8"
                todo += [x for x in follow(r.text, r.url) if x["url"] not in done][:6]
        sha = hashlib.sha256(body).hexdigest()
        if sha in shas:   # the same page under www. and without it
            tried.append({"url": l["url"], "result": "same as another link"})
            continue
        shas.add(sha)
        if body[:4] == b"%PDF":
            try:
                text = pdf_text(body)
            except Exception as e:
                tried.append({"url": l["url"], "result": f"pdf error: {type(e).__name__}"[:80]})
                continue
            if not text.strip():
                tried.append({"url": l["url"], "result": "scanned"})   # needs OCR; the URL is kept
                continue
            tables = read_pdf(text, hint)
        else:
            tables = read_html(r.text, hint)
        tried.append({"url": l["url"], "result": f"{len(tables)} tables" if tables else "no table"})
        found += [{**t, "url": l["url"]} for t in tables]
    if redo and not any(x["result"].endswith(("tables", "no table", "scanned", "same as another link", "not html")) for x in tried):
        raise ValueError("redo read no page; the stored record is kept")   # a site that is down must not blank a record
    return found, tried


def do_placement_web(hub, s, p):
    """A college's placement pages (links found by do_college_site) and the record files they link to (year lists, statistics).
    One record per college with what each table gives: counts per year, company and course, and pay. Student names, roll numbers
    and photos are not kept; the files are not uploaded (most lists name the students)."""
    found, tried = _read_tables(hub, s, p["links"], parse._PL_LINK, parse._PL_SKIP, parse.placement_links,
                                parse.placement_html, parse.placement_pdf, p.get("redo"))
    hub.metric("placement_tables", len(found))
    yield f"placement-web/{p['aishe_code']}", {"kind": "placement-web", "aishe_code": p["aishe_code"], "tables": found, "tried": tried}


def do_fee_web(hub, s, p):
    """A college's fee pages and mandatory disclosure pages (links found by do_college_site), and the fee files they link to
    (fee structure, FRA order). One record per college with each fee table: a label column (course or fee head) and the fee
    columns with their headers, in rupees as the page gives them. Scanned PDFs are listed in `tried` for a later OCR step."""
    found, tried = _read_tables(hub, s, p["links"], parse._FEE_LINK, parse._FEE_SKIP, parse.fee_links, parse.fee_html, parse.fee_pdf, p.get("redo"))
    hub.metric("fee_tables", len(found))
    # v 2 (2026-12-16): tables carry the heading path as context; records without v came from the first code and are redone
    yield f"fee-web/{p['aishe_code']}", {"kind": "fee-web", "v": 2, "aishe_code": p["aishe_code"], "tables": found, "tried": tried}


def do_site_geo(hub, s, p):
    """Only the campus map (home page, else the contact page), for sites crawled before do_college_site read maps."""
    r, bad = _site_get(hub, s, p["url"], timeout=30)
    pause(hub)
    if r is None or r.status_code != 200:
        return
    geo = parse.site_geo(r.text)
    contact = None if geo else next((l for l in parse.site_links(r.text, r.url) if l["topic"] == "contact" and not l["pdf"]), None)
    if contact:
        rr, _ = _site_get(hub, s, contact["url"], timeout=30)
        geo = rr is not None and rr.status_code == 200 and parse.site_geo(rr.text)
        if geo:
            geo["url"] = contact["url"]
    if geo:
        yield f"site-geo/{p['aishe_code']}", {"kind": "site-geo", "aishe_code": p["aishe_code"], "url": p["url"], "geo": geo}


# --- PCI (www.pci.gov.in): approved pharmacy institutions. The list page answers JSON to an XMLHttpRequest header.
def do_pci(hub, s, p):
    url = f"https://www.pci.gov.in/en/approved-institute/{p['path']}/"
    yield from parse.pci(get(hub, s, url, timeout=180, headers={"X-Requested-With": "XMLHttpRequest"}).text, p["list"])


# --- MCC NEET-UG all-India counselling: closing ranks per seat group from the round result PDFs of one year.
# The PDFs list candidates (some with roll numbers): only the aggregates per seat group are recorded (lab rule 3).
def do_mcc(hub, s, p):
    files, urls = [], {}
    for f in p["rounds"]:
        data, why = _fetch_pdf(hub, s, f["url"])
        if data is None:
            raise RuntimeError(f"round {f['round']}: {why}")
        hub.upload_many([(f"mcc/{p['year']}/round-{f['round']}.pdf", data, "application/pdf")])
        text = pdf_text(data)
        rows, bad = parse.mcc_rows(text)
        hub.metric("rows_read", len(rows)); hub.metric("rows_unread", bad)
        if not rows:
            raise RuntimeError(f"round {f['round']}: no rows read")
        files.append((f["round"], rows)); urls[f["round"]] = f["url"]
        pause(hub)
    closing, names = parse.mcc_closing(files)
    last = files[-1][0]
    for rnd, groups in closing.items():
        for (quota, ikey, course, cat), (lo, hi, n) in groups.items():
            rid = f"{p['year']}/r{rnd}/" + hashlib.sha1(f"{quota}|{ikey}|{course}|{cat}".encode()).hexdigest()[:16]
            yield rid, {"kind": "mcc", "year": p["year"], "round": rnd, "after_last_round": rnd == last, "quota": quota,
                        "institute": names[ikey], "institute_key": ikey, "course": course, "category": cat,
                        "opening_rank": lo, "closing_rank": hi, "seats_filled": n, "source_url": urls[rnd]}


# --- Maharashtra CET Cell: engineering CAP round cut-offs (closing merit number and percentile per choice code, category and stage).
# pdftotext keeps the table columns aligned (pypdf drifts about one character per column); scrape.json setup installs poppler-utils.
def do_mhtcet(hub, s, p):
    data, why = _fetch_pdf(hub, s, p["url"])
    if data is None:
        raise RuntimeError(why)
    hub.upload_many([(f"mhtcet/{p['year']}/{p['url'].rsplit('/', 1)[-1]}", data, "application/pdf")])
    text = pdftotext(data)
    base = {"kind": "mhtcet", "year": p["year"], "round": p["round"], "list": p["list"], "source_url": p["url"]}
    if p["list"] == "AI":
        rows = parse.mhtcet_ai(text)
    else:
        rows, bad = parse.mhtcet(text)
        hub.metric("rows_unread", bad)
    if not rows:
        raise RuntimeError("no cut-off rows read")
    for code, d in rows:
        yield f"{p['year']}/cap{p['round']}/{p['list'].lower()}/{code}", {**base, "choice_code": code, **d}


# --- Counselling boards on the NIC framework (WBJEE, CSAB, NCHM ...): one JSON call returns the whole opening / closing rank table.
NIC_API = "https://admissions.nic.in/ecounsapi/admissionapi/api/cmsservice.asmx/getConfiguredORCRInfo?boardId="


def do_nic_json(hub, s, p):
    """The JSON service behind the opening / closing rank pages of counselling boards on the NIC framework: one board-year per item."""
    r = get(hub, s, NIC_API + p["board_id"], timeout=300, headers={"Content-Type": "application/json"})
    name, rows = parse.nic_json(r.text)
    if not rows:
        raise Skip("the board has no opening / closing ranks")
    seen = collections.Counter()   # the id is the seat group: every field except the two ranks
    for row in rows:
        k = "|".join(f"{a}={b}" for a, b in sorted(row.items()) if a not in ("opening_rank", "closing_rank", "rank_rounded"))
        seen[k] += 1
        h = hashlib.sha1((k + (f"#{seen[k]}" if seen[k] > 1 else "")).encode()).hexdigest()[:16]
        yield f"{p['board']}/{p['year']}/{h}", {"kind": "nic-json", "board": p["board"], "year": p["year"], "board_id": p["board_id"],
                                                "board_name": name, "source_url": NIC_API + p["board_id"], **row}


CLAT = "https://s3.ap-south-1.amazonaws.com/files2026.consortiumofnlus.ac.in/"


def do_clat(hub, s, p):
    """One CLAT allotment list PDF of one NLU and programme. The file lists candidates by admit card number, so it is not uploaded
    and its rows are not read: only its "Cut-Off Rank Table" becomes records."""
    data, why = _fetch_pdf(hub, s, CLAT + p["file"])
    if data is None:
        raise RuntimeError(why)
    text = pdftotext(data)
    title, inst, bad, rows = parse.clat(text)
    hub.metric("rows_unread", bad)
    if not rows:
        raise Skip("no cut-off rank table")
    stem = p["file"].rsplit("/", 1)[-1].removesuffix(".pdf")
    level, program = stem.split("-", 1)[0], stem.split("-", 1)[1].rsplit("-", 1)[0]
    seen = collections.Counter()
    for r in rows:
        k = f"{r['part']}/{r['code']}"
        seen[k] += 1
        yield f"clat/{p['year']}/list{p['list']}/{stem}/{k}" + (f"#{seen[k]}" if seen[k] > 1 else ""), {
            "kind": "clat", "year": p["year"], "list": p["list"], "level": level, "program_file": program, "list_title": title,
            "institute": inst, "source_url": CLAT + p["file"], **r}


IMU = "https://www.imu.edu.in/imunew/uploads/files/admissions/"


def do_imu(hub, s, p):
    """One IMU CET allotment list. The file names candidates, so it is not uploaded: only counts and CET rank ranges per
    programme & campus, allotted category and special-state seat become records."""
    data, why = _fetch_pdf(hub, s, IMU + p["file"])
    if data is None:
        raise RuntimeError(why)
    text = pdftotext(data)
    title, bad, groups = parse.imu(text)
    hub.metric("rows_unread", bad)
    if not groups:
        raise Skip("no allotment rows read")
    stem = p["file"].rsplit("/", 1)[-1].removesuffix(".pdf")
    for g in groups:
        k = "|".join(str(g.get(f) or "") for f in ("programme", "allotted_category", "special_state"))
        yield f"imu/{p['year']}/{stem}/{hashlib.sha1(k.encode()).hexdigest()[:16]}", {
            "kind": "imu", "year": p["year"], "level": p["level"], "round": p["round"], "list_title": title,
            "source_url": IMU + p["file"], **g}


def do_ipmat(hub, s, p):
    """One IPMAT summary PDF (IIM Rohtak summary, IIM Indore RTI summary): cut-off marks and score ranges per category."""
    data, why = _fetch_pdf(hub, s, p["url"])
    if data is None:
        raise RuntimeError(why)
    hub.upload_many([(f"ipmat/{p['institute']}/{p['year']}/{p['url'].rsplit('/', 1)[-1].replace('%20', '_')}", data, "application/pdf")])
    text = pdftotext(data)
    rows = parse.ipmat(text)
    if not rows:
        raise Skip("no cut-off table read")
    for r in rows:
        yield f"ipmat/{p['institute']}/{p['year']}/{r['table']}/{r['category']}", {
            "kind": "ipmat", "institute": p["institute"], "year": p["year"], "source_url": p["url"], **r}


# --- State counselling cut-off PDFs (KCET, KEAM, ACPC Gujarat, Gujarat UG medical, Bihar UGEAC / UGMAC): one PDF per item.
STATE_PDF = {   # fmt -> (pdftotext mode, parser, the fields that name one seat group)
    "kcet": ("-bbox", parse.kcet, None),
    "keam": ("-layout", parse.keam, ("course", "college_code")),
    "gj-engg": ("-bbox", parse.gj_engg, ("institute", "course", "category", "exam")),
    "gj-med": ("-bbox", parse.gj_med, ("course", "label", "quota")),
    "bihar": ("-bbox", parse.bihar, ("institute", "course", "seat_type", "category")),
    "mp-dte": ("-bbox", parse.mp_dte, ("institute", "branch", "inst_type", "fw", "category", "mp_domicile")),
}


def do_state_pdf(hub, s, p):
    data, why = _fetch_pdf(hub, s, p["url"])
    if data is None:
        raise RuntimeError(why)
    hub.upload_many([(f"{p['board']}/{p['year']}/{p['url'].rsplit('/', 1)[-1].replace(' ', '_')}", data, "application/pdf")])
    mode, fn, key = STATE_PDF[p["fmt"]]
    text = pdftotext(data, mode)
    base = {k: p[k] for k in ("board", "year", "round", "stage", "stream", "list") if k in p} | {"kind": "state-pdf", "source_url": p["url"]}
    if p["fmt"] == "kcet":
        label, seat, rows, bad = fn(text)
        base |= {"round_label": label, "seat_type": seat}
        rows = [{"college_code": c, "college": n, "course": co, "ranks": r} for c, n, co, r in rows]
        key = ("list", "college_code", "course")
    else:
        label, rows, bad = fn(text)
        base["round_label"] = label
    hub.metric("rows_unread", bad)
    if not rows:
        raise Skip("no cut-off rows read")
    seen = collections.Counter()   # a few seat groups are printed twice with other ranks (UGEAC 2026 round 1): keep both
    for r in rows:
        r = base | r
        k = "|".join(str(r.get(k, "")) for k in key).lower()
        seen[k] += 1
        h = hashlib.sha1((k + (f"#{seen[k]}" if seen[k] > 1 else "")).encode()).hexdigest()[:16]
        yield f"{p['board']}/{p['year']}/{p['round']}/{h}", r


KINDS = {"placement-web": do_placement_web, "fee-web": do_fee_web, "ipmat": do_ipmat, "imu": do_imu, "clat": do_clat, "nic-json": do_nic_json, "state-pdf": do_state_pdf, "mhtcet": do_mhtcet, "mcc": do_mcc, "site-geo": do_site_geo, "pci": do_pci, "college-site": do_college_site, "hstes": do_hstes, "wbjeeb": do_wbjeeb, "makaut-placement": do_makaut_placement, "fra": do_fra, "gujarat-frc": do_gujarat_frc, "aicte-courses": do_aicte_courses, "naac": do_naac, "ugc": do_ugc, "aicte": do_aicte, "aishe-list": do_aishe_list, "aishe-programs": do_aishe_programs, "nmc": do_nmc, "nirf": do_nirf, "nirf-bands": do_nirf_bands, "josaa": do_josaa}
BUDGET = float(os.environ.get("SCRAPE_MAX_HOURS", "1")) * 3600
DEADLINE = time.time() + BUDGET - min(300, BUDGET * 0.1)
CLAIM_UNTIL = DEADLINE - min(900, BUDGET * 0.25)   # no new claim near the end: an item can take 10-15 minutes


def run_item(hub, s, item):
    n = 0
    fetch = KINDS.get(item["payload"]["kind"])
    if fetch is None:   # a pool job that started before the merge that added this kind runs the old code
        raise Skip(f"unknown kind {item['payload']['kind']!r}: this job runs older code")
    for rid, data in fetch(hub, s, item["payload"]):   # recorded as they come: a stopped batch keeps its part
        hub.record(rid, data)
        n += 1
    return n


def main():
    if sys.argv[1:2] == ["--local"]:
        hub, payload = LocalHub(), {"kind": sys.argv[2], **json.loads(sys.argv[3])}
        print(run_item(hub, session(), {"key": "local", "payload": payload}), "records", hub.counts, file=sys.stderr)
        return
    stop_flag()
    hub = HubClient(os.environ["SCRAPE_POOL_PROJECT"], job_index=int(os.environ.get("SCRAPE_JOB_INDEX", 0)),
                    total_jobs=int(os.environ.get("SCRAPE_TOTAL_JOBS", 1)))
    s = session()
    try:
        while time.time() < CLAIM_UNTIL and not STOP.is_set():
            if hub.settings.get("paused"):
                time.sleep(30)
                continue
            items = hub.claim(1, steal=True, retry_failed=True)
            if not items:
                break
            item = items[0]
            try:
                n = run_item(hub, s, item)
            except Exception as e:   # one bad item (404, broken PDF, pdftotext error) fails that item, not the worker
                hub.complete([item["key"]], "failed", error=f"{type(e).__name__}: {e}"[:200])
                continue
            hub.complete([item["key"]], "done", fetched=n)
            pause(hub)
        hub.close("failed", "stopped by signal") if STOP.is_set() else hub.close()
    except BaseException as e:
        hub.close("failed", f"{type(e).__name__}: {e}"[:200])
        raise


if __name__ == "__main__":
    main()
