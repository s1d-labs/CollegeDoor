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


def test_a_failing_item_does_not_stop_the_worker(monkeypatch):
    """A RuntimeError in one item (a 404 PDF) marks that item failed; the worker goes on to the next item."""
    calls = []

    class Hub:
        settings = {"delay_ms": 0}
        def __init__(self, *a, **k):
            self.items = [{"key": "bad", "payload": {"kind": "t"}}, {"key": "good", "payload": {"kind": "t"}}]
        def claim(self, *a, **k):
            return [self.items.pop(0)] if self.items else []
        def record(self, *a):
            pass
        def complete(self, keys, status, **k):
            calls.append((keys[0], status))
        def close(self, *a):
            calls.append(("close",) + a)

    def kind(hub, s, p):
        if not calls:
            raise RuntimeError("HTTP 404")
        yield "r1", {}

    monkeypatch.setattr(crawl, "HubClient", Hub)
    monkeypatch.setattr(crawl, "KINDS", {"t": kind})
    monkeypatch.setattr(crawl, "pause", lambda hub: None)
    monkeypatch.setattr(crawl, "stop_flag", lambda: None)
    monkeypatch.setenv("SCRAPE_POOL_PROJECT", "test")
    monkeypatch.setattr(sys, "argv", ["crawl.py"])
    crawl.main()
    assert calls == [("bad", "failed"), ("good", "done"), ("close",)]


def test_a_redo_that_reads_no_page_keeps_the_stored_record(monkeypatch):
    monkeypatch.setattr(crawl, "pause", lambda hub: None)
    monkeypatch.setattr(crawl, "_site_get", lambda hub, s, url, timeout: (None, "no answer"))
    hub = type("Hub", (), {"metric": lambda self, *a: None})()
    item = {"aishe_code": "C-1", "links": [{"url": "https://example.edu.in/fees", "text": "Fees"}]}
    [(rid, d)] = crawl.do_fee_web(hub, None, item)   # a first fetch stores what it saw
    assert rid == "fee-web/C-1" and d["tables"] == [] and d["tried"][0]["result"] == "no answer"
    try:
        list(crawl.do_fee_web(hub, None, {**item, "redo": 1}))
        raise AssertionError("a redo with no page read must fail")
    except ValueError:
        pass
