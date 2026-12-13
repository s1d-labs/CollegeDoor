"""Build the collegedoor static site from exported hub records and the Reddit tables.

python3 -I site/build.py EXPORT_DIR OUT_DIR
EXPORT_DIR holds aishe.tsv, naac.tsv, nirf.tsv (psql \\copy of record_id, data) and reddit-posts.tsv, reddit-comments.tsv.
Joins: NAAC and NIRF on the AISHE code (exact). Reddit on names and short forms: an indicator, not a certain link.
"""
import collections, json, pathlib, re, shutil, subprocess, sys

SHARDS = 256
ROLE = {"about": 0, "compare": 1, "mention": 2}
CATEGORY = {"STATEPUBLICUNIVERSITY": "State Public University", "OPENUNIVERSITY": "Open University", "SKILLUNIVERSITY": "Skill University"}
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
        "U-0473": ["SRM", "SRMIST", "SRM Kattankulathur"], "U-0592": ["MAKAUT", "WBUT"], "U-0584": ["IIEST", "BESU"],
        "S-132": ["XLRI", "XLRI Jamshedpur", "Xavier Labour Relations Institute"], "C-1262": ["BMSCE"], "U-1257": ["COEP", "College of Engineering Pune"],
        "U-1450": ["XIMB", "Xavier Institute of Management Bhubaneswar"], "U-0130": ["DA-IICT", "DAIICT", "Dhirubhai Ambani Institute of Information and Communication Technology"],
        "U-0555": ["Graphic Era"]}


def shard(code):  # same as shardOf() in app.js
    h = 0
    for ch in code:
        h = (h * 31 + ord(ch)) % SHARDS
    return h


def unesc(s):
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), s)


def rows(f, required=False):
    if not f.exists():
        if required:
            sys.exit(f"missing {f}")
        print(f"note: {f.name} not found, skipped")
        return
    for line in f.open():
        k, d = line.rstrip("\n").split("\t", 1)
        yield unesc(k), json.loads(unesc(d))


def website(w):
    """AISHE website field -> a usable host/URL, or None (emails, spaces, 'NA')."""
    w = re.sub(r"^www\.(?=https?://)", "", (w or "").strip())
    return w if "." in w and "@" not in w and " " not in w else None


KEEP_NUM = {"sector", "no", "campus", "phase", "unit", "block", "road", "street", "ward", "gate", "lane"}


def tidy(name):
    name = re.sub(r"\s+", " ", (name or "").replace("`", "'")).strip(" ,.")
    name = re.sub(r"^(?:[A-Z]?\d+\s*-\s*|[A-Z]\d{2,}\s+)", "", name)   # AISHE code prefixes: "C516 Sri ...", "3281-Saraswati ..."
    m = re.search(r"(\S+) \d{1,4}$", name)   # AISHE adds a serial to some names: "Techno India Kolkata 226"
    if m and re.search(r"[A-Za-z)]$", m.group(1)) and m.group(1).lower().strip(".,") not in KEEP_NUM:
        name = name[:m.end(1)]
    words = re.findall(r"[A-Za-z]+", name)
    shouting = words and sum(w.isupper() for w in words) > 0.6 * len(words)
    name = re.sub(r"(?<!\()\b[A-Z]{4,}\b", lambda m: m.group(0).capitalize(), name)   # keep short and bracketed short forms
    if shouting:
        name = re.sub(r"\b(AND|OF|THE|FOR|IN|AT|ON)\b", lambda m: m.group(1).lower(), name)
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


_match_cache = {}


def _mkey(name):
    """Name for matching: state sources write "Govt.", "Engg." and add "District X"; AISHE mostly does not."""
    n = re.sub(r"[^a-z0-9 ]+", " ", name.lower().replace("&", " and "))
    n = re.sub(r"\bgovt\b", "government", re.sub(r"\bengg\b", "engineering", n))
    return re.sub(r"\b(?:district|distt|dist)\s+\w+", " ", n)


def match_name(name, codes, colleges):
    """Institute name from a state source -> one AISHE code in that state, or None. Fuzzy (token sort >= 90), one clear winner."""
    from rapidfuzz import fuzz, process
    if not name:
        return None
    key = (name, id(codes))
    if key not in _match_cache:
        q = _mkey(name)
        cand = {c: _mkey(colleges[c]["name"]) for c in codes}
        hits = process.extract(q, cand, scorer=fuzz.token_sort_ratio, limit=3, score_cutoff=90)
        _match_cache[key] = hits[0][2] if hits and (len(hits) == 1 or hits[1][1] < hits[0][1] - 3) else None
    return _match_cache[key]


def build(exp, out):
    colleges = {}
    programs = {}
    for k, d in rows(exp / "aishe.tsv", required=True):
        if d["kind"] == "aishe-programs":
            programs[k.split("/")[0]] = d
            continue
        colleges[k] = {"code": k, "name": tidy(d.get("name")), "kind": d["kind"].split("-")[1], "state": (d.get("stateName") or "").strip(),
                       "district": tidy(d.get("districtName")), "type": d.get("institutionType"), "mgmt": d.get("manegement"),
                       "location": d.get("location"), "est": d.get("yearOfEstablishment") if (d.get("yearOfEstablishment") or "0") != "0" else None, "web": website(d.get("webSite")),
                       "address": tidy(d.get("address1")), "university": tidy(d.get("universityName")), "university_code": d.get("universityId"),
                       "university_type": d.get("universityType")}
    naac = {}
    for k, d in rows(exp / "naac.tsv"):
        c = d.get("aishe_code")
        if c and d.get("Current Grade"):
            naac[c] = {"grade": d["Current Grade"], "cgpa": d.get("Current CGPA"), "date": d.get("Date Of Declaration"),
                       "cycle": d.get("Current Cycle Number"), "source": d.get("source_url")}
    by_state = collections.defaultdict(list)
    for c, col in colleges.items():
        by_state[col["state"].lower()].append(c)
    nirf, top = collections.defaultdict(list), []
    for k, d in rows(exp / "nirf.tsv"):
        if not d.get("aishe_code"):   # 2018 ids (IR-1-C-C-C-42814) and institutes of national importance (IR-O-I-1074) need a name match
            m = re.search(r"-([UCS])-(\d+)$", d.get("institute_id") or "")
            d["aishe_code"] = f"{m.group(1)}-{m.group(2)}" if m and f"{m.group(1)}-{m.group(2)}" in colleges else \
                match_name(d.get("name"), by_state[(d.get("state") or "").lower()] or list(colleges), colleges)
        r = {"year": d["year"], "category": d["category"], "rank": d.get("rank"), "score": d.get("score"), "pdf": d.get("pdf_url"),
             "placement": d.get("placement"), "name": d.get("name"), "city": d.get("city"), "code": d.get("aishe_code")}
        if d.get("aishe_code"):
            nirf[d["aishe_code"]].append(r)
        if d["category"] == "Overall" and str(d.get("rank", "")).isdigit() and int(d["rank"]) <= 10:
            top.append({k2: r[k2] for k2 in ("year", "rank", "name", "city", "code", "score")})
    top_year = max((r["year"] for r in top), default=None)
    top = sorted((r for r in top if r["year"] == top_year), key=lambda r: int(r["rank"]))

    # Reddit: links made by social/resolve.py (reading agents + name resolver). An indicator, not a certain link.
    posts = dict(rows(exp / "reddit-posts.tsv"))
    voices, n_links = collections.defaultdict(list), 0
    lf = exp / "reddit-links.tsv"
    for line in (lf.open() if lf.exists() else []):
        pid, c, said, role, score = line.rstrip("\n").split("\t")
        p = posts.get(pid)
        if not p or c not in colleges:
            continue
        n_links += 1
        voices[c].append({"id": pid, "sub": p.get("subreddit"), "t": p.get("created_utc"), "title": p.get("title"),
                          "text": plain(p.get("selftext"))[:420], "score": p.get("score"), "comments": p.get("num_comments"),
                          "url": p["permalink"] if (p.get("permalink") or "").startswith("http") else "https://www.reddit.com" + (p.get("permalink") or ""), "match": said, "role": role})

    # Placements outside NIRF: MAKAUT (its own code), WBJEEB and HSTES (institute name, matched inside the state: an indicator).
    extra = collections.defaultdict(list)
    for rid, d in rows(exp / "placements.tsv"):
        if d["kind"] == "makaut-placement" and d.get("students_placed"):
            extra[d["aishe_code"]].append({"src": "makaut", "year": d["year"], "placed": d["students_placed"], "by_course": d["by_course"],
                                           "by_company": d["by_company"], "url": d.get("source_url")})
        elif d["kind"] == "wbjeeb-profile" and d.get("placement"):
            c = match_name(d.get("name"), by_state["west bengal"], colleges)
            if c:
                extra[c].append({"src": "wbjeeb", "rows": d["placement"], "name": d.get("name"), "url": d.get("source_url"),
                                 "fees_sem_rs": d.get("fees_sem_rs"), "branches": d.get("branches")})
        elif d["kind"] == "hstes-placement":
            c = match_name(d["institute"], by_state["haryana"], colleges)
            if c:
                extra[c].append({"src": "hstes", "course": d["course"], "session": d["session"], "branch": d["branch"],
                                 **{k: d.get(k) for k in ("intake", "appeared", "eligible", "placed", "self_employed", "higher_study")}})

    # Search index: every college, with short forms and old city names for fuzzy search.
    search, states = [], collections.defaultdict(lambda: collections.Counter())
    shards = collections.defaultdict(dict)
    for c, col in colleges.items():
        ranked = [r for r in nirf.get(c, []) if str(r["rank"]).isdigit() and r["category"] != "Innovation"]
        latest = max((r["year"] for r in ranked), default=None)
        top_r = min((r for r in ranked if r["year"] == latest), key=lambda r: (r["category"] != "Overall", int(r["rank"])), default=None)
        best = f'{top_r["year"]} {CATEGORY.get(top_r["category"], top_r["category"])} #{top_r["rank"]}' if top_r else ""
        aka = sorted(set(short_forms(col["name"]) + NICK.get(c, []) + [x for w in col["name"].replace(",", " ").split() for x in CITY.get(w.capitalize(), [])]))
        search.append([c, col["name"], col["district"], col["state"], col["type"] or "", naac.get(c, {}).get("grade", ""), best, " ".join(aka)])
        states[col["state"] or "Not given"][col["district"] or "Not given"] += 1
        vs = sorted(voices.get(c, []), key=lambda v: (ROLE.get(v["role"], 2), -(v["score"] or 0)))[:40]
        prog = [{"programme": (p.get("programmeId") or {}).get("programme"), "discipline": (p.get("discipline") or "").strip(),
                 "level": (p.get("levelId") or {}).get("level"), "intake": p.get("intake"), "mode": (p.get("modeId") or {}).get("mode"),
                 "years": p.get("durationYear")} for p in (programs.get(c) or {}).get("programs") or []]
        shards[shard(c)][c] = {
            **col, "naac": naac.get(c), "nirf": sorted(nirf.get(c, []), key=lambda r: (-r["year"], r["category"])),
            "programs": prog, "programs_note": (programs.get(c) or {}).get("message"), "reddit": vs, "reddit_total": len(voices.get(c, [])),
            "placements_other": extra.get(c, [])}

    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(STATIC, out)
    (out / "data" / "c").mkdir(parents=True)
    dump = lambda p, o: p.write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")))
    dump(out / "data" / "search.json", search)
    dump(out / "data" / "states.json", {s: dict(d.most_common()) for s, d in sorted(states.items())})
    n_reddit = len({v["id"] for vs in voices.values() for v in vs})
    dump(out / "data" / "meta.json", {"colleges": len(colleges), "naac": len(naac), "nirf": len(nirf), "reddit_posts": n_reddit,
                                      "reddit_links": n_links, "top": top, "top_year": top_year})
    for i, d in shards.items():
        dump(out / "data" / "c" / f"{i}.json", d)
    print(f"colleges {len(colleges)}  naac {len(naac)}  nirf {len(nirf)}  reddit posts linked {n_reddit}  links {n_links}")


if __name__ == "__main__":
    build(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))
