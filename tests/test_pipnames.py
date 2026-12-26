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


# A dotted name whose first segment is not an import name we know is a real pip package with a dot
# in its name, not a submodule path: every one of the 88 distinct dotted requirement names in the
# catalog exists on PyPI as written (26 Dec). Shortening them produced oslo, Mastodon, jaraco,
# minchin, nr, quickchart, diffpy and amara3 - none of which exist, so pip found no solution and the
# library never installed.
check("a dotted name with an unknown head is kept whole",
      pip_requirements(["textual", "textual.app", "textual.css.query", "textual.widget"]),
      ["textual", "textual.app", "textual.css.query", "textual.widget"])
check("import names map to pip names",
      pip_requirements(["PIL", "PIL.Image", "yaml", "cv2.misc", "Crypto.Cipher"]),
      ["pillow", "PyYAML", "opencv-python", "pycryptodome"])
check("the standard library is dropped", pip_requirements(["os", "email.charset", "http.server", "io", "json"]), [])
# A submodule path of a real package (numpy.char) is kept whole here and resolved by the installer,
# which tries the full name first and falls back to the head only when pip says it does not exist
# (core/cli.py _install_with_head_fallback, loud on every fallback). The string cannot tell
# numpy.char from oslo.context, so the mapping does not guess; pip decides.
check("a version pin survives",
      pip_requirements(["numpy>=1.20", "numpy.char"]), ["numpy>=1.20", "numpy.char"])
check("google namespace packages", pip_requirements(["google.api_core.future", "google.auth.crypt"]),
      ["google-api-core", "google-auth"])
check("a dotted name with an unknown head is kept whole, again",
      pip_requirements(["sphinx.addnodes", "sphinx.application"]),
      ["sphinx.addnodes", "sphinx.application"])
# The pair that has to fail on the old rule and pass on the new one, in both directions.
check("direction 1: a known head is still mapped", pip_requirements(["PIL.Image"]), ["pillow"])
check("direction 2: an unknown head is left whole", pip_requirements(["oslo.context"]), ["oslo.context"])
check("dotted names that are real pip packages are kept",
      pip_requirements(["ruamel.yaml", "discord.py", "ruamel.yaml.cmdline"]),
      ["ruamel.yaml", "discord.py", "ruamel.yaml.cmdline"])
check("a pinned dotted pip package keeps its pin",
      pip_requirements(["ruamel.yaml>=0.18"]), ["ruamel.yaml>=0.18"])
check("dotted names of newer catalog libraries are kept",
      pip_requirements(["stomp.py", "svg.path", "oslo.utils", "oslo.config", "oslo.serialization"]),
      ["stomp.py", "svg.path", "oslo.utils", "oslo.config", "oslo.serialization"])
sys.exit(1 if failures else 0)
