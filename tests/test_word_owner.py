"""مين بيوفّر الكلمة فعلًا لما أكتر من مكتبة مسطبة تعرّفها.

Usage:  python tests/test_word_owner.py
"""
import os, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"): _s.reconfigure(encoding="utf-8", errors="replace")
from core import library_words  # noqa: E402
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "\n" + str(detail)[:700]))
    if not ok:
        FAILS.append(name)


def clean(text):
    for mark in "\u202a\u202b\u202c\u202d\u202e":
        text = text.replace(mark, "")
    return text


def library(folder, name, target, extra_word=""):
    folder.mkdir(parents=True)
    (folder / "apl-library.json").write_text(
        '{"name":"%s","version":"1.0.0","title":"مكتبة %s","entry":"%s_funcs.py",'
        '"license":"MIT","requires":[]}' % (name, name, name), encoding="utf-8")
    words = '{"أجزاء": "%s"' % target
    if extra_word:
        words += ', "%s": "%s"' % (extra_word, target)
    words += "}"
    (folder / ("%s_funcs.py" % name)).write_text(
        "import re\n"
        "%s_FUNCS = %s\n"
        '%s_PATTERN = r"(أجزاء%s)"\n'
        "def %s_substitute(text):\n"
        "    return re.sub(%s_PATTERN, lambda m: %s_FUNCS.get(m.group(1), m.group(0)), text)\n"
        % (name.upper(), words, name.upper(), ("|" + extra_word) if extra_word else "",
           name, name.upper(), name.upper()), encoding="utf-8")


base = Path(tempfile.mkdtemp(prefix="apl-owner-"))
home = base / "home"
env = {**os.environ, "APL_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home),
       "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
env.pop("APL_LIBRARIES", None)
word = "أجزاء"
check("the word is in the published map", library_words.library_for(word) == "celery",
      library_words.library_for(word))

# مكتبتين مسطبتين بيعرّفوا نفس الكلمة، وواحدة فيهم بتعرّف كلمة مش في الخريطة.
library(base / "apl-celery", "celery", "celery.chunks", extra_word="كلمة_اختبار_فريدة")
library(base / "apl-tabulate", "tabulate", "tabulate.tabulate")
for name in ("celery", "tabulate"):
    subprocess.run([sys.executable, str(ROOT / "apl.py"), "مكتبة", "تحميل",
                    str(base / ("apl-" + name))], capture_output=True, text=True,
                   encoding="utf-8", env=env, timeout=100)

os.environ.update({"APL_HOME": str(home), "HOME": str(home), "USERPROFILE": str(home)})
from core import wordowner  # noqa: E402
from core.libraries import registry  # noqa: E402
registry.refresh()

found = wordowner.owners(word)
check("both installed libraries are found", [o["library"] for o in found] == ["celery", "tabulate"], found)
check("each owner carries its python target",
      [o["target"] for o in found] == ["celery.chunks", "tabulate.tabulate"], found)
check("the winner is the first applied",
      wordowner.winner(word)["library"] == found[0]["library"], wordowner.winner(word))

# الادعاء الحقيقي: اللي بيشتغل فعلًا هو أول واحد في الترتيب.
substituted = registry.substitute_all("اطبع(أجزاء)\n", set())
check("substitution really uses the winner's target", found[0]["target"] in substituted, substituted)
check("the other library's target never runs", found[1]["target"] not in substituted, substituted)

# أمر `عمار كلمة`
done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "كلمة", word],
                      capture_output=True, text=True, encoding="utf-8", env=env, timeout=100)
text = clean(done.stdout + done.stderr)
check("it names both libraries", "celery" in text and "tabulate" in text, text)
check("it says which one actually runs", "اللي بيشتغل فعلًا" in text, text)
check("it gives the full name for the other library", "tabulate.tabulate" in text, text)
check("it says how to reach the other one", "للوصول لمكتبة tabulate" in text, text)
check("it still explains the word itself", "CELERY_FUNCS" in text, text)

# كلمة مكتبة واحدة: مفيش سطور تعارض.
done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "كلمة", "أسقط"],
                      capture_output=True, text=True, encoding="utf-8", env=env, timeout=100)
text = clean(done.stdout + done.stderr)
check("a single-owner word gets no collision lines", "الكلمة دي موجودة في" not in text, text)

# كلمة مش في الخريطة المنشورة، بس مكتبة مسطبة بتعرّفها.
done = subprocess.run([sys.executable, str(ROOT / "apl.py"), "كلمة", "كلمة_اختبار_فريدة"],
                      capture_output=True, text=True, encoding="utf-8", env=env, timeout=100)
text = clean(done.stdout + done.stderr)
check("an unmapped word an installed library defines is still explained",
      "مش في خريطة المكتبات المنشورة" in text and "celery" in text, text)

if FAILS:
    print("\nFAILED: " + ", ".join(FAILS))
    raise SystemExit(1)
print("\nALL PASS")
