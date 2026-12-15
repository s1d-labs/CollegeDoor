from pathlib import Path

import parse

PAGES = Path(__file__).parent / "pages"


def page(name):
    return (PAGES / name).read_text(encoding="utf-8")


def test_aishe_lists():
    rows = parse.aishe_list(page("aishe-colleges.json"), "colleges")
    assert [r for r, _ in rows] == ["C-59634", rows[1][0], rows[2][0]]
    assert rows[0][1]["universityId"] == "U-0509" and rows[0][1]["kind"] == "aishe-colleges"
    assert len(parse.aishe_list(page("aishe-universities.json"), "universities")) == 3


def test_aishe_programs():
    [(rid, d)] = parse.aishe_programs(page("aishe-programs-C-59634.json"), "C-59634")
    assert rid == "C-59634/programs" and d["n_programs"] == 3
    assert d["programs"][0]["programmeId"]["programme"] == "B.A.-Bachelor of Arts" and d["programs"][0]["intake"] == 153


def test_nmc_ug():
    rows = parse.nmc(page("nmc-ug.json"), "ug")
    assert rows[0][0] == "mbbs/AN/001/G/1" and rows[0][1]["approved_seat"] == 114


def test_nirf_ranking():
    rows = parse.nirf_ranking(page("nirf-2025-engineering.html"), 2025, "Engineering")
    rid, d = rows[0]
    assert rid == "2025/Engineering/IR-E-U-0456" and d["aishe_code"] == "U-0456"
    assert d["name"] == "Indian Institute of Technology Madras" and d["rank"] == "1" and d["score"] == 88.72
    assert d["scores"]["TLR (100)"] == 95.7 and d["pdf_url"].endswith("/IR-E-U-0456.pdf")
    assert len(rows) == 3


def test_nirf_pdf():
    d = parse.nirf_pdf(page("nirf-IR-E-U-0456.txt"))
    assert d["intake"]["UG [4 Years Program(s)]"]["2023-24"] == 961
    ug4 = d["placement"]["UG [4 Years Program(s)]"]
    assert ug4[0] == {"admission_year": "2018-19", "graduation_year": "2021-22", "intake": 488, "admitted": 414, "lateral": 0,
                      "graduating": 388, "placed": 297, "median_salary": 1700000, "median_salary_text": "1700000(Seventeen",
                      "higher_studies": 78}
    pg2 = d["placement"]["PG [2 Years Program(s)]"]   # no lateral-entry columns in PG tables
    assert pg2[2]["graduating"] == 471 and pg2[2]["placed"] == 448 and pg2[2]["median_salary"] == 1500000 and pg2[2]["lateral"] is None
    assert len(d["placement"]) == 4


def test_josaa():
    rows = parse.josaa(page("josaa-2025-r6.html"), 2025, 6)
    assert len(rows) == 3   # header row and the empty last row are skipped
    d = rows[0][1]
    assert d["institute"] == "Indian Institute of Technology Bhubaneswar" and d["opening_rank"] == "10922"
    assert rows[0][0] == parse.josaa(page("josaa-2025-r6.html"), 2025, 6)[0][0]


def test_naac():
    rows = parse.naac((PAGES / "naac-valid.xlsx").read_bytes(), "https://naac.gov.in/x.xlsx")
    rid, d = rows[0]
    assert rid == "APUNGN10054/U-0034" and d["aishe_code"] == "U-0034" and d["Current Grade"] == "A+"
    assert {d["kind"] for _, d in rows} == {"naac-universities", "naac-colleges", "naac-transition-autonomous-colleges"}
    assert len(rows) == 6 and len({r for r, _ in rows}) == 6


def test_ugc():
    [(rid, d), _] = parse.ugc_universities(page("ugc-universities.json"))
    assert rid == "university/1237" and d["status"] == "2(f)" and "user_password" not in d
    rows = parse.ugc_colleges(page("ugc-colleges.html"))
    assert len(rows) == 3 and rows[0][1]["District"] == "Palghar" and rows[0][1]["Status"] == "2(f)"
    assert rows[0][0] == parse.ugc_colleges(page("ugc-colleges.html"))[0][0]


def test_aicte():
    rows = parse.aicte_institutes(page("aicte-2025-2026.json"), "2025-2026")
    rid, d = rows[0]
    assert rid == "2025-2026/1-44639430272" and d["district"] == "NASHIK" and d["institution_type"] == "Private-Self Financing"


def test_aishe_programs_no_survey():
    text = '{"message":"No records match the given criteria, as the institute has not yet participated in any DCF survey.","status":417,"data":"uri=/x"}'
    [(rid, d)] = parse.aishe_programs(text, "C-2")
    assert rid == "C-2/programs" and d["n_programs"] == 0 and "DCF survey" in d["message"]


def test_nirf_pdf_2017():
    d = parse.nirf_pdf(page("nirf-2017-IR17-COLL-1-29115.txt"))
    assert d["placement"]["UG [3 Years]"] == [{"graduation_year": "2015-16", "placed": 122, "higher_studies": 839, "median_salary": 400000}]
    assert len(d["placement"]) == 3


def test_nirf_2017_ids_and_bands():
    assert parse._aishe_from_nirf("IR17-COLL-1-29115") is None
    text = "<table><tr><td>Amity University</td><td>Kolkata</td><td>West Bengal</td></tr><tr><td></td><td></td><td></td></tr></table>"
    [(rid, d)] = parse.nirf_band(text, 2025, "Engineering", "150")
    assert rid.startswith("2025/Engineering/band-150/") and d["state"] == "West Bengal"
    assert parse.nirf_band_links('<a href="EngineeringRanking150.html">', "Engineering") == {"150": "EngineeringRanking150.html"}


def test_aicte_courses():
    [(rid, d)] = parse.aicte_courses(page("aicte-courses-1-44639430272.json"), "2025-2026", "1-44639430272")
    assert rid == "2025-2026/1-44639430272/courses" and d["n_courses"] == len(d["courses"]) > 0
    c = d["courses"][0]
    assert c["course"] == "MECHANICAL ENGINEERING" and c["level"] == "DIPLOMA" and c["intake"] == 120


def test_fra():
    rows = parse.fra_fees(page("fra-fees-EN6146-2024-25.json"), "2024-25", "EN6146")
    assert [r for r, _ in rows] == ["2024-25/EN6146/ME", "2024-25/EN6146/ENGG"]
    assert rows[1][1]["app_fees_fra_rs"] == 191000 and rows[1][1]["dom"] == "29-05-2024"
    assert parse.fra_fees("", "2025-26", "EN6146") == []
    inst = parse.fra_institutes(page("fra-institutes.json"))
    assert inst[0][0] == "institute/AA0002/AA" and inst[0][1]["district"] == "Pune"


def test_gujarat_frc():
    rows = parse.gujarat_frc(page("gujarat-frc.json"))
    rid, d = rows[0]
    assert rid == "2023-2026/1" and d["fees_rs"] == {"2023-2024": 50000, "2024-2025": 50000, "2025-2026": 50000}
    assert d["Program"] == "Diploma Engg." and "2023-2024" not in d
    assert rows[2][0] == "2026-2029/2311"


def test_wbjeeb_profile():
    d = parse.wbjeeb_profile((PAGES / "wbjeeb-ABACUS.txt").read_text())
    assert d["name"] == "ABACUS INSTITUTE OF ENGINEERING AND MANAGEMENT"
    assert d["university"] == "Maulana Abul Kalam Azad University of Technology"
    assert [b["intake"] for b in d["branches"]] == [90, 60, 60, 90, 60]
    assert d["fees_sem_rs"][:2] == [76400, 46000] and len(d["fees_sem_rs"]) == 8
    assert [(r["year"], r["placed_pct"], r["max_ctc_rs"], r["avg_ctc_rs"]) for r in d["placement"]] == [
        ("2024", 84.0, 700000, 370000), ("2023", 82.0, 750000, 370000), ("2022", 76.0, 744000, 360000)]
    assert "Admission" not in str(d)


def test_money_rs():
    assert parse.money_rs("32 LPA (Company-AMAZON)") == 3200000
    assert parse.money_rs("₹ 1345000") == 1345000
    assert parse.money_rs("6000Dirhams") is None
    assert parse.money_rs("NA") is None


def test_makaut_placement_counts_only():
    d = parse.makaut_placement((PAGES / "makaut-placement-26.txt").read_text(), 2026)
    assert d["students_placed"] == 28
    assert d["by_course"]["BTech IT"] == 7 and d["by_course"]["M.Tech Information Security"] == 1
    assert d["by_company"]["Infosys"] == 10 and d["by_company"]["Centre for Social Science and Research Kolkata"] == 1
    assert "Student" not in str(d)


def test_hstes():
    rows = parse.hstes((PAGES / "hstes-btech-2021-25.html").read_text(), "B.E./B.Tech", "2021-25")
    assert len(rows) == 39 and len({r for r, _ in rows}) == 39
    d = dict(rows)[next(r for r, d in rows if d["branch"] == "Bio Medical Engg.")]
    assert d["institute"].startswith("Deen Bandhu Chhotu Ram University") and (d["intake"], d["placed"]) == (30, 9)


def test_naac_report():
    page = lambda n: (Path(__file__).parent / "pages" / n).read_text()
    ssr = parse.naac_report(page("naac-ssr.txt"))
    assert ssr["kind"] == "naac-ssr" and ssr["placement_pct_avg"] == 56.77
    assert ssr["placed_by_year"]["2020-21"] == 607 and ssr["outgoing_by_year"]["2016-17"] == 897
    assert ssr["qualified_exams_by_year"]["2018-19"] == 88 and ssr["higher_education_last_batch"] == 68
    aqar = parse.naac_report(page("naac-aqar.txt"))
    assert (aqar["year"], aqar["placed"], aqar["higher_education"], aqar["qualified_exams"], aqar["outgoing"]) == ("2022-2023", 776, 53, 45, 1060)
    empty = parse.naac_report(page("naac-aqar-empty.txt"))   # nothing filled in: no number read from "5.2.1.1"
    assert empty["kind"] == "naac-aqar" and empty["placed"] is None and empty["higher_education"] is None
    assert parse.naac_report("some other pdf") is None


def test_site_links():
    page = (Path(__file__).parent / "pages" / "college-home.html").read_text()
    links = parse.site_links(page, "http://example-college.ac.in/index.php")
    got = [(l["topic"], l["url"].replace("http://example-college.ac.in", "").replace("https://www.example-college.ac.in", "~"), l["pdf"]) for l in links]
    assert got == [("naac", "/iqac/index.php", False), ("naac", "~/naac/AQAR-2022-23.pdf", True), ("naac", "/docs/SSR_cycle2.pdf", True),
                   ("nirf", "/nirf.html", False), ("placement", "https://placements.example-college.ac.in/", False),
                   ("fee", "/fee-structure.pdf", True), ("admission", "/Admission", False)]


def test_naac_aqar_university_layout():   # universities number the metrics differently: placement is 5.2.2
    d = parse.naac_report((Path(__file__).parent / "pages" / "naac-aqar-university.txt").read_text())
    assert (d["year"], d["placed"], d["qualified_exams"]) == ("2021-2022", 80, 10)


def test_pci():
    [(rid, d)] = [x for x in parse.pci(page("pci-m-pharm.json"), "m-pharm") if x[0] == "m-pharm/PCI-35"]
    assert d["state_name"] == "ANDHRA PRADESH" and [x["course"] for x in d["decisions"]][0] == "M.Pharm (Pharmacy Practice)"
    assert len(d["decisions"]) == 3   # one row per specialisation, one record per PCI code
    rows = dict(parse.pci(page("pci-degree.json"), "degree"))
    dec = rows["degree/PCI-35"]["decisions"][0]
    assert (dec["course"], dec["intake"], dec["sessions"]) == ("B.Pharm", 100, ["2026-2027"])


def test_site_geo():
    embed = '<iframe src="https://www.google.com/maps/embed?pb=!1m18!1m12!1m3!1d3889.1!2d80.2337!3d12.9915!2m3!1f0!2f0!3f0!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x0%3A0x0!2zMTLCsDU5JzI5LjQiTiA4MMKwMTQnMDEuMyJF!5e0!3m2!1sen!2sin!4v1">'
    assert parse.site_geo(embed) == {"lat": 12.9915, "lon": 80.2337, "how": "map embed"}
    pin = '<iframe src="https://www.google.com/maps/embed?pb=!1m14!1m8!1m3!1d1000!2d77.1!3d28.5!3m2!1i1024!2i768!4f13.1!3m3!1m2!1s0x0:0x1!2sX!3d28.54449!4d77.19260!5e0">'
    assert parse.site_geo(pin)["how"] == "map pin" and parse.site_geo(pin)["lat"] == 28.54449
    assert parse.site_geo('<a href="https://maps.google.com/?q=22.5726,88.3639&amp;z=15">map</a>')["lon"] == 88.3639
    assert parse.site_geo('{"@type": "GeoCoordinates", "latitude": "19.0760", "longitude": "72.8777"}')["how"] == "schema.org"
    assert parse.site_geo('!2d-0.1278!3d51.5074') is None and parse.site_geo("<p>no map</p>") is None   # London is not in India


def test_dcf_geo():
    assert parse.dcf_geo(page("aishe-dcf.txt")) == {"aishe_code": "C-11974", "lat": 22.51914, "lon": 88.35898, "year": 2020}
    assert parse.dcf_geo("AISHE Code: C-1\nLongitude(in degree) 0.0\nLatitude(in degree) 0.0") is None
    assert [l["topic"] for l in parse.site_links('<a href="/d.pdf">AISHE DCF 2021-22</a><a href="/c.pdf">AISHE Certificate</a>', "http://a.in/")] == ["aishe"]


def test_mcc():
    r1, bad = parse.mcc_rows((PAGES / "mcc-r1.txt").read_text())
    assert bad == 0 and [r["rank"] for r in r1] == [1, 48, 8175, 13711, 13767.5, 16660, 108820]
    assert r1[1]["blocks"][-1]["institute"].endswith("110029, Delhi (NCT), 110029") and r1[1]["blocks"][-1]["category"] == "Open"
    r3, bad = parse.mcc_rows((PAGES / "mcc-r3.txt").read_text())
    assert bad == 0 and len(r3) == 6 and len(r3[0]["blocks"]) == 3
    assert r3[1]["blocks"][2]["institute"].startswith("GOVT. MEDICAL COLLEGE,PATIALA") and r3[1]["blocks"][2]["remark"] == "Upgraded"
    closing, names = parse.mcc_closing([(1, r1), (2, []), (3, r3)])
    aiims = ("Open Seat Quota", parse._letters("AIIMS, New Delhi"), "MBBS", "Open")
    assert closing[1][aiims] == [1, 48, 2]
    final = {names[k[1]].split(",")[0]: (k[3], v) for k, v in closing[3].items()}
    assert final["AIIMS"] == ("Open", [1, 1, 1])                    # kept its round 1 seat
    assert final["GOVT. MEDICAL COLLEGE"] == ("Open", [393, 393, 1])   # upgraded in round 3
    assert not any(v[1][1] == 744 for v in final.values())             # surrendered, then did not report: no seat
    assert final["Government Medical College"] == ("EWS", [13767.5, 13767.5, 1])
    # a roll number column is read past and never returned
    roll = ("SNo   Rank      RollNo      Alloted Quota      Alloted Institute      Course    Alloted   Candidate   Remarks\n"
            "                                                                               Category  Category\n"
            " 1    31235   0000000001     All India     GOVT. DENTAL COLLEGE, SHIMLA,X     BDS     Open     EWS     Allotted\n")
    rows, bad = parse.mcc_rows(roll)
    assert rows[0]["rank"] == 31235 and "0000000001" not in repr(rows)


def test_mhtcet():
    recs, bad = parse.mhtcet((PAGES / "mhtcet-mh.txt").read_text())
    d = dict(recs)
    assert bad == 0 and list(d) == ["0100219110", "0100224210", "0111799510"]
    cse = d["0100224210"]
    assert cse["institute"] == "Government College of Engineering, Amravati" and cse["status"] == "Government Autonomous"
    assert cse["levels"][0]["level"] == "State Level" and cse["levels"][0]["stages"][0]["cutoff"]["GOPENS"] == [10819, 97.4547994]
    other = d["0111799510"]["levels"][1]["stages"][0]["cutoff"]   # LNT3O is empty in this stage: the cells after it keep their columns
    assert other["LOPENO"] == [165583, 53.1039032] and other["LOBCO"] == [182170, 45.6611497] and "LNT3O" not in other
    ai = dict(parse.mhtcet_ai((PAGES / "mhtcet-ai.txt").read_text()))
    assert ai["0110124210"] == {"merit": 15943, "percentile": 86.586855, "institute_code": "01101", "exam": "JEE Main", "seat_type": "AI",
                                "institute": "Shri Sant Gajanan Maharaj College of Engineering,Shegaon"}
    assert ai["1637299550F"]["merit"] == 122102 and ai["1637299550F"]["exam"] == "MHT-CET"   # serial number "2,004"


def test_kcet():
    label, seat, rows, bad = parse.kcet((PAGES / "kcet.bbox.html").read_text())
    assert bad == 0 and label.startswith("THIRD ROUND") and "karnataka" in seat
    code, college, course, ranks = rows[2]
    assert code == "E001" and college.startswith("Univesity of Visvesvaraya College of Engineering") and course == "COMPUTER SCIENCE AND ENGINEERING"
    assert ranks["1G"] == 9792.0 and ranks["2AG"] == 8990.0
    assert rows[0][3]["1G"] == 7848.5   # a rank with a half point


def test_keam():
    phase, rows, bad = parse.keam((PAGES / "keam-mbbs.txt").read_text())
    assert (phase, bad, [r["college_code"] for r in rows]) == ("Third Phase", 0, ["ALP", "CMC", "IDM", "KKM", "KLM"])
    alp, cmc, idm, kkm = rows[:4]
    assert alp["college"] == "T D Govt. Medical College, Alappuzha" and alp["ranks"]["SM"] == 857 and alp["ranks"]["SC"] == 10163
    # other categories wrap above and below their row; a row with its own (IDM) takes none of them
    assert (alp["ranks"]["PD"], alp["ranks"]["XS"], cmc["ranks"]["HR"], cmc["ranks"]["PI"]) == (39940, 1894, 28775, 3)
    assert (idm["ranks"]["PT"], "DA" in idm["ranks"], kkm["ranks"]["DA"], kkm["ranks"]["PT"], kkm["ranks"]["XS"]) == (6, False, 7273, 1, 362)
    phase, rows, bad = parse.keam((PAGES / "keam-engg.txt").read_text())
    assert phase == "Second Phase" and bad == 0 and rows[1]["college"] == "College of Engineering,Thiruvananthapuram."
    assert rows[0]["course"] == "Applied Electronics & Instrumentation" and rows[0]["ranks"]["SM"] == 9347


def test_gj_engg():
    title, rows, bad = parse.gj_engg((PAGES / "acpc-engg-2026.bbox.html").read_text())
    assert bad == 0 and "2026-27 : First Round" in title
    assert rows[0] == {"institute": "Dhirubhai Ambani University, Gandhinagar", "course": "HONS. IN ICT WITH MINOR IN COMPUTATIONAL SCIENCE (CS) - TFWS",
                       "category": "TFWS", "exam": "GUJCET", "inst_type": "SFI", "rank": 22}
    nirma = rows[6]   # three-line institute and program cells around one row line
    assert nirma["institute"] == "INSTITUTE OF TECHNOLOGY, NIRMA UNIVERSITY OF SCIENCE & TECHNOLOGY, AHMEDABAD"
    assert nirma["course"] == "COMPUTER SCIENCE & ENGINEERING - TFWS" and rows[7]["course"] == "ARTIFICIAL INTELLIGENCE(AI) AND MACHINE LEARNING - TFW"
    title, rows, bad = parse.gj_engg((PAGES / "acpc-engg-2025.bbox.html").read_text())
    ld = [r for r in rows if r["institute"] == "L.D.COLLEGE OF ENGINEERING, AHMEDABAD"]
    assert bad == 0 and len(ld) == 18 and {r["course"] for r in ld} >= {"CHEMICAL ENGINEERING", "COMPUTER ENGINEERING"}
    assert [(r["category"], r["exam"], r["rank"]) for r in ld if r["course"] == "COMPUTER ENGINEERING"] == [
        ("EWS", "GUJCET", 845), ("GEN", "GUJCET", 646), ("GEN - PH", "GUJCET", 27772)]   # "GEN-PH" is one word in the PDF
    assert [r["rank"] for r in ld if r["category"] == "ESM"] == [30841]   # ESM sits left of the category column


def test_gj_med():
    title, rows, bad = parse.gj_med((PAGES / "gj-med.bbox.html").read_text())
    assert bad == 0 and title == "Institutewise Last Rank of UG-2025"
    assert rows[0] == {"label": "AMED", "quota": "GQ", "institute": "B. J Medical College Ahmedabad", "course": "MEDICAL",
                       "ranks": {"OPEN": 4016, "SC": 33374, "ST": 121702, "SEBC": 11603, "EWS": 7483}}
    by = {(r["label"], r["quota"]): r["ranks"] for r in rows}
    assert by[("SOLMED", "MQ")] == {} and by[("SOLMED", "NQ")] == {"OPEN": 624553}   # 0 and 99999 mean no admission


def test_bihar():
    title, rows, bad = parse.bihar((PAGES / "ugeac.bbox.html").read_text())
    assert bad == 0 and "UGEAC-2026" in title
    assert rows[0] == {"institute": "GOVT. ENGG. COLLEGE, GOPALGANJ", "course": "ELECTRICAL ENGINEERING", "seat_type": "Female",
                       "category": "UR", "ranks": {"ur_open": 11882, "ur_close": 11882}}
    assert rows[1]["ranks"] == {"cat_open": 64, "cat_close": 77}
    title, rows, bad = parse.bihar((PAGES / "ugmac.bbox.html").read_text())
    assert bad == 0 and title == "OPENING AND CLOSING RANK OF UGMAC-2026 ROUND-3"
    assert rows[0]["ranks"] == {"neet_open": 15020, "neet_close": 18591, "cat_open": 136, "cat_close": 209}
    buddha = [r for r in rows if r["institute"].startswith("BUDDHA")]   # the name wraps onto the line above the row
    assert buddha[0]["institute"] == "BUDDHA HOSPITAL AND RESEARCH INSTITUTE, GAYA-DOBHI ROAD, NH- 22, KHARANTI MORE, GAYA-823004"
    assert buddha[0]["ranks"] == {"neet_open": 522232, "neet_close": 1188632, "ur_open": 4108, "ur_close": 5598}


def test_nic_json():
    name, rows = parse.nic_json((PAGES / "nic-csab.json").read_text())
    assert name == "CSAB-NEUT Engineering & Architecture Counselling 2025" and len(rows) == 4
    assert rows[0]["InstituteName"] == "P S G College of Technology, Peelamedu, Coimbatore, Tamil Nadu"
    assert (rows[0]["opening_rank"], rows[0]["closing_rank"], "rank_rounded" in rows[0]) == (349586, 499665, False)
    assert rows[3]["closing_rank"] == 1078880 and rows[3]["rank_rounded"] is True   # "1.07888e+006": the last digits are lost
    assert parse.nic_json('{"d":""}') == ("", [])   # a board with nothing published


def test_mp_dte():
    title, rows, bad = parse.mp_dte((PAGES / "mp-dte.bbox.html").read_text())
    assert bad == 0 and "FIRST ROUND 2025" in title
    assert rows[0] == {"sno": 1, "inst_type": "private", "fw": "N", "opening_rank": 921972, "closing_rank": 921972, "category": "EWS",
                       "allotted": 1, "institute": "Acropolis Institute of Technology & Research, Indore (2005)", "branch": "CE"}
    title, rows, bad = parse.mp_dte((PAGES / "mp-dte-wrap.bbox.html").read_text())   # the name wraps above and below the row line
    assert bad == 0 and [r["sno"] for r in rows] == [773, 774] and rows[1]["category"] == "FW/OP" and rows[1]["mp_domicile"] == "Y"
    assert {r["institute"] for r in rows} == {"Madhav Institute of Technology and Science, Gwalior (1957) (Deemed University)"}

    # 2025 round 2: an eligible category column before the allotted one, and a name that wraps right below the page header
    title, rows, bad = parse.mp_dte((PAGES / "mp-dte-sr.bbox.html").read_text())
    assert bad == 0 and rows == [{"sno": 146, "inst_type": "private", "fw": "N", "opening_rank": 1432625, "closing_rank": 1432625,
                                  "category": "UR/X/OP", "allotted": 1, "eligible_category": "ST/X/F",
                                  "institute": "BADERIA GLOBAL INSTITUTE OF ENGINEERING & MANAGEMENT, JABALPUR", "branch": "CSE"}]
    # 2026 round 2: a category that wraps ("UR/X/OP (After" above the row line, "Conversion)" below, beside the wrapped name)
    title, rows, bad = parse.mp_dte((PAGES / "mp-dte-cat.bbox.html").read_text())
    assert bad == 0 and [(r["sno"], r["category"], r["allotted"]) for r in rows] == [(78, "UR/X/OP", 23), (79, "UR/X/OP (After Conversion)", 6)]
    assert rows[1]["institute"] == "BADERIA GLOBAL INSTITUTE OF ENGINEERING & MANAGEMENT, JABALPUR"

def test_clat():
    # the header and the cut-off table of the NLSIU list 1 file; the per-candidate rows are left out of the fixture
    title, inst, bad, rows = parse.clat((PAGES / "clat.txt").read_text())
    assert (title, inst, bad, len(rows)) == ("Provisional 1st List - CLAT 2026 - UG", "National Law School of India University (NLSIU), Bengaluru", 0, 13)
    assert rows[0] == {"part": "vertical", "reservation": "General (General)", "seats": 121, "air_cutoff": 101, "category_rank_cutoff": 101, "code": "General"}
    assert rows[5]["reservation"] == "Seats for Karnataka Students in addition to Clause (c) (KA-Students)" and rows[5]["code"] == "KA-Students"
    assert rows[-1] == {"part": "horizontal", "reservation": "Women (W)", "seats": 90, "air_cutoff": None, "category_rank_cutoff": None, "code": "W"}

    # NUALS list 5 (PG): "-" for groups with no allotment
    title, inst, bad, rows = parse.clat((PAGES / "clat-nuals.txt").read_text())
    assert bad == 0 and inst == "The National University of Advanced Legal Studies (NUALS), Kochi" and len(rows) == 17
    assert rows[0] == {"part": "vertical", "reservation": "Transgenders (Kerala) (T-KL)", "seats": 2, "air_cutoff": None, "category_rank_cutoff": None, "code": "T-KL"}
    assert rows[1]["air_cutoff"] == 1382 and rows[-1]["code"] == "PWD" and rows[-1]["air_cutoff"] == 3878
    assert parse.clat(" 1st List - CLAT 2026 - UG\nX\nCut-Off Rank Table\n Backward Class (Muslim) of Tamil Nadu (BCM-TN)   1   43806#   34#\n")[3][0] == {
        "part": "", "reservation": "Backward Class (Muslim) of Tamil Nadu (BCM-TN)", "seats": 1, "air_cutoff": 43806, "category_rank_cutoff": 34,
        "by_horizontal": True, "code": "BCM-TN"}   # "#": allotted because of a horizontal condition

def test_imu():
    # made-up rows in the layouts of two IMU 2026 lists: the real lists name candidates, so none is kept here
    title, bad, groups = parse.imu((PAGES / "imu.txt").read_text())
    assert title.startswith("First Provisional Admission list") and bad == 0
    assert groups == [{"programme": "BSC-CCN", "allotted_category": "OBC", "count": 1, "min_rank": 9, "max_rank": 9},
                      {"programme": "BSC-CCN", "allotted_category": "UR", "count": 1, "min_rank": 2, "max_rank": 2},
                      {"programme": "BSC-NVMUM", "allotted_category": "UR", "count": 1, "min_rank": 1, "max_rank": 1},
                      {"programme": "BTME-KOL", "allotted_category": "SC", "count": 1, "min_rank": 40, "max_rank": 40},
                      {"programme": "BTME-KOL", "allotted_category": "SC", "special_state": "North Eastern State", "count": 1, "min_rank": 50, "max_rank": 50}]
    title, bad, groups = parse.imu((PAGES / "imu-mba.txt").read_text())   # here the allotted category follows the programme
    assert [(g["programme"], g["allotted_category"]) for g in groups] == [("MBAITLM-CHE", "UR"), ("MBAPSM-CHE", "UR")]


def test_ipmat():
    rows = parse.ipmat((PAGES / "ipmat-rohtak.txt").read_text())   # IIM Rohtak summary 2026
    assert len(rows) == 10 and rows[0] == {"table": "rohtak-cutoff", "category": "General", "cutoff_marks": 363, "female": 160, "male": 293, "total": 453}
    assert rows[-1]["category"] == "DAP-ST" and rows[-1]["cutoff_marks"] == 215
    rows = parse.ipmat((PAGES / "ipmat-indore.txt").read_text())   # IIM Indore RTI summary 2026: sectional cut-offs, then ATS range
    assert [r["table"] for r in rows] == ["indore-sectional"] * 6 + ["indore-ats"] * 6
    assert rows[1] == {"table": "indore-sectional", "category": "General", "quant_sa_cutoff": 28, "quant_mcq_cutoff": 27, "verbal_cutoff": 111,
                       "female": 68, "male": 225, "total": 293}
    assert rows[7] == {"table": "indore-ats", "category": "General", "count": 293, "min_ats": 50.25931, "max_ats": 91.00643}


# Placement pages on college websites. The pages are made up here: real lists name students, and this repo is public.
def _table(header, rows, before=""):
    tr = lambda cells, tag="td": "<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cells) + "</tr>"
    return f"<html><body><h3>{before}</h3><table>{tr(header, 'th')}{''.join(tr(r) for r in rows)}</table></body></html>"


def test_placement_students_counts_only():
    page = _table(["S.No", "Name", "Company", "CTC", "Course"],
                  [["1", "Test Student A", "TCS", "3.5 LPA", "B.Tech"], ["2", "Test Student B", "TCS", "4,50,000", "B.Tech"],
                   ["3", "Test Student C", "Infosys", "12 LPA", "MBA"], ["4", "Test Student D", "Wipro", "-", "B.Tech"]],
                  "Placement record 2023-24")
    [t] = parse.placement_html(page)
    assert (t["shape"], t["year"], t["placed"]) == ("students", "2023-24", 4)
    assert t["by_company"] == {"TCS": 2, "Infosys": 1, "Wipro": 1} and t["by_course"] == {"B.Tech": 3, "MBA": 1}
    assert t["pay_lpa"] == {"n": 3, "highest": 12.0, "average": 6.67, "median": 4.5}
    assert "Test Student" not in str(t)


def test_placement_companies_years_and_not_staff():
    [c] = parse.placement_html(_table(["S.No", "Date of Campus Interview", "Name of the Organization", "No. of Students Placed"],
                                      [["1", "11.12.2019", "Alpha Ltd, Chennai", "40"], ["2", "14.12.2019", "Beta Ltd", "34"],
                                       ["", "", "Total", "74"]]))
    assert (c["shape"], c["placed"], c["by_company"]) == ("companies", 74, {"Alpha Ltd, Chennai": 40, "Beta Ltd": 34})
    [y] = parse.placement_html(_table(["Session", "Placements", "Highest Package (LPA)"], [["2022-23", "124", "6.5"], ["2023-2024", "192", "8"]]))
    assert y["rows"] == [{"year": "2022-23", "placed": 124, "highest_lpa": 6.5}, {"year": "2023-24", "placed": 192, "highest_lpa": 8.0}]
    staff = _table(["Name", "Designation", "Department"], [["Test Person", "Placement Officer", "CSE"], ["Test Person 2", "Member", "ECE"]])
    assert parse.placement_html(staff) == []


def test_placement_pdf_serial_is_not_pay():
    text = "\n".join(["Students placed list 2024",
                      "NO   Student Name      Degree   Name of the company    Package",
                      " 1   Test Student A    B.E      Alpha Systems          6 LPA",
                      "21   Test Student B    B.E      Beta Labs              22",   # shifted row: 22 is no pay
                      " 3   Test Student C    B.Tech   Alpha Systems          3.36 LPA"])
    [t] = parse.placement_pdf(text)
    assert (t["placed"], t["year"], t["by_company"]["Alpha Systems"]) == (3, "2024", 2)
    assert t["pay_lpa"]["highest"] == 6.0 and t["pay_lpa"]["n"] == 2


def test_placement_values():
    assert [parse._pl_year(s) for s in ("AY 2023 - 2024", "2019/20", "Batch 2018-22", "2024", "1998")] == ["2023-24", "2019-20", None, "2024", None]
    assert [parse._pl_lpa(s) for s in ("12 LPA", "3.5 Lakhs", "4,50,000", "Rs 25000 per month", "1.2 Cr", "7")] == [12.0, 3.5, 4.5, 3.0, 120.0, None]
    assert parse._pl_lpa("7", bare=True) == 7.0


def test_fee_table_course_rows():
    rows = [["FEE STRUCTURE FOR ACADEMIC YEAR 2026-27"], ["S.No.", "Course Name", "Duration", "Semester Fee in INR"],
            ["1", "B.Tech CSE", "4 years", "60,000"], ["2", "BBA", "3 years", "₹45,000/-"]]
    t = parse.fee_table(rows)
    assert t["label"] == "Course Name" and t["columns"] == ["Semester Fee in INR"] and t["year"] == "2026-27"
    assert t["rows"] == [{"label": "B.Tech CSE", "rs": [60000]}, {"label": "BBA", "rs": [45000]}]


def test_fee_table_heads_by_year_and_cells():
    rows = [["Particulars", "I Year", "II Year"], ["Tuition Fees", "70500 /-", "70500 /-"], ["Admission Fee", "5000 /-", "-"]]
    assert parse.fee_table(rows, "Fee Structure")["rows"] == [{"label": "Tuition Fees", "rs": [70500, 70500]},
                                                               {"label": "Admission Fee", "rs": [5000, None]}]
    assert [parse._fee_rs(c) for c in ["1st Year - 75,000/-", "2.5 Lakh", "2026", "12", "12/-", "6.99%", "$45,000"]] == \
        [75000, 250000, None, None, 12, None, None]
    assert parse.fee_table([["Name", "Designation"], ["A", "Principal"]], "Fee Structure") is None   # no fee column


def test_fee_pdf_lines():
    text = "XYZ College\nFee Structure 2025-26\n\nProgramme      Annual Fee      Hostel\nB.Sc Nursing   1,50,000/-      60,000\nGNM            90,000          45,000\n"
    [t] = parse.fee_pdf(text)
    assert t["columns"] == ["Annual Fee", "Hostel"] and t["year"] == "2025-26" and t["rows"][1] == {"label": "GNM", "rs": [90000, 45000]}


def test_fee_table_skips_an_institutes_accounts():
    accounts = [["Income Head", "Total Income"], ["INTEREST ON FDR", "5,61,957"], ["TUTION FEE", "4,76,95,435"]]
    assert parse.fee_table(accounts, "fee regulating authority proposal") is None
    staff = [["incharge", "Regular"], ["Pay Scale", "37400"], ["Qualification", "M.Tech"]]
    assert parse.fee_table(staff, "Fee Structure") is None


def test_fee_html_names_the_programme_from_the_headings():
    page = """<h2>School of Law</h2><h3>B.Com. LL.B.</h3><h4>Annual Tuition Fee (AY 2027-28)</h4>
    <table><tr><th>Academic Year</th><th>Fee Amount</th></tr><tr><td>I Year</td><td>Rs. 1,51,000</td></tr></table>
    <h3>B.B.A. LL.B.</h3><h4>Annual Tuition Fee (AY 2027-28)</h4>
    <table><tr><th>Academic Year</th><th>Fee Amount</th></tr><tr><td>I Year</td><td>Rs. 1,41,000</td></tr></table>"""
    a, b = parse.fee_html(page)
    assert a["context"].startswith("School of Law > B.Com. LL.B. > Annual Tuition Fee") and a["year"] == "2027-28"
    assert "B.B.A. LL.B." in b["context"] and b["rows"] == [{"label": "I Year", "rs": [141000]}]


def test_placement_pay_stats_drop_a_serial_read_as_pay():
    assert parse._pl_stats([2.4, 3.0, 1.8, 96.0, 2.0]) == {"n": 4, "highest": 3.0, "average": 2.3, "median": 2.2}
    assert parse._pl_stats([18.0, 75.0, 12.0]) == {"n": 3, "highest": 75.0, "average": 35.0, "median": 18.0}
