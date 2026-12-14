"""Where each college is: coordinates for the map, written to EXPORT_DIR/geo.tsv (aishe code, lat, lon, how).

python3 -I site/geo.py fetch GEO_DIR           # Wikidata (AISHE code P6392) + OpenStreetMap (Overpass, one query per state)
python3 -I site/geo.py match GEO_DIR EXPORT_DIR

how: "wikidata" = the item carries the AISHE code (certain link); "osm" = an OpenStreetMap place with the same name in the same
district (an indicator); "town" = the town or village named in the college's AISHE name or address (GeoNames: one place of that
name within 60 km of the district centre; right to the town, not the campus); "district" = the centre of the district.
OpenStreetMap data (c) OpenStreetMap contributors, ODbL. Wikidata: CC0. GeoNames (geonames/IN.txt, download.geonames.org): CC BY 4.0.
"""
import collections, csv, json, pathlib, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import build  # noqa: E402

UA = "collegedoor/0.1 (s1d labs; college map)"
OVERPASS = "https://overpass-api.de/api/interpreter"
PLACES = """nwr(area.in)["amenity"~"^(college|university)$"]["name"];
  nwr(area.in)["amenity"~"^(school|hospital)$"]["name"~"college|mahavidyalaya|polytechnic|institute|university|vidyapeeth",i];"""
IN = 'area["ISO3166-1"="IN"][admin_level=2]->.in;'


def post(query, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(OVERPASS, urllib.parse.urlencode({"data": query}).encode(), headers={"User-Agent": UA})
            return json.load(urllib.request.urlopen(req, timeout=960))
        except Exception as e:   # 429 / 504 when the public server is busy: wait and try again
            print("  overpass:", e, file=sys.stderr)
            time.sleep(60 * (i + 1))
    raise SystemExit("overpass did not answer")


def fetch(geo):
    geo.mkdir(parents=True, exist_ok=True)
    q = "SELECT ?code ?coord WHERE { ?item wdt:P6392 ?code . ?item wdt:P625 ?coord }"
    req = urllib.request.Request("https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": q}),
                                 headers={"User-Agent": UA, "Accept": "text/csv"})
    (geo / "wikidata.csv").write_bytes(urllib.request.urlopen(req, timeout=300).read())
    # district centres, state by state (the answer is a stream of [state area, its districts..., state area, ...])
    (geo / "osm-districts.json").write_text(json.dumps(post(f"""[out:json][timeout:900];{IN}
rel(area.in)["boundary"="administrative"]["admin_level"="4"]["ISO3166-2"~"^IN-"];map_to_area->.ss;
foreach.ss->.st(.st out tags;rel(area.st)["boundary"="administrative"]["admin_level"="5"];out center tags;);""")))
    time.sleep(30)   # the public server is shared
    (geo / "osm-places.json").write_text(json.dumps(post(f"[out:json][timeout:900];{IN}({PLACES});out center tags;")))


# AISHE district names that OSM writes another way (the largest groups left after the fuzzy match, 2026-12-13)
ALIAS = {"mumbai": "mumbai city", "kataka": "cuttack", "kamrup metro": "kamrup metropolitan", "sundaragada": "sundargarh", "gurugram": "gurgaon",
         "s.a.s nagar": "sahibzada ajit singh nagar", "kheri": "lakhimpur kheri", "baragada": "bargarh", "kachchh": "kutch", "anugola": "angul",
         "purbi champaran": "east champaran", "pashchim champaran": "west champaran", "khargone (west nimar)": "khargone", "south west": "south west delhi",
         "south": "south delhi"}


def districts(geo):
    """-> [(state, district, lat, lon)] from the saved Overpass answer."""
    out, state = [], None
    for e in json.loads((geo / "osm-districts.json").read_text())["elements"]:
        if e["type"] == "area":
            state = e["tags"].get("name:en") or e["tags"].get("name")
        elif "center" in e:
            name = re.sub(r"(?i)\s+(?:district|zila|jilla)$", "", e["tags"].get("name:en") or e["tags"].get("name") or "")   # OSM: "Pune District"
            out.append((state, name, e["center"]["lat"], e["center"]["lon"]))
    return out


GENERIC = {"college", "collage", "colllege", "degree", "digree", "govt", "government", "mahavidyalaya", "mahavidyalay", "mahavidhyalaya",
           "institute", "the", "and", "for", "women", "girls", "iti", "industrial", "training", "private", "pvt", "polytechnic", "law",
           "education", "arts", "science", "commerce", "model", "post", "graduate", "college's"}


def match(geo, exp):
    colleges = {k: {"name": build.tidy(d.get("name")), "state": (d.get("stateName") or "").strip(), "district": build.tidy(d.get("districtName")),
                    "university": build.tidy(d.get("universityName")), "address": build.tidy(d.get("address1")),
                    "web": build.website(d.get("webSite"))}
                for k, d in build.rows(exp / "aishe.tsv", required=True) if d["kind"] != "aishe-programs"}
    found = {}
    for r in csv.DictReader((geo / "wikidata.csv").read_text().replace("\r", "").splitlines()):
        m = re.match(r"Point\(([-\d.]+) ([-\d.]+)\)", r["coord"])
        if m and r["code"] in colleges:
            found[r["code"]] = (float(m.group(2)), float(m.group(1)), "wikidata")
    from rapidfuzz import fuzz, process
    import math
    kmh = lambda a, b: 6371 * math.hypot(math.radians(b[0] - a[0]), math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2)))
    # AISHE (state, district) -> the OSM district of that state with the closest name (its centre)
    osm_d = collections.defaultdict(dict)
    for st, dn, lat, lon in districts(geo):
        osm_d[(st or "").lower()][(dn or "").lower()] = (lat, lon)
    by_sd = collections.defaultdict(list)
    for c, col in colleges.items():
        by_sd[(col["state"].replace("The ", "").lower(), col["district"].lower())].append(c)
    centre = {}
    for (s, dn0), codes in by_sd.items():
        dn = ALIAS.get(dn0, dn0)
        sk = s if s in osm_d else (process.extractOne(s, list(osm_d), scorer=fuzz.token_sort_ratio, score_cutoff=80) or [None])[0]
        hit = sk and (process.extractOne(dn, list(osm_d[sk]), scorer=fuzz.token_sort_ratio, score_cutoff=80)
                      or process.extractOne(dn, list(osm_d[sk]), scorer=fuzz.ratio, processor=lambda x: re.sub(r"[^a-z]", "", x.lower()), score_cutoff=85))   # "Bara Banki"
        if hit:
            centre[(s, dn0)] = osm_d[sk][hit[0]]
    # the college's own website: a Google Maps embed or link on its home or contact page (collegedoor-sites, site-geo).
    # A site of more than 3 colleges is a university's or a trust's: its map is not each college's campus.
    root = lambda w: re.sub(r"(?i)^https?://(www\.)?", "", w or "").rstrip("/").lower()
    by_site = collections.defaultdict(list)
    for c, col in colleges.items():
        if col["web"]:
            by_site[root(col["web"])].append(c)
    # AISHE returns (DCF PDFs) that colleges post on their sites: coordinates the college typed, joined on the code in the form
    dcf = {}
    for k, d in build.rows(exp / "sites.tsv"):
        if d.get("kind") == "aishe-dcf" and d["aishe_code"] in colleges and (d.get("year") or 0) >= (dcf.get(d["aishe_code"], {}).get("year") or 0):
            dcf[d["aishe_code"]] = d
    # AISHE 2015-16 "Basic Information" (data.gov.in, Government Open Data License - India): the point each institution typed.
    # Many are defaults: whole degrees ("22.00002, 78.00001"), points outside India, one point for many colleges. Kept only when
    # the point is within 40 km of the college's district centre, not shared by 3 or more institutions, and the 2015 name agrees.
    a15, a15dir = {}, geo / "aishe-2015"
    for f, fmt, col in (("C-2015-basic.csv", "C-{}", "college_institution"), ("S-2015-basic.csv", "S-{}", "name"), ("U-2015-basic.csv", "U-{:04d}", "university")):
        if not (a15dir / f).exists():
            continue
        for r in csv.DictReader((a15dir / f).open(encoding="utf-8", errors="replace")):
            try:
                c, lat, lon = fmt.format(int(r["id"])), float(r["latitude"]), float(r["longitude"])
            except (ValueError, KeyError):
                continue
            if c in colleges and 6 < lat < 38 and 68 < lon < 98 and min(abs(lat - round(lat)), abs(lon - round(lon))) > 0.001:
                a15[c] = (lat, lon, r.get(col) or "")
    shared, a15ok = collections.Counter((round(v[0], 4), round(v[1], 4)) for v in a15.values()), {}
    for c, (lat, lon, nm) in a15.items():
        kc = (colleges[c]["state"].replace("The ", "").lower(), colleges[c]["district"].lower())
        if (c not in found and shared[(round(lat, 4), round(lon, 4))] < 3 and kc in centre and kmh((lat, lon), centre[kc]) <= 40
                and (not nm or fuzz.token_set_ratio(nm.lower(), colleges[c]["name"].lower()) >= 60)):
            a15ok[c] = (lat, lon)
    n_dcf = 0
    for c, d in dcf.items():
        kc = (colleges[c]["state"].replace("The ", "").lower(), colleges[c]["district"].lower())
        if c not in found and (kc not in centre or kmh((d["lat"], d["lon"]), centre[kc]) <= 60):   # a typo puts a point far away
            found[c] = (d["lat"], d["lon"], "aishe"); n_dcf += 1
    n_a15 = 0   # after the DCF PDFs (newer); measured against Wikidata: median 3.2 km, 35% within 1 km (2,546 colleges with both)
    for c, at in a15ok.items():
        if c not in found:
            found[c] = (*at, "2015"); n_a15 += 1
    print(f"aishe returns: {n_dcf} of {len(dcf)}; aishe 2015-16: {n_a15} ({len(a15)} points in India)")
    n_site = 0
    for k, d in build.rows(exp / "sites.tsv"):
        g = d.get("geo")
        if not g or d.get("kind") not in ("college-site", "site-geo"):
            continue
        group = by_site.get(root(d.get("url")), [d["aishe_code"]])
        for c in group if len(group) <= 3 else []:
            kc = (colleges[c]["state"].replace("The ", "").lower(), colleges[c]["district"].lower()) if c in colleges else None
            if c in colleges and c not in found and (kc not in centre or kmh((g["lat"], g["lon"]), centre[kc]) <= 60):
                found[c] = (g["lat"], g["lon"], "site"); n_site += 1
    print(f"college websites: {n_site}")
    # each OSM place: its name among the colleges of the 3 AISHE districts with the nearest centres (a place near a border)
    keys = list(centre)
    near3 = lambda lat, lon: sorted(keys, key=lambda k: (centre[k][0] - lat) ** 2 + ((centre[k][1] - lon) * 0.9) ** 2)[:3]
    pools, entries = {}, []
    places = geo / "osm-places.json"
    for e in (json.loads(places.read_text())["elements"] if places.exists() else []):
        c0, t = e.get("center") or e, e["tags"]
        if "lat" not in c0:
            continue
        ks = tuple(near3(c0["lat"], c0["lon"]))
        pk = "|".join("/".join(k) for k in ks)
        if pk not in pools:
            pools[pk] = [c for k in ks for c in by_sd[k]]
        addr = ", ".join(x for x in (t.get("addr:city"), t.get("addr:town"), t.get("addr:village"), t.get("addr:suburb"), t.get("addr:district")) if x)
        addr += f", Dist. {ks[0][1].title()}"   # the nearest district
        entries.append({"id": (e["type"], e["id"]), "name": t.get("name:en") or t["name"], "addr": addr, "state": pk, "at": (c0["lat"], c0["lon"])})
    at = {x["id"]: x["at"] for x in entries}
    got, stats = build.link(entries, colleges, {k.lower(): v for k, v in pools.items()})
    n_osm = 0
    for i, (c, how) in got.items():
        if c not in found:
            found[c] = (*at[i], "osm"); n_osm += 1
    print(f"osm places {len(entries)}: {dict(stats)}")
    # PMGSY-III rural facility survey (NRIDA, field GPS, 2020-24): "Degree College" and "ITI" points with the facility name.
    # Exported from the hub project pmgsy-reports-facilities (another family's records; read only).
    n_pm, pm = 0, geo / "pmgsy-colleges.tsv"
    if pm.exists():
        ents = []
        for line in pm.open():
            rid, st, dist, block, cat, name, hab, addr, lat, lon, _ = line.rstrip("\n").split("\t")
            try:
                lat, lon = float(lat), float(lon)
            except ValueError:
                continue
            proper = set(re.findall(r"[a-z]{3,}", name.lower())) - GENERIC
            if not (6 < lat < 38 and 68 < lon < 98) or not proper:   # "college", "Govt Degree College": no name to join on
                continue
            ks = tuple(near3(lat, lon))
            pk = "|".join("/".join(k) for k in ks)
            if pk not in pools:
                pools[pk] = [c for k in ks for c in by_sd[k]]
            ents.append({"id": rid, "name": name, "addr": f"{hab}, {block}, {addr}, Dist. {dist}", "state": pk, "at": (lat, lon)})
        pat = {x["id"]: x["at"] for x in ents}
        got, stats = build.link(ents, colleges, {k.lower(): v for k, v in pools.items()})
        for i, (c, how) in got.items():
            k = (colleges[c]["state"].replace("The ", "").lower(), colleges[c]["district"].lower())
            if c not in found and (k not in centre or kmh(pat[i], centre[k]) <= 80):   # a point far outside the college's district is a namesake
                found[c] = (*pat[i], "pmgsy"); n_pm += 1
        print(f"pmgsy points {len(ents)}: {dict(stats)}; placed {n_pm}")
    # town step: the place names in the AISHE name ("..., Bayana") and address, looked up in GeoNames near the district centre
    norm = lambda x: re.sub(r"[^a-z]", "", (x or "").lower())
    gn = collections.defaultdict(list)
    gf = geo / "geonames" / "IN.txt"
    for line in (gf.open() if gf.exists() else []):
        f = line.split("\t")
        if f[6] == "P":
            for nm in {f[1], f[2]}:
                if len(norm(nm)) >= 4:
                    gn[norm(nm)].append((float(f[4]), float(f[5])))
    def town_words(col):
        # the address first (a village is more exact than the district town that names often end with), then the name
        addr = [re.sub(r"(?i)^(?:vill(?:age)?|vpo|post|at|po|p\.o)\b[.\s:-]*", "", p) for p in re.split(r"[,;]", col.get("address") or "")]
        parts = [p for p in addr if p.strip()] + [p for p in re.split(r"[,(]", col["name"])[1:] if p.strip()]
        words = re.findall(r"[A-Za-z]+", col["name"])
        return [p.strip(" .)-") for p in parts] + ([words[-1], " ".join(words[-2:])] if words else [])
    n_town = 0
    if gn:
        for k, codes in by_sd.items():
            if k not in centre:
                continue
            for c in codes:
                if c in found:
                    continue
                res = []
                for t in dict.fromkeys(town_words(colleges[c])):
                    near = [p for p in gn.get(norm(t), []) if kmh(p, centre[k]) <= 60]
                    if near and all(kmh(p, near[0]) <= 5 for p in near):   # one place of that name in reach, or copies of one place
                        res.append(near[0])
                # two witnesses: with several places in the name and address, take the first that lies within 25 km of another
                # (a lone village name can be a namesake 45 km away: "Govindapura, Yelahanka, Bangalore")
                pick = res[0] if len(res) == 1 else next((p for i, p in enumerate(res) if any(kmh(p, q) <= 25 for j, q in enumerate(res) if j != i)), None)
                if pick:
                    found[c] = (*pick, "town"); n_town += 1
    print(f"town step: {n_town}")
    n_dist = 0
    for k, codes in by_sd.items():
        for c in codes:
            if c not in found and k in centre:
                found[c] = (*centre[k], "district"); n_dist += 1
    with open(exp / "geo.tsv", "w") as f:
        for c, (lat, lon, how) in sorted(found.items()):
            f.write(f"{c}\t{lat:.6f}\t{lon:.6f}\t{how}\n")
    print(f"geo: {len(found)} of {len(colleges)}: wikidata {sum(1 for v in found.values() if v[2] == 'wikidata')}, aishe {n_dcf}, aishe-2015 {n_a15}, site {n_site}, osm {n_osm}, pmgsy {n_pm}, town {n_town}, district {n_dist}")


if __name__ == "__main__":
    {"fetch": lambda: fetch(pathlib.Path(sys.argv[2])), "match": lambda: match(pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]))}[sys.argv[1]]()
