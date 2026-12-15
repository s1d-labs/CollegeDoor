import sys

import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "site"))
import build  # noqa: E402


def test_tidy():
    assert build.tidy("Techno India Kolkata 226") == "Techno India Kolkata"
    assert build.tidy("D.A.V.College, Sector 10") == "D.A.V.College, Sector 10"
    assert build.tidy("3281-Saraswati Vidya Mandir") == "Saraswati Vidya Mandir"
    assert build.tidy("RAJDHARI SINGH SMARAK MAHAVIDYALAYA (SIMS), GHAZIPUR") == "Rajdhari Singh Smarak Mahavidyalaya (SIMS), Ghazipur"


def test_website():
    assert build.website("x@gmail.com") is None and build.website("NA") is None
    assert build.website("www.https://abc.edu") == "https://abc.edu"


def test_shard_matches_js():   # values from shardOf() in site/static/app.js
    assert (build.shard("U-0306"), build.shard("C-6234")) == (193, 103)


def test_mkey():
    assert build._mkey("Govt. Polytechnic, Manesar, District Gurgaon").split() == "government polytechnic manesar".split()
    assert build._mkey("GOVERNMENT POLYTECHNIC MANESAR").split() == "government polytechnic manesar".split()
    assert build._mkey("Shri J.M.Sabva Inst.Of Eng.& Tech.").split() == "shri j m sabva institute of engineering and technology".split()


def test_towns_and_match_place():
    assert build.towns("Kalpetta, Dist. Wayanad - 673 121") == ["Kalpetta", "Wayanad"]
    assert build.towns("Baswa Road, Bandikui, Dist. Dausa – 303 313") == ["Bandikui", "Dausa"]   # a road is not a town
    pytest.importorskip("rapidfuzz")   # the site build needs it; the scraper (and CI) does not
    colleges = {"C-1": {"name": "N. M. S. M. Government College, Kalpetta"}, "C-2": {"name": "Government College, Sojat City"},
                "C-3": {"name": "Parul Institute of Hotel Management and Catering Technology"}}
    codes = list(colleges)
    assert build.match_place("N.M.S.M. Govt. College", "Kalpetta, Dist. Wayanad - 673 121", codes, colleges) == "C-1"
    assert build.match_place("Parul Institute of Hotel Management & Catering Technology, Waghodia", "", codes, colleges) == "C-3"
    assert build.match_place("Government College", "Pali", codes, colleges) is None


def test_ugc_mark():
    assert [build.ugc_mark(u) for u in ({"status": "2(f) & 12B"}, {"status": "2(f)"}, {"status": "Section-III", "type": "Deemed"}, None)] == ["B", "F", "U", ""]


def test_link_rules():
    pytest.importorskip("rapidfuzz")
    colleges = {"C-1": {"name": "Government College, Bayana", "university": "Maharaja Surajmal Brij University"},
                "C-2": {"name": "Government College, Sojat City", "university": "Jai Narain Vyas University"},
                "C-3": {"name": "Sree Kerala Varma College", "university": "University of Calicut"},
                "C-5": {"name": "Midnapore College", "university": "Vidyasagar University"},
                "C-4": {"name": "Arts, Commerce and Science College, Palus", "university": "Shivaji University"}}
    by_state = {"rajasthan": ["C-1", "C-2"], "kerala": ["C-3"], "maharashtra": ["C-4"], "west bengal": ["C-5"]}
    e = [{"id": 1, "name": "Government College", "addr": "Bayana, Dist. Bharatpur", "state": "Rajasthan"},   # same name twice: town decides
         {"id": 2, "name": "Government College", "addr": "Pali", "state": "Rajasthan"},
         {"id": 3, "name": "Sree Kerala Varma College", "addr": "", "state": "Kerala", "univ": "Calicut University, Kozhikode"},
         {"id": 4, "name": "Arts, Commerce and Science College", "addr": "Narayangaon", "state": "Maharashtra", "univ": "Pune University"},
         {"id": 5, "name": "Arts, Science and Commerce College", "addr": "Indapur", "state": "Maharashtra", "univ": "Pune University"},
         {"id": 6, "name": "Midnapore College", "addr": "", "state": "West Bengal", "univ": "Burdwan University"}]   # universities differ
    got, stats = build.link(e, colleges, by_state)
    assert got == {1: ("C-1", "name+town"), 3: ("C-3", "name")}
    assert stats["university differs"] == 1


def test_match_name_first_word():
    pytest.importorskip("rapidfuzz")
    colleges = {"C-1": {"name": "School of Pharmacy", "district": "Bhopal"}, "C-2": {"name": "G.D. Government College for Women", "district": "Alwar"},
                "C-3": {"name": "Shahid Bhagat Singh Law College", "district": "Kanpur Nagar"}}
    codes = list(colleges)
    assert build.match_name("Sai School of Pharmacy", codes, colleges) is None   # token sort 90, but "Sai" is not there
    assert build.match_name("Gori Devi Government College for Women", codes, colleges) == "C-2"   # initials
    assert build.match_name("Shaheed Bhagat Singh Law College", codes, colleges) == "C-3"   # spelling
    assert build.match_name("G Singh Law College", ["C-9"], {"C-9": {"name": "A K Singh Law College", "district": ""}}) is None   # initials differ


def test_rkey_keeps_rounds_apart_and_in_order():
    nic = lambda n: build.rkey({"kind": "nic-json", "RoundName": n})
    names = ["Round 1", "Round-2", "RoundNo-3", "Additional Round 1", "Special Round 2", "First SPOT Round", "Mop-Up Round",
             "Stray Vacancy Round", "Special Stray Vacancy Round II", "Phase-II Round 1", "2nd Phase Round 1"]
    keys = [nic(n) for n in names]
    assert len(set(keys)) == len(names)   # "Round 2" and "Special Round 2" were both round 2 before 2026-12-15
    assert nic("Round 2") < nic("Round 3") < nic("Special Round 2") < nic("National Spot Round") < nic("Stray Round") < nic("Phase-II Round 1")
    assert nic("Special Stray Vacancy Round II") < nic("Special Stray Vacancy Round III")
    assert min(keys) == nic("Round 1") and build.rkey({"kind": "kcet", "round": 3}) == (0, 3)


def test_worst_value_in_a_round():
    assert build.worst(None, 499) == 499
    assert build.worst(468, 499) == 499 and build.worst(499, 468) == 499   # ranks: the highest rank allotted closes the seat
    assert build.worst(82.5, 79.0, score=True) == 79.0                     # scores (CCMT, IPMAT): the lowest score


def test_trim_pay_hides_a_highest_far_above_the_median():
    assert build.trim_pay({"n": 275, "median": 1.8, "average": 20.55, "highest": 96.0}) == {"n": 275, "median": 1.8}
    ok = {"n": 47, "median": 18.0, "average": 21.77, "highest": 75.0}
    assert build.trim_pay(ok) == ok and build.trim_pay(None) is None
