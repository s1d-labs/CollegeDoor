# Sources for collegedoor

Research date: 2026-12-13. All requests came from the team box (Mumbai IP) with a desktop browser User-Agent, a few seconds apart.

## 1. Commercial college sites: not collected

Decision: the family does not scrape commercial college portals. Two sites block a plain request with a bot check. The other
sites answer, but their terms forbid automated copying without written permission. The same facts (NIRF ranks and placements,
AISHE directory, AICTE intake) come from public government sources. Those are the sources this family uses.

| Site | Plain request | Terms on scraping | College URLs in sitemap |
|---|---|---|---|
| collegepravesh.com | 403, Cloudflare challenge | not read (blocked) | not seen |
| shiksha.com | 403, Akamai "Access Denied" | not read (blocked) | not seen |
| collegedunia.com | 200 (`__NEXT_DATA__` with courses, fees, ratings) | website-usage-policy: "scrapping, crawling and republishing is not allowed" without written permission | about 20,000 (estimate from 1 of 22 files) |
| careers360.com | 200 (`window.INITIAL_STATE` with fees, intake, NIRF history) | terms-of-use 2.3: forbids any automated program to "crawl, scrape or extract" | 40,739 in `sitemap-college-view.xml` |
| getmyuni.com | 200 (JSON-LD) | automated tools need prior written authorisation | 12,854 |
| collegedekho.com | 200 (`__NEXT_DATA__`); robots.txt disallows GPTBot and ClaudeBot | same text as getmyuni | 11,000 in one file of 2 |
| schooldoor.in (the model, schools) | 200 | "Automated bulk copying requires our written permission"; it says its official figures are public government data | 37 school sitemap files |

Reviews on collegedunia and careers360 carry reviewer names. If these sites are ever used with permission, drop those fields.

## 2. Social media

| Platform | Result | Decision |
|---|---|---|
| reddit.com, old.reddit.com (`.json`, RSS) | 403 "blocked by network security ... use your developer token". New OAuth apps need approval by Reddit (Responsible Builder Policy, Nov 2025). | Token gate: not used. |
| X / Twitter | `x.com` gives the login page; the syndication endpoint gives 429; nitter gives a JavaScript bot check. | Login gate: not used. |
| Quora | 403, Cloudflare challenge | Bot check: not used. |
| YouTube Data API | 403 with no key | Needs an API key: not used now. |
| Google Maps reviews | not tested; API needs a key and its terms forbid storage | not used. |
| Arctic Shift (arctic-shift.photon-reddit.com), an open archive of Reddit | 200 with no login on the first calls; later calls from the box got 422 "Timeout. Maybe slow down a bit" | See below. |

Arctic Shift notes:
- `GET /api/posts/search?subreddit=S&after=YYYY-MM-DD&before=YYYY-MM-DD&limit=100` gives full Reddit post objects (about 110 keys).
  `/api/comments/search` gives comments. `fields=` does not accept `permalink`.
- It has no stated licence or uptime promise. Reddit's own terms still apply to the content. A commercial product needs an
  agreement with Reddit.
- Bulk monthly dumps (Academic Torrents, list at github.com/ArthurHeitmann/arctic_shift `download_links.md`) are the other route.
- Privacy: keep only the text, date, score, subreddit and permalink. Drop `author`, `author_fullname`, `author_flair_*` and
  `profile_img` when the record is parsed.

Subreddit sizes (Arctic Shift `/api/subreddits/search`, about Nov 2026):

| Subreddit | Posts | Comments |
|---|---|---|
| r/JEENEETards | 761,027 | 9,742,308 |
| r/Btechtards | 169,185 | 2,399,738 |
| r/Indian_Academia | 82,678 | 582,519 |
| r/BITSPilani | 37,828 | 351,669 |
| r/indianstudents | 8,728 | 172,740 |
| r/Indiancolleges | 8,149 | 85,853 |
