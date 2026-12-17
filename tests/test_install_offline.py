"""حزمة بلا نت: حزمة بتتبني على جهاز، وتتركب على جهاز تاني من غير ما تلمس النت.

المدرّس بيجهّز الحزمة في البيت، والفصل بيركّبها. الاختبار بيبني حزمة من
مكتبات وهمية في مجلد مؤقت، ويركّبها في مجلد مكتبات تاني، وبيتأكد إن أي حاجة
بتنزّل من النت مااتنادتش خالص.

Usage:  python tests/test_install_offline.py
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from support import clean_text, utf8_streams  # noqa: E402

utf8_streams()

FAILURES = []
CHECKS = []


def check(name, condition, detail=""):
    CHECKS.append(name)
    if condition:
        print("PASS  " + name)
    else:
        FAILURES.append(name)
        print("FAIL  " + name + ("\n" + clean_text(detail) if detail else ""))


def make_library(folder: Path, name: str, requires=None, version="1.0.0"):
    target = folder / name
    target.mkdir(parents=True)
    meta = {"name": name, "version": version, "title": f"مكتبة {name}",
            "entry": f"{name}_funcs.py", "requires": list(requires or []), "libraries": []}
    (target / "apl-library.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    (target / f"{name}_funcs.py").write_text('"""Demo library."""\n', encoding="utf-8")
    return target


def main():
    from core import offline_bundle

    work = Path(tempfile.mkdtemp(prefix="apl-offline-"))
    source = work / "source-libraries"
    make_library(source, "alphalib", version="2.0.0")
    make_library(source, "betalib")
    os.environ["APL_LIBRARIES"] = str(source)

    real_download = None
    try:
        # --- build ------------------------------------------------------
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = offline_bundle.main(["اعمل", "alphalib", "betalib",
                                        "--خرج", str(work / "bundle.tar.gz")])
        text = clean_text(out.getvalue())
        bundle = work / "bundle.tar.gz"
        check("a bundle is built", code == 0 and bundle.is_file(), text)
        check("the build says what went in", "alphalib" in text and "betalib" in text, text)

        libraries, wheels, lock = offline_bundle.contents(bundle)
        check("the bundle holds both libraries", libraries == ["alphalib", "betalib"], str(libraries))
        check("the bundle carries apl.lock", lock.get("alphalib", {}).get("version") == "2.0.0",
              json.dumps(lock))
        check("no wheels are needed when nothing is required", wheels == 0, str(wheels))

        # --- an unknown library is refused, not silently skipped ---------
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = offline_bundle.main(["اعمل", "ghostlib", "--خرج", str(work / "x.tar.gz")])
        check("a library that is not installed is refused", code == 1, err.getvalue())
        check("the refusal names the library and the install command",
              "ghostlib" in clean_text(err.getvalue()) and "عمار مكتبة تحميل" in clean_text(err.getvalue()),
              err.getvalue())

        # --- install on a machine with no network ------------------------
        target = work / "classroom"
        target.mkdir()
        os.environ["APL_LIBRARIES"] = str(target)
        import core.cli as cli
        real_download = cli._download_tarball

        def no_network(*args, **kwargs):
            raise AssertionError("the offline install must not download anything")

        cli._download_tarball = no_network
        try:
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(io.StringIO()):
                code = offline_bundle.main(["ركّب", str(bundle)])
            text = clean_text(out.getvalue())
            check("the bundle installs with no network at all", code == 0, text)
            check("the libraries land in the library folder",
                  (target / "alphalib" / "apl-library.json").is_file()
                  and (target / "betalib" / "apl-library.json").is_file(), text)
            check("the install says it never used the network", "من غير نت" in text, text)

            # --- the same bundle again -----------------------------------
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(io.StringIO()):
                code = offline_bundle.main(["ركّب", str(bundle)])
            check("installing the same bundle again still works", code == 0, out.getvalue())
        finally:
            cli._download_tarball = real_download

        # --- show --------------------------------------------------------
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = offline_bundle.main(["عرض", str(bundle)])
        text = clean_text(out.getvalue())
        check("عرض lists what is inside before installing",
              code == 0 and "alphalib 2.0.0" in text, text)

        # --- a library with requirements, wheels inside the bundle -------
        rich = work / "rich-libraries"
        make_library(rich, "richlib", requires=["requests"])
        os.environ["APL_LIBRARIES"] = str(rich)
        wheel_dir = work / "fake-wheels"
        wheel_dir.mkdir()
        (wheel_dir / "requests-2.31.0-py3-none-any.whl").write_bytes(b"PK\x05\x06" + b"\x00" * 18)

        def fake_download(specs, dest, runner=None):
            Path(dest).mkdir(parents=True, exist_ok=True)
            for item in Path(wheel_dir).glob("*.whl"):
                (Path(dest) / item.name).write_bytes(item.read_bytes())
            return True, ""

        real_wheels = offline_bundle.download_wheels
        offline_bundle.download_wheels = fake_download
        try:
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(io.StringIO()):
                code = offline_bundle.main(["اعمل", "richlib", "--خرج", str(work / "rich.tar.gz")])
            check("a library with requirements builds a bundle with wheels",
                  code == 0, clean_text(out.getvalue()))
            libraries, wheels, lock = offline_bundle.contents(work / "rich.tar.gz")
            check("the wheels are inside the bundle", wheels == 1, str(wheels))
            check("the lock records the requirement",
                  lock.get("richlib", {}).get("requires") == ["requests"], json.dumps(lock))
        finally:
            offline_bundle.download_wheels = real_wheels

        # --- a bundle without wheels for a library that needs them -------
        classroom2 = work / "classroom2"
        classroom2.mkdir()
        os.environ["APL_LIBRARIES"] = str(classroom2)
        calls = []

        def recorder(command, **kwargs):
            # اللي pip استلمه فعلاً وقت التركيب: من غير فهرس نت، والملفات من
            # جوه الحزمة نفسها (المجلد المؤقت اللي اتفكّت فيه) مش من الشبكة.
            links = command[command.index("--find-links") + 1] if "--find-links" in command else ""
            wheels = sorted(item.name for item in Path(links).glob("*.whl")) if links else []
            calls.append({"command": command, "wheels": wheels})

            class Result:
                returncode = 0
                stdout = ""
                stderr = ""
            return Result()

        code = offline_bundle.install(work / "rich.tar.gz", runner=recorder)
        offline = calls[0] if calls else {"command": [], "wheels": []}
        check("installing a bundle with wheels runs pip offline",
              code == 0 and bool(offline["command"]) and "--no-index" in offline["command"],
              str(offline["command"]))
        check("the pip call installs the wheels that came inside the bundle",
              offline["wheels"] == ["requests-2.31.0-py3-none-any.whl"], str(offline["wheels"]))

        # --- a bundle that tries to write outside itself ------------------
        evil = work / "evil.tar.gz"
        import tarfile
        with tarfile.open(evil, "w:gz") as archive:
            for name, body in (("apl-offline/libraries/oklib/apl-library.json",
                                b'{"name": "oklib", "version": "1.0.0", "entry": "oklib_funcs.py"}'),
                               ("apl-offline/libraries/oklib/oklib_funcs.py", b'"""d"""\n'),
                               ("apl-offline/../../escaped.txt", b"nope")):
                info = tarfile.TarInfo(name)
                info.size = len(body)
                archive.addfile(info, io.BytesIO(body))
        escape = work / "escaped.txt"
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = offline_bundle.install(evil)
        check("a bundle with a path outside itself is refused",
              code == 1 and not escape.exists(), clean_text(err.getvalue()))
        check("the refusal names the bad member", "مش مقبول" in clean_text(err.getvalue())
              or "بره الحزمة" in clean_text(err.getvalue()), err.getvalue())

        # --- a file that is not a bundle ---------------------------------
        junk = work / "not-a-bundle.tar.gz"
        junk.write_bytes(b"not a tarball")
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = offline_bundle.install(junk)
        check("a file that is not a bundle fails clearly", code == 1, err.getvalue())
    finally:
        for name in ("APL_LIBRARIES",):
            os.environ.pop(name, None)

    print()
    print(f"{len(CHECKS) - len(FAILURES)}/{len(CHECKS)} offline bundle checks passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
