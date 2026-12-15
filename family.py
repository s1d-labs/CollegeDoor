"""collegedoor: Indian colleges and universities from public government sources. See README.md and docs/SOURCE.md.

One project per site. Every project runs the `crawl` task; `payload.kind` picks the fetcher in crawl.py.
Speed for new projects (lab rule 4): max_workers 2, threads 1, delay_ms 2000.
"""
import json
from pathlib import Path

HERE = Path(__file__).parent
FAMILY = json.loads((HERE / "scrape.json").read_text())["family"]
SLOW = {"max_workers": 2, "threads": 1, "delay_ms": 2000}

AISHE_CODES = (HERE / "data" / "aishe-codes.txt").read_text().split()
BATCH = 250   # programme calls per item: about 10 minutes at 2 s each

NIRF_CATEGORIES = {   # from https://www.nirfindia.org/Rankings/<year>/Ranking.html (2017-2020: Ranking<year>.html)
    2017: "College Engineering Management Overall Pharmacy University",
    2018: "Architecture College Engineering Law Management Medical Overall Pharmacy University",
    2019: "Architecture College Engineering Law Management Medical Overall Pharmacy University",
    2020: "Architecture College Dental Engineering Law Management Medical Overall Pharmacy University",
    2021: "Architecture College Dental Engineering Law Management Medical Overall Pharmacy Research University",
    2022: "Architecture College Dental Engineering Law Management Medical Overall Pharmacy Research University",
    2023: "Agriculture Architecture College Dental Engineering Innovation Law Management Medical Overall Pharmacy Research University",
    2024: "Agriculture Architecture College Dental Engineering Innovation Law Management Medical OPENUNIVERSITY Overall Pharmacy "
          "Research SKILLUNIVERSITY STATEPUBLICUNIVERSITY University",
    2025: "Agriculture Architecture College Dental Engineering Innovation Law Management Medical OPENUNIVERSITY Overall Pharmacy "
          "Research SDGInstitutions SKILLUNIVERSITY STATEPUBLICUNIVERSITY University",
}

PROJECTS = [
    {
        "name": f"{FAMILY}-aishe", "title": "AISHE directory: colleges, universities, standalone institutions and their programmes",
        "target": "pdf.aishe.nic.in", "proxy": "IN", "probe": f"{FAMILY}:aishe",
        "unit_label": "list or batch", "record_label": "institution",
        "items": [{"key": f"list-{n}", "payload": {"kind": "aishe-list", "list": n, "expected": e}}
                  for n, e in [("colleges", 54560), ("universities", 1441), ("standalone", 17135)]]
        + [{"key": f"programs-{i // BATCH:04d}", "payload": {"kind": "aishe-programs", "codes": AISHE_CODES[i:i + BATCH],
                                                            "expected": len(AISHE_CODES[i:i + BATCH])}}
           for i in range(0, len(AISHE_CODES), BATCH)],
    },
    {
        "name": f"{FAMILY}-nmc", "title": "NMC medical colleges: MBBS and PG seats",
        "target": "nmc.org.in", "proxy": "", "probe": f"{FAMILY}:nmc",
        "unit_label": "page", "record_label": "college course",
        "items": [{"key": "ug-1", "payload": {"kind": "nmc", "list": "ug", "page": 1, "per_page": 1000, "expected": 839}}]
        + [{"key": f"pg-{n}", "payload": {"kind": "nmc", "list": "pg", "page": n, "per_page": 2000, "expected": 2000}}
           for n in range(1, 7)],
    },
    {
        "name": f"{FAMILY}-nirf", "title": "NIRF rankings with each institution's data (placements, median salary, intake)",
        "target": "www.nirfindia.org", "proxy": "", "probe": None,   # nirfindia.org answers 403 to short User-Agents; a probe could hold the work
        "unit_label": "ranking page", "record_label": "ranked institution",
        "items": [{"key": f"{y}-{c}{suffix}", "payload": {"kind": kind, "year": y, "category": c, "expected": n}}
                  for y in sorted(NIRF_CATEGORIES, reverse=True) for c in NIRF_CATEGORIES[y].split()
                  for suffix, kind, n in [("", "nirf", 100), ("-bands", "nirf-bands", 100)]],
    },
    {
        "name": f"{FAMILY}-josaa", "title": "JoSAA opening and closing ranks per year and round",
        "target": "josaa.admissions.nic.in", "proxy": "IN", "probe": f"{FAMILY}:josaa",
        "unit_label": "round", "record_label": "rank row",
        # a round that the year does not have ends as done with 0 records
        "items": [{"key": f"{y}-r{r}", "payload": {"kind": "josaa", "year": y, "round": r, "expected": 11000}}
                  for y in range(2025, 2015, -1) for r in range(1, 8)],
    },
]

AICTE_IDS = (HERE / "data" / "aicte-ids-2025-2026.txt").read_text().split()   # from the 2025-2026 institute list
AICTE_YEARS = [f"{y}-{y + 1}" for y in range(2026, 2011, -1)]   # 2026-2027 back to 2012-2013 (years in the dashboard JS)
PROJECTS += [
    {
        "name": f"{FAMILY}-naac", "title": "NAAC: institutions with a valid accreditation (grade, CGPA, AISHE id)",
        "target": "naac.gov.in", "proxy": "IN", "probe": None,   # naac.gov.in does not send its intermediate certificate
        "unit_label": "file", "record_label": "accreditation",
        "items": [{"key": "valid-accreditations", "payload": {"kind": "naac", "expected": 8353}}],
    },
    {
        "name": f"{FAMILY}-ugc", "title": "UGC lists of universities and of colleges under 2(f) / 12B",
        "target": "www.ugc.gov.in", "proxy": "", "probe": f"{FAMILY}:ugc",
        "unit_label": "list", "record_label": "institution",
        "items": [{"key": "universities", "payload": {"kind": "ugc", "list": "universities", "expected": 1307}},
                  {"key": "colleges", "payload": {"kind": "ugc", "list": "colleges", "expected": 14996}}],
    },
    {
        "name": f"{FAMILY}-aicte", "title": "AICTE approved institutes per academic year",
        "target": "facilities.aicte-india.org", "proxy": "IN", "probe": f"{FAMILY}:aicte",
        "unit_label": "year", "record_label": "institute",
        "items": [{"key": y, "payload": {"kind": "aicte", "year": y, "expected": 13000}} for y in AICTE_YEARS]
        + [{"key": f"courses-2025-2026-{i // BATCH:03d}", "payload": {"kind": "aicte-courses", "year": "2025-2026",
            "ids": AICTE_IDS[i:i + BATCH], "expected": len(AICTE_IDS[i:i + BATCH])}} for i in range(0, len(AICTE_IDS), BATCH)],
    },
]

FRA_IDS = (HERE / "data" / "fra-ids.txt").read_text().split()   # from https://mahafra.org/api/institutes
FRA_YEARS = [f"{y}-{(y + 1) % 100:02d}" for y in range(2026, 2015, -1)]   # 2026-27 back to 2016-17 (the site's year list)
PROJECTS += [
    {
        "name": f"{FAMILY}-fees-mh", "title": "Maharashtra FRA: fees fixed per institute, stream and year",
        "target": "api.mahafraportal.org", "proxy": "", "probe": None,
        "unit_label": "batch", "record_label": "fee order",
        "items": [{"key": "institutes", "payload": {"kind": "fra", "list": "institutes", "expected": 3483}}]
        + [{"key": f"{y}-{i // BATCH:02d}", "payload": {"kind": "fra", "year": y, "ids": FRA_IDS[i:i + BATCH], "expected": 0}}
           for y in FRA_YEARS for i in range(0, len(FRA_IDS), BATCH)],
    },
    {
        "name": f"{FAMILY}-fees-gj", "title": "Gujarat FRC (technical): fees per institute, programme and year",
        "target": "frctech.gujarat.gov.in", "proxy": "IN", "probe": None,
        "unit_label": "fee block", "record_label": "fee row",
        "items": [{"key": "block-current", "payload": {"kind": "gujarat-frc", "current": "1", "expected": 769}},
                  {"key": "block-next", "payload": {"kind": "gujarat-frc", "current": "0", "expected": 626}}],
    },
]

# Placement figures that NIRF does not cover: WBJEEB institute profiles (West Bengal) and MAKAUT's own yearly list.
PROJECTS += [
    {
        "name": f"{FAMILY}-placements", "title": "Placement figures from state boards and universities (WBJEEB, MAKAUT, Haryana HSTES)",
        "target": "wbjeeb.in", "proxy": "IN", "probe": None,
        "unit_label": "source file", "record_label": "placement record",
        "items": [{"key": "wbjeeb-profiles", "payload": {"kind": "wbjeeb", "expected": 133}}]
                 + [{"key": f"makaut-20{y}", "payload": {"kind": "makaut-placement", "year": 2000 + y, "expected": 1}} for y in range(19, 27)]
                 + [{"key": f"hstes-{c}", "payload": {"kind": "hstes", "course": c, "course_name": n, "expected": 300}}
                    for c, n in (("1", "Diploma Engg."), ("3", "Diploma Pharmacy"), ("4", "B.E./B.Tech"), ("6", "B.Pharmacy"))],
    },
]

# College websites: NAAC reports (SSR, AQAR) and NIRF data PDFs that colleges post, plus their placement and fee page links.
# One item per distinct website in AISHE (data/college-sites.tsv: aishe code, website; colleges that share a site get one item,
# and site/build.py joins the result to every college with that site). Pilot of 5 passed on 2026-12-13; all seeded.
SITES = [line.split("\t") for line in (HERE / "data" / "college-sites.tsv").read_text().splitlines()]
PROJECTS += [
    {
        "name": f"{FAMILY}-sites", "title": "College websites: NAAC reports (SSR, AQAR), NIRF data, placement and fee pages",
        "target": "college-websites", "proxy": "", "probe": None,   # thousands of hosts; one label so the hub caps the workers
        "unit_label": "college", "record_label": "site or report",
        "items": [{"key": c, "payload": {"kind": "college-site", "aishe_code": c, "url": u, "expected": 2}} for c, u in SITES]
        # sites crawled before 2026-12-14, when the crawl began to read campus maps: one more pass for the map only
        + [{"key": f"geo/{c}", "payload": {"kind": "site-geo", "aishe_code": c, "url": u, "expected": 1}}
           for c, u in (l.split("\t") for l in (HERE / "data" / "site-geo-redo.tsv").read_text().splitlines() if l)],
    },
]

# Placement pages on college websites: the placement links that collegedoor-sites found (data/placement-links.tsv: AISHE code,
# links as JSON), and the year lists and statistics those pages link to. Only counts and pay are kept (parse.placement_table).
PL_LINKS = [line.split("\t") for line in (HERE / "data" / "placement-links.tsv").read_text().splitlines() if line]
# data/redo.tsv (task, AISHE code, round): a college to fetch again after a parser fix. The extra item "<code>/redo<round>" stores
# its record under the same id, so the new record replaces the flawed one (the hub keeps no second copy).
REDO = [line.split("\t") for line in (HERE / "data" / "redo.tsv").read_text().splitlines() if line]


def web_items(kind, links):
    items = [{"key": c, "payload": {"kind": kind, "aishe_code": c, "links": json.loads(j), "expected": 1}} for c, j in links]
    by_code = {i["key"]: i for i in items}
    return items + [{**by_code[c], "key": f"{c}/redo{n}", "payload": {**by_code[c]["payload"], "redo": int(n)}}
                    for k, c, n in REDO if k == kind and c in by_code]


PROJECTS += [
    {
        "name": f"{FAMILY}-placement-web", "title": "Placement records on college websites: counts per year, company and course, and pay",
        "target": "college-placement-pages", "proxy": "", "probe": None,   # thousands of hosts; one label so the hub caps the workers
        "unit_label": "college", "record_label": "college",
        "items": web_items("placement-web", PL_LINKS),   # pilot of 5 passed on 2026-12-15 (5 done, 0 failed, no blocks); all seeded
    },
]

# Fee pages on college websites: the fee and mandatory disclosure links that collegedoor-sites found (data/fee-links.tsv), and
# the fee files those pages link to. Each table keeps its label column and its fee columns with their headers (parse.fee_table).
FEE_LINKS = [line.split("\t") for line in (HERE / "data" / "fee-links.tsv").read_text().splitlines() if line]
PROJECTS += [
    {
        "name": f"{FAMILY}-fee-web", "title": "Fees on college websites: fee per course and fee heads, as each college publishes them",
        "target": "college-fee-pages", "proxy": "", "probe": None,   # thousands of hosts; one label so the hub caps the workers
        "unit_label": "college", "record_label": "college",
        "items": web_items("fee-web", FEE_LINKS),   # pilot of 5 passed on 2026-12-16 (5 done, 0 failed, 9 requests, no blocks); all seeded
    },
]

PCI_LISTS = {   # list name -> page path; rows on 2026-12-13
    "degree": ("approved-degree-institutions-us-12", 2228), "diploma": ("approved-diploma-institutions-u-s-12", 5128),
    "pharm-d": ("approved-institutions-for-pharm-d", 458), "pharm-d-pb": ("approved-institutions-for-pharmd-post-baccalaureate", 194),
    "m-pharm": ("approved-institutions-for-m-pharm-courses", 1364), "degree-conduct": ("degree-institutions-only-for-conduct", 1289),
    "diploma-conduct": ("diploma-institutions-only-for-conduct", 2796), "bridge": ("approved-institutions-for-bridge-course", 28)}
PROJECTS += [
    {
        "name": f"{FAMILY}-pci", "title": "PCI: approved pharmacy institutions, courses, intake and approval years",
        "target": "www.pci.gov.in", "proxy": "IN", "probe": None,   # the hub probe gets 403; workers through the proxies get 200 (2026-12-14)
        "reset_failed": True,   # the first run (2026-12-13) was an older job that did not know kind "pci"; 8 small lists
        "unit_label": "list", "record_label": "institution",
        "items": [{"key": k, "payload": {"kind": "pci", "list": k, "path": path, "expected": n}} for k, (path, n) in PCI_LISTS.items()],
    },
]

MCC = "https://cdnbbsr.s3waas.gov.in/s3e0f7a4d0ef9b84b83b693bbf3feb8e6e/uploads/"
MCC_ROUNDS = {   # year -> final result PDFs of rounds 1-3 (mcc.nic.in archive-ug and current-events-ug, read 2026-12-14)
    2024: ["2024/08/2024082536.pdf", "2024/09/2024092017.pdf", "2024/10/FinalAllotmentStatusUG_R3_111024_Com_compressed.pdf"],
    2025: ["2025/08/20250813289226788.pdf", "2025/09/202509182057444522.pdf", "2025/10/202510231856675154.pdf"],
    2026: ["2026/08/20260824606525705.pdf", "2026/09/20260912351980769.pdf", "2026/10/202610011801857474.pdf"]}
PROJECTS += [
    {
        "name": f"{FAMILY}-mcc", "title": "MCC NEET-UG all-India counselling: opening and closing ranks per seat group (rounds 1 and 3)",
        "target": "cdnbbsr.s3waas.gov.in", "proxy": "IN", "probe": None,   # a PDF CDN: no page to check
        "reset_failed": True,   # the first claims (2026-12-14) came from a job with older code that did not know kind "mcc"
        "unit_label": "year", "record_label": "seat group",
        "items": [{"key": str(y), "payload": {"kind": "mcc", "year": y, "expected": 6000,
                                              "rounds": [{"round": i + 1, "url": MCC + u} for i, u in enumerate(us)]}} for y, us in MCC_ROUNDS.items()],
    },
]

MHT = {   # (year, CAP round, list) -> cut-off PDF; listed on fe2026.mahacet.org (read 2026-12-14). MH = Maharashtra and minority seats, AI = all-India seats
    **{(y, r, l): f"https://fe2026.mahacet.org/{y}/{y}ENGG_CAP{r}{'_AI' if l == 'AI' else ''}_CutOff.pdf"
       for y, n in ((2023, 3), (2024, 3), (2025, 4)) for r in range(1, n + 1) for l in ("MH", "AI")},
    **{(2026, r, l): f"https://cappublicdocs2026.blob.core.windows.net/documents/2026ENGG_CAP{r}_{l}_CutOff{'_V1' if (r, l) == (1, 'MH') else ''}.pdf"
       for r in range(1, 5) for l in ("MH", "AI")}}
PROJECTS += [
    {
        "name": f"{FAMILY}-mhtcet", "title": "Maharashtra CET Cell: engineering CAP round cut-offs per choice code, category and stage",
        "target": "fe2026.mahacet.org", "proxy": "IN", "probe": None,   # PDFs on the CET Cell site and its Azure file store
        "reset_failed": True,   # a runner job that started before this kind existed fails its items with "unknown kind"
        "unit_label": "cut-off list", "record_label": "choice code",
        "items": [{"key": f"{y}-cap{r}-{l.lower()}", "payload": {"kind": "mhtcet", "year": y, "round": r, "list": l, "url": u,
                                                                  "expected": 2000 if l == "MH" else 1500}} for (y, r, l), u in MHT.items()],
    },
]

# State counselling cut-off PDFs (links read from each board's page on 2026-12-14). round = order inside the year;
# stage = the board's own name of it. Only the main rounds feed the predictor; stray / special rounds are kept as records.
KEA = "https://cetonline.karnataka.gov.in/keawebentry456/ugcet{y}/PROF_CODE_E_{l}_{d}english.pdf"   # l: R = general, H = Hyderabad-Karnataka
CEE = "https://cee.kerala.gov.in/keam{y}/list/lastrank/{f}"
ACPC = "https://acpc.gujarat.gov.in/assets/uploads/media-uploader/"
BCECE = "https://bceceboard.bihar.gov.in/pdf_Web/"
STATE_PDFS = {
    # final allotment lists only: the mock and provisional lists (2025 R2, 01082025; 2026 06072026, 13072026) are left out, and the
    # 2026 third round list (04092026, provisional) answered HTTP 404 on 2026-12-14
    "kcet": [{"fmt": "kcet", "year": y, "round": r, "stage": f"Round {r}", "list": l, "url": KEA.format(y=y, l=l, d=d)}
             for y, ds in ((2025, ("R1", "30082025", "11092025")), (2026, ("15072026", "17082026")))
             for r, d in enumerate(ds, 1) for l in ("R", "H")],
    "keam": [{"fmt": "keam", "year": y, "round": r, "stage": st, "stream": m, "url": CEE.format(y=y, f=f)} for y, r, st, m, f in (
        (2025, 1, "Phase 1", "engg", "p1_last_rank_final.pdf"), (2025, 2, "Phase 2", "engg", "last_rank_engg_p2_final.pdf"),
        (2025, 1, "Phase 1", "med", "mbbs_lrank_final.pdf"), (2025, 2, "Phase 2", "med", "mbbs_lrank_p2_final.pdf"),
        (2025, 3, "Phase 3", "med", "mbbs_lrank_p3_final2.pdf"),
        (2026, 1, "Phase 1", "engg", "lastrank_p1.pdf"), (2026, 2, "Phase 2", "engg", "lastrank_engg_p2.pdf"),
        (2026, 1, "Phase 1", "med", "lastrank_mmmd_p1.pdf"), (2026, 2, "Phase 2", "med", "lastrank_mmmd_p2.pdf"))],
    "gujarat": [{"fmt": "gj-engg", "board": "acpc", "year": y, "round": r, "stage": st, "url": ACPC + f} for y, r, st, f in (
        (2025, 3, "Round 3", "institute-wise-program-wise-last-rank1754053306.pdf"),
        (2026, 1, "Round 1", "rank-wise-first-round-20261782316385.pdf"),
        (2026, 2, "Round 2", "round-2-rank-wise-analysis1784033542.pdf"),
        (2026, 3, "Round 3", "rankwise-be-r31784963764.pdf"))] +
               [{"fmt": "gj-med", "board": "gjmed", "year": y, "round": r, "stage": st, "url": u} for y, r, st, u in (
        (2024, 9, "Compiled", "http://medadmgujarat.ncode.in/web/ug2024/Compiled_Closure_UG_2024-25.pdf"),
        (2025, 9, "Compiled", "http://medadmgujarat.ncode.in/web/ug2025/Compiled_Closure_UG_2025-26.pdf"))],
        # 2026 has only per-round "last merit" lists of state merit numbers (no NEET rank), so it is not read yet
    "bihar": [{"fmt": "bihar", "board": b, "year": 2026, "round": r, "stage": st, "url": BCECE + f} for b, r, st, f in (
        ("ugeac", 1, "Round 1", "UGEAC26_OCR_R1.pdf"), ("ugeac", 2, "Rounds 1-2", "UGEAC26_OCR_R2.pdf"),
        ("ugmac", 2, "Round 2", "UGMAC26_OCR_R2.pdf"), ("ugmac", 3, "Round 3", "UGMAC26_OCR_R3.pdf"),
        ("ugmac", 4, "Stray round", "UGMAC26_OCR_R4.pdf"), ("ugmac", 5, "Special stray round", "UGMAC26_OCR_R5.pdf"))],
}
for _st, (_title, _target) in {
        "kcet": ("Karnataka KEA UGCET: engineering cut-off ranks per college, course and category", "cetonline.karnataka.gov.in"),
        "keam": ("Kerala CEE KEAM: last ranks per course, college and category (engineering, MBBS / BDS)", "cee.kerala.gov.in"),
        "gujarat": ("Gujarat ACPC engineering last admitted ranks, and Gujarat UG medical last NEET ranks", "acpc.gujarat.gov.in"),
        "bihar": ("Bihar BCECEB UGEAC / UGMAC opening and closing ranks", "bceceboard.bihar.gov.in")}.items():
    PROJECTS.append({
        "name": f"{FAMILY}-{_st}", "title": _title, "target": _target, "proxy": "IN", "probe": None,   # PDF files; no page to check
        "reset_failed": True,   # a runner job that started before this kind existed fails its items with "unknown kind"
        "unit_label": "cut-off list", "record_label": "seat group",
        "items": [{"key": f"{it.get('board', _st)}-{it['year']}-r{it['round']}" + (f"-{it['list'].lower()}" if "list" in it else "")
                   + (f"-{it['stream']}" if "stream" in it else ""),
                   "payload": {"kind": "state-pdf", "board": _st, **it, "expected": 1000}} for it in STATE_PDFS[_st]],
    })

# MP DTE B.E. opening / closing ranks (dte.mponline.gov.in, Quick Links / Online Counselling / OPCL; all 15 files answered on 2026-12-14).
# RF = first round, FU = upgrade / TFW round, SR = second round, TR = qualifying-exam round. SL (internal branch change) files
# have another table (exam type and merit columns, change remarks) and are not read yet.
MP_DTE = "https://dte.mponline.gov.in/Quick%20Links/OnlineCounselling/{y}/OPCL/BE/BE_{t}_{y}.pdf"
MP_ROUNDS = (("RF", "First round"), ("FU", "Upgrade round"), ("SR", "Second round"), ("TR", "Qualifying-exam round"))
# Boards on the NIC counselling framework (admissions.nic.in getAgencyBoardInfo, read 2026-12-14): 2024-2026, without the school
# scheme (143), ITI (158) and JoSAA (106, project josaa). WBJEE (13411) is here since 2026-12-15 (it was project state-orcr).
NIC_BOARDS = json.loads((Path(__file__).resolve().parent / "nic_boards.json").read_text())
PROJECTS += [
    {
        "name": f"{FAMILY}-mp", "title": "Madhya Pradesh DTE B.E. counselling: opening and closing ranks per institute, branch and category",
        "target": "dte.mponline.gov.in", "proxy": "IN", "probe": None,   # PDF files; no page to check
        "unit_label": "cut-off list", "record_label": "seat group",
        "items": [{"key": f"mp-{y}-r{r}-{t.lower()}", "payload": {"kind": "state-pdf", "fmt": "mp-dte", "board": "mp", "year": y, "round": r,
                                                                 "stage": st, "url": MP_DTE.format(y=y, t=t), "expected": 1500}}
                  for y in (2024, 2025, 2026) for r, (t, st) in enumerate(MP_ROUNDS, 1)],
    },
    {
        "name": f"{FAMILY}-nic", "title": "Counselling boards on the NIC framework (CSAB, NCHM, NIFT, NIMCET, GGSIPU, UPTAC, JAC Chandigarh ...): opening and closing ranks",
        "target": "admissions.nic.in", "proxy": "IN", "probe": None,
        "unit_label": "board year", "record_label": "seat group",
        "items": [{"key": b, "payload": {"kind": "nic-json", "board": f"nic-{b[:-4]}", "board_id": b, "year": int("20" + b[-4:-2]),
                                         "name": n, "expected": 500}} for b, n in NIC_BOARDS.items()],
    },
]

# CLAT 2026 allotment lists 1-5 (clat2026.consortiumofnlus.ac.in/clat-2026/<first..fifth>-list.html, read 2026-12-14). The 2024 and
# 2025 lists did not answer. Only the cut-off rank table of each file is kept (the files list candidates by admit card number).
CLAT_FILES = json.loads((Path(__file__).resolve().parent / "clat_lists.json").read_text())
PROJECTS += [
    {
        "name": f"{FAMILY}-clat", "title": "CLAT 2026 allotment lists: seats, AIR cut-off and category rank cut-off per NLU, programme and reservation",
        "target": "s3.ap-south-1.amazonaws.com", "proxy": "", "probe": None,   # the consortium's file store answers from anywhere
        "unit_label": "list file", "record_label": "reservation",
        "items": [{"key": f.removesuffix(".pdf").replace("/", "-"), "payload": {"kind": "clat", "year": 2026, "list": int(f[4]), "file": f,
                                                                                 "expected": 15}} for f in CLAT_FILES],
    },
]

# IMU CET 2026 allotment lists (www.imu.edu.in/imunew/admissions-2026-27, read 2026-12-14). They name candidates: only counts and
# rank ranges are kept. Left out: the MBA list of 29.07.2026 (Google-form applicants, no CET rank) and the upgrade lists.
IMU_LISTS = [("UG", 1, "UG_FirstList_25062026"), ("UG", 1, "UG_SS_FirstList_25062026"), ("UG", 2, "UG_SecondList_13072026"),
             ("UG", 3, "UG_Thirdlist_20072026"), ("BBA", 1, "BBA_FirstList_06072026"), ("BBA", 2, "BBA_SecondList_14072026"),
             ("MBA", 1, "MBA_FirstList_25062026"), ("MBA", 2, "MBA_SecondList_13072026"), ("MBA", 3, "MBA_Thirdlist_23072026"),
             ("MTech", 1, "MTech_FirstList_25062026")]
PROJECTS += [
    {
        "name": f"{FAMILY}-imu", "title": "Indian Maritime University CET 2026 allotment lists: seats and CET rank range per programme, campus and category",
        "target": "www.imu.edu.in", "proxy": "IN", "probe": None,   # PDF files; the server leaves out its intermediate certificate (certs/)
        "unit_label": "allotment list", "record_label": "seat group",
        "items": [{"key": f.lower(), "payload": {"kind": "imu", "year": 2026, "level": lv, "round": r, "file": f"2026/{f}.pdf", "expected": 30}}
                  for lv, r, f in IMU_LISTS],
    },
]

# IPMAT cut-offs (read 2026-12-14): IIM Rohtak publishes a summary each year; IIM Indore an RTI summary (2026 found)
IPMAT = [("iim-rohtak", y, f"https://www.iimrohtak.ac.in/assets/images/IPMAT%20{y}%20Summary.pdf") for y in (2024, 2025, 2026)] + [
    ("iim-indore", 2026, "https://iimidr.ac.in/wp-content/uploads/2026/05/RTI-Information-2026-31.pdf")]
PROJECTS += [
    {
        "name": f"{FAMILY}-ipmat", "title": "IPMAT (IIM Indore, IIM Rohtak): cut-off marks and score ranges per category",
        "target": "www.iimrohtak.ac.in", "proxy": "IN", "probe": None,   # two institutes' file stores; one PDF each
        "unit_label": "summary", "record_label": "category",
        "items": [{"key": f"{i}-{y}", "payload": {"kind": "ipmat", "institute": i, "year": y, "url": u, "expected": 10}} for i, y, u in IPMAT],
    },
]

PROBES = [
    {"name": f"{FAMILY}:ugc", "url": "https://www.ugc.gov.in/", "expect": "University Grants Commission"},
    {"name": f"{FAMILY}:aicte", "url": "https://facilities.aicte-india.org/dashboard/pages/angulardashboard.php", "expect": "AICTE"},
    {"name": f"{FAMILY}:aishe", "url": "https://aishe.gov.in/", "expect": "AISHE"},   # the API host omits its intermediate cert
    {"name": f"{FAMILY}:nmc", "url": "https://nmc.org.in/", "expect": "National Medical Commission"},
    {"name": f"{FAMILY}:josaa", "url": "https://josaa.nic.in/", "expect": "JoSAA"},
]

# Pilot (lab step 5): seed a small part first, widen after the first pool runs look right. seed_queue keeps existing keys.
PILOT = {   # AISHE pilot (lists + 2 programme batches) passed on 2026-12-13: all batches seeded
         f"{FAMILY}-aicte": lambda i: not i["key"].startswith("courses-") or i["key"] in ("courses-2025-2026-000", "courses-2025-2026-001"),
         # fees-mh pilot (2 batches of 2024-25) passed on 2026-12-13: the three latest years are seeded, older years later
         f"{FAMILY}-fees-mh": lambda i: i["key"] == "institutes" or i["key"][:7] in ("2026-27", "2025-26", "2024-25"),
         }   # NIRF and JoSAA pilots (2025) passed on 2026-12-13: all years seeded
for _p in PROJECTS:
    if _p["name"] in PILOT:
        _p["items"] = [i for i in _p["items"] if PILOT[_p["name"]](i)]

# Monthly refresh: the setup workflow runs on the 1st of each month. Items that read a whole list get the month in their key,
# so the new key runs again; record ids do not change, so the records are updated in place. First refresh: 2027-01.
import datetime as _dt

_MONTH = _dt.date.today().strftime("%Y-%m")
_REFRESH = {f"{FAMILY}-aishe": lambda k: k.startswith("list-"), f"{FAMILY}-nmc": lambda k: True,
            f"{FAMILY}-naac": lambda k: True, f"{FAMILY}-ugc": lambda k: True, f"{FAMILY}-pci": lambda k: True, f"{FAMILY}-fees-gj": lambda k: True,
            f"{FAMILY}-placements": lambda k: k == "wbjeeb-profiles" or k.startswith("hstes-"),
            f"{FAMILY}-fees-mh": lambda k: k == "institutes", f"{FAMILY}-aicte": lambda k: k in ("2025-2026", "2026-2027")}
if _MONTH > "2026-12":
    for _p in PROJECTS:
        for _i in _p["items"]:
            if _REFRESH.get(_p["name"], lambda k: False)(_i["key"]):
                _i["key"] += f"-m{_MONTH}"
