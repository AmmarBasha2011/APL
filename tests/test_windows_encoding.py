"""كل أداة بتطبع عربي لازم تشتغل على كونسول ويندوز بترميز cp1252.

ويندوز بيدي الأنابيب والملفات ترميز cp1252 (اللغة الافتراضية للجهاز)، وأي طباعة
عربي عليه بترمي UnicodeEncodeError وتوقف الأداة. ده اللي وقّف بناء alpha.27 على
ويندوز في الخطوة التاسعة بعد ما الفهرس اتبنى: build_word_index.py كان بيطبع
ملخّص عربي من غير ما يظبط ترميز خرجه، والبناء كله فشل على رسالة.

الفحص هنا بيشغّل الأدوات نفسها على cp1252، بيقرا اللي كتبته على الخرج كـUTF-8،
وبيدوّر على الكلمة العربية اللي المفروض تطبعها. الخروج بكود 0 لوحده مش دليل:
أداة بطلت تطبع عربي، أو وصلت لفرع مساعدة وخرجت، بترجع 0 ومكنتش هتثبت حاجة.

Usage:  python tests/test_windows_encoding.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from support import utf8_streams  # noqa: E402

utf8_streams()

FAILURES = []
CHECKS = []


def check(name, condition, detail=""):
    CHECKS.append(name)
    if condition:
        print("PASS  " + name)
    else:
        FAILURES.append(name)
        print("FAIL  " + name + ("\n" + detail if detail else ""))


def cp1252_env():
    """بيئة ويندوز بترميز cp1252: من غير PYTHONUTF8، لأنه بيخفي العيب."""
    env = {key: value for key, value in os.environ.items()
           if key not in ("PYTHONUTF8", "PYTHONIOENCODING", "PYTHONUTF8".lower())}
    env["PYTHONIOENCODING"] = "cp1252"
    return env


def run(argv, cwd, expect_code, token, name, extra_env=None, stdin_text=None):
    """بيشغّل الأداة على cp1252 ويقرا اللي كتبته كـUTF-8."""
    env = cp1252_env()
    if extra_env:
        env.update(extra_env)
    done = subprocess.run(argv, cwd=str(cwd), capture_output=True, env=env,
                          timeout=600,
                          input=(stdin_text.encode("utf-8") if stdin_text is not None else None))
    printed = (done.stdout or b"").decode("utf-8", "replace")
    errors = (done.stderr or b"").decode("utf-8", "replace")
    check(name,
          done.returncode == expect_code and token in printed,
          "rc=%s (متوقع %s)\n--- stdout ---\n%s\n--- stderr ---\n%s"
          % (done.returncode, expect_code, printed[-800:], errors[-800:]))
    return printed


def word_index_case(work):
    """الفهرس: الملخّص العربي اللي طبعه أوقف بناء alpha.27."""
    catalog = work / "catalog.json"
    catalog.write_text(json.dumps([{"name": "csv", "repo": "AmmarBasha2011/apl-csv",
                                    "title": "مكتبة CSV"}], ensure_ascii=False),
                       encoding="utf-8")
    return ([sys.executable, str(ROOT / "tools" / "build_word_index.py"),
             "--out", str(work / "index"), "--cache", str(work / "cache"),
             "--catalog", str(catalog), "--offline"], work)


def build_program_case(work):
    """بناء برنامج: رسالة الاستخدام عربي."""
    return ([sys.executable, str(ROOT / "tools" / "build_program.py")], work)


def prepublish_case(work):
    """فحص ما قبل النشر: رسالة الاستخدام عربي."""
    return ([sys.executable, str(ROOT / "tools" / "prepublish_check.py")], work)


def build_health_case(work):
    """تقرير صحة المكتبات: بيكتب عربي في الآخر."""
    return ([sys.executable, str(ROOT / "tools" / "build_health.py"),
             "--out", str(work / "health.json")], work)


def release_notes_case(work):
    """ملاحظات الإصدار: بتتكتب من تاريخ git، وعنوانها عربي."""
    repo = work / "repo"
    repo.mkdir()

    def git(*args):
        return subprocess.run(["git", *args], cwd=str(repo), capture_output=True,
                              text=True, encoding="utf-8")

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    git("commit", "-q", "--allow-empty", "-m", "Language: أول ميزة (#5)")
    git("tag", "v0")
    git("commit", "-q", "--allow-empty", "-m", "feat(sort): ترتيب عربي (#652)")
    git("tag", "v1")
    return ([sys.executable, str(ROOT / "tools" / "release_notes.py"), "v1", "v0"], repo)


def perf_gate_case(work):
    """بوابة الأداء: أول سطر عربي بتطبعه قبل ما تقيس، وآخر ملخّص عربي بعدها.

    عشان تشتغل بسرعة، الـrepo المؤقت فيه apl.py بيرجّع قياس واحد ثابت،
    والأساس بيشاور على كوميت الـrepo نفسه — فالبوابة بتعمل شغلها الحقيقي
    (worktree، جولات، نسبة، حد) من غير ما تقيس لغة كاملة.

    الـrepo ده مقصود إنه من غير remote: الحالة دي بتثبّت مسار البدائل في
    الأداة (merge-base مع فرع، وإلا الكوميت اللي قبل HEAD). البوابة لازم
    تقول استخدمت أنهي أساس، والحالة بتتأكد من الاسم ده في المخرجات.
    """
    repo = work / "repo"
    (repo / "data").mkdir(parents=True)
    (repo / "apl.py").write_text(
        "import json\n"
        "print(json.dumps({'tests': [{'id': 'x', 'ok': True, 'ratio': 1.0}]}))\n",
        encoding="utf-8")

    def git(*args):
        return subprocess.run(["git", *args], cwd=str(repo), capture_output=True,
                              text=True, encoding="utf-8")

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    sha = git("rev-parse", "HEAD").stdout.strip()
    (repo / "data" / "bench-baseline-ci.json").write_text(json.dumps({"_commit": sha}),
                                                         encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", "baseline")
    return ([sys.executable, str(ROOT / "tools" / "perf_gate.py")], repo)


def perf_gate_nogit_case(work):
    """بوابة الأداء في مجلد مش مستودع git: بتقول "الأساس مش معروف" وبتنجح.

    ده مش تفصيلة نظرية: البوابة بتشتغل في نسخ git مختلفة الحالة، وأداة بتقع
    لما الحالة غريبة هي نفس عيب السويت اللي بيعلّق من غير stdin. غياب أساس
    للمقارنة حالة في الـharness، مش حكم على الكود، فمش بيكسر البناء.
    """
    plain = work / "plain"
    plain.mkdir(parents=True)
    return ([sys.executable, str(ROOT / "tools" / "perf_gate.py")], plain)


def build_doc_facts_case(work):
    """أرقام التوثيق: الأداة بتحسب الأرقام من الكتالوج وبتصلّح اللي بين العلامتين.

    الأداة بتشتغل على مستودعها هي (ROOT = أبو مجلد tools) وبتكتب في README
    نفسه، فالحالة بتحط نسخة منها في مستودع مؤقت وتشغّلها هناك. المدخل رقم قديم
    في التوثيق، فالفحص بيرجّع 1 وبيطبع سطر عربي — والسطر ده هو اللي كان بيوقف
    على cp1252.
    """
    repo = work / "repo"
    (repo / "tools").mkdir(parents=True)
    (repo / "data").mkdir()
    (repo / "editors" / "lsp").mkdir(parents=True)
    shutil.copy(ROOT / "tools" / "build_doc_facts.py", repo / "tools" / "build_doc_facts.py")
    (repo / "data" / "libraries.json").write_text(json.dumps(
        [{"name": "csv", "repo": "AmmarBasha2011/apl-csv", "title": "مكتبة CSV"},
         {"name": "sort", "repo": "someone/apl-sort", "title": "مكتبة الترتيب"}],
        ensure_ascii=False), encoding="utf-8")
    stale = "المكتبات: <!--عدد_المكتبات-->6948<!--/عدد_المكتبات-->\n"
    for rel in ("README.md", "APL-for-AI-agents.md", "editors/lsp/README.md"):
        (repo / rel).write_text(stale, encoding="utf-8")
    return ([sys.executable, str(repo / "tools" / "build_doc_facts.py"), "--check"], repo)


def check_libraries_case(work):
    """فحص المكتبات: بيطبع ملخّص عربي وآخر سطر «الملفات سليمة».

    الأداة بتقرا كلمات اللغة من core/ وبتجرّب transpiler حقيقي على كلمة مكتبة مش
    مسطبة، فالحالة بتنسخ core/ وapl.py معاها في مستودع مؤقت وتحط كتالوج صغير
    بكلمة واحدة. --base على نفس الكتالوج معناه مفيش أسماء جديدة، فالفحص بيعدّي
    ويوصل للسطر الأخير — واللي هو اللي بيوقف على cp1252.
    """
    repo = work / "repo"
    (repo / "tools").mkdir(parents=True)
    (repo / "data").mkdir()
    shutil.copy(ROOT / "tools" / "check_libraries.py", repo / "tools" / "check_libraries.py")
    shutil.copy(ROOT / "apl.py", repo / "apl.py")
    shutil.copytree(ROOT / "core", repo / "core",
                    ignore=shutil.ignore_patterns("__pycache__"))
    catalog = [{"name": "csv", "repo": "AmmarBasha2011/apl-csv", "title": "مكتبة CSV"}]
    (repo / "data" / "libraries.json").write_text(json.dumps(catalog, ensure_ascii=False),
                                                 encoding="utf-8")
    (repo / "data" / "library_words.json").write_text(
        json.dumps({"جدول_csv": "csv"}, ensure_ascii=False), encoding="utf-8")
    (repo / "data" / "library_word_sources.json").write_text(
        json.dumps({"جدول_csv": "csv"}, ensure_ascii=False), encoding="utf-8")
    return ([sys.executable, str(repo / "tools" / "check_libraries.py"),
             "--base", "data/libraries.json"], repo)


def library_pages_case(work):
    """صفحات المكتبات: بتكتب صفحة لكل مكتبة وبتطبع «كتبت N صفحة» في الآخر."""
    catalog = work / "catalog.json"
    catalog.write_text(json.dumps(
        [{"name": "csv", "repo": "AmmarBasha2011/apl-csv", "title": "مكتبة CSV"},
         {"name": "sort", "repo": "AmmarBasha2011/apl-sort", "title": "مكتبة الترتيب"}],
        ensure_ascii=False), encoding="utf-8")
    words = work / "words"
    words.mkdir()
    (words / "csv.txt").write_text("جدول_csv\nاقرا_csv\n", encoding="utf-8")
    (words / "sort.txt").write_text("رتب\n", encoding="utf-8")
    return ([sys.executable, str(ROOT / "tools" / "build_library_pages.py"),
             "--catalog", str(catalog), "--words", str(words), "--out", str(work / "out")], work)


def perf_gate_twice_case(work):
    """بوابتين في نفس الوقت: كل تشغيل بيعمل مسار الـworktree بتاعه.

    الأداة كانت بتستخدم مسار ثابت (gettempdir/perf-baseline)، والإزالة بتتنفّذ
    جوه الريبو اللي شغّل الأداة، فلو الجهاز فيه worktree مسجّل لريبو تاني
    الإضافة بتقع بـ"already exists" — وتشغيلين مع بعض بيتخانقوا على نفس المسار.
    الحالة دي بتشغّل نسختين في نفس اللحظة وتستنى الاتنين.
    """
    def repo_at(index):
        repo = work / f"repo{index}"
        (repo / "data").mkdir(parents=True)
        (repo / "apl.py").write_text(
            "import json\n"
            "print(json.dumps({'tests': [{'id': 'x', 'ok': True, 'ratio': 1.0}]}))\n",
            encoding="utf-8")

        def git(*args):
            return subprocess.run(["git", *args], cwd=str(repo), capture_output=True,
                                  text=True, encoding="utf-8")

        git("init", "-q")
        git("config", "user.email", "t@example.com")
        git("config", "user.name", "t")
        git("add", "-A")
        git("commit", "-q", "-m", "base")
        sha = git("rev-parse", "HEAD").stdout.strip()
        (repo / "data" / "bench-baseline-ci.json").write_text(
            json.dumps({"_commit": sha}), encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "baseline")
        return repo

    def self_check():
        repos = [repo_at(1), repo_at(2)]
        procs = [subprocess.Popen([sys.executable, str(ROOT / "tools" / "perf_gate.py")],
                                  cwd=str(repo), stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, env=cp1252_env())
                 for repo in repos]
        results = []
        for proc in procs:
            out, err = proc.communicate(timeout=600)
            results.append((proc.returncode, out.decode("utf-8", "replace"),
                            err.decode("utf-8", "replace")))
        bad = [(code, out[-300:], err[-300:]) for code, out, err in results
               if code != 0 or "بوابة الأداء" not in out]
        check("بوابتا أداء في نفس الوقت على cp1252", not bad, repr(bad))

    return self_check


def search_page_case(work):
    """صفحة البحث: بتاخد الفهرس وبتطبع «كتبت .../index.html (N مكتبة، N مجموعة)»."""
    index = work / "index"
    index.mkdir()
    (index / "meta.json").write_text(json.dumps(
        {"libs": [{"n": "csv", "t": "CSV", "w": 2}],
         "shards": {"ا": "shard-0627.json"}, "segments": 1, "unreadable": []},
        ensure_ascii=False), encoding="utf-8")
    (index / "shard-0627.json").write_text(json.dumps({"جدول_csv": ["csv"]}, ensure_ascii=False),
                                           encoding="utf-8")
    return ([sys.executable, str(ROOT / "tools" / "build_search_page.py"),
             "--index", str(index), "--out", str(work / "site")], work)


def word_pages_case(work):
    """صفحات الكلمات: بتكتب صفحة لكل كلمة وبتطبع «word: N كلمة، N صفحة» في الآخر.

    الصفحات بتتولّد من جداول المترجم نفسه، فالحالة مش محتاجة شبكة ولا كتالوج:
    بتشغّل الأداة على مجلد فاضي وبتستنى السطر العربي الأخير.
    """
    return ([sys.executable, str(ROOT / "tools" / "build_word_pages.py"),
             "--out", str(work / "word")], work)


def pages_site_case(work):
    """موقع الصفحات: بيبني البحث والكلمات والمكتبات والصحة في مرة، وملخصه عربي.

    الأداة دي بتستدعي الأربع مولّدات وبعدها بتطبع سطر عربي واحد فيه عدد
    المكتبات والصفحات. الكلمات بتتقري من كاش محلي (--offline) عشان الحالة
    تفضل من غير شبكة، والكتالوج مكتبتين بس.
    """
    catalog = work / "catalog.json"
    catalog.write_text(json.dumps(
        [{"name": "csv", "repo": "AmmarBasha2011/apl-csv", "title": "مكتبة CSV"},
         {"name": "sort", "repo": "AmmarBasha2011/apl-sort", "title": "مكتبة الترتيب"}],
        ensure_ascii=False), encoding="utf-8")
    words = work / "words"
    words.mkdir()
    (words / "csv.txt").write_text("جدول_csv\nاقرا_csv\n", encoding="utf-8")
    (words / "sort.txt").write_text("رتب\n", encoding="utf-8")
    return ([sys.executable, str(ROOT / "tools" / "build_pages_site.py"),
             "--out", str(work / "site"), "--catalog", str(catalog),
             "--offline", "--cache", str(words)], work)


def manifests_case(work):
    """ملفات مديري الحزم: بتولّد winget وHomebrew من بصمات الإصدار، وملخصها عربي.

    المدخل هو SHA256SUMS.txt اللي الإصدار بينشره، والأداة مش بتلمس الشبكة: بتكتب
    الملفات تحت --خرج وبتطبع «اتولّد في <مجلد>:» وبعدها قائمة الملفات.
    """
    names = ["APL-Setup-1.2.3.exe", "APL-1.2.3-macos-arm64.pkg", "APL-1.2.3-macos-intel.pkg"]
    sums = work / "SHA256SUMS.txt"
    sums.write_text("".join("%064x  %s\n" % (number + 1, name)
                            for number, name in enumerate(names)), encoding="utf-8")
    return ([sys.executable, str(ROOT / "tools" / "make_package_manifests.py"),
             "--إصدار", "1.2.3", "--بصمات", str(sums),
             "--خرج", str(work / "manifests")], work)


def playground_case(work):
    """الـplayground: بيكتب المانيفست والدروس، وسطر الدروس عربي.

    الأداة بتقرا core/ من مستودعها هي وبتكتب في playground/ جواه، فالحالة بتاخد
    نسخة منها في مستودع مؤقت مع core/ بس. الدروس نفسها بتتقري من
    core/runner/lessons.py، والسطر اللي بيعدّها هو اللي بيطبع عربي.
    """
    repo = work / "repo"
    (repo / "tools").mkdir(parents=True)
    shutil.copy(ROOT / "tools" / "build_playground.py", repo / "tools" / "build_playground.py")
    shutil.copytree(ROOT / "core", repo / "core",
                    ignore=shutil.ignore_patterns("__pycache__"))
    return ([sys.executable, str(repo / "tools" / "build_playground.py")], repo)


def tutorials_case(work):
    """الدروس: كل بلوك كود بيتشغّل على المترجم الحقيقي، وآخر سطر عربي.

    الأداة بتظبط ترميز خرجه خلاص، فالحالة دي حارسة مش إصلاح. --check بيبني
    الدروس في الذاكرة ويقارنها بالملفات المتتبَّعة، فالحالة مش بتكتب في المستودع؛
    ولو الدروس بايتة الأداة بترجع 1 وبتطبع «قديم: ...»، وده فشل حقيقي مش عيب
    في الفحص.
    """
    return ([sys.executable, str(ROOT / "tools" / "build_tutorials.py"), "--check"], ROOT)


def tutorial_manifest_case(work):
    """مانيفست الدروس: --check بيقارن الدروس بالملف المرفوع ويطبع سطر عربي.

    زي حالة الدروس: --check مش بيكتب في المستودع، فالحالة آمنة؛ ولو المانيفست
    قديم الأداة بترجع 1 وبتطبع «قديم»، وده فشل حقيقي مش عيب في الفحص.
    """
    return ([sys.executable, str(ROOT / "tools" / "build_tutorial_manifest.py"), "--check"], ROOT)


def examples_case(work):
    """الأمثلة: بيشغّل مثال واحد على المترجم الحقيقي ويطبع «1/1 سليم» في الآخر.

    --dir على مجلد مؤقت فيه مثال واحد و--limit 1 بيخلّوا الحالة بره مجلد
    الأمثلة الحقيقي، و--no-playground بيشيل نسخة الملعب اللي محتاجة بايثون
    تاني. اللي بيتقاس هو سطر الملخّص العربي.
    """
    folder = work / "examples"
    folder.mkdir()
    (folder / "01-اهلا.apl").write_text('اطبع "أهلا"\n', encoding="utf-8")
    return ([sys.executable, str(ROOT / "tools" / "verify_examples.py"),
             "--dir", str(folder), "--limit", "1", "--no-playground"], work)


def feature_audit_case(work):
    """جرد الميزات: بيقرا تاريخ git ومجموعة ملفات من المرجع، وأول سطر عربي.

    الأداة بتحسب من المستودع اللي هي جواه، فالحالة بتعمل مستودع مؤقت فيه كوميت
    واحد ومرجع origin/main بيشاور عليه، وبتشغّلها بـ--ref HEAD. مفيش ملفات
    الميزات هناك، فالعدّ كله ناقص — اللي بيتقاس إن الأداة وصلت للمرجع وطبعت
    سطرها العربي بدل ما تقع على أول طباعة.
    """
    repo = work / "repo"
    (repo / "tools").mkdir(parents=True)
    shutil.copy(ROOT / "tools" / "feature_audit.py", repo / "tools" / "feature_audit.py")
    (repo / "README.md").write_text("base\n", encoding="utf-8")

    def git(*args):
        return subprocess.run(["git", *args], cwd=str(repo), capture_output=True,
                              text=True, encoding="utf-8")

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    sha = git("rev-parse", "HEAD").stdout.strip()
    git("update-ref", "refs/remotes/origin/main", sha)
    return ([sys.executable, str(repo / "tools" / "feature_audit.py"), "--ref", "HEAD"], repo)


def library_smoke_case(work):
    """فحص المكتبات الشامل: --report بيطبع العدّ العربي من ملف الحالة من غير تشغيل.

    التشغيل الحقيقي بينزّل مكتبات من GitHub، فالحالة بتغطي السطر اللي بيتطبع في
    الآخر: ملف حالة فيه 2 شغالة و1 فاشلة و1 عدّت المهلة، والفحص لازم يطبع
    الأرقام دي نفسها — يعني قرا الملف وعدّه، مش طبع رسالة ثابتة.
    """
    state = work / "state.json"
    state.write_text(json.dumps({
        "csv": {"status": "ok", "seconds": 1.2},
        "sort": {"status": "ok", "seconds": 0.8},
        "httpkit": {"status": "fail", "detail": "import: NameError", "seconds": 2.0},
        "numpy": {"status": "timeout", "detail": "import timeout 60s", "seconds": 60},
    }, ensure_ascii=False), encoding="utf-8")
    return ([sys.executable, str(ROOT / "tools" / "library_smoke.py"), "--report"],
            work, {"APL_SMOKE_STATE": str(state)})


def deps_scan_case(work):
    """فحص ثغرات الحزم: بيقرا requires كل مكتبة ويسأل PyPI وOSV، وآخر سطر «OK الفحص كمل».

    الأداة بتشتغل على الشبكة، فالحالة بتمرّر APL_DEPS_FIXTURES: ملف JSON من url
    لرد، فيه كل اللي التشغيل ده بيطلبه (مانيفست المكتبة، PyPI، الفهرس البسيط،
    OSV، وإصدار الإصلاح) ومفتاح "*" بيرد على أي url مش مسجّل. كده الفحص بيمشي
    على مساره الحقيقي كله — قراية، حل إصدارات، تنبيهات، تقرير — من غير شبكة.
    """
    catalog = work / "catalog.json"
    catalog.write_text(json.dumps([{"name": "csv", "repo": "AmmarBasha2011/apl-csv"}],
                                  ensure_ascii=False), encoding="utf-8")
    fixtures = work / "fixtures.json"
    fixtures.write_text(json.dumps({
        "*": {},
        "https://raw.githubusercontent.com/AmmarBasha2011/apl-csv/main/apl-library.json":
            {"requires": ["requests>=2.0"]},
        "https://pypi.org/pypi/requests/json": {"info": {"version": "2.32.3"}},
        "https://pypi.org/simple/requests/": '<a href="requests-2.32.3.tar.gz">x</a>',
        "https://api.osv.dev/v1/querybatch": {"results": [{"vulns": [{"id": "GHSA-test-1"}]}]},
        "https://api.osv.dev/v1/vulns/GHSA-test-1": {"affected": [{"package": {"ecosystem": "PyPI"},
                                                                   "ranges": [{"events": [{"fixed": "2.32.4"}]}]}]},
        "https://pypi.org/pypi/requests/2.32.4/json": {"info": {"version": "2.32.4"}},
    }, ensure_ascii=False), encoding="utf-8")
    return ([sys.executable, str(ROOT / "tools" / "catalog_deps_scan.py"),
             "--catalog", str(catalog), "--limit", "1",
             "--summary", str(work / "summary.md")],
            work, {"APL_DEPS_FIXTURES": str(fixtures)})


def first_calls_case(work):
    """أول نداء لكل مكتبة: بيقرا جدول كلمات المكتبة من GitHub، وسطره العربي.

    الأداة بتمشي على كل مكتبة اسمها موديول في المكتبة القياسية، فالحالة بتاخد
    نسخة منها في مستودع مؤقت فيه data/libraries.json بمكتبة واحدة (math). جدول
    الكلمات نفسه من APL_FIRST_CALLS_FIXTURES، والتسطيب بيفشل فورًا (مفيش apl.py
    في المستودع المؤقت) فمفيش شبكة ولا تشغيل لكود مكتبة.
    """
    repo = work / "repo"
    (repo / "tools").mkdir(parents=True)
    (repo / "data").mkdir()
    shutil.copy(ROOT / "tools" / "build_first_calls.py", repo / "tools" / "build_first_calls.py")
    (repo / "data" / "libraries.json").write_text(
        json.dumps([{"name": "math", "repo": "AmmarBasha2011/apl-math"}], ensure_ascii=False),
        encoding="utf-8")
    fixtures = work / "fixtures.json"
    fixtures.write_text(json.dumps({
        "*": "",
        "https://raw.githubusercontent.com/AmmarBasha2011/apl-math/main/math_funcs.py":
            'FUNCS = {"جذر": "math.sqrt"}\n',
    }, ensure_ascii=False), encoding="utf-8")
    return ([sys.executable, str(repo / "tools" / "build_first_calls.py"),
             "--out", str(work / "first_calls.json")],
            repo, {"APL_FIRST_CALLS_FIXTURES": str(fixtures)})


def glossary_case(work):
    """المصطلحات: بتكتب ملف المصطلحات وبتطبع «كتبت <ملف> (N سطر)»."""
    return ([sys.executable, str(ROOT / "tools" / "build_glossary.py"),
             "--out", str(work / "glossary.json")], work)


def inline_index_check_case(work):
    """فحص الفهرس اللي جوه build.yml نفسه، مش الأداة اللي جنبه.

    alpha.27 ورّط إن الأداة عدّت والفحص اللي جوه الـworkflow وقع، فالسكربت
    بيتاخد من build.yml زي ما هو ويتشغّل على نفس مدخلاته.
    """
    workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
    lines = workflow.splitlines()
    start = next((i for i, line in enumerate(lines) if "python - <<'PY'" in line), None)
    if start is None:
        return None
    body = []
    for line in lines[start + 1:]:
        if line.strip() == "PY":
            break
        body.append(line)
    if not body:
        return None
    indent = min(len(line) - len(line.lstrip()) for line in body if line.strip())
    script = "\n".join(line[indent:] for line in body) + "\n"
    data = work / "data"
    (data / "word_index").mkdir(parents=True)
    (data / "libraries.json").write_text(
        json.dumps([{"name": "csv", "repo": "AmmarBasha2011/apl-csv",
                     "title": "مكتبة CSV"}], ensure_ascii=False), encoding="utf-8")
    (data / "word_index" / "meta.json").write_text(json.dumps(
        {"libs": [{"n": "csv", "t": "CSV", "w": 2}],
         "shards": {"ا": "shard-0627.json"}, "segments": 1, "unreadable": []},
        ensure_ascii=False), encoding="utf-8")
    (work / "check.py").write_text(script, encoding="utf-8")
    return ([sys.executable, str(work / "check.py")], work)


# مش كل أداة بتطبع عربي ليها حالة هنا: اللي محتاج شبكة أو PyInstaller مش ممكن
# يتشغّل في اختبار وحدة من غير بناء حقيقي أو نداء شبكة. دول برّه الجدول عن قصد:
# build_exe.
def pyrefly_ratchet_case(work):
    """بوابة فحص الأنواع: بتطبع عربي على cp1252 من غير ما تقع.

    بتقرا من خرج محفوظ (--from-log) عشان الحالة متحتاجش pyrefly مثبّت، والأرقام
    بتيجي من السقف نفسه عشان الحالة تفضل عن الترميز مش عن قيمة السقف.
    """
    baseline = json.loads((ROOT / ".github" / "pyrefly-baseline.json")
                          .read_text(encoding="utf-8"))
    report = ("ERROR شيء\n INFO %d errors (%d warnings)\n"
              % (baseline["errors"], baseline["warnings"]))
    return ([sys.executable, str(ROOT / "tools" / "pyrefly_ratchet.py"), "--from-stdin"],
            work, None, report)


def check_claims_case(work):
    """حارس CLAIMS: شجرة فيها مخالفة مزروعة، والفحص لازم يطبع عربي ويخرج بـ1."""
    root = work / "root"
    (root / "core").mkdir(parents=True)
    for mod in ("library_repair", "library_unreadable", "library_update",
                "library_show", "library_owner", "library_fingerprint"):
        (root / "core" / (mod + ".py")).write_text("", encoding="utf-8")
    (root / "core" / "library_repair.py").write_text(
        "home = 1\nname = 'x'\ntarget = home / name\n", encoding="utf-8")
    return ([sys.executable, str(ROOT / "tools" / "check_claims.py"),
             "--root", str(root)], work, {})


def survey_paths_case(work):
    """مسح المسارات: ملف صغير فيه مسار مبني من قيمة مش معروفة، والمطلوب عربي مقروء."""
    root = work / "root"
    root.mkdir(parents=True, exist_ok=True)
    (root / "mod.py").write_text(
        "from pathlib import Path\n\n\ndef read():\n    return Path(pasted).read_text()\n",
        encoding="utf-8")
    return ([sys.executable, str(ROOT / "tools" / "survey_paths.py"), "--root", str(root)],
            work, {})


def finder_libraries_case(work):
    """كلمات مكتبات APL Finders: بيفحص الملف اللي جنبه، من غير شبكة."""
    return ([sys.executable, str(ROOT / "tools" / "build_finder_libraries.py"), "--check"], work)


def finder_examples_case(work):
    """أمثلة APL Finders: بيسأل البرنامج عن كل كلمة ويشغّل الأمثلة على المترجم."""
    return ([sys.executable, str(ROOT / "tools" / "build_finder_examples.py"), "--check"], ROOT)


CASES = [
    ("فهرس الكلمات على cp1252", word_index_case, 0, "مقطع عربي"),
    ("بناء برنامج على cp1252", build_program_case, 1, "حدد ملف"),
    ("فحص ما قبل النشر على cp1252", prepublish_case, 2, "الاستخدام"),
    ("تقرير الصحة على cp1252", build_health_case, 0, "كتبت"),
    ("ملاحظات الإصدار على cp1252", release_notes_case, 0, "الجديد في"),
    ("بوابة الأداء على cp1252", perf_gate_case, 0, "الكوميت اللي قبل HEAD"),
    ("بوابة الأداء من غير git على cp1252", perf_gate_nogit_case, 0, "الأساس مش معروف"),
    ("أرقام التوثيق على cp1252", build_doc_facts_case, 1, "أرقام مش مطابقة للكتالوج"),
    ("فحص المكتبات على cp1252", check_libraries_case, 0, "الملفات سليمة"),
    ("صفحات المكتبات على cp1252", library_pages_case, 0, "كتبت 2 صفحة"),
    ("بوابتا أداء في نفس الوقت على cp1252", perf_gate_twice_case, 0, ""),
    ("صفحة البحث على cp1252", search_page_case, 0, "مجموعة مرادفات"),
    ("المصطلحات على cp1252", glossary_case, 0, "كتبت"),
    ("صفحات الكلمات على cp1252", word_pages_case, 0, "كلمة،"),
    ("موقع الصفحات على cp1252", pages_site_case, 0, "مكتبة رفيعة"),
    ("ملفات مديري الحزم على cp1252", manifests_case, 0, "اتولّد في"),
    ("الـplayground على cp1252", playground_case, 0, "دروس"),
    ("الدروس على cp1252", tutorials_case, 0, "محدّث"),
    ("مانيفست الدروس على cp1252", tutorial_manifest_case, 0, "مانيفست الدروس محدّث"),
    ("الأمثلة على cp1252", examples_case, 0, "1/1 سليم"),
    ("جرد الميزات على cp1252", feature_audit_case, 0, "على origin/main: أيوه"),
    ("فحص المكتبات الشامل على cp1252", library_smoke_case, 0,
     "شغالة من التسطيب للتشغيل: 2"),
    ("فحص ثغرات الحزم على cp1252", deps_scan_case, 0, "OK الفحص كمل"),
    ("أول نداء لكل مكتبة على cp1252", first_calls_case, 0, "math: 1 كلمة"),
    ("فحص الفهرس اللي في build.yml على cp1252", inline_index_check_case, 0, "الفهرس:"),
    ("بوابة فحص الأنواع على cp1252", pyrefly_ratchet_case, 0, "السقف"),
    ("حارس CLAIMS على cp1252", check_claims_case, 1, "مسارات بتتركّب"),
    ("مسح المسارات على cp1252", survey_paths_case, 0, "مواضع: 1"),
    ("كلمات مكتبات APL Finders على cp1252", finder_libraries_case, 0, "كلمة من"),
    ("أمثلة APL Finders على cp1252", finder_examples_case, 0, "مثال"),
]


def main() -> int:
    for name, build, expect_code, token in CASES:
        work = Path(tempfile.mkdtemp(prefix="apl-cp1252-"))
        prepared = build(work)
        if prepared is None:
            check(name, False, "السكربت مش موجود في build.yml")
            continue
        if callable(prepared):
            # حالة بتدير نفسها: بتشغّل أكتر من عملية وبتسجّل نتيجتها بنفسها.
            prepared()
            continue
        argv, cwd = prepared[0], prepared[1]
        extra = prepared[2] if len(prepared) > 2 else None
        stdin_text = prepared[3] if len(prepared) > 3 else None
        run(argv, cwd, expect_code, token, name, extra, stdin_text)

    print()
    total = len(CHECKS)
    print(f"{total - len(FAILURES)}/{total} Windows encoding checks passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
