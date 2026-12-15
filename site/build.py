"""Build the collegedoor static site from exported hub records and the Reddit tables.

python3 -I site/build.py EXPORT_DIR OUT_DIR
EXPORT_DIR holds aishe.tsv, naac.tsv, nirf.tsv (psql \\copy of record_id, data) and reddit-posts.tsv, reddit-comments.tsv.
Joins: NAAC and NIRF on the AISHE code (exact). Reddit on names and short forms: an indicator, not a certain link.
"""
import collections, html, json, pathlib, re, shutil, subprocess, sys

SHARDS = 256
ROLE = {"about": 0, "compare": 1, "mention": 2}
CATEGORY = {"STATEPUBLICUNIVERSITY": "State Public University", "OPENUNIVERSITY": "Open University", "SKILLUNIVERSITY": "Skill University"}
STATIC = pathlib.Path(__file__).parent / "static"
BOARDS = pathlib.Path(__file__).parent.parent / "docs" / "college-boards.json"
# JoSAA institute names that the fuzzy match misses (other spellings, renamed institutes, departments of a university).
# Each one checked by hand on 2026-12-13 against the AISHE name and state. Names with no sure AISHE entry are left out.
JOSAA = {"Central University of Haryana": "U-0158", "Central University of Rajasthan, Rajasthan": "U-0392", "CU Jharkhand": "U-0204",
         "Chhattisgarh Swami Vivekanada Technical University, Bhilai (CSVTU Bhilai)": "U-0083", "Gati Shakti Vishwavidyalaya, Vadodara": "U-0968",
         "Indian Institute of Information Technology (IIIT), Sri City, Chittoor": "U-0760",
         "Indian Institute of Information Technology(IIIT), Sri City, Chittoor District, Andhra Pradesh": "U-0760",
         "Indian Institute of Information Technology(IIIT), Sri City, Chittoor District, Andra Pradesh": "U-0760",
         "Indian Institute of Information Technology (IIIT)Kota, Rajasthan": "U-0799",
         "Indian Institute of Information Technology Srirangam, Tiruchirappalli": "U-0754",
         "Indian Institute of Information Technology Tiruchirappalli": "U-0754",
         "Indian Institute of Information Technology(IIIT) Dharwad": "U-0803", "Indian Institute of Information Technology(IIIT) Kalyani, West Bengal": "U-0796",
         "Indian Institute of Information Technology(IIIT) Kilohrad, Sonepat, Haryana": "U-0800",
         "Indian Institute of Information Technology(IIIT) Una, Himachal Pradesh": "U-0797",
         "Indian Institute of Information Technology(IIIT), Vadodara, Gujrat": "U-0798", "Indian School of Mines Dhanbad": "U-0205",
         "Institute of Chemical Technology, Mumbai: Indian Oil Odisha Campus, Bhubaneswar": "U-0308",
         "Institute of Technology, Guru Ghasidas Vishwavidyalaya (A Central University), Bilaspur, (C.G.)": "U-0085",
         "School of Studies of Engineering and Technology, Guru Ghasidas Vishwavidyalaya, Bilaspur": "U-0085",
         "International Institute of Information Technology, Naya Raipur": "U-0970",
         "National Institute of Food Technology Entrepreneurship and Management, Sonepat, Haryana": "U-0989",
         "National Institute of Technology Karnataka, Surathkal": "U-0237", "Rajiv Gandhi National Aviation University, Fursatganj, Amethi (UP)": "U-1117",
         "School of Engineering, Tezpur University, Napaam, Tezpur": "U-0056", "Shri Mata Vaishno Devi University, Katra, Jammu & Kashmir": "U-0201",
         "University of Hyderabad": "U-0042", "Institute of Infrastructure, Technology, Research and Management-Ahmedabad": "U-0765",
         "Islamic University of Science and Technology Kashmir": "U-0194",
         "Pt. Dwarka Prasad Mishra Indian Institute of Information Technology, Design & Manufacture Jabalpur": "U-0286",
         "North Eastern Regional Institute of Science and Technology, Nirjuli-791109 (Itanagar),Arunachal Pradesh": "U-0046",
         "Pondicherry Engineering College, Puducherry": "U-1245", "Sant Longowal Institute of Engineering and Technology": "U-0384",
         "Shri G. S. Institute of Technology and Science Indore": "C-36143",
         "National Institute of Electronics and Information Technology, Ajmer (Rajasthan)": "C-71846",
         "J.K. Institute of Applied Physics & Technology, Department of Electronics & Communication, University of Allahabad- Allahabad": "U-0548",
         "Indian Institute of Technology (BHU) Varanasi": "U-0701", "Indian Institute of Technology (ISM) Dhanbad": "U-0205",
         "Birla Institute of Technology, Deoghar Off-Campus": "U-0202", "Birla Institute of Technology, Patna Off-Campus": "U-0202"}
JOSAA_SKIP = {"National Institute of Electronics and Information Technology, Aurangabad (Maharashtra)",   # fuzzy picks NIELIT Patna: wrong
              "National Institute of Electronics and Information Technology, Ropar (Punjab)"}               # two AISHE entries; fuzzy picks Patna
SEATS = ("OPEN", "EWS", "OBC-NCL", "SC", "ST")
LEVEL = {"Under Graduate": "U", "Post Graduate": "P", "Diploma": "D", "Ph.D.": "R", "Integrated": "I", "PG Diploma": "G",
         "Certificate": "C", "M.Phil.": "M"}   # one letter per course level in the search index (app.js LEVELS)
# Maharashtra FRA stream codes (mahafra.org institute list) -> course names. Codes not listed are shown as they are.
FRA_STREAM = {"AA": "Applied Art", "ARCH": "B.Arch", "BBA": "BBA", "BCA": "BCA", "BDES": "B.Des", "BMS": "BMS", "ENGG": "B.E. / B.Tech",
              "ENGGWP": "B.E. / B.Tech (working professionals)", "HM": "Hotel management", "LLB3": "LL.B. (3 years)", "LLB5": "LL.B. (5 years)",
              "MARC": "M.Arch", "MBA": "MBA", "MBAWP": "MBA (working professionals)", "MCA": "MCA", "MCAI": "MCA (integrated)", "ME": "M.E. / M.Tech",
              "MEWP": "M.E. / M.Tech (working professionals)", "MPH": "M.Pharm", "PH": "B.Pharm", "PHARMD": "Pharm.D.",
              "BABM": "B.Sc. Agri-business management", "BIOT": "B.Tech Biotechnology", "BSCA": "B.Sc. Agriculture", "BSCH": "B.Sc. Horticulture",
              "BTECHA": "B.Tech Agricultural engineering", "FOODT": "B.Tech Food technology", "BAMS": "BAMS", "BAMSPG": "MD / MS (Ayurveda)",
              "BDS": "BDS", "BDSPG": "MDS", "BHMS": "BHMS", "BHMSPG": "MD (Homoeopathy)", "BSCN": "B.Sc. Nursing", "MBBS": "MBBS", "MDMS": "MD / MS",
              "MPTH": "MPT (Physiotherapy)", "PBSCN": "Post-basic B.Sc. Nursing", "PT": "BPT (Physiotherapy)", "UNANI": "BUMS (Unani)"}
GRADE = {"A++": 0, "A+": 1, "A": 2, "B++": 3, "B+": 4, "B": 5, "C": 6}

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
        "U-0574": ["ISI Kolkata"], "U-0120": ["Delhi University", "DU"], "U-0575": ["Jadavpur", "JU Kolkata"], "U-0410": ["MNIT"],
        "U-0530": ["MNNIT"], "U-0334": ["VNIT"], "U-0149": ["SVNIT"], "U-0284": ["MANIT"], "U-0108": ["Jamia"], "U-0496": ["AMU"],
        "U-0500": ["BHU"], "U-0217": ["Christ University"], "U-0436": ["Amrita"], "U-0439": ["Anna University"],
        "U-0473": ["SRM", "SRMIST", "SRM Kattankulathur"], "U-0592": ["MAKAUT", "WBUT"], "U-0584": ["IIEST", "BESU"],
        "S-132": ["XLRI", "XLRI Jamshedpur", "Xavier Labour Relations Institute"], "C-1262": ["BMSCE"], "U-1257": ["COEP", "College of Engineering Pune"],
        "U-1450": ["XIMB", "Xavier Institute of Management Bhubaneswar"], "U-0130": ["DA-IICT", "DAIICT", "Dhirubhai Ambani Institute of Information and Communication Technology"],
        "U-0555": ["Graphic Era"]}


def ugc_mark(u):
    """UGC status in one letter for the search index: B = 2(f) and 12B, F = 2(f) only, U = a university in the UGC list."""
    s = (u or {}).get("status") or ""
    return "B" if "12" in s else "F" if "2(f)" in s or "2 (f)" in s else "U" if u and "type" in u else ""


def shard(code):  # same as shardOf() in app.js
    h = 0
    for ch in code:
        h = (h * 31 + ord(ch)) % SHARDS
    return h


def unesc(s):
    return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), s)


def trim_pay(p):
    """Drop a list's highest and average pay when the highest is over 20x the median (a serial number or a misread cell)."""
    # shortcut: 7 lists passed 22x on 2026-12-15 and the next was 13.6x; a real one-off offer that large is hidden too
    if p and p.get("median") and p.get("highest", 0) > 20 * p["median"]:
        return {k: v for k, v in p.items() if k not in ("highest", "average")}
    return p


def worst(old, v, score=False):
    """A seat listed twice in one round: its closing value is the last one allotted (the highest rank, the lowest score)."""
    return v if old is None else (min if score else max)(old, v)


_ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5}


def rkey(d):
    """Order of a counselling round inside its year. NIC round names ('Round 2', 'Special Round 2', 'Mop-Up Round') are distinct
    rounds: the key keeps the name, so two rounds never share a key. Regular rounds come first, then additional and special rounds,
    then spot and mop-up rounds, then stray-vacancy rounds; a second phase comes after the first. Other boards: their own label."""
    if d.get("kind") != "nic-json":
        return (0, d.get("round") or d.get("list") or 1)
    n = d.get("RoundName") or ""
    low = n.lower()
    phase = 2 if re.search(r"phase\W*(?:ii|2)\b|\b2nd phase", low) else 1
    stage = 3 if "stray" in low else 2 if re.search(r"spot|mop", low) else 1 if re.search(r"special|additional", low) else 0
    m = re.search(r"round\W*(?:no\W*)?(\d+|i{1,3}|iv|v)\b", low) or re.search(r"(\d+)", low)
    num = (int(m.group(1)) if m.group(1).isdigit() else _ROMAN[m.group(1)]) if m else 0
    return (1, phase, stage, num, n)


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
    # short words in capitals that are words, not short forms ("Bits LAW College", "Sunder LAL")
    name = re.sub(r"\b(LAW|LAL|RAM|DAS|DEV|SRI|SAI|JAI|OM|ART|ARTS|HI|LOK|DEVI|NATH|SEVA|SEWA|VIDYA|BAL|DEEN|DAYAL|SINGH|LAXMI|KALA|EVAM|AND|OF|THE|FOR)\b",
                  lambda m: m.group(1).capitalize() if m.group(1) not in ("AND", "OF", "THE", "FOR") else m.group(1).lower(), name) if not shouting else name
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


_cand_cache = {}


def _mkey(name):
    """Name for matching: state sources write "Govt.", "Engg." and add "District X"; AISHE mostly does not."""
    n = re.sub(r"[^a-z0-9 ]+", " ", name.lower().replace("&", " and "))
    for short, long in (("govt", "government"), ("engg|eng", "engineering"), ("inst", "institute"), ("tech", "technology"), ("mgmt", "management")):
        n = re.sub(rf"\b(?:{short})\b", long, n)
    return re.sub(r"\b(?:district|distt|dist)\s+\w+", " ", n)


_FILLER = {"of", "and", "the", "for", "at", "in", "sri", "shri", "shree", "smt", "late", "dr", "st", "pandit", "pt", "padmashri", "padmashree", "sou", "sau", "hon", "ble", "honble"}


def _covers(q, name, district=""):
    """The first proper word of the source name is in the AISHE name: "Sai School of Pharmacy" is not "School of Pharmacy",
    "Hari Institute of Technology" is not "Dharam Institute of Technology" (token sort >= 90). Initials ("G.D." for "Gori Devi")
    and spellings ("Shaheed", "Shahid") pass. Found on 2026-12-13; checking every word instead dropped 27 right joins for 3 wrong ones."""
    from rapidfuzz import fuzz
    ws = q.split() + [""]
    w = next((w for w, nxt in zip(ws, ws[1:]) if len(w) >= 3 and w not in _FILLER and nxt != "s" and not w.isdigit()), None)   # not a society prefix ("TES's")
    t = next((t for t in name.split() if t not in _FILLER and not t.isdigit()), "")   # AISHE puts a code before some polytechnics
    target = f"{name} {district}"
    a, b = q.split()[:1], name.split()[:1]
    if a and b and len(a[0]) == len(b[0]) == 1 and a != b:   # "G Singh Law College" is not "A K Singh Law College"
        return False
    return (w is None or w in target.replace(" ", "") or fuzz.partial_ratio(w, target) >= 80
            or fuzz.ratio(w, t) >= 70 or (len(t) <= 3 < len(w) and t[:1] == w[:1]))


def match_name(name, codes, colleges):
    """Institute name from a state source -> one AISHE code in that state, or None. Fuzzy (token sort >= 90), one clear winner."""
    from rapidfuzz import fuzz, process
    if not name:
        return None
    key = (name, id(codes))
    if key not in _match_cache:
        q = _mkey(name)
        if id(codes) not in _cand_cache:   # the cleaned names of one candidate list, made once
            _cand_cache[id(codes)] = (codes, {c: _mkey(colleges[c]["name"]) for c in codes})
        cand = _cand_cache[id(codes)][1]
        hits = process.extract(q, cand, scorer=fuzz.token_sort_ratio, limit=3, score_cutoff=90)
        win = hits[0] if hits and (len(hits) == 1 or hits[1][1] < hits[0][1] - 3) else None
        _match_cache[key] = win[2] if win and _covers(q, win[0], _mkey(colleges[win[2]].get("district") or "")) and _covers(win[0], q) else None
    return _match_cache[key]


def towns(addr):
    """Town names in a postal address ("Kalpetta, Dist. Wayanad - 673 121" -> ["Kalpetta", "Wayanad"]): AISHE often puts the town in the name."""
    parts = [re.sub(r"[-–]?\s*\d{3}\s?\d{3}.*$", "", p).strip(" .-–") for p in re.split(r"[,;]", addr or "")]
    parts = [p for p in parts if p and len(p) < 30 and not re.search(r"(?i)\b(?:road|marg|street|lane|near|opp|campus|no\b|p\.?\s?o\b|tal|teh|via|post|dist)", p)]
    dist = [d.strip() for d in re.findall(r"(?i)\bdist(?:rict|t)?\.?\s*[:-]*\s*([A-Za-z][A-Za-z ]+)", addr or "")]
    return list(dict.fromkeys(parts[:2] + dist))


PCI_STATE = {"dadra and nagar haveli": "The Dadra and Nagar Haveli and Daman and Diu"}   # other PCI state names match AISHE (case aside)
PCI_COURSE = {"degree": "B.Pharm", "degree-conduct": "B.Pharm", "diploma": "D.Pharm", "diploma-conduct": "D.Pharm", "pharm-d": "Pharm.D",
              "pharm-d-pb": "Pharm.D (PB)", "m-pharm": "M.Pharm", "bridge": "B.Pharm (Practice)"}
_PCI_TAIL = re.compile(r"(?i)^(.*\b(?:pharmacy|pharmaceutical sciences?|pharmaceutical education and research|polytechnic|college|institute|"
                       r"university|vidyapeeth|mahavidyalaya|research|sciences|technology|education)\b\.?)(.*)$")


def pci_split(name, state):
    """PCI writes the town after the name with no comma ("Adarsa College Of Pharmacy G Kothapalli E G Distt Andhra Pradesh")
    -> ("Adarsa College Of Pharmacy", "G Kothapalli E G, Kothapalli"): the name up to its last institution word, and the rest as towns."""
    n = re.sub(r"(?i)\s*formerly known as.*$", "", re.sub(r"\s+", " ", name or "")).strip(" ,.-")
    n = re.sub(r"(?i)[\s,.(-]*" + re.escape(state.strip()) + r"\)?$", "", n)
    n = re.split(r"(?i)\s(?:distt?\.?|district|dt\.?)(?:\s|$)", n)[0]
    m = _PCI_TAIL.match(n)
    head, rest = (m.group(1), m.group(2)) if m else (n, "")
    head, rest = head.strip(" ,.-"), re.sub(r"\d{6}", "", rest).strip(" ,.-")
    words = [w for w in re.split(r"[\s,]+", rest) if len(w) >= 4 and not re.match(r"(?i)(?:road|near|post|vill|village|tal|taluka|tq|po)$", w)]
    return head, ", ".join(dict.fromkeys([rest] + words) if rest else [])


def match_place(name, addr, codes, colleges):
    """match_name, then again with each town of the address added to the name."""
    return (match_name(name, codes, colleges) or next((c for t in towns(addr) if (c := match_name(f"{name} {t}", codes, colleges))), None)
            or ("," in (name or "") and match_name(name.rsplit(",", 1)[0], codes, colleges)) or None)   # "X College, Town" where AISHE has "X College"


_U = lambda s: re.sub(r"\b(?:university|vishwavidyalaya|vishwavidyalay|vidyapeeth|of|the|and|state|central)\b", " ", re.sub(r"[^a-z ]", " ", (s or "").lower()))


def link(entries, colleges, by_state, one_to_one=True):
    """Name joins with checks. entries: [{"id", "name", "addr", "state", "univ"}] from one source -> ({id: (code, how)}, stats).
    how: "name+town" (the town in the source address agrees) or "name". Rules, from errors found on 2026-12-13:
    - a name that occurs more than once in the source within a state ("Government College") needs its town to agree;
    - a match on the name alone is dropped when the affiliating universities clearly differ;
    - when two different source colleges land on one AISHE college, only a single town-confirmed one is kept
      (one_to_one=False for fee bodies, which list the wings of one college, such as its MBA wing, under separate codes)."""
    from rapidfuzz import fuzz, process
    key = lambda e: (e["state"], " ".join(sorted(_mkey(e["name"] or "").split())))   # word order does not make a different name
    seen = collections.Counter(key(e) for e in entries)
    got, stats = {}, collections.Counter()
    for e in entries:
        codes = by_state[(e["state"] or "").strip().lower()]
        generic = seen[key(e)] > 1
        code, how = (None if generic else match_name(e["name"], codes, colleges)), "name"
        if code and len(process.extract(_mkey(e["name"]), _cand_cache[id(codes)][1], scorer=fuzz.partial_ratio, score_cutoff=100, limit=3)) == 3:
            code, generic = None, True   # the name is part of 3 or more AISHE names here ("Government College"): a town must agree
        if not code:
            code = next((c for t in towns(e.get("addr")) if (c := match_name(f"{e['name']} {t}", codes, colleges))
                         and fuzz.partial_ratio(_mkey(t), _mkey(f'{colleges[c]["name"]} {colleges[c].get("district") or ""}')) >= 85), None)   # the town is really there
            how = "name+town"
        if not code and not generic and "," in (e["name"] or ""):
            code, how = match_name(e["name"].rsplit(",", 1)[0], codes, colleges), "name"
        if not code:
            stats["no match" if not generic else "same name, no town"] += 1
            continue
        u1, u2 = _U(e.get("univ")), _U(colleges[code].get("university"))
        if how == "name" and u1.strip() and u2.strip() and fuzz.token_set_ratio(u1, u2) < 60:
            stats["university differs"] += 1
            continue
        got[e["id"]] = (code, how, _mkey(e["name"] or "") + "|" + _mkey(e.get("addr") or ""))
    by_code = collections.defaultdict(list)
    for i, (c, how, ident) in got.items():
        by_code[c].append((i, how, ident))
    for c, ls in by_code.items():
        if one_to_one and len({x[2] for x in ls}) > 1:   # two different source colleges on one AISHE college
            sure = [x for x in ls if x[1] == "name+town"]
            keep = {x[0] for x in sure if x[2] == sure[0][2]} if len({x[2] for x in sure}) == 1 else set()
            for i, _, _ in ls:
                if i not in keep:
                    del got[i]; stats["two on one college"] += 1
    stats["linked"] = len(got)
    return {i: (c, how) for i, (c, how, _) in got.items()}, stats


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
    town_of = lambda n: (n or "").rsplit(",", 1)[1] if "," in (n or "") else ""   # "X College, Town" -> "Town"
    plc = list(rows(exp / "placements.tsv"))
    wb_link, _ = link([{"id": rid, "name": d.get("name"), "addr": town_of(d.get("name")), "state": "West Bengal", "univ": d.get("university")}
                       for rid, d in plc if d["kind"] == "wbjeeb-profile"], colleges, by_state)
    hs_names = {d["institute"] for rid, d in plc if d["kind"] == "hstes-placement"}
    hs_link, _ = link([{"id": n, "name": n, "addr": town_of(n), "state": "Haryana"} for n in hs_names], colleges, by_state)
    for rid, d in plc:
        if d["kind"] == "makaut-placement" and d.get("students_placed"):
            extra[d["aishe_code"]].append({"src": "makaut", "year": d["year"], "placed": d["students_placed"], "by_course": d["by_course"],
                                           "by_company": d["by_company"], "url": d.get("source_url")})
        elif d["kind"] == "wbjeeb-profile" and d.get("placement"):
            c = wb_link.get(rid, (None,))[0]
            if c:
                extra[c].append({"src": "wbjeeb", "rows": d["placement"], "name": d.get("name"), "url": d.get("source_url"),
                                 "fees_sem_rs": d.get("fees_sem_rs"), "branches": d.get("branches")})
        elif d["kind"] == "hstes-placement":
            c = hs_link.get(d["institute"], (None,))[0]
            if c:
                extra[c].append({"src": "hstes", "course": d["course"], "session": d["session"], "branch": d["branch"],
                                 **{k: d.get(k) for k in ("intake", "appeared", "eligible", "placed", "self_employed", "higher_study")}})

    # Placement tables from the college's own website (placement-web: counts and pay, no names). Shown on the college whose site it is only:
    # a site that many colleges share (gfgc.kar.nic.in: 191) cannot say which college a list belongs to.
    n_web = 0
    for rid, d in rows(exp / "placement-web.tsv"):
        seen, tabs = set(), []
        most = lambda o, k: dict(sorted((o or {}).items(), key=lambda x: -x[1])[:k])   # jsonb does not keep the order
        for t in d.get("tables") or []:
            if t["shape"] in ("years", "courses") and not any(k in r for r in t["rows"] for k in
                                                              ("placed", "offers", "highest_lpa", "average_lpa", "median_lpa")):
                continue   # class sizes only (a "student profile"): no placement figure
            t = {**t, "by_company": most(t.get("by_company"), 5), "by_course": most(t.get("by_course"), 8)}
            t["pay_lpa"] = trim_pay(t.get("pay_lpa"))
            sig = json.dumps({k: v for k, v in t.items() if k != "url"}, sort_keys=True)
            if sig not in seen:   # the same list on a page and in its PDF
                seen.add(sig)
                tabs.append(t)
        if tabs and d["aishe_code"] in colleges:
            n_web += 1
            extra[d["aishe_code"]].append({"src": "web", "tables": tabs[:8]})
    print(f"placement pages: {n_web} colleges with a table")

    # JoSAA (IITs, NITs, IIITs, GFTIs): the last round of each year, gender-neutral seats. Institute name -> AISHE code (indicator).
    every, jcode, cells = list(colleges), {}, collections.defaultdict(dict)
    for k, d in rows(exp / "josaa.tsv"):
        if d.get("gender") != "Gender-Neutral" or d["institute"] in JOSAA_SKIP:
            continue
        inst = d["institute"]
        if inst not in jcode:
            jcode[inst] = JOSAA.get(inst) or match_name(inst, every, colleges)
        if not jcode[inst]:
            continue
        cell = cells[(jcode[inst], inst, d["program"], d["quota"])]
        y, r = d["year"], d["round"]
        if y not in cell or r > cell[y][0]:
            cell[y] = (r, {})
        if r == cell[y][0]:
            cell[y][1][d["seat_type"]] = d["closing_rank"]
    josaa = collections.defaultdict(list)
    for (c, inst, prog, quota), years in cells.items():
        last = max(years)
        josaa[c].append({"institute": inst, "program": prog, "quota": quota, "open": {y: v[1].get("OPEN") for y, v in sorted(years.items())},
                         "year": last, "round": years[last][0], "latest": {st: years[last][1].get(st) for st in SEATS}})
    num = lambda v: int(re.sub(r"\D", "", v or "") or 10**9)
    for c in josaa:
        josaa[c].sort(key=lambda r: (-r["year"], num(r["latest"]["OPEN"])))
    miss = sorted(i for i, c in jcode.items() if not c)
    print(f"josaa: {len(jcode) - len(miss)} of {len(jcode)} institutes matched; not matched: {miss}")
    (out.parent / "josaa-matches.tsv").write_text("".join(f"{i}\t{c}\t{colleges[c]['name']}\n" for i, c in sorted(jcode.items()) if c))

    # College predictor (predict.html): every JoSAA seat of the latest year with its last-round closing rank, round 1 of that year
    # and the last round of the year before. "P" ranks are from the preparatory list and are left out.
    jr = collections.defaultdict(dict)   # (inst, prog, quota, seat, gender) -> {(year, round): rank}
    for k, d in rows(exp / "josaa.tsv"):
        if re.fullmatch(r"\d+", d.get("closing_rank") or "") and d["gender"] != "NA":
            jr[(d["institute"], d["program"], d["quota"], d["seat_type"], d["gender"][0])][(d["year"], d["round"])] = int(d["closing_rank"])
    py = max((y for v in jr.values() for y, _ in v), default=None)
    inst_i, prog_i, prows = {}, {}, []
    for (inst, prog, quota, seat, g), v in sorted(jr.items()):
        last = max((r for y, r in v if y == py), default=None)
        if last is None:
            continue
        prev = max((r for y, r in v if y == py - 1), default=None)
        if inst not in inst_i:
            c = jcode.get(inst)
            inst_i[inst] = [len(inst_i), inst, c, colleges[c]["state"] if c else "",
                            "adv" if re.match(r"Indian Institute of Technology\b", inst) else "main"]
        prog_i.setdefault(prog, len(prog_i))
        prows.append([inst_i[inst][0], prog_i[prog], quota, seat, g, v[(py, last)], last, v.get((py, 1)), v.get((py - 1, prev)) if prev else None])
    predict = {"year": py, "inst": [x[1:] for x in sorted(inst_i.values())], "prog": list(prog_i), "rows": prows}
    print(f"predictor: {len(prows)} seats of {len(inst_i)} institutes, {py}")

    # NEET-UG predictor: MCC all-India counselling, closing rank after round 3 (the last main round) per seat group,
    # with round 1 of that year and round 3 of the year before. Quotas open to every candidate only.
    NEET_Q = ["All India", "Open Seat Quota", "Deemed/Paid Seats Quota", "B.Sc Nursing All India"]
    mcc = collections.defaultdict(dict)    # (institute key, quota, course, category) -> {(year, round): closing}
    mname = {}
    for k, d in rows(exp / "mcc.tsv"):
        if d.get("quota") in NEET_Q:
            mcc[(d["institute_key"], d["quota"], d["course"], d["category"])][(d["year"], d["round"])] = d["closing_rank"]
            mname[d["institute_key"]] = d["institute"]
    states_l = sorted(by_state, key=len, reverse=True)
    def mcc_state(addr):   # the state is near the end of the address: "..., Delhi (NCT), 110029"
        a = re.sub(r"\s+", " ", addr.lower()).replace("(nct)", "").replace("&", "and")
        return next((st for st in states_l if re.search(rf"\b{re.escape(st)}\b", a[-80:])), None)
    d_state = collections.defaultdict(set)   # AISHE district -> states: a town that is a district names the state
    for col in colleges.values():
        if col.get("district"):
            d_state[col["district"].strip().lower()].add(col["state"].lower())
    def town_state(n):
        hits = {st for part in n.split(",")[1:3] for st in d_state.get(part.strip().lower(), ())}
        return hits.pop() if len(hits) == 1 else None
    mcc_name = lambda n: re.sub(r"^AIIMS\b", "All India Institute of Medical Sciences", n.split(",")[0])
    # one_to_one off: one college has several name forms across the years (address text changes)
    m_link, m_stats = link([{"id": ik, "name": mcc_name(n), "addr": n, "state": mcc_state(n) or town_state(n) or ""} for ik, n in mname.items()],
                           colleges, by_state, one_to_one=False)
    _letters = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    _GEN = {"government", "govt", "medical", "college", "institute", "of", "and", "sciences", "science", "the", "dr", "shri", "sri", "hospital",
            "dental", "research", "aiims", "all", "india", "nursing", "gmc", "gmers", "district", "&"}
    def m_town_ok(ik, code):   # close spellings pass match_name ("Thiruvarur" / "Thiruvallur"): the town or first proper word must be there exactly
        n, c = mname[ik], colleges[code]
        hay = _letters(f'{c["name"]} {c.get("district") or ""}')
        parts = [x.strip() for x in n.split(",")]
        first = next((w for w in re.findall(r"[a-z]+", parts[0].lower()) if w not in _GEN and len(w) > 2), "")
        return any(x and _letters(x) in hay for x in (parts[1] if len(parts) > 1 else "", first))
    m_link = {ik: v for ik, v in m_link.items() if m_town_ok(ik, v[0])}
    ny = max((y for v in mcc.values() for y, r in v if r == 3), default=None)
    n_inst, nrows = {}, []
    for (ik, quota, course, cat), v in sorted(mcc.items()):
        if (ny, 3) not in v:
            continue
        if ik not in n_inst:
            n_inst[ik] = [len(n_inst), mname[ik], m_link.get(ik, (None,))[0]]
        nrows.append([n_inst[ik][0], NEET_Q.index(quota), course, cat, v[(ny, 3)], v.get((ny, 1)), v.get((ny - 1, 3))])
    neet = {"year": ny, "quotas": NEET_Q, "inst": [x[1:] for x in sorted(n_inst.values())], "rows": nrows}

    # MHT-CET predictor: Maharashtra CET Cell CAP cut-offs. Per seat (choice code + category code): the lowest closing percentile over
    # the CAP rounds of the latest year, round 1 of that year and the lowest of the year before. Defence, orphan, minority and TFWS seats
    # need proofs of status and are left out.
    mh_pct = collections.defaultdict(dict)    # (choice code, seat code) -> {(year, round): percentile}
    ai_pct = collections.defaultdict(dict)    # choice code -> {(year, round): (percentile, exam)}
    mh_info = {}
    for k, d in rows(exp / "mhtcet.tsv"):
        code = d["choice_code"]
        if d["list"] == "AI":
            ai_pct[code][(d["year"], d["round"])] = (d["percentile"], d.get("exam"))
            mh_info.setdefault(code, {"institute_code": d["institute_code"], "institute": d["institute"]})
            continue
        mh_info[code] = {x: d.get(x) for x in ("institute_code", "institute", "course", "home_university", "status")}
        for lv in d["levels"]:
            for st in lv["stages"]:
                for sc, (_, pc) in st["cutoff"].items():
                    if not re.match(r"(DEF|ORPHAN|MI$|TFWS)", sc):
                        old_ = mh_pct[(code, sc)].get((d["year"], d["round"]))
                        mh_pct[(code, sc)][(d["year"], d["round"])] = pc if old_ is None else min(old_, pc)
    my = max((y for v in mh_pct.values() for y, _ in v), default=None)
    mi_names = {}
    for code, inf in mh_info.items():
        mi_names.setdefault(inf["institute_code"], inf["institute"])
    n_link, mh_stats = link([{"id": n, "name": n, "addr": town_of(n), "state": "Maharashtra"} for n in set(mi_names.values())], colleges, by_state)
    mh_link = {ic: n_link[n] for ic, n in mi_names.items() if n in n_link}
    m_inst, m_course, m_hu, mrows, arows = {}, {}, {}, [], []
    def mi(code):
        ic = mh_info[code]["institute_code"]
        if ic not in m_inst:
            m_inst[ic] = [len(m_inst), mi_names[ic], mh_link.get(ic, (None,))[0]]
        return m_inst[ic][0]
    for (code, sc), v in sorted(mh_pct.items()):
        latest = [pc for (y, r), pc in v.items() if y == my]
        if not latest or not mh_info[code].get("course"):
            continue
        prev = [pc for (y, r), pc in v.items() if y == my - 1]
        inf = mh_info[code]
        mrows.append([mi(code), m_course.setdefault(inf["course"], len(m_course)), m_hu.setdefault(inf.get("home_university") or "", len(m_hu)),
                      sc, min(latest), v.get((my, 1)), min(prev) if prev else None])
    for code, v in sorted(ai_pct.items()):
        latest = [x for (y, r), x in v.items() if y == my]
        if not latest or not mh_info.get(code, {}).get("course"):
            continue
        prev = [x[0] for (y, r), x in v.items() if y == my - 1]
        lo = min(latest)
        arows.append([mi(code), m_course.setdefault(mh_info[code]["course"], len(m_course)), lo[1], lo[0], v.get((my, 1), (None,))[0], min(prev) if prev else None])
    # WBJEE predictor (NIC opening / closing rank report): WBJEE seats only (JEE(Main) seats in Bengal use the JEE Main rank),
    # closing rank of the last round of the latest year, round 1, and the last round of the year before. TFW seats need an income proof.
    wb = collections.defaultdict(dict)    # (institute, program, quota, category) -> {(year, round): closing}
    for k, d in rows(exp / "counselling.tsv"):   # board 13411 of the NIC JSON service (project collegedoor-nic)
        if d.get("board") == "nic-13411" and d.get("SeatTypeName") == "WBJEE Seats" and d.get("Category") != "Tuition Fee Waiver" and isinstance(d.get("closing_rank"), int):
            wb[(d["InstituteName"], d["ProgramName"], d["QuotaName"], d["Category"])][(d["year"], int(re.sub(r"\D", "", d["RoundName"]) or 0))] = d["closing_rank"]
    wy = max((y for v in wb.values() for y, _ in v), default=None)
    w_names = {k[0] for k in wb}
    w_link, w_stats = link([{"id": n, "name": n, "addr": town_of(n), "state": "West Bengal"} for n in w_names], colleges, by_state)
    w_inst, w_prog, wrows = {}, {}, []
    for (inst, prog, quota, cat), v in sorted(wb.items()):
        last = max((r for y, r in v if y == wy), default=None)
        if last is None:
            continue
        prev = max((r for y, r in v if y == wy - 1), default=None)
        if inst not in w_inst:
            w_inst[inst] = [len(w_inst), inst, w_link.get(inst, (None,))[0]]
        wrows.append([w_inst[inst][0], w_prog.setdefault(prog, len(w_prog)), quota, cat, v[(wy, last)], last, v.get((wy, 1)), v.get((wy - 1, prev)) if prev else None])
    wbjee = {"year": wy, "inst": [x[1:] for x in sorted(w_inst.values())], "prog": list(w_prog), "rows": wrows}
    print(f"wbjee predictor: {len(wrows)} seats of {len(w_inst)} institutes, {wy}; {sum(1 for x in w_inst.values() if x[2])} linked; {dict(w_stats)}")
    # State counselling predictors from the cut-off PDFs (KCET, KEAM, ACPC Gujarat, Gujarat UG medical, Bihar UGEAC / UGMAC).
    # One table per exam: [institute, course, seat, female only, closed on the category rank, close, round 1, the year before].
    # Only seats open to every candidate of the state with a category are kept: special reservations (Kannada medium, rural,
    # Hyderabad-Karnataka, TFWS, ex-servicemen, PH, management, NRI, dependent and E- quotas) are left out.
    KEAM_C = {"SM": "State merit", "EW": "EWS", "EZ": "Ezhava", "MU": "Muslim", "BH": "Other backward Hindu", "LA": "Latin Catholic and Anglo-Indian",
              "DV": "Dheevara", "VK": "Viswakarma", "BX": "Other backward Christian", "KN": "Kudumbi", "KU": "Kusavan", "SC": "SC", "ST": "ST"}
    BR_C = {"UR": "Unreserved", "EWS": "EWS", "BC": "BC", "EBC": "EBC", "SC": "SC", "ST": "ST"}
    ST_EX = {
        "kcet": {"name": "KCET: Karnataka engineering", "state": "Karnataka", "rank": "KCET engineering rank", "open": "GM",
                 "cats": {"GM": "General merit", "1": "Category 1", "2A": "2A", "2B": "2B", "3A": "3A", "3B": "3B", "SC": "SC", "ST": "ST"},
                 "src": '<a href="https://cetonline.karnataka.gov.in/kea/" rel="noopener">Karnataka Examinations Authority</a> allotment cut-off ranks (general seats; Kannada medium, rural and Hyderabad-Karnataka seats are not shown)'},
        "keam": {"name": "KEAM: Kerala engineering", "state": "Kerala", "rank": "KEAM engineering rank", "open": "SM", "cats": KEAM_C,
                 "src": '<a href="https://cee.kerala.gov.in/" rel="noopener">Commissioner for Entrance Examinations, Kerala</a> last rank lists'},
        "keam-med": {"name": "KEAM: Kerala MBBS and BDS", "state": "Kerala", "rank": "Kerala medical rank (from NEET)", "open": "SM", "cats": KEAM_C,
                     "src": '<a href="https://cee.kerala.gov.in/" rel="noopener">Commissioner for Entrance Examinations, Kerala</a> last rank lists'},
        "acpc": {"name": "ACPC: Gujarat engineering", "state": "Gujarat", "rank": "ACPC merit rank (GUJCET)", "open": "GEN",
                 "cats": {"GEN": "General", "EWS": "EWS", "SEBC": "SEBC", "SC": "SC", "ST": "ST"},
                 "src": '<a href="https://acpc.gujarat.gov.in/" rel="noopener">ACPC Gujarat</a> last admitted ranks (GUJCET merit seats; JEE Main based seats, TFWS, ex-servicemen and PH seats are not shown)'},
        "gjmed": {"name": "Gujarat MBBS and BDS (state quota)", "state": "Gujarat", "rank": "NEET all-India rank", "open": "OPEN",
                  "cats": {"OPEN": "Open", "EWS": "EWS", "SEBC": "SEBC", "SC": "SC", "ST": "ST"},
                  "src": '<a href="https://medadmgujarat.ncode.in/" rel="noopener">Admission Committee for Professional UG Medical Courses, Gujarat</a> last ranks (government quota seats)'},
        "ugeac": {"name": "UGEAC: Bihar engineering", "state": "Bihar", "rank": "UGEAC rank (unreserved list)", "open": "UR", "cats": BR_C,
                  "src": '<a href="https://bceceboard.bihar.gov.in/" rel="noopener">BCECE Board</a> opening and closing ranks. Category seats close on the category rank'},
        "ugmac": {"name": "UGMAC: Bihar MBBS and BDS", "state": "Bihar", "rank": "NEET all-India rank", "open": "UR", "cats": BR_C,
                  "src": '<a href="https://bceceboard.bihar.gov.in/" rel="noopener">BCECE Board</a> opening and closing ranks (stray rounds are not shown)'},
        "mp": {"name": "MP DTE: Madhya Pradesh engineering", "state": "Madhya Pradesh", "rank": "JEE Main common rank (CRL)", "open": "UR",
               "cats": {"UR": "Unreserved", "EWS": "EWS", "OBC": "OBC", "SC": "SC", "ST": "ST"},
               "src": '<a href="https://dte.mponline.gov.in/" rel="noopener">DTE Madhya Pradesh</a> opening and closing ranks (JEE Main rounds; tuition fee waiver seats, special categories and the qualifying-exam round are not shown)'},
    }
    # Other counselling, with their settings taken from the records: boards on the NIC counselling service (one exam per board and
    # programme group), CLAT (cut-off rank tables of the NLU allotment lists), IMU CET (rank range per allotment list) and IPMAT.
    GEN_EX = {}
    NIC_SCORE = {"10501", "13801"}   # CCMT (GATE score) and CCMN close on a score: higher is better
    NIC_HOME = {"113": "Chandigarh", "116": "Delhi", "129": "Uttar Pradesh", "130": "Uttar Pradesh", "131": "Uttar Pradesh", "146": "Uttar Pradesh",
                "134": "West Bengal", "147": "Chhattisgarh", "148": "Chhattisgarh", "157": "Chhattisgarh"}   # state boards: where most of their institutes are
    IMU_CAMPUS = {"CHE": "Chennai", "MUM": "Mumbai Port", "NVMUM": "Navi Mumbai", "KOL": "Kolkata", "VP": "Visakhapatnam", "CCN": "Kochi"}
    IMU_PROG = {"BSC": "B.Sc. Nautical Science", "DNS": "Diploma in Nautical Science", "BTME": "B.Tech Marine Engineering",
                "BTNAOE": "B.Tech Naval Architecture and Ocean Engineering", "BTNASB": "B.Tech Naval Architecture and Shipbuilding",
                "MBAITLM": "MBA International Transportation and Logistics Management", "MBAPSM": "MBA Port and Shipping Management"}
    CLAT_PROG = {"BALLB": "B.A. LL.B. (Hons.)", "BScLLB": "B.Sc. LL.B. (Hons.)", "BBALLB": "B.B.A. LL.B. (Hons.)", "BComLLB": "B.Com. LL.B. (Hons.)"}

    def gen(ex, **cfg):
        GEN_EX.setdefault(ex, {"state": "", "open": None, "cats": None, **cfg})
        return ex

    def st_seats(d):   # one record -> (exam, institute, course, seat, female only, by category rank, close)
        b, r = d.get("board"), d.get("ranks") or {}
        if b == "kcet" and d.get("list") == "R":
            for c, v in r.items():
                seat = "GM" if c == "GM" else c[:-1] if c.endswith("G") and c[:-1] in ST_EX["kcet"]["cats"] else None
                if seat:
                    yield "kcet", (d["college_code"], d["college"]), d["course"], seat, 0, 0, v
        elif b == "keam":
            ex = "keam-med" if d.get("stream") == "med" else "keam"
            for c, v in r.items():
                if c in KEAM_C:
                    yield ex, (d["college_code"], d["college"]), d["course"], c, 0, 0, v
        elif b == "acpc" and d.get("exam") == "GUJCET" and d.get("category") in ST_EX["acpc"]["cats"]:
            yield "acpc", (d["institute"],) * 2, d["course"], d["category"], 0, 0, d["rank"]
        elif b == "gjmed" and d.get("quota") == "GQ":
            for c, v in r.items():
                yield "gjmed", (d["label"], d["institute"]), {"MEDICAL": "MBBS", "DENTAL": "BDS"}.get(d.get("course"), d.get("course")), c, 0, 0, v
        elif b in ("ugeac", "ugmac") and d.get("category") in BR_C and "stray" not in (d.get("stage") or "").lower():
            fem, ur = int(d.get("seat_type") == "Female"), d["category"] == "UR"
            v = r.get("neet_close") if b == "ugmac" else r.get("ur_close") if ur else r.get("cat_close")
            if v:
                yield b, (d["institute"],) * 2, d["course"], d["category"], fem, int(b == "ugeac" and not ur), v
        elif b == "mp" and d.get("fw") == "N" and "Qualifying" not in (d.get("stage") or ""):
            m = re.fullmatch(r"(UR|OBC|SC|ST|EWS)(?:/X/(OP|F))?(?: \(After Conversion\))?", d.get("category") or "")
            if m:
                yield "mp", (d["institute"],) * 2, d["branch"], m.group(1), int(m.group(2) == "F"), 0, d["closing_rank"]
        elif d.get("kind") == "nic-json" and d.get("closing_rank") and not d.get("rank_rounded") and d.get("Category") and d["board"] != "nic-13411":   # WBJEE: own mode
            pre = d["board_id"][:5]
            name = re.sub(r"\s*-?\s*\b20\d\d(-\d\d)?\b|\s*\[[^\]]*CODE[^\]]*\]", "", d.get("board_name") or "")
            name = re.sub(r"\s*-\s*Counselling$|,\s*Session$", "", name)
            name = " ".join(name.split()).strip(" -") or pre
            if pre[:3] in ("148", "157") and not re.search(r"Chhattisgarh|\bCG\b", name):   # "Master of Pharmacy (M. Pharmacy)"
                name = f"Chhattisgarh: {name}"
            ex = gen(f"nic-{pre}", name=name, rank="Score used by this counselling (higher is better)" if pre in NIC_SCORE else "Rank used by this counselling",
                     score=pre in NIC_SCORE, home=NIC_HOME.get(pre[:3], ""), src=f'<a href="https://admissions.nic.in/" rel="noopener">{html.escape(name)}</a> opening and closing ranks (NIC counselling service)')
            prog = d.get("ProgramName") or ""
            course = " · ".join(x for x in (prog, d.get("StreamName") if d.get("StreamName") and d["StreamName"] not in prog else "",
                                             d.get("QuotaName"), d.get("SeatTypeName"), d.get("groupName")) if x)
            yield ex, (d["InstituteName"],) * 2, course, d["Category"], int("female" in (d.get("GenderName") or "").lower() and "male" not in d["GenderName"].lower().replace("female", "")), 0, d["closing_rank"]
        elif d.get("kind") == "clat" and d.get("air_cutoff"):
            ex = gen(f"clat-{d['level'].lower()}", name=f"CLAT {d['level']}: National Law Universities", rank="CLAT all-India rank (AIR)", open="General",
                     src='<a href="https://consortiumofnlus.ac.in/" rel="noopener">Consortium of NLUs</a> allotment lists (cut-off rank tables)')
            m = re.search(r"(BA|BSc|BBA|BCom)LLB", d.get("program_file") or "")
            course = CLAT_PROG[m.group(1) + "LLB"] if m else "B.A. LL.B. (Hons.)" if d["level"] == "UG" else "LL.M."
            seat = d["code"] + (" (horizontal)" if d["part"] == "horizontal" else "")
            GEN_EX[ex].setdefault("labels", {})[seat] = d["reservation"] + (" (horizontal)" if d["part"] == "horizontal" else "")
            yield ex, (d["institute"],) * 2, course, seat, 0, 0, d["air_cutoff"]
        elif d.get("kind") == "imu" and d.get("allotted_category") and not d.get("special_state") and "_SS_" not in d.get("source_url", ""):
            lv = d["level"]
            ex = gen(f"imu-{lv.lower()}", name=f"IMU CET: Indian Maritime University {lv}", rank="IMU CET rank", open="UR", agg="max",
                     src='<a href="https://www.imu.edu.in/" rel="noopener">Indian Maritime University</a> allotment lists (the highest rank allotted in each list)')
            m = re.fullmatch(r"(BBA ?\(.+?\)) at (.+)", d["programme"])
            code, campus = (m.group(1), m.group(2)) if m else d["programme"].rsplit("-", 1)
            inst = f"Indian Maritime University, {IMU_CAMPUS.get(campus, campus)}"
            yield ex, (inst,) * 2, IMU_PROG.get(code, code), d["allotted_category"], 0, 0, d["max_rank"]
        elif d.get("kind") == "ipmat":
            if d["table"] == "rohtak-cutoff":
                ex = gen("ipmat-rohtak", name="IPMAT: IIM Rohtak (interview shortlist)", rank="IPMAT Rohtak marks", score=True, open="General",
                         src='<a href="https://www.iimrohtak.ac.in/" rel="noopener">IIM Rohtak</a> IPM aptitude test summary (minimum marks for the interview shortlist)')
                yield ex, ("IIM Rohtak",) * 2, "Integrated Programme in Management", d["category"], 0, 0, d["cutoff_marks"]
            elif d["table"] == "indore-ats":
                ex = gen("ipmat-indore", name="IPMAT: IIM Indore (aptitude test score)", rank="IPMAT Indore aptitude test score (ATS)", score=True, open="General",
                         src='<a href="https://iimidr.ac.in/" rel="noopener">IIM Indore</a> RTI summary (lowest aptitude test score among candidates who met the sectional cut-offs)')
                yield ex, ("IIM Indore",) * 2, "Integrated Programme in Management", d["category"], 0, 0, d["min_ats"]

    st_v = collections.defaultdict(dict)   # (exam, institute key, course, seat, female, catrank) -> {(year, round): close}
    st_name = {}   # (exam, institute key) -> the name in the latest list (KCET, KEAM and Gujarat medical key on the college code)
    recs = [(k, d | {"round": rkey(d)}) for f in ("state-cutoffs.tsv", "counselling.tsv") for k, d in rows(exp / f)]
    for k, d in sorted(recs, key=lambda kd: (kd[1]["year"], kd[1]["round"])):
        for ex, (ik, inst), course, seat, fem, cr, v in st_seats(d):
            st_name[(ex, ik)] = " ".join(inst.split())
            cell = st_v[(ex, ik, " ".join(course.split()), seat, fem, cr)]
            cell[(d["year"], d["round"])] = worst(cell.get((d["year"], d["round"])), v, {**ST_EX, **GEN_EX}[ex].get("score"))
    state = {"exams": {}, "inst": [], "course": [], "rows": {}}
    s_inst, s_course = {}, {}
    for ex, cfg in {**ST_EX, **GEN_EX}.items():
        keys = [k for k in st_v if k[0] == ex]
        if not keys:
            continue
        if cfg["cats"] is None:   # the categories found, most seats first; "open" is the one every candidate can take
            n = collections.Counter(k[3] for k in keys)
            cfg["cats"] = {c: cfg.get("labels", {}).get(c, c) for c, _ in n.most_common()}
            cfg["open"] = cfg["open"] or next((c for c in ("OPEN", "Open", "GEN", "General", "GN", "UR", "OP", "Unreserved") if c in n), None)
            if cfg["open"] in cfg["cats"]:
                cfg["cats"] = {cfg["open"]: cfg["cats"].pop(cfg["open"]), **cfg["cats"]}
        sy = max(y for k in keys for y, _ in st_v[k])
        names = sorted({st_name[(ex, k[1])] for k in keys if any(y == sy for y, _ in st_v[k])})
        st_of = lambda n: cfg["state"] or next((st for st in by_state if st and len(st) > 3 and re.search(rf"\b{re.escape(st)}\W*$", n.lower())), cfg.get("home", ""))   # "..., Coimbatore, Tamil Nadu", else the board's state
        s_link, s_stats = link([{"id": n, "name": n, "addr": town_of(n), "state": st_of(n)} for n in names], colleges, by_state)
        out_rows = []
        for k in sorted(keys):
            v = st_v[k]
            last = max((r for y, r in v if y == sy), default=None)
            if last is None:
                continue
            prev = max((r for y, r in v if y == sy - 1), default=None)
            first = min(r for y, r in v if y == sy)
            name = st_name[(ex, k[1])]
            if name not in s_inst:
                s_inst[name] = len(s_inst); state["inst"].append([name, s_link.get(name, (None,))[0]])
            close = max(x for (y, _), x in v.items() if y == sy) if cfg.get("agg") == "max" else v[(sy, last)]
            out_rows.append([s_inst[name], s_course.setdefault(k[2], len(s_course)), k[3], k[4], k[5], close,
                             v[(sy, first)] if first != last else None, v[(sy - 1, prev)] if prev is not None else None])
        state["exams"][ex] = {"name": cfg["name"], "state": cfg["state"], "rank": cfg["rank"], "open": cfg["open"], "year": sy,
                              "cats": list(cfg["cats"].items()), "src": cfg["src"], "fem": any(r[3] for r in out_rows),
                              **({"score": True} if cfg.get("score") else {})}
        state["rows"][ex] = out_rows
        print(f"{ex} predictor: {len(out_rows)} seats of {len(names)} institutes, {sy}; {sum(1 for n in names if n in s_link)} linked; {dict(s_stats)}")
    state["course"] = list(s_course)
    mht = {"year": my, "inst": [x[1:] for x in sorted(m_inst.values())], "course": list(m_course), "hu": list(m_hu), "rows": mrows, "ai": arows}
    print(f"mhtcet predictor: {len(mrows)} state seats, {len(arows)} all-India seats, {len(m_inst)} institutes, {my}; "
          f"{sum(1 for x in m_inst.values() if x[2])} linked; {dict(mh_stats)}")
    print(f"neet predictor: {len(nrows)} seat groups of {len(n_inst)} institutes, {ny}; {sum(1 for x in n_inst.values() if x[2])} linked; {dict(m_stats)}")

    # NMC: MBBS seats and PG courses of medical colleges, matched by name inside the state (indicator).
    nmc_ug, nmc_pg = {}, collections.defaultdict(list)
    nmc_rows = list(rows(exp / "nmc.tsv"))
    first = {(d.get("college_id"), d.get("state_name")): d for k, d in nmc_rows}
    nmc_link, nmc_stats = link([{"id": key, "name": d.get("college_name"), "addr": town_of(d.get("college_name")), "state": d.get("state_name"),
                                 "univ": d.get("university_name")} for key, d in first.items()], colleges, by_state)
    nmc_code = {key: nmc_link.get(key, (None,))[0] for key in first}
    for k, d in nmc_rows:
        c = nmc_code[(d.get("college_id"), d.get("state_name"))]
        if not c:
            continue
        if d["kind"] == "nmc-ug":
            nmc_ug[c] = {"seats": d.get("approved_seat"), "since": d.get("year_of_inception_of_college") or d.get("inception_year"),
                         "mgmt": d.get("management_type"), "status": (d.get("recognition_status") or "")[:400], "updated": d.get("updated_date"),
                         "name": d.get("college_name")}
        else:
            nmc_pg[c].append({"course": d.get("course_name"), "type": d.get("course_type"), "seats": d.get("approved_seat")})
    print(f"nmc: {len(nmc_ug)} MBBS colleges and {len(nmc_pg)} PG colleges matched of {len(nmc_code)} NMC colleges; {dict(nmc_stats)}")

    # PCI: approved pharmacy courses and intake, matched by name inside the state (indicator). One PCI code is in several lists.
    pci_rows = list(rows(exp / "pci.tsv"))
    pci_first = {}
    for k, d in pci_rows:
        pci_first.setdefault(d["pci_code"], d)
    pci_ents = []
    for code, d in pci_first.items():
        nm, ad = pci_split(d.get("institution_name"), d.get("state_name") or "")
        pci_ents.append({"id": code, "name": nm, "addr": ad, "state": PCI_STATE.get((d.get("state_name") or "").strip().lower(), d.get("state_name"))})
    pci_link, pci_stats = link(pci_ents, colleges, by_state)
    pci = collections.defaultdict(lambda: {"codes": {}, "courses": []})
    for k, d in pci_rows:
        c = pci_link.get(d["pci_code"], (None,))[0]
        if not c:
            continue
        pci[c]["codes"][d["pci_code"]] = {"name": d.get("institution_name"), "exam": d.get("examiningauthority_name")}
        for x in d["decisions"]:
            pci[c]["courses"].append({"list": d["list"], "code": d["pci_code"], "course": x["course"] or PCI_COURSE.get(d["list"]),
                                      "intake": x["intake"], "session": (x["sessions"] or [None])[-1]})
    print(f"pci: {len(pci)} colleges matched of {len(pci_first)} PCI institutions; {dict(pci_stats)}")

    # UGC: 2(f) / 12B status of colleges and universities, matched by name inside the state (indicator).
    ugc = {}
    ugc_rows = list(rows(exp / "ugc.tsv"))
    ugc_link, ugc_stats = link([{"id": k, "name": d.get("Name of the college"), "addr": d.get("College address"), "state": d.get("State"),
                                 "univ": d.get("Affiliated To University")} for k, d in ugc_rows if d["kind"] == "ugc-college"], colleges, by_state)
    for k, d in ugc_rows:
        if d["kind"] == "ugc-college":
            c, how = ugc_link.get(k, (None, None))
            if c:
                ugc[c] = {"status": d.get("Status"), "upto": d.get("Teaching Upto"), "aided": d.get("Aided or Unaided"), "govt": d.get("Govt or Non Govt"),
                          "name": d.get("Name of the college"), "univ": d.get("Affiliated To University"), "how": how}
        else:
            c = match_name(d.get("uni_name"), by_state[(d.get("state") or "").strip().lower()], colleges)
            if c:
                ugc[c] = {"status": d.get("status"), "type": d.get("uni_type"), "url": d.get("url"), "name": d.get("uni_name")}
    print(f"ugc: {len(ugc)} matched; colleges: {dict(ugc_stats)}")

    # Fees fixed by state fee bodies (Maharashtra FRA, Gujarat FRC) and fees in WBJEEB profiles. Institute name -> AISHE code (indicator).
    fees = collections.defaultdict(list)
    fra = list(rows(exp / "fees-mh.tsv"))
    inst = {d["inst_id"]: d for k, d in fra if d["kind"] == "fra-institute"}
    fra_link, _ = link([{"id": i, "name": d.get("name"), "addr": f'{d.get("city") or ""}, Dist. {d.get("district") or ""}', "state": "Maharashtra"}
                        for i, d in inst.items()], colleges, by_state, one_to_one=False)
    fra_code = {i: fra_link.get(i, (None,))[0] for i in inst}
    for k, d in fra:
        c = fra_code.get(d.get("inst_id"))
        if d["kind"] == "fra-fee" and c and d.get("app_fees_fra_rs"):
            fees[c].append({"src": "fra", "year": d["academic_year"], "course": FRA_STREAM.get(d["stream"], d["stream"]), "fee": d["app_fees_fra_rs"],
                            "tuition": d.get("tution_fees_fra_rs"), "dev": d.get("dev_fees_fra_rs"), "status": d.get("status"), "date": d.get("dom")})
    gj = list(rows(exp / "fees-gj.tsv"))
    gj_first = {d.get("InstituteCode"): d for k, d in gj}
    gj_link, _ = link([{"id": i, "name": d.get("Institute"), "addr": f'{town_of(d.get("Institute"))}, Dist. {d.get("District") or ""}', "state": "Gujarat"}
                       for i, d in gj_first.items()], colleges, by_state, one_to_one=False)
    gj_code = {i: gj_link.get(i, (None,))[0] for i in gj_first}
    for k, d in gj:
        i = d.get("InstituteCode")
        if gj_code[i]:
            for y, v in (d.get("fees_rs") or {}).items():
                if v:
                    fees[gj_code[i]].append({"src": "frc", "year": y, "course": d.get("Program"), "fee": v})
    for c, ps in extra.items():
        for w in ps:
            if w["src"] == "wbjeeb" and w.get("fees_sem_rs"):
                fees[c].append({"src": "wbjeeb", "sem": w["fees_sem_rs"], "url": w.get("url")})
    for c in fees:
        fees[c].sort(key=lambda f: (f["src"], f.get("year") or "", f.get("course") or ""), reverse=True)
    print(f"fees: {sum(1 for v in fra_code.values() if v)} of {len(fra_code)} FRA institutes, {sum(1 for v in gj_code.values() if v)} of {len(gj_code)} FRC institutes matched; {len(fees)} colleges with fees")
    # fee pages found on the college website (college-site crawl: one item per distinct site, joined to every college with it)
    site_root = lambda w: re.sub(r"(?i)^https?://(www\.)?", "", w or "").rstrip("/").lower()
    by_site = collections.defaultdict(list)
    for c, col in colleges.items():
        if col["web"]:
            by_site[site_root(col["web"])].append(c)
    site_fee = {}
    for k, d in rows(exp / "sites.tsv"):
        if d.get("kind") == "college-site" and (d.get("links") or {}).get("fee"):
            for c in by_site.get(site_root(d.get("url")), [d["aishe_code"]]):
                site_fee[c] = [{"url": l["url"], "text": l.get("text") or ""} for l in d["links"]["fee"][:8]]
    fee_web = {}   # fee tables on the college's own website (project collegedoor-fee-web): own college only, like placement-web
    for k, d in rows(exp / "fee-web.tsv"):
        seen, tabs = set(), []
        for t in d.get("tables") or []:
            sig = json.dumps([t.get("context"), t.get("columns"), t.get("rows")], sort_keys=True)
            if sig not in seen:   # the same table on a page and in its PDF
                seen.add(sig)
                ctx = re.sub(r"\s*https?://\S+", "", t.get("context") or "").strip()   # records before 2026-12-16 00:40 IST carry the link URL
                tabs.append({**t, "rows": t["rows"][:25], "context": ctx or None})
        if tabs and d["aishe_code"] in colleges:
            fee_web[d["aishe_code"]] = tabs[:12]   # shortcut: a college with a table per programme (Kristu Jayanti: 206) shows the first 12
    print(f"fee pages: {len(fee_web)} colleges with a fee table")

    # Other colleges in the same district: accredited and ranked ones first.
    by_district = collections.defaultdict(list)
    for c, col in colleges.items():
        by_district[(col["state"], col["district"])].append(c)
    rank_of = lambda c: (0 if nirf.get(c) else 1, GRADE.get(naac.get(c, {}).get("grade"), 9), colleges[c]["name"])
    near = {}
    for key, cs in by_district.items():
        cs.sort(key=rank_of)
        first = cs[:13]
        for c in cs:   # with the district size, for "N colleges in this district"
            near[c] = {"n": len(cs), "list": [[o, colleges[o]["name"], naac.get(o, {}).get("grade", ""), colleges[o]["type"] or ""] for o in first if o != c][:12]}

    # Where: coordinates from site/geo.py (Wikidata by AISHE code, OpenStreetMap by name in the district, or the district centre).
    import math
    geo = {}
    gf = exp / "geo.tsv"
    for line in (gf.open() if gf.exists() else []):
        c, lat, lon, how = line.rstrip("\n").split("\t")
        if c in colleges:
            geo[c] = (float(lat), float(lon), how)
    km = lambda a, b: 6371 * math.hypot(math.radians(b[0] - a[0]), math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2)))
    cells = collections.defaultdict(list)
    for c, g in geo.items():
        if g[2] != "district":
            cells[(int(g[0] * 4), int(g[1] * 4))].append(c)
    around = {}   # the 12 nearest colleges that have an exact place, within 30 km
    for c, g in geo.items():
        if g[2] == "district":
            continue
        i, j = int(g[0] * 4), int(g[1] * 4)
        cand = sorted((km(g, geo[o]), o) for di in (-1, 0, 1) for dj in (-1, 0, 1) for o in cells[(i + di, j + dj)] if o != c)
        around[c] = [[o, colleges[o]["name"], naac.get(o, {}).get("grade", ""), colleges[o]["type"] or "", round(d, 1)] for d, o in cand[:12] if d <= 30]
    print(f"geo: {len(geo)} placed, not at a district centre {sum(1 for g in geo.values() if g[2] != 'district')}")

    # Search index: every college, with short forms and old city names for fuzzy search.
    search, states = [], collections.defaultdict(lambda: collections.Counter())
    shards = collections.defaultdict(dict)
    for c, col in colleges.items():
        ranked = [r for r in nirf.get(c, []) if str(r["rank"]).isdigit() and r["category"] != "Innovation"]
        latest = max((r["year"] for r in ranked), default=None)
        top_r = min((r for r in ranked if r["year"] == latest), key=lambda r: (r["category"] != "Overall", int(r["rank"])), default=None)
        best = f'{top_r["year"]} {CATEGORY.get(top_r["category"], top_r["category"])} #{top_r["rank"]}' if top_r else ""
        aka = sorted(set(short_forms(col["name"]) + NICK.get(c, []) + [x for w in col["name"].replace(",", " ").split() for x in CITY.get(w.capitalize(), [])]))
        progs = (programs.get(c) or {}).get("programs") or []
        courses = " ".join(sorted({x for p in progs for x in ((p.get("programmeId") or {}).get("programme") or "", (p.get("discipline") or "").strip().title()) if x}))
        levels = "".join(sorted({LEVEL.get((p.get("levelId") or {}).get("level"), "") for p in progs}))
        search.append([c, col["name"], col["district"], col["state"], col["type"] or "", naac.get(c, {}).get("grade", ""), best, " ".join(aka),
                       col["university"] or "", col["mgmt"] or "", courses, levels, 1 if c in josaa else 0, 1 if c in nmc_ug else 0,
                       ugc_mark(ugc.get(c)), 1 if c in fees else 0,
                       *((round(geo[c][0], 5), round(geo[c][1], 5), geo[c][2][0]) if c in geo else (None, None, "")),   # lat, lon, w/o/t/d
                       " ".join(NICK.get(c, []))])   # hand-checked short forms only (search ranks a typed start of one first)
        states[col["state"] or "Not given"][col["district"] or "Not given"] += 1
        vs = sorted(voices.get(c, []), key=lambda v: (ROLE.get(v["role"], 2), -(v["score"] or 0)))[:40]
        prog = [{"programme": (p.get("programmeId") or {}).get("programme"), "discipline": (p.get("discipline") or "").strip(),
                 "level": (p.get("levelId") or {}).get("level"), "intake": p.get("intake"), "mode": (p.get("modeId") or {}).get("mode"),
                 "years": p.get("durationYear")} for p in (programs.get(c) or {}).get("programs") or []]
        shards[shard(c)][c] = {
            **col, "naac": naac.get(c), "nirf": sorted(nirf.get(c, []), key=lambda r: (-r["year"], r["category"])),
            "programs": prog, "programs_note": (programs.get(c) or {}).get("message"), "reddit": vs, "reddit_total": len(voices.get(c, [])),
            "placements_other": extra.get(c, []), "josaa": josaa.get(c, []), "nmc": nmc_ug.get(c), "nmc_pg": nmc_pg.get(c, []), "pci": pci.get(c),
            "ugc": ugc.get(c), "near": near.get(c), "fees": fees.get(c, []), "fee_pages": site_fee.get(c, []), "fee_web": fee_web.get(c, []),
            "geo": dict(zip(("lat", "lon", "how"), geo[c])) if c in geo else None, "around": around.get(c, [])}

    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(STATIC, out)
    more = "".join(f'<optgroup label="{lab}">' + "".join(f'<option value="{ex}" data-st>{html.escape(e["name"])}</option>'
                                                       for ex, e in sorted(state["exams"].items(), key=lambda kv: kv[1]["name"].lower()) if ex.startswith(pre)) + "</optgroup>"
                   for lab, pre in (("Other counselling boards", "nic-"), ("Law", "clat-"), ("Maritime", "imu-"), ("Management", "ipmat-"))
                   if any(ex.startswith(pre) for ex in state["exams"]))
    ph = out / "predict.html"
    ph.write_text(ph.read_text().replace("<!--more-exams-->", more))
    (out / "data" / "c").mkdir(parents=True)
    dump = lambda p, o: p.write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")))
    dump(out / "data" / "search.json", search)
    # JEE Main marks -> percentile tiers per shift: from AdityaOnam/jee-percentile-predictor (MIT, site/vendor/...), which compiled
    # them from coaching-institute and community sheets (sources.json). NTA does not publish marks against percentile.
    vend = pathlib.Path(__file__).parent / "vendor" / "jee-percentile-predictor"
    pct = {"sessions": [], "sources": {x["id"]: {k: x.get(k) for k in ("title", "url", "reliability")} for x in json.loads((vend / "sources.json").read_text())}}
    for f in sorted(vend.glob("jee-main-*-percentiles.json"), reverse=True):
        d = json.loads(f.read_text())
        pct["sessions"].append({"label": f'{d["session"]} {d["year"]}', "shifts": [
            {"id": x["shift_id"], "date": x["date"], "time": x.get("session_time"), "src": re.sub(r"^src-0", "src-p0", x.get("source_id") or ""),   # the 2026 file writes src-0001 for src-p0001
             "curve": sorted([c["percentile"], c["raw_score"]] for c in x["percentile_curve"])} for x in d["shifts"]]})
    # April 2026: real marks per shift from AlphaJEE research (aggregate table, used with their permission; site/vendor/alphajee)
    aj = json.loads((pathlib.Path(__file__).parent / "vendor" / "alphajee" / "jee-main-2026-april.json").read_text())
    pct["sources"]["alphajee"] = {"title": aj["title"], "url": aj["url"], "reliability": "used with permission"}
    pct["sessions"].insert(0, {"label": "April 2026", "shifts": [
        {"id": k, "date": f"2026-04-{int(k.split('s')[0]):02d}", "time": ("Morning", "Evening")[k.endswith("s2")], "src": "alphajee",
         "curve": sorted([float(q), m] for q, m in v.items())} for k, v in sorted(aj["shifts"].items(), key=lambda kv: int(kv[0].split("s")[0]) * 10 + int(kv[0][-1]))]})
    dump(out / "data" / "percentile.json", pct)
    dump(out / "data" / "predict.json", predict)
    dump(out / "data" / "neet.json", neet)
    dump(out / "data" / "mhtcet.json", mht)
    dump(out / "data" / "wbjee.json", wbjee)
    dump(out / "data" / "state.json", state)
    dump(out / "data" / "boards.json", json.loads(BOARDS.read_text()) if BOARDS.exists() else {})
    dump(out / "data" / "states.json", {s: dict(d.most_common()) for s, d in sorted(states.items())})
    n_reddit = len({v["id"] for vs in voices.values() for v in vs})
    dump(out / "data" / "meta.json", {"colleges": len(colleges), "naac": len(naac), "nirf": len(nirf), "reddit_posts": n_reddit,
                                      "josaa": len(josaa), "nmc": len(nmc_ug), "pci": len(pci), "ugc": len(ugc), "fees": len(fees), "geo": len(geo), "geo_exact": sum(1 for g in geo.values() if g[2] != "district"), "programs": sum(1 for p in programs.values() if p.get("programs")),
                                      "reddit_links": n_links, "top": top, "top_year": top_year})
    for i, d in shards.items():
        dump(out / "data" / "c" / f"{i}.json", d)
    import hashlib   # cache busting: app.css?v=<hash>, and data/*.json?v=<hash of all data files>, so a browser never mixes old and new files
    h = hashlib.sha1()
    for f in sorted((out / "data").rglob("*.json")):
        h.update(f.read_bytes())
    dv = h.hexdigest()[:8]
    for page in out.glob("*.html"):
        t = page.read_text().replace("<body data-page=", f'<body data-v="{dv}" data-page=')
        for f in ("app.css", "app.js", "s1d-loader.js"):
            t = t.replace(f'"{f}"', f'"{f}?v={hashlib.sha1((STATIC / f).read_bytes()).hexdigest()[:8]}"')
        page.write_text(t)
    print(f"colleges {len(colleges)}  naac {len(naac)}  nirf {len(nirf)}  reddit posts linked {n_reddit}  links {n_links}")


if __name__ == "__main__":
    build(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))
