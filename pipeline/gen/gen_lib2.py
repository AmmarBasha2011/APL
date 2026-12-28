#!/usr/bin/env python3
"""Generate a standalone APL library file for one real Python package.

New-repo-layout variant of gen_lib.py: writes only <lib>_funcs.py into an
output directory (no registry.json, no docs), ready to publish as the entry
file of an apl-<lib> repository. Returns the metadata the publisher needs.

Usage:
    python gen_lib2.py <pkg> <arabic_prefix> <libname> "<arabic title>" <outdir> [seen_keys.json]
"""
import json
import os
import sys

sys.path.insert(0, os.path.expanduser("~/gen"))
import gen_lib  # noqa: E402  (reuses collect/ar_name/TEMPLATE_TAIL)


def main():
    top, prefix, lib, title, outdir = sys.argv[1:6]
    seen_path = sys.argv[6] if len(sys.argv) > 6 else None
    existing = set()
    if seen_path and os.path.exists(seen_path):
        with open(seen_path, encoding="utf-8") as f:
            existing = set(json.load(f))

    funcs, consts, mods, extraction, ast_only = gen_lib.build(top, prefix, lib, title, existing)

    # Keep only paths that resolve by walking attributes from the top module,
    # which is how the APL runtime reaches them. Shadowed submodules (a package
    # attribute rebound to a class) and annotation-only class fields are dropped.
    import importlib
    for _mod in mods:
        try:
            importlib.import_module(_mod)
        except (Exception, SystemExit):
            # A module that does not import only drops its own names; SystemExit is caught
            # because some packages exit at import time and that must not end the run.
            pass

    def _resolves(path):
        try:
            parts = path.split(".")
            obj = importlib.import_module(parts[0])
            for part in parts[1:]:
                obj = getattr(obj, part)
            return True
        except (Exception, SystemExit):
            return False

    # The resolves filter keeps only paths reachable by walking attributes from the top module.
    # When the words came from ast, the package cannot import on this machine at all (pycaw on a
    # Linux runner), so every path would fail this walk and the row would be built empty again.
    # The filter is skipped for ast only; import-built rows keep it exactly as before.
    # A name that came from ast was never reachable by walking attributes here - the package
    # either cannot import or imports only partly (pywinauto: 54 by import, 996 by ast). Those
    # names keep their place; everything the import found still has to resolve.
    if extraction == "ast":
        pass
    else:
        # k is the Arabic name and v is the Python path; ast_only holds paths.
        funcs = {k: v for k, v in funcs.items() if v in ast_only or _resolves(v)}
        consts = {k: v for k, v in consts.items() if v in ast_only or _resolves(v)}

    U = lib.upper()
    lines = ['"""مولّد تلقائياً — مكتبة %s لـ APL.' % lib, "", title + ".", "",
             "كل الأسماء وُلّدت آلياً من معرّفات الحزمة الحقيقية %s، وتُرجم كل اسم إلى مسار" % top,
             "Python كامل. كل عنصر يشير إلى كائن Python حقيقي في الحزمة.",
             '"""', "", "import re", ""]

    def dump(name, d):
        lines.append(f"{U}_{name} = {{")
        for k, v in d.items():
            lines.append(f"    {json.dumps(k, ensure_ascii=False)}: {json.dumps(v)},")
        lines.append("}")
        lines.append("")

    dump("FUNCS", funcs)
    dump("CONSTS", consts)
    text = "\n".join(lines) + gen_lib.TEMPLATE_TAIL.format(mods=mods, top=top, U=U, l=lib, lib=lib, title=title)

    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, f"{lib}_funcs.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)

    if seen_path:
        with open(seen_path, "w", encoding="utf-8") as f:
            json.dump(sorted(existing), f, ensure_ascii=False)

    meta = {"lib": lib, "top": top, "title": title, "extraction": extraction,
            "funcs": len(funcs), "consts": len(consts), "mods": mods,
            "func_items": funcs, "const_items": consts}
    with open(os.path.join(outdir, f"{lib}.meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False)
    # Keep the line at four fields: pipeline/1_screen.py and the lane's build_one.py parse it with
    # ^<lib>\s+(\d+)\s+(\d+)\s+(\d+)$, and a fifth token made every build answer GENOUT (28 Dec).
    # extraction travels in the meta json, where nothing parses it positionally.
    print(lib, len(funcs), len(consts), len(mods))


if __name__ == "__main__":
    main()
