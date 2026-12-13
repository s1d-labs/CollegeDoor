import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import crawl


def test_rank_pdfs_and_pages():
    link = lambda text, url, topic, pdf: {"text": text, "url": url, "topic": topic, "pdf": pdf}
    assert crawl._rank(link("", "x/Approved SSR 2023.pdf", "naac", True)) == 0
    assert crawl._rank(link("AQAR 2022-23", "x/a.pdf", "naac", True)) == 0
    assert crawl._rank(link("NIRF", "x/NIRF-2026-Overall.pdf", "nirf", True)) == 1
    assert crawl._rank(link("IQAC composition", "x/IQAC%20composition.pdf", "naac", True)) >= 9   # names of staff: not fetched
    assert crawl._rank(link("IQAC", "x/iqac", "naac", False)) < crawl._rank(link("Placement", "x/p", "placement", False)) < 9
