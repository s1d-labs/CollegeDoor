# collegedoor

This family collects public records about Indian colleges and universities: the institutions, their programmes and intake,
medical seats, NIRF rankings with placement and median salary, and JoSAA admission ranks. All data comes from government sites.
The source research is in [docs/SOURCE.md](docs/SOURCE.md).

## Already in the lab

Checked on 2026-12-13, before the build.

| Place | Result |
|---|---|
| Hub projects (`scrape_hub.projects`) | No project for colleges, universities, AISHE, NIRF, AICTE, UGC, NAAC, JoSAA or NMC colleges. |
| Related hub projects | `hospital-nmc` (28,967 records) is the NMC register of doctors, not colleges. `cbse-schools` (33,277 records) and `cisce-scraper-*` are schools. |
| `tender_dash.sources` | No education source. |
| `s1d-labs` repos | No repo or code that names aishe.gov.in, nirfindia.org, aicte-india.org, ugc.gov.in, naac.gov.in, josaa, shiksha, collegedunia or careers360. |
| Planned sources (`india.s1d.me/static/sources.json`) | No college source. |
| `ws_*` databases | No table about colleges, universities or courses. `ws_nikish` has `clean.school_board` (schools); `ws_om` has `medproc_priority_institutions` (medical procurement). |

## What it collects

| Project | Site | Records | Queue |
|---|---|---|---|
| `collegedoor-aishe` | AISHE directory (pdf.aishe.nic.in) | 54,560 colleges, 1,441 universities, 17,135 standalone institutions; the programmes of each (intake, level, duration, mode, discipline) | 3 list items + 293 batches of 250 institutions |
| `collegedoor-nmc` | NMC (nmc.org.in) | MBBS seats of 839 colleges (140,664 seats); 10,744 PG course rows | 7 pages |
| `collegedoor-nirf` | NIRF (www.nirfindia.org) | ranked institutions 2017-2025 with scores; from each data PDF: sanctioned intake, placement, median salary, higher studies; rank bands 101-300 (name, city, state) | 102 ranking pages + 102 band items |
| `collegedoor-josaa` | JoSAA (josaa.admissions.nic.in) | opening and closing ranks per institute, programme, quota, seat type and gender | 70 items (2016-2025, rounds 1-7) |
| `collegedoor-naac` | NAAC (naac.gov.in) | 7,566 colleges, 497 universities and 290 autonomous colleges with a valid accreditation: grade, CGPA, cycle, date, AISHE id | 1 file (the xlsx goes to the bucket too) |
| `collegedoor-ugc` | UGC (www.ugc.gov.in) | 1,307 universities; 14,996 colleges under 2(f) / 12B | 2 lists |
| `collegedoor-fees-mh` | Maharashtra Fee Regulating Authority (mahafra.org, api.mahafraportal.org) | fee fixed per institute, stream and academic year (tuition, development, total, date of meeting); 3,483 institute-stream rows | institute list + 11 years (2016-17 to 2026-27) x 10 batches of 250 institutes |
| `collegedoor-fees-gj` | Gujarat Fee Regulatory Committee, technical (frctech.gujarat.gov.in) | fee per institute and programme for each year of a 3-year block: 769 rows (2023-26), 626 rows (2026-29) | 2 blocks |
| `collegedoor-aicte` | AICTE (facilities.aicte-india.org) | approved institutes of each academic year (13,088 in 2024-25); approved courses and intake of each 2025-26 institute | 15 years (2012-13 to 2026-27) + 53 batches of 250 institutes |
| `collegedoor-sites` | College websites (56,160 distinct sites of 64,025 AISHE colleges) | links to NAAC, NIRF, placement, fee and admission pages; placement counts from NAAC SSR and AQAR reports and NIRF data PDFs that the college posts (docs/SOURCE.md section 6) | one item per site |
| `collegedoor-placement-web` | Placement pages on college websites (links from `collegedoor-sites`) | placed students, offers, companies and pay per year, company and course; no student names (docs/SOURCE.md section 5a) | one item per college (3,882) |
| `collegedoor-fee-web` | Fee pages and mandatory disclosure pages on college websites (links from `collegedoor-sites`) | fee tables: fee per course or per fee head, with the column headers of the page (docs/SOURCE.md section 5b) | one item per college (4,496) |
| `collegedoor-mcc` | Medical Counselling Committee (mcc.nic.in result PDFs) | opening and closing NEET-UG all-India rank per institute, quota, course and category: round 1, and the seats held after round 3 (docs/SOURCE.md section 12) | 3 years (2024-2026) |
| `collegedoor-mhtcet` | Maharashtra State CET Cell (fe2026.mahacet.org cut-off PDFs) | closing merit number and percentile per choice code (institute + course), seat level, category code and stage; all-India seat cut-offs with the exam (docs/SOURCE.md section 13) | 28 lists (2023-2026, CAP rounds 1-4, Maharashtra and all-India) |
| `collegedoor-kcet` | Karnataka Examinations Authority (KCET cut-off PDFs) | cut-off rank per college, course and category code, for the general and Hyderabad-Karnataka lists (docs/SOURCE.md section 14) | 10 lists (2025-2026) |
| `collegedoor-keam` | Commissioner for Entrance Examinations, Kerala (KEAM last rank PDFs) | last rank per course, college and category, engineering and MBBS / BDS | 9 lists (2025-2026) |
| `collegedoor-gujarat` | ACPC Gujarat (engineering) and the Gujarat UG medical admission committee | last admitted rank per institute, program, category and exam; last NEET rank per medical college, quota and category | 6 lists (2024-2026) |
| `collegedoor-bihar` | BCECE Board, Bihar (UGEAC and UGMAC opening and closing rank PDFs) | opening and closing ranks per institute, course, seat type and category | 6 lists (2026) |
| `collegedoor-mp` | DTE Madhya Pradesh (B.E. opening and closing rank PDFs) | opening and closing rank per institute, branch, fee waiver flag and allotted category (docs/SOURCE.md section 15) | 12 lists (2024-2026) |
| `collegedoor-nic` | Counselling boards on the NIC service (admissions.nic.in): WBJEE, CSAB, NCHM, NIFT, NIMCET, GGSIPU, UPTAC, HBTU, MMMUT, JAC Chandigarh, IIMC, Chhattisgarh and others | opening and closing rank (or score) per round, institute, program, quota, category and gender | 142 board years (2024-2026) |
| `collegedoor-clat` | Consortium of NLUs (CLAT 2026 allotment lists) | seats, AIR cut-off and category rank cut-off per NLU, programme and reservation; no candidate rows | 315 files (lists 1-5) |
| `collegedoor-imu` | Indian Maritime University (IMU CET 2026 allotment lists) | count and CET rank range per programme, campus and allotted category; no names | 10 lists |
| `collegedoor-ipmat` | IIM Rohtak and IIM Indore (IPMAT summaries) | cut-off marks and aptitude test score range per category | 4 files (2024-2026) |
| `collegedoor-pci` | Pharmacy Council of India (www.pci.gov.in) | approved pharmacy institutions: 2,228 B.Pharm, 5,128 D.Pharm, 458 Pharm.D, 1,364 M.Pharm and 4 smaller lists; course, intake and session from the decision text (docs/SOURCE.md section 10) | 8 lists |

Record ids:
- AISHE: the AISHE code (`C-59634`, `U-0456`, `S-1802`); programmes: `<code>/programs`.
- NMC: `mbbs/<college_code>`, `pg/<row id>`.
- PCI: `<list>/<PCI code>` (`degree/PCI-35`). One record holds every decision of that code in that list.
- NIRF: `<year>/<category>/<NIRF id>`. The NIRF id holds the AISHE code: `IR-E-U-0456` is `U-0456` (field `aishe_code`).
  2017 ids (`IR17-COLL-1-29115`) have no AISHE code. Band rows: `<year>/<category>/band-<150|200|300>/<hash of name, city, state>`.
- JoSAA: `<year>/r<round>/<hash of institute, programme, quota, seat type, gender>`.
- NAAC: `<Track-Id>/<AISHE id>` (NAAC gives the same Track-Id to some different colleges).
- UGC: `university/<UGC id>`; colleges have no id on the site: `college/<hash of name, university, district, state>`.
- AICTE: `<academic year>/<AICTE id>`; courses: `<academic year>/<AICTE id>/courses`.
- Maharashtra fees: `<academic year>/<FRA inst_id>/<stream>`; institutes: `institute/<inst_id>/<sub_type>`.
- Gujarat fees: `<block>/<row Id>` (block = `2023-2026`).
- College websites: `site/<AISHE code>`; reports: `naac-ssr/<code>/<sha>`, `naac-aqar/<code>/<sha>`, `nirf-data/<code>/<sha>`.

Every record has a `kind` field. Each NIRF data PDF goes to the bucket at `collegedoor-nirf/nirf/<year>/<category>/<id>.pdf`.

## Task

One task, `crawl` (`crawl.py`). The item's `payload.kind` picks the fetcher: `aishe-list`, `aishe-programs`, `nmc`, `nirf`, `nirf-bands`, `aicte-courses`, `fra`, `gujarat-frc`,
`josaa`, `naac`, `ugc`, `aicte`. The parsers are in `parse.py` and are pure functions.

## How to check it

1. Run the parser tests: `python -m pytest tests -q`.
2. Run one item without the hub: `python crawl.py --local nmc '{"list": "ug", "page": 1, "per_page": 1000}'`.
3. Run scrape-check for one project from the box (Indian IP):
   - `scrape-check --project collegedoor-nmc --items 2`
   - `scrape-check --project collegedoor-nirf --items 1 --timeout 1500`
   - `scrape-check --project collegedoor-josaa --items 1 --timeout 1500`
   - `scrape-check --project collegedoor-aishe --items 1 --timeout 1500`
4. The `check` workflow runs the tests and scrape-check of `collegedoor-nmc` on each push.

## Decisions

| Decision | Reason |
|---|---|
| Government sources only. No commercial college portal. | Shiksha and CollegePravesh block a plain request with a bot check. Collegedunia, Careers360, GetMyUni and CollegeDekho forbid automated copying in their terms. The same facts come from AISHE, NIRF, NMC and JoSAA. |
| Reddit only, through Apify (posts) and Arctic Shift (comments), from the box. | Reddit refuses the box and GitHub runners. The owner chose Apify on 2026-12-13. X, Quora and YouTube need a login or a key. See docs/SOURCE.md section 2. |
| The AISHE parameter encoding is done in the scraper. | It is a fixed passphrase in the public page's JavaScript, not a login, key or bot check. |
| One project per site, one task. | The hub caps workers per target host. One task keeps the shared code in one place. |
| Speed: `max_workers` 2, `threads` 1, `delay_ms` 2000. | Lab rule 4 for new projects. |
| `proxy="IN"` for AISHE, JoSAA, NAAC and AICTE. | Most Indian government sites refuse foreign IPs. In the pilot, AICTE gave GitHub runners only connection errors and NAAC no answer. nmc.org.in answers GitHub runners (CI). NIRF and UGC have no proxy. |
| No health check for NIRF and NAAC. | nirfindia.org answers 403 to short User-Agents. naac.gov.in does not send its intermediate certificate. The hub's check could hold the work on a site that works. |
| The AISHE code list is in `data/aishe-codes.txt` (73,136 codes). | The programme batches must exist when the queue is seeded. Refresh the file from the three lists when AISHE grows. |
| Monthly refresh from 2027-01: the setup workflow runs on the 1st of each month, and whole-list items get the month in their key. | The lists change during the year (new colleges, seats, accreditations, fee orders). A new key runs again; record ids stay the same, so records are updated in place. NIRF and JoSAA years do not change after they are published. |
| NIRF records keep the parsed tables, not the PDF text. | The PDF is in the bucket. A parser change can read it again. |
| CLAT and IMU lists: only totals and cut-offs are kept, and the PDFs are not uploaded. | The lists name candidates by admit card number or by name (lab rule 3). |
| `certs/` holds public intermediate certificates. | Some servers (www.imu.edu.in) do not send them. Verification stays on. |

## Site

`site/` builds a static search site, like schooldoor.in but for colleges. It runs on the box, not in the pool.

1. Export the hub records to TSV files (one connection at a time):
   `psql -d scrape_hub -c "\copy (select record_id, data from records where project='collegedoor-aishe') to 'aishe.tsv'"`.
   Do the same for `naac`, `nirf`, `placement-web` (to `placement-web.tsv`) and `fee-web` (to `fee-web.tsv`), and for `ws_trideep.collegedoor_reddit_posts` to `reddit-posts.tsv`.
2. Build: `python3 -I site/build.py EXPORT_DIR OUT_DIR`.
3. Look at it: `cd OUT_DIR && python3 -m http.server 8765`.

Publish:

1. GitHub Pages (the whole site): copy OUT_DIR to the clone of `insightLegion/collegedoor-site`, add `.nojekyll`, commit and push `main`.
   Address: https://insightlegion.github.io/collegedoor-site/
2. pub.s1d.me (the predictor only, one file): `python3 -I site/onefile.py OUT_DIR predictor.html https://insightlegion.github.io/collegedoor-site/`,
   then `pub publish predictor.html`. The file has its data inline and works in the closed frame of pub.s1d.me. Its links open the GitHub Pages site.

What the build does:

- It keeps every AISHE college and university (73,136 on 2026-12-13) in the search list.
- The search is fuzzy (MiniSearch in the browser). It also finds short forms (IIT Bombay, IITB, NIT Trichy, BITS, DTU), the
  initials of a name and old city names (Bombay, Madras, Calcutta).
- NAAC and NIRF join on the AISHE code: an exact link.
- Reddit posts join on names and short forms: an indicator, not a certain link. An alias that fits two colleges is not used.
  Short all-caps forms (VIT, DTU) match only in capitals. The links go to `ws_trideep.collegedoor_reddit_links`.
- `predict.html`: a college predictor and a JEE Main marks-to-percentile tool. Sources and credits: docs/SOURCE.md sections 11-14.
  The predictor covers JoSAA, MCC NEET-UG, MHT-CET, WBJEE, KCET, KEAM (engineering and medical), ACPC Gujarat, Gujarat medical, Bihar UGEAC and UGMAC,
  MP DTE, the boards on the NIC counselling service, CLAT (UG and PG), IMU CET and IPMAT (IIM Rohtak, IIM Indore).
- Output: three pages, `data/search.json` (8.4 MB) and 256 shard files with the college details.

## Not done

- `docs/college-boards.json`: 344 links to state and national bodies. Most of them are not scraped yet.
- Scanned NAAC reports (no text layer) need OCR on a runner. Their URLs are in the `site/` records.

- College fees of other states. Maharashtra and Gujarat are built. docs/SOURCE.md section 4 lists the other states and why they wait.
- The fee sources use their own institute codes, not AISHE or AICTE codes. A join needs name, district and course matching.
- AICTE courses of years before 2025-26, NIRF 2016, JoSAA seat matrix (calls are in docs/SOURCE.md).
- MP DTE internal branch change files, IMU upgrade lists, CLAT 2024-2025, COMEDK, DU CSAS (docs/SOURCE.md section 15).
- The AICTE `faculty.php` call (data on persons) is not collected (lab rule 3).
- Social media comments (see Decisions).
- The pool runs have not started yet: the setup workflow runs after this PR is merged.
