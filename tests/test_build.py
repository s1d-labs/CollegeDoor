import sys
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
