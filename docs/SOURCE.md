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

State on 2026-12-13, 14:30 IST:
- Arctic Shift search calls still answer 422. Its id calls work: `/api/posts/ids` and `/api/comments/search?link_id=ID`.
- PullPush (api.pullpush.io) shows a Cloudflare check: not used.
- The BitTorrent dump is not used (decision of the owner, 2026-12-13).

Route in use (decision of the owner, 2026-12-13): `social/reddit.py`.
- Posts: the Apify actor `red_crawler/reddit-search` (free actor, Apify compute only). The owner gave the Apify token.
  The token stays in `~/.config/s1d/apify.env` on the box, never in the repo.
- Grid: 6 subreddits x 8 topics, 250 results each (Reddit search gives about 250 at most).
- Comments: Arctic Shift `/api/comments/search?link_id=ID&limit=100`, one call each 3 s, for posts with 5 or more comments.
- Every `author*` field is dropped before the file is written.
- Result: `ws_trideep.collegedoor_reddit_posts` and `collegedoor_reddit_comments` (team-internal, not published).
- Raw files: `~/work/collegedoor-data/reddit/`, copied to the bucket at `from-box/collegedoor/reddit/`.
- Cost of the first grid (48 searches, 8,028 unique posts): USD 0.065 of the USD 5 monthly free credit.

Subreddit sizes (Arctic Shift `/api/subreddits/search`, about Nov 2026):

| Subreddit | Posts | Comments |
|---|---|---|
| r/JEENEETards | 761,027 | 9,742,308 |
| r/Btechtards | 169,185 | 2,399,738 |
| r/Indian_Academia | 82,678 | 582,519 |
| r/BITSPilani | 37,828 | 351,669 |
| r/indianstudents | 8,728 | 172,740 |
| r/Indiancolleges | 8,149 | 85,853 |

## 3. Government sources: the core of this family

All of these answered the box directly (Mumbai IP). None has a login or a captcha. Counts are from our own calls on 2026-12-13.

| Source | What | Call | Count | Gate |
|---|---|---|---|---|
| AISHE directory | colleges | `GET pdf.aishe.nic.in/aisheinstitutemanagement/institutionDirectory%20/getCollegeList?districtcode=&stateCode=&typeid=&surveyYear=` (one call) | 54,560 | values are AES-encoded (see below) |
| AISHE directory | universities | `.../getUniversityList` (same parameters) | 1,441 | same |
| AISHE directory | standalone institutions | `.../getStandaloneList` (same parameters) | 17,135 | same |
| AISHE directory | programmes of one institution (intake, duration, mode, level, discipline) | `.../institutes/<code>/programs?...` | one call per code (73,136 codes) | same |
| NMC | MBBS seats per college | `GET nmc.org.in/college-courses/list?page=1&per_page=1000` | 839 colleges, 140,664 seats | none |
| NMC | PG seats per course and college | `GET nmc.org.in/college-courses/pg-list?page=N&per_page=2000` | 10,744 rows (6 pages) | none |
| NIRF | rankings (score, rank, parameter scores) | `GET www.nirfindia.org/Rankings/<year>/<Category>Ranking.html` | 100 ranked rows a page; 68 pages for 2021-2025 | needs a full browser User-Agent (short ones get 403) |
| NIRF | data PDF of each ranked institution: sanctioned intake, student strength, placement, median salary, higher studies | `GET www.nirfindia.org/nirfpdfcdn/<year>/pdf/<Category>/<id>.pdf` | one a ranked row | same |
| JoSAA | opening and closing ranks | ASP.NET form `josaa.admissions.nic.in/applicant/seatmatrix/openingclosingrankarchieve.aspx`, 7 postbacks a round | 11,944 rows in 2025 round 6 | none |

AISHE parameter encoding:
- The public page encodes each query value before it calls the API: AES-CBC, key = PBKDF2-SHA1 of the passphrase
  `0123456789123456` (in the page's own JavaScript, `getEncryptedValue`), random IV and salt.
- A plain value gets HTTP 422 "decryption Parameter ... incorrect".
- Decision: this is not a login, an access key or a bot check. Every visitor's browser does the same encoding. The family
  does the same in `crawl.py` (`aishe_enc`). Nothing is hidden behind it that the public page does not show.
- The survey year does not change the directory lists (2022, 2023 and 2024 gave the same counts).

NIRF ids carry the AISHE code: `IR-E-U-0456` is `U-0456`. This is the join between NIRF and AISHE.

Found, not built yet (next steps):

| Source | What | Call | Count |
|---|---|---|---|
| AICTE | approved technical institutes | `GET facilities.aicte-india.org/dashboard/pages/php/approvedinstituteserver.php?method=fetchdata&year=2025-2026&program=1&level=1&institutiontype=1&Women=1&Minority=1&state=1&course=1` | 13,097 (2025-26) |
| AICTE | courses and intake of one institute | `php/approvedcourse.php?method=fetchdata&aicteid=<id>&course=<course>&year=2025-2026` | one call per institute |
| UGC | universities | `GET www.ugc.gov.in/universitydetails/Getuniversity_details?unitypeID=0` | 1,307 |
| UGC | colleges under 2(f) / 12B | `GET www.ugc.gov.in/colleges` (one 16 MB HTML table) | 14,996 |
| NAAC | valid accreditations with grade, CGPA and AISHE id | xlsx on naac.gov.in (as on 14-08-2025) | 497 universities, 7,566 colleges, 290 autonomous |
| NIRF | 2016-2020 rankings | `/<year>/Ranking<year>.html` (other layout) | not counted |

NIRF data PDFs have no fee section. Fees come from the state fee committees (section 4).

The AICTE `faculty.php` call gives data on persons. It is not collected (lab rule 3).

## 4. College fees (state fee committees)

Research date: 2026-12-13. Counts are the ones we saw.

| State source | Format | Rows | Gate | Status |
|---|---|---|---|---|
| Maharashtra FRA: `mahafra.org/api/institutes`, fee API `api.mahafraportal.org/mahadbt/inst_fees_report_api.php?inst_id=&ac_year=` | open JSON | 3,483 institute-stream rows, 2,257 institutes, 45 streams | none | built (`collegedoor-fees-mh`) |
| Gujarat FRC technical: POST `frctech.gujarat.gov.in/GetAllYearDataF` | JSON | 769 (2023-26), 626 (2026-29) | CSRF token from the public page (not a login) | built (`collegedoor-fees-gj`) |
| AP EAPCET institute profile (`eapcet-sche.aptonline.in/EAPCET/instProfile`, POST `getData`) | HTML | 80 institutes in the current phase | none | next; coverage grows in the counselling season |
| MP AFRC (`web.afrcmp.org/FeesInformation/Frm_ShowInstitutes.aspx`) | ASP.NET form | 21 B.E. colleges (looks too low) | none | not built: count not explained |
| Telangana TAFRC (`tafrc.telangana.gov.in/golinks.aspx`) | scanned PDF orders | about 160 colleges (press) | none | needs OCR on runners |
| Karnataka KEA | PDF fee by college type, not by college | 3 types | none | needs the seat matrix to join |
| TS EAPCET, MCC fee list | offline or error on 2026-12-13 | none | none | check again |
| APHERMC | DNS does not resolve; proxy 502 | none | none | check again |
| TNEA | HTTP 403 (AWS ELB) | none | block | stopped |
| AICTE, UP, Kerala, Rajasthan, Punjab, WBJEE | no fee list per college found | none | none | none |

FRA notes: the answer for one institute and year can be empty (no fee order for that year). The same institute can have
rows in one year and none in the next.

## 5. Placements outside NIRF (checked 2026-12-13)

NIRF data files give placement figures only for ranked institutions. The project `collegedoor-placements` adds these sources.

| Source | What it gives | Join to AISHE | State |
|---|---|---|---|
| WBJEEB "Institute profile at a glance" (wbjeeb.in/participating-institutions/, 133 PDFs) | Per year: percent placed through campus, highest CTC, average CTC (3 years). Also intake per branch and fees per semester. | Institute name inside West Bengal (indicator) | Built. The institute supplies the data. WBJEEB does not verify it. PDFs are replaced in place each year. |
| MAKAUT placement_YY.pdf (makautwb.ac.in/placement/) | One row per student of MAKAUT's own departments: course and employer. No pay. | U-0592 (exact) | Built. Only counts per course and employer are kept. Student names are dropped. 2023 has no file under this name. |
| Haryana HSTES (hstes.org.in/PlacementData) | Per institute and branch: intake, appeared, eligible, placed, self-employed, higher study. Diploma and B.Tech, sessions from 2015. | Institute name inside Haryana (indicator) | Built. Mostly government institutes report. |
| Himachal techedu.hp.gov.in PDF | Totals for 3 groups of colleges only | none | Not used: no figures per college. |
| Kerala KIRF report | Scores, not raw placement figures | none | Not used. |

Checked, no placement figures per college:
- Maharashtra State CET Cell and DTE (institute summary pages give name, address and status only). MHT-CET publishes no placement table.
- TNEA (403 from the box, React app with login pages), KEA, Kerala CEE, OJEE, JAC Delhi, REAP, AP EAPCET, Gujarat ACPC.
- AICTE dashboard: the old placement pages answer 404.
- NAAC SSR metric 5.2.1 (students placed per year) exists for each accredited college. assessmentonline.naac.gov.in timed out, so section 6 reads the reports from the colleges' own websites.

### 5a. Placement pages on college websites (built 2026-12-15)

The project `collegedoor-placement-web` reads the placement pages that `collegedoor-sites` (section 6) found.

- Queue: one item per college with placement links. `data/placement-links.tsv` holds the AISHE code and at most 6 links.
  On 2026-12-15 it held 3,111 colleges from the first 20,451 sites. On 2026-12-16 it holds 3,882 colleges from 24,846 sites.
  Make it again when more sites are crawled. Setup adds only the new colleges: a college that is in the queue keeps its item.
- Each item reads at most 8 pages or PDFs: the links, and the year lists and statistics files that the pages link to.
- The task reads tables in HTML and in PDF text. It knows four forms of table:
  - one row per placed student (company, pay, course, year);
  - one row per company (number placed);
  - one row per year (placed, offers, eligible students, companies, pay);
  - one row per course.
- Only counts and pay figures are kept. Student names, roll numbers and photos are not kept. The files are not uploaded.
- Pay is in lakh rupees a year. A bare number is pay only when the column header gives the unit (LPA, lakh).
- A pay over 20 times the median of its list is left out of the highest, average and median. In 7 lists (2026-12-15) such a value
  was a serial number or a misread cell. Those 7 colleges are fetched again (`data/redo.tsv`).
- Scanned PDFs have no text. The record keeps their URL for a later OCR step.
- The college publishes these figures. Nobody checks them. A page can show only the good years.
- In a sample of 54 pages from 37 colleges (2026-12-15), 6 pages gave a table. Most placement pages hold only text, photos or posters.

`data/redo.tsv` lists colleges to fetch again after a parser fix (task, AISHE code, round). Setup adds an item
`<code>/redo<round>` for each line. It stores its record under the same id, so the new record replaces the flawed one.

Record id: `placement-web/<AISHE code>`.

On the site: the college page shows these tables under Placements, "From the college's website".
Each table is shown only on the college whose website it is. A website that many colleges share cannot say which college a list belongs to.
A table of class sizes only (no placed students, offers or pay) is not shown.

### 5b. Fee pages on college websites (built 2026-12-16)

The project `collegedoor-fee-web` reads the fee pages and the mandatory disclosure pages that `collegedoor-sites` (section 6) found.

- Queue: one item per college. `data/fee-links.tsv` holds the AISHE code and at most 6 links: fee links first, then disclosure links.
  On 2026-12-16 it holds 4,496 colleges and 8,114 links from 24,846 crawled sites. Payment, refund and policy links are left out.
- Each item reads at most 8 pages or PDFs: the links, and the fee files that the pages link to (fee structure, FRA order, fee chart).
- A fee table has a label column and one or more fee columns:
  - the label is a course ("B.Tech CSE") or a fee head ("Tuition Fees");
  - each fee column keeps its header from the page ("Semester Fee in INR", "II Year", "OBC/EWS (₹)").
- Fees are in rupees, as the page gives them. A number under 1,000 is a fee only with a rupee mark. A cell with several amounts gives the first.
- A table is kept only when its header or most of its row labels name a fee. Tables of an institute's accounts (income, cost, salary,
  fees collected) are left out.
- Scanned PDFs have no text. The record lists their URL for a later OCR step. PDF tables whose header splits into other columns than
  the rows are not read.
- In a sample of 41 fee links from 40 colleges (2026-12-16), 8 links gave a fee table. Most fee PDFs were scanned.
- The college publishes these fees. Nobody checks them. The state fee committee orders (section 4) are the official fees.

- Each table keeps its context: the headings above it, from the top ('School of Law > B.Com. LL.B.(H) > Annual Tuition Fee').
  On a page with a table for each programme, the programme name is in the context. Records stored before 2026-12-16 00:40 IST
  have only the nearest heading (see `v` below).

- Records have `"v": 2` since 2026-12-16. Records without it come from the first code: their context holds the link URL and
  not the headings. The site does not show them, and those colleges are fetched again (`data/redo.tsv`).

Record id: `fee-web/<AISHE code>`.

On the site: the college page shows these tables under Fees, "From the college's website", with the context and a link to the source.
A college shows at most 12 tables. Each table is shown only on the college whose website it is.

## 6. College websites: NAAC reports and NIRF data (built 2026-12-13)

NAAC asks every accredited college to put its Self Study Report (SSR) and each yearly AQAR on its own website.
The project `collegedoor-sites` reads them there.

- Queue: one item per NAAC-accredited college that has a website in AISHE. `data/college-sites.tsv` holds 7,964 lines (AISHE code, website).
  The list comes from the NAAC records joined to the AISHE records on the AISHE code. 42 colleges have no usable website.
- Each item reads the home page and at most 5 linked pages about NAAC, IQAC, NIRF, the mandatory disclosure or placements.
  It downloads at most 6 PDFs from those links. One item makes at most 15 requests. A PDF above 40 MB is not read.
- The task reads these figures from an SSR (last five years): students placed per year, outgoing students per year,
  students who passed national examinations per year, the average placement percent, and students who went to higher education.
- The task reads these figures from an AQAR (one year): placed, higher education, passed examinations and outgoing students.
- A NIRF data PDF found on the site is read with the same parser as the NIRF project.
- Only the counts are kept. The reports also hold names and telephone numbers of staff (IQAC coordinator, head). The task does not read them.
- The task keeps a PDF in the bucket only when it is a NAAC report or a NIRF data file (`collegedoor-sites/sites/<code>/<kind>-<sha>.pdf`).
- Scanned PDFs have no text. The record keeps their URL for a later OCR step.
- 574 of the websites are on `.gov.in` or `.nic.in` hosts. Some of these may refuse GitHub's runners; the record gives the reason in `status` (`HTTP 403`, `no answer`, `bot check`). A bot check is a gate: the task does not pass it.
- Several hosts carry many colleges (gfgc.kar.nic.in: 191). The project runs with 2 workers and 2 s between requests.

Record ids: `site/<AISHE code>` (links found and the result for each PDF), `naac-ssr/<code>/<sha>`, `naac-aqar/<code>/<sha>`,
`nirf-data/<code>/<sha>` (`<sha>` = first 16 characters of the SHA-256 of the PDF).

## 7. State and national bodies (links, checked 2026-12-13)

`docs/college-boards.json` lists 344 links to official bodies in 35 states and union territories, plus national bodies. No link was found for Mizoram.
The bodies are admission boards, fee committees, technical education directorates and affiliating universities.
Each link answered HTTP 200 from India. `_not_reachable` lists 95 pages that did not answer or refused.
The file holds links only. Most of the links are not yet scraped.

## 8. Where each college is (built 2026-12-13)

`site/geo.py` gives each AISHE college a place for the map. It uses four steps, from the most exact to the least exact:

1. Wikidata: items with the property P6392 (AISHE code) and a coordinate. The join is on the code, so it is certain. 4,560 colleges.
2. OpenStreetMap (Overpass, one national query of `amenity=college|university`, and schools or hospitals with a college word in the name): 12,008 places.
   A place is joined by name among the colleges of the 3 nearest districts, with the checks of section 9. 1,501 more colleges.
3. GeoNames (`IN.zip`, 558,036 populated places, CC BY 4.0): the town or village in the college's AISHE address or name.
   One place of that name must be within 60 km of the district centre. With several places in the record, one must be within 25 km of another.
   45,039 colleges. The place is the town, not the campus.
4. The centre of the district (OpenStreetMap district boundaries). 21,648 colleges.

388 colleges have no place.

Sources added on 2026-12-14, in the order used (after Wikidata, before OpenStreetMap):

- AISHE returns (Data Capture Format PDFs) that colleges post on their own sites. The college types its longitude and latitude.
  The form gives the AISHE code, so the join is exact. Only these fields are kept: the form also names officers with phone numbers.
- The college's own website: a Google Maps embed or link, or schema.org geo, on the home page or the first contact page.
  A probe of 20 random sites on 2026-12-14: 9 answered, 4 had a map, each in the right town.
  A site of more than 3 AISHE colleges is not used (a university or a trust site).
  Sites crawled before this change get one map-only item each (`geo/<code>`, 6,044 items).
- The PMGSY-III rural facility survey (NRIDA, read from the hub project `pmgsy-reports-facilities`): 14,566 "Degree College" and
  4,855 "ITI" points taken on the ground, each with the facility name. A point is joined by name among the colleges of the
  3 nearest districts (section 9), and must be within 80 km of the college's district centre. Names with only generic words
  ("Govt Degree College") are not used. 1,840 colleges placed. Two hand samples of 30: 28 and 30 correct.
- Each point from a college or a survey must lie within 60 km (80 km for PMGSY) of the centre of the college's AISHE district.
- AISHE 2015-16 "Basic Information" files (data.gov.in, Government Open Data Licence): the latitude and longitude that each
  institution gave in its 2015-16 return. Files: `http://data.gov.in/sites/default/files/dataurl07062017/` +
  `C-2015-DCF-Block_2A-Basic_Information-2015.csv` (colleges, 35,213 rows), `S-2015-DCF-Block_3A-…` (7,154) and `U-2015-DCF-Block_1A-…` (754).
  The older `/files/ogd20/` path answers 403. Kept in `geo/aishe-2015/` of the data folder.
  A point is used when it is in India, not a whole-degree default, shared by fewer than 3 codes, within 40 km of the district
  centre, and the 2015 name is close to today's name (token set ratio ≥ 60). 8,860 colleges placed. This step comes after the
  AISHE returns and before the college websites.
  Check against Wikidata (2,546 colleges with both): median distance 3.2 km; 880 within 1 km; 1,409 within 5 km; 577 more than 40 km.
  The map shows these points in a light colour, like towns, because many colleges typed the town and not the campus.

Not used yet:
- Bhuvan (NRSC) has field GPS points of RUSA-funded works at colleges. Each point names the person who uploaded it, with a phone number,
  and the college name is free text. Not collected.

- The public Overpass server answered "at capacity" for a query of all villages. That query was not repeated; GeoNames gives the villages instead.
- Known error: when the village of a college is not in GeoNames, another town in the same address can be used. The map then shows the wrong town.
- Not used: Google Maps through Apify. It costs about 4 USD for 1,000 places, and the account limit is 5 USD.

## 9. Joins by name: checks (2026-12-13)

Sources without an AISHE code are joined by name inside the state: UGC colleges, NMC, PCI, Maharashtra FRA, Gujarat FRC, WBJEEB, HSTES and OpenStreetMap.
A check of the UGC join found these errors:

- 402 AISHE colleges each got 2 or more different UGC colleges.
- One AISHE college got 8.

`site/build.py` `link()` now applies these rules:

- A name that occurs more than once in the source within a state, in any word order, needs the town in its address to agree.
- A name that is part of 3 or more AISHE names near it ("Government College") also needs the town.
- With the town, the town must also occur in the AISHE name or district.
- A join on the name alone is dropped when the two affiliating universities clearly differ. Some of these can be true changes of university.
- When two different source colleges land on one AISHE college, only a single town-confirmed one is kept. Fee bodies are exempt: they list the wings of one college under separate codes.

Result for UGC colleges: 5,850 joins (was 7,317 before the checks). Two hand samples of 30 joins each were all correct.

A second check (2026-12-13, from the PCI join) found joins where only the first proper word differs:
"Sai School of Pharmacy" to "School of Pharmacy", "Hari Institute of Technology" to "Dharam Institute of Technology".
The token-sort score of these pairs is 90 or more.

- `match_name` now requires the first proper word of each name to occur in the other name (or the AISHE district).
- Initials ("G.D." for "Gori Devi"), close spellings ("Shaheed", "Shahid"), society prefixes ("TES's") and number prefixes pass.
- UGC colleges: 74 joins removed, 52 added, 10 moved to another college; 5,828 joins.
  In a sample of 30 removed joins, about 20 were wrong. All 9 moved joins in a sample went to the right college.
- Maharashtra FRA: 15 joins removed. In the list of removed joins, most were wrong (for example "Latur College of Pharmacy" to "Nagpur College of Pharmacy").

Every join by name is still an indicator, and the college page says so.

## 10. Pharmacy Council of India (checked 2026-12-13)

- Source: the lists of approved institutions on www.pci.gov.in. A GET of a list page with the header
  `X-Requested-With: XMLHttpRequest` returns the whole list as JSON. There is no login, captcha or token.
- 8 lists: degree (2,228 rows), diploma (5,128), Pharm.D (458), Pharm.D post-baccalaureate (194), M.Pharm (3,909 rows, 1,364 codes),
  degree only for conduct (1,289), diploma only for conduct (2,797) and bridge course (28).
- Fields: state, institution name, PCI code, examining body, approval section and the council's decision text.
- Intake and session are only in the decision text ("Extend approval up to 2026-2027 academic session for 100 admissions").
  In the degree list, 866 of 2,228 decisions give an intake. The other decisions are general instructions to the institution.
- The list has no AISHE code, address or PIN. The town is in the name. `pci_split` cuts the name after its last institution word
  and uses the rest as town words. Then the checks of section 9 apply.
- Result: 2,976 AISHE colleges joined, of 6,662 PCI codes. 224 joins were dropped because two PCI codes landed on one college.
  A hand sample of 25 joins was all correct.


## 11. Predictors (built 2026-12-14)

The site has a JoSAA college predictor and a JEE Main marks-to-percentile tool (`predict.html`).

- College predictor: the JoSAA closing ranks of the last year in the hub (2025, last round, 12,129 seats of 128 institutes).
  IIT seats use the JEE Advanced rank. Other seats use the JEE Main rank. OPEN seats use the common rank; category seats use the category rank.
  Home-state (HS) and other-state (OS) quotas follow the home state. The method is the same as other open predictors; no code is copied.
- Marks to percentile: marks at each percentile tier, per shift.
  - January 2025, April 2025 and January 2026: from AdityaOnam/jee-percentile-predictor (MIT License, commit 8e4bf4a),
    in `site/vendor/jee-percentile-predictor/` with its licence and `sources.json`. The author compiled them from coaching and community sheets.
  - April 2026: from AlphaJEE research (alphajeeresearch.pages.dev). The site has no licence. The owner of AlphaJEE gave
    permission to the owner of this family. Only the aggregate table per shift is kept (`site/vendor/alphajee/`). The page of one candidate's responses is not used.
  - Rank = (100 − percentile) × 14,75,103 ÷ 100. 14,75,103 candidates appeared in Paper 1 in 2025 (NTA notice of 19 April 2025).
- Our own shift model (not on the site yet). It predicts the cutoff of a shift from the crowd scores of that shift (AlphaJEE counts).
  It does not use the shift's own result. Test: leave one shift out; mean error in marks on the tiers 99.9, 99.5, 99, 98, 97, 95, 93, 90.

  | Model | January 2026 | April 2026 |
  |---|---|---|
  | AlphaJEE v6a (their backtest, same tiers) | 2.76 | 1.58 |
  | Crowd score at the same share, plus a mean offset | 4.32 | 1.43 |
  | The same, mixed with v6a (weight from the other shifts) | 2.82 | 1.34 |

  The model is better than v6a for April 2026 and not better for January 2026. The January crowd sample is smaller.

## 12. MCC NEET-UG all-India counselling (built 2026-12-14)

The Medical Counselling Committee (mcc.nic.in) publishes one result PDF for each round. The `archive-ug` and `current-events-ug` pages list them.

- The project `collegedoor-mcc` has one item for each year (2024, 2025, 2026). An item reads the results of rounds 1, 2 and 3.
- The round 1 PDF has one row for each allotted candidate. The round 2 and 3 PDFs have one row for each candidate, with the seat of each round side by side.
- Some PDFs have a roll number column. The parser reads past it and does not return it. Only the totals for each seat group are recorded (lab rule 3).
- A record is one seat group (quota, institute, course, category) of one round. It gives the opening rank, the closing rank and the number of seats filled.
  - Round 1: the allotments of round 1.
  - Round 3: every seat that a candidate holds after round 3. A seat kept from round 1 or 2 takes the name and category from that round's own PDF (the rank is the key).
  - A seat with the status "Not Reported" or "Seat Surrendered" is not held.
- The PDFs go to the bucket (`collegedoor-mcc/mcc/<year>/round-<n>.pdf`).
- MCC gives some candidates a rank with a fraction (13767.5). The parser keeps it.
- Check on 2025: 101,507 rows were read and 131 were not read (0.13%), with pypdf layout text. Three random closing ranks were checked against their PDF rows; all three agree.
- The site shows the quotas that are open to every candidate: All India, Open Seat Quota (AIIMS, JIPMER), Deemed/Paid Seats and B.Sc Nursing All India.
  Quotas for a group (Delhi University, IP University, ESI, minority, NRI) are recorded but not shown.
- Stray vacancy rounds are not used. Their closing ranks are much higher and do not show the normal chance of a seat.

AlphaJEE (alphajee.online) has no college or rank data. Its percentile and NEET tools sent requests to digiadvanced.com.
On 2026-12-14 that domain did not exist in DNS (NXDOMAIN). The research site has only the cutoff tables that section 11 uses.

## 13. MHT-CET: Maharashtra engineering CAP cut-offs (built 2026-12-14)

The State CET Cell publishes a cut-off list for each CAP round. The home page of each admission year lists the files of that year and the years before.

- 2023-2025: `https://fe2026.mahacet.org/<year>/<year>ENGG_CAP<n>_CutOff.pdf` (Maharashtra and minority seats) and `..._AI_CutOff.pdf` (all-India seats).
- 2026: `https://cappublicdocs2026.blob.core.windows.net/documents/2026ENGG_CAP<n>_MH_CutOff.pdf` (round 1: `_V1`) and `..._AI_CutOff.pdf`.
- The project `collegedoor-mhtcet` has one item for each list (28 lists). The lists for diploma holders are not read.
- The lists give totals for each seat, not candidates. No personal data is in them.
- Maharashtra list: for each choice code (institute and course) and seat level, each stage gives the closing State merit number and the merit percentile for each category code.
  - A code starts with G (general) or L (ladies) and ends with S (State level), H (home university) or O (other than home university). Other codes: PWD..., DEF..., TFWS, EWS, ORPHAN, MI.
  - A category can be empty in a stage. Each percentile goes to the header whose centre is nearest; each merit number goes to the percentile under it.
- All-India list: one row for each choice code with the closing all-India merit number, its percentile and the exam (JEE Main or MHT-CET; 2023 often does not say).
- Text: `pdftotext -layout`. pypdf moves the columns by about one character for each column, so cells go to the wrong header. `scrape.json` installs poppler-utils when pdftotext is missing.
- Local check of all 28 lists on 2026-12-14: see the PR. Tests: `tests/pages/mhtcet-mh.txt` (one row with an empty category cell) and `mhtcet-ai.txt`.
- The site shows, for each seat, the lowest closing percentile over the CAP rounds of the latest year, CAP round 1, and the lowest of the year before.
  Defence, orphan, minority and TFWS seats need proof of status and are not shown. A home state other than Maharashtra shows the all-India seats.

## 14. State counselling cut-offs (checked 2026-12-14)

A research pass checked the official sites of the state counselling bodies from the box in Mumbai, with no proxy.

Built:

- WBJEE (West Bengal): the NIC JSON service (below). Board ids: 134112421 (2024), 134112521 (2025), 134112621 (2026). Rows: 4,313, 3,020 and 4,757.
  Project `collegedoor-nic`, kind `nic-json`, since 2026-12-15. Before, project `collegedoor-state-orcr` read the HTML report
  (`orcrreport.aspx`). The two gave the same 4,757 rows and values for 2026. The old project's records stay in the hub.
  The site shows the WBJEE seats only. The JEE(Main) seats in Bengal use the JEE Main rank. Tuition fee waiver seats need an income proof and are not shown.

Built on 2026-12-14 (kind `state-pdf`, one PDF for each queue item; the PDF goes to the bucket at `<board>/<year>/<file>`):

| Project | Source | Files | Rows read (local run, 2026-12-14) |
|---|---|---|---|
| `collegedoor-kcet` | KEA, `cetonline.karnataka.gov.in/keawebentry456/ugcet<year>/PROF_CODE_E_<R or H>_<date>english.pdf` | 2025 rounds 1-3, 2026 rounds 1-2; general (R) and Hyderabad-Karnataka (H) lists | 16,178 |
| `collegedoor-keam` | CEE Kerala, `cee.kerala.gov.in/keam<year>/list/lastrank/` | 2025 and 2026; engineering phases 1-2, MBBS / BDS phases 1-3 | 3,587 |
| `collegedoor-gujarat` | ACPC (`acpc.gujarat.gov.in`), Gujarat UG medical committee (`medadmgujarat.ncode.in`) | engineering 2025 round 3, 2026 rounds 1-3; medical compiled last ranks 2024 and 2025 | 9,201 and 616 |
| `collegedoor-bihar` | BCECE Board, `bceceboard.bihar.gov.in/pdf_Web/` | UGEAC 2026 rounds 1-2; UGMAC 2026 rounds 2-5 | 5,026 and 575 |

- The parsers read word positions (`pdftotext -bbox`) for KCET, ACPC, Gujarat medical and Bihar, and `pdftotext -layout` for KEAM. Each file gave 0 unread rows, except ACPC 2026 round 2 (2 rows).
- KCET: the mock and provisional lists are not used. The 2026 third round list (`PROF_CODE_E_R_04092026english.pdf`, provisional) answered HTTP 404 on 2026-12-14. The 2024 file has another layout and is not read.
- KEAM: names and other categories (FW, SD, PD ...) wrap above and below the row line; the parser splits them between the two rows.
- ACPC: the program cell wraps above and below its row; a wrapped line goes to the row whose cell it centres on. Later rounds write `OPEN` for `GEN` and `TFWs` for `TFWS`. The 2024-25 closure file has another layout and is not read.
- Gujarat medical 2026: the round lists give state merit numbers, not NEET ranks. They are not read.
- Bihar: only the current year is online. UGEAC 2026 round 1 prints 4 seat groups twice with other ranks; both are kept (the record id has a number).
- The site shows the seats open to every candidate with a category. Kannada medium, rural, Hyderabad-Karnataka, TFWS, ex-servicemen, PH, management, NRI, dependent and `E-` quota seats stay in the records only.

MP DTE is built: see section 15.

Not possible from the box on 2026-12-14:

- Tamil Nadu TNEA (tneaonline.org) and UP UPTAC (uptac.samarth.edu.in): HTTP 403 from the load balancer.
- Telangana TG EAPCET: "Website Offline" (503). AP EAPCET: no last-rank file out of season. Rajasthan REAP: the domain goes to an unrelated site.
- Maharashtra state NEET (medicalug2025.mahacet.org): a login page (gated).
- Karnataka NEET and West Bengal medical (WBMCC) give one row for each candidate. They can be used only as totals for each seat group.

## 15. Other counselling: MP DTE, NIC boards, CLAT, IMU CET, IPMAT (built 2026-12-14)

| Project | Kind | Source | Items | Rows read (local run, 2026-12-14) |
|---|---|---|---|---|
| `collegedoor-mp` | `state-pdf`, fmt `mp-dte` | DTE Madhya Pradesh, `dte.mponline.gov.in/Quick%20Links/OnlineCounselling/<year>/OPCL/BE/BE_<round>_<year>.pdf` | 12 (2024-2026; rounds RF, FU, SR, TR) | 19,969 (2 unread rows, both 2024) |
| `collegedoor-nic` | `nic-json` | NIC counselling service, `admissions.nic.in/ecounsapi/admissionapi/api/cmsservice.asmx/getConfiguredORCRInfo?boardId=<id>` | 139 board years (`nic_boards.json`) | 189,523 from 137 boards (2 boards: no data) |
| `collegedoor-clat` | `clat` | Consortium of NLUs, `s3.ap-south-1.amazonaws.com/files2026.consortiumofnlus.ac.in/list<n>/<UG or PG>-<NLU>-2026.pdf` | 315 files (`clat_lists.json`; lists 1-5) | 3,801 (0 unread) |
| `collegedoor-imu` | `imu` | Indian Maritime University, `www.imu.edu.in/imunew/uploads/files/admissions/2026/` | 10 allotment lists | 255 groups from 2,342 candidate rows (1 unread row) |
| `collegedoor-ipmat` | `ipmat` | IIM Rohtak `IPMAT <year> Summary.pdf` (2024-2026); IIM Indore RTI summary 2026 | 4 files | 40 |

MP DTE:

- Each PDF gives one row for each institute, branch, fee waiver flag and allotted category: opening rank, closing rank and the number allotted.
- The files have three tables. Later rounds add an "eligible category" column. The qualifying-exam round adds the opening and closing merit (per cent). The parser finds the columns from the row values.
- Long names, branches and categories ("UR/X/OP (After Conversion)") wrap above and below the row line. A wrapped line goes to the row whose cell it centres on.
- The SL files (internal branch change) have another table and are not read.
- The site shows the JEE Main rounds (RF, FU, SR). It does not show tuition fee waiver seats, special categories or the qualifying-exam round.

NIC counselling service:

- `getAgencyBoardInfo` (same address) lists 220 board ids. A board id is the agency (3 digits), the board (2 digits), the year (2 digits) and `21`.
- `getConfiguredORCRInfo` needs the header `Content-Type: application/json`. The answer is `{"d": "<JSON text>"}` with the board name, the column names and one row for each round, institute, program, quota, category and gender.
- `nic_boards.json` holds the 2024-2026 boards. It does not hold the school scheme (143), ITI (158) and JoSAA (106, project `collegedoor-josaa`). It holds WBJEE engineering (13411) since 2026-12-15.
- Ranks of one million and more can come as `1.07888e+006`. Their last digits are lost: those rows get `rank_rounded` and the site does not use them.
- Two boards (147012521, 147042521) answered `{"d": ""}` (no data) on 2026-12-14.
- CCMT and CCMN close on a score, not a rank. The site shows them with "higher is better".

CLAT 2026:

- Each allotment list PDF names candidates by admit card number (lab rule 3). The scraper does not upload the PDF and does not read the candidate rows.
- It reads only the "Cut-Off Rank Table" at the end of each file: seats, AIR cut-off and category rank cut-off for each vertical and horizontal reservation.
- "**" (a horizontal reservation met inside the vertical ones) is kept as an empty value.
- The 2024 and 2025 lists did not answer on 2026-12-14.

IMU CET 2026:

- The allotment lists give one row for each candidate, with the name (lab rule 3). The scraper does not upload the PDF.
- In memory, it counts the candidates and keeps the lowest and highest CET rank for each programme and campus, allotted category and special-state seat. No name or application number leaves the parser.
- The column order is different in each list. The parser finds the programme code and the allotted category from the cell values.
- Not read: the MBA list of 29.07.2026 (applicants through a form, no CET rank) and the upgrade lists.
- The site shows the highest rank allotted in any list. This is not an official closing rank.

IPMAT:

- IIM Rohtak: minimum cut-off marks for each category and the number of candidates who met them (shortlist for the interview).
- IIM Indore: sectional cut-off marks, and the lowest and highest aptitude test score (ATS) for each category. Only the 2026 RTI summary was found.
- The site shows the IIM Rohtak cut-off marks and the lowest IIM Indore ATS.

Certificates: `www.imu.edu.in` does not send its intermediate certificate. `certs/entrust-dv-tls-issuing-rsa-ca-2.pem` (public, valid to 2027-12-10) goes into the session's trust list. Verification stays on.

