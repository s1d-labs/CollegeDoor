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


def test_bad_site_urls_do_not_crash():
    """URLs from the 5 failed collegedoor-sites items (2026-12-14); none of them reaches the network."""
    from scrape_hub_client import LocalHub
    s = crawl.session()
    r, bad = crawl._site_get(LocalHub(), s, "http://www..pioneer.co.in/", timeout=5)
    assert r is None and bad.startswith("bad url")
    page = '<a href="http://[contact-form-7 id=307ab9c title=Appointment]">NAAC</a><a href="//[x">NIRF</a><a href="/naac.html">NAAC</a>'
    assert [l["url"] for l in crawl.parse.site_links(page, "http://www.dions.co.in/")] == ["http://www.dions.co.in/naac.html"]
