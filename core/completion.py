"""إكمال صدفة: سكربتات إكمال لأوامر عمار في bash وzsh وfish وPowerShell.

الإكمال اللي جوه الطرفية التفاعلية (readline) بيساعد اللي جوه عمار. ده بيساعد
اللي بيكتب `عمار` في صدفته العادية: بيطلّع سكربت الصدفة بتاعته، وبيتركّب
بالطريقة اللي كل صدفة بتفهمها.

الأوامر بتتولّد من نفس الجدول اللي المساعدة بتتولّد منه (`core.cli.ALIASES`)،
فأمر جديد بيظهر في الإكمال لوحده من غير ما حد يفتكر يضيفه.

السكربتات بتكمّل: أسماء الأوامر، وأوامر `عمار مكتبة` و`عمار مشروع` الفرعية،
وملفات `.apl` في الأمر اللي بياخد ملف.
"""
from __future__ import annotations

import sys
from pathlib import Path

SHELLS = ("bash", "zsh", "fish", "powershell")

#: أوامر فرعية بتتكمّل بعد `عمار مكتبة`.
LIBRARY_WORDS = ("تحميل", "قائمة", "بحث", "حذف", "قفل", "استعادة", "تحقق", "جرّب",
                 "جودة", "ناقص", "ثغرات", "ولّد")

#: أوامر فرعية بتتكمّل بعد `عمار مشروع`.
PROJECT_WORDS = ("جديد", "من-وصف", "تشغيل", "بيئة", "ci", "قفل", "استعادة")

#: أوامر بتاخد ملف APL بعدها.
FILE_WORDS = ("شغل", "فحص", "ترجمة", "بناء", "شارك", "ويب")

HELP = """عمار إكمال <صدفة> [--خرج ملف] — سكربت إكمال لأوامر عمار

  عمار إكمال bash                اطبعه، أو اكتبه في ملف بـ--خرج
  عمار إكمال zsh
  عمار إكمال fish
  عمار إكمال powershell
  --خرج ملف                     اكتب السكربت في ملف بدل الطباعة

التركيب:
  bash        سطر واحد في ~/.bashrc:  source <(عمار إكمال bash)
  zsh         اكتب الملف في مجلد _عمار في fpath، أو: source <(عمار إكمال zsh)
  fish        عمار إكمال fish --خرج ~/.config/fish/completions/عمار.fish
  powershell  عمار إكمال powershell --خرج $HOME\\apl-completion.ps1 وبعدها . الملف

الأوامر بتتولّد من نفس جدول المساعدة، فأي أمر جديد بيظهر هنا لوحده.
"""


def commands():
    """أسماء الأوامر اللي تتكمّل: كل الأسماء العربية والإنجليزية في الجدول."""
    from core.cli import ALIASES
    names = set(ALIASES)
    names.update(ALIASES.values())
    return sorted(names)


def bash_script():
    words = " ".join(commands())
    library = " ".join(LIBRARY_WORDS)
    project = " ".join(PROJECT_WORDS)
    files = " ".join(FILE_WORDS)
    return f'''# إكمال أوامر عمار — bash. التركيب: source <(عمار إكمال bash)
_apl_complete() {{
    local cur prev
    cur="${{COMP_WORDS[COMP_CWORD]}}"
    prev="${{COMP_WORDS[COMP_CWORD-1]}}"
    if [ "$COMP_CWORD" -eq 1 ]; then
        COMPREPLY=( $(compgen -W "{words}" -- "$cur") )
        return 0
    fi
    case "$prev" in
        مكتبة) COMPREPLY=( $(compgen -W "{library}" -- "$cur") ) ;;
        مشروع) COMPREPLY=( $(compgen -W "{project}" -- "$cur") ) ;;
        {"|".join(FILE_WORDS)}) COMPREPLY=( $(compgen -f -X '!*.apl' -- "$cur") ) ;;
        *) COMPREPLY=( $(compgen -f -- "$cur") ) ;;
    esac
    return 0
}}
complete -F _apl_complete عمار
'''


def zsh_script():
    words = " ".join(commands())
    library = " ".join(LIBRARY_WORDS)
    project = " ".join(PROJECT_WORDS)
    return f'''#compdef عمار
# إكمال أوامر عمار — zsh. التركيب: source <(عمار إكمال zsh)
_عمار() {{
    local -a commands library project
    commands=({words})
    library=({library})
    project=({project})
    if (( CURRENT == 2 )); then
        _describe 'أوامر عمار' commands
        return
    fi
    case $words[2] in
        مكتبة) _describe 'أوامر المكتبة' library ;;
        مشروع) _describe 'أوامر المشروع' project ;;
        *) _files -g '*.apl' ;;
    esac
}}
_عمار "$@"
'''


def fish_script():
    lines = ["# إكمال أوامر عمار — fish",
             "# التركيب: عمار إكمال fish --خرج ~/.config/fish/completions/عمار.fish"]
    for word in commands():
        lines.append(f"complete -c عمار -n '__fish_use_subcommand' -a '{word}'")
    for word in LIBRARY_WORDS:
        lines.append("complete -c عمار -n '__fish_seen_subcommand_from مكتبة' "
                     f"-a '{word}'")
    for word in PROJECT_WORDS:
        lines.append("complete -c عمار -n '__fish_seen_subcommand_from مشروع' "
                     f"-a '{word}'")
    for word in FILE_WORDS:
        lines.append(f"complete -c عمار -n '__fish_seen_subcommand_from {word}' -F")
    return "\n".join(lines) + "\n"


def powershell_script():
    words = "', '".join(commands())
    library = "', '".join(LIBRARY_WORDS)
    project = "', '".join(PROJECT_WORDS)
    return f'''# إكمال أوامر عمار — PowerShell
# التركيب: . $HOME\\apl-completion.ps1
$AplCommands = @('{words}')
$AplLibrary = @('{library}')
$AplProject = @('{project}')
Register-ArgumentCompleter -Native -CommandName عمار -ScriptBlock {{
    param($wordToComplete, $commandAst, $cursorPosition)
    $elements = $commandAst.CommandElements
    $candidates = $AplCommands
    if ($elements.Count -ge 2) {{
        switch ($elements[1].Value) {{
            'مكتبة' {{ $candidates = $AplLibrary }}
            'مشروع' {{ $candidates = $AplProject }}
        }}
    }}
    $candidates | Where-Object {{ $_ -like "$wordToComplete*" }} | ForEach-Object {{
        [System.Management.Automation.CompletionResult]::new($_, $_, 'ParameterValue', $_)
    }}
}}
'''


SCRIPTS = {"bash": bash_script, "zsh": zsh_script, "fish": fish_script,
           "powershell": powershell_script}


def script(shell):
    """سكربت الإكمال للصدفة دي، أو None لو مش معروفة."""
    maker = SCRIPTS.get(str(shell).lower())
    return maker() if maker else None


def main(argv):
    args = list(argv)
    if any(item in ("-h", "--help", "مساعدة") for item in args):
        print(HELP)
        return 0
    out_path = None
    for flag in ("--خرج", "--out"):
        if flag in args:
            at = args.index(flag)
            if at + 1 >= len(args):
                print(f"حدد المسار بعد {flag}.", file=sys.stderr)
                return 2
            out_path = args[at + 1]
            del args[at:at + 2]
    plain = [item for item in args if not item.startswith("-")]
    if not plain:
        print(HELP)
        return 2
    shell = plain[0].lower()
    text = script(shell)
    if text is None:
        print(f"صدفة مش معروفة: {plain[0]}. المتاح: " + "، ".join(SHELLS), file=sys.stderr)
        return 2
    if out_path:
        path = Path(out_path).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"اتكتب سكربت {shell} في: {path}")
        return 0
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
