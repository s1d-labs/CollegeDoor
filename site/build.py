"""Build the collegedoor static site from exported hub records and the Reddit tables.

python3 -I site/build.py EXPORT_DIR OUT_DIR
EXPORT_DIR holds aishe.tsv, naac.tsv, nirf.tsv (psql \\copy of record_id, data) and reddit-posts.tsv, reddit-comments.tsv.
Joins: NAAC and NIRF on the AISHE code (exact). Reddit on names and short forms: an indicator, not a certain link.
"""
import collections, json, pathlib, re, shutil, subprocess, sys

SHARDS = 256
STATIC = pathlib.Path(__file__).parent / "static"

# Short forms people write. Short all-caps forms match with case; the rest without case.
PREFIX = [("Indian Institute of Information Technology", "IIIT"), ("Indian Institute of Technology", "IIT"),
          ("National Institute of Technology", "NIT"), ("Indian Institute of Management", "IIM"),
          ("All India Institute of Medical Sciences", "AIIMS"), ("Indian Institute of Science Education (?:&|and) Research", "IISER")]
CITY = {"Mumbai": ["Bombay"], "Chennai": ["Madras"], "Madras": ["Chennai"], "Bombay": ["Mumbai"], "Kolkata": ["Calcutta"],
        "Calcutta": ["Kolkata"], "Bengaluru": ["Bangalore"], "Bangalore": ["Bengaluru"], "Tiruchirappalli": ["Trichy"],
        "Kharagpur": ["KGP"], "Varanasi": ["BHU"], "Surathkal": ["Karnataka"], "Bhubaneswar": ["Bhubaneshwar"],
        "Bhubaneshwar": ["Bhubaneswar"], "Kozhikode": ["Calicut"], "Prayagraj": ["Allahabad"], "Gurugram": ["Gurgaon"]}
NICK = {"U-0306": ["IITB", "IIT-B"], "U-0100": ["IITD", "IIT-D"], "U-0456": ["IITM", "IIT-M"], "U-0517": ["IITK", "IIT-K"],
        "U-0573": ["IIT KGP", "IITKGP"], "U-0560": ["IITR"], "U-0053": ["IITG"], "U-0013": ["IITH"], "U-0205": ["ISM Dhanbad", "IIT ISM"],
        "U-0701": ["IIT BHU"], "U-0467": ["NITT", "NIT Trichy"], "U-0237": ["NITK", "NIT Surathkal"], "U-0025": ["NITW"],
        "U-0391": ["BITS Pilani", "BITS"], "C-55231": ["BITS Hyderabad"], "C-61982": ["BITS Goa"], "U-0490": ["VIT Vellore", "VIT"],
        "U-0098": ["DTU", "DCE"], "C-6379": ["NSUT", "NSIT"], "U-0379": ["LPU"], "U-0356": ["KIIT"], "U-0109": ["JNU"],
        "U-0220": ["IISc"], "U-0014": ["IIIT Hyderabad", "IIITH"], "U-0105": ["IIIT Delhi", "IIITD"], "U-0221": ["IIIT Bangalore", "IIITB"],
        "U-0385": ["Thapar"], "C-33641": ["VJTI"], "C-37013": ["PSG Tech"], "C-7252": ["MIT Manipal"], "U-0234": ["MAHE", "Manipal University"],
        "U-0574": ["ISI Kolkata"], "U-0120": ["Delhi University"], "U-0575": ["Jadavpur", "JU Kolkata"], "U-0410": ["MNIT"],
        "U-0530": ["MNNIT"], "U-0334": ["VNIT"], "U-0149": ["SVNIT"], "U-0284": ["MANIT"], "U-0108": ["Jamia"], "U-0496": ["AMU"],
        "U-0500": ["BHU"], "U-0217": ["Christ University"], "U-0436": ["Amrita"], "U-0439": ["Anna University"],
        "U-0473": ["SRM", "SRMIST", "SRM Kattankulathur"], "U-0592": ["MAKAUT", "WBUT"], "U-0584": ["IIEST", "BESU"]}
GENERIC = re.compile(r"(?i)^(government|govt\.?|shri|sri|st\.?|the)?\s*(degree|arts|science|commerce|law|b\.?ed|teachers?|training|nursing|"
                     r"pharmacy|polytechnic|mahila|women'?s|girls'?|model)?\s*(college|mahavidyalaya|institute|school|university|vidyalaya)\b")

PLAIN = set("government govt college colleges medical dental university institute institution school of and the for in at science sciences "
            "arts commerce law engineering technology management research studies education women girls national state central "
            "pharmacy nursing autonomous degree post graduate centre center academy higher".split())


def shard(code):  # same as shardOf() in app.js
    h = 0
    for ch in code:
        h = (h * 31 + ord(ch)) % SHARDS
    return h


def unesc(s):
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), s)


def rows(f):
    if not f.exists():
        return
    for line in f.open():
        k, d = line.rstrip("\n").split("\t", 1)
        yield unesc(k), json.loads(unesc(d))


def tidy(name):
    name = re.sub(r"\s+", " ", (name or "").replace("`", "'")).strip(" ,.")
    name = re.sub(r"(?<=[A-Za-z)]) \d{1,4}$", "", name)  # AISHE adds a serial to some college names: "Techno India Kolkata 226"
    if name.isupper():
        name = " ".join(w if len(w) <= 3 and w not in ("AND", "OF", "THE", "FOR") else w.capitalize() for w in name.split())
        name = re.sub(r"\b(And|Of|The|For|In|At)\b", lambda m: m.group(1).lower(), name)
    return name


def plain(md):
    """Reddit markdown to plain text for a snippet."""
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", md or "")
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"[*_#>`~|]+", "", t).replace("&amp;", "&").replace("&#x200B;", "")
    return re.sub(r"\s+", " ", t).strip()


def short_forms(name, initials=True):
    out = []
    for long, short in PREFIX:
        m = re.match(rf"(?i){long}\s*,?\s*(?:\((?:[^)]*)\)\s*,?\s*)?([A-Za-z]+)", name)
        if m:
            city = m.group(1).capitalize()
            out += [f"{short} {c}" for c in [city] + CITY.get(city, [])]
    words = [w for w in re.findall(r"[A-Za-z]+", name.split(",")[0]) if w.lower() not in ("of", "and", "the", "for", "in", "at")]
    out += ["".join(m.split(".")) for m in re.findall(r"\b(?:[A-Za-z]\.){2,}", name)]  # S.R.M. -> SRM
    if initials and 3 <= len(words) <= 6:
        out.append("".join(w[0] for w in words).upper())
    return out


def build(exp, out):
    colleges = {}
    programs = {}
    for k, d in rows(exp / "aishe.tsv"):
        if d["kind"] == "aishe-programs":
            programs[k.split("/")[0]] = d
            continue
        colleges[k] = {"code": k, "name": tidy(d.get("name")), "kind": d["kind"].split("-")[1], "state": (d.get("stateName") or "").strip(),
                       "district": tidy(d.get("districtName")), "type": d.get("institutionType"), "mgmt": d.get("manegement"),
                       "location": d.get("location"), "est": d.get("yearOfEstablishment"), "web": d.get("webSite") if "." in (d.get("webSite") or "") else None,
                       "address": tidy(d.get("address1")), "university": tidy(d.get("universityName")), "university_code": d.get("universityId"),
                       "university_type": d.get("universityType")}
    naac = {}
    for k, d in rows(exp / "naac.tsv"):
        c = d.get("aishe_code")
        if c and d.get("Current Grade"):
            naac[c] = {"grade": d["Current Grade"], "cgpa": d.get("Current CGPA"), "date": d.get("Date Of Declaration"),
                       "cycle": d.get("Current Cycle Number"), "source": d.get("source_url")}
    nirf, top = collections.defaultdict(list), []
    for k, d in rows(exp / "nirf.tsv"):
        r = {"year": d["year"], "category": d["category"], "rank": d.get("rank"), "score": d.get("score"), "pdf": d.get("pdf_url"),
             "placement": d.get("placement"), "name": d.get("name"), "city": d.get("city"), "code": d.get("aishe_code")}
        if d.get("aishe_code"):
            nirf[d["aishe_code"]].append(r)
        if d["category"] == "Overall" and str(d.get("rank", "")).isdigit() and int(d["rank"]) <= 10:
            top.append({k2: r[k2] for k2 in ("year", "rank", "name", "city", "code", "score")})
    top_year = max((r["year"] for r in top), default=None)
    top = sorted((r for r in top if r["year"] == top_year), key=lambda r: int(r["rank"]))

    # Reddit: aliases -> one code. An alias that points to two colleges is dropped.
    alias = collections.defaultdict(set)
    for c, col in colleges.items():
        known = c in nirf or c in NICK or col["kind"] == "universities"
        if not known:
            continue
        full = col["name"].split(",")[0].strip().lower()
        if not GENERIC.match(full) and len(full) >= 12 and set(re.findall(r"[a-z]+", full)) - PLAIN:
            alias[full].add(c)
        for s in short_forms(col["name"], initials=False):
            alias[s.lower()].add(c)
        for s in NICK.get(c, []):
            alias[s if (s.isupper() and len(s) <= 5) else s.lower()].add(c)
    alias = {a: next(iter(cs)) for a, cs in alias.items() if len(cs) == 1 and len(a) >= 3}
    exact = sorted((a for a in alias if a.isupper()), key=len, reverse=True)
    loose = sorted((a for a in alias if not a.isupper()), key=len, reverse=True)
    rx_exact = re.compile(r"\b(" + "|".join(map(re.escape, exact)) + r")\b")
    rx_loose = re.compile(r"(?i)\b(" + "|".join(map(re.escape, loose)) + r")\b")

    voices, links = collections.defaultdict(list), []
    for pid, p in rows(exp / "reddit-posts.tsv"):
        text = f"{p.get('title') or ''}\n{p.get('selftext') or ''}"
        hits = {}
        for m in rx_exact.finditer(text):
            hits.setdefault(alias[m.group(1)], m.group(1))
        for m in rx_loose.finditer(text):
            hits.setdefault(alias[m.group(1).lower()], m.group(1))
        for c, phrase in hits.items():
            links.append((pid, c, phrase))
            voices[c].append({"id": pid, "sub": p.get("subreddit"), "t": p.get("created_utc"), "title": p.get("title"),
                              "text": plain(p.get("selftext"))[:420], "score": p.get("score"), "comments": p.get("num_comments"),
                              "url": "https://www.reddit.com" + (p.get("permalink") or ""), "match": phrase})

    # Search index: every college, with short forms and old city names for fuzzy search.
    search, states = [], collections.defaultdict(lambda: collections.Counter())
    shards = collections.defaultdict(dict)
    for c, col in colleges.items():
        ranked = [r for r in nirf.get(c, []) if str(r["rank"]).isdigit() and r["category"] != "Innovation"]
        latest = max((r["year"] for r in ranked), default=None)
        top_r = min((r for r in ranked if r["year"] == latest), key=lambda r: (r["category"] != "Overall", int(r["rank"])), default=None)
        best = f'{top_r["year"]} {top_r["category"].title()} #{top_r["rank"]}' if top_r else ""
        aka = sorted(set(short_forms(col["name"]) + NICK.get(c, []) + [x for w in col["name"].replace(",", " ").split() for x in CITY.get(w.capitalize(), [])]))
        search.append([c, col["name"], col["district"], col["state"], col["type"] or "", naac.get(c, {}).get("grade", ""), best, " ".join(aka)])
        states[col["state"] or "Not given"][col["district"] or "Not given"] += 1
        vs = sorted(voices.get(c, []), key=lambda v: -(v["score"] or 0))[:40]
        prog = [{"programme": (p.get("programmeId") or {}).get("programme"), "discipline": (p.get("discipline") or "").strip(),
                 "level": (p.get("levelId") or {}).get("level"), "intake": p.get("intake"), "mode": (p.get("modeId") or {}).get("mode"),
                 "years": p.get("durationYear")} for p in (programs.get(c) or {}).get("programs") or []]
        shards[shard(c)][c] = {
            **col, "naac": naac.get(c), "nirf": sorted(nirf.get(c, []), key=lambda r: (-r["year"], r["category"])),
            "programs": prog, "programs_note": (programs.get(c) or {}).get("message"), "reddit": vs, "reddit_total": len(voices.get(c, []))}

    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(STATIC, out)
    (out / "data" / "c").mkdir(parents=True)
    dump = lambda p, o: p.write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")))
    dump(out / "data" / "search.json", search)
    dump(out / "data" / "states.json", {s: dict(d.most_common()) for s, d in sorted(states.items())})
    n_reddit = len({p for p, _, _ in links})
    dump(out / "data" / "meta.json", {"colleges": len(colleges), "naac": len(naac), "nirf": len(nirf), "reddit_posts": n_reddit,
                                      "reddit_links": len(links), "top": top, "top_year": top_year})
    for i, d in shards.items():
        dump(out / "data" / "c" / f"{i}.json", d)
    (exp / "reddit-links.tsv").write_text("".join(f"{p}\t{c}\t{m}\n" for p, c, m in links))
    print(f"colleges {len(colleges)}  naac {len(naac)}  nirf {len(nirf)}  aliases {len(alias)}  reddit posts linked {n_reddit}  links {len(links)}")
    print("top linked:", collections.Counter(c for _, c, _ in links).most_common(12))


if __name__ == "__main__":
    build(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))
