"""Pure parsers for the collegedoor sources. Each returns a list of (record_id, data). Tested on saved pages in tests/."""
import collections
import hashlib
import html
import json
import re

from bs4 import BeautifulSoup


def aishe_list(text, list_name):
    """AISHE directory list (colleges, universities, standalone): every field the API gives, keyed by AISHE code."""
    rows = json.loads(text).get("institutionDirectoryDto") or []
    return [(r["aisheCode"], {"kind": f"aishe-{list_name}", **r}) for r in rows if r.get("aisheCode")]


def aishe_programs(text, code):
    """Programmes of one AISHE institution: one record per institution (empty list = the institution reports none)."""
    d = json.loads(text)
    rows = d.get("data") if isinstance(d.get("data"), list) else []
    rec = {"kind": "aishe-programs", "aishe_code": code, "n_programs": len(rows), "programs": rows}
    if d.get("status") == 417:   # the institution has not taken part in the AISHE survey (DCF)
        rec["message"] = d.get("message")
    return [(f"{code}/programs", rec)]


def nmc(text, kind):
    """NMC lists: `ug` = MBBS seats per college, `pg` = seats per PG course and college."""
    rows = json.loads(text).get("data") or []
    key = (lambda r: f"mbbs/{r['college_code']}") if kind == "ug" else (lambda r: f"pg/{r['id']}")
    return [(key(r), {"kind": f"nmc-{kind}", **r}) for r in rows]


def _num(s):
    s = (s or "").replace(",", "").strip()
    try:
        return float(s) if "." in s else int(s)
    except ValueError:
        return None


def nirf_ranking(text, year, category):
    """NIRF ranking table: one row per institution with scores, rank and the link to its data PDF (top 100 only)."""
    soup = BeautifulSoup(text, "html.parser")
    out = []
    for table in soup.find_all("table", id="tbl_overall") or soup.find_all("table"):   # 2017 repeats the list per parameter
        body = table.find("tbody", recursive=False)
        for tr in (body or table).find_all("tr", recursive=False):
            tds = tr.find_all("td", recursive=False)
            if len(tds) < 5 or not re.match(r"IR", tds[0].get_text(strip=True)):   # IR-E-U-0456; 2017: IR17-COLL-1-29115
                continue
            inst = tds[0].get_text(strip=True)
            name_td = tds[1]
            pdf = name_td.find("a", href=re.compile(r"\.pdf$"))
            params = {}
            inner = name_td.find("table")
            if inner:
                heads = [th.get_text(strip=True) for th in inner.find_all("th")]
                vals = [_num(td.get_text()) for td in inner.find_all("td")]
                params = dict(zip(heads, vals))
            name = "".join(name_td.find_all(string=True, recursive=False)).strip()
            rest = [td.get_text(strip=True) for td in tds[2:]]
            rec = {"kind": "nirf-rank", "year": year, "category": category, "institute_id": inst, "name": name,
                   "aishe_code": _aishe_from_nirf(inst), "pdf_url": pdf["href"] if pdf else None, "scores": params}
            if len(rest) == 4:   # city, state, score, rank
                rec.update(city=rest[0], state=rest[1], score=_num(rest[2]), rank=rest[3])
            else:                # older layouts: keep the cells as given
                rec["cells"] = rest
                rec["rank"] = rest[-1] if rest else None
            out.append((f"{year}/{category}/{inst}", rec))
    return out


def nirf_band(text, year, category, band):
    """NIRF rank-band page (ranks 101-150, 151-200, ...): name, city and state only. Id = hash of the three."""
    soup = BeautifulSoup(text, "html.parser")
    out = []
    for tr in soup.find_all("tr"):
        cells = [" ".join(td.get_text(" ", strip=True).split()) for td in tr.find_all("td", recursive=False)]
        if len(cells) != 3 or not cells[0]:
            continue
        h = hashlib.sha1("|".join(cells).lower().encode()).hexdigest()[:16]
        out.append((f"{year}/{category}/band-{band}/{h}", {"kind": "nirf-band", "year": year, "category": category,
                    "rank_band": band, "name": cells[0], "city": cells[1], "state": cells[2]}))
    return out


def nirf_band_links(text, category):
    """Band page names linked from a ranking page: {'150': 'EngineeringRanking150.html', ...}."""
    return {m.group(2): m.group(1) for m in re.finditer(r'href="(' + re.escape(category) + r'Ranking(\d+)\.html)"', text)}


def _aishe_from_nirf(inst):
    """IR-E-U-0456 -> U-0456 (NIRF ids carry the AISHE code for universities, colleges and standalone institutions)."""
    m = re.search(r"-([UCS])-(\d+)$", inst)   # also 2018 ids like IR-1-C-C-C-42814
    return f"{m.group(1)}-{m.group(2)}" if m else None


_YEAR = re.compile(r"^\d{4}-\d{2}$")


def nirf_pdf(text):
    """NIRF institution data PDF (pypdf layout text): sanctioned intake and placement / median salary per programme level."""
    lines = text.splitlines()
    out = {"intake": {}, "placement": {}}
    i, section, level, years = 0, None, None, []
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("Sanctioned (Approved) Intake"):
            section = "intake"
        elif line.startswith("Total Actual Student Strength") or line.startswith("Ph.D Student Details"):
            section = None
        elif re.match(r"^(UG|PG|PG-Integrated)\s*\[.*\]\s*:\s*Placement", line):
            section, level = "placement", line.split(":")[0].strip()
            out["placement"][level] = []
        elif line.startswith("Placement and Higher Studies"):   # 2017 layout: year, programme, placed, higher studies, median
            section = "placement-2017"
        elif line.startswith("University Exam Details"):
            section = None
        elif section == "placement-2017" and _YEAR.match(line[:7]):
            c = re.split(r"\s{2,}", line)
            if len(c) == 5:
                out["placement"].setdefault(c[1], []).append(
                    {"graduation_year": c[0], "placed": _num(c[2]), "higher_studies": _num(c[3]), "median_salary": _num(c[4].split(".")[0])})
        elif section == "intake" and line.startswith("Academic Year"):
            years = re.split(r"\s{2,}", line)[1:]
        elif section == "intake" and re.match(r"^(UG|PG)", line):
            cells = re.split(r"\s{2,}", line)
            if len(cells) >= 2:
                out["intake"][cells[0]] = dict(zip(years, [_num(c) for c in cells[1:]]))
        elif section == "placement" and _YEAR.match(line[:7]):
            row = _placement_row(re.split(r"\s{2,}", line))
            if row:
                out["placement"][level].append(row)
        i += 1
    return out


def _placement_row(cells):
    """[ay, intake, admitted, (ay, lateral,) ay, graduating, placed, median(words..., higher_studies]"""
    med_i = next((k for k, c in enumerate(cells) if re.match(r"^\d+\s*\(", c) or (k > 3 and "(" in c)), None)
    if med_i is None:   # no words after the salary: the median is the cell before the last one
        med_i = len(cells) - 2
    head, med = cells[:med_i], cells[med_i]
    tail = cells[med_i + 1:]
    nums = [c for c in head if not _YEAR.match(c)]
    yrs = [c for c in head if _YEAR.match(c)]
    if len(nums) < 4 or not yrs:
        return None
    lateral = _num(nums[2]) if len(nums) == 5 else None
    return {"admission_year": yrs[0], "graduation_year": yrs[-1], "intake": _num(nums[0]), "admitted": _num(nums[1]),
            "lateral": lateral, "graduating": _num(nums[-2]), "placed": _num(nums[-1]),
            "median_salary": _num(re.match(r"^[\d,.]*", med).group(0)) if med else None,
            "median_salary_text": med, "higher_studies": _num(tail[-1]) if tail else None}


def josaa(text, year, round_no):
    """JoSAA opening / closing ranks of one year and round. Id = the row's own key columns (unique per round)."""
    soup = BeautifulSoup(text, "html.parser")
    out = []
    for tr in soup.find_all("tr"):
        cells = [" ".join(html.unescape(td.get_text(" ", strip=True)).split()) for td in tr.find_all("td", recursive=False)]
        if len(cells) != 7 or not cells[0]:
            continue
        inst, prog, quota, seat, gender, opening, closing = cells
        key = "|".join([inst, prog, quota, seat, gender])
        rid = f"{year}/r{round_no}/" + hashlib.sha1(key.encode()).hexdigest()[:16]
        out.append((rid, {"kind": "josaa-orcr", "year": year, "round": round_no, "institute": inst, "program": prog,
                                "quota": quota, "seat_type": seat, "gender": gender,
                                "opening_rank": opening, "closing_rank": closing}))
    return out


def naac(xlsx_bytes, source_url):
    """NAAC list of institutions with a valid accreditation (xlsx, one sheet per kind). Id = NAAC Track-Id."""
    import io
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), read_only=True)
    out = []
    for ws in wb.worksheets:
        rows = ws.iter_rows(values_only=True)
        head = [str(h or "").strip() for h in next(rows, [])]
        kind = "naac-" + re.sub(r"[^a-z]+", "-", ws.title.lower()).strip("-")
        for r in rows:
            d = {h: (v.date().isoformat() if hasattr(v, "date") else v) for h, v in zip(head, r) if h}
            name = d.get("HEI Name")
            if not name:
                continue
            # NAAC reuses some Track-Ids for different colleges: the AISHE id makes them unique
            rid = (f"{d['Track-Id']}/{d.get('Aishe-Id') or ''}" if d.get("Track-Id")
                   else f"{kind}/" + hashlib.sha1(" ".join(str(name).split()).encode()).hexdigest()[:16])
            out.append((rid, {"kind": kind, "aishe_code": d.get("Aishe-Id"), "source_url": source_url, **d}))
    return out


_UGC_DROP = re.compile(r"^(user_|created_|updated_|import_remarks)")


def ugc_universities(text):
    """UGC list of universities (JSON). Account and audit fields are dropped (they are empty, and are not public records)."""
    return [(f"university/{r['ID']}", {"kind": "ugc-university", **{k: v for k, v in r.items() if not _UGC_DROP.match(k)}})
            for r in json.loads(text).get("List") or []]


def ugc_colleges(text):
    """UGC list of colleges under 2(f) / 12B (one HTML table). The site has no id: id = hash of name, university, district, state."""
    soup = BeautifulSoup(text, "html.parser")
    table = soup.find("table", id="tbl")
    head = [" ".join(th.get_text(" ", strip=True).split()) for th in table.find("thead").find_all("th")]
    out, seen = [], {}
    for tr in table.find("tbody").find_all("tr", recursive=False):
        cells = [" ".join(td.get_text(" ", strip=True).split()) for td in tr.find_all("td", recursive=False)]
        if len(cells) != len(head):
            continue
        d = dict(zip(head, cells))
        key = "|".join(d.get(h, "") for h in ("Name of the college", "Affiliated To University", "District", "State")).lower()
        h = hashlib.sha1(key.encode()).hexdigest()[:16]
        seen[h] = seen.get(h, 0) + 1
        rid = f"college/{h}" + (f"-{seen[h]}" if seen[h] > 1 else "")   # same name twice in one district: list order
        out.append((rid, {"kind": "ugc-college", **d}))
    return out


AICTE_COLS = ["aicte_id", "name", "address", "district", "institution_type", "women", "minority", "permanent_id"]


def aicte_institutes(text, year):
    """AICTE approved institutes of one academic year (JSON array of arrays)."""
    return [(f"{year}/{r[0]}", {"kind": "aicte-institute", "year": year, **dict(zip(AICTE_COLS, r)), "extra": r[len(AICTE_COLS):]})
            for r in json.loads(text) if r and r[0]]


AICTE_COURSE_COLS = ["aicte_id", "institute", "state", "program", "university", "level", "course", "institute_course", "shift",
                     "mode", "intake"]


def aicte_courses(text, year, aicte_id):
    """AICTE approved courses and intake of one institute in one year: one record per institute."""
    rows = [dict(zip(AICTE_COURSE_COLS, r)) | {"extra": r[len(AICTE_COURSE_COLS):]} for r in json.loads(text or "[]") if r]
    for r in rows:
        r["intake"] = _num(r.get("intake"))
    return [(f"{year}/{aicte_id}/courses", {"kind": "aicte-courses", "year": year, "aicte_id": aicte_id,
                                             "n_courses": len(rows), "courses": rows})]


def fra_institutes(text):
    """Maharashtra Fee Regulating Authority: institute list (one row per institute and stream type)."""
    return [(f"institute/{r['inst_id']}/{r.get('sub_type')}", {"kind": "fra-institute", **r}) for r in json.loads(text).get("data") or []]


def fra_fees(text, year, inst_id):
    """Fees fixed by the Maharashtra FRA for one institute and academic year: one record per stream."""
    rows = json.loads(text) if text.strip() else []
    out = []
    for r in rows if isinstance(rows, list) else []:
        d = {"kind": "fra-fee", "academic_year": year, **r}
        for k in ("tution_fees_fra", "dev_fees_fra", "app_fees_fra"):
            d[k + "_rs"] = _num(r.get(k))
        out.append((f"{year}/{r.get('inst_id', inst_id)}/{r.get('stream')}", d))
    return out


def gujarat_frc(text):
    """Gujarat Fee Regulatory Committee (technical): approved fee per institute, programme and year of one 3-year block."""
    out = []
    for r in json.loads(text):
        years = sorted(k for k in r if re.match(r"^\d{4}-\d{4}$", k))
        block = f"{years[0][:4]}-{years[-1][-4:]}" if years else "none"
        fees = {y: _num(r[y]) for y in years}
        out.append((f"{block}/{r['Id']}", {"kind": "gujarat-frc-fee", "block": block, "fees_rs": fees,
                                           **{k: v for k, v in r.items() if k not in years}}))
    return out


def money_rs(text):
    """'7.0 lakhs p. a' -> 700000, '32 LPA (Company-..)' -> 3200000, '₹ 1345000' -> 1345000. None when unclear (foreign money, NA)."""
    t = (text or "").replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(lakh|lac|lpa|l\.p\.a|l\b)", t, re.I)
    if m:
        return round(float(m.group(1)) * 100000)
    m = re.search(r"(?:₹|rs\.?|inr)?\s*(\d{5,8})(?!\d)", t, re.I)
    if m and not re.search(r"dirham|usd|\$|€|£", t, re.I):
        return int(m.group(1))
    return None


def wbjeeb_profile(text):
    """WBJEEB 'Institute profile at a glance' PDF (as text): branches with intake, fees per semester, placement per year.
    The institute supplies the data; WBJEEB does not verify it. The admission contact person is not kept."""
    lines = text.splitlines()
    d = {"kind": "wbjeeb-profile", "name": None, "website": None, "university": None, "branches": [], "fees_sem_rs": [], "placement": []}
    for i, l in enumerate(lines):
        if re.search(r"Basic detail", l):
            d["name"] = next((x.strip() for x in lines[i + 1:i + 4] if x.strip()), None)
        m = re.match(r"\s*Website\s{2,}(\S+)", l)
        if m:
            d["website"] = m.group(1)
        m = re.match(r"\s*Institute under\s{2,}(.+)", l)
        if m:
            d["university"] = m.group(1).strip(" ,")
    sec = lambda start, stop: re.search(rf"{start}(.*?)(?:{stop})", text, re.S | re.I)
    s = sec(r"Academic detail", r"\n\s*\d\.\s+\w+[^\n]*:")
    for m in re.finditer(r"^\s*\d+\.\s+(.+?)\s{2,}(\d+)\s+(\d+)?", s.group(1) if s else "", re.M):
        d["branches"].append({"branch": m.group(1).strip(), "intake": int(m.group(2)), "faculty": int(m.group(3)) if m.group(3) else None})
    s = sec(r"Fees structure", r"Placement record")
    if s:
        nums = [n for row in s.group(1).splitlines() if not re.search(r"sem|year", row, re.I)
                for n in re.findall(r"\d[\d,]{2,}", row)]
        d["fees_sem_rs"] = [int(n.replace(",", "")) for n in nums]
    s = sec(r"Placement record:?", r"\n\s*\d\.\s+Highlights|\Z")
    if s:
        d["placement_note"] = s.group(1).splitlines()[0].strip() or None
        for row in s.group(1).splitlines():
            m = re.match(r"\s*((?:19|20)\d\d(?:\s*-\s*\d{2,4})?)\s{2,}(.+)", row)
            if not m:
                continue
            cells = re.split(r"\s{2,}", m.group(2).strip())
            pct = re.match(r"(\d+(?:\.\d+)?)\s*%?$", cells[0]) if cells else None
            rest = cells[1:] if pct else cells
            if len(rest) == 1 and re.search(r"\d", rest[0]):   # two values with one space between them
                rest = re.split(r"(?<=[^\d.,\s])\s+(?=(?:₹|Rs\.?|INR)?\s*\d)", rest[0], maxsplit=1)
            d["placement"].append({"year": m.group(1).replace(" ", ""), "placed_pct": float(pct.group(1)) if pct else None,
                                   "max_ctc_text": rest[0] if len(rest) > 0 else None, "max_ctc_rs": money_rs(rest[0]) if rest else None,
                                   "avg_ctc_text": rest[1] if len(rest) > 1 else None, "avg_ctc_rs": money_rs(rest[1]) if len(rest) > 1 else None})
    return d


def makaut_placement(text, year):
    """MAKAUT campus placement list (one row per student). Only counts per course and per company are kept, never names.
    A cell that wraps puts its first lines above the numbered row, so the columns are read by their position."""
    rows, pending, cols = [], [], None
    for line in text.splitlines():
        m = re.match(r"\s*\d+\s{2,}\S.*?\s{2,}(\S.*?)\s{2,}(\S.*)$", line)
        if m:
            cols = cols or (m.start(1), m.start(2))
            cut = lambda l: (l[cols[0] - 2:cols[1] - 2].strip(), l[cols[1] - 2:].strip())
            course = " ".join([cut(x)[0] for x in pending] + [m.group(1).strip()]).strip()
            comp = " ".join([cut(x)[1] for x in pending] + [m.group(2).strip()]).strip()
            rows.append((re.sub(r"\s+", " ", course), re.sub(r"\s+", " ", comp)))
            pending = []
        elif line.strip() and not re.search(r"Placement Details|Student Name|Name of the|^\s*company\s*$", line, re.I):
            pending.append(line)
        else:
            pending = [] if not line.strip() else pending
    courses, companies = {}, {}
    for course, comp in rows:
        courses[course] = courses.get(course, 0) + 1
        for c in re.split(r"\s*\d\)\s*", comp):
            c = c.strip(" ,")
            if c:
                companies[c] = companies.get(c, 0) + 1
    return {"kind": "makaut-placement", "year": year, "students_placed": len(rows), "by_course": courses, "by_company": companies}


def hstes(text, course, session):
    """Haryana HSTES 'Institute wise Placements': one row per institute and branch (government institutes report most)."""
    soup = BeautifulSoup(text, "html.parser")
    t = soup.find("table", id="ContentPlaceHolder1_GVPlacementSummary")
    out = []
    for tr in t.find_all("tr") if t else []:
        cells = [" ".join(td.get_text(" ", strip=True).split()) for td in tr.find_all("td", recursive=False)]
        if len(cells) != 9 or not cells[1]:   # the footer row is empty
            continue
        inst, branch = cells[1], cells[2]
        rid = f"hstes/{course}/{session}/" + hashlib.sha1(f"{inst}|{branch}".encode()).hexdigest()[:16]
        out.append((rid, {"kind": "hstes-placement", "course": course, "session": session, "institute": inst, "branch": branch,
                          **dict(zip(["intake", "appeared", "eligible", "placed", "self_employed", "higher_study"], map(_num, cells[3:])))}))
    return out


def _year_row(text, start):
    """After `start`, the first line with 2+ academic years (2020-21) and the next line with as many numbers -> {year: n}."""
    lines = text[start:start + 1500].splitlines()
    for i, l in enumerate(lines):
        years = re.findall(r"\b(20\d\d-\d\d)\b", l)
        if len(years) >= 2:
            for nxt in lines[i + 1:i + 6]:
                nums = re.findall(r"(?<![\w.])(\d+(?:\.\d+)?)(?![\w.])", nxt)
                if len(nums) == len(years):
                    return {y: _num(n) for y, n in zip(years, nums)}
            return {}
    return {}


def naac_report(text):
    """NAAC Self Study Report (SSR, last five years) or AQAR (one year) as text -> placement and progression counts.
    Numbers only: the 'self-attested lists' of students inside these files are never read."""
    t = re.sub(r"[ \t]+", " ", text)
    head = re.search(r"(Self Study Report|Annual Quality Assurance Report) of (.+)", t)
    if head:
        kind = "naac-ssr" if head.group(1).startswith("Self") else "naac-aqar"
    elif re.search(r"YEARLY STATUS REPORT\s*-\s*20\d\d", t, re.I):
        kind = "naac-aqar"     # portal print without the running header
    else:
        return None
    d = {"kind": kind, "institution": head.group(2).strip() if head else None}
    # a count is a whole number not followed by ".1" (so "5.2.1.1 - ..." on the next line is not read as 5)
    grab = lambda rx: (lambda m: _num(m.group(1)) if m else None)(re.search(rx.replace("(\\d+)", "(\\d+)(?![\\d.])"), t, re.I | re.S))
    if d["kind"] == "naac-ssr":
        m = re.search(r"Number of outgoing students placed year\s*-?\s*wise", t, re.I)
        d["placed_by_year"] = _year_row(t, m.end()) if m else {}
        m = re.search(r"outgoing\s*/\s*final year students year-?\s*wise", t, re.I)
        d["outgoing_by_year"] = _year_row(t, m.end()) if m else {}
        m = re.search(r"5\.2\.3\.1 Number of students qualifying", t, re.I)
        d["qualified_exams_by_year"] = _year_row(t, m.end()) if m else {}
        d["placement_pct_avg"] = grab(r"Average percentage of placement of outgoing students[^\n]*\s+Response:\s*([\d.]+)")
        d["higher_education_last_batch"] = grab(r"Number of outgoing students? progressing to higher education\.?\s+Response:\s*(\d+)")
    else:
        y = re.search(r"YEARLY STATUS REPORT\s*-\s*(20\d\d-20\d\d)", t, re.I)
        d["year"] = y.group(1) if y else None
        # matched on the words, not the metric number: university AQARs number them differently (placement is 5.2.2 there).
        # AQARs before 2020-21 have per-company tables instead of counts: they give None here.
        d["placed"] = grab(r"Number of (?:outgoing students who got placement|placement of outgoing students) during the year\s+(\d+)")
        d["higher_education"] = grab(r"(?:Number of (?:outgoing )?students progressing to higher education(?: during the year)?|"
                                     r"Number of recently graduated students who have progressed to higher education\s*"
                                     r"\(previous graduating batch\) during the year)\s+(\d+)")
        d["qualified_exams"] = grab(r"Number of students (?:who qualified|qualifying) in state.{0,300}?during the year\s+(\d+)")
        d["outgoing"] = grab(r"2\.2\s+(\d+)\s+Number of outgoing\s*/\s*final year students")
    return d


SITE_TOPICS = [   # first match wins; checked on the link text and the URL
    ("aishe", r"\baishe\b.{0,40}(?:dcf|data[ _-]?capture|survey|form)|\bdcf\b"),
    ("naac", r"\bnaac\b|iqac|aqar|\bssr\b|self[ _-]?study|accreditation"),
    ("nirf", r"\bnirf\b"),
    ("disclosure", r"mandatory[ _-]?disclosure"),
    ("placement", r"placement|training (?:and|&) placement|\bt\s?&\s?p\b"),
    ("fee", r"\bfees?\b|fee[ _-]?structure"),
    ("admission", r"admission|prospectus"),
    ("contact", r"contact|reach us|how to reach|location"),
]


_GEO = [   # (pattern, lat group, lon group, how); a pin ("!3d..!4d") is more exact than the centre of an embedded map ("!2d..!3d")
    (r"!3d(-?\d{1,2}\.\d{4,})!4d(-?\d{2,3}\.\d{4,})", 1, 2, "map pin"),
    (r"!2d(-?\d{2,3}\.\d{4,})!3d(-?\d{1,2}\.\d{4,})", 2, 1, "map embed"),
    (r"[?&](?:q|ll|center|daddr|destination|query)=(-?\d{1,2}\.\d{4,})\s*(?:,|%2C)\s*(-?\d{2,3}\.\d{4,})", 1, 2, "map link"),
    (r"maps[^\"'\s<>]*?@(-?\d{1,2}\.\d{4,}),(-?\d{2,3}\.\d{4,})", 1, 2, "map link"),
    (r"\"latitude\"\s*:\s*\"?(-?\d{1,2}\.\d{4,})\"?\s*,\s*\"longitude\"\s*:\s*\"?(-?\d{2,3}\.\d{4,})", 1, 2, "schema.org"),
]


def dcf_geo(text):
    """AISHE Data Capture Format (the yearly return a college files, often posted on its site for NAAC) -> {"aishe_code", "lat",
    "lon", "year"} or None. The college types its own coordinates; the code in the form makes the join exact.
    Only these fields are read: the form also names officers with their phone numbers."""
    code = re.search(r"AISHE\s*Code\s*:?\s*([CUS]-\d{3,6})", text or "")
    lon = re.search(r"Longitude\s*\(in degree\)\s*:?\s*(\d{2,3}\.\d{3,})", text or "", re.I)
    lat = re.search(r"Latitude\s*\(in degree\)\s*:?\s*(\d{1,2}\.\d{3,})", text or "", re.I)
    if not (code and lon and lat) or not (6 < float(lat.group(1)) < 38 and 68 < float(lon.group(1)) < 98):
        return None
    year = re.search(r"Survey\s*Year\s*:?\s*(\d{4})", text)
    return {"aishe_code": code.group(1), "lat": float(lat.group(1)), "lon": float(lon.group(1)), "year": year and int(year.group(1))}


def site_geo(text):
    """A college's web page -> {"lat", "lon", "how"} from a Google Maps embed or link, or schema.org geo; None if there is none
    in India. The college's own map: usually the campus, sometimes the trust's office."""
    t = html.unescape(text or "")
    for rx, a, b, how in _GEO:
        for m in re.finditer(rx, t):
            lat, lon = float(m.group(a)), float(m.group(b))
            if 6 < lat < 38 and 68 < lon < 98:
                return {"lat": lat, "lon": lon, "how": how}
    return None


def _site_root(host):
    return (host or "").lower().removeprefix("www.")


def site_links(text, base_url):
    """A college's web page -> links on the same site about NAAC, NIRF, placements, fees or admission:
    [{"url", "text", "topic", "pdf"}], one per URL, in page order. Other sites (social media, the university) are left out."""
    from urllib.parse import urljoin, urlsplit
    root = _site_root(urlsplit(base_url).hostname)
    out, seen = [], set()
    for a in BeautifulSoup(text, "html.parser").find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        try:
            url = urljoin(base_url, href).split("#")[0]
            u = urlsplit(url)
            u.hostname   # raises on a bad bracketed host ("http://[contact-form-7 id=...]")
        except ValueError:
            continue
        host = _site_root(u.hostname)
        if u.scheme not in ("http", "https") or not host or not (host == root or host.endswith("." + root) or root.endswith("." + host)):
            continue
        label = re.sub(r"\s+", " ", a.get_text(" ") or a.get("title") or "").strip()[:80]
        hay = f"{label} {u.path} {u.query}".lower()
        topic = next((t for t, rx in SITE_TOPICS if re.search(rx, hay)), None)
        if topic and url not in seen:
            seen.add(url)
            out.append({"url": url, "text": label, "topic": topic, "pdf": u.path.lower().endswith(".pdf")})
    return out


_PCI_COURSE = re.compile(r"admissions?\s+(?:u/s 12 of the Pharmacy Act\s+)?for\s+(.{2,40}?)\s+course", re.I)
_PCI_HEAD = re.compile(r"^(B\.? ?Pharm(?: \(Practice\))?|D\.? ?Pharm|M\.? ?Pharm(?: \([^)]{1,60}\))?|Pharm\.? ?D(?: \(PB\))?)(?!\w)", re.I)


def _pci_text(t):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(t or ""))).strip()


def pci(text, list_name):
    """PCI approved-institution list (JSON). One record per PCI code: an M.Pharm institution has one row per specialisation.
    Intake and approval years are only in the free-text decision; the text is kept as given."""
    out = {}
    for r in json.loads(text).get("data") or []:
        code = (r.get("naming_series") or "").strip()
        if not code:
            continue
        t = _pci_text(r.get("pci_decision"))
        m = _PCI_COURSE.search(t) or _PCI_HEAD.match(t)
        n = re.search(r"(\d+)\s*admissions?", t, re.I)
        dec = {"text": t, "course": m.group(1) if m else None, "intake": int(n.group(1)) if n else None,
               "sessions": sorted(set(re.findall(r"\b(20\d\d-20\d\d)\b", t)))}
        rec = out.setdefault(code, {"kind": "pci", "list": list_name, "pci_code": code, "decisions": [],
                                    **{k: (v or "").strip() for k, v in r.items() if k not in ("naming_series", "pci_decision")}})
        rec["decisions"].append(dec)
    return [(f"{list_name}/{c}", d) for c, d in out.items()]


_MCC_LOST = re.compile(r"not reported|surrender|not allotted|^-$", re.I)


def mcc_rows(text):
    """MCC NEET-UG allotment result (layout text): one dict per candidate row, rank and seats only.
    The roll number column is read past and never returned (lab rule 3). Rows that do not fit the header's columns are counted in bad."""
    head = re.search(r"^.*\bRank\b.*\bCourse\b.*$", text, re.M)
    if not head:
        return [], 0
    h = text[head.start():head.start() + 1200]
    sno, roll = int(bool(re.search(r"S\.?\s?No", h))), int("Roll" in h)
    k, opt = head.group(0).count("Course"), int("option" in h.lower())
    want = sno + 1 + roll + 4 * (k - 1) + 6 + opt
    rows, bad, cur = [], 0, None
    for line in text.splitlines():
        toks = [(m.start(), m.group(0)) for m in re.finditer(r"\S+(?: \S+)*", line)]
        if len(toks) > want:        # names with a double space inside ("LOKMANYA TILAK  MUNICIPAL"): cells are 3+ spaces apart
            wide = [(m.start(), m.group(0)) for m in re.finditer(r"\S+(?: {1,2}\S+)*", line)]
            toks = wide if len(wide) == want else toks
        if len(toks) > 2 and re.fullmatch(r"\d+(\.\d+)?", toks[0][1]) and (not sno or len(toks) > 1 and re.fullmatch(r"\d+(\.\d+)?", toks[1][1])):
            if len(toks) == want:
                cur = {"cols": [[t] for _, t in toks], "mid": [s + len(t) / 2 for s, t in toks]}
                rows.append(cur)
                continue
            bad, cur = bad + 1, None
            continue
        if cur is None or not toks or "Page No" in line or re.search(r"\bRank\b|Seats Allotment|Round 1\s", line):
            if toks and ("Page No" in line or "Seats Allotment" in line):
                cur = None          # a page break ends the row; its wrapped text does not cross pages
            continue
        for s, t in toks:           # wrapped text goes to the column whose centre is nearest
            i = min(range(len(cur["mid"])), key=lambda j: abs(cur["mid"][j] - (s + len(t) / 2)))
            cur["cols"][i].append(t)
    out = []
    for r in rows:
        rank = float(r["cols"][sno][0])      # MCC gives late-added candidates ranks like 13767.5
        rank = int(rank) if rank.is_integer() else rank
        c = [" ".join(x) for x in r["cols"]][sno + 1 + roll:]
        blocks = [dict(zip(("quota", "institute", "course", "remark"), c[4 * j:4 * j + 4])) for j in range(k - 1)]
        f = c[4 * (k - 1):]
        blocks.append({"quota": f[0], "institute": f[1], "course": f[2], "category": f[3], "candidate_category": f[4], "remark": f[-1]})
        out.append({"rank": rank, "blocks": blocks})
    return out, bad


_MCC_QUOTA = ["All India", "Open Seat Quota", "Deemed/Paid Seats Quota", "Delhi University Quota", "IP University Quota",
              "Non-Resident Indian", "Employees State Insurance Scheme(ESI)", "Employees State Insurance Scheme Nursing Quota (ESI-IP Quota Nursing)",
              "B.Sc Nursing All India", "B.Sc Nursing Delhi NCR", "B.Sc Nursing Delhi NCR CW Quota", "B.Sc Nursing IP CW Quota",
              "Jain Minority Quota", "Muslim Minority Quota", "Muslim Quota", "Muslim OBC Quota", "Muslim ST Quota", "Muslim Women Quota",
              "Aligarh Muslim University (AMU) Quota", "Non-Resident Indian(AMU)Quota", "(AMU) Self finance All India", "(AMU)Self finance internal",
              "Internal -Puducherry UT Domicile", "Jamia Internal Quota", "Non-Resident Indian(Jamia)Quota", "Foreign Country Quota",
              "Delhi NCR Children/Widows of Personnel of the Armed Forces (CW) DU Quota",
              "Delhi NCR Children/Widows of Personnel of the Armed Forces (CW) IP Quota"]
_letters = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())   # wrapped cells split words ("Employee s"): compare letters only
_MCC_QKEY = sorted(((_letters(q), q) for q in _MCC_QUOTA), key=lambda x: -len(x[0]))


def mcc_seat(b):
    """(quota, institute key, course, category) of an allotment block, or None. Address text that wrapped into the quota cell is dropped."""
    cat = re.sub(r"\s+", " ", b.get("category", "")).strip()
    if not re.fullmatch(r"(Open|OBC|SC|ST|EWS)( PwD)?", cat):
        return None
    q = _letters(b["quota"])
    quota = next((name for k, name in _MCC_QKEY if q.startswith(k)), None)
    course = {"mbbs": "MBBS", "bds": "BDS"}.get(_letters(b["course"]), "B.Sc. Nursing" if "nursing" in _letters(b["course"]) else None)
    if not quota or not course:
        return None
    return quota, _letters(",".join(b["institute"].split(",")[:2])), course, cat


def mcc_closing(files):
    """Closing ranks per seat group from one year's main rounds. files: [(round_no, rows)] in round order, each round's own result file.
    Returns {round_no: {(quota, institute, course, category): [opening, closing, n]}}: round 1 from its own allotments,
    the last round from every seat held after it (a seat kept from an earlier round takes that round's name and category)."""
    seat, names = {}, {}            # (round, rank) -> seat of the round's new allotment; institute key -> its name forms
    for rnd, rows in files:
        for r in rows:
            b = r["blocks"][-1]
            k = mcc_seat(b) if b["institute"] != "-" else None
            if k:
                seat[(rnd, r["rank"])] = k
                names.setdefault(k[1], collections.Counter())[re.sub(r"\s*,\s*", ", ", b["institute"])] += 1
    last, out = files[-1][0], {}
    rounds = [rnd for rnd, _ in files]
    def add(rnd, s, rank):
        g = out.setdefault(rnd, {}).setdefault(s, [rank, rank, 0])
        g[0], g[1], g[2] = min(g[0], rank), max(g[1], rank), g[2] + 1
    for rank_round, s in seat.items():
        if rank_round[0] == rounds[0]:
            add(rounds[0], s, rank_round[1])
    for r in files[-1][1]:
        held = None
        for j, b in enumerate(r["blocks"]):
            if b["institute"] != "-" and not (j < len(r["blocks"]) - 1 and _MCC_LOST.search(b["remark"])):
                held = (rounds[j], r["rank"])   # the round blocks of the last file are rounds 1..last in order
        if held in seat:
            add(last, seat[held], r["rank"])
    return out, {k: c.most_common(1)[0][0] for k, c in names.items()}


_mht_code = lambda c: re.sub(r"^\d+", lambda m: m.group(0).zfill(10), c)   # choice codes: 2023 lists drop the leading zero


def mhtcet(text):
    """Maharashtra CET Cell engineering cut-off list (layout text) -> ([(choice_code, record)], bad).
    Each choice code (institute + course) has seat levels; each level has a Stage header of category codes (GOPENS, LOBCH, TFWS ...),
    then per stage a row of closing merit numbers and a row of closing percentiles in brackets. A category can be empty in a stage:
    each percentile goes to the header whose centre is nearest, and each merit number to the percentile under it. Rows that do not fit go to bad."""
    mid = lambda m: (m.start() + m.end()) / 2
    recs, bad, cur, inst, level, head, stage = {}, 0, None, None, None, None, None
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith(("Legends", "Maharashtra State Seats", "All India Seats", "Government of Maharashtra", "State Common Entrance")):
            continue
        if m := re.fullmatch(r"(\d{4,5}) - (.+)", s):
            inst = (m.group(1).zfill(5), re.sub(r"\s+", " ", m.group(2)))   # 2023 lists drop the leading zero
            continue
        if (m := re.fullmatch(r"(\d{9,10}[A-Z]?) - (.+)", s)) and inst:
            cur = recs.setdefault(_mht_code(m.group(1)), {"institute_code": inst[0], "institute": inst[1], "course": re.sub(r"\s+", " ", m.group(2)), "levels": []})
            level = head = None
            continue
        if cur is None:
            continue
        if m := re.match(r"Status:\s*(.*?)\s+Home University\s*:\s*(.*)", s):
            cur["status"], cur["home_university"] = m.group(1).strip(), m.group(2).strip()
        elif s.startswith("Stage"):
            head = [(mid(m), m.group(0)) for m in re.finditer(r"\S+", line)][1:]
            cur["levels"].append({"level": level or "", "stages": []})
        elif head and (m := re.fullmatch(r"([IVX]+[^\s]*)\s+([\d\s]+)", s)):
            stage = (m.group(1), m.group(2).split())
        elif head and stage and s.startswith("("):
            pct = [(mid(m), m.group(1)) for m in re.finditer(r"\(([\d.]+)\)", line)]
            cols = [min(range(len(head)), key=lambda j: abs(head[j][0] - x)) for x, _ in pct]
            if len(stage[1]) == len(pct) and len(set(cols)) == len(cols):
                cut = {head[j][1]: [int(n), float(p)] for j, n, (_, p) in zip(cols, stage[1], pct)}
                cur["levels"][-1]["stages"].append({"stage": stage[0], "cutoff": cut})
            else:
                bad += 1
            stage = None
        elif re.fullmatch(r"[A-Za-z][A-Za-z ]+", s):
            level, head = re.sub(r"\s+", " ", s), None
    return list(recs.items()), bad


def mhtcet_ai(text):
    """Maharashtra CET Cell all-India seat cut-offs (layout text): one row per choice code with the closing all-India merit number,
    its percentile and the exam it is from (JEE Main or MHT-CET, on the wrapped line). -> [(choice_code, record)]"""
    out, cur = [], None
    for line in text.splitlines():
        if m := re.match(r"\s*[\d,]+\s+(\d+)\s+\(([\d.]+)\)\s+(\d{9,10}[A-Z]?)\s+(\d{4,5}) - (.+?)\s{2,}", line):   # serial "2,003"
            cur = {"merit": int(m.group(1)), "percentile": float(m.group(2)), "institute_code": m.group(4).zfill(5),
                   "institute": re.sub(r"\s+", " ", m.group(5)), "exam": None}
            tail = re.split(r"\s{2,}", line.strip())
            cur["seat_type"] = tail[-1] if len(tail) > 1 else None
            out.append((_mht_code(m.group(3)), cur))
        elif cur and not cur["exam"] and (m := re.search(r"\b(JEE|MHT-?CET)\b", line)):
            cur["exam"] = "JEE Main" if m.group(1) == "JEE" else "MHT-CET"
    return out


def nic_orcr(text, year, board):
    """Opening / closing rank report of an NIC counselling site (admissions.nic.in/<board>/Applicant/report/orcrreport.aspx):
    one table with a header row (Round, Institute, Program, Stream, Seat Type, Quota, Category, Opening Rank, Closing Rank). -> [(id, record)]"""
    soup = BeautifulSoup(text, "html.parser")
    head, out = None, []
    norm = lambda c: re.sub(r"[^a-z]", "_", c.lower()).strip("_")
    for tr in soup.find_all("tr"):
        cells = [" ".join(html.unescape(td.get_text(" ", strip=True)).split()) for td in tr.find_all(["td", "th"], recursive=False)]
        if "Closing Rank" in cells and "Institute" in cells:
            head = [norm(c) for c in cells]
            continue
        if not head or len(cells) != len(head) or not re.fullmatch(r"\d+", cells[0] or ""):
            continue
        d = {k: v for k, v in zip(head, cells) if k not in ("sr_no", "s_no", "sno")}
        for k in ("opening_rank", "closing_rank"):   # round 2 of WBJEE 2026 writes "1657.0"
            if re.fullmatch(r"\d+(\.0+)?", d.get(k) or ""):
                d[k] = int(float(d[k]))
        rnd = re.sub(r"\D", "", d.get("round", "")) or "0"
        key = "|".join(d.get(k, "") for k in ("institute", "program", "stream", "seat_type", "quota", "category"))
        out.append((f"{board}/{year}/r{rnd}/" + hashlib.sha1(key.encode()).hexdigest()[:16],
                    {"kind": "nic-orcr", "board": board, "year": year, **d}))
    return out
