/* collegedoor: one script for all pages. Data is static JSON built by site/build.py; loaders come from s1d-loader.js. */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = n => n == null || n === "" ? "" : Number(n).toLocaleString("en-IN");
const lakh = n => n == null ? "" : n >= 100000 ? `₹${(n / 100000).toFixed(n % 100000 ? 1 : 0)} lakh` : `₹${fmt(n)}`;
const calm = REDUCED || !window.gsap;
if (window.gsap) { gsap.config({ nullTargetWarn: false }); gsap.registerPlugin(ScrollTrigger); }
const q = new URLSearchParams(location.search);
const getJSON = u => fetch(`${u}?v=${document.body.dataset.v || ""}`).then(r => { if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); });
const shardOf = s => [...s].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) % 256, 0); // same as shard() in build.py
const link = c => `college.html?c=${encodeURIComponent(c)}`;
const ext = u => `href="${esc(/^https?:/.test(u) ? u : "http://" + u)}" rel="nofollow noopener" target="_blank"`;
// search.json row: [code, name, district, state, type, naac grade, nirf tag, aka, university, management, courses, levels, josaa, mbbs]
const R = { code: 0, name: 1, district: 2, state: 3, type: 4, grade: 5, nirf: 6, aka: 7, univ: 8, mgmt: 9, courses: 10, levels: 11, jo: 12, med: 13, ugc: 14, fee: 15, lat: 16, lon: 17, how: 18, nick: 19 };
const LEVELS = { U: "Undergraduate", P: "Postgraduate", D: "Diploma", R: "Ph.D.", I: "Integrated", G: "PG diploma", C: "Certificate", M: "M.Phil." };
const GRADES = ["A++", "A+", "A", "B++", "B+", "B", "C"];

/* ---------- header and footer (one copy for every page) ---------- */
const LOGO = `<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="4" y="2" width="24" height="28" rx="4" fill="#A51C30"/><rect x="9" y="7" width="14" height="23" rx="1" fill="#FBF9F6"/><circle cx="19" cy="19" r="1.6" fill="#A51C30"/></svg>`;
function chrome() {
  const page = document.body.dataset.page;
  $("#bar").innerHTML = `<div class="wrap"><a class="logo" href="index.html">${LOGO}<span><b>college<i>door</i></b><small>read · compare · choose</small></span></a>
    ${page !== "home" && page !== "search" ? `<form class="search mini" id="find" role="search" action="search.html"><label for="q" class="sr">Search colleges</label>
      <div class="box"><input id="q" name="q" type="search" autocomplete="off" placeholder="Search another college"><button>Search</button></div><ul class="results" role="listbox"></ul></form>` : ""}
    <nav aria-label="Main"><a class="keep" href="search.html">Find a college</a><a href="index.html#where">States</a><a href="index.html#ranked">Rankings</a>
      <a href="search.html?jo=1">JoSAA</a><a href="search.html?med=1">Medical</a><a href="map.html">Map</a><a href="predict.html">Predictor</a><a href="index.html#guides">Guides</a></nav></div>`;
  $("#foot").innerHTML = `<p class="top">Built by s1d labs from public government records</p>
    <div class="wrap cols">
      <div><a class="logo" href="index.html">${LOGO}<span><b>college<i>door</i></b><small>read · compare · choose</small></span></a>
        <p style="margin:14px 0 0;max-width:30ch">Every college's official record in plain words, with what students say about it.</p></div>
      <div><h4>Find</h4><ul><li><a href="search.html">Search colleges</a></li><li><a href="index.html#where">Browse by state</a></li><li><a href="index.html#ranked">NIRF ranking</a></li>
        <li><a href="search.html?jo=1">JoSAA colleges</a></li><li><a href="search.html?med=1">Medical colleges</a></li><li><a href="map.html">Map of colleges</a></li><li><a href="predict.html">College predictor</a></li></ul></div>
      <div><h4>Read</h4><ul><li><a href="index.html#how">How to read a page</a></li><li><a href="index.html#guides">Before you choose</a></li></ul></div>
      <div><h4>Sources</h4><ul><li><a href="https://aishe.gov.in/" rel="noopener">AISHE</a></li><li><a href="https://www.naac.gov.in/" rel="noopener">NAAC</a></li>
        <li><a href="https://www.nirfindia.org/" rel="noopener">NIRF</a></li><li><a href="https://josaa.nic.in/" rel="noopener">JoSAA</a></li><li><a href="https://www.nmc.org.in/" rel="noopener">NMC</a></li><li><a href="https://www.pci.gov.in/" rel="noopener">PCI</a></li>
        <li><a href="https://www.ugc.gov.in/" rel="noopener">UGC</a></li><li><a href="https://www.openstreetmap.org/copyright" rel="noopener">OpenStreetMap</a>, <a href="https://www.wikidata.org/" rel="noopener">Wikidata</a> (places)</li><li><a href="https://www.reddit.com/" rel="noopener">Reddit</a> (student posts)</li></ul></div>
    </div>
    <div class="wrap fine">Figures are restated from the records each college filed with AISHE, NAAC, NIRF, JoSAA, NMC and UGC. A figure can be old or wrong.
      Links between a record and a college are made by name where the source gives no AISHE code: each such link is an indicator. Student posts are opinions; usernames are not kept.
      Nothing here is an official rating. Check anything important with the college before you pay.</div>
    <div class="wrap credit"><a href="https://labs.s1d.me/" rel="noopener"><img src="img/s1d-labs.png" alt="s1d labs" width="85" height="24"></a>
      <span>A project by <a href="https://labs.s1d.me/" rel="noopener">s1d labs</a> and <a href="https://trideep.vercel.app/" rel="noopener">Trideep Sasmal</a></span></div>`;
  const form = $("#find");
  if (form) wireSearch(form);
}

/* ---------- search: every college, every field (name, short forms, place, university, courses). Slower to open, finds more. ---------- */
let mini, rows, opening;
const STOP = new Set(["of", "and", "the", "for", "in", "at", "&"]);
async function openSearch() {
  rows ||= await getJSON("data/search.json");
  const m = new MiniSearch({
    idField: "i", fields: ["code", "name", "aka", "place", "univ", "courses", "type"], storeFields: [],
    processTerm: t => { t = t.toLowerCase().replace(/[.'`]/g, ""); return t && !STOP.has(t) ? t : null; },
    searchOptions: { boost: { code: 6, aka: 3, name: 3, place: 1.3, univ: .8, courses: .7, type: .6 }, fuzzy: t => t.length > 3 ? .25 : 0, prefix: true, combineWith: "AND" },
  });
  const docs = rows.map((r, i) => ({ i, code: r[R.code], name: r[R.name], aka: r[R.aka], place: `${r[R.district]} ${r[R.state]}`, univ: r[R.univ], courses: r[R.courses], type: r[R.type] }));
  for (let k = 0; k < docs.length; k += 4000) {   // in parts, so the loader keeps moving
    m.addAll(docs.slice(k, k + 4000));
    await new Promise(r => setTimeout(r));
  }
  return mini = m;
}
const loadSearch = () => opening ||= openSearch().catch(e => { opening = null; throw e; });
function find(text) {
  const t = text.trim();
  if (!t) return [];
  let hits = mini.search(t);
  if (!hits.length) hits = mini.search(t, { combineWith: "OR" });
  const one = t.toLowerCase().replace(/[.'`]/g, "");   // "mak" -> MAKAUT: a typed start of a known short form ranks its college first
  const sf = r => one.length >= 2 && !/\s/.test(one) && (r[R.nick] || "").toLowerCase().split(/[\s-]+/).some(a => a.startsWith(one)) ? 4 : 1;
  return hits.map(h => ({ r: rows[h.id], i: h.id, match: h.match, s: h.score * weight(rows[h.id]) * sf(rows[h.id]) })).sort((a, b) => b.s - a.s);
}
// rank: recognised by UGC (2(f) and 12B first) or set up by an Act of Parliament, then NIRF rank and NAAC grade
const INI = "Institute of National Importance";
const weight = r => ({ B: 1.6, U: 1.6, F: 1.35 }[r[R.ugc]] || (r[R.type] === INI ? 1.6 : 1)) * (r[R.nirf] ? 1.5 : 1) * (r[R.grade] ? 1.15 : 1);
const kmTo = (a, b) => 6371 * Math.hypot((b[0] - a[0]) * Math.PI / 180, (b[1] - a[1]) * Math.PI / 180 * Math.cos((a[0] + b[0]) * Math.PI / 360));
const whereAmI = () => new Promise((ok, no) => navigator.geolocation ? navigator.geolocation.getCurrentPosition(p => ok([p.coords.latitude, p.coords.longitude]), no, { timeout: 15000 }) : no(new Error("no location in this browser")));
const HOW = { w: "exact place (Wikidata, by AISHE code)", o: "OpenStreetMap place with the same name in the district", p: "point taken on the ground for the rural roads survey (PMGSY), joined by name", s: "map on the college's own website", a: "coordinates the college gave in its AISHE return", 2: "the point the college gave AISHE in 2015-16 (it typed it; often right, sometimes a few kilometres off)", t: "the town or village in its name or address (GeoNames): right to the town, not the campus", d: "centre of the district (the exact place is not known)" };
const tags = r => `${r[R.grade] ? `<span class="tag naac">NAAC ${esc(r[R.grade])}</span>` : ""}${r[R.nirf] ? `<span class="tag nirf">NIRF ${esc(r[R.nirf])}</span>` : ""}${r[R.jo] ? `<span class="tag jo">JoSAA</span>` : ""}${r[R.med] ? `<span class="tag med">MBBS</span>` : ""}${r[R.ugc] ? `<span class="tag ugc">${{ B: "UGC 2(f) 12B", F: "UGC 2(f)", U: "UGC list" }[r[R.ugc]]}</span>` : ""}`;
const where = r => [r[R.district], r[R.state]].filter(Boolean).join(", ");
function wireSearch(form) {
  const input = $("input", form), list = $(".results", form);
  let sel = -1;
  const draw = () => {
    const all = find(input.value), res = all.slice(0, 8);
    sel = -1;
    list.innerHTML = res.map(({ r }) => `<li><a href="${link(r[R.code])}"><span class="n">${esc(r[R.name])}</span><span class="p">${esc(where(r))} · ${esc(r[R.code])}</span><span class="tags">${tags(r)}</span></a></li>`).join("")
      + (all.length > res.length ? `<li><a class="all" href="search.html?q=${encodeURIComponent(input.value)}">See all ${fmt(all.length)} results</a></li>` : "");
    if (input.value.trim() && !res.length) list.innerHTML = `<li><a><span class="n">No college matches “${esc(input.value)}”.</span><span class="p">Try the town, a course, or the AISHE code (C-12345, U-0123).</span></a></li>`;
  };
  const wait = () => { list.innerHTML = `<li><a><span class="n">Opening every college record…</span><span class="p">The first search takes a few seconds; then it is instant.</span></a></li>`; };
  input.addEventListener("focus", () => { if (!mini) loadSearch().then(() => input.value && draw()).catch(() => {}); });
  input.addEventListener("input", () => { if (mini) return draw(); wait(); loadSearch().then(draw, () => list.innerHTML = `<li><a><span class="n">The college list did not load. Check the connection and type again.</span></a></li>`); });
  input.addEventListener("keydown", e => {
    const items = $$("a[href]", list);
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      sel = Math.max(0, Math.min(items.length - 1, sel + (e.key === "ArrowDown" ? 1 : -1)));
      items.forEach((a, i) => a.setAttribute("aria-selected", i === sel));
    } else if (e.key === "Enter" && sel >= 0 && items[sel]) { e.preventDefault(); items[sel].click(); }
    else if (e.key === "Escape") list.innerHTML = "";
  });
  document.addEventListener("click", e => { if (!form.contains(e.target)) list.innerHTML = ""; });
}

/* ---------- home ---------- */
const TILES = [   // a tile map of India: [short, AISHE state name, column, row]
  ["JK", "Jammu and Kashmir", 3, 0], ["LA", "Ladakh", 4, 0], ["CH", "Chandigarh", 2, 1], ["PB", "Punjab", 3, 1], ["HP", "Himachal Pradesh", 4, 1], ["UK", "Uttarakhand", 5, 1],
  ["RJ", "Rajasthan", 2, 2], ["HR", "Haryana", 3, 2], ["DL", "Delhi", 4, 2], ["UP", "Uttar Pradesh", 5, 2], ["SK", "Sikkim", 7, 2], ["AR", "Arunachal Pradesh", 8, 2],
  ["GJ", "Gujarat", 1, 3], ["MP", "Madhya Pradesh", 3, 3], ["CG", "Chhattisgarh", 4, 3], ["BR", "Bihar", 5, 3], ["WB", "West Bengal", 6, 3], ["AS", "Assam", 7, 3], ["NL", "Nagaland", 8, 3],
  ["DD", "The Dadra and Nagar Haveli and Daman and Diu", 1, 4], ["MH", "Maharashtra", 2, 4], ["TG", "Telangana", 3, 4], ["OD", "Odisha", 4, 4], ["JH", "Jharkhand", 5, 4], ["ML", "Meghalaya", 7, 4], ["MN", "Manipur", 8, 4],
  ["GA", "Goa", 2, 5], ["KA", "Karnataka", 3, 5], ["AP", "Andhra Pradesh", 4, 5], ["TR", "Tripura", 7, 5], ["MZ", "Mizoram", 8, 5],
  ["LD", "Lakshadweep", 1, 6], ["KL", "Kerala", 3, 6], ["TN", "Tamil Nadu", 4, 6], ["PY", "Puducherry", 5, 6], ["AN", "Andaman and Nicobar Islands", 7, 6],
];
const STEPS = [[100, "#F6E3E5"], [1000, "#EDBFC5"], [3000, "#D9808C"], [6000, "#B83A4D"], [Infinity, "#7E1426"]];
const EX = "U-0456";   // the example college on the home page: IIT Madras
async function home() {
  const first = !sessionStorage.getItem("opened");
  const work = Promise.all([getJSON("data/meta.json"), getJSON("data/states.json"), getJSON(`data/c/${shardOf(EX)}.json`).catch(() => ({})),
    first ? loadSearch() : null]);
  const [meta, states, exShard] = await (first ? boot(work, "Opening every college record") : work);
  sessionStorage.setItem("opened", "1");
  $("#facts").innerHTML = [[meta.colleges, "colleges and universities"], [meta.naac, "with a NAAC grade"], [meta.nirf, "in NIRF rankings"],
    [meta.josaa, "with JoSAA cutoffs"], [meta.reddit_posts, "student posts"]].map(([n, t]) => `<li><b>${fmt(n)}</b>${t}</li>`).join("");

  // example sheet: real figures of IIT Madras from its shard; the pen line is our working (placed out of graduating)
  const ex = exShard[EX];
  if (ex) {
    $("#ex-name").textContent = ex.name;
    const r = ex.nirf.filter(x => rankNum(x.rank) && x.category !== "Innovation"), y = Math.max(...r.map(x => x.year));
    const b = r.filter(x => x.year === y).sort((p, q2) => rankNum(p.rank) - rankNum(q2.rank))[0];
    if (b) { $("#ex-nirf-l").textContent = `NIRF ${b.year}, ${b.category}`; $("#ex-nirf").textContent = `#${b.rank}`; }
    const jy = Math.max(...ex.josaa.map(x => x.year)), j = ex.josaa.find(x => x.year === jy && /^Computer Science/.test(x.program) && x.quota === "AI");
    if (j) { $("#ex-jo-l").textContent = `JoSAA ${jy}, Computer Science (OPEN)`; $("#ex-jo").textContent = `closed at ${j.latest.OPEN}`; }
    const w = ex.nirf.find(x => x.placement && (x.placement["UG [4 Years Program(s)]"] || []).some(z => z.graduating));
    const p = w && w.placement["UG [4 Years Program(s)]"].filter(z => z.graduating).at(-1);
    if (p) {
      $("#ex-placed-l").textContent = `Placed, B.Tech batch ${p.graduation_year} (NIRF ${w.year})`;
      $("#ex-placed").textContent = `${fmt(p.placed)} of ${fmt(p.graduating)}`;
      $("#ex-pen").textContent = `${Math.round(100 * p.placed / p.graduating)}% placed${p.higher_studies ? `; ${p.higher_studies} went on to study` : ""}`;
      $("#ex-sal").textContent = lakh(p.median_salary);
    }
    // a plain question from a student, not an insult: this note is the first thing a visitor reads
    const v = (ex.reddit || []).find(p => p.role === "about" && /\?$/.test(p.title || "") && p.title.length < 110 && !/sh[i1*]e?t|f[u*]ck|worst|scam|hell/i.test(p.title));
    if (v) { $("#ex-quote").textContent = `“${v.title}”`; $("#ex-who").textContent = `a student · r/${v.sub}`; }
  }

  // tile map and list
  const total = s => Object.values(states[s] || {}).reduce((a, b) => a + b, 0);
  $("#tilemap").innerHTML = TILES.map(([k, s, c, r]) => {
    const n = total(s), step = STEPS.findIndex(([m]) => n < m);
    return `<a href="state.html?s=${encodeURIComponent(s)}" style="grid-column:${c + 1};grid-row:${r + 1};background:${STEPS[step][1]}" class="${step >= 3 ? "dark" : ""}" title="${esc(s)}: ${fmt(n)} colleges">${k}</a>`;
  }).join("");
  $("#scale").innerHTML = `<span>Colleges per state:</span>` + ["under 100", "100–999", "1,000–2,999", "3,000–5,999", "6,000 and more"].map((t, i) => `<span><i style="background:${STEPS[i][1]}"></i>${t}</span>`).join("");
  $("#states").innerHTML = Object.keys(states).map(s => [s, total(s)]).sort((a, b) => b[1] - a[1])
    .map(([s, n]) => `<li><a href="state.html?s=${encodeURIComponent(s)}">${esc(s.replace(/^The /, ""))}<span>${fmt(n)}</span></a></li>`).join("");

  $("#board-h").textContent = `NIRF ${meta.top_year}, overall: the top ten`;
  $("#board").innerHTML = meta.top.map(t => `<li><span class="r">${t.rank}</span><div><a href="${t.code ? link(t.code) : "#"}">${esc(t.name)}</a><small>${esc(t.city || "")}</small></div><span class="s">score ${t.score ?? ""}</span></li>`).join("");

  const url = location.origin + location.pathname.replace(/index\.html$/, ""), text = $("#share-text").textContent + " " + url;
  $("#share-btns").innerHTML = `<a class="btn" href="https://wa.me/?text=${encodeURIComponent(text)}" rel="noopener" target="_blank">WhatsApp</a>
    <a class="btn" href="https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent($("#share-text").textContent)}" rel="noopener" target="_blank">Telegram</a>
    <a class="btn" href="https://twitter.com/intent/tweet?text=${encodeURIComponent(text)}" rel="noopener" target="_blank">X</a>
    <a class="btn" href="mailto:?subject=${encodeURIComponent("Check the college before counselling")}&body=${encodeURIComponent(text)}">Email</a>
    <button class="btn" id="copy">Copy link</button>`;
  $("#copy").addEventListener("click", e => navigator.clipboard?.writeText(url).then(() => e.target.textContent = "Link copied"));

  if (calm) return;
  // one orchestrated moment on load: the headline, the search, then the record sheet is filled in and the note is stuck on
  gsap.timeline({ defaults: { ease: "power3.out" } })
    .from(".hero .hand, .hero h1", { y: 22, opacity: 0, duration: .7, stagger: .08 })
    .from(".hero .lede, #find, .hero .hint, .hero .or", { y: 12, opacity: 0, duration: .45, stagger: .06 }, "-=.35")
    .from(".example .sheet", { y: 26, opacity: 0, duration: .6 }, "-=.4")
    .from("#ex-rows > *", { opacity: 0, x: -8, duration: .3, stagger: .07 }, "-=.25")
    .from(".example .pen", { clipPath: "inset(0 100% 0 0)", duration: .6, ease: "none" })
    .from("#ex-note", { y: -40, rotation: -10, opacity: 0, duration: .5, ease: "back.out(1.7)" }, "-=.1")
    .from("#facts li", { opacity: 0, y: 8, duration: .35, stagger: .05 }, "-=.3");
  gsap.from("#tilemap a", { scale: 0, opacity: 0, duration: .4, ease: "back.out(2)", stagger: { each: .02, from: "center" }, scrollTrigger: { trigger: "#tilemap", start: "top 80%" } });
  gsap.from("#board li", { opacity: 0, y: -18, rotation: () => gsap.utils.random(-3, 3), duration: .45, stagger: .06, ease: "back.out(1.5)", scrollTrigger: { trigger: "#board", start: "top 80%" } });
}

/* ---------- map: every college with a known place; district centres drawn apart, as counts ---------- */
async function map() {
  const stop = loading($("#map"), "Placing every college");
  await loadSearch().finally(stop);
  const keepF = { "": () => true, ugc: r => r[R.ugc], grade: r => r[R.grade], nirf: r => r[R.nirf], jo: r => r[R.jo], med: r => r[R.med], fee: r => r[R.fee] };
  const exact = (f) => ({ type: "FeatureCollection", features: rows.flatMap((r, i) => r[R.lat] != null && r[R.how] !== "d" && f(r) ? [{ type: "Feature", properties: { i, h: r[R.how] }, geometry: { type: "Point", coordinates: [r[R.lon], r[R.lat]] } }] : []) });
  const centres = (f) => { const m = {}; rows.forEach(r => { if (r[R.how] === "d" && f(r)) { const k = `${r[R.lat]},${r[R.lon]}`; (m[k] ||= { n: 0, lat: r[R.lat], lon: r[R.lon], d: r[R.district] }).n++; } });
    return { type: "FeatureCollection", features: Object.values(m).map(x => ({ type: "Feature", properties: { n: x.n, d: x.d }, geometry: { type: "Point", coordinates: [x.lon, x.lat] } })) }; };
  const nE = () => rows.filter(r => r[R.lat] != null && r[R.how] !== "d").length, nD = rows.filter(r => r[R.how] === "d").length;
  const nH = h => fmt(rows.filter(r => r[R.how] === h).length);
  $("#mnote").innerHTML = `Dark dots: the college's own place: ${nH("w")} from Wikidata and ${nH("a")} from the AISHE return the college posts (both joined on the AISHE code), ${nH("s")} from the map on the college's website, ${nH("p")} from the rural roads survey (PMGSY) and ${nH("o")} from OpenStreetMap (these two joined by name inside the district: an indicator). Light dots: ${nH("2")} points the college gave AISHE in 2015-16 (it typed them; often right, sometimes a few kilometres off) and ${nH("t")} colleges placed at the town or village of their name or address (GeoNames). Hollow circles: ${fmt(nD)} colleges counted at the centre of their district, because no place was found. Map data © <a href="https://www.openstreetmap.org/copyright" rel="noopener">OpenStreetMap</a> contributors; tiles by <a href="https://openfreemap.org/" rel="noopener">OpenFreeMap</a>.`;
  const m = new maplibregl.Map({ container: "map", style: "https://tiles.openfreemap.org/styles/positron", center: [79, 22.5], zoom: 3.9, minZoom: 3, maxBounds: [[60, 4], [100, 38]], attributionControl: { compact: true } });
  m.addControl(new maplibregl.NavigationControl({ showCompass: false }));
  const pop = (i, at) => { const r = rows[i]; new maplibregl.Popup({ maxWidth: "300px" }).setLngLat(at || [r[R.lon], r[R.lat]])
    .setHTML(`<a class="pn" href="${link(r[R.code])}">${esc(r[R.name])}</a><span class="pp">${esc(where(r))} · ${esc(r[R.type])}</span><span class="tags">${tags(r)}</span>`).addTo(m); };
  m.on("load", () => {
    m.addSource("c", { type: "geojson", data: exact(keepF[""]), cluster: true, clusterRadius: 38, clusterMaxZoom: 11 });
    m.addSource("d", { type: "geojson", data: centres(keepF[""]) });
    m.addLayer({ id: "dist", type: "circle", source: "d", paint: { "circle-radius": ["interpolate", ["linear"], ["get", "n"], 1, 4, 100, 12, 1000, 24], "circle-color": "rgba(0,0,0,0)", "circle-stroke-color": "#7E1426", "circle-stroke-width": 1.2, "circle-stroke-opacity": .55 } });
    m.addLayer({ id: "cl", type: "circle", source: "c", filter: ["has", "point_count"], paint: { "circle-color": ["step", ["get", "point_count"], "#D9808C", 50, "#B83A4D", 500, "#7E1426"], "circle-radius": ["step", ["get", "point_count"], 13, 50, 18, 500, 25], "circle-stroke-color": "#fff", "circle-stroke-width": 1.5 } });
    m.addLayer({ id: "cn", type: "symbol", source: "c", filter: ["has", "point_count"], layout: { "text-field": ["get", "point_count_abbreviated"], "text-font": ["Noto Sans Bold"], "text-size": 12 }, paint: { "text-color": "#fff" } });
    m.addLayer({ id: "pt", type: "circle", source: "c", filter: ["!", ["has", "point_count"]], paint: { "circle-color": ["match", ["get", "h"], ["t", "2"], "#D9808C", "#A51C30"], "circle-radius": ["match", ["get", "h"], ["t", "2"], 4.5, 5.5], "circle-stroke-color": "#fff", "circle-stroke-width": 1.5 } });
    m.on("click", "cl", e => { const f = e.features[0]; m.getSource("c").getClusterExpansionZoom(f.properties.cluster_id).then(z => m.easeTo({ center: f.geometry.coordinates, zoom: z })); });
    m.on("click", "pt", e => pop(e.features[0].properties.i));
    m.on("click", "dist", e => { const p = e.features[0].properties; new maplibregl.Popup().setLngLat(e.lngLat).setHTML(`<span class="pn">${fmt(p.n)} colleges in ${esc(p.d)}</span><span class="pp">Placed at the district centre: the exact place is not known.</span><a href="search.html?q=${encodeURIComponent(p.d)}">List them</a>`).addTo(m); });
    for (const l of ["cl", "pt", "dist"]) { m.on("mouseenter", l, () => m.getCanvas().style.cursor = "pointer"); m.on("mouseleave", l, () => m.getCanvas().style.cursor = ""); }
    $("#mshow").addEventListener("change", e => { const f = keepF[e.target.value]; m.getSource("c").setData(exact(f)); m.getSource("d").setData(centres(f)); });
    const want = q.get("c"), i = want ? rows.findIndex(r => r[R.code] === want) : -1;
    if (i >= 0 && rows[i][R.lat] != null) { m.jumpTo({ center: [rows[i][R.lon], rows[i][R.lat]], zoom: rows[i][R.how] === "d" ? 9 : 14 }); pop(i); }
  });
  $("#mnear").addEventListener("click", async e => {
    e.target.textContent = "Finding you…";
    try {
      const me = await whereAmI(), near = rows.map((r, i) => ({ r, i, k: r[R.lat] != null && r[R.how] !== "d" ? kmTo(me, [r[R.lat], r[R.lon]]) : Infinity })).sort((a, b) => a.k - b.k).slice(0, 20).filter(x => x.k < Infinity);
      m.flyTo({ center: [me[1], me[0]], zoom: 11 });
      new maplibregl.Marker({ color: "#231F20" }).setLngLat([me[1], me[0]]).addTo(m);
      $("#mside").hidden = false;
      $("#mside").innerHTML = `<h3>Nearest colleges</h3><ol>${near.map(x => `<li><a href="${link(x.r[R.code])}">${esc(x.r[R.name])}</a><small>${x.k.toFixed(1)} km · ${esc(x.r[R.type])}</small></li>`).join("")}</ol><p class="src">Straight-line distance. Colleges placed by town are included; their distance is to the town.</p>`;
      e.target.textContent = "Colleges near me";
    } catch (err) { e.target.textContent = "Location not shared: allow it in the browser"; }
  });
}

/* ---------- search page: every field, with filters ---------- */
async function search() {
  const text = q.get("q") || "";
  $("#q").value = text;
  const stop = loading($("#wait"), "Opening every college record");
  await loadSearch().finally(stop);
  const base = text ? find(text) : rows.map((r, i) => ({ r, i, s: weight(r) }));
  if (!text) base.sort((a, b) => b.s - a.s || a.r[R.name].localeCompare(b.r[R.name]));
  const count = (key, f = r => r[key]) => { const c = {}; base.forEach(({ r }) => { const v = f(r); if (v) c[v] = (c[v] || 0) + 1; }); return Object.entries(c).sort((a, b) => b[1] - a[1]); };
  const opt = (name, label, list, sel) => `<label>${label}<select name="${name}"><option value="">Any</option>${list.map(([v, n]) => `<option value="${esc(v)}" ${v === sel ? "selected" : ""}>${esc(v)} (${fmt(n)})</option>`).join("")}</select></label>`;
  $("#facets").innerHTML = opt("state", "State", count(R.state), q.get("state")) + opt("type", "Type", count(R.type).slice(0, 40), q.get("type"))
    + opt("mgmt", "Management", count(R.mgmt), q.get("mgmt"))
    + `<label>NAAC grade<select name="grade"><option value="">Any</option><option value="*" ${q.get("grade") === "*" ? "selected" : ""}>Any grade</option>${GRADES.map(g => `<option ${q.get("grade") === g ? "selected" : ""}>${g}</option>`).join("")}</select></label>`
    + `<label>Course level<select name="level"><option value="">Any</option>${Object.entries(LEVELS).map(([k, v]) => `<option value="${k}" ${q.get("level") === k ? "selected" : ""}>${v}</option>`).join("")}</select></label>`
    + `<label>Order<select name="sort"><option value="">Best match</option><option value="near" ${q.get("sort") === "near" ? "selected" : ""}>Nearest to me</option></select></label>`
    + `<label>Also in<select name="also"><option value="">Any list</option>${[["nirf", "NIRF ranking"], ["ugc", "UGC 2(f) or 12B list"], ["jo", "JoSAA (IIT, NIT, IIIT)"], ["med", "NMC (MBBS)"], ["fee", "Fee fixed by a state body"]].map(([k, v]) => `<option value="${k}" ${(q.get("also") === k || q.get(k)) ? "selected" : ""}>${v}</option>`).join("")}</select></label>`;
  const F = () => Object.fromEntries($$("select", $("#facets")).map(s => [s.name, s.value]));
  let shown = 0, list = [];
  const keep = (r, f) => (!f.state || r[R.state] === f.state) && (!f.type || r[R.type] === f.type) && (!f.mgmt || r[R.mgmt] === f.mgmt)
    && (!f.grade || (f.grade === "*" ? !!r[R.grade] : r[R.grade] === f.grade)) && (!f.level || r[R.levels].includes(f.level))
    && (!f.also || !!r[R[f.also]]);
  const why = h => { if (!h.match) return ""; const f = new Set(Object.values(h.match).flat()); f.delete("name"); f.delete("code");
    const words = { aka: "short name", place: "place", univ: "university", courses: "course", type: "type" }; const w = [...f].map(x => words[x]).filter(Boolean);
    return w.length ? `<span class="why">matched on ${w.join(", ")}</span>` : ""; };
  const more = () => {
    const part = list.slice(shown, shown + 50);
    $("#hits").insertAdjacentHTML("beforeend", part.map(h => { const r = h.r; return `<li><a href="${link(r[R.code])}"><span class="n">${esc(r[R.name])}</span>
      <span class="p">${h.k != null && h.k < Infinity ? `<b>${"dt2".includes(h.r[R.how]) ? "about " : ""}${h.k.toFixed(1)} km</b> · ` : ""}${esc(where(r))} · ${esc(r[R.type])}${r[R.univ] ? ` · ${esc(r[R.univ])}` : ""} · ${esc(r[R.code])}</span>${why(h)}<span class="tags">${tags(r)}</span></a></li>`; }).join(""));
    shown += part.length;
    $("#more").innerHTML = shown < list.length ? `<button class="btn" id="mb">Show 50 more of ${fmt(list.length - shown)}</button>` : "";
    $("#mb")?.addEventListener("click", more);
  };
  let me = null;
  const draw = async () => {
    const f = F();
    list = base.filter(h => keep(h.r, f));
    if (f.sort === "near") {
      try { me ||= await whereAmI(); } catch (e) { $("#count").textContent = "Your location was not shared, so the list keeps the best match first. Allow location in the browser to sort by distance."; $("select[name=sort]").value = ""; return draw(); }
      list = list.map(h => ({ ...h, k: h.r[R.lat] != null ? kmTo(me, [h.r[R.lat], h.r[R.lon]]) : Infinity })).sort((a, b) => Math.abs(a.k - b.k) < .5 ? b.s - a.s : a.k - b.k);   // colleges placed at one town point: best match first
    }
    shown = 0; $("#hits").innerHTML = "";
    $("#count").textContent = `${fmt(list.length)} ${list.length === 1 ? "college" : "colleges"}${text ? ` for “${text}”` : ""}.`;
    $("#sh").textContent = text ? `Colleges for “${text}”` : "Search every college";
    document.title = `${text || "Search colleges"} · collegedoor`;
    more();
    const p = new URLSearchParams({ ...(text ? { q: text } : {}), ...Object.fromEntries(Object.entries(f).filter(([, v]) => v)) });
    history.replaceState(null, "", `search.html${p.size ? "?" + p : ""}`);
  };
  $("#facets").addEventListener("change", draw);
  if (q.get("jo")) $("select[name=also]").value = "jo";
  if (q.get("med")) $("select[name=also]").value = "med";
  if (q.get("nirf")) $("select[name=also]").value = "nirf";
  if (q.get("ugc")) $("select[name=also]").value = "ugc";
  draw();
}

/* ---------- college ---------- */
const spark = (vals, lowerIsBetter) => {
  const pts = vals.map((v, i) => [i, v]).filter(([, v]) => v != null && !isNaN(v));
  if (pts.length < 2) return "";
  const ys = pts.map(p => p[1]), lo = Math.min(...ys), hi = Math.max(...ys), w = 110, h = 26;
  const X = i => 4 + (w - 8) * i / (vals.length - 1), Y = v => hi === lo ? h / 2 : lowerIsBetter ? 3 + (h - 6) * (v - lo) / (hi - lo) : h - 3 - (h - 6) * (v - lo) / (hi - lo);
  const d = pts.map(([i, v], k) => `${k ? "L" : "M"}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`).join(" ");
  const [li, lv] = pts.at(-1);
  return `<svg class="spark" viewBox="0 0 ${w} ${h}" role="img" aria-label="${pts.map(p => p[1]).join(", ")}"><path d="${d}"/><circle cx="${X(li)}" cy="${Y(lv)}" r="2.6"/></svg>`;
};
const progName = p => p.replace(/^(\S+) \[(\d+) Years? Program\(s\)\]$/, (m, l, y) => `${l} programmes of ${y} years`).replace(/\[|\]/g, "");   // NIRF "UG [4 Years Program(s)]"
const rankNum = v => { const n = parseInt(String(v ?? "").replace(/\D/g, ""), 10); return isNaN(n) ? null : n; };
// table(["Name", "#Count"], rows html, tbody id): a "#" before a heading right-aligns that column
const table = (head, body, tid = "") => `<div class="tbl"><table><thead><tr>${head.map(h => `<th${h.startsWith("#") ? ' class="num"' : ""}>${esc(h.replace(/^#/, ""))}</th>`).join("")}</tr></thead><tbody${tid ? ` id="${tid}"` : ""}>${body}</tbody></table></div>`;

async function college() {
  const code = q.get("c") || "";
  const stop = loading($("#record"), "Reading the college record");
  const [shard, boards] = await Promise.all([getJSON(`data/c/${shardOf(code)}.json`).catch(() => ({})), getJSON("data/boards.json").catch(() => ({}))]).finally(stop);
  const c = shard[code];
  if (!c) { $("#head").innerHTML = `<div><h1>No college with the code “${esc(code)}”.</h1><p class="place">Search for it by name: <a href="search.html">all colleges</a>.</p></div>`; return; }
  document.title = `${c.name} · collegedoor`;
  const n = c.naac, ug = c.ugc, nm = c.nmc, ini = c.type === INI;
  const ranked = c.nirf.filter(r => rankNum(r.rank) && r.category !== "Innovation");
  const best = ranked.length ? ranked.filter(r => r.year === Math.max(...ranked.map(x => x.year))).sort((a, b) => (a.category !== "Overall") - (b.category !== "Overall") || rankNum(a.rank) - rankNum(b.rank))[0] : null;
  const seats = c.programs.reduce((a, p) => a + (p.intake || 0), 0);

  $("#crumbs").innerHTML = `<a href="index.html">Home</a> › <a href="state.html?s=${encodeURIComponent(c.state)}">${esc(c.state.replace(/^The /, ""))}</a> › ${esc(c.district || "")}`;
  $("#head").innerHTML = `<div><h1>${esc(c.name)}</h1><p class="place">${esc([c.district, c.state.replace(/^The /, "")].filter(Boolean).join(", "))}${c.est ? ` · established ${esc(c.est)}` : ""}</p>
      <div class="chips"><span class="tag">${esc(c.type || c.kind)}</span>${c.mgmt ? `<span class="tag">${esc(c.mgmt)}</span>` : ""}${n ? `<span class="tag naac">NAAC ${esc(n.grade)}</span>` : ""}
      ${best ? `<span class="tag nirf">NIRF ${best.year} ${esc(best.category)} #${esc(best.rank)}</span>` : ""}${ug ? `<span class="tag">UGC ${esc(ug.status)}</span>` : ""}
      ${c.josaa.length ? `<span class="tag jo">JoSAA</span>` : ""}${nm ? `<span class="tag med">MBBS ${fmt(nm.seats)} seats</span>` : ""}<span class="tag">AISHE ${esc(c.code)}</span></div>
      <div class="btns" style="margin-top:14px">${c.web ? `<a class="btn main" ${ext(c.web)}>Official website</a>` : ""}<button class="btn" id="share">Share this page</button></div></div>
    ${n ? `<div class="seal" title="NAAC grade, declared ${esc(n.date)}"><span class="l">NAAC</span><span class="g">${esc(n.grade)}</span><span class="l">CGPA ${esc(n.cgpa)}<br>${esc(n.date)}</span></div>`
        : best ? `<div class="seal" title="NIRF ${best.year}, ${esc(best.category)}"><span class="l">NIRF ${best.year}</span><span class="g">#${esc(best.rank)}</span><span class="l">${esc(best.category)}</span></div>`
        : ini ? `<div class="seal none"><span class="l">Institute of</span><span class="g">national importance</span><span class="l">by Act of Parliament</span></div>`
        : `<div class="seal none"><span class="l">NAAC</span><span class="g">no grade</span><span class="l">in the 2025 list</span></div>`}`;
  $("#share").addEventListener("click", e => (navigator.share ? navigator.share({ title: c.name, url: location.href }) : navigator.clipboard.writeText(location.href).then(() => e.target.textContent = "Link copied")).catch(() => {}));

  const S = [];   // [id, title, html]
  const row = (k, v) => v ? `<dt>${k}</dt><dd>${v}</dd>` : "";

  // overview: key numbers and the record sheet
  const keys = [[c.programs.length || null, "courses in AISHE"], [seats || null, "seats a year (intake)"], [n ? n.grade : null, `NAAC grade${n ? ", " + n.date : ""}`],
    [best ? "#" + best.rank : null, best ? `NIRF ${best.year}, ${best.category}` : ""], [nm ? nm.seats : null, "MBBS seats (NMC)"], [c.josaa.length || null, "JoSAA programme lines"]].filter(k => k[0] != null);
  S.push(["overview", "Overview", `${keys.length ? `<div class="keys">${keys.map(([v, t]) => `<div class="key"><b>${typeof v === "number" ? fmt(v) : esc(v)}</b><span>${esc(t)}</span></div>`).join("")}</div>` : ""}
    <div class="record"><div class="top"><span class="stamp">AISHE record · ${esc(c.code)}</span><span class="small muted">filled in by the college</span></div><dl>
    ${row("Name", esc(c.name))}${row("Type", esc(c.type))}${row("Management", esc(c.mgmt))}${row("Established", esc(c.est))}${row("Area", esc(c.location))}
    ${row("Affiliated to", c.university ? `${c.university_code ? `<a href="${link(c.university_code)}">${esc(c.university)}</a>` : esc(c.university)}${c.university_type ? ` (${esc(c.university_type)})` : ""}` : "")}
    ${row("Address", esc(c.address))}${row("District, state", esc([c.district, c.state].filter(Boolean).join(", ")))}
    ${row("Website", c.web ? `<a ${ext(c.web)}>${esc(c.web.replace(/^https?:\/\//, ""))}</a>` : "")}
    ${row("NAAC", n ? `Grade ${esc(n.grade)}, CGPA ${esc(n.cgpa)}, cycle ${esc(n.cycle)}, declared ${esc(n.date)}`
      : ini ? "Not graded. Institutes of National Importance are set up by Acts of Parliament; most of them do not take NAAC grading." : "No grade in the NAAC list of 14 August 2025")}
    ${row("UGC", ug ? `${esc(ug.status)}${ug.type ? ` (${esc(ug.type)})` : ""}${ug.upto ? `, teaching up to ${esc(ug.upto)}` : ""}${ug.govt ? `, ${esc(ug.govt)}` : ""} <span class="small muted">(UGC's name: ${esc(ug.name)}; matched by name${ug.how === "name+town" ? " and town" : ""})</span>`
      : ini ? "Not in the UGC lists: an Institute of National Importance is recognised by its own Act." : `Not found in the UGC 2(f) and 12B lists by name. A name can be missed: check the <a href="https://www.ugc.gov.in/" rel="noopener" target="_blank">UGC lists</a>.`)}
    ${row("Medical (NMC)", nm ? `${fmt(nm.seats)} MBBS seats, since ${esc(nm.since)} <span class="small muted">(matched by name)</span>` : "")}
    ${row("Location", c.geo ? `${HOW[c.geo.how[0]] ? esc(HOW[c.geo.how[0]]) : ""}: <a href="map.html?c=${encodeURIComponent(c.code)}">open on the map</a> · <a href="https://www.openstreetmap.org/?mlat=${c.geo.lat}&mlon=${c.geo.lon}#map=${c.geo.how === "district" ? 10 : 17}/${c.geo.lat}/${c.geo.lon}" rel="noopener" target="_blank">OpenStreetMap</a>` : "")}
    ${row("AISHE code", esc(c.code))}</dl></div>`]);

  // courses
  if (c.programs.length) {
    const lv = [...new Set(c.programs.map(p => p.level).filter(Boolean))];
    S.push(["courses", "Courses and seats", `<p class="src">From AISHE, ${c.programs.length} courses. Seats are the yearly intake the college reported.</p>
      <div class="filter"><input id="cf" type="search" placeholder="Filter courses (e.g. computer, B.Pharm)"><button class="pill" aria-pressed="true" data-l="">All ${c.programs.length}</button>
      ${lv.map(l => `<button class="pill" aria-pressed="false" data-l="${esc(l)}">${esc(l)} ${c.programs.filter(p => p.level === l).length}</button>`).join("")}</div>
      ${table(["Programme", "Subject", "Level", "#Seats", "#Years", "Mode"], "", "cbody")}`]);
  } else S.push(["courses", "Courses and seats", `<p class="empty">${c.programs_note ? esc(c.programs_note) : "The course list of this college is not collected yet. AISHE gives it for about one college in seven so far."}</p>`]);

  // fees: fixed by state fee bodies, or given in the WBJEEB profile; fee pages on the college website
  const fs = c.fees || [], fstate = c.state.replace(/^The /, "");
  const byCourse = list => Object.values(list.reduce((a, f) => ((a[f.course] ||= []).push(f), a), {})).map(l => l.sort((x, y) => x.year.localeCompare(y.year)));
  let fh = "";
  const fra = fs.filter(f => f.src === "fra"), frc = fs.filter(f => f.src === "frc");
  if (fra.length) fh += `<h3>Maharashtra Fee Regulating Authority</h3><p class="src">Fee a year that the <a href="https://mahafra.org/" rel="noopener" target="_blank">FRA</a> fixed for the institute: tuition plus development fee. The line shows the fee over the years.</p>
    ${table(["Course", "Year", "#Fee a year", "#Tuition", "#Development", "Over the years"], byCourse(fra).map(l => { const f = l.at(-1);
      return `<tr><td>${esc(f.course)}</td><td>${esc(f.year)}</td><td class="num">₹${fmt(f.fee)}</td><td class="num">${f.tuition ? "₹" + fmt(f.tuition) : ""}</td><td class="num">${f.dev ? "₹" + fmt(f.dev) : ""}</td><td>${spark(l.map(x => x.fee))}</td></tr>`; }).join(""))}`;
  if (frc.length) fh += `<h3>Gujarat Fee Regulatory Committee (technical)</h3><p class="src">Fee a year that the <a href="https://frctech.gujarat.gov.in/FeeStructure" rel="noopener" target="_blank">FRC</a> approved, for each year of its three-year block.</p>
    ${table(["Course", ...[...new Set(frc.map(f => f.year))].sort().map(y => "#" + y)], byCourse(frc).map(l => `<tr><td>${esc(l[0].course)}</td>${[...new Set(frc.map(f => f.year))].sort().map(y => { const f = l.find(x => x.year === y); return `<td class="num">${f ? "₹" + fmt(f.fee) : ""}</td>`; }).join("")}</tr>`).join(""))}`;
  for (const w of fs.filter(f => f.src === "wbjeeb"))
    fh += `<h3>West Bengal JEE Board profile</h3><p class="src">Fees per semester that the institute gave to WBJEEB. WBJEEB does not check them. <a href="${esc(w.url)}" rel="noopener" target="_blank">Profile file</a></p>
      <div class="keys">${w.sem.map((v, i) => `<div class="key"><b>₹${fmt(v)}</b><span>semester ${i + 1}</span></div>`).join("")}</div>`;
  const fw = c.fee_web || [];
  if (fw.length) fh += `<h3>From the college's website</h3><p class="src">Fees as the college publishes them on its own website, in rupees. Nobody checks them. The column names are the college's own: a fee can be per year, per semester or for the whole course.</p>
    ${fw.map(t => `<div style="margin-top:12px"><p class="src">${esc(t.context || t.year || "")} <a href="${esc(t.url)}" rel="noopener" target="_blank">source</a></p>
      ${table([t.label || "", ...t.columns.map(h => "#" + h)], t.rows.map(r => `<tr><td>${esc(r.label)}</td>${r.rs.map(v => `<td class="num">${v != null ? "₹" + fmt(v) : ""}</td>`).join("")}</tr>`).join(""))}</div>`).join("")}`;
  if (c.fee_pages.length) fh += `<h3>Fee pages on the college website</h3><ul>${c.fee_pages.map(l => `<li><a ${ext(l.url)}>${esc(l.text || l.url)}</a></li>`).join("")}</ul>`;
  const feeBodies = Object.entries(boards[c.state] || boards[fstate] || {}).filter(([k]) => /\bfee/i.test(k));
  S.push(["fees", "Fees", fh ? `${fh}<p class="src" style="margin-top:8px">${fra.length || frc.length ? "The fee body's institute name was matched to this college by name. Hostel, mess and exam fees are not included in its figures. " : ""}Check the fee with the college before you pay.</p>`
    : `<p class="empty">No fee figures for this college yet. We collect fees fixed by the state fee bodies of Maharashtra and Gujarat, fees in WBJEEB profiles (West Bengal) and fee tables on college websites.</p>
      ${feeBodies.length ? `<h3>Fee bodies in ${esc(fstate)}</h3><ul>${feeBodies.map(([k, u]) => { const [b, ...w] = k.split(": "); return `<li><a ${ext(u)}>${esc(b)}</a>${w.length ? `: ${esc(w.join(": "))}` : ""}</li>`; }).join("")}</ul>` : ""}`]);

  // admission
  const st = boards[c.state] || boards[c.state.replace(/^The /, "")] || {};
  const how = [];
  if (c.josaa.length) how.push(`<li><b>JoSAA</b> counselling, after JEE Main or JEE Advanced. Closing ranks are under Cutoffs. <a href="https://josaa.nic.in/" rel="noopener" target="_blank">josaa.nic.in</a></li>`);
  if (nm) how.push(`<li><b>NEET-UG</b> for MBBS. The Medical Counselling Committee runs the all-India quota (<a href="https://mcc.nic.in/" rel="noopener" target="_blank">mcc.nic.in</a>); the state runs the state quota.</li>`);
  if (c.university && c.kind === "colleges") how.push(`<li>An affiliated college: admission rules come from the state and from ${c.university_code ? `<a href="${link(c.university_code)}">${esc(c.university)}</a>` : esc(c.university)}.</li>`);
  S.push(["admission", "Admission", `<p class="src">How seats here are filled, and the official bodies of ${esc(c.state.replace(/^The /, ""))} that publish lists, cutoffs and fees.</p>
    ${how.length ? `<ul>${how.join("")}</ul>` : ""}
    ${Object.keys(st).length ? `<h3>Official bodies in ${esc(c.state.replace(/^The /, ""))}</h3>${table(["Body", "What the page holds"], Object.entries(st).map(([k, u]) => { const [b, ...w] = k.split(": "); return `<tr><td><a ${ext(u)}>${esc(b)}</a></td><td>${esc(w.join(": "))}</td></tr>`; }).join(""))}` : `<p class="empty">No state body link found for this state yet.</p>`}`]);

  // cutoffs
  if (c.josaa.length) {
    const years = [...new Set(c.josaa.flatMap(r => Object.keys(r.open)))].sort();
    const insts = [...new Set(c.josaa.map(r => r.institute))];
    const quotas = [...new Set(c.josaa.map(r => r.quota))];
    S.push(["cutoffs", "Cutoffs (JoSAA closing ranks)", `<p class="src">Closing rank of the last round, gender-neutral seats, from JoSAA ${years[0]} to ${years.at(-1)}. A lower rank is harder to get. The line shows the OPEN closing rank over the years (up = harder).</p>
      <div class="filter"><input id="jf" type="search" placeholder="Filter programmes (e.g. computer)">${quotas.length > 1 ? quotas.map((x, i) => `<button class="pill" aria-pressed="${i ? "false" : "true"}" data-q="${esc(x)}">${esc({ AI: "All India", HS: "Home state", OS: "Other state" }[x] || x)}</button>`).join("") : ""}</div>
      ${table([...(insts.length > 1 ? ["Institute"] : []), "Programme", "Year", "#OPEN", "#EWS", "#OBC-NCL", "#SC", "#ST", "OPEN over the years"], "", "jbody")}
      <p class="src" style="margin-top:8px">“P” after a rank: a preparatory-course rank. Source: <a href="https://josaa.nic.in/" rel="noopener" target="_blank">JoSAA</a>. The institute name was matched to this college by name.</p>`]);
  }

  // placements
  let ph = "";
  const withP = c.nirf.find(r => r.placement && Object.values(r.placement).some(l => (l || []).some(x => x.graduating)));
  if (withP) {
    ph += `<p class="src">What the college reported to NIRF ${withP.year} (${esc(withP.category)}). Median salary is per year, of those placed. <a href="${esc(withP.pdf || "#")}" rel="noopener" target="_blank">NIRF data file</a></p>`;
    for (const [prog, list] of Object.entries(withP.placement)) {
      const rowsP = (list || []).filter(x => x.graduating);
      if (!rowsP.length) continue;
      const last = rowsP.at(-1), pct = v => last.graduating ? Math.min(100, 100 * (v || 0) / last.graduating) : 0;
      ph += `<div class="place"><h3>${esc(progName(prog))}, batch of ${esc(last.graduation_year)}</h3>
        ${last.median_salary ? `<div class="salary">${lakh(last.median_salary)}</div><p class="src">median salary of those placed</p>` : ""}
        <div class="meter"><span>Placed</span><span class="track"><span class="fill" style="width:${pct(last.placed)}%"></span></span><span class="v">${fmt(last.placed)} of ${fmt(last.graduating)}</span></div>
        <div class="meter"><span>Higher studies</span><span class="track"><span class="fill hs" style="width:${pct(last.higher_studies)}%"></span></span><span class="v">${fmt(last.higher_studies)}</span></div>
        ${rowsP.length > 1 ? `<details class="more"><summary>All ${rowsP.length} batches</summary>${table(["Batch", "#Graduating", "#Placed", "#Higher studies", "#Median salary"],
          rowsP.map(x => `<tr><td>${esc(x.graduation_year)}</td><td class="num">${fmt(x.graduating)}</td><td class="num">${fmt(x.placed)}</td><td class="num">${fmt(x.higher_studies)}</td><td class="num">${lakh(x.median_salary)}</td></tr>`).join(""))}</details>` : ""}</div>`;
    }
  }
  const other = c.placements_other || [];
  for (const w of other.filter(x => x.src === "wbjeeb")) {
    ph += `<div class="place"><h3>West Bengal JEE Board profile</h3><p class="src">The institute gave these figures to WBJEEB. WBJEEB does not check them. <a href="${esc(w.url)}" rel="noopener" target="_blank">Profile file</a></p>
      ${table(["Year", "#Placed (campus)", "#Highest pay", "#Average pay"], w.rows.map(r => `<tr><td>${esc(r.year)}</td><td class="num">${r.placed_pct != null ? r.placed_pct + "%" : ""}</td><td class="num">${r.max_ctc_rs ? lakh(r.max_ctc_rs) : esc(r.max_ctc_text || "")}</td><td class="num">${r.avg_ctc_rs ? lakh(r.avg_ctc_rs) : esc(r.avg_ctc_text || "")}</td></tr>`).join(""))}
      ${w.fees_sem_rs && w.fees_sem_rs.length ? `<p class="src" style="margin-top:8px">Fees per semester (₹): ${w.fees_sem_rs.map(fmt).join(", ")}</p>` : ""}</div>`;
  }
  const hs = other.filter(x => x.src === "hstes");
  if (hs.length) {
    const latest = [...new Set(hs.map(x => x.session))].sort().at(-2) || hs[0].session;   // the last session is often still studying
    ph += `<div class="place"><h3>Haryana HSTES, batch ${esc(latest)}</h3><p class="src">Placement figures the institute reported to the Haryana State Technical Education Society.</p>
      ${table(["Course and branch", "#Seats", "#Eligible", "#Placed", "#Higher studies"], hs.filter(x => x.session === latest).map(x => `<tr><td>${esc(x.course)}, ${esc(x.branch)}</td><td class="num">${fmt(x.intake)}</td><td class="num">${fmt(x.eligible)}</td><td class="num">${fmt(x.placed)}</td><td class="num">${fmt(x.higher_study)}</td></tr>`).join(""))}</div>`;
  }
  const mk = other.filter(x => x.src === "makaut").sort((a, b) => b.year - a.year);
  if (mk.length) {
    ph += `<div class="place"><h3>Campus placement list of the university</h3><p class="src">Students of the university's own departments, from its yearly placement files. Pay is not given.</p>
      ${table(["Year", "#Students placed", "Employers with most offers"], mk.map(x => `<tr><td><a href="${esc(x.url)}" rel="noopener" target="_blank">${x.year}</a></td><td class="num">${fmt(x.placed)}</td><td>${Object.entries(x.by_company).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([k, v]) => `${esc(k)} (${v})`).join(", ")}</td></tr>`).join(""))}</div>`;
  }
  const web = other.filter(x => x.src === "web").flatMap(x => x.tables);
  if (web.length) {
    const pay = v => v != null ? lakh(Math.round(v * 1e5)) : "";
    const top = o => Object.entries(o || {}).slice(0, 5).map(([k, v]) => `${esc(k)} (${v})`).join(", ");
    const yr = t => t.by_year && Object.keys(t.by_year).length > 1 ? `${esc(Object.keys(t.by_year).sort()[0])} to ${esc(Object.keys(t.by_year).sort().at(-1))}` : esc(t.year || "year not given");
    const src = t => `<a href="${esc(t.url)}" rel="noopener" target="_blank">source</a>`;
    const lists = web.filter(t => t.shape === "students" || t.shape === "companies").sort((a, b) => String(b.year || "").localeCompare(String(a.year || "")));
    const summ = web.filter(t => t.shape === "years" || t.shape === "courses");
    ph += `<div class="place"><h3>From the college's website</h3><p class="src">The college publishes these lists and figures on its own website. Nobody checks them, and a college can show only its good years.
      Counts are made from the lists; the names of students are not kept. Pay is per year.</p>
      ${lists.length ? (paid => table(["Year", "#Placed", ...(paid ? ["#Highest pay", "#Median pay"] : []), "Employers with most offers", ""], lists.map(t => `<tr><td>${yr(t)}</td><td class="num">${fmt(t.placed ?? t.offers)}</td>
        ${paid ? `<td class="num">${pay(t.pay_lpa?.highest)}</td><td class="num">${pay(t.pay_lpa?.median)}</td>` : ""}<td>${top(t.by_company)}</td><td>${src(t)}</td></tr>`).join("")))(lists.some(t => t.pay_lpa)) : ""}
      ${summ.map(t => { const k = t.shape === "years" ? "year" : "course", cols = ["placed", "offers", "eligible", "companies", "highest_lpa", "average_lpa", "median_lpa"].filter(c => t.rows.some(r => r[c] != null));
        const name = { placed: "#Placed", offers: "#Offers", eligible: "#Eligible", companies: "#Companies", highest_lpa: "#Highest pay", average_lpa: "#Average pay", median_lpa: "#Median pay" };
        return `<div style="margin-top:12px">${table([k === "year" ? "Year" : "Course", ...cols.map(c => name[c])], t.rows.map(r => `<tr><td>${esc(r[k])}</td>${cols.map(c => `<td class="num">${c.endsWith("_lpa") ? pay(r[c]) : fmt(r[c])}</td>`).join("")}</tr>`).join(""))}
          <p class="src">${t.year && k === "course" ? `Year ${esc(t.year)}. ` : ""}${src(t)}</p></div>`; }).join("")}</div>`;
  }
  S.push(["placements", "Placements", ph || `<p class="empty">No placement figures yet. We collect them from NIRF data files, NAAC reports and placement pages on college websites, WBJEEB (West Bengal), HSTES (Haryana) and university lists.</p>`]);

  // rankings
  if (c.nirf.length) {
    const cats = [...new Set(c.nirf.map(r => r.category))];
    S.push(["rankings", "Rankings", `<p class="src">National Institutional Ranking Framework, Ministry of Education. The line shows the rank over the years (up = better).</p>
      ${table(["List", "Latest", "#Rank", "#Score", "Over the years", ""], cats.map(cat => {
        const l = c.nirf.filter(r => r.category === cat).sort((a, b) => a.year - b.year), last = l.at(-1);
        return `<tr><td>${esc(cat)}</td><td>${last.year}</td><td class="num">${esc(last.rank)}</td><td class="num">${last.score ?? ""}</td><td>${spark(l.map(r => rankNum(r.rank)), true)}</td>
          <td>${last.pdf ? `<a href="${esc(last.pdf)}" rel="noopener" target="_blank">data file</a>` : ""}</td></tr>`; }).join(""))}
      <details class="more"><summary>Every year</summary>${table(["Year", "List", "#Rank", "#Score"], c.nirf.map(r => `<tr><td>${r.year}</td><td>${esc(r.category)}</td><td class="num">${esc(r.rank)}</td><td class="num">${r.score ?? ""}</td></tr>`).join(""))}</details>`]);
  } else S.push(["rankings", "Rankings", `<p class="empty">Not in the NIRF lists of 2018 to 2025. NIRF ranks only the institutions that take part.</p>`]);

  // medical
  if (nm) S.push(["medical", "Medical seats (NMC)", `<p class="src">National Medical Commission college list${nm.updated ? `, updated ${esc(nm.updated)}` : ""}. NMC's name for the college: ${esc(nm.name)}.</p>
    <div class="keys"><div class="key"><b>${fmt(nm.seats)}</b><span>MBBS seats</span></div><div class="key"><b>${esc(nm.since || "")}</b><span>MBBS since</span></div><div class="key"><b>${esc(nm.mgmt || "")}</b><span>management (NMC)</span></div></div>
    ${nm.status ? `<p class="small">${esc(nm.status)}</p>` : ""}
    ${c.nmc_pg.length ? `<h3>Postgraduate medical seats</h3>${table(["Course", "Type", "#Seats"], c.nmc_pg.map(p => `<tr><td>${esc(p.course)}</td><td>${esc(p.type)}</td><td class="num">${fmt(p.seats)}</td></tr>`).join(""))}` : ""}`]);

  // pharmacy (PCI): one row per course; the latest session first. Rows with neither intake nor session say nothing, so they are left out.
  if (c.pci) {
    const PL = {"degree": "approved u/s 12", "diploma": "approved u/s 12", "degree-conduct": "approved for conduct", "diploma-conduct": "approved for conduct"};
    const best = {};
    for (const r of c.pci.courses) {
      if (r.intake == null && !r.session) continue;
      const k = r.course + "|" + r.code, o = best[k];
      if (!o || (r.session || "") > (o.session || "") || ((r.session || "") === (o.session || "") && (r.intake || 0) > (o.intake || 0))) best[k] = r;
    }
    const rowsP = Object.values(best).sort((a, b) => (b.session || "").localeCompare(a.session || "") || a.course.localeCompare(b.course));
    const codes = Object.entries(c.pci.codes);
    S.push(["pharmacy", "Pharmacy courses (PCI)", `<p class="src">Pharmacy Council of India lists of approved institutions. The intake and session come from the council's decision text. Joined by name and town: check the name PCI uses.</p>
      ${rowsP.length ? table(["Course", "#Intake", "Session", "Status"], rowsP.map(r => `<tr><td>${esc(r.course)}</td><td class="num">${r.intake ?? ""}</td><td>${esc(r.session || "")}</td><td>${PL[r.list] || ""}</td></tr>`).join(""))
        : `<p class="empty">The council's decisions for this college give no intake or session.</p>`}
      <p class="small">${codes.map(([k, v]) => `${esc(k)}: ${esc(v.name)}${v.exam ? ` (examining body ${esc(v.exam)})` : ""}`).join("<br>")}</p>`]);
  }

  // nearby
  if (c.around.length) S.push(["nearby", "Nearest colleges", `<p class="src">Within 30 km in a straight line. Some places are known only to the town, so a distance can be off by a few kilometres.</p>
    <ul class="nearby">${c.around.map(([k, nm2, g, t, d]) => `<li><a href="${link(k)}">${esc(nm2)}<small>${d} km · ${esc(t)}${g ? ` · NAAC ${esc(g)}` : ""}</small></a></li>`).join("")}</ul>
    <p style="margin-top:12px"><a href="map.html?c=${encodeURIComponent(c.code)}">Open the map</a> · <a href="state.html?s=${encodeURIComponent(c.state)}#d-${encodeURIComponent(c.district)}">All colleges in ${esc(c.district)}</a></p>`]);
  else if (c.near && c.near.list.length) S.push(["nearby", `Other colleges in ${c.district || "this district"}`, `<p class="src">${fmt(c.near.n)} colleges in this district in AISHE. Ranked and graded ones first.</p>
    <ul class="nearby">${c.near.list.map(([k, nm2, g, t]) => `<li><a href="${link(k)}">${esc(nm2)}<small>${esc(t)}${g ? ` · NAAC ${esc(g)}` : ""}</small></a></li>`).join("")}</ul>
    <p style="margin-top:12px"><a href="state.html?s=${encodeURIComponent(c.state)}#d-${encodeURIComponent(c.district)}">All colleges in ${esc(c.district)}</a></p>`]);

  // questions people ask, answered only from the records above
  const faq = [], nm0 = esc(c.name), place = esc([c.district, fstate].filter(Boolean).join(", "));
  faq.push([`Where is ${nm0}?`, `In ${place}${c.address ? `. Address in AISHE: ${esc(c.address)}` : ""}.${c.web ? ` Website: <a ${ext(c.web)}>${esc(c.web.replace(/^https?:\/\//, ""))}</a>.` : ""}`]);
  faq.push([`Is ${nm0} recognised by UGC?`, ug ? `The UGC list gives ${esc(ug.status)}${ug.type ? ` (${esc(ug.type)})` : ""}. 2(f) means the UGC recognises it; 12B means it can also get central grants. The link to the UGC list is by name: check it on <a href="https://www.ugc.gov.in/" rel="noopener" target="_blank">ugc.gov.in</a>.`
    : ini ? "It is an Institute of National Importance, set up by an Act of Parliament. It gives its own degrees and does not need UGC recognition." : "We did not find it in the UGC 2(f) and 12B lists by name. Ask the college for its UGC letter, or check the list on ugc.gov.in."]);
  faq.push([`What is the NAAC grade of ${nm0}?`, n ? `${esc(n.grade)} (CGPA ${esc(n.cgpa)}), declared ${esc(n.date)}, cycle ${esc(n.cycle)}. A grade is valid for five years from that date.` : ini ? "It has no NAAC grade. Most Institutes of National Importance do not take NAAC grading." : "It has no grade in the NAAC list of 14 August 2025. Ask the college if it applied."]);
  if (best) faq.push([`What is the NIRF rank of ${nm0}?`, `#${esc(best.rank)} in the NIRF ${best.year} ${esc(best.category)} list${ranked.length > 1 ? `. All its ranks are under Rankings` : ""}.`]);
  if (c.programs.length) faq.push([`Which courses does ${nm0} offer?`, `AISHE lists ${c.programs.length} courses${seats ? ` with ${fmt(seats)} seats a year` : ""}. The full list is under Courses and seats.`]);
  const lastFee = fra.length || frc.length ? byCourse([...fra, ...frc]).map(l => l.at(-1)).sort((a, b) => b.year.localeCompare(a.year))[0] : null;
  faq.push([`What is the fee at ${nm0}?`, lastFee ? `For ${esc(lastFee.course)}, ₹${fmt(lastFee.fee)} a year in ${esc(lastFee.year)}, fixed by the ${lastFee.src === "fra" ? "Maharashtra FRA" : "Gujarat FRC"}. Other courses are under Fees.`
    : fs.length || (c.fee_web || []).length ? "The institute's own fee figures are under Fees." : "We do not have its fee yet. Ask the college for the fee in writing, and check it with the state fee body if there is one."]);
  if (c.josaa.length) { const yr = Math.max(...c.josaa.map(r => r.year)), j = c.josaa.filter(r => r.year === yr && r.quota !== "HS" && rankNum(r.latest.OPEN)).sort((a, b) => rankNum(a.latest.OPEN) - rankNum(b.latest.OPEN))[0];
    if (j) faq.push([`What JoSAA rank do I need for ${nm0}?`, `In JoSAA ${yr} (round ${j.round}), the hardest programme to get was ${esc(j.program)}: it closed at rank ${esc(j.latest.OPEN)} for OPEN seats. Every programme is under Cutoffs.`]); }
  if (withP) { const ps = Object.entries(withP.placement).filter(([, l]) => (l || []).some(x => x.graduating)), [prog, list] = ps.find(([k]) => /^UG \[4/.test(k)) || ps[0], x = list.filter(y => y.graduating).at(-1);
    faq.push([`How are placements at ${nm0}?`, `The college told NIRF ${withP.year} that ${fmt(x.placed)} of ${fmt(x.graduating)} graduates of its ${esc(progName(prog))} (batch ${esc(x.graduation_year)}) were placed${x.median_salary ? `, with a median salary of ${lakh(x.median_salary)} a year` : ""}.`]); }
  if (nm) faq.push([`How many MBBS seats does ${nm0} have?`, `${fmt(nm.seats)}, in the NMC college list${nm.updated ? ` updated ${esc(nm.updated)}` : ""}. Admission is through NEET-UG.`]);
  if (c.university && c.kind === "colleges") faq.push([`Which university is ${nm0} affiliated to?`, `${esc(c.university)}. The university holds the exams and gives the degree.`]);
  if (how.length) faq.push([`How do I get admission to ${nm0}?`, `<ul>${how.join("")}</ul>`]);
  if (c.reddit_total) faq.push([`What do students say about ${nm0}?`, `${fmt(c.reddit_total)} Reddit posts name it. The ones with most votes are under What students say. They are opinions, not checked facts.`]);
  S.push(["faq", "Questions people ask", `<p class="src">Answers come only from the records on this page.</p>
    <div class="faq">${faq.map(([qq, a]) => `<details><summary>${qq}</summary><div>${a}</div></details>`).join("")}</div>`]);

  S.push(["sources", "Sources", `<ul class="small">
    <li>AISHE (All India Survey on Higher Education), Ministry of Education: name, type, address, courses and seats.</li>
    <li>NAAC list of accredited institutions, 14 August 2025: grade, CGPA, cycle, date.</li>
    <li>NIRF 2017 to 2025: ranks, scores and the data file each institution sent (placements, salaries, intake).</li>
    <li>JoSAA opening and closing ranks 2016 to 2025; NMC college lists; UGC lists of 2(f) and 12B institutions; WBJEEB, HSTES and university placement files.</li>
    <li>Fees: Maharashtra Fee Regulating Authority, Gujarat Fee Regulatory Committee (technical), WBJEEB institute profiles and the fee pages of the college's own website.</li>
    <li>Records that carry no AISHE code are joined by name: each such join is an indicator, not a certain link. Something wrong? Tell the college, and tell us.</li></ul>`]);

  // students say: a section before "nearby"; 8 notes first, the rest behind a button
  const v = c.reddit;
  const mark = (text, m) => m && m.length >= 3 ? esc(text).replace(new RegExp(`(${esc(m).replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "i"), "<mark>$1</mark>") : esc(text);
  const note = p => `<article class="voice"><h3><a href="${esc(p.url)}" rel="nofollow noopener" target="_blank">${mark(p.title, p.match)}</a></h3>
      ${p.text ? `<p>${mark(p.text.length >= 420 ? p.text + "…" : p.text, p.match)}</p>` : ""}
      <div class="m"><span class="role">${{ about: "about this college", compare: "compares it", mention: "mentions it" }[p.role] || ""}</span><span>r/${esc(p.sub)}</span><span>${new Date(p.t * 1000).toLocaleDateString("en-IN", { year: "numeric", month: "short" })}</span>
      <span>${fmt(p.score)} votes</span><span>${fmt(p.comments)} comments</span></div></article>`;
  const say = ["say", "What students say", `<p class="vnote">Reddit posts that name this college, sorted by an AI model: posts about it first, then comparisons, then mentions. A link can be wrong. Usernames are not kept.</p>
    ${v.length ? `<div class="notes">${v.slice(0, 8).map(note).join("")}</div>`
      + (v.length > 8 ? `<div class="notes" id="vrest" hidden>${v.slice(8).map(note).join("")}</div><button class="pill" id="allv" type="button">Show all ${v.length} posts</button>` : "")
      + (c.reddit_total > v.length ? `<p class="vnote">The ${v.length} posts with most votes of ${c.reddit_total}.</p>` : "")
    : `<p class="empty">No Reddit post in our sample names this college yet.</p>`}`];
  const at = S.findIndex(x => x[0] === "nearby" || x[0] === "sources");
  S.splice(at, 0, say);

  $("#record").innerHTML = S.map(([id, t, h]) => `<section class="sec${id === "say" ? " voices" : ""}" id="${id}"><h2>${esc(t)}</h2>${h}</section>`).join("");
  const allv = $("#allv");
  if (allv) allv.onclick = () => { $("#vrest").hidden = false; allv.remove(); };
  $("#toc").innerHTML = `<p>On this page</p><ol>${S.map(([id, t]) => `<li><a href="#${id}">${esc(t.replace(/ \(.*\)$/, ""))}</a></li>`).join("")}</ol>`;

  // course table with level pills and a text filter
  if (c.programs.length) {
    let lvl = "";
    const drawC = () => {
      const t = ($("#cf").value || "").toLowerCase();
      $("#cbody").innerHTML = c.programs.filter(p => (!lvl || p.level === lvl) && (!t || `${p.programme} ${p.discipline}`.toLowerCase().includes(t)))
        .map(p => `<tr><td>${esc(p.programme)}</td><td>${esc(p.discipline)}</td><td>${esc(p.level)}</td><td class="num">${fmt(p.intake)}</td><td class="num">${p.years ?? ""}</td><td>${esc(p.mode)}</td></tr>`).join("")
        || `<tr><td colspan="6" class="muted">No course matches.</td></tr>`;
    };
    $("#cf").addEventListener("input", drawC);
    $$("#courses .pill").forEach(b => b.addEventListener("click", () => { lvl = b.dataset.l; $$("#courses .pill").forEach(x => x.setAttribute("aria-pressed", x === b)); drawC(); }));
    drawC();
  }
  if (c.josaa.length) {
    let quota = c.josaa[0] && [...new Set(c.josaa.map(r => r.quota))].length > 1 ? [...new Set(c.josaa.map(r => r.quota))][0] : "";
    const years = [...new Set(c.josaa.flatMap(r => Object.keys(r.open)))].sort(), multi = new Set(c.josaa.map(r => r.institute)).size > 1;
    const drawJ = () => {
      const t = ($("#jf").value || "").toLowerCase();
      $("#jbody").innerHTML = c.josaa.filter(r => (!quota || r.quota === quota) && (!t || r.program.toLowerCase().includes(t)))
        .map(r => `<tr>${multi ? `<td>${esc(r.institute)}</td>` : ""}<td>${esc(r.program)}${quota ? "" : ` <span class="small muted">${esc(r.quota)}</span>`}</td><td>${r.year} r${r.round}</td>
          ${["OPEN", "EWS", "OBC-NCL", "SC", "ST"].map(s => `<td class="num">${esc(r.latest[s] || "")}</td>`).join("")}<td>${spark(years.map(y => rankNum(r.open[y])), true)}</td></tr>`).join("")
        || `<tr><td colspan="9" class="muted">No programme matches.</td></tr>`;
    };
    $("#jf").addEventListener("input", drawJ);
    $$("#cutoffs .pill").forEach(b => b.addEventListener("click", () => { quota = b.dataset.q; $$("#cutoffs .pill").forEach(x => x.setAttribute("aria-pressed", x === b)); drawJ(); }));
    drawJ();
  }

  // the table of contents follows the reader
  const links = $$("#toc a"), io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) links.forEach(a => a.classList.toggle("on", a.getAttribute("href") === "#" + e.target.id)); }), { rootMargin: "-20% 0px -70% 0px" });
  $$(".sec").forEach(s => io.observe(s));

  if (calm) return;
  const tl = gsap.timeline();
  tl.from("#head h1, #head .place, #head .chips, #head .btns", { y: 16, opacity: 0, duration: .5, stagger: .07, ease: "power3.out" });
  if (n) tl.from(".seal", { scale: 1.9, opacity: 0, rotation: -30, duration: .42, ease: "power4.in" }, "-=.1").to(".seal", { x: "+=2", yoyo: true, repeat: 3, duration: .04 });
  else tl.from(".seal", { opacity: 0, duration: .4 }, "-=.2");
  gsap.from(".key", { y: 12, opacity: 0, duration: .4, stagger: .05, ease: "power2.out", delay: .3 });
  $$(".place").forEach(p => gsap.from($$(".fill", p), { scaleX: 0, duration: 1, ease: "power2.out", stagger: .15, scrollTrigger: { trigger: p, start: "top 85%" } }));
  gsap.from(".voice", { y: -14, opacity: 0, duration: .4, stagger: .05, ease: "back.out(1.6)", scrollTrigger: { trigger: "#say", start: "top 85%" } });
}

/* ---------- state ---------- */
async function state() {
  const s = q.get("s") || "";
  const stop = loading($("#body"), "Reading the state's colleges");
  const [all, boards] = await Promise.all([rows || getJSON("data/search.json"), getJSON("data/boards.json").catch(() => ({}))]).finally(stop);
  rows ||= all;
  const list = rows.filter(r => (r[R.state] || "Not given") === s), name = s.replace(/^The /, "");
  if (!list.length) { $("#head").innerHTML = `<h1>No colleges found for “${esc(s)}”.</h1><p><a href="index.html#where">Pick a state from the list</a>.</p>`; return; }
  document.title = `Colleges in ${name} · collegedoor`;
  const byD = {};
  list.forEach(r => (byD[r[R.district] || "Not given"] ||= []).push(r));
  const graded = list.filter(r => r[R.grade]).length, ranked = list.filter(r => r[R.nirf]).length;
  $("#head").innerHTML = `<p class="crumbs" style="padding:0 0 8px"><a href="index.html">Home</a> › <a href="index.html#where">States</a></p><h1>Colleges in ${esc(name)}</h1>
    <p>${fmt(list.length)} colleges and universities in ${Object.keys(byD).length} districts, from AISHE.</p>`;
  const st = boards[s] || boards[name] || {};
  $("#body").innerHTML = `<div class="keys" style="margin-top:22px"><div class="key"><b>${fmt(list.length)}</b><span>colleges and universities</span></div>
      <div class="key"><b>${fmt(graded)}</b><span>with a NAAC grade</span></div><div class="key"><b>${fmt(ranked)}</b><span>in NIRF rankings</span></div>
      <div class="key"><b>${fmt(Object.keys(byD).length)}</b><span>districts</span></div></div>
    <p><a href="search.html?state=${encodeURIComponent(s)}">Search and filter the colleges of ${esc(name)}</a></p>
    ${Object.keys(st).length ? `<details class="more" style="margin:8px 0 10px"><summary>Official bodies in ${esc(name)} (${Object.keys(st).length}): admission, fees, lists</summary>
      <ul class="small">${Object.entries(st).map(([k, u]) => `<li><a ${ext(u)}>${esc(k)}</a></li>`).join("")}</ul></details>` : ""}
    <ul class="districts">${Object.entries(byD).sort((a, b) => b[1].length - a[1].length).map(([d, l]) => `<li id="d-${esc(d)}"><details><summary>${esc(d)} <span>${fmt(l.length)} colleges</span></summary><ul data-d="${esc(d)}"></ul></details></li>`).join("")}</ul>`;
  const open = det => {
    const ul = $("ul", det);
    if (ul.childElementCount) return;
    const l = byD[ul.dataset.d].slice().sort((a, b) => !!b[R.nirf] - !!a[R.nirf] || !!b[R.grade] - !!a[R.grade] || a[R.name].localeCompare(b[R.name]));
    ul.innerHTML = l.map(r => `<li><a href="${link(r[R.code])}">${esc(r[R.name])}</a> <small>${esc(r[R.type])}${r[R.grade] ? ` · NAAC ${esc(r[R.grade])}` : ""}${r[R.nirf] ? ` · NIRF ${esc(r[R.nirf])}` : ""}</small></li>`).join("");
    if (!calm) gsap.from(ul.children, { opacity: 0, y: 6, duration: .3, stagger: { amount: .3 } });
  };
  $(".districts").addEventListener("toggle", e => e.target.open && open(e.target), true);
  const hash = decodeURIComponent(location.hash.slice(3));
  if (hash) { const li = document.getElementById("d-" + hash); if (li) { $("details", li).open = true; li.scrollIntoView(); } }
  if (!calm) gsap.from(".phead h1, .key", { y: 14, opacity: 0, duration: .45, stagger: .05, ease: "power3.out" });
}

chrome();
// College predictor: JoSAA closing ranks of the latest year (predict.json, built by site/build.py from the JoSAA archive).
// IIT seats close on JEE Advanced ranks, the others on JEE Main ranks; OPEN seats on the common rank, category seats on the category rank.
const QSTATE = { GO: "Goa", JK: "Jammu and Kashmir", LA: "Ladakh", AP: "Andhra Pradesh" };   // shortcut: special quotas by state only; the real rules add domicile details
async function predict() {
  const stop = loading($("#pout"), "Loading last year's closing ranks");
  const [P, states] = await Promise.all([getJSON("data/predict.json"), getJSON("data/states.json")]).finally(stop);
  $("#pstate").insertAdjacentHTML("beforeend", Object.keys(states).sort().map(s => `<option>${esc(s)}</option>`).join(""));
  $("#pnote").innerHTML = `JoSAA ${P.year}: closing rank of the last round for each seat, with round 1 of ${P.year} and the last round of ${P.year - 1} for comparison. Source: <a href="https://josaa.nic.in/" rel="noopener">JoSAA</a> opening and closing ranks. Closing ranks move every year: this shows last year, it does not promise a seat.`;
  const cat = $("#pcat"), catl = $("#pcatl"), exam = $("#pexam");
  let N = null;   // NEET seats, loaded when NEET is chosen
  let M = null;   // MHT-CET seats, loaded when MHT-CET is chosen
  let S = null;   // state and other counselling seats (KCET ... MP DTE, NIC boards, CLAT, IMU, IPMAT), loaded when one is chosen
  const isSt = () => exam.selectedOptions[0]?.hasAttribute("data-st"), scat = $("#pscat");
  const stCats = () => {   // the chosen exam's own categories
    const e = S?.exams[exam.value], keep = scat.value || qs.get("sc");
    scat.innerHTML = e ? e.cats.map(([c, l]) => `<option value="${esc(c)}">${esc(l)}</option>`).join("") : "";
    if (e && e.cats.some(([c]) => c === keep)) scat.value = keep;
    $("#pcatl").hidden = !(exam.value === "ugeac" && e && scat.value !== e.open);   // UGEAC category seats close on the category rank
    if (e) { $("#pcrlt").textContent = e.rank; $("#pcrl").step = e.score ? "any" : "1"; $("#pgen").closest("label").hidden = !e.fem; }
  };
  scat.onchange = stCats;
  cat.onchange = exam.onchange = () => {
    const stx = isSt();
    $("#pscatl").hidden = !stx; cat.closest("label").hidden = stx;
    if (stx) {
      for (const id of ["#pstate"]) $(id).closest("label").hidden = true;
      $("#pgen").closest("label").hidden = true;   // shown by stCats when the exam has female-only seats
      $("#phul").hidden = true; $("#pcrl").step = "1";
      if (!S) getJSON("data/state.json").then(d => { S = d; stCats(); });
      return stCats();
    }
    $("#pstate").closest("label").hidden = false;
    const neet = exam.value === "neet", mh = exam.value === "mhtcet";   // MCC allots every seat by the all-India rank: no category rank, gender or home state
    catl.hidden = neet || mh || cat.value === "OPEN";
    for (const id of ["#pgen", "#pstate"]) $(id).closest("label").hidden = neet;
    $("#phul").hidden = !mh;
    for (const o of cat.querySelectorAll("[data-mh]")) o.hidden = !mh;
    if (!mh && cat.selectedOptions[0]?.hasAttribute("data-mh")) cat.value = "OPEN";
    $("#pcrl").step = mh ? "any" : "1";
    const wbj = exam.value === "wbjee";
    if (wbj) catl.hidden = true;   // WBJEE category seats are ranked by the general merit rank
    $("#pcrlt").textContent = neet ? "NEET all-India rank" : mh ? "MHT-CET percentile (JEE Main percentile for all-India seats)" : wbj ? "WBJEE general merit rank" : "Common rank (CRL)";
    if (mh && !M) getJSON("data/mhtcet.json").then(d => { M = d; $("#phu").insertAdjacentHTML("beforeend", d.hu.filter(h => h && !/autonomous/i.test(h)).sort().map(h => `<option>${esc(h)}</option>`).join("")); if (qs.get("hu")) $("#phu").value = qs.get("hu"); });
  };
  const qs = new URLSearchParams(location.search);
  for (const [k, id] of [["exam", "#pexam"], ["crl", "#pcrl"], ["cat", "#pcat"], ["cr", "#pcr"], ["g", "#pgen"], ["state", "#pstate"], ["prog", "#pprog"]]) if (qs.get(k)) $(id).value = qs.get(k);
  $("#ppwd").checked = qs.get("pwd") === "1"; cat.onchange();
  const neetShow = async () => {
    const air = +$("#pcrl").value, c = { OPEN: "Open", "OBC-NCL": "OBC" }[cat.value] || cat.value, pwd = $("#ppwd").checked, want = $("#pprog").value.trim().toLowerCase();
    if (!air) { $("#pout").innerHTML = `<p class="empty">Give your NEET all-India rank to see seats.</p>`; return; }
    history.replaceState(null, "", "?" + new URLSearchParams({ exam: "neet", crl: air, cat: cat.value, ...(pwd ? { pwd: 1 } : {}), ...(want ? { prog: want } : {}) }));
    if (!N) { const stop = loading($("#pout"), "Loading MCC closing ranks"); N = await getJSON("data/neet.json").finally(stop); }
    const seats = new Set(["Open", ...(pwd ? ["Open PwD"] : []), ...(c !== "Open" ? [c, ...(pwd ? [`${c} PwD`] : [])] : [])]);
    const out = [];
    for (const [ii, qi, course, seat, close, r1, prev] of N.rows) {
      if (!seats.has(seat) || air > close * 1.1) continue;
      const [iname, code] = N.inst[ii];
      if (want && !course.toLowerCase().includes(want) && !iname.toLowerCase().includes(want)) continue;
      out.push({ iname, code, course, quota: N.quotas[qi], seat, close, r1, prev, chance: air <= close * 0.9 ? "Likely" : air <= close ? "Possible" : "Stretch" });
    }
    out.sort((a, b) => a.close - b.close);
    const n = { Likely: 0, Possible: 0, Stretch: 0 }; out.forEach(o => n[o.chance]++);
    $("#pout").innerHTML = out.length ? `<p class="small">${fmt(out.length)} seats: ${n.Likely} likely, ${n.Possible} possible, ${n.Stretch} stretch. The most sought seats come first.</p>
      ${table(["Chance", "Institute", "Course", "Seat", `#After round 3, ${N.year}`, `#Round 1`, `#After round 3, ${N.year - 1}`], out.slice(0, 400).map(o => `<tr><td><span class="chance ${o.chance.toLowerCase()}">${o.chance}</span></td>
        <td>${o.code ? `<a href="${link(o.code)}">${esc(o.iname.split(",").slice(0, 2).join(","))}</a>` : esc(o.iname.split(",").slice(0, 2).join(","))}</td><td>${esc(o.course)}</td>
        <td>${esc(o.quota)} · ${esc(o.seat)}</td><td class="num">${fmt(o.close)}</td><td class="num">${o.r1 ? fmt(o.r1) : ""}</td><td class="num">${o.prev ? fmt(o.prev) : ""}</td></tr>`).join(""))}
      ${out.length > 400 ? `<p class="small">The first 400 of ${fmt(out.length)} are shown. Type a course or college name to narrow the list.</p>` : ""}`
      : `<p class="empty">No MCC all-India seat closed at or past this rank after round 3 of ${N.year}. State counselling fills the 85% state quota seats.</p>`;
    $("#pnote").innerHTML = `MCC NEET-UG ${N.year}: closing all-India rank of each seat after round 3, the last main round, with round 1 and the year before. Source: <a href="https://mcc.nic.in/" rel="noopener">Medical Counselling Committee</a> allotment results. Only quotas open to every candidate are shown; stray rounds are left out. Closing ranks move every year.`;
  };
  const mhShow = async () => {
    const P = +$("#pcrl").value, c = { "OBC-NCL": "OBC" }[cat.value] || cat.value, pwd = $("#ppwd").checked, lady = $("#pgen").value === "F",
      st = $("#pstate").value, hu = $("#phu").value, want = $("#pprog").value.trim().toLowerCase(), ai = st && st !== "Maharashtra";
    if (!(P > 0 && P <= 100)) { $("#pout").innerHTML = `<p class="empty">Give your MHT-CET percentile (0 to 100) to see seats.</p>`; return; }
    history.replaceState(null, "", "?" + new URLSearchParams({ exam: "mhtcet", crl: P, cat: cat.value, ...(pwd ? { pwd: 1 } : {}), g: $("#pgen").value, ...(st ? { state: st } : {}), ...(hu ? { hu } : {}), ...(want ? { prog: want } : {}) }));
    if (!M) { const stop = loading($("#pout"), "Loading CET Cell cut-offs"); M = await getJSON("data/mhtcet.json").finally(stop); }
    const ok = (code, chu) => {   // seat code: G/L + category + S (state) / H (home university) / O (other than home university)
      if (code === "EWS") return c === "EWS";
      const m = code.match(/^(PWD)?([GL])?(OPEN|OBC|SC|ST|VJ|NT1|NT2|NT3|SEBC)([SHO])$/);
      if (!m || (m[1] && !pwd) || (m[2] === "L" && !lady) || (m[3] !== "OPEN" && m[3] !== c)) return false;
      return m[4] === "S" || (hu && (m[4] === "H" ? chu === hu : chu !== hu));
    };
    const out = [], r = 100 - P;
    const add = (ii, ci, seat, pc, r1, prev) => {
      const close = 100 - pc;
      if (r > close * 1.1 + 0.05) return;
      const [iname, code] = M.inst[ii], course = M.course[ci];
      if (want && !course.toLowerCase().includes(want) && !iname.toLowerCase().includes(want)) return;
      out.push({ iname, code, course, seat, pc, r1, prev, chance: r <= close * 0.9 ? "Likely" : r <= close ? "Possible" : "Stretch" });
    };
    if (ai) for (const [ii, ci, ex, pc, r1, prev] of M.ai) add(ii, ci, `All India${ex ? ` (${ex})` : ""}`, pc, r1, prev);
    else for (const [ii, ci, hi, seat, pc, r1, prev] of M.rows) if (ok(seat, M.hu[hi])) add(ii, ci, seat, pc, r1, prev);
    out.sort((a, b) => b.pc - a.pc);
    const n = { Likely: 0, Possible: 0, Stretch: 0 }; out.forEach(o => n[o.chance]++);
    const pf = x => x == null ? "" : x.toFixed(2);
    $("#pout").innerHTML = out.length ? `<p class="small">${fmt(out.length)} seats: ${n.Likely} likely, ${n.Possible} possible, ${n.Stretch} stretch. The most sought seats come first.${!ai && !hu ? " Choose your home university to see home-university seats." : ""}</p>
      ${table(["Chance", "Institute", "Course", "Seat", `#Lowest ${M.year}`, `#CAP 1`, `#Lowest ${M.year - 1}`], out.slice(0, 400).map(o => `<tr><td><span class="chance ${o.chance.toLowerCase()}">${o.chance}</span></td>
        <td>${o.code ? `<a href="${link(o.code)}">${esc(o.iname)}</a>` : esc(o.iname)}</td><td>${esc(o.course)}</td><td>${esc(o.seat)}</td>
        <td class="num">${pf(o.pc)}</td><td class="num">${pf(o.r1)}</td><td class="num">${pf(o.prev)}</td></tr>`).join(""))}
      ${out.length > 400 ? `<p class="small">The first 400 of ${fmt(out.length)} are shown. Type a course or college name to narrow the list.</p>` : ""}`
      : `<p class="empty">No CAP seat closed at or below this percentile in ${M.year}${want ? " for that course" : ""}.</p>`;
    $("#pnote").innerHTML = `Maharashtra CET Cell ${M.year}: the lowest closing percentile of each seat over the CAP rounds, with CAP round 1 and the year before. Seat codes: G general, L ladies; S state level, H home university, O other than home university. A home state other than Maharashtra shows the all-India seats (15%). Source: <a href="https://fe2026.mahacet.org/" rel="noopener">State CET Cell</a> cut-off lists. Defence, orphan, minority and TFWS seats are not shown.`;
  };
  let W = null;
  const wbShow = async () => {
    const rank = +$("#pcrl").value, c = { "OBC-NCL": "OBC" }[cat.value] || cat.value, pwd = $("#ppwd").checked, st = $("#pstate").value, want = $("#pprog").value.trim().toLowerCase();
    if (!rank) { $("#pout").innerHTML = `<p class="empty">Give your WBJEE general merit rank to see seats.</p>`; return; }
    history.replaceState(null, "", "?" + new URLSearchParams({ exam: "wbjee", crl: rank, cat: cat.value, ...(pwd ? { pwd: 1 } : {}), ...(st ? { state: st } : {}), ...(want ? { prog: want } : {}) }));
    if (!W) { const stop = loading($("#pout"), "Loading WBJEE closing ranks"); W = await getJSON("data/wbjee.json").finally(stop); }
    const cats = new Set(["Open", ...(pwd ? ["Open (PwD)"] : []), ...(c !== "OPEN" ? [c, ...(pwd ? [`${c} (PwD)`] : [])] : [])]);
    const out = [];
    for (const [ii, pi, quota, seat, close, round, r1, prev] of W.rows) {
      if (!cats.has(seat) || (quota === "Home State" && st !== "West Bengal") || rank > close * 1.1) continue;
      const [iname, code] = W.inst[ii], prog = W.prog[pi];
      if (want && !prog.toLowerCase().includes(want) && !iname.toLowerCase().includes(want)) continue;
      out.push({ iname, code, prog, quota, seat, close, round, r1, prev, chance: rank <= close * 0.9 ? "Likely" : rank <= close ? "Possible" : "Stretch" });
    }
    out.sort((a, b) => a.close - b.close);
    const n = { Likely: 0, Possible: 0, Stretch: 0 }; out.forEach(o => n[o.chance]++);
    $("#pout").innerHTML = out.length ? `<p class="small">${fmt(out.length)} seats: ${n.Likely} likely, ${n.Possible} possible, ${n.Stretch} stretch. The most sought seats come first.${st === "West Bengal" ? "" : " Choose West Bengal as your home state to see home-state seats."}</p>
      ${table(["Chance", "Institute", "Course", "Seat", `#Closed ${W.year}`, `#Round 1`, `#Closed ${W.year - 1}`], out.slice(0, 400).map(o => `<tr><td><span class="chance ${o.chance.toLowerCase()}">${o.chance}</span></td>
        <td>${o.code ? `<a href="${link(o.code)}">${esc(o.iname)}</a>` : esc(o.iname)}</td><td>${esc(o.prog)}</td><td>${esc(o.quota)} · ${esc(o.seat)}</td>
        <td class="num">${fmt(o.close)}<small> r${o.round}</small></td><td class="num">${o.r1 ? fmt(o.r1) : ""}</td><td class="num">${o.prev ? fmt(o.prev) : ""}</td></tr>`).join(""))}
      ${out.length > 400 ? `<p class="small">The first 400 of ${fmt(out.length)} are shown. Type a course or college name to narrow the list.</p>` : ""}`
      : `<p class="empty">No WBJEE seat closed at or past this rank in ${W.year}${want ? " for that course" : ""}.</p>`;
    $("#pnote").innerHTML = `WBJEE ${W.year}: closing general merit rank of each WBJEE seat in the last round, with round 1 and the year before. Source: <a href="https://wbjeeb.nic.in/" rel="noopener">WBJEE Board</a> opening and closing rank report. Seats for JEE Main ranks and tuition fee waiver seats are not shown.`;
  };
  const stShow = async () => {
    const ex = exam.value, rank = +$("#pcrl").value, cr = +$("#pcr").value || 0, female = $("#pgen").value === "F", want = $("#pprog").value.trim().toLowerCase();
    if (!S) { const stop = loading($("#pout"), "Loading state cut-offs"); S = await getJSON("data/state.json").finally(stop); stCats(); }
    const e = S.exams[ex];
    if (!e) { $("#pout").innerHTML = `<p class="empty">No cut-offs for this exam yet.</p>`; return; }
    const c = scat.value || e.open;
    if (!rank) { $("#pout").innerHTML = `<p class="empty">Give your ${esc(e.rank)} to see seats.</p>`; return; }
    history.replaceState(null, "", "?" + new URLSearchParams({ exam: ex, crl: rank, sc: c, ...(cr ? { cr } : {}), g: $("#pgen").value, ...(want ? { prog: want } : {}) }));
    const out = [];
    for (const [ii, ci, seat, fem, byCat, close, r1, prev] of S.rows[ex]) {
      if ((seat !== e.open && seat !== c) || (fem && !female)) continue;
      const r = byCat ? cr : rank;
      if (!r || (e.score ? r < close * 0.9 : r > close * 1.1)) continue;   // a score closes from above: higher is better
      const [iname, code] = S.inst[ii], course = S.course[ci];
      if (want && !course.toLowerCase().includes(want) && !iname.toLowerCase().includes(want)) continue;
      out.push({ iname, code, course, seat: e.cats.find(([k]) => k === seat)?.[1] || seat, fem, close, r1, prev,
        chance: e.score ? (r >= close * 1.1 ? "Likely" : r >= close ? "Possible" : "Stretch") : r <= close * 0.9 ? "Likely" : r <= close ? "Possible" : "Stretch" });
    }
    out.sort((a, b) => e.score ? b.close - a.close : a.close - b.close);
    const n = { Likely: 0, Possible: 0, Stretch: 0 }; out.forEach(o => n[o.chance]++);
    $("#pout").innerHTML = out.length ? `<p class="small">${fmt(out.length)} seats: ${n.Likely} likely, ${n.Possible} possible, ${n.Stretch} stretch. The most sought seats come first.${ex === "ugeac" && c !== e.open && !cr ? " Give your category rank to see category seats." : ""}</p>
      ${table(["Chance", "Institute", "Course", "Seat", `#Closed ${e.year}`, `#First round`, `#Closed ${e.year - 1}`], out.slice(0, 400).map(o => `<tr><td><span class="chance ${o.chance.toLowerCase()}">${o.chance}</span></td>
        <td>${o.code ? `<a href="${link(o.code)}">${esc(o.iname)}</a>` : esc(o.iname)}</td><td>${esc(o.course)}</td><td>${esc(o.seat)}${o.fem ? " · female" : ""}</td>
        <td class="num">${fmt(o.close)}</td><td class="num">${o.r1 ? fmt(o.r1) : ""}</td><td class="num">${o.prev ? fmt(o.prev) : ""}</td></tr>`).join(""))}
      ${out.length > 400 ? `<p class="small">The first 400 of ${fmt(out.length)} are shown. Type a course or college name to narrow the list.</p>` : ""}`
      : `<p class="empty">No seat closed at or past this ${e.score ? "score" : "rank"} in ${e.year}${want ? " for that course" : ""}.</p>`;
    $("#pnote").innerHTML = `${esc(e.name)} ${e.year}: the closing ${e.score ? "score" : "rank"} of each seat in the last round we have, with the first round and the year before. ${e.state ? `These are state quota seats for candidates who meet ${esc(e.state)}'s eligibility rules.` : "Check the eligibility rules of the counselling body."} Source: ${e.src}. Cut-offs move every year.`;
  };
  const show = () => {
    if (isSt()) return stShow();
    if (exam.value === "wbjee") return wbShow();
    if (exam.value === "mhtcet") return mhShow();
    if (exam.value === "neet") return neetShow();
    const exam_ = $("#pexam").value, crl = +$("#pcrl").value, c = cat.value, cr = +$("#pcr").value || 0, pwd = $("#ppwd").checked,
      g = $("#pgen").value, st = $("#pstate").value, want = $("#pprog").value.trim().toLowerCase();
    if (!crl) { $("#pout").innerHTML = `<p class="empty">Give your common rank (CRL) to see seats.</p>`; return; }
    history.replaceState(null, "", "?" + new URLSearchParams({ exam: exam_, crl, cat: c, ...(cr ? { cr } : {}), ...(pwd ? { pwd: 1 } : {}), g, ...(st ? { state: st } : {}), ...(want ? { prog: want } : {}) }));
    const seats = new Map([["OPEN", crl], ...(pwd ? [["OPEN (PwD)", crl]] : [])]);   // shortcut: PwD seats take the PwD rank, which we approximate with the CRL
    if (c !== "OPEN" && cr) { seats.set(c, cr); if (pwd) seats.set(`${c} (PwD)`, cr); }
    const out = [];
    for (const [ii, pi, quota, seat, gg, close, round, r1, prev] of P.rows) {
      const [iname, code, ist, iexam] = P.inst[ii];
      if (iexam !== exam_ || !seats.has(seat) || (gg === "F" && g !== "F")) continue;
      if (quota === "HS" ? !(st && st === ist) : quota === "OS" ? !(st && ist && st !== ist) : QSTATE[quota] ? st !== QSTATE[quota] : quota !== "AI") continue;
      const r = seats.get(seat);
      if (r > close * 1.1) continue;
      const prog = P.prog[pi];
      if (want && !prog.toLowerCase().includes(want) && !iname.toLowerCase().includes(want)) continue;
      out.push({ iname, code, prog, quota, seat, gg, close, round, r1, prev, r, chance: r <= close * 0.9 ? "Likely" : r <= close ? "Possible" : "Stretch" });
    }
    out.sort((a, b) => a.close - b.close);
    const n = { Likely: 0, Possible: 0, Stretch: 0 }; out.forEach(o => n[o.chance]++);
    const QN = { AI: "All India", HS: "Home state", OS: "Other state" };
    $("#pout").innerHTML = out.length ? `<p class="small">${fmt(out.length)} seats: ${n.Likely} likely (your rank is 10% or more inside the closing rank), ${n.Possible} possible, ${n.Stretch} stretch (up to 10% past it). The most sought seats come first.${st ? "" : " Choose your home state to see home-state quota seats of NITs."}</p>
      ${table(["Chance", "Institute", "Course", "Seat", `#Closed ${P.year}`, `#Round 1`, `#Closed ${P.year - 1}`], out.slice(0, 400).map(o => `<tr><td><span class="chance ${o.chance.toLowerCase()}">${o.chance}</span></td>
        <td>${o.code ? `<a href="${link(o.code)}">${esc(o.iname)}</a>` : esc(o.iname)}</td><td>${esc(o.prog)}</td>
        <td>${esc(QN[o.quota] || o.quota)} · ${esc(o.seat)}${o.gg === "F" ? " · female-only" : ""}</td><td class="num">${fmt(o.close)}<small> r${o.round}</small></td><td class="num">${fmt(o.r1)}</td><td class="num">${fmt(o.prev)}</td></tr>`).join(""))}
      ${out.length > 400 ? `<p class="small">The first 400 of ${fmt(out.length)} are shown. Type a course name to narrow the list.</p>` : ""}`
      : `<p class="empty">No ${exam_ === "adv" ? "IIT" : "JoSAA"} seat closed at or past this rank in ${P.year}${want ? " for that course" : ""}. ${exam_ === "main" ? "State counselling and private universities take ranks beyond JoSAA." : ""}</p>`;
  };
  $("#pform").onsubmit = e => { e.preventDefault(); show(); };
  if (qs.get("crl")) show();
  marks();
}

// JEE Main marks -> percentile (tiers 90 to 99.9 per shift, from AdityaOnam/jee-percentile-predictor, MIT) -> common rank.
// NTA 2025 notice of 19 April 2025: 14,75,103 unique candidates appeared in Paper 1; qualifying percentiles for JEE Advanced 2025.
const NTA25 = { n: 1475103, adv: { OPEN: 93.1023262, EWS: 80.3830119, "OBC-NCL": 79.4313582, SC: 61.1526933, ST: 47.9026465 },
  url: "https://nta.ac.in/Download/Notice/Notice_20250419125449.pdf" };
async function marks() {
  const D = await getJSON("data/percentile.json");
  const ss = $("#msess"), sh = $("#mshift");
  ss.innerHTML = D.sessions.map((x, i) => `<option value="${i}">${esc(x.label)}</option>`).join("");
  const fill = () => { sh.innerHTML = `<option value="">Average of all shifts</option>` + D.sessions[ss.value].shifts.map((x, i) => `<option value="${i}">${esc(new Date(x.date).toLocaleDateString("en-IN", { day: "numeric", month: "short" }))} · ${esc(x.time || "")}</option>`).join(""); };
  ss.onchange = fill; fill();
  const used = new Set(D.sessions.flatMap(x => x.shifts.map(y => y.src)));
  $("#mnote2").innerHTML = `Marks at each percentile per shift from <a href="https://github.com/AdityaOnam/jee-percentile-predictor" rel="noopener">jee-percentile-predictor</a> by AdityaOnam (MIT License) and, for April 2026, from <a href="https://alphajeeresearch.pages.dev/" rel="noopener">AlphaJEE research</a> (used with permission). The sources are: ${[...used].map(k => D.sources[k]).filter(Boolean).map(x => x.url ? `<a href="${esc(x.url)}" rel="noopener">${esc(x.title)}</a>` : esc(x.title)).join("; ")}. These are coaching-institute and community figures, not NTA's. Rank: (100 − percentile) × ${fmt(NTA25.n)} ÷ 100, with the number of candidates in the <a href="${NTA25.url}" rel="noopener">NTA notice of 19 April 2025</a>.`;
  // percentile for marks on one curve: straight line between the two nearest tiers; outside the tiers, say so
  const onCurve = (cv, m) => { if (m < cv[0][1]) return { below: cv[0] }; if (m >= cv.at(-1)[1]) return { above: cv.at(-1) };
    for (let i = 1; i < cv.length; i++) if (m < cv[i][1]) { const [p0, m0] = cv[i - 1], [p1, m1] = cv[i]; return { p: p0 + (p1 - p0) * (m - m0) / (m1 - m0) }; } };
  $("#mform").onsubmit = e => {
    e.preventDefault();
    const m = $("#mmarks").value, given = $("#mpct").value;
    let p = null, txt = "";
    if (given !== "") p = Math.min(100, Math.max(0, +given));
    else if (m !== "") {
      const shifts = sh.value === "" ? D.sessions[ss.value].shifts : [D.sessions[ss.value].shifts[sh.value]];
      const r = shifts.map(x => onCurve(x.curve, +m)), ps = r.filter(x => x.p != null).map(x => x.p);
      if (ps.length === r.length) p = ps.reduce((a, b) => a + b, 0) / ps.length;
      else if (r.every(x => x.above)) txt = `${m} marks is past the highest tier in these figures (${r[0].above[0]} percentile at ${r[0].above[1]} marks): about the top 0.1%.`;
      else if (r.every(x => x.below)) txt = `${m} marks is under the 90 percentile in these figures (${r[0].below[1]} marks or more was needed${shifts.length > 1 ? " in the first shift" : ""}). The figures do not go lower.`;
      else { p = ps.length ? ps.reduce((a, b) => a + b, 0) / ps.length : null; txt = "Some shifts put this score outside their tiers, so the range is wide."; }
    }
    if (p == null) { $("#mout").innerHTML = `<p class="empty">${txt || "Give your marks or your percentile."}</p>`; return; }
    const rank = Math.max(1, Math.round((100 - p) * NTA25.n / 100));
    const adv = Object.entries(NTA25.adv).filter(([, q]) => p >= q).map(([c]) => c);
    $("#mout").innerHTML = `<div class="keys"><div class="key"><b>${p.toFixed(2)}</b><span>percentile${given !== "" ? " (yours)" : " (estimate)"}</span></div>
      <div class="key"><b>${fmt(rank)}</b><span>common rank, about</span></div></div>
      ${txt ? `<p class="small">${esc(txt)}</p>` : ""}
      <p class="small">JEE Advanced 2025 needed at least ${Object.entries(NTA25.adv).map(([c, q]) => `${c} ${q}`).join(", ")}. With this percentile you would have qualified ${adv.length === 5 ? "in every category" : adv.length ? `if your category is ${adv.join(", ")}` : "in no category"}.
      <a href="predict.html?exam=main&crl=${rank}">See the seats this rank reached</a>.</p>`;
  };
}

({ home, college, state, search, map, predict })[document.body.dataset.page]?.().catch(e => { console.error(e); $("main").insertAdjacentHTML("beforeend", `<p class="wrap empty">The data did not load: ${esc(e.message)}. Reload the page.</p>`); });
