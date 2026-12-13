"""Map college names that the reading agents took from Reddit posts to AISHE codes.

python -I social/resolve.py EXPORT_DIR EXTRACT_OUT_DIR  ->  EXPORT_DIR/reddit-links.tsv (post_id, aishe_code, said, role, score)
Order: exact short form or full name (site/build.py aliases), then fuzzy name match (token sort) with the city to pick a campus.
A name that fits two colleges equally is left out. Every link is an indicator, not a certain link.
"""
import json, pathlib, re, sys
from rapidfuzz import fuzz, process

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "site"))
import build  # noqa: E402  (aliases, tidy, rows)

STOP = {"the", "of", "and", "for", "in", "at", "&"}


def norm(s):
    s = re.sub(r"\(.*?\)", " ", (s or "").lower().replace("&", " and "))
    return " ".join(w for w in re.findall(r"[a-z0-9]+", s) if w not in STOP)


def main(exp, ext):
    cols = {}
    for k, d in build.rows(exp / "aishe.tsv"):
        if d["kind"] != "aishe-programs":
            cols[k] = {"name": build.tidy(d.get("name")), "place": " ".join(filter(None, [d.get("districtName"), d.get("address1"), d.get("stateName")])).lower(),
                       "uni": d["kind"] == "aishe-universities"}
    alias = {}
    for c, col in cols.items():
        for s in build.NICK.get(c, []) + build.short_forms(col["name"], initials=False):
            alias.setdefault(norm(s), set()).add(c)
    names = {c: norm(col["name"]) for c, col in cols.items()}
    full = {}
    for c, col in cols.items():   # the whole name, and the part before a comma ("X College, Town" -> "X College")
        for n in {names[c], norm(col["name"].split(",")[0])}:
            full.setdefault(n, set()).add(c)
    codes, choices = list(names), [names[c] for c in names]
    cache = {}

    def resolve(said, name, city):
        key = (said.lower(), name.lower(), city.lower())
        if key in cache:
            return cache[key]
        city_l = city.lower().strip()
        pick = lambda cs: [c for c in cs if city_l and city_l in (cols[c]["name"].lower() + " " + cols[c]["place"])] or list(cs)
        out = None
        for q in (norm(said), norm(name)):
            cs = alias.get(q) or full.get(q)
            if cs:
                cs = pick(cs)
                out = (cs[0], 100) if len(cs) == 1 else None
                break
        if out is None and len(norm(name).split()) >= 2:
            hits = process.extract(norm(name), choices, scorer=fuzz.token_sort_ratio, limit=8, score_cutoff=88)
            if hits:
                best = hits[0][1]
                top = [codes[i] for _, s, i in hits if s >= best - 3]
                top = pick(top) if len(top) > 1 else top
                if len(top) == 1 or (len(top) > 1 and city_l and len([c for c in top if cols[c]["uni"]]) == 1):
                    out = (top[0] if len(top) == 1 else next(c for c in top if cols[c]["uni"]), round(best))
        cache[key] = out
        return out

    links, seen, miss = [], set(), {}
    for f in sorted(ext.glob("batch-*.jsonl")):
        for line in f.open():
            d = json.loads(line)
            for m in d.get("colleges") or []:
                r = resolve(m.get("said") or "", m.get("name") or "", m.get("city") or "")
                if r is None:
                    miss[m.get("name") or m.get("said")] = miss.get(m.get("name") or m.get("said"), 0) + 1
                    continue
                if (d["id"], r[0]) in seen:
                    continue
                seen.add((d["id"], r[0]))
                links.append((d["id"], r[0], re.sub(r"\s+", " ", m.get("said") or "")[:80], m.get("role") or "mention", r[1]))
    (exp / "reddit-links.tsv").write_text("".join("\t".join(map(str, x)) + "\n" for x in links))
    print(f"links {len(links)}  posts {len({x[0] for x in links})}  colleges {len({x[1] for x in links})}  unresolved names {sum(miss.values())}")
    print("most common unresolved:", sorted(miss.items(), key=lambda x: -x[1])[:25])


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))
