/* collegedoor: one script for all pages. Data is static JSON built by site/build.py. */
const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = n => n == null ? "" : Number(n).toLocaleString("en-IN");
const lakh = n => n == null ? "" : n >= 100000 ? `₹${(n / 100000).toFixed(n % 100000 ? 1 : 0)} lakh` : `₹${fmt(n)}`;
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches || !window.gsap;
if (window.gsap) gsap.config({ nullTargetWarn: false }); // a college page often has no voices or meters to animate
const q = new URLSearchParams(location.search);
const getJSON = u => fetch(u).then(r => { if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); });
const shardOf = s => [...s].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) % 256, 0); // same as shard() in build.py

/* ---------- search (fuzzy: typos, short forms like IIT B, old city names) ---------- */
let mini, rows, loading;
const loadSearch = hint => loading ||= buildSearch(hint).catch(e => { loading = null; if (hint) hint.textContent = "The college list did not load. Check the connection and type again."; throw e; });
async function buildSearch(hint) {
  if (hint) hint.textContent = "Loading the list of colleges…";
  rows = await getJSON("data/search.json");
  const m = new MiniSearch({
    fields: ["name", "aka", "place", "code"], storeFields: [],
    idField: "i",
    processTerm: t => t.toLowerCase().replace(/[.'`]/g, "") || null,
    searchOptions: { boost: { aka: 3, name: 2, code: 4 }, fuzzy: (t) => t.length > 3 ? 0.25 : 0, prefix: true, combineWith: "AND" }
  });
  await new Promise(r => setTimeout(r));
  m.addAll(rows.map((r, i) => ({ i, code: r[0], name: r[1], place: `${r[2]} ${r[3]}`, aka: r[7] })));
  if (hint) hint.textContent = `${fmt(rows.length)} colleges and universities. Spelling mistakes are fine.`;
  return mini = m;
}
function find(text) {
  const t = text.trim();
  if (!t) return [];
  let hits = mini.search(t);
  if (!hits.length) hits = mini.search(t, { combineWith: "OR" });
  // ranked colleges first when scores are close
  return hits.slice(0, 60).map(h => ({ r: rows[h.id], s: h.score * (rows[h.id][6] ? 1.6 : 1) * (rows[h.id][5] ? 1.15 : 1) }))
    .sort((a, b) => b.s - a.s).slice(0, 12).map(x => x.r);
}
function wireSearch(form) {
  const input = $("input", form), list = $(".results", form), hint = $(".hint", form);
  let sel = -1;
  const draw = () => {
    const res = find(input.value);
    sel = -1;
    list.innerHTML = res.map(r => `<li><a href="college.html?c=${encodeURIComponent(r[0])}">
      <span class="n">${esc(r[1])}</span><span class="p">${esc([r[2], r[3]].filter(Boolean).join(", "))} · ${esc(r[0])}</span>
      <span class="tags">${r[5] ? `<span class="tag naac">NAAC ${esc(r[5])}</span>` : ""}${r[6] ? `<span class="tag nirf">NIRF ${esc(r[6])}</span>` : ""}</span></a></li>`).join("");
    if (input.value.trim() && !res.length) list.innerHTML = `<li><a><span class="n">No college matches “${esc(input.value)}”.</span><span class="p">Try the town, or the AISHE code (C-12345, U-0123).</span></a></li>`;
    if (!calm && res.length) gsap.from(list.children, { y: -6, opacity: 0, duration: .25, stagger: .02, ease: "power2.out" });
  };
  input.addEventListener("focus", () => loadSearch(hint).then(() => input.value && draw()), { once: false });
  input.addEventListener("input", () => mini ? draw() : loadSearch(hint).then(draw));
  input.addEventListener("keydown", e => {
    const items = [...list.querySelectorAll("a[href]")];
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      sel = Math.max(0, Math.min(items.length - 1, sel + (e.key === "ArrowDown" ? 1 : -1)));
      items.forEach((a, i) => a.setAttribute("aria-selected", i === sel));
    } else if (e.key === "Enter") {
      e.preventDefault();
      (items[Math.max(sel, 0)] || {}).click?.();
    } else if (e.key === "Escape") list.innerHTML = "";
  });
  document.addEventListener("click", e => { if (!form.contains(e.target)) list.innerHTML = ""; });
}

/* ---------- home ---------- */
async function home() {
  wireSearch($("#find"));
  const [meta, states] = await Promise.all([getJSON("data/meta.json"), getJSON("data/states.json")]);
  $("#facts").innerHTML = `<strong>${fmt(meta.colleges)}</strong> colleges and universities from AISHE. <strong>${fmt(meta.naac)}</strong> with a NAAC grade.
    <strong>${fmt(meta.nirf)}</strong> in NIRF rankings. <strong>${fmt(meta.reddit_posts)}</strong> Reddit posts that name a college.`;
  $("#board h2").textContent = `NIRF ${meta.top_year}, overall: the top ten`;
  $("#board ol").innerHTML = meta.top.map(t => `<li><span class="r">${t.rank}</span>
    <a href="${t.code ? `college.html?c=${encodeURIComponent(t.code)}` : "#"}">${esc(t.name)}</a><span class="s">${esc(t.city || "")}</span></li>`).join("");
  const totals = Object.entries(states).map(([s, d]) => [s, Object.values(d).reduce((a, b) => a + b, 0)]).sort((a, b) => b[1] - a[1]);
  const max = totals[0][1];
  $("#states").innerHTML = totals.map(([s, n]) => `<li><a href="state.html?s=${encodeURIComponent(s)}"><span class="nm">${esc(s)}</span>
    <span class="ct">${fmt(n)}</span><span class="ln" style="width:${Math.max(2, 100 * n / max)}%"></span></a></li>`).join("");
  if (calm) return;
  // the one orchestrated moment: the ranking is posted onto the board, one slip at a time
  const tl = gsap.timeline({ defaults: { ease: "power3.out" } });
  tl.from(".hero h1", { y: 24, opacity: 0, duration: .7 })
    .from(".hero .lede, #find", { y: 14, opacity: 0, duration: .5, stagger: .08 }, "-=.35")
    .from("#board", { opacity: 0, y: 20, duration: .5 }, "-=.3")
    .from("#board li", { opacity: 0, y: -26, rotation: () => gsap.utils.random(-5, 5), duration: .5, stagger: .07, ease: "back.out(1.6)" }, "-=.1")
    .from("#facts", { opacity: 0, duration: .5 }, "-=.3");
  gsap.registerPlugin(ScrollTrigger);
  gsap.from("#states .ln", { scaleX: 0, duration: .9, ease: "power2.out", stagger: .015, scrollTrigger: { trigger: "#states", start: "top 80%" } });
}

/* ---------- college ---------- */
async function college() {
  wireSearch($("#find"));
  const code = q.get("c") || "";
  const shard = await getJSON(`data/c/${shardOf(code)}.json`).catch(() => ({}));
  const c = shard[code];
  if (!c) { $("main").innerHTML = `<div class="wrap head"><div><h1>No college with the code “${esc(code)}”.</h1><p class="where">Search for it by name above.</p></div></div>`; return; }
  document.title = `${c.name} · collegedoor`;
  const n = c.naac;
  $("#head").innerHTML = `<div><h1>${esc(c.name)}</h1><p class="where">${esc([c.district, c.state].filter(Boolean).join(", "))}${c.est ? ` · since ${esc(c.est)}` : ""} · AISHE ${esc(c.code)}</p></div>
    ${n ? `<div class="seal" title="NAAC grade, declared ${esc(n.date)}"><span class="l">NAAC</span><span class="g">${esc(n.grade)}</span><span class="l">CGPA ${esc(n.cgpa)}<br>cycle ${esc(n.cycle)}</span></div>`
        : `<div class="seal none"><span class="l">NAAC</span><span class="g">no grade</span><span class="l">in the 2025 list</span></div>`}`;
  const row = (k, v) => v ? `<dt>${k}</dt><dd>${v}</dd>` : "";
  const web = c.web ? `<a href="${/^https?:/.test(c.web) ? "" : "http://"}${esc(c.web)}" rel="nofollow noopener">${esc(c.web.replace(/^https?:\/\//, ""))}</a>` : "";
  let html = `<h2>Official record</h2><p class="src">From AISHE, the Ministry of Education's yearly survey. The college fills it in itself.</p><dl>
    ${row("Type", esc(c.type))}${row("Management", esc(c.mgmt))}${row("Area", esc(c.location))}
    ${row("Affiliated to", c.university ? `${c.university_code ? `<a href="college.html?c=${encodeURIComponent(c.university_code)}">${esc(c.university)}</a>` : esc(c.university)}${c.university_type ? ` (${esc(c.university_type)})` : ""}` : "")}
    ${row("Address", esc(c.address))}${row("Website", web)}${row("Established", esc(c.est))}</dl>`;

  // rankings
  html += `<h2>NIRF ranking</h2><p class="src">National Institutional Ranking Framework, Ministry of Education.</p>`;
  html += c.nirf.length ? `<table><thead><tr><th>Year</th><th>List</th><th class="num">Rank</th><th class="num">Score</th><th></th></tr></thead><tbody>
    ${c.nirf.map(r => `<tr><td>${r.year}</td><td>${esc(r.category)}</td><td class="num">${esc(r.rank)}</td><td class="num">${r.score ?? ""}</td>
    <td>${r.pdf ? `<a href="${esc(r.pdf)}" rel="noopener">data file</a>` : ""}</td></tr>`).join("")}</tbody></table>`
    : `<p class="empty">Not in the NIRF lists we hold (2018 to 2025, ranked institutions only).</p>`;

  // placements: latest NIRF data file with placement rows
  const withP = c.nirf.find(r => r.placement && Object.keys(r.placement).length);
  html += `<h2>Placements</h2>`;
  if (withP) {
    html += `<p class="src">What the college reported to NIRF ${withP.year} (${esc(withP.category)}). Median salary is per year.</p>`;
    for (const [prog, list] of Object.entries(withP.placement)) {
      const rowsP = (list || []).filter(x => x.graduating);
      if (!rowsP.length) continue;
      const last = rowsP[rowsP.length - 1];
      const pct = v => last.graduating ? Math.min(100, 100 * (v || 0) / last.graduating) : 0;
      html += `<div class="place"><h3>${esc(prog.replace(/\[|\]/g, ""))}, batch of ${esc(last.graduation_year)}</h3>
        ${last.median_salary ? `<div class="salary">${lakh(last.median_salary)}</div><p class="src">median salary of those placed</p>` : ""}
        <div class="meter"><span>Placed</span><span class="track"><span class="fill" style="width:${pct(last.placed)}%"></span></span><span class="v">${fmt(last.placed)} of ${fmt(last.graduating)}</span></div>
        <div class="meter"><span>Higher studies</span><span class="track"><span class="fill hs" style="width:${pct(last.higher_studies)}%"></span></span><span class="v">${fmt(last.higher_studies)}</span></div>
        ${rowsP.length > 1 ? `<details class="more"><summary>Earlier batches</summary><table><thead><tr><th>Batch</th><th class="num">Graduating</th><th class="num">Placed</th><th class="num">Higher studies</th><th class="num">Median salary</th></tr></thead><tbody>
          ${rowsP.map(x => `<tr><td>${esc(x.graduation_year)}</td><td class="num">${fmt(x.graduating)}</td><td class="num">${fmt(x.placed)}</td><td class="num">${fmt(x.higher_studies)}</td><td class="num">${lakh(x.median_salary)}</td></tr>`).join("")}
        </tbody></table></details>` : ""}</div>`;
    }
  }
  const other = c.placements_other || [];
  for (const w of other.filter(x => x.src === "wbjeeb")) {
    html += `<div class="place"><h3>West Bengal JEE Board profile</h3><p class="src">The institute gave these figures to WBJEEB. WBJEEB does not check them. <a href="${esc(w.url)}" rel="noopener">Profile file</a></p>
      <table><thead><tr><th>Year</th><th class="num">Placed (campus)</th><th class="num">Highest pay</th><th class="num">Average pay</th></tr></thead><tbody>
      ${w.rows.map(r => `<tr><td>${esc(r.year)}</td><td class="num">${r.placed_pct != null ? r.placed_pct + "%" : ""}</td><td class="num">${r.max_ctc_rs ? lakh(r.max_ctc_rs) : esc(r.max_ctc_text || "")}</td><td class="num">${r.avg_ctc_rs ? lakh(r.avg_ctc_rs) : esc(r.avg_ctc_text || "")}</td></tr>`).join("")}</tbody></table>
      ${w.fees_sem_rs && w.fees_sem_rs.length ? `<p class="src">Fees per semester (₹): ${w.fees_sem_rs.map(fmt).join(", ")}</p>` : ""}</div>`;
  }
  const hs = other.filter(x => x.src === "hstes");
  if (hs.length) {
    const latest = [...new Set(hs.map(x => x.session))].sort().at(-2) || hs[0].session;   // the last session is often still studying
    const show = hs.filter(x => x.session === latest);
    html += `<div class="place"><h3>Haryana HSTES, batch ${esc(latest)}</h3><p class="src">Placement figures the institute reported to the Haryana State Technical Education Society.</p>
      <table><thead><tr><th>Course and branch</th><th class="num">Seats</th><th class="num">Eligible</th><th class="num">Placed</th><th class="num">Higher studies</th></tr></thead><tbody>
      ${show.map(x => `<tr><td>${esc(x.course)}, ${esc(x.branch)}</td><td class="num">${fmt(x.intake)}</td><td class="num">${fmt(x.eligible)}</td><td class="num">${fmt(x.placed)}</td><td class="num">${fmt(x.higher_study)}</td></tr>`).join("")}</tbody></table></div>`;
  }
  const mk = other.filter(x => x.src === "makaut").sort((a, b) => b.year - a.year);
  if (mk.length) {
    html += `<div class="place"><h3>Campus placement list of the university</h3><p class="src">Students of the university's own departments, from its yearly placement files. Pay is not given.</p>
      <table><thead><tr><th>Year</th><th class="num">Students placed</th><th>Employers with most offers</th></tr></thead><tbody>
      ${mk.map(x => `<tr><td><a href="${esc(x.url)}" rel="noopener">${x.year}</a></td><td class="num">${fmt(x.placed)}</td><td>${Object.entries(x.by_company).sort((a, b) => b[1] - a[1]).slice(0, 4).map(([k, v]) => `${esc(k)} (${v})`).join(", ")}</td></tr>`).join("")}</tbody></table></div>`;
  }
  if (!withP && !other.length) html += `<p class="empty">No placement figures yet. We collect them from NIRF data files, WBJEEB (West Bengal), HSTES (Haryana) and university lists.</p>`;

  // programmes
  html += `<h2>Courses</h2>`;
  if (c.programs.length) {
    const show = p => `<tr><td>${esc(p.programme)}</td><td>${esc(p.discipline)}</td><td class="num">${fmt(p.intake)}</td><td class="num">${p.years ?? ""}</td></tr>`;
    html += `<p class="src">From AISHE ${c.programs.length} courses. Intake is the number of seats.</p><table><thead><tr><th>Programme</th><th>Subject</th><th class="num">Seats</th><th class="num">Years</th></tr></thead>
      <tbody>${c.programs.slice(0, 12).map(show).join("")}</tbody></table>
      ${c.programs.length > 12 ? `<details class="more"><summary>All ${c.programs.length} courses</summary><table><tbody>${c.programs.slice(12).map(show).join("")}</tbody></table></details>` : ""}`;
  } else html += `<p class="empty">${c.programs_note ? esc(c.programs_note) : "Course list not collected yet for this college."}</p>`;
  $("#record").innerHTML = html;

  // voices
  const v = c.reddit;
  const mark = (text, m) => m && m.length >= 3 ? esc(text).replace(new RegExp(`(${esc(m).replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "i"), "<mark>$1</mark>") : esc(text);
  $("#voices").innerHTML = `<h2>What students say</h2>
    <p class="note">Reddit posts that talk about this college, read and sorted by an AI model: posts about the college first, then comparisons, then mentions. A link can be wrong. Usernames are not kept.</p>
    ${v.length ? v.map(p => `<article class="voice"><h3><a href="${esc(p.url)}" rel="nofollow noopener">${mark(p.title, p.match)}</a></h3>
      ${p.text ? `<p>${mark(p.text.length >= 420 ? p.text + "…" : p.text, p.match)}</p>` : ""}
      <div class="m"><span class="role">${{about: "About this college", compare: "Compares it with others", mention: "Mentions it"}[p.role] || ""}</span><span>r/${esc(p.sub)}</span><span>${new Date(p.t * 1000).toLocaleDateString("en-IN", { year: "numeric", month: "short" })}</span>
      <span>${fmt(p.score)} votes</span><span>${fmt(p.comments)} comments</span></div></article>`).join("")
      + (c.reddit_total > v.length ? `<p class="note">Showing the ${v.length} posts with most votes of ${c.reddit_total}.</p>` : "")
    : `<p class="empty">No Reddit post in our sample names this college yet.</p>`}`;

  if (calm) return;
  gsap.registerPlugin(ScrollTrigger);
  const tl = gsap.timeline();
  tl.from("#head h1, #head .where", { y: 18, opacity: 0, duration: .55, stagger: .08, ease: "power3.out" });
  if (n) tl.from(".seal", { scale: 1.9, opacity: 0, rotation: -24, duration: .45, ease: "power4.in" }, "-=.1")
           .to(".seal", { x: "+=2", yoyo: true, repeat: 3, duration: .04 });
  else tl.from(".seal", { opacity: 0, duration: .4 }, "-=.2");
  document.querySelectorAll(".place").forEach(p => gsap.from(p.querySelectorAll(".fill"), { scaleX: 0, duration: 1, ease: "power2.out", stagger: .15, scrollTrigger: { trigger: p, start: "top 85%" } }));
  gsap.from(".voice", { x: 24, opacity: 0, duration: .45, stagger: .06, ease: "power2.out", scrollTrigger: { trigger: "#voices", start: "top 85%" } });
}

/* ---------- state ---------- */
async function state() {
  wireSearch($("#find"));
  const s = q.get("s") || "";
  rows ||= await getJSON("data/search.json");   // no search index needed to list one state
  const list = rows.filter(r => (r[3] || "Not given") === s);
  if (!list.length) { $("#head").innerHTML = `<div><h1>No colleges found for “${esc(s)}”.</h1><p class="where"><a href="index.html#by-state">Pick a state from the list</a>.</p></div>`; return; }
  document.title = `Colleges in ${s} · collegedoor`;
  const byD = {};
  list.forEach(r => (byD[r[2] || "Not given"] ||= []).push(r));
  $("#head").innerHTML = `<div><h1>Colleges in ${esc(s)}</h1><p class="where">${fmt(list.length)} colleges and universities in ${Object.keys(byD).length} districts, from AISHE.</p></div>`;
  $("#districts").innerHTML = Object.entries(byD).sort((a, b) => b[1].length - a[1].length).map(([d, l]) => `<li><details><summary>${esc(d)} <span>${fmt(l.length)}</span></summary><ul data-d="${esc(d)}"></ul></details></li>`).join("");
  $("#districts").addEventListener("toggle", e => {
    const ul = $("ul", e.target);
    if (!e.target.open || ul.childElementCount) return;
    const l = byD[ul.dataset.d].slice().sort((a, b) => !!b[6] - !!a[6] || !!b[5] - !!a[5] || a[1].localeCompare(b[1]));
    ul.innerHTML = l.map(r => `<li><a href="college.html?c=${encodeURIComponent(r[0])}">${esc(r[1])}</a> <small>${esc(r[4])}${r[5] ? ` · NAAC ${esc(r[5])}` : ""}</small></li>`).join("");
    if (!calm) gsap.from(ul.children, { opacity: 0, y: 6, duration: .3, stagger: { amount: .3 } });
  }, true);
  if (!calm) gsap.from("#head h1", { y: 18, opacity: 0, duration: .55, ease: "power3.out" });
}

({ home, college, state })[document.body.dataset.page]?.().catch(e => { console.error(e); document.body.insertAdjacentHTML("beforeend", `<p class="wrap empty">The data did not load: ${esc(e.message)}. Reload the page.</p>`); });
