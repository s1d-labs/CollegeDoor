"""Pure parsers for the collegedoor sources. Each returns a list of (record_id, data). Tested on saved pages in tests/."""
import collections
import itertools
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


# --- Placement pages on college websites: tables in many forms. Only counts and pay figures are kept, never names or roll numbers.
_PL_COLS = [   # (role, header pattern): the first match wins for one header cell
    ("name", r"name of (?:the )?(?:student|candidate)|(?:student|candidate)'?s? ?name|^name$"),
    ("roll", r"\broll\b|\breg(?:istration|\.)? ?no|\busn\b|enrol"),
    ("companies", r"(?:no\.?|number) of (?:companies|recruiters|organi[sz]ations|employers)|(?:companies|recruiters) visited"),
    ("company", r"company|organi[sz]ation|employer|recruiter|\bfirm\b|placed (?:in|at)"),
    ("highest", r"highest|\bmax(?:imum)?\b"),
    ("median", r"median"),
    ("average", r"average|\bavg\b|\bmean\b"),
    ("ctc", r"\bctc\b|package|salary|\blpa\b|remuneration|annual (?:pay|income)"),
    ("eligible", r"eligible|registered|appeared|opted|total (?:no\.? of )?students|strength|passed ?out|outgoing|intake"),
    ("offers", r"offers?\b"),
    ("placed", r"placed|selected|placements?\b|recruited"),
    ("year", r"\byear\b|batch|session|\ba\.? ?y\.?\b|passing"),
    ("course", r"course|branch|programme|program\b|department|\bdept|stream|discipline|^group$|degree|speciali[sz]"),
]
_PL_YEAR = re.compile(r"\b(20[0-2]\d)\s*(?:-|–|/|to)\s*(?:20)?(\d\d)\b|\b(20[0-2]\d)\b")
_PL_LINK = re.compile(r"record|statist|detail|report|summary|list|placed|data|20[12]\d", re.I)
_PL_SKIP = re.compile(r"polic|brochure|form\b|photo|gallery|\.(?:jpe?g|png|gif|webp|mp4|docx?)(?:$|\?)|mailto:|wp-admin", re.I)


def _pl_role(cell):
    c = " ".join(cell.lower().split())
    return next((r for r, rx in _PL_COLS if re.search(rx, c)), None) if 0 < len(c) <= 60 else None


def _pl_year(s):
    """'2023-24', '2023 - 2024', 'AY 2023/24' -> '2023-24'; a lone '2024' -> '2024'; else None."""
    for m in _PL_YEAR.finditer(s or ""):
        if m.group(1):
            a, b = int(m.group(1)), int(m.group(2))
            if b == (a + 1) % 100:
                return f"{a}-{b:02d}"
        elif 2005 <= int(m.group(3)) <= 2027:
            return m.group(3)
    return None


def _pl_int(cell):
    m = re.fullmatch(r"\s*(\d{1,5})\s*\+?\s*", (cell or "").replace(",", ""))
    return int(m.group(1)) if m else None


def _pl_lpa(cell, bare=False):
    """Pay in lakh rupees a year: '12 LPA', '3.5 Lakhs', '4,50,000', 'Rs 25000 per month', '1.2 Cr'. None if unclear.
    A bare small number ('4.5') counts only when the column header gives the unit (bare=True): in a shifted row it is a serial."""
    t = (cell or "").lower().replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)", t)
    if not m:
        return None
    v = float(m.group(1))
    if re.search(r"\bcr(?:ore)?s?\b", t):
        v *= 100
    elif v >= 10000:
        v = v * 12 / 1e5 if re.search(r"month|\bp\.?\s?m\b", t) else v / 1e5
    elif not (re.search(r"lpa|lakh|lac|\bl\b|p\.?\s?a\b", t) or bare):
        return None
    return round(v, 2) if 0.5 <= v <= 300 else None


def _pl_name(cell):
    c = " ".join((cell or "").split()).strip(" .,-:;")
    return c[:80] if c and not re.fullmatch(r"[\d\W]*", c) and c.lower() not in ("nil", "na", "n/a", "total") else None


def _pl_stats(vals):
    vals = sorted(v for v in vals if v is not None)
    if not vals:
        return None
    mid = lambda v: v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2
    # shortcut: a pay over 20x the list's median is a serial or a misread cell (7 lists on 2026-12-15, 22x-56x); a real one-off is lost too
    vals = [v for v in vals if v <= 20 * mid(vals)]
    n = len(vals)
    return {"n": n, "highest": vals[-1], "average": round(sum(vals) / n, 2), "median": round(mid(vals), 2)}


def _pl_top(counter, k=40):
    return dict(counter.most_common(k))


def placement_table(rows, context=""):
    """One table (list of rows of cell texts) -> a summary dict, or None when it is not a placement table.
    Shapes: 'students' (one row per placed student: counted, names dropped), 'companies' (company and number placed),
    'years' (one row per year), 'courses' (one row per course or branch)."""
    for h in range(min(3, len(rows))):
        roles = [_pl_role(c) for c in rows[h]]
        if sum(r is not None for r in roles) >= 2:
            break
    else:
        return None
    col = {}
    for i, r in enumerate(roles):
        col.setdefault(r, i)
    body = [r for r in rows[h + 1:] if any(c.strip() for c in r) and not re.match(r"\s*(?:grand )?total\b", " ".join(r[:2]), re.I)
            and sum(_pl_role(c) is not None for c in r) < 2]
    cell = lambda r, k: r[col[k]] if k in col and col[k] < len(r) else ""
    bare = {k: bool(re.search(r"lpa|lakh|lac|\bin l", rows[h][i].lower())) for k, i in col.items()}
    lpa = lambda r, k: _pl_lpa(cell(r, k), bare[k]) if k in col else None
    ctx_year = _pl_year(context)
    who = "name" in col or "roll" in col
    if who and ("company" in col or "ctc" in col):
        body = [r for r in body if _pl_name(cell(r, "company")) or lpa(r, "ctc") is not None]
        if len(body) < 3:
            return None
        out = {"shape": "students", "year": ctx_year, "placed": len(body),
               "by_company": _pl_top(collections.Counter(n for r in body if (n := _pl_name(cell(r, "company")))))}
        if "course" in col:
            out["by_course"] = _pl_top(collections.Counter(n for r in body if (n := _pl_name(cell(r, "course")))))
        if "year" in col:
            out["by_year"] = dict(collections.Counter(y for r in body if (y := _pl_year(cell(r, "year")))))
            out["year"] = out["year"] if len(out["by_year"]) <= 1 else None   # the years are in the rows
        if "ctc" in col:
            out["pay_lpa"] = _pl_stats([lpa(r, "ctc") for r in body])
        return out
    if who:
        return None   # a list of people with no employer or pay: staff, committee or alumni
    count = "placed" if "placed" in col else "offers" if "offers" in col else None
    if "company" in col and count:
        pairs = [(n, v) for r in body if (n := _pl_name(cell(r, "company"))) and (v := _pl_int(cell(r, count))) is not None]
        if len(pairs) < 2:
            return None
        by = collections.Counter()
        for n, v in pairs:
            by[n] += v
        out = {"shape": "companies", "year": ctx_year, count: sum(by.values()), "by_company": _pl_top(by)}
        if "ctc" in col:
            out["pay_lpa"] = _pl_stats([lpa(r, "ctc") for r in body])
        return out
    nums = [k for k in ("placed", "offers", "eligible", "companies") if k in col]
    pays = [k for k in ("highest", "average", "median") if k in col]
    key = "year" if "year" in col else "course" if "course" in col else None
    if not key or not (nums or pays):
        return None
    out_rows = []
    for r in body:
        label = _pl_year(cell(r, key)) if key == "year" else _pl_name(cell(r, key))
        vals = {k: _pl_int(cell(r, k)) for k in nums} | {f"{k}_lpa": lpa(r, k) for k in pays}
        vals = {k: v for k, v in vals.items() if v is not None}
        if label and vals:
            out_rows.append({key: label, **vals})
    if not out_rows:
        return None
    return {"shape": "years" if key == "year" else "courses", "year": ctx_year, "rows": out_rows[:60]}


def _cells(tr):
    return [" ".join(td.get_text(" ", strip=True).split()) for td in tr.find_all(["td", "th"], recursive=False)]


def placement_html(text, hint=""):
    """Placement tables on an HTML page: innermost tables only (layout tables wrap the content)."""
    soup = BeautifulSoup(text, "html.parser")
    out = []
    for t in soup.find_all("table"):
        if t.find("table"):
            continue
        rows = [_cells(tr) for tr in t.find_all("tr")]
        before = [e.get_text(" ", strip=True) for e in t.find_all_previous(["h1", "h2", "h3", "h4", "h5", "caption", "p", "strong"], limit=3)]
        cap = t.find("caption")
        found = placement_table(rows, " ".join([cap.get_text(" ", strip=True) if cap else ""] + before[::-1] + [hint]))
        if found:
            out.append(found)
    return out


def placement_pdf(text, hint=""):
    """Placement tables in PDF text (layout mode): a header line, then lines with the same number of columns."""
    out, rows, ctx = [], None, []
    for line in text.splitlines() + [""]:
        cells = [c for c in re.split(r"\s{2,}", line.strip()) if c]
        roles = [_pl_role(c) for c in cells]
        if sum(r is not None for r in roles) >= 2 and {"name", "company", "year", "placed", "course"} & set(roles):
            if rows and (found := placement_table(rows, " ".join(ctx[-3:] + [hint]))):
                out.append(found)
            rows = [cells]
            continue
        if rows is not None and cells and len(cells) == len(rows[0]):
            rows.append(cells)
        elif cells and len(cells) <= 2:
            ctx.append(" ".join(cells))
    if rows and (found := placement_table(rows, " ".join(ctx[-3:] + [hint]))):
        out.append(found)
    return out


def placement_links(text, base_url):
    """Links on a placement page to the records themselves (year lists, statistics, reports), not policies or photos."""
    return [l for l in site_links(text, base_url, [("placement", r"placement|placed|recruit|campus (?:drive|selection|interview)")])
            if _PL_LINK.search(f"{l['text']} {l['url']}") and not _PL_SKIP.search(l["url"])]


_FEE_WORD = re.compile(r"fee|tuition|amount|charges?\b|₹|\brs\.?\b|\binr\b|per (?:annum|year|sem)", re.I)
_FEE_NOT = re.compile(r"collected|income|expend|salar|pay scale|\bcost\b|in lakhs", re.I)   # an institute's accounts, not student fees
_FEE_SKIP = re.compile(r"refund|pay(?:ment)?[ _-]?(?:online|gateway|link|portal)|online[ _-]?pay|pay[ _-]?fees?\b|polic|gallery|"
                       r"\.(?:jpe?g|png|gif|webp|mp4|docx?|xlsx?)(?:$|\?)|mailto:|wp-admin", re.I)
_FEE_LINK = re.compile(r"\bfees?\b|fees?[ _-]?(?:structure|chart|details?)|\bfra\b|tuition|20[12]\d", re.I)   # not 'feedback'


def _fee_rs(cell):
    """A fee in rupees: '₹3,000/-', 'Rs. 44,000', '2,97,730', '2.5 lakh', '95000'. None for a year, a percent, a serial or text.
    A number under 1,000 counts only with a rupee mark ('₹', 'Rs', 'INR', '/-'): small bare numbers are serials or counts."""
    t = re.sub(r"\b\d+\s*(?:st|nd|rd|th)\b", " ", (cell or "").lower())   # '1st Year' is not a fee
    if "%" in t or "$" in t:
        return None
    m = re.search(r"(\d[\d,]*(?:\.\d+)?)\s*(lakhs?|lacs?|l\b|cr(?:ores?)?\b)?", t.replace(" ,", ","))
    if not m:
        return None
    try:
        v = float(m.group(1).replace(",", ""))
    except ValueError:
        return None
    unit, mark = m.group(2) or "", bool(re.search(r"₹|\brs\.?|\binr\b|/-", t))
    if unit.startswith("l"):
        v *= 1e5
    elif unit.startswith("c"):
        v *= 1e7
    elif not mark and (v < 1000 or (1900 <= v <= 2035 and "," not in m.group(1))):
        return None
    return int(v) if 1 <= v <= 1e8 else None


def _heading_path(t):
    """The headings above a tag, from the top: 'School of Law > B.Com. LL.B.(H) > Annual Tuition Fee Schedule' (the nearest heading,
    then each higher-level heading before it). On a page with a table per programme, the programme is one of these."""
    out, level = [], 7
    for e in t.find_all_previous(["h1", "h2", "h3", "h4", "h5", "h6"], limit=15):
        if int(e.name[1]) < level:
            out.append(" ".join(e.get_text(" ", strip=True).split())[:80])
            level = int(e.name[1])
        if level <= 2:
            break
    return " > ".join(x for x in out[::-1] if x)


def fee_table(rows, context="", hint=""):
    """One HTML or PDF table -> a fee table: the first text column as the label (a course, or a fee head such as tuition) and
    every column that holds fees, with its header ('Semester Fee in INR', 'II Year', 'OBC/EWS (₹)'). None if it is not a fee table.
    The amounts are what the page says; a cell with several amounts ('1st Year - 75,000/- 2nd Year - 75,000/-') gives the first."""
    rows = [[c.strip() for c in r] for r in rows if any(c.strip() for c in r)]
    head = next((i for i, r in enumerate(rows[:4]) if len([c for c in r if c]) >= 2 and not any(_fee_rs(c) for c in r[1:])), None)
    if head is None or len(rows) - head < 2:
        return None
    hdr, body = rows[head], [r for r in rows[head + 1:] if len(r) == len(rows[head])]
    if not body or _FEE_NOT.search(" ".join(hdr)):
        return None
    serial = lambda c: re.fullmatch(r"[\divxlIVXL]{1,4}[.)]?|", c.strip()) is not None
    label = next((i for i in range(len(hdr)) if not all(serial(r[i]) for r in body) and not any(_fee_rs(r[i]) for r in body)), None)
    money = [i for i in range(len(hdr)) if i != label and sum(_fee_rs(r[i]) is not None for r in body) >= max(1, len(body) // 2)]
    if label is None or not money or label > money[0]:   # fees written inside a text column ('Tuition: ₹25,00,000') are not read
        return None
    out_rows = [{"label": r[label][:120], "rs": [_fee_rs(r[i]) for i in money]} for r in body
                if r[label] and not _FEE_NOT.search(r[label]) and any(_fee_rs(r[i]) for i in money)]
    if not out_rows or not (_FEE_WORD.search(" ".join(hdr)) or 2 * sum(bool(_FEE_WORD.search(r["label"])) for r in out_rows) >= len(out_rows)):
        return None   # the table itself says fee (header or most row labels), not only the page around it
    ctx = " ".join(" ".join(r) for r in rows[:head]) + " " + context   # hint (link text and URL): only for the year
    return {"label": hdr[label][:80] or None, "columns": [hdr[i][:80] for i in money], "rows": out_rows[:60],
            "year": _pl_year(" ".join(hdr) + " " + ctx) or _pl_year(hint), "context": " ".join(ctx.split())[:200] or None}


def fee_html(text, hint=""):
    """Fee tables on an HTML page: innermost tables only (layout tables wrap the content)."""
    soup = BeautifulSoup(text, "html.parser")
    out = []
    for t in soup.find_all("table"):
        if t.find("table"):
            continue
        rows = [_cells(tr) for tr in t.find_all("tr")]
        near = t.find_previous(["p", "strong", "b", "caption"])
        near = near.get_text(" ", strip=True) if near and len(near.get_text(strip=True)) < 100 else ""
        if found := fee_table(rows, f"{_heading_path(t)} {near}", hint):
            out.append(found)
    return out


def fee_pdf(text, hint=""):
    """Fee tables in PDF text (layout mode): a header line with 2+ columns, then lines with the same number of columns."""
    out, rows, ctx, gap = [], None, [], 0

    def flush():
        if rows and len(rows) > 1 and (found := fee_table(rows, " ".join(ctx[-3:]), hint)):
            out.append(found)
    for line in text.splitlines() + [""]:
        cells = [c for c in re.split(r"\s{2,}", line.strip()) if c]
        if rows is not None and cells and len(cells) == len(rows[0]) and any(_fee_rs(c) for c in cells[1:]):
            rows.append(cells)
            gap = 0
            continue
        if rows is not None and cells and len(cells) < len(rows[0]) and not any(_fee_rs(c) for c in cells) and gap < 3:
            gap += 1   # the second line of a wrapped label ('Fee/Continuation Fee')
            continue
        flush()
        gap = 0
        rows = None
        if len(cells) >= 2 and not any(_fee_rs(c) for c in cells[1:]):
            rows = [cells]
        elif cells:
            ctx.append(" ".join(cells))
    return out


def fee_links(text, base_url):
    """Links on a fee page to the fee files themselves (fee structure, FRA order, fee chart), not payment or refund pages."""
    return [l for l in site_links(text, base_url, [("fee", r"\bfees?\b|fees?[ _-]?(?:structure|chart|details?)|\bfra\b|tuition")])
            if _FEE_LINK.search(f"{l['text']} {l['url']}") and not _FEE_SKIP.search(f"{l['text']} {l['url']}")]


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


def site_links(text, base_url, topics=None):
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
        topic = next((t for t, rx in topics or SITE_TOPICS if re.search(rx, hay)), None)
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


def _round_label(text):
    m = re.search(r"(MOCK|FIRST|SECOND|THIRD|FOURTH|FIFTH|EXTENDED|SPECIAL|FINAL|[1-9](?:ST|ND|RD|TH))[A-Z ]{0,30}?ROUND|ROUND[- ]*([1-9IV]+)", text[:3000], re.I)
    return re.sub(r"\s+", " ", m.group(0)).upper() if m else ""


def _bbox_lines(bbox, dy=2.5):
    """`pdftotext -bbox` -> lines of words [(page, y, x0, x1, text)]; words of one page with about the same y make a line."""
    words = []
    for pg, page in enumerate(re.findall(r"<page[^>]*>(.*?)</page>", bbox, re.S)):
        for m in re.finditer(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="[\d.]+">(.*?)</word>', page):
            words.append((pg, float(m.group(2)), float(m.group(1)), float(m.group(3)), html.unescape(m.group(4))))
    lines = []
    for w in sorted(words):
        if lines and lines[-1][0][0] == w[0] and abs(lines[-1][0][1] - w[1]) < dy:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [sorted(l, key=lambda w: w[2]) for l in lines]


def kcet(bbox):
    """Karnataka KEA UGCET cut-off ranks from `pdftotext -bbox` (one <word> with its box per word). Per college: a header of category
    codes (1G, 2AG, GM, SCG ...), then one row per course with a rank or "--" per column. Course names and long ranks wrap inside their
    cells ("247848." over "5"), so cells are rebuilt by position: a value goes to the header whose centre is nearest, and the parts of
    one cell are joined top to bottom. -> (round label, seat type, [(college code, college, course, {category: rank})], rows that do not fit)"""
    lines = _bbox_lines(bbox)
    text = "\n".join(" ".join(w[4] for w in sorted(l, key=lambda w: w[2])) for l in lines)
    seat = re.search(r"Seat Type:\s*(.+?)(?: Cut-Off Ranks|$)", text, re.M)
    out, bad, college, head, rows = [], 0, None, None, []
    val = re.compile(r"\d+\.?\d*|\.\d+|--")
    def flush():
        nonlocal bad
        for r in rows:
            cells = {c: "".join(t for _, t in sorted(parts)) for c, parts in r["cells"].items()}
            try:
                ranks = {c: float(v) for c, v in cells.items() if v != "--"}
            except ValueError:
                bad += 1; continue
            if len(cells) < len(head) * 0.5:
                bad += 1; continue
            out.append((college[0], college[1], " ".join(r["name"]), ranks))
        rows.clear()
    for l in lines:
        l = sorted(l, key=lambda w: w[2])
        s = " ".join(w[4] for w in l)
        if m := re.match(r"College:\s*([A-Z]\d{3})\s+(.+)", s):
            if head: flush()
            college, head = (m.group(1), m.group(2)), None
        elif s.startswith("Course Name"):
            if head: flush()
            head = [((w[2] + w[3]) / 2, w[4]) for w in l[2:]]
        elif head and college and not re.search(r"Generated on|abbreviation|KARNATAKA EXAMINATIONS|Non-Interactive|CUT-OFF|Seat Type", s):
            left = [w for w in l if w[3] < head[0][0] - 15 and not val.fullmatch(w[4])]
            vals = [w for w in l if w[2] > head[0][0] - 25 and val.fullmatch(w[4])]
            if left and len(vals) >= len(head) * 0.5:
                rows.append({"name": [w[4] for w in left], "cells": {}})
            elif left and rows:
                rows[-1]["name"] += [w[4] for w in left]
            for w in vals:
                if rows:
                    c = min(head, key=lambda h: abs(h[0] - (w[2] + w[3]) / 2))[1]
                    rows[-1]["cells"].setdefault(c, []).append((w[1], w[4]))
    if head: flush()
    return _round_label(text), (seat.group(1).strip() if seat else ""), out, bad


def keam(text):
    """Kerala CEE KEAM last rank table (pdftotext -layout): per course, a header (Type, SM, EZ, MU, ..., Other Categories) and one row per
    college: a college code, the type, a last rank or "-" per column, then other categories ("FW:8302, SD:13549"). College names and other
    categories wrap above and below the row line, centred on it: a row takes as many wrapped lines below as it has above (one name line
    when its name is only below). -> (phase label, [records], bad)"""
    phase = re.search(r"(First|Second|Third|Fourth|Fifth|Final|Mop[- ]?up|Stray|Special)[A-Za-z ]*?(?:Phase|Round|Allotment)", text[:2000], re.I)
    skip = re.compile(r"COMMISSIONER FOR ENTRANCE|KEAM 20\d\d|^KEAM$|LAST RANK TABLE|Allotment$|^Page|^\d\d/\d\d/\d{4}\b")
    cat_re = re.compile(r"\b([A-Z]{2}):(\d+)")
    events, bad, course, head = [], 0, None, None   # ("row", rec, has name, has categories) / ("name", text) / ("other", text) / ("break",)
    for line in text.splitlines():
        t = line.strip()
        if not t or skip.search(t):
            continue
        if t.startswith("Name of College"):
            events.append(("break",))
            head = t.split()[t.split().index("Type") + 1:]
            head = head[:head.index("Other")] if "Other" in head else head
            continue
        m = re.match(r"([A-Z]{3,4})\s+(.*?)\s*\b([GSPCNA])\s+((?:(?:\d+|-)\s+){%d}(?:\d+|-))\s*(.*)$" % (len(head) - 1), t) if head else None
        if m and course:
            rec = {"course": course, "college_code": m.group(1), "college": m.group(2),
                   "type": m.group(3), "ranks": {c: int(v) for c, v in zip(head, m.group(4).split()) if v != "-"}}
            rec["ranks"].update((a, int(b)) for a, b in cat_re.findall(m.group(5)))
            events.append(("row", rec, bool(m.group(2)), bool(cat_re.search(m.group(5)))))
            continue
        if not line.startswith(" ") and not cat_re.search(t) and re.fullmatch(r"[A-Za-z][A-Za-z0-9.&(),/' -]+", t):
            events.append(("break",)); course, head = t, None   # a course heading starts at the left margin
            continue
        if re.match(r"[A-Z]{3,4}\s+.*\b[GSPCNA]\s+[\d-]", t):
            bad += 1; continue
        name = cat_re.sub("", t).strip(" ,")   # a name line can carry other categories at its right end
        if name:
            events.append(("name", name))
        if cat_re.search(t):
            events.append(("other", t))
    out, last, frags = [], None, {"name": [], "other": []}
    above = {}   # id(rec) -> {kind: lines taken from above}
    def settle(nxt):   # share the lines between `last` and `nxt` (None: a table break or the end)
        for kind, fs in frags.items():
            if last is None:
                k = 0
            elif nxt is None:
                k = len(fs)
            else:
                a, inline = above[id(last[1])][kind], last[2] if kind == "name" else last[3]
                k = min(len(fs), a or (0 if inline or kind == "other" else 1))
            if last is not None:
                last[1]["_below_" + kind] = fs[:k]
            if nxt is not None:
                above.setdefault(id(nxt[1]), {"name": 0, "other": 0})[kind] = len(fs) - k
                nxt[1]["_above_" + kind] = fs[k:]
            frags[kind] = []
    for e in events:
        if e[0] in ("name", "other"):
            frags[e[0]].append(e[1])
        elif e[0] == "break":
            settle(None); last = None
        else:
            settle(e); out.append(e[1]); last = e
    settle(None)
    for r in out:
        r["college"] = " ".join(r.pop("_above_name", []) + ([r["college"]] if r["college"] else []) + r.pop("_below_name", [])).strip()
        for t in r.pop("_above_other", []) + r.pop("_below_other", []):
            r["ranks"].update((a, int(b)) for a, b in cat_re.findall(t))
        if not r["college"]:
            bad += 1
    return (phase.group(0) if phase else ""), [r for r in out if r["college"]], bad

def _cx(w):
    return (w[2] + w[3]) / 2


def bihar(bbox):
    """BCECEB UGEAC / UGMAC opening and closing ranks from `pdftotext -bbox`. Header: INSTITUTE, BRANCH or COURSE, SEAT TYPE, CATEGORY,
    then rank columns ("UR OPENING RANK", "CAT CLOSING RANK", "NEET ..."). Numbers are right-aligned, so a value goes to the column whose
    right edge is nearest; empty cells stay empty. Long institute names wrap onto the line above the row.
    -> (title, [{institute, course, seat_type, category, ranks: {"ur_open": n, ...}}], bad)"""
    lines = _bbox_lines(bbox)
    title = next((" ".join(w[4] for w in l) for l in lines if any("RANK OF" in " ".join(x[4] for x in l) for _ in [0])), "")
    title = re.sub(r"\s*Page No:.*", "", title)
    out, bad, head, pend = [], 0, None, []
    for l in lines:
        t = [w[4] for w in l]
        if t and t[0] == "INSTITUTE" and "SEAT" in t:
            cols, x = [], {}
            for i, w in enumerate(l):
                if w[4] in ("BRANCH", "COURSE", "SEAT"):
                    x[w[4] if w[4] == "SEAT" else "course"] = w[2]
                if w[4].startswith("CATEGORY"):
                    x["cat"] = w[2]
                if w[4] == "OPENING" and "end" not in x:
                    x["end"] = w[2] - 10   # the category cell ends before the first rank column
                if w[4] == "RANK" and i >= 2:
                    pre = l[i - 2][4][len("CATEGORY"):] if l[i - 2][4].startswith("CATEGORY") else l[i - 2][4]
                    cols.append((w[3], f"{pre.lower()}_{ {'OPENING': 'open', 'CLOSING': 'close'}.get(l[i - 1][4], l[i - 1][4].lower())}"))
            head = (x, cols); pend = []
            continue
        if not head or re.match(r"(COMBINED|OPENING AND|Page)", " ".join(t)):
            continue
        x, cols = head
        seat = [w for w in l if abs(w[2] - x["SEAT"]) < 6 and w[4] in ("General", "Female")]
        name = [w[4] for w in l if w[2] < x["course"] - 4]
        if not seat:
            pend += name    # an institute name wrapped above its row
            continue
        # a long branch name can run on over the next columns: the category is the first short code inside the category cell
        # (left-aligned in some files, centred in others)
        cw = [w for w in l if x["cat"] - 5 <= w[2] < x["end"] and re.fullmatch(r"(E-)?[A-Z]{2,4}", w[4])][:1]
        cat = [w[4] for w in cw]
        course = [w[4] for w in l if x["course"] - 4 <= w[2] and w is not seat[0] and w not in cw and not re.fullmatch(r"\d+", w[4])]
        ranks = {}
        for w in l:
            if re.fullmatch(r"\d+", w[4]) and w[2] > x["cat"] + 20:
                ranks[min(cols, key=lambda c: abs(c[0] - w[3]))[1]] = int(w[4])
        if len(cat) != 1 or not ranks or not (pend or name):
            bad += 1; pend = []; continue
        out.append({"institute": " ".join(pend + name), "course": " ".join(course), "seat_type": seat[0][4], "category": cat[0],
                    "ranks": ranks})
        pend = []
    return title, out, bad


def gj_engg(bbox):
    """ACPC Gujarat degree engineering "Last Admitted Rank: Institute Wise - Program Wise" from `pdftotext -bbox`. One row per institute,
    program, category and board; the institute and program cells wrap above and below the row line, so each wrapped line goes to the
    nearest row on its page. -> (title, [{institute, course, category, exam (GUJCET or JEE), inst_type, rank}], bad)"""
    lines = _bbox_lines(bbox)
    title = " ".join(" ".join(w[4] for w in l) for l in lines[:3] if l[0][0] == 0)
    x, top = None, {}   # top: y of the header on each page; the title lines above it are not cells
    for l in lines:
        t = [w[4] for w in l]
        if "Course_name" in t and any(v.startswith("Cat") for v in t):   # Cat_Name, Cat_Code or Cat
            x = x or {("Cat_Name" if w[4].startswith("Cat") else w[4]): w[2] for w in l}
            top[l[0][0]] = l[0][1]
    if x is None:
        return title, [], 0
    # the program column starts where its text starts (the header word is centred over it): both name columns are left-aligned,
    # so the two most common word starts left of the categories are the two column edges
    starts = collections.Counter(round(w[2]) for l in lines if l[0][1] > top.get(l[0][0], -1) + 2 for w in l if w[2] < x["Cat_Name"] - 8)
    edges = sorted(v for v, _ in starts.most_common(2))
    x["Course_name"] = edges[1] if len(edges) == 2 else x["Course_name"]
    cats = {"GEN", "EWS", "SEBC", "SC", "ST", "TFWS", "OPEN", "ESM", "PH", "PWD"}
    rows, frags, bad = [], [], 0
    for l in lines:
        # the category cell is not always under its header: find it by the board word that follows it
        # the category is one word, or "<category> - PH" for persons with disability
        j = next((j for j, (a, b) in enumerate(zip(l, l[1:]), 1) if (a[4].upper() in cats or re.fullmatch(r"[A-Z]+-PH", a[4]))
                  and b[4] in ("GUJCET", "JEE")), None)
        i = j and (j - 3 if j >= 3 and l[j - 1][4] == "PH" and l[j - 2][4] == "-" and l[j - 3][4].upper() in cats else j - 1)
        right, left = (l[i:], l[:i]) if i is not None else ([w for w in l if w[2] >= x["Cat_Name"]], [w for w in l if w[2] < x["Cat_Name"]])
        if i is not None and re.fullmatch(r"\d+(\.\d+)?", right[-1][4]):
            rows.append({"page": l[0][0], "y": l[0][1], "inst": [], "course": [], "cat": re.sub(r"^OPEN\b", "GEN", " ".join(w[4] for w in l[i:j]).upper().replace("-PH", " - PH")),   # later rounds say OPEN
                         "mid": [w[4] for w in l[j:-1]], "rank": float(right[-1][4])})
        elif right and any(re.fullmatch(r"\d+\.\d\d", w[4]) for w in right):
            bad += 1
        if left and l[0][1] > top.get(l[0][0], -1) + 2:
            frags.append((l[0][0], l[0][1], left))
    # a cell is centred on its row line: a wrapped line below row A belongs to A only while it is no further below A than
    # A's own top line is above it; otherwise it starts the cell of the next row B
    for col in ("inst", "course"):
        reach = {}
        for pg, y, ws in frags:
            ws = [w for w in ws if (w[2] < x["Course_name"] - 8) == (col == "inst")]
            if not ws:
                continue
            a = [r for r in rows if r["page"] == pg and r["y"] <= y + 1]
            b = [r for r in rows if r["page"] == pg and r["y"] > y + 1]
            a, b = (a[-1] if a else None), (b[0] if b else None)
            r = a if a and (not b or y - a["y"] <= reach.get(id(a), 0) + 2) else b
            if r is None:
                continue
            reach[id(r)] = max(reach.get(id(r), 0), r["y"] - y)
            r[col].extend((y, w[2], w[4]) for w in ws)
    out = []
    for r in rows:
        mid = r["mid"]
        board = " ".join(m for m in mid if m in ("GUJCET", "JEE", "Based"))
        num = lambda m: re.fullmatch(r"\d+(\.\d+)?", m)
        typ = " ".join(m for m in mid if m not in ("GUJCET", "JEE", "Based") and not num(m))
        first = [float(m) for m in mid if num(m)]   # rounds 2 and 3 also give the first admitted rank
        inst = " ".join(t for *_, t in sorted(r["inst"]))
        course = " ".join(t for *_, t in sorted(r["course"]))
        if not inst or not course:
            bad += 1; continue
        out.append({"institute": inst, "course": course, "category": r["cat"], "exam": board.replace(" Based", ""),
                    "inst_type": typ, "rank": int(r["rank"]) if r["rank"] == int(r["rank"]) else r["rank"],
                    **({"first_rank": int(first[0]) if first[0] == int(first[0]) else first[0]} if first else {})})
    return title, out, bad


def gj_med(bbox):
    """Gujarat UG medical admission committee "Institutewise Last Rank" from `pdftotext -bbox`. Per institute and quota ("AMED - GQ"):
    groups OPEN, SC, ST, SEBC, EWS of NEET percentile, score, rank and merit numbers; a group with no admission shows 0 or 99999.
    A value goes to the nearest header column; the NEET rank columns belong to the nearest group label.
    -> (title, [{label, quota, institute, course, ranks: {group: neet rank}}], bad)"""
    lines = _bbox_lines(bbox)
    title = next((" ".join(w[4] for w in l) for l in lines if "Rank" in " ".join(w[4] for w in l) and "UG" in " ".join(w[4] for w in l)), "")
    out, bad, groups, cols, course, name_x = [], 0, [], [], "", 0
    for l in lines:
        t = [w[4] for w in l]
        if "OPEN" in t:
            groups = [(_cx(w), w[4]) for w in l]; cols = []; continue
        if any(v in t for v in ("Percentile", "Score", "Rank", "Merit")) and not re.search(r"\d\.\d", " ".join(t)):
            for w in l:
                if w[4] in ("Percentile", "Score", "Rank", "Merit") and not any(abs(c[0] - _cx(w)) < 8 for c in cols):
                    cols.append((_cx(w), w[4]))
            if "Inst.Name" in t:
                name_x = l[t.index("Inst.Name")][2]
            continue
        if len(l) == 1 and re.fullmatch(r"[A-Z]{4,}", t[0]):
            course = t[0]; continue
        m = re.match(r"([A-Z]+) - ([A-Z]+)$", " ".join(t[:3]))
        if not m or not cols:
            continue
        name = list(itertools.takewhile(lambda v: not re.fullmatch(r"\d+(\.\d+)?", v), t[3:]))
        ranks = {}
        for w in l[3 + len(name):]:
            if not re.fullmatch(r"\d+(\.\d+)?", w[4]):
                bad += 1; break
            c = min(cols, key=lambda c: abs(c[0] - _cx(w)))
            if c[1] == "Rank" and w[4] not in ("0", "99999"):
                g = min(groups, key=lambda g: abs(g[0] - c[0]))[1]
                ranks[{"SE": "SEBC", "EW": "EWS"}.get(g, g)] = int(float(w[4]))
        else:
            out.append({"label": m.group(1), "quota": m.group(2), "institute": " ".join(name), "course": course, "ranks": ranks})
    return title, out, bad


def mp_dte(bbox):
    """MP DTE opening and closing rank PDF (dte.mponline.gov.in .../OPCL/<course>/<course>_<round>_<year>.pdf) from `pdftotext -bbox`.
    One row per institute, branch, tuition fee waiver flag and allotted category ("UR/X/OP", "EWS", "FW/OP"): S.No, institute name,
    institute type, FW Y/N, branch, opening rank, closing rank, allotted category, total allotted. Long names wrap above and below the
    row line; a wrapped line goes to the row whose cell it centres on (as in gj_engg). -> (title, [records], bad)"""
    lines = _bbox_lines(bbox)
    title = " ".join(" ".join(w[4] for w in l) for l in lines[:6] if l[0][0] == 0 and re.search(r"ROUND|RANK|BACHELOR|MASTER", " ".join(w[4] for w in l)))
    if not any(w[4] == "FW" for l in lines for w in l):
        return title, [], 0
    ynx = collections.Counter(round(w[2]) for l in lines if re.fullmatch(r"\d+", l[0][4]) and l[0][2] < 65
                              for w in l[2:3] + l[3:] if w[4] in ("Y", "N") and w[2] > 200)
    if not ynx:
        return title, [], 0
    fwx = max(ynx, key=lambda x: sum(n for v, n in ynx.items() if abs(v - x) < 8))   # the FW column: where most Y / N stand
    fw = (0, 0, fwx)
    rows, bad, starts = [], 0, collections.Counter()
    for l in lines:
        j = next((i for i, w in enumerate(l) if w[4] in ("Y", "N") and abs(w[2] - fwx) < 10), None)
        if j and re.fullmatch(r"\d+", l[0][4]) and l[0][2] < 65:
            starts[round(l[j - 1][2])] += 1
            rows.append((l, j))
    tx = starts.most_common(1)[0][0] - 3 if starts else 0
    out, frags = [], []
    num = lambda v: re.fullmatch(r"\d+(\.\d+)?", v)
    for l, j in rows:
        rest = l[j + 1:]
        k = next((i for i, w in enumerate(rest) if re.fullmatch(r"\d+", w[4])), None)
        t = [w[4] for w in rest[k:]] if k is not None else []
        # after the branch: opening, closing, [opening and closing merit %], [eligible category], allotted category, [MP domicile], total
        if len(t) < 3 or not (t[0].isdigit() and t[1].isdigit()) or not t[-1].isdigit():
            bad += 1; continue
        mid = t[2:-1]
        merit = [v for v in mid if num(v)]
        dom = [v for v in mid if v in ("Y", "N", "AI", "MP")]   # MP domicile: Y / N, or AI (all India)
        cats = [v for v in mid if not num(v) and v not in ("Y", "N", "AI", "MP")]
        if len(merit) not in (0, 2) or len(cats) > 2 or len(dom) > 1 or mid[:len(merit)] != merit:   # 2026: some category cells are empty
            bad += 1; continue
        out.append({"page": l[0][0], "y": l[0][1], "sno": int(l[0][4]), "name": [(l[0][1], w[2], w[4]) for w in l[1:j] if w[2] < tx],
                    "inst_type": " ".join(w[4] for w in l[1:j] if w[2] >= tx), "fw": l[j][4], "br": [(l[0][1], w[2], w[4]) for w in rest[:k] if w[2] < 400],
                    **({"remark": " ".join(w[4] for w in rest[:k] if w[2] >= 400)} if any(w[2] >= 400 for w in rest[:k]) else {}),
                    "opening_rank": int(t[0]), "closing_rank": int(t[1]), "category": cats[-1] if cats else None, "cat": [], "allotted": int(t[-1]),
                    "cx": next((w[2] for w in rest[k:] if w[4] == cats[-1]), None) if cats else None,
                    **({"opening_merit": float(merit[0]), "closing_merit": float(merit[1])} if merit else {}),
                    **({"eligible_category": cats[0]} if len(cats) == 2 else {}), **({"mp_domicile": dom[0]} if dom else {})})
    row_ids = {id(l) for l, _ in rows}
    notes = {}   # page -> y of the first footnote ("* In UR category ..."): nothing below it is a cell
    for l in lines:
        if l[0][4].startswith("*"):
            notes.setdefault(l[0][0], l[0][1])
    lines = [l for l in lines if l[0][1] < notes.get(l[0][0], 1e9) and l[0][4] != "Page"]   # and the "Page 1 of 56" footers
    first = {}   # page -> y of its first row; the header words are those above the first row of the first page
    for l, _ in rows:
        first.setdefault(l[0][0], l[0][1])
    p0 = min(first) if first else 0
    hw = {w[4] for l in lines if l[0][0] == p0 and l[0][1] < first.get(p0, 0) - 12 for w in l}
    hb = {}   # page -> bottom of its header
    for l in lines:
        if l[0][1] < first.get(l[0][0], 0) and all(w[4] in hw for w in l):
            hb[l[0][0]] = max(hb.get(l[0][0], 0), l[0][1])
    for l in lines:   # wrapped lines of the name and branch cells, below the page header
        if id(l) not in row_ids and l[0][1] > hb.get(l[0][0], 0) + 1 and not re.search(r"\b\d{5,}\b", " ".join(w[4] for w in l)):
            frags.append((l[0][0], l[0][1], l))
    cx = collections.Counter(round(r["cx"]) for r in out if r["cx"]).most_common(1)
    cx = cx[0][0] if cx else 1e9   # the category column: a long category wraps too ("UR/X/OP (After" / "Conversion)")
    for col, inside in (("name", lambda w: 40 < w[2] < tx), ("br", lambda w: fw[2] + 8 < w[2] < 400), ("cat", lambda w: cx - 12 < w[2] < cx + 60)):
        reach = {}
        for pg, y, ws in frags:
            ws = [w for w in ws if inside(w)]
            if not ws:
                continue
            a = [r for r in out if r["page"] == pg and r["y"] <= y + 1]
            b = [r for r in out if r["page"] == pg and r["y"] > y + 1]
            a, b = (a[-1] if a else None), (b[0] if b else None)
            r = a if a and (not b or y - a["y"] <= reach.get(id(a), 0) + 2) else b
            if r is None:
                continue
            reach[id(r)] = max(reach.get(id(r), 0), r["y"] - y)
            r[col].extend((y, w[2], w[4]) for w in ws)
    for r in out:
        r["institute"] = " ".join(t for *_, t in sorted(r.pop("name")))
        r["branch"] = " ".join(t for *_, t in sorted(r.pop("br")))
        cat = " ".join(t for *_, t in sorted(r.pop("cat")))
        if r["category"] is None and cat:
            r["category"] = cat
        del r["cx"]
        del r["page"], r["y"]
        if not r["institute"]:
            bad += 1
    return title, [r for r in out if r["institute"]], bad


def nic_json(text):
    """admissions.nic.in getConfiguredORCRInfo answer: {"d": "<json>"} with CounsellingDetail (board name), ColumnDetails (field names)
    and CounsellingData (one dict per round, institute, program, quota, category ...). Ranks come as text: "53567.00" or "349586";
    ranks of a million and more can come as "1.07888e+006", which has lost its last digits: those get "rank_rounded".
    -> (board name, [row dicts with the source fields, opening_rank, closing_rank])"""
    raw = json.loads(text)["d"]
    if not raw:   # {"d": ""}: the board has not published opening / closing ranks
        return "", []
    d = json.loads(raw)
    name = (d.get("CounsellingDetail") or [{}])[0].get("boardName", "")
    out = []
    for r in d.get("CounsellingData") or []:
        row = {k: " ".join(str(v).split()) for k, v in r.items() if k not in ("OpeningRank", "ClosingRank")}
        for src, dst in (("OpeningRank", "opening_rank"), ("ClosingRank", "closing_rank")):
            v = str(r.get(src, "")).strip()
            try:
                f = float(v)
            except ValueError:
                row[dst] = None; continue
            row[dst] = int(f) if f == int(f) else f
            if "e" in v.lower():
                row["rank_rounded"] = True
        out.append(row)
    return name, out


def clat(text):
    """CLAT allotment list of one NLU (`pdftotext -layout`). Only the "Cut-Off Rank Table" at its end is read: per reservation the
    seats, the AIR cut-off and the category rank cut-off. The per-candidate rows above it (admit card numbers) are not read.
    "**" (a horizontal reservation met inside the vertical ones) becomes None. -> (title, institute, rows not read, [row dicts])"""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    title = next((l for l in lines if re.search(r"\bList\b.*CLAT", l)), "")
    inst = lines[lines.index(title) + 1] if title else ""
    out, bad, part, on = [], 0, "", False
    num = lambda v: None if not v or v.strip("*#-") == "" else int(v.strip("#"))
    for l in lines:
        if l.startswith("Cut-Off Rank Table"):
            on = True; continue
        if not on or l.startswith("Reservation"):
            continue
        if l.startswith(("Note", "General :", "Allotment has been")):
            on = False; continue
        if re.fullmatch(r"(Vertical|Horizontals?) Reservations?", l):
            part = "vertical" if l.startswith("V") else "horizontal"; continue
        # "-": no seat of the group was allotted; "#": a vertical seat allotted because of a horizontal condition
        m = re.fullmatch(r"(.+?)\s{2,}(\d+)(?:\s+(\d+#?|\*\*))?\s+(\d+#?|\*\*|-)", l)
        if m:
            out.append({"part": part, "reservation": m.group(1), "seats": int(m.group(2)), "air_cutoff": num(m.group(3)),
                        "category_rank_cutoff": num(m.group(4)), **({"by_horizontal": True} if "#" in l else {})})
        elif set(l) <= set("# "):   # a "#" on a line of its own: its row is not certain, so it is not used
            continue
        elif out and not re.search(r"\d{3}", l):   # the rest of a long reservation name
            out[-1]["reservation"] += ("" if out[-1]["reservation"].endswith("-") else " ") + l
        else:
            bad += 1
    for r in out:
        c = re.search(r"\(([^()]+)\)$", r["reservation"])
        r["code"] = c.group(1) if c else r["reservation"]
    return title, inst, bad, out


IMU_PROG = re.compile(r"(?!OBC-|SC-|ST-|EWS-)[A-Z]{2,}[A-Z0-9]*-[A-Z]{2,}|BBA ?\(.+?\) at [A-Za-z ]+")
IMU_CAT = re.compile(r"(UR|OBC|SC|ST|EWS)(-PWD|-PwD)?")


def imu(text):
    """IMU CET allotment list (`pdftotext -layout`): one line per candidate with CET rank, application number, name, category,
    allotted programme & campus, allotted category and choices; the column order differs between lists. Names and application
    numbers stay in this function: only counts and rank ranges leave it.
    -> (title, rows not read, [{programme, allotted_category, count, min_rank, max_rank}])"""
    lines = text.splitlines()
    title = next((l.strip() for l in lines if re.search(r"list", l, re.I)), "")
    rows, bad = [], 0
    for l in lines:
        m = re.match(r"\s*(?:\d+\s+)?(\d+)\s+IMU[0-9A-Z]{6,}\s+(.*)", l)
        if not m:
            continue
        cells = re.split(r"\s{2,}", m.group(2).strip())
        # the programme cell; in UG list 2 a special state seat shares it: "Jammu Kashmir BTME-KOL", "North Eastern StateBTME-KOL"
        hit = next(((i, h) for i, c in enumerate(cells) if (h := re.fullmatch(rf"(.*?[a-z ])?({IMU_PROG.pattern})", c))), None)
        if hit is None:
            bad += 1; continue
        p, h = hit
        cells[p] = h.group(2)
        state = (h.group(1) or "").strip()
        rows.append((int(m.group(1)), cells, p, "" if re.fullmatch(r"General(-EWS)?|OBC-NCL|SC|ST|EWS", state) else state))   # or the candidate's category
    # the allotted category stands after the programme (MBA, BBA lists) or before it (UG lists): most rows tell which
    after = sum(any(IMU_CAT.fullmatch(c) for c in cells[p + 1:p + 4]) for _, cells, p, _ in rows) > len(rows) / 2
    groups = {}
    for rank, cells, p, state in rows:
        near = cells[p + 1:p + 4] if after else cells[max(p - 2, 0):p][::-1]   # UG list 2 has a "special state" cell between
        cat = next((c for c in near if IMU_CAT.fullmatch(c)), None)
        if not after and cat is None and p:   # the candidate's and the allotted category can share a cell: "OBC-NCL OBC", "General-EWSEWS"
            t = re.search(r"(?:\s|-EWS)((UR|OBC|SC|ST|EWS)(-PWD|-PwD)?)$", cells[p - 1])
            cat = t and t.group(1)
        groups.setdefault((re.sub(r"\s+", " ", cells[p]), cat, state), []).append(rank)
    return title, bad, [{"programme": p, "allotted_category": c, **({"special_state": st} if st else {}), "count": len(a),
                         "min_rank": min(a), "max_rank": max(a)} for (p, c, st), a in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1] or "", kv[0][2]))]

def ipmat(text):
    """IPMAT cut-off summaries (`pdftotext -layout`): IIM Rohtak "SUMMARY OF IPM Aptitude Test" (minimum cut-off marks per category,
    with the female / male / total count meeting them) and IIM Indore "Summarised information under RTI" (sectional cut-off marks
    and the minimum and maximum aptitude test score per category). -> [row dicts, each with "table"]"""
    out, table = [], None
    cols = {"rohtak-cutoff": ("cutoff_marks", "female", "male", "total"),
            "indore-sectional": ("quant_sa_cutoff", "quant_mcq_cutoff", "verbal_cutoff", "female", "male", "total"),
            "indore-ats": ("count", "min_ats", "max_ats")}
    for l in text.splitlines():
        if re.search(r"Minimum Cut-off Marks and No\. of Applicants", l):
            table = "rohtak-cutoff"
        elif re.search(r"Minimum Cut-off marks in each section", l):
            table = "indore-sectional"
        elif re.search(r"Aptitude Test Score \(ATS\)\s*$", l):
            table = "indore-ats"
        elif table:
            m = re.fullmatch(r"\s*([A-Z][A-Za-z-]*(?: [A-Z][a-z]+)?)((?:\s+\d+(?:\.\d+)?)+)\s*", l)
            if not m:
                continue
            name, vals = m.group(1), m.group(2).split()
            if name in ("Total", "Grand Total") or len(vals) != len(cols[table]):
                if name in ("Total", "Grand Total"):
                    table = None
                continue
            out.append({"table": table, "category": name, **{k: float(v) if "." in v else int(v) for k, v in zip(cols[table], vals)}})
    return out
