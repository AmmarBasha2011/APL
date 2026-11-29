"""APL Terminal: a command-line terminal for the whole system, with Arabic that reads right.

Run it with `apl terminal` (or `عمار محطة`). Whatever you type runs in the system
shell (cmd on Windows, sh elsewhere), so `dir`, `ls`, `cd`, `python`, `git` and
`عمار شغل برنامج.apl` all work. Extras:

  = <كود APL>      run a line of APL code, e.g.  = اطبع 1 + 2
  برنامج.apl       a lone .apl file runs with APL
  cd, pwd, clear, history, help, exit   built in (Arabic names work too)
  Up / Down        history (kept in ~/.apl/terminal-history)
  Tab              completes commands and file names
  Ctrl+C           stops the running command, not the terminal

On a Windows console typed and printed Arabic is shaped and ordered for you
(see core/console_bidi.py). Elsewhere the terminal already does it.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from core.apps import common

BUILTINS = ["cd", "pwd", "clear", "cls", "history", "help", "exit", "quit", "خروج", "مساعدة", "مسح"]
HISTORY_FILE = Path(os.environ.get("APL_HOME") or (Path.home() / ".apl")) / "terminal-history"

HELP = """APL Terminal: أوامر النظام العادية + كود APL
  أي أمر         بيشتغل في الشل (dir, ls, python, git, عمار ...)
  = كود APL      شغّل سطر APL، مثال:  = اطبع 1 + 2
  ملف.apl        بيشغّل الملف بـ APL
  cd / pwd       المجلد الحالي      clear / مسح   مسح الشاشة
  history        الأوامر السابقة     exit / خروج   خروج
  Tab            إكمال أسماء الملفات والأوامر      Ctrl+C  إيقاف الأمر الجاري"""


class Session:
    """Where the terminal is: the current folder."""

    def __init__(self):
        self.cwd = os.getcwd()

    def cd(self, target):
        """Change folder. Returns an error message, or "" when it worked."""
        target = target.strip().strip('"') or str(Path.home())
        path = Path(os.path.expanduser(target))
        path = path if path.is_absolute() else Path(self.cwd) / path
        if path.is_dir():
            self.cwd = str(path.resolve())
            return ""
        return "المجلد مش موجود: %s" % target


def complete(text, cwd):
    """Candidates for the last word of `text` (commands first, then file names)."""
    head, _, word = text.rpartition(" ")
    folder_part, _, prefix = word.replace("\\", "/").rpartition("/")
    base = Path(os.path.expanduser(folder_part)) if folder_part else Path(".")
    base = base if base.is_absolute() else Path(cwd) / base
    found = []
    try:
        for entry in sorted(os.listdir(base)):
            if entry.lower().startswith(prefix.lower()):
                full = (folder_part + "/" if folder_part else "") + entry
                found.append(full + ("/" if (base / entry).is_dir() else ""))
    except OSError:
        # Unreadable directory: complete from what was listed before it.
        pass
    if not head:
        found = [b for b in BUILTINS if b.startswith(word)] + found
    return [(head + " " if head else "") + f for f in found]


def _prompt(cwd):
    home = str(Path.home())
    shown = "~" + cwd[len(home):] if cwd.startswith(home) else cwd
    return "%s %s " % (shown, ">" if sys.platform == "win32" else "$")


def _stream_needs_relay():
    """True when stdout is wrapped to fix Arabic: output must pass through us."""
    return hasattr(sys.stdout, "_inner")


def run_line(session, line):
    """Run one typed line. Returns False to leave the terminal."""
    stripped = line.strip()
    if not stripped:
        return True
    word = stripped.split()[0]
    if word.lower() in ("exit", "quit") or word == "خروج":
        return False
    if word.lower() in ("clear", "cls") or word == "مسح":
        sys.stdout.write("\033[2J\033[H" if sys.platform != "win32" else "")
        if sys.platform == "win32":
            os.system("cls")
        sys.stdout.flush()
        return True
    if word.lower() == "pwd":
        print(session.cwd)
        return True
    if word.lower() in ("help",) or word == "مساعدة":
        print(HELP)
        return True
    if word.lower() == "history":
        for number, entry in enumerate(_history_lines(), 1):
            print("%4d  %s" % (number, entry))
        return True
    if word.lower() == "cd":
        message = session.cd(stripped[2:].strip())
        if message:
            print(message)
        return True
    if stripped.startswith("="):
        _run_apl_code(session, stripped[1:].strip())
        return True
    if len(stripped.split()) == 1 and stripped.lower().endswith(".apl"):
        _run_shell(session, common.apl_command(), ["شغل", str(Path(session.cwd) / word)], direct=True)
        return True
    _run_shell(session, stripped)
    return True


def _run_apl_code(session, code):
    if not code:
        print("اكتب كود APL بعد العلامة =")
        return
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "line.apl"
        path.write_text(code + "\n", encoding="utf-8")
        _run_shell(session, common.apl_command(), ["شغل", str(path)], direct=True)


def _run_shell(session, command, extra=None, direct=False):
    relay = _stream_needs_relay()
    sys.stdout.flush()
    if direct:
        args, shell = list(command) + list(extra), False
    elif sys.platform == "win32":
        args, shell = "chcp 65001 >nul & " + command, True
    else:
        args, shell = command, True
    try:
        proc = subprocess.Popen(args, shell=shell, cwd=session.cwd, env=common.child_env(),
                                stdout=subprocess.PIPE if relay else None,
                                stderr=subprocess.STDOUT if relay else None)  # nosec B602
    except OSError as error:
        print("تعذر التشغيل: %s" % error)
        return
    try:
        if relay:
            import codecs
            decoder = codecs.getincrementaldecoder("utf-8")("replace")
            while True:
                chunk = proc.stdout.read1(4096)
                if not chunk:
                    break
                sys.stdout.write(decoder.decode(chunk))
                sys.stdout.flush()
        proc.wait()
    except KeyboardInterrupt:
        proc.kill()
        print("\n[اتوقف]")
        return
    if proc.returncode:
        print("[كود الخروج %s]" % proc.returncode)


def _history_lines():
    try:
        return [l.rstrip("\n") for l in HISTORY_FILE.read_text(encoding="utf-8").splitlines() if l.strip()]
    except OSError:
        return []


def _remember(line):
    if not line.strip():
        return
    try:
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        with HISTORY_FILE.open("a", encoding="utf-8") as handle:
            handle.write(line.replace("\n", " ") + "\n")
    except OSError:
        # History is a convenience; a read-only home must not break the shell.
        pass


def _setup_readline(session):
    """History and Tab on Linux/macOS. (Windows uses console_bidi.read_line.)"""
    try:
        import readline
    except ImportError:
        return
    for entry in _history_lines()[-500:]:
        readline.add_history(entry)
    matches = []

    def completer(text, state):
        nonlocal matches
        if state == 0:
            matches = complete(readline.get_line_buffer(), session.cwd)
            matches = [m.rsplit(" ", 1)[-1] if " " in m and not m.endswith(" ") else m for m in matches]
        return matches[state] if state < len(matches) else None
    readline.set_completer(completer)
    readline.set_completer_delims(" \t\n")
    readline.parse_and_bind("tab: complete")


def run(argv):
    session = Session()
    # Arabic on a Windows console is shaped by console_bidi: Tab uses this hook.
    try:
        from core import console_bidi
        console_bidi.COMPLETER = lambda text: complete(text, session.cwd)
    except ImportError:
        # No bidi console layer installed: completion works without it.
        pass
    interactive = sys.stdin.isatty()
    if interactive:
        _setup_readline(session)
        print("APL Terminal: أوامر النظام وكود APL.  help للمساعدة، exit للخروج.")
    while True:
        try:
            line = input(_prompt(session.cwd) if interactive else "")
        except EOFError:
            break
        except KeyboardInterrupt:
            print()
            continue
        if not interactive:
            print(_prompt(session.cwd) + line)
        if not line.strip():
            continue
        _remember(line)
        try:
            if not run_line(session, line):
                break
        except KeyboardInterrupt:
            print("\n[اتوقف]")
    return 0
