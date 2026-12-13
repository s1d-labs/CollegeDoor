"""Reddit posts and comments about Indian colleges. Runs on the box, not in the pool.

posts:    Apify actor red_crawler/reddit-search (Reddit refuses the box and GitHub runners). Needs APIFY_TOKEN in the env.
comments: Arctic Shift archive API, one post at a time (free; its search call times out, its id calls work).
load:     writes ws_trideep.collegedoor_reddit_posts / _comments. Author fields are dropped (no private individuals).

python -I social/reddit.py posts|comments|load DATA_DIR
"""
import json, os, sys, time, pathlib, subprocess
import requests

SUBS = ["Indian_Academia", "JEENEETards", "Btechtards", "CATpreparation", "NEET", "IndianStudents"]
TOPICS = ["placement", "fees", "college review", "hostel", "cutoff", "admission", "worth it", "ragging"]
ACTOR = "https://api.apify.com/v2/acts/red_crawler~reddit-search/run-sync-get-dataset-items?timeout=280"
ARCTIC = "https://arctic-shift.photon-reddit.com/api/comments/search"
MIN_COMMENTS = 5
DROP = ("author",)  # every author* field


def clean(d):
    return {k: v for k, v in d.items() if not k.startswith(DROP) and k not in ("selftext_html", "body_html")}


def posts(out):
    tok = os.environ["APIFY_TOKEN"]
    for sub in SUBS:
        for q in TOPICS:
            f = out / "posts" / f"{sub}--{q.replace(' ', '_')}.json"
            if f.exists():
                continue
            body = {"search_type": "posts", "search_query": q, "search_subreddit": sub,
                    "search_sort": "relevance", "search_time_filter": "all", "search_limit": 250}
            r = requests.post(ACTOR, json=body, headers={"Authorization": f"Bearer {tok}"}, timeout=320)
            print(sub, q, r.status_code, len(r.json()) if r.ok else r.text[:200], flush=True)
            if r.ok:
                f.write_text(json.dumps([clean(p) for p in r.json()]))
            time.sleep(2)


def all_posts(out):
    seen = {}
    for f in sorted((out / "posts").glob("*.json")):
        sub, q = f.stem.split("--")
        for p in json.loads(f.read_text()):
            seen.setdefault(p["id"], (p, set()))[1].add(q.replace("_", " "))
    return seen


def comments(out):
    s = requests.Session()
    s.headers["User-Agent"] = "collegedoor-research/0.1"
    todo = [p for p, _ in all_posts(out).values() if (p.get("num_comments") or 0) >= MIN_COMMENTS]
    todo.sort(key=lambda p: -p["num_comments"])
    for i, p in enumerate(todo):
        f = out / "comments" / f"{p['id']}.json"
        if f.exists():
            continue
        r = s.get(ARCTIC, params={"link_id": p["id"], "limit": 100}, timeout=60)
        if r.status_code in (403, 429):
            sys.exit(f"stopped: HTTP {r.status_code} from Arctic Shift")
        if r.ok:
            f.write_text(json.dumps([clean(c) for c in r.json().get("data") or []]))
        print(i, len(todo), p["id"], r.status_code, flush=True)
        time.sleep(3)


def load(out):
    rows = []
    for p, qs in all_posts(out).values():
        rows.append(json.dumps({"id": p["id"], "subreddit": p.get("subreddit"), "created_utc": p.get("created_utc"),
                                "title": p.get("title"), "selftext": p.get("selftext"), "score": p.get("score"),
                                "num_comments": p.get("num_comments"), "flair": p.get("link_flair_text"),
                                "permalink": p.get("permalink"), "url": p.get("url"), "topics": sorted(qs)}))
    crows = []
    for f in (out / "comments").glob("*.json"):
        for c in json.loads(f.read_text()):
            crows.append(json.dumps({"id": c.get("id"), "link_id": f.stem, "parent_id": c.get("parent_id"),
                                     "created_utc": c.get("created_utc"), "body": c.get("body"), "score": c.get("score")}))
    sql = """
create table if not exists collegedoor_reddit_posts (id text primary key, data jsonb not null);
create table if not exists collegedoor_reddit_comments (id text primary key, link_id text, data jsonb not null);
create temp table p (j jsonb); create temp table c (j jsonb);
\\copy p from '{p}' with (format csv, quote e'\\x01', delimiter e'\\x02')
\\copy c from '{c}' with (format csv, quote e'\\x01', delimiter e'\\x02')
insert into collegedoor_reddit_posts select j->>'id', j from p on conflict (id) do update set data = excluded.data;
insert into collegedoor_reddit_comments select j->>'id', j->>'link_id', j from c where j->>'id' is not null
  on conflict (id) do update set data = excluded.data;
select (select count(*) from collegedoor_reddit_posts) posts, (select count(*) from collegedoor_reddit_comments) comments;
"""
    (out / "p.jsonl").write_text("\n".join(rows) + "\n")
    (out / "c.jsonl").write_text("\n".join(crows) + "\n")
    subprocess.run(["psql", "-d", "ws_trideep", "-v", "ON_ERROR_STOP=1"], check=True,
                   input=sql.format(p=out / "p.jsonl", c=out / "c.jsonl"), text=True)


if __name__ == "__main__":
    cmd, out = sys.argv[1], pathlib.Path(sys.argv[2])
    (out / "posts").mkdir(parents=True, exist_ok=True)
    (out / "comments").mkdir(exist_ok=True)
    {"posts": posts, "comments": comments, "load": load}[cmd](out)
