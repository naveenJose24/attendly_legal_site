"""Build translated attendance calculator pages, the same way pregnancycare.app does multilingual SEO.

For each language file in tool/i18n/<lang>.py this writes /<lang>/<page>.html, then:
  * adds hreflang alternates (+ x-default) to every version of a page, English included
  * adds a language switcher with crawlable <a href> links
  * adds the pages to sitemap.xml with xhtml:link alternates

Languages are matched to each college's students (e.g. KL in Telugu, Jain in Kannada) rather than
every page in every language. Run: python3 tool/build_i18n.py
"""
import html
import importlib
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://attendly.appgenie.in"
sys.path.insert(0, str(Path(__file__).resolve().parent))

LANGS = {  # code: (hreflang, og locale, native name, dir)
    "en": ("en-IN", "en_IN", "English", "ltr"),
    "hi": ("hi-IN", "hi_IN", "हिन्दी", "ltr"),
    "ml": ("ml-IN", "ml_IN", "മലയാളം", "ltr"),
    "ta": ("ta-IN", "ta_IN", "தமிழ்", "ltr"),
    "te": ("te-IN", "te_IN", "తెలుగు", "ltr"),
    "kn": ("kn-IN", "kn_IN", "ಕನ್ನಡ", "ltr"),
    "bn": ("bn-IN", "bn_IN", "বাংলা", "ltr"),
    "ar": ("ar", "ar_AE", "العربية", "rtl"),
}
FONTS = {"hi": "Noto Sans Devanagari", "ml": "Noto Sans Malayalam", "ta": "Noto Sans Tamil", "te": "Noto Sans Telugu",
         "kn": "Noto Sans Kannada", "bn": "Noto Sans Bengali", "ar": "Noto Sans Arabic"}
CALC_CSS = ".calc{width:min(calc(100% - 48px),920px);margin:0 auto 60px;padding:clamp(24px,5vw,48px);border:1px solid var(--rule);border-radius:24px;background:var(--white);box-shadow:var(--shadow)}\n    .calc-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}\n    .calc label{display:block;color:var(--muted);font-size:12px;font-weight:500}\n    .calc input{width:100%;margin-top:8px;padding:14px 16px;border:1px solid var(--rule);border-radius:14px;background:var(--paper);color:var(--ink);font:600 20px 'Lexend',system-ui,sans-serif}\n    .calc input:focus{outline:3px solid #c9c7ff;border-color:var(--blue)}\n    .calc-result{margin-top:26px;display:grid;grid-template-columns:auto 1fr;gap:26px;align-items:center;padding:24px;border-radius:18px;background:var(--lilac)}\n    .calc-pct{font-family:'Fraunces',Georgia,serif;font-size:clamp(52px,9vw,78px);font-weight:600;line-height:1;letter-spacing:-.06em;color:var(--blue)}\n    .calc-pct.low{color:#e06f58}\n    .calc-msg{margin:0;font-size:16px;font-weight:500}\n    .calc-sub{margin:6px 0 0;color:var(--muted);font-size:13px}\n    .calc-error{color:#c0392b}\n    @media(max-width:640px){.calc-grid{grid-template-columns:1fr}.calc-result{grid-template-columns:1fr;gap:10px}.calc{width:min(calc(100% - 32px),920px)}}\n\n    .bands{width:100%;border-collapse:collapse;margin:14px 0 8px;font-size:15px}\n    .bands th,.bands td{padding:12px 14px;border-bottom:1px solid var(--rule);text-align:left;vertical-align:top}\n    .bands th{font-weight:600;white-space:nowrap}\n    .college-links{display:flex;flex-wrap:wrap;gap:10px;margin:14px 0}\n    .college-links a{padding:8px 14px;border:1px solid var(--rule);border-radius:999px;text-decoration:none}"
ORDER = ["en", "hi", "ml", "ta", "te", "kn", "bn", "ar"]

# page key -> English slug, default calculator inputs, skip-table numbers
PAGES = {
    "attendance-calculator": {"slug": "attendance-calculator", "target": 75},
    "lpu": {"slug": "lpu-attendance-calculator", "target": 75, "levels": [75, 65]},
    "vit": {"slug": "vit-attendance-calculator", "target": 75, "rows": [20, 40, 60], "levels": [75]},
    "srm": {"slug": "srm-attendance-calculator", "target": 75, "rows": [60, 45, 15, 12], "levels": [75]},
    "kl": {"slug": "kl-university-attendance-calculator", "target": 85, "levels": [85, 75]},
    "jain": {"slug": "jain-university-attendance-calculator", "target": 85, "levels": [85, 75]},
    "sastra": {"slug": "sastra-attendance-calculator", "target": 75, "levels": [75, 70, 65, 60]},
}
COLLEGE_ORDER = ["srm", "vit", "kl", "lpu", "jain", "sastra"]


def misses(n, pct):
    return math.floor(n * (100 - pct) / 100 + 1e-9)


def esc(s):
    return html.escape(s, quote=True)


def load():
    out = {}
    for code in ORDER[1:]:
        f = ROOT / "tool" / "i18n" / f"{code}.py"
        if f.exists():
            out[code] = importlib.import_module(f"i18n.{code}")
    return out


def url(code, key):
    slug = PAGES[key]["slug"]
    return f"{BASE}/{slug}" if code == "en" else f"{BASE}/{code}/{slug}"


def available(langs, key):
    return ["en"] + [c for c in ORDER[1:] if c in langs and key in langs[c].PAGES]


def alt_links(langs, key):
    tags = "".join(f'\n  <link rel="alternate" hreflang="{LANGS[c][0]}" href="{url(c, key)}">' for c in available(langs, key))
    return tags + f'\n  <link rel="alternate" hreflang="x-default" href="{url("en", key)}">'


def switcher(langs, key, current, prefix):
    """prefix is '' on the English page (site root) and '../' on translated pages."""
    slug = PAGES[key]["slug"]
    links = []
    for c in available(langs, key):
        href = f"{prefix}{slug}" if c == "en" else f"{prefix}{c}/{slug}"
        cur = ' aria-current="true"' if c == current else ""
        links.append(f'<a href="{href}" hreflang="{LANGS[c][0]}" lang="{LANGS[c][0]}"{cur}>{LANGS[c][2]}</a>')
    return f'<nav class="lang-switch" aria-label="Language">{"".join(links)}</nav>'


def table(head, rows):
    th = "".join(f"<th>{h}</th>" for h in head)
    body = "".join("<tr>" + "".join((f"<th>{c}</th>" if i == 0 else f"<td>{c}</td>") for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<table class="bands"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


def skip_table(key, P, U):
    cfg = PAGES[key]
    if key == "vit":
        rows = [[lab, str(n), str(misses(n, 75))] for lab, n in zip(P["skip_rows"], cfg["rows"])]
        return table(P["skip_head"], rows)
    if key == "srm":
        rows = [[lab, str(n), str(misses(n, 75))] for lab, n in zip(P["skip_rows"], cfg["rows"])]
        return table(P["skip_head"], rows)
    rows = [[U["n_classes"].format(n=n)] + [str(misses(n, p)) for p in cfg["levels"]] for n in (30, 45, 60)]
    return table([U["classes_in_course"]] + P["skip_cols"], rows)


def calc_js(U, target_default):
    J = {k: U["js"][k] for k in U["js"]}
    return f"""<script>
    (function () {{
      var T_ = {json.dumps(J, ensure_ascii=False)};
      function f(s, o) {{ return s.replace(/\\{{(\\w+)\\}}/g, function (_, k) {{ return o[k]; }}); }}
      var $ = function (id) {{ return document.getElementById(id); }};
      function update() {{
        var A = parseFloat($('attended').value), H = parseFloat($('held').value), T = parseFloat($('target').value) / 100;
        var pctEl = $('pct'), msg = $('msg'), sub = $('sub');
        msg.className = 'calc-msg';
        if (!(H > 0) || !(A >= 0) || !(T > 0 && T <= 1)) {{ pctEl.textContent = '–'; msg.textContent = T_.invalid; sub.textContent = ''; return; }}
        if (A > H) {{ pctEl.textContent = '–'; msg.className += ' calc-error'; msg.textContent = T_.over; sub.textContent = ''; return; }}
        var pct = A / H * 100, tPct = Math.round(T * 1000) / 10;
        pctEl.textContent = (Math.round(pct * 10) / 10) + '%';
        pctEl.className = 'calc-pct' + (pct + 1e-9 < T * 100 ? ' low' : '');
        if (pct + 1e-9 >= T * 100) {{
          var m = Math.floor(A / T - H + 1e-9);
          msg.textContent = m > 0 ? f(T_.can_miss, {{m: m, t: tPct}}) : f(T_.exact, {{t: tPct}});
          sub.textContent = T_.after;
        }} else if (T >= 1) {{
          msg.textContent = T_.t100; sub.textContent = T_.t100_sub;
        }} else {{
          var n = Math.ceil((T * H - A) / (1 - T) - 1e-9);
          msg.textContent = f(T_.need, {{n: n, t: tPct}});
          sub.textContent = f(T_.takes, {{a: A + n, h: H + n}});
        }}
      }}
      ['attended', 'held', 'target'].forEach(function (id) {{ $(id).addEventListener('input', update); }});
      update();
    }})();
  </script>"""


def faq_html(faqs):
    return "".join(f'<details class="faq"{" open" if i == 0 else ""}><summary>{q}</summary><p>{a}</p></details>' for i, (q, a) in enumerate(faqs))


def strip(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()


def local_href(langs, code, key):
    """Link from a page inside /<code>/ to `key`: same-language version if it exists, else English."""
    slug = PAGES[key]["slug"]
    return slug if code in available(langs, key) else f"../{slug}"


def college_links(langs, code, key_now, U, prefix=""):
    out = [f'<a href="{local_href(langs, code, k)}">{U["college_names"][k]}</a>' for k in COLLEGE_ORDER if k != key_now]
    if key_now != "attendance-calculator":
        out.append(f'<a href="{local_href(langs, code, "attendance-calculator")}">{U["any_college"]}</a>')
    return f'<div class="college-links">{"".join(out)}</div>'


def render(langs, code, key):
    L, U, P = langs[code], langs[code].UI, langs[code].PAGES[key]
    hreflang, og, _, d = LANGS[code]
    cfg = PAGES[key]
    page_url = url(code, key)
    breadcrumbs = [{"@type": "ListItem", "position": 1, "name": "Attendly", "item": f"{BASE}/"},
                   {"@type": "ListItem", "position": 2, "name": U["calc_name"], "item": url(code, "attendance-calculator") if code in available(langs, "attendance-calculator") else url("en", "attendance-calculator")}]
    if key != "attendance-calculator":
        breadcrumbs.append({"@type": "ListItem", "position": 3, "name": P["name"], "item": page_url})
    ld = [
        {"@context": "https://schema.org", "@type": "WebApplication", "name": P["h1_plain"], "url": page_url, "inLanguage": hreflang,
         "applicationCategory": "EducationalApplication", "operatingSystem": "Any", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
         "description": P["desc"], "publisher": {"@type": "Organization", "name": "AppGenie", "url": "https://appgenie.in/",
                                                  "sameAs": ["https://www.instagram.com/appgenie.in/", "https://www.linkedin.com/company/147061982/"]}},
        {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": hreflang,
         "mainEntity": [{"@type": "Question", "name": strip(q), "acceptedAnswer": {"@type": "Answer", "text": strip(a)}} for q, a in P["faqs"]]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": breadcrumbs},
    ]
    lds = "".join(f'\n  <script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in ld)
    eyebrow = (f'<a href="{local_href(langs, code, "attendance-calculator")}">{U["calc_name"]}</a> · {P["name"]}' if key != "attendance-calculator" else P["eyebrow"])

    calc = f"""<section class="calc" aria-label="{esc(P['h1_plain'])}">
      <div class="calc-grid">
        <label>{U['attended']}<input id="attended" type="number" inputmode="numeric" min="0" value="54"></label>
        <label>{U['held']}<input id="held" type="number" inputmode="numeric" min="0" value="64"></label>
        <label>{U['target']}<input id="target" type="number" inputmode="decimal" min="1" max="100" value="{cfg['target']}"></label>
      </div>
      <div class="calc-result" aria-live="polite">
        <div id="pct" class="calc-pct">–</div>
        <div><p id="msg" class="calc-msg"></p><p id="sub" class="calc-sub"></p></div>
      </div>
    </section>"""

    if key == "attendance-calculator":
        doc = f"""<h2>{P['how_h2']}</h2>
      {P['how_html']}
      <div class="callout">{P['callout']}</div>
      <h2>{P['colleges_h2']}</h2>
      <p>{P['colleges_p']}</p>
      {college_links(langs, code, key, U, '')}
      <h2>{U['faq_h2']}</h2>
      {faq_html(P['faqs'])}"""
    else:
        doc = f"""<h2>{P['rule_h2']}</h2>
      <p>{P['rule_p']}</p>
      {table([U['your_attendance'], U['what_happens']], P['bands'])}
      <p class="calc-sub">{P['source']} {U['rules_change']}</p>
      <h2>{P['tips_h2']}</h2>
      <ul>{''.join(f'<li>{t}</li>' for t in P['tips'])}</ul>
      <h2>{P['skip_h2']}</h2>
      <p>{P['skip_intro']}</p>
      {skip_table(key, P, U)}
      {P.get('skip_note', '')}
      {P.get('extra', '')}
      <h2>{U['example_h2']}</h2>
      <p>{P['example']}</p>
      <h2>{P['faq_h2']}</h2>
      {faq_html(P['faqs'])}
      <h2>{U['other_colleges']}</h2>
      {college_links(langs, code, key, U, '')}"""

    nav = U["nav"]
    return f"""<!doctype html>
<html lang="{hreflang}" dir="{d}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(P['title'])}</title>
  <meta name="description" content="{esc(P['desc'])}">
  <link rel="canonical" href="{page_url}">{alt_links(langs, key)}
  <link rel="icon" type="image/png" href="../assets/attendly-logo-transparent.png">
  <meta property="og:type" content="website">
  <meta property="og:locale" content="{og}">
  <meta property="og:title" content="{esc(P['title'])}">
  <meta property="og:description" content="{esc(P['desc'])}">
  <meta property="og:url" content="{page_url}">
  <meta property="og:site_name" content="Attendly">
  <link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family={FONTS[code].replace(' ', '+')}:wght@400;600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="../styles.css"><style>:root{{--script-font:'{FONTS[code]}'}}\n    {CALC_CSS}</style>{lds}
  <script async src="/clarity.js"></script>
</head>
<body>
  <header class="site-header"><a class="brand" href="../" aria-label="Attendly"><img src="../assets/attendly_logo.webp" alt=""><span>Attendly</span></a><nav class="nav" aria-label="Primary navigation"><a href="../">{nav['home']}</a><a href="../blog">{nav['blog']}</a><a href="../faq">{nav['faq']}</a><a href="../support">{nav['support']}</a><a class="nav-cta" href="../download">{nav['get_app']} <span aria-hidden="true">↗</span></a></nav></header>
  <main>
    <section class="page-hero">
      {switcher(langs, key, code, '../')}
      <p class="eyebrow">{eyebrow}</p>
      <h1>{P['h1']}</h1>
      <p>{P['intro']}</p>
    </section>

    {calc}

    <section class="document">
      {doc}

      <h2>{U['cta_h2']}</h2>
      <p>{U['cta_p']} <a href="../download">{U['cta_link']}</a>.</p>
    </section>
  </main>
  <footer class="site-footer"><div class="footer-brand"><img src="../assets/attendly_logo.webp" alt=""><span>Attendly</span></div><div class="footer-links"><a href="../">{nav['home']}</a><a href="../blog">{nav['blog']}</a><a href="../faq">{nav['faq']}</a><a href="../support">{nav['support']}</a><a href="../privacy-policy">{nav['privacy']}</a><a href="../terms">{nav['terms']}</a></div><div class="footer-links footer-more"><span>AppGenie:</span><a href="https://barbellfit.appgenie.in/">BarbellFit</a><a href="https://paypilot.appgenie.in/">PayPilot</a><a href="https://resume.appgenie.in/">ResumeAI</a><a href="https://appgenie.in/">AppGenie</a></div><div class="footer-copy">© <span data-year></span> Attendly</div></footer>
  <script src="../script.js"></script>
  {calc_js(U, cfg['target'])}
</body>
</html>
"""


START, END = "<!-- i18n:start -->", "<!-- i18n:end -->"


def patch_english(langs, key):
    """Add hreflang alternates and the language switcher to the English page."""
    p = ROOT / f"{PAGES[key]['slug']}.html"
    s = p.read_text(encoding="utf-8")
    s = re.sub(r"\n  <link rel=\"alternate\" hreflang=[^>]+>", "", s)
    s = s.replace('<html lang="en">', '<html lang="en-IN">')
    canon = f'<link rel="canonical" href="{url("en", key)}">'
    assert canon in s, key
    s = s.replace(canon, canon + alt_links(langs, key), 1)
    s = re.sub(re.escape(START) + r".*?" + re.escape(END), "", s, flags=re.S)
    if len(available(langs, key)) > 1:
        s = s.replace('<section class="page-hero">', f'<section class="page-hero">\n      {START}{switcher(langs, key, "en", "")}{END}', 1)
    p.write_text(s, encoding="utf-8")


def patch_sitemap(langs):
    p = ROOT / "sitemap.xml"
    s = p.read_text(encoding="utf-8")
    if "xmlns:xhtml" not in s:
        s = s.replace('xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"', 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml"', 1)
    s = re.sub(r"<url><loc>https://attendly\.appgenie\.in/(?:hi|ml|ta|te|kn|bn|ar)/[^<]+</loc>.*?</url>\n?", "", s, flags=re.S)
    s = re.sub(r"<xhtml:link [^>]+/>", "", s)
    new = []
    for key in PAGES:
        av = available(langs, key)
        if len(av) == 1:
            continue
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{LANGS[c][0]}" href="{url(c, key)}"/>' for c in av) + f'<xhtml:link rel="alternate" hreflang="x-default" href="{url("en", key)}"/>'
        en_loc = f"<loc>{url('en', key)}</loc>"
        s = re.sub(re.escape(en_loc) + r"(<lastmod>[^<]*</lastmod>)?", lambda m: m.group(0) + alts, s, count=1)
        for c in av[1:]:
            new.append(f"<url><loc>{url(c, key)}</loc><lastmod>2026-12-12</lastmod>{alts}</url>")
    s = s.replace("</urlset>", "\n".join(new) + "\n</urlset>")
    p.write_text(s, encoding="utf-8")


def main():
    langs = load()
    n = 0
    for code, mod in langs.items():
        (ROOT / code).mkdir(exist_ok=True)
        for key in mod.PAGES:
            (ROOT / code / f"{PAGES[key]['slug']}.html").write_text(render(langs, code, key), encoding="utf-8")
            n += 1
    for key in PAGES:
        patch_english(langs, key)
    patch_sitemap(langs)
    print(f"wrote {n} translated pages in {len(langs)} languages")


if __name__ == "__main__":
    main()
