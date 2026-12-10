"""Check version pinning and the lockfile, without touching the network.

`عمار مكتبة تحميل numpy@1.0.0` must fetch that tag, and `عمار مكتبة قفل` /
`عمار مكتبة استعادة` must record and replay exactly what is installed. The
suite replaces the downloader with an in-memory tarball, so it checks the
refs the package manager asks for and the lock it writes without a network
call.

Usage:  python tests/test_lockfile.py
"""
from __future__ import annotations

import io
import json
import os
import sys
import tarfile
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

FAILURES = []
CHECKS = []


def check(name, condition, detail=""):
    CHECKS.append(name)
    if condition:
        print("PASS  " + name)
    else:
        FAILURES.append(name)
        print("FAIL  " + name + ("\n" + detail if detail else ""))


def tarball(version="1.0.0", name="demo"):
    """A GitHub-shaped tarball holding one library."""
    meta = {
        "name": name,
        "version": version,
        "title": "مكتبة تجريبية",
        "entry": f"{name}_funcs.py",
        "requires": [],
        "libraries": [],
    }
    code = '"""Demo library."""\n'
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for path, text in ((f"{name}-{version}/apl-library.json", json.dumps(meta)),
                           (f"{name}-{version}/{name}_funcs.py", code)):
            data = text.encode("utf-8")
            info = tarfile.TarInfo(path)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def project_checks():
    """قفل المشروع: apl.lock في الجذر، واستعادة على مجلد تاني.

    نفس الفكرة بس للمشروع: القفل بيتكتب في جذر المشروع (مش في `.apl/` اللي في
    .gitignore)، والاستعادة بتثبّت النسخ دي على مجلد تاني، وبتعمل بيئة للمشروع
    لو مش موجودة.
    """
    import shutil
    import core.cli as cli
    from core import project_lock

    home = Path(tempfile.mkdtemp(prefix="apl-projlock-home-"))
    project = Path(tempfile.mkdtemp(prefix="apl-projlock-project-"))
    other = Path(tempfile.mkdtemp(prefix="apl-projlock-other-"))
    os.environ["HOME"] = str(home)
    os.environ["USERPROFILE"] = str(home)
    # A project environment only wins when APL_LIBRARIES is unset.
    os.environ.pop("APL_LIBRARIES", None)
    os.environ["APL_NO_CACHE"] = "1"
    (project / "apl.toml").write_text('name = "demo"\n', encoding="utf-8")
    (other / "apl.toml").write_text('name = "other"\n', encoding="utf-8")

    real_download = cli._download_tarball
    refs = {}

    def fake_download(owner, repo, refs_=None):
        refs["last"] = refs_
        return tarball("2.1.0")

    cwd = os.getcwd()
    try:
        os.chdir(project)
        check("lock_path is apl.lock at the project root",
              project_lock.lock_path(project) == project / "apl.lock",
              str(project_lock.lock_path(project)))

        err, out = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli._project_lock()
        check("قفل refuses when there is nothing to pin",
              code == 1 and "مفيش مكتبات تتقفل" in err.getvalue(), err.getvalue())

        # No project environment yet: the lock is built from the device-wide
        # libraries, and has to say so loudly rather than quietly record them.
        cli._download_tarball = fake_download
        with redirect_stdout(io.StringIO()):
            cli._library_install("demo@2.1.0")
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli._project_lock()
        text = out.getvalue()
        check("a lock built from device-wide libraries warns loudly",
              code == 0 and "تحذير" in text and "مكتبات الجهاز كلها" in text, text)
        check("the warning says the lock may list what the project never uses",
              "مابيستخدمهاش" in text, text)
        check("the warning names the command for a cleaner lock",
              "عمار مشروع بيئة" in text, text)

        # Clear the machine-wide install the warning case just made, so the
        # next checks see a clean device folder.
        shutil.rmtree(home / ".apl" / "libraries" / "demo", ignore_errors=True)
        if (home / ".apl" / "lock.json").is_file():
            (home / ".apl" / "lock.json").unlink()

        with redirect_stdout(io.StringIO()):
            cli._project_env()
            code = cli._library_install("demo@2.1.0")
        check("a library installs into the project environment",
              code == 0 and (project / ".apl" / "libraries" / "demo" / "apl-library.json").is_file())
        check("the device lock stays untouched",
              not (home / ".apl" / "lock.json").is_file())

        out = io.StringIO()
        with redirect_stdout(out):
            code = cli._project_lock()
        text = out.getvalue()
        check("عمار مشروع قفل writes apl.lock", code == 0 and (project / "apl.lock").is_file(), text)
        lock = json.loads((project / "apl.lock").read_text(encoding="utf-8"))
        check("the project lock pins the version", lock.get("demo", {}).get("version") == "2.1.0",
              json.dumps(lock))
        check("the project lock keeps the source",
              lock.get("demo", {}).get("source") == "https://github.com/AmmarBasha2011/apl-demo",
              json.dumps(lock))
        check("the lock is the same flat shape the device lock uses",
              isinstance(lock, dict) and isinstance(lock.get("demo"), dict), json.dumps(lock))

        # A clone has the lock but no environment at all.
        shutil.rmtree(project / ".apl")
        shutil.copy2(project / "apl.lock", other / "apl.lock")
        os.chdir(other)
        refs.clear()
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli._project_restore([])
        text = out.getvalue()
        check("عمار مشروع استعادة reinstalls into a fresh clone",
              code == 0 and (other / ".apl" / "libraries" / "demo" / "apl-library.json").is_file(), text)
        check("restore asks for the locked version", refs.get("last") == ("v2.1.0", "2.1.0"),
              repr(refs.get("last")))
        check("restore says it made the project environment", "بنعملها" in text, text)
        check("restore writes .apl/ into a .gitignore it had to create",
              (other / ".gitignore").is_file()
              and ".apl/" in (other / ".gitignore").read_text(encoding="utf-8"),
              (other / ".gitignore").read_text(encoding="utf-8") if (other / ".gitignore").is_file() else "no file")

        out = io.StringIO()
        with redirect_stdout(out):
            code = cli._project_restore([])
        check("restore skips what is already at the pinned version",
              code == 0 and "متسطبة بالفعل" in out.getvalue(), out.getvalue())

        # A .gitignore the user wrote is theirs: restore must not edit it.
        shutil.rmtree(other / ".apl")
        (other / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
        before_gitignore = (other / ".gitignore").read_text(encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli._project_restore([])
        text = out.getvalue()
        check("restore leaves an existing .gitignore alone",
              (other / ".gitignore").read_text(encoding="utf-8") == before_gitignore,
              (other / ".gitignore").read_text(encoding="utf-8"))
        check("restore tells the user to add .apl/ themselves",
              code == 0 and "ضيفه بنفسك" in text, text)

        # ...and says nothing when it is already ignored.
        (other / ".gitignore").write_text("__pycache__/\n.apl/\n", encoding="utf-8")
        shutil.rmtree(other / ".apl")
        out = io.StringIO()
        with redirect_stdout(out):
            cli._project_restore([])
        check("no .gitignore nag when .apl/ is already ignored",
              "ضيفه بنفسك" not in out.getvalue(), out.getvalue())

        # A lock naming a version that does not exist fails and names it.
        (other / "apl.lock").write_text(json.dumps({"demo": {"version": "9.9.9"}}), encoding="utf-8")
        shutil.rmtree(other / ".apl" / "libraries" / "demo")
        cli._download_tarball = lambda owner, repo, refs_=None: None
        err, out = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli._project_restore([])
        check("a pinned version that does not exist fails", code == 1, out.getvalue())
        check("the failure names the version", "9.9.9" in err.getvalue() + out.getvalue(),
              err.getvalue() + out.getvalue())

        # No project file above: say so instead of writing a lock somewhere random.
        loose = Path(tempfile.mkdtemp(prefix="apl-projlock-loose-"))
        os.chdir(loose)
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = cli._project_lock()
        check("قفل outside a project refuses", code == 1 and "مفيش apl.toml" in err.getvalue(),
              err.getvalue())
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = cli._project_restore([])
        check("استعادة with no lock and no project says what to do",
              code == 1 and ("apl.lock" in err.getvalue() or "مفيش" in err.getvalue()), err.getvalue())
    finally:
        cli._download_tarball = real_download
        os.chdir(cwd)


def main():
    home = Path(tempfile.mkdtemp(prefix="apl-lock-home-"))
    # Path.home() reads HOME on POSIX and USERPROFILE on Windows; set both so
    # the lockfile this test writes never lands in the real home folder.
    os.environ["HOME"] = str(home)
    os.environ["USERPROFILE"] = str(home)
    os.environ["APL_LIBRARIES"] = str(home / ".apl" / "libraries")
    os.environ["APL_NO_CACHE"] = "1"

    import core.cli as cli

    # --- pinning syntax ---------------------------------------------------
    check("numpy@1.0.0 pins a version", cli._split_version("numpy@1.0.0") == ("numpy", "1.0.0"))
    check("numpy==1.0.0 pins a version", cli._split_version("numpy==1.0.0") == ("numpy", "1.0.0"))
    check("a bare name pins nothing", cli._split_version("numpy") == ("numpy", None))

    # --- the refs a pinned install asks codeload for ----------------------
    seen = {}

    def fake_download(owner, repo, refs=None):
        seen["owner"], seen["repo"], seen["refs"] = owner, repo, refs
        return tarball("1.0.0")

    real_download = cli._download_tarball
    cli._download_tarball = fake_download
    try:
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli._library_install("demo@1.0.0")
        check("pinned install succeeds", code == 0, out.getvalue())
        check("pinned install fetches the tag by name",
              seen.get("refs") == ("v1.0.0", "1.0.0"), repr(seen.get("refs")))
        check("pinned install lands in the library home",
              (home / ".apl" / "libraries" / "demo" / "apl-library.json").is_file())

        lock = json.loads((home / ".apl" / "lock.json").read_text(encoding="utf-8"))
        check("lock records the version", lock.get("demo", {}).get("version") == "1.0.0", json.dumps(lock))
        check("lock records the source",
              lock.get("demo", {}).get("source") == "https://github.com/AmmarBasha2011/apl-demo",
              json.dumps(lock))

        # --- showing the lock --------------------------------------------
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli._library_lock()
        text = out.getvalue()
        check("عمار مكتبة قفل lists the pinned version", code == 0 and "demo 1.0.0" in text, text)

        # --- restoring from the lock -------------------------------------
        import shutil
        shutil.rmtree(home / ".apl" / "libraries" / "demo")
        cli._download_tarball = fake_download
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli._library_sync()
        text = out.getvalue()
        check("عمار مكتبة استعادة reinstalls a missing library",
              code == 0 and (home / ".apl" / "libraries" / "demo").is_dir(), text)
        check("restore asks for the locked version",
              seen.get("refs") == ("v1.0.0", "1.0.0"), repr(seen.get("refs")))

        out = io.StringIO()
        with redirect_stdout(out):
            code = cli._library_sync()
        check("restore skips what is already installed",
              code == 0 and "متسطبة بالفعل" in out.getvalue(), out.getvalue())

        # --- a version that does not exist -------------------------------
        cli._download_tarball = lambda owner, repo, refs=None: None
        err, out = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli._library_install("demo@9.9.9")
        check("a missing version fails", code == 1, out.getvalue())
        check("a missing version says which one", "9.9.9" in err.getvalue(), err.getvalue())

        # --- removing clears the lock entry ------------------------------
        cli._library_remove("demo")
        lock = json.loads((home / ".apl" / "lock.json").read_text(encoding="utf-8"))
        check("removing a library clears its lock entry", "demo" not in lock, json.dumps(lock))
    finally:
        cli._download_tarball = real_download

    project_checks()

    print()
    print(f"{len(CHECKS) - len(FAILURES)}/{len(CHECKS)} checks passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
