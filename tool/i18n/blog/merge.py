"""Merge tr_<lang>.py (SHARED, OD, FEST, NAMES) into the JSON files read by tool/i18n_blog.py."""
import importlib.util, json
from pathlib import Path
HERE = Path(__file__).parent
POSTS = {"OD": "od-medical-leave-attendance", "FEST": "attendance-festivals-holidays"}
shared_en = json.loads((HERE / "_shared_en.json").read_text(encoding="utf-8"))["en"]
for f in sorted(HERE.glob("tr_*.py")):
    lang = f.stem[3:]
    spec = importlib.util.spec_from_file_location(f.stem, f); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    assert len(mod.SHARED) == len(shared_en), (lang, "shared", len(mod.SHARED), len(shared_en))
    for var, slug in POSTS.items():
        p = HERE / f"{slug}.json"; d = json.loads(p.read_text(encoding="utf-8"))
        lst = getattr(mod, var)
        assert len(lst) == len(d["en"]), (lang, slug, len(lst), len(d["en"]))
        d[lang] = lst; d["__name__"][lang] = mod.NAMES[slug]
        if var == "OD":
            d.setdefault("__shared__", {})[lang] = dict(zip(shared_en, mod.SHARED))
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("merged", lang)
