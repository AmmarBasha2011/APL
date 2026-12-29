#!/usr/bin/env python3
"""Build the macOS installer: a .pkg that installs APL and six apps.

    python tools/package_macos.py <package-folder> <version> <arch> <out-folder>

Run on a Mac (it needs iconutil and pkgbuild). The package installs:

* /usr/local/lib/apl/apl and the APL-Docs snapshot,
* `apl` and `عمار` in /usr/local/bin (already on PATH),
* /Applications/APL/APL Terminal.app, APL REPL.app, and so on. Each app opens
  Terminal and runs its tool, and has its own icon.

The package is not signed. The first time, right-click it and choose Open.
"""
import json
import os
import re
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: A name that goes into a shell script has to be a name, not a line of shell.
SAFE_NAME = re.compile(r"^[A-Za-z0-9_\u0600-\u06FF-]+$")


def checked_path(raw: str) -> Path:
    """A path from the command line, resolved, and refused when it leaves the project folder.

    The package folder and the output folder arrive as arguments, and both are copied from and
    written to. Resolving first and then checking containment means `../..` or a symlink cannot
    quietly point the build at somewhere else.
    """
    path = Path(raw).expanduser().resolve()
    root = ROOT.resolve()
    if path != root and root not in path.parents:
        raise SystemExit(f"مسار خارج مجلد المشروع: {path} (المسموح جوّه {root})")
    return path


def safe_field(value, what: str) -> str:
    """One field that ends up inside a generated shell script."""
    if not isinstance(value, str) or not SAFE_NAME.match(value):
        raise SystemExit(f"{what} فيه حروف مش مسموحة: {value!r}")
    return value


package, out = checked_path(sys.argv[1]), checked_path(sys.argv[4])
version, arch = sys.argv[2], sys.argv[3]
clean_version = version.lstrip("v")
apps = json.loads((ROOT / "packaging" / "apps.json").read_text(encoding="utf-8"))
for _app in apps:
    safe_field(_app.get("id"), "معرّف البرنامج")
    safe_field(_app.get("name"), "اسم البرنامج")
    if "sub" in _app:
        safe_field(_app.get("sub"), "أمر البرنامج")
LIB = "/usr/local/lib/apl"


def make_icns(name, target):
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / f"{name}.iconset"
        iconset.mkdir()
        source = ROOT / "assets" / "icons" / name
        pairs = {"icon_16x16.png": 16, "icon_16x16@2x.png": 32, "icon_32x32.png": 32,
                 "icon_32x32@2x.png": 64, "icon_128x128.png": 128, "icon_128x128@2x.png": 256,
                 "icon_256x256.png": 256, "icon_256x256@2x.png": 512, "icon_512x512.png": 512}
        for file_name, size in pairs.items():
            shutil.copy2(source / f"{size}.png", iconset / file_name)
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(target)], check=True)


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp) / "root"
    lib = root / "usr" / "local" / "lib" / "apl"
    lib.mkdir(parents=True)
    shutil.copy2(package / "apl", lib / "apl")
    (lib / "apl").chmod(0o755)
    shutil.copytree(package / "APL-Docs", lib / "APL-Docs")
    # APL's own Python (libraries install their packages into it).
    shutil.copytree(package / "python", lib / "python", symlinks=True)
    make_icns("apl", lib / "apl.icns")
    bin_dir = root / "usr" / "local" / "bin"
    bin_dir.mkdir(parents=True)
    os.symlink(f"{LIB}/apl", bin_dir / "apl")
    os.symlink(f"{LIB}/apl", bin_dir / "عمار")
    shim = bin_dir / "apl-terminal"  # `apl-terminal` opens the command-line terminal
    shim.write_text(f'#!/bin/sh\nexec {LIB}/apl terminal "$@"\n', encoding="utf-8")
    shim.chmod(0o755)
    group = root / "Applications" / "APL"
    group.mkdir(parents=True)
    for app in apps:
        bundle = group / f"{app['name']}.app"
        (bundle / "Contents" / "MacOS").mkdir(parents=True)
        (bundle / "Contents" / "Resources").mkdir(parents=True)
        make_icns(app["id"], bundle / "Contents" / "Resources" / f"{app['id']}.icns")
        launcher = bundle / "Contents" / "MacOS" / "launcher"
        if app.get("console"):
            # برنامج طرفية: بيتفتح جوه Terminal.
            launcher.write_text(
                "#!/bin/sh\n"
                f"/usr/bin/osascript -e 'tell application \"Terminal\" to do script \"{LIB}/apl {app['sub']}\"' "
                "-e 'tell application \"Terminal\" to activate'\n", encoding="utf-8")
        else:
            # نافذة رسومية: بتتفتح على طول، من غير نافذة Terminal حوالينها.
            launcher.write_text(
                "#!/bin/sh\n"
                f"exec \"{LIB}/apl\" {app['sub']} \"$@\"\n", encoding="utf-8")
        launcher.chmod(0o755)
        with open(bundle / "Contents" / "Info.plist", "wb") as handle:
            plistlib.dump({
                "CFBundleName": app["name"], "CFBundleDisplayName": app["name"],
                "CFBundleIdentifier": f"io.github.ammarbasha2011.apl.{app['id']}",
                "CFBundleVersion": clean_version, "CFBundleShortVersionString": clean_version.split("-")[0],
                "CFBundleExecutable": "launcher", "CFBundleIconFile": app["id"],
                "CFBundlePackageType": "APPL", "LSMinimumSystemVersion": "11.0",
                "NSHighResolutionCapable": True,
            }, handle)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"APL-{clean_version}-macos-{arch}.pkg"
    subprocess.run(["pkgbuild", "--root", str(root), "--identifier", "io.github.ammarbasha2011.apl",
                    "--version", clean_version.split("-")[0], "--install-location", "/", str(target)], check=True)
    print("wrote", target)
