#!/usr/bin/env python3
"""Publish one generated APL library as an apl-<lib> GitHub repository.

Creates (or reuses) the public repo AmmarBasha2011/apl-<lib> with exactly four
files: apl-library.json, <lib>_funcs.py, README.md, LICENSE — the established
format of the 106 existing library repos.

Usage:
    python publish_lib_repo.py <lib> <pip_requirement> <meta.json> <funcs_dir>

<meta.json> is the file gen_lib2.py writes next to <lib>_funcs.py.
Needs GH_TOKEN in the environment and git + gh on PATH.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date

LICENSE_SRC = os.path.expanduser("~/gen/LICENSE")


def run(cmd, cwd=None, check=True):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)}\n{r.stdout}\n{r.stderr}")
    return r


def smoke_gate(lib, work, meta):
    """True if the built library resolves its own first word in the real APL runtime.

    Runs before any GitHub write, so a library whose word map or dependency chain
    cannot resolve never reaches a repo. Set W3_PREPUB_SMOKE=0 to skip.
    """
    apl = os.environ.get('W3_APL') or os.path.expanduser('~/apl')
    py = os.environ.get('W3_PY') or sys.executable
    root = '/tmp/prepub-libs'  # nosec B108
    dest = f'{root}/{lib}'
    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(root, exist_ok=True)
    shutil.copytree(work, dest)
    words = (list(meta['func_items']) + list(meta['const_items']))[:5]
    env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}
    env['APL_LIBRARIES'] = root
    snippet = f'{root}/prepub.s.apl'
    last = ''
    for w in words:
        with open(snippet, 'w', encoding='utf-8') as f:
            f.write(f'اطبع({w})\n')
        try:
            r = subprocess.run([py, f'{apl}/apl.py', snippet], capture_output=True,
                               text=True, timeout=40, cwd=apl, env=env)
        except subprocess.TimeoutExpired:
            continue
        text = r.stdout + r.stderr
        # A third-party warning block (numpy/rdkit compat, deprecation shims) can print a
        # traceback on stderr while the word itself resolved and the run exited 0. Only the
        # APL error markers, or a non-zero exit with no object printed, mean the word failed.
        apl_err = [ln for ln in text.splitlines() if re.search(r'APL-[A-Za-z]+', ln)]
        has_obj = bool(r.stdout.strip())
        if not apl_err and (r.returncode == 0 or has_obj):
            return True, ''
        last = (apl_err[0] if apl_err else (text.strip().splitlines() or [''])[-1])[:200]
    return False, last


def readme(lib, top, pip_req, title, funcs, consts, updated=None):
    # السطر الأول بيتحدّث مع كل نشر، فالـREADME بيقول آخر مرة اتغيّر فيها فعلًا.
    stamp = updated or date.today().isoformat()
    out = [f"Last updated: {stamp}", "",
           f"# مكتبة {lib} للغة APL", "",
           f"{title}. كلمات عربية للغة APL تلف حزمة Python الحقيقية `{top}`.", "",
           "## التثبيت", "", "```", f"عمار مكتبة تحميل {lib}", "```", "",
           "أو من داخل مشروعك:", "", "```apl", f"استورد {top}", "```", "",
           "## الاستخدام", "",
           f"المكتبة بتلف حزمة Python اسمها `{top}`، فلازم تكون متسطبة:", "",
           "```", f"pip install {pip_req}", "```", "",
           "## الكلمات اللي بتضيفها", "",
           f"**{len(funcs) + len(consts)} عنصراً عربياً** (الدوال: {len(funcs)}، الثوابت: {len(consts)}).",
           "", "| الكلمة | تقابل في Python | النوع |", "|---|---|---|"]
    out += [f"| `{k}` | `{v}` | دالة |" for k, v in funcs.items()]
    out += [f"| `{k}` | `{v}` | ثابت |" for k, v in consts.items()]
    out.append("")
    return "\n".join(out)


def main():
    lib, pip_req, meta_path, funcs_dir = sys.argv[1:5]
    with open(meta_path, encoding="utf-8") as f:
        meta = json.load(f)
    top, title = meta["top"], meta["title"]
    funcs, consts = meta["func_items"], meta["const_items"]

    work = f"/tmp/pub/{lib}"  # nosec B108
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)

    config = {
        "name": lib,
        "package": pip_req,
        "version": "1.0.0",
        "title": f"مكتبة {lib} للغة APL",
        "description": f"مكتبة {lib} للغة APL. كلمات عربية تلف حزمة {lib}.",
        "entry": f"{lib}_funcs.py",
        "license": "PSF-2.0",
        "python": ">=3.9",
        "requires": [pip_req],
        "libraries": [],
        "keywords": ["apl", "arabic", lib],
        "homepage": f"https://github.com/AmmarBasha2011/apl-{lib}",
    }

    # Title gate: the title must be predictable from the row name and must never
    # repeat itself. A restore once brought back a variant that prefixed "مكتبة"
    # onto a meta.title that already carried it, and one repo shipped doubled.
    t, d_ = config["title"], config["description"]
    want = f"مكتبة {lib} للغة APL"
    problems = []
    if t.count("للغة APL") > 1 or t.count("مكتبة") > 1:
        problems.append(f"title repeats itself: {t!r}")
    if d_.count("للغة APL") > 1:
        problems.append(f"description mentions the language twice: {d_!r}")
    if "APA" in t or "APA" in d_:
        problems.append(f"typo APA in title or description: {t!r} / {d_!r}")
    if not t.startswith(want) or not d_.startswith(want):
        problems.append(f"title or description does not start with {want!r}: {t!r} / {d_!r}")
    if problems:
        print(f"TEXT GATE {lib}: " + "; ".join(problems) + "; fix the template, do not publish")
        sys.exit(6)
    with open(f"{work}/apl-library.json", "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
        f.write("\n")
    shutil.copy(f"{funcs_dir}/{lib}_funcs.py", f"{work}/{lib}_funcs.py")
    with open(f"{work}/README.md", "w", encoding="utf-8") as f:
        f.write(readme(lib, top, pip_req, title, funcs, consts))
    shutil.copy(LICENSE_SRC, f"{work}/LICENSE")

    # A missing install is a different defect from a broken library: say which one it is.
    imp = run([sys.executable, "-c", "import " + top.split(".")[0]], check=False)
    if imp.returncode != 0:
        err = (imp.stderr or "").strip().splitlines()
        tail = err[-1][:200] if err else "import failed"
        print(f"IMPORT FAIL {lib}: package {pip_req!r} is not importable in this venv ({tail}); install it and retry, do not drop the spec")
        sys.exit(5)

    if os.environ.get("W3_PREPUB_SMOKE", "1") != "0":
        ok, why = smoke_gate(lib, work, meta)
        if not ok:
            log = os.environ.get("W3_HOME", "/tmp/w3/w3d") + "/prepub_refused.txt"  # nosec B108
            with open(log, "a", encoding="utf-8") as f:
                f.write(f"{lib}\t{why}\n")
            print(f"PRECHECK FAIL {lib}: first word did not resolve in the APL runtime; not publishing")
            sys.exit(4)

    run(["git", "init", "-q", "-b", "main"], cwd=work)
    run(["git", "add", "-A"], cwd=work)
    run(["git", "-c", "user.name=AmmarBasha2011", "-c", "user.email=ammar@example.com",
         "commit", "-qm", f"APL {lib} library"], cwd=work)
    r = run(["gh", "repo", "create", f"AmmarBasha2011/apl-{lib}", "--public",
             "--source", ".", "--push"], cwd=work, check=False)
    if r.returncode != 0 and "Name already exists" not in r.stderr:
        raise RuntimeError(r.stderr)
    if "Name already exists" in r.stderr:
        token = os.environ.get("GH_TOKEN", "")
        auth_url = f"https://x-access-token:{token}@github.com/AmmarBasha2011/apl-{lib}.git"
        run(["git", "remote", "add", "origin", auth_url], cwd=work, check=False)
        run(["git", "remote", "set-url", "origin", auth_url], cwd=work, check=False)
        run(["git", "push", "-u", "origin", "main", "--force"], cwd=work)
    print(f"published https://github.com/AmmarBasha2011/apl-{lib}")


if __name__ == "__main__":
    main()
