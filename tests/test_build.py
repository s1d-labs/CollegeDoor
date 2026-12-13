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
