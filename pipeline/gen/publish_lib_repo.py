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
import shutil
import subprocess
import sys

LICENSE_SRC = os.path.expanduser("~/gen/LICENSE")


def run(cmd, cwd=None, check=True):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)}\n{r.stdout}\n{r.stderr}")
    return r


def readme(lib, top, pip_req, title, funcs, consts):
    out = [f"# مكتبة {lib} للغة APL", "",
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
    meta = json.load(open(meta_path, encoding="utf-8"))
    top, title = meta["top"], meta["title"]
    funcs, consts = meta["func_items"], meta["const_items"]

# fixed scratch dir /tmp/pub/<lib>, single writer
    work = f"/tmp/pub/{lib}"  # nosec B108
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)

    config = {
        "name": lib,
        "package": pip_req,
        "version": "1.0.0",
        "title": f"مكتبة {lib} — {title} للغة APL",
        "description": f"{title}. كلمات عربية للغة APL تلف حزمة {top}.",
        "entry": f"{lib}_funcs.py",
        "license": "PSF-2.0",
        "python": ">=3.9",
        "requires": [pip_req],
        "libraries": [],
        "keywords": ["apl", "arabic", lib],
        "homepage": f"https://github.com/AmmarBasha2011/apl-{lib}",
    }
    with open(f"{work}/apl-library.json", "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
        f.write("\n")
    shutil.copy(f"{funcs_dir}/{lib}_funcs.py", f"{work}/{lib}_funcs.py")
    open(f"{work}/README.md", "w", encoding="utf-8").write(readme(lib, top, pip_req, title, funcs, consts))
    shutil.copy(LICENSE_SRC, f"{work}/LICENSE")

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
