"""A library's `requires` must become real pip packages, not submodules.

Usage:  python tests/test_pipnames.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.pipnames import pip_requirements

failures = 0


def check(name, got, want):
    global failures
    ok = got == want
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"  got {got!r}"))
    failures += 0 if ok else 1


check("submodules collapse to the package",
      pip_requirements(["textual", "textual.app", "textual.css.query", "textual.widget"]), ["textual"])
check("import names map to pip names",
      pip_requirements(["PIL", "PIL.Image", "yaml", "cv2.misc", "Crypto.Cipher"]),
      ["pillow", "PyYAML", "opencv-python", "pycryptodome"])
check("the standard library is dropped", pip_requirements(["os", "email.charset", "http.server", "io", "json"]), [])
check("a version pin survives", pip_requirements(["numpy>=1.20", "numpy.char"]), ["numpy>=1.20"])
check("google namespace packages", pip_requirements(["google.api_core.future", "google.auth.crypt"]),
      ["google-api-core", "google-auth"])
check("a package that is only a submodule path", pip_requirements(["sphinx.addnodes", "sphinx.application"]), ["sphinx"])
check("dotted names that are real pip packages are kept",
      pip_requirements(["ruamel.yaml", "discord.py", "ruamel.yaml.cmdline"]),
      ["ruamel.yaml", "discord.py", "ruamel.yaml.cmdline"])
check("a pinned dotted pip package keeps its pin",
      pip_requirements(["ruamel.yaml>=0.18"]), ["ruamel.yaml>=0.18"])
check("dotted names of newer catalog libraries are kept",
      pip_requirements(["stomp.py", "svg.path", "oslo.utils", "oslo.config", "oslo.serialization"]),
      ["stomp.py", "svg.path", "oslo.utils", "oslo.config", "oslo.serialization"])
sys.exit(1 if failures else 0)
