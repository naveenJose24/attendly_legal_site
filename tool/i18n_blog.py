"""Attendly blog translations (copied from PayPilot's i18n_pages.py; calculators use build_i18n.py).

Translate static pages by string replacement, keeping the English page's layout, CSS and JS.

Same SEO model as pregnancycare.app: /<lang>/<slug> pages, hreflang + x-default on every version,
crawlable language switcher, sitemap xhtml:link alternates. Kannada is kn-IN.

  python3 tool/i18n_pages.py extract <page.html>      # list the strings that need translating
  python3 tool/i18n_pages.py build                    # write /<lang>/ pages from tool/i18n/<lang>.json

tool/i18n/<lang>.json: {"<slug>": {"English string": "translation", ...}, ...}
Every English string must occur in the page (the build fails otherwise), so pages and translations stay in sync.
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "tool" / "i18n" / "blog_config.json").read_text(encoding="utf-8"))
BASE = CFG["base"]
LANGS = {
    "en": ("en-IN", "en_IN", "English", "ltr", None),
    "hi": ("hi-IN", "hi_IN", "हिन्दी", "ltr", "Anek Devanagari"),
    "ml": ("ml-IN", "ml_IN", "മലയാളം", "ltr", "Anek Malayalam"),
    "ta": ("ta-IN", "ta_IN", "தமிழ்", "ltr", "Anek Tamil"),
    "te": ("te-IN", "te_IN", "తెలుగు", "ltr", "Anek Telugu"),
    "kn": ("kn-IN", "kn_IN", "ಕನ್ನಡ", "ltr", "Anek Kannada"),
    "bn": ("bn-IN", "bn_IN", "বাংলা", "ltr", "Anek Bangla"),
    "ar": ("ar", "ar_AE", "العربية", "rtl", "Cairo"),
}
ORDER = ["en", "hi", "ml", "ta", "te", "kn", "bn", "ar"]
START, END = "<!-- i18n:start -->", "<!-- i18n:end -->"


BLOCK_RE = re.compile(r"<(p|li|h[1-6]|summary|td|th)(\s[^>]*)?>((?:(?!</?\1[\s>]).)*?<(?:strong|em|a|b|sup|code)[\s>].*?)</\1>", re.S)


def extract(path):
    s = Path(path).read_text(encoding="utf-8")
    out = []
    head = s[: s.index("</head>")]
    for m in re.finditer(r'<title>(.*?)</title>|<meta (?:name="description"|property="og:(?:title|description)") content="([^"]*)"', head):
        out.append(html.unescape(m.group(1) or m.group(2)))
    body = s[s.index("<body"):]
    body = re.sub(r"<svg.*?</svg>", "", body, flags=re.S)
    for m in re.finditer(r"<script>(.*?)</script>", body, flags=re.S):
        out += [x for x in re.findall(r"'((?:[^'\\]|\\.)*)'", m.group(1)) if re.search(r"[A-Za-z]{3,}", x) and " " in x]
    body = re.sub(r"<script.*?</script>|<style.*?</style>", "", body, flags=re.S)
    def blk(m):
        out.append(m.group(3).strip()); return f"<{m.group(1)}></{m.group(1)}>"
    body = BLOCK_RE.sub(blk, body)
    for t in re.findall(r">([^<>]+)<", body):
        t = t.strip()
        if re.search(r"[A-Za-z]{2,}", t):
            out.append(html.unescape(t))
    for a in re.findall(r'(?:aria-label|alt|placeholder)="([^"]+)"', body):
        out.append(html.unescape(a))
    seen, uniq = set(), []
    for x in out:
        if x not in seen:
            seen.add(x); uniq.append(x)
    return uniq


def url(lang, slug):
    return f"{BASE}/{slug}" if lang == "en" else f"{BASE}/{lang}/{slug}"


def available(tr, slug):
    return ["en"] + [l for l in ORDER[1:] if l in tr and slug in tr[l]]


def alt_links(tr, slug):
    return "".join(f'<link rel="alternate" hreflang="{LANGS[l][0]}" href="{url(l, slug)}">' for l in available(tr, slug)) + \
        f'<link rel="alternate" hreflang="x-default" href="{url("en", slug)}">'


def switcher(tr, slug, cur, prefix):
    a = []
    for l in available(tr, slug):
        href = f"{prefix}{slug}" if l == "en" else f"{prefix}{l}/{slug}"
        c = ' aria-current="true"' if l == cur else ""
        a.append(f'<a href="{href}" hreflang="{LANGS[l][0]}" lang="{LANGS[l][0]}"{c}>{LANGS[l][2]}</a>')
    return f'<nav class="lang-switch" aria-label="Language">{"".join(a)}</nav>'


def relink(s, depth_prefix="../"):
    def fix(m):
        attr, q, v = m.group(1), m.group(2), m.group(3)
        if re.match(r"(https?:|mailto:|tel:|#|/|data:|javascript:)", v) or v.startswith(depth_prefix):
            return m.group(0)
        v = v[2:] if v.startswith("./") else v
        return f"{attr}={q}{depth_prefix}{v}{q}"
    return re.sub(r'\b(href|src)=(["\'])([^"\']*)\2', fix, s)


def relink_abs(s, slug):
    """For pages in a subfolder (blog/x): make every relative link root-absolute."""
    import posixpath
    base = "/" + slug.rsplit("/", 1)[0] + "/"
    def fix(m):
        attr, q, v = m.group(1), m.group(2), m.group(3)
        if re.match(r"(https?:|mailto:|tel:|#|/|data:|javascript:)", v) or not v:
            return m.group(0)
        path, _, frag = v.partition("#")
        absv = posixpath.normpath(posixpath.join(base, path)) + ("/" if path.endswith("/") and path != "" else "")
        if path in ("", "./"):
            absv = base
        return f"{attr}={q}{absv}{'#' + frag if frag else ''}{q}"
    return re.sub(r'\b(href|src)=(["\'])([^"\']*)\2', fix, s)


def hero_insert(s, html_):
    for marker in [CFG["hero_open"]] + CFG.get("hero_open_alt", []):
        if marker in s:
            return s.replace(marker, marker + html_, 1)
    raise SystemExit("no hero marker")


def translate(s, m):
    """Replace exact matches only: whole text nodes, attribute values, JSON-LD strings, JS message literals."""
    used = set()

    def get(raw, unescape=True):
        key = html.unescape(raw) if unescape else raw
        if key in m:
            used.add(key); return m[key]
        return None

    def text_node(mm):
        raw = mm.group(1); core = raw.strip()
        t = get(core) if core else None
        if t is None:
            return mm.group(0)
        lead = raw[: len(raw) - len(raw.lstrip())]; trail = raw[len(raw.rstrip()):]
        return ">" + lead + html.escape(t, quote=False) + trail + "<"

    def attr(mm):
        t = get(mm.group(2))
        return mm.group(0) if t is None else f'{mm.group(1)}="{html.escape(t, quote=True)}"'

    def ld(mm):
        data = json.loads(mm.group(2))
        def walk(o):
            if isinstance(o, dict):
                return {k: walk(v) for k, v in o.items()}
            if isinstance(o, list):
                return [walk(v) for v in o]
            if isinstance(o, str) and o in m:
                used.add(o); return m[o]
            return o
        return mm.group(1) + json.dumps(walk(data), ensure_ascii=False) + "</script>"

    def js(mm):
        body = re.sub(r"'((?:[^'\\]|\\.)*)'", lambda q: ("'" + m[q.group(1).replace("\\'", "'")].replace("'", "\\'") + "'") if q.group(1).replace("\\'", "'") in m and used.add(q.group(1).replace("\\'", "'")) is None else q.group(0), mm.group(2))
        return mm.group(1) + body + "</script>"

    s = re.sub(r'(<script type="application/ld\+json">)(.*?)</script>', ld, s, flags=re.S)
    s = re.sub(r"(<script>)(.*?)</script>", js, s, flags=re.S)
    def block(mm):
        key = mm.group(3).strip()
        if key in m:
            used.add(key)
            return f"<{mm.group(1)}{mm.group(2) or ''}>{m[key]}</{mm.group(1)}>"
        return mm.group(0)

    parts = re.split(r"(<script.*?</script>|<style.*?</style>)", s, flags=re.S)
    for i in range(0, len(parts), 2):
        parts[i] = BLOCK_RE.sub(block, parts[i])
        parts[i] = re.sub(r">([^<>]+)<", text_node, parts[i])
        parts[i] = re.sub(r'\b(content|aria-label|alt|placeholder|title)="([^"]*)"', attr, parts[i])
    return "".join(parts), used


def build_page(tr, lang, slug):
    src = (ROOT / f"{slug}.html").read_text(encoding="utf-8")
    page = {k: v for k, v in tr[lang][slug].items() if not k.startswith("__")}
    shared = tr[lang].get("__shared__", {})
    s, used = translate(src, {**shared, **page})
    missing = [k for k in page if k not in used]
    if missing:
        raise SystemExit(f"[{lang}/{slug}] not found in page: {missing[:5]}")
    hreflang, og, _, d, font = LANGS[lang]
    s = re.sub(r"<html[^>]*>", f'<html lang="{hreflang}" dir="{d}">', s, count=1)
    sub = "/" in slug
    s = relink_abs(s, slug) if sub else relink(s)
    s = s.replace(f'href="{url("en", slug)}"', f'href="{url(lang, slug)}"')  # canonical + og:url
    s = s.replace(f'content="{url("en", slug)}"', f'content="{url(lang, slug)}"')
    s = s.replace(f'"url": "{url("en", slug)}"', f'"url": "{url(lang, slug)}"').replace(f'"url":"{url("en", slug)}"', f'"url":"{url(lang, slug)}"')
    s = re.sub(r'<link rel="alternate" hreflang=[^>]+>', "", s)
    s = re.sub(r'(<link rel="canonical"[^>]*>)', lambda mm: mm.group(1) + alt_links(tr, slug) + f'<meta property="og:locale" content="{og}">', s, count=1)
    fonts = (f'<link href="https://fonts.googleapis.com/css2?family={font.replace(" ", "+")}:wght@400;600;700;800&display=swap" rel="stylesheet">'
             f"<style>:root{{--script-font:'{font}'}}</style>")
    s = s.replace("</head>", fonts + "</head>", 1)
    s = re.sub(r'("@type":\s*"(?:WebApplication|FAQPage|WebPage|Article)")', lambda mm: mm.group(1) + f', "inLanguage": "{hreflang}"', s)
    s = re.sub(re.escape(START) + r".*?" + re.escape(END), "", s, flags=re.S)
    s = hero_insert(s, START + switcher(tr, slug, lang, "/" if sub else "../") + END)
    # other translated tools in the same language, replacing the English "more tools" block
    if not sub and CFG.get("more_marker") and CFG["more_marker"] in s:
        a = s.index(CFG["more_marker"]); b = s.index(CFG["more_end"], a)
        links = "".join(f'<a class="card card-link" href="{x}"><h3>{html.escape(tr[lang][x].get("__name__", x))}</h3></a>' for x in CFG["pages"] if x != slug and x in tr[lang])
        more = tr[lang].get("__more__", "")
        s = s[:a] + (f'<section class="section"><div class="section-head"><h2>{more}</h2></div><div class="grid">{links}</div></section>' if links else "") + s[b:]
    return s


def patch_english(tr, slug):
    p = ROOT / f"{slug}.html"
    s = p.read_text(encoding="utf-8")
    s = re.sub(r'<link rel="alternate" hreflang=[^>]+>', "", s)
    s = re.sub(r'<html lang="en"', '<html lang="en-IN"', s, count=1)
    if len(available(tr, slug)) > 1:
        s = re.sub(r'(<link rel="canonical"[^>]*>)', lambda m: m.group(1) + alt_links(tr, slug), s, count=1)
    s = re.sub(re.escape(START) + r".*?" + re.escape(END), "", s, flags=re.S)
    if len(available(tr, slug)) > 1:
        s = hero_insert(s, START + switcher(tr, slug, "en", "/" if "/" in slug else "") + END)
    p.write_text(s, encoding="utf-8")


def patch_sitemap(tr):
    p = ROOT / CFG.get("sitemap", "sitemap.xml")
    s = p.read_text(encoding="utf-8")
    if "xmlns:xhtml" not in s:
        s = s.replace('xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"', 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml"', 1)
    codes = "|".join(ORDER[1:])
    for slug in CFG["pages"]:
        s = re.sub(rf"<url><loc>{re.escape(BASE)}/(?:{codes})/{re.escape(slug)}</loc>.*?</url>\n?", "", s, flags=re.S)
        s = re.sub(rf"(<loc>{re.escape(url('en', slug))}</loc>(?:\s*<lastmod>[^<]*</lastmod>)?)(?:<xhtml:link [^>]+/>)+", r"\1", s)
    new = []
    for slug in CFG["pages"]:
        av = available(tr, slug)
        if len(av) == 1:
            continue
        alts = "".join(f'<xhtml:link rel="alternate" hreflang="{LANGS[l][0]}" href="{url(l, slug)}"/>' for l in av) + f'<xhtml:link rel="alternate" hreflang="x-default" href="{url("en", slug)}"/>'
        s = re.sub(re.escape(f"<loc>{url('en', slug)}</loc>") + r"(\s*<lastmod>[^<]*</lastmod>)?", lambda m: m.group(0) + alts, s, count=1)
        new += [f"<url><loc>{url(l, slug)}</loc><lastmod>{CFG['lastmod']}</lastmod>{alts}</url>" for l in av[1:]]
    s = s.replace("</urlset>", "\n".join(new) + "\n</urlset>")
    p.write_text(s, encoding="utf-8")


def load():
    tr = {}
    for f in sorted((ROOT / "tool" / "i18n" / "blog").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for l in ORDER[1:]:
            if l in d:
                assert len(d[l]) == len(d["en"]), (f.name, l, len(d[l]), len(d["en"]))
                tr.setdefault(l, {})[d["slug"]] = {"__name__": d["__name__"][l], **dict(zip(d["en"], d[l])), "__shared__": None}
                tr[l][d["slug"]].pop("__shared__")
        for l, shared in d.get("__shared__", {}).items():
            tr.setdefault(l, {}).setdefault("__shared__", {}).update(shared)
    return tr


def build():
    tr = load()
    n = 0
    for l in tr:
        (ROOT / l).mkdir(exist_ok=True)
        for slug in CFG["pages"]:
            if slug in tr[l]:
                (ROOT / l / f"{slug}.html").parent.mkdir(parents=True, exist_ok=True)
                (ROOT / l / f"{slug}.html").write_text(build_page(tr, l, slug), encoding="utf-8"); n += 1
    for slug in CFG["pages"]:
        patch_english(tr, slug)
    patch_sitemap(tr)
    print(f"wrote {n} translated pages in {len(tr)} languages")


if __name__ == "__main__":
    if sys.argv[1] == "extract":
        print(json.dumps({x: "" for x in extract(sys.argv[2])}, ensure_ascii=False, indent=1))
    else:
        build()
