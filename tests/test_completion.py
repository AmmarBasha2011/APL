"""إكمال الصدفة: السكربت بيتولّد، وبيتركّب فعلاً في bash، وبيكمّل أسماء الأوامر.

الفحص الحقيقي مش "الملف فيه الكلمة": بنحمّل سكربت bash في صدفة، بنحط سطر
الأمر اللي المستخدم بيكتبه، وبنشوف اللي الإكمال بيرجّعه. باقي الصدف (zsh،
fish، PowerShell) بيتأكد إن سكربتاتها بتتولّد وبتحتوي طريقة التركيب الصحيحة
بتاعتها، لأن تشغيل الصدف دي مش مضمون على كل سيرفر.

Usage:  python tests/test_completion.py
"""
from __future__ import annotations

import io
import os
import shutil
import subprocess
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


def main():
    from core import completion
    from core.cli import ALIASES

    # --- the scripts are generated from the command table ---------------
    names = completion.commands()
    check("the completion list comes from the help table",
          "شغل" in names and "run" in names and "مكتبة" in names, str(names[:10]))
    check("every top-level command appears", set(ALIASES) <= set(names),
          str(sorted(set(ALIASES) - set(names))[:5]))

    for shell in completion.SHELLS:
        text = completion.script(shell)
        check(f"{shell} script is generated", bool(text and text.strip()), str(text)[:200])
        check(f"{shell} script completes a real command", "شغل" in (text or ""), (text or "")[:200])

    check("an unknown shell is refused", completion.script("tcsh") is None)
    err = io.StringIO()
    with redirect_stdout(io.StringIO()), redirect_stderr(err):
        code = completion.main(["tcsh"])
    check("the refusal names the shells that work",
          code == 2 and "bash" in clean_text(err.getvalue()), err.getvalue())

    # --- writing it to a file -------------------------------------------
    work = Path(tempfile.mkdtemp(prefix="apl-completion-"))
    target = work / "apl.bash"
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        code = completion.main(["bash", "--خرج", str(target)])
    check("--خرج writes the script to a file",
          code == 0 and target.is_file() and "complete" in target.read_text(encoding="utf-8"),
          clean_text(out.getvalue()))

    # --- bash: source it and ask for completions ------------------------
    bash = shutil.which("bash")
    if bash:
        script = work / "apl.bash"
        script.write_text(completion.script("bash"), encoding="utf-8")
        probe = work / "probe.sh"
        probe.write_text(
            'source "' + str(script) + '"\n'
            'COMP_WORDS=(عمار مق)\nCOMP_CWORD=1\n_apl_complete\n'
            'printf "TOP:%s\\n" "${COMPREPLY[@]}"\n'
            'COMP_WORDS=(عمار مكتبة ت)\nCOMP_CWORD=2\n_apl_complete\n'
            'printf "LIB:%s\\n" "${COMPREPLY[@]}"\n',
            encoding="utf-8")
        result = subprocess.run([bash, str(probe)], capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=60)
        output = clean_text(result.stdout or "")
        check("bash sources the script without errors", result.returncode == 0,
              clean_text(result.stderr or "")[-400:])
        top = [line[4:] for line in output.splitlines() if line.startswith("TOP:")]
        check("bash completes a top-level command by prefix",
              bool(top) and all(item.startswith("مق") for item in top), output[:400])
        library = [line[4:] for line in output.splitlines() if line.startswith("LIB:")]
        check("bash completes a مكتبة sub-command by prefix",
              bool(library) and all(item.startswith("ت") for item in library), output[:400])
    else:
        check("bash is available for the real completion check", False, "no bash on PATH")

    # --- zsh and PowerShell carry their own registration ----------------
    zsh = completion.script("zsh")
    check("zsh script starts with the compdef line", zsh.startswith("#compdef عمار"), zsh[:80])
    powershell = completion.script("powershell")
    check("PowerShell registers a native argument completer",
          "Register-ArgumentCompleter" in powershell and "-CommandName عمار" in powershell,
          powershell[:200])
    fish = completion.script("fish")
    check("fish uses complete -c", "complete -c عمار" in fish, fish[:200])
    check("fish completes file arguments for شغل",
          "-n '__fish_seen_subcommand_from شغل' -F" in fish, fish[-300:])

    print()
    print(f"{len(CHECKS) - len(FAILURES)}/{len(CHECKS)} completion checks passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
