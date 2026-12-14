"""Make one self-contained predict page: CSS, JS and the small data files inline; other data and links go to GitHub Pages."""
import json, re, sys, pathlib
site, out, base = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
h = (site / "predict.html").read_text()
inline = {f"data/{n}.json": json.loads((site / "data" / f"{n}.json").read_text()) for n in ("predict", "neet", "mhtcet", "wbjee", "state", "percentile", "meta", "states", "boards")}
shim = ("<script>const INLINE=" + json.dumps(inline, separators=(",", ":")).replace("</", "<\\/") +
        ";const _f=window.fetch.bind(window);window.fetch=(u,o)=>{const k=String(u).split('?')[0];"
        "if(INLINE[k])return Promise.resolve(new Response(JSON.stringify(INLINE[k]),{headers:{'Content-Type':'application/json'}}));"
        "return _f(new URL(u,document.baseURI).href,o)};"
        # the URL bar update fails in a sandboxed frame (origin null): skip it there
        "for(const m of ['replaceState','pushState']){const g=history[m].bind(history);history[m]=(...a)=>{try{g(...a)}catch(e){}}}</script>")
h = re.sub(r'<link rel="stylesheet" href="app.css[^"]*">', lambda m: "<style>" + (site / "app.css").read_text() + "</style>", h)
for js in ("s1d-loader.js", "app.js"):
    h = re.sub(rf'<script src="{re.escape(js)}[^"]*"></script>', lambda m: "<script>" + (site / js).read_text().replace("</script", "<\\/script") + "</script>", h)
h = h.replace("<head>", f'<head>\n<base href="{base}" target="_top">', 1)
h = h.replace("</head>", shim + "\n</head>", 1)
# a sandbox without allow-forms blocks submit events: run the onsubmit handlers on click and Enter instead
fix = ("<script>for(const f of document.forms){const go=()=>f.onsubmit&&f.onsubmit({preventDefault(){}});"
       "for(const b of f.querySelectorAll('button:not([type]),button[type=submit]')){b.type='button';b.addEventListener('click',go)}"
       "f.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.tagName==='INPUT'){e.preventDefault();go()}})}</script>")
h = h.replace("</body>", fix + "\n</body>", 1)
out.write_text(h)
assert 'src="app.js' not in h and "app.css?v" not in h
print(out, len(h) // 1024, "KB")
