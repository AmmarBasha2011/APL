"""Generate editors/vscode/syntaxes/apl.tmLanguage.json.

Regexes are written here as normal Python raw strings and dumped with
json.dumps, so each backslash is escaped exactly once. (The earlier
hand-written file had every backslash doubled, so no pattern matched.)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.runner import patterns as P  # noqa: E402

W = r"[\p{L}\p{M}\p{N}_]"          # identifier character
B = r"(?<!" + W + r")"             # word start
E = r"(?!" + W + r")"              # word end
ID = W + "+"


def alt(words):
    words = sorted(set(words), key=lambda s: (-len(s), s))
    return "(?:" + "|".join(w.replace("|", r"\|") for w in words) + ")"


CONTROL = ["لو", "إذا", "والا_لو", "وإلا_لو", "الا_لو", "والا", "وإلا", "الا", "طالما",
           "لكل", "ارجع", "حاول", "امسك", "إمسك", "استثناء", "أخيراً", "أخيرا", "توقف",
           "اكمل", "قيمة", "حالة", "افتراضي", "مع", "داخل", "اخرج", "تمرير", "أبدا",
           "تأكد", "ولد", "ولّد", "ولد_من", "ولّد_من", "ارفع", "خاصية", "محدد",
           "محدد_حذف", "عام", "خاص", "حذف_متغير", "عالمي", "غير_محلي", "ترقب"]
OPS = ["و", "أو", "ليس", "مثل", "في", "كـ", "هو"]
# أسماء لازم تكون كلمات حقيقية في اللغة. «نوع» و«مجموع» و«الأكبر» و«الأصغر»
# و«رتب» و«مدى» كانوا هنا ومش موجودين في المترجم: التلوين كان بيعرضهم كأنهم
# جزء من اللغة وهم كلمات مكتبات (نوع في apl-argparse مثلًا)، فأي حد يكتبهم
# بياخد «متغير غير معروف». الاختبار في tests/test_keyword_forms.py بيتأكد إن
# كل اسم هنا بيترجم فعلًا.
BUILTINS = ["اطبع_بدون", "اطبع"] + list(P._INLINE_FUNCS) + list(P._IO_ALIASES) + \
    ["عدد"]
TYPES = list(P.TYPE_ALIASES)
CONSTS = list(P._CONSTANTS)
METHODS = list(P._METHOD_ALIASES)
DECORATORS = list(P._DECORATOR_ALIASES) if hasattr(P, "_DECORATOR_ALIASES") else []


def libs():
    import json as j
    names = [x["name"] for x in j.loads((ROOT / "data/libraries.json").read_text("utf-8"))]
    words = list(j.loads((ROOT / "data/library_words.json").read_text("utf-8")))
    return names, [w for w in words if len(w) > 1]


LIB_NAMES, LIB_WORDS = libs()
builtin_set = set(BUILTINS) | set(TYPES) | set(CONSTS) | set(CONTROL) | set(OPS)
LIB_WORDS = [w for w in LIB_WORDS if w not in builtin_set]

interp = {"patterns": [
    {"name": "constant.character.escape.apl", "match": r"\\."},
    {"name": "meta.interpolation.apl", "begin": r"\{(?!\{)", "end": r"\}",
     "beginCaptures": {"0": {"name": "punctuation.section.embedded.begin.apl"}},
     "endCaptures": {"0": {"name": "punctuation.section.embedded.end.apl"}},
     "patterns": [{"include": "#expr"}]},
]}


def string(name, begin, end):
    return {"name": name, "begin": begin, "end": end,
            "patterns": [{"include": "#interp"}]}


grammar = {
    "name": "APL",
    "scopeName": "source.apl",
    "fileTypes": ["apl"],
    "patterns": [{"include": "#statement"}],
    "repository": {
        "statement": {"patterns": [
            {"include": "#comments"}, {"include": "#decorator"}, {"include": "#imports"},
            {"include": "#expr"}]},
        "expr": {"patterns": [
            {"include": "#comments"}, {"include": "#strings"}, {"include": "#numbers"},
            {"include": "#declarations"}, {"include": "#keywords"}, {"include": "#constants"}, {"include": "#types"},
            {"include": "#builtins"}, {"include": "#methods"}, {"include": "#libcalls"},
            {"include": "#calls"}, {"include": "#member"}, {"include": "#operators"}]},
        "comments": {"patterns": [{"name": "comment.line.number-sign.apl", "match": r"#.*$"}]},
        "interp": interp,
        "strings": {"patterns": [
            string("string.quoted.triple.apl", r'[fFrRbB]{0,2}"""', r'"""'),
            string("string.quoted.triple.apl", r"[fFrRbB]{0,2}'''", r"'''"),
            string("string.quoted.double.apl", r'[fFrRbB]{0,2}"', r'"|$'),
            string("string.quoted.single.apl", r"[fFrRbB]{0,2}'", r"'|$"),
        ]},
        "numbers": {"patterns": [
            {"name": "constant.numeric.hex.apl", "match": B + r"0[xX][0-9a-fA-F_]+"},
            {"name": "constant.numeric.apl",
             "match": B + r"(?:[0-9\u0660-\u0669][0-9\u0660-\u0669_]*(?:\.[0-9\u0660-\u0669]+)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?"},
        ]},
        "decorator": {"patterns": [
            {"match": r"^\s*(@)(" + ID + r"(?:\." + ID + r")*)",
             "captures": {"1": {"name": "punctuation.decorator.apl"},
                          "2": {"name": "entity.name.function.decorator.apl"}}}]},
        "imports": {"patterns": [
            {"match": r"^\s*(من)\s+(" + ID + r"(?:\." + ID + r")*)\s+(استورد)\s*(.*)$",
             "captures": {"1": {"name": "keyword.control.import.apl"},
                          "2": {"name": "entity.name.namespace.apl"},
                          "3": {"name": "keyword.control.import.apl"},
                          "4": {"name": "variable.other.apl"}}},
            {"match": r"^\s*(استورد)\s+(" + ID + r"(?:\." + ID + r")*)(?:\s+(مثل|كـ)\s+(" + ID + r"))?",
             "captures": {"1": {"name": "keyword.control.import.apl"},
                          "2": {"name": "entity.name.namespace.apl"},
                          "3": {"name": "keyword.operator.word.apl"},
                          "4": {"name": "entity.name.namespace.apl"}}}]},
        "declarations": {"patterns": [
            {"match": B + r"(دالة_إنشاء)" + E,
             "captures": {"1": {"name": "storage.type.function.apl"}}},
            {"match": B + r"(دالة_غير_متزامنة|دالة|async\s+def|def)\s+(" + ID + r")", 
             "captures": {"1": {"name": "storage.type.function.apl"},
                          "2": {"name": "entity.name.function.apl"}}},
            {"match": B + r"(صنف|قاعدة|class)\s+(" + ID + r")",
             "captures": {"1": {"name": "storage.type.class.apl"},
                          "2": {"name": "entity.name.type.class.apl"}}},
            {"match": B + r"(المتغير)\s+(" + ID + r")",
             "captures": {"1": {"name": "storage.type.variable.apl"},
                          "2": {"name": "variable.other.definition.apl"}}},
            {"match": B + r"ذات" + E, "name": "variable.language.self.apl"},
        ]},
        "keywords": {"patterns": [
            {"name": "keyword.control.apl", "match": B + alt(CONTROL) + E},
            {"name": "keyword.control.import.apl", "match": B + r"(?:استورد|من)" + E},
            {"name": "keyword.operator.word.apl", "match": B + alt(OPS) + E},
        ]},
        "constants": {"patterns": [{"name": "constant.language.apl", "match": B + alt(CONSTS) + E}]},
        "types": {"patterns": [{"name": "support.type.apl", "match": B + alt(TYPES) + r"(?=\s*\()"}]},
        "builtins": {"patterns": [
            {"name": "support.function.builtin.apl", "match": B + alt(BUILTINS) + E}]},
        "methods": {"patterns": [
            {"match": r"(\.)(" + alt(METHODS) + r")(?=\s*\()",
             "captures": {"1": {"name": "punctuation.accessor.apl"},
                          "2": {"name": "support.function.method.apl"}}}]},
        "libcalls": {"patterns": [
            {"name": "support.function.library.apl",
             "match": B + alt(LIB_WORDS) + r"(?=\s*\()"},
            {"name": "support.class.library.apl", "match": B + alt(LIB_NAMES) + r"(?=\.)"}]},
        "calls": {"patterns": [
            {"name": "entity.name.function.call.apl", "match": B + ID + r"(?=\s*\()"}]},
        "member": {"patterns": [
            {"match": r"(\.)(" + ID + r")",
             "captures": {"1": {"name": "punctuation.accessor.apl"},
                          "2": {"name": "variable.other.property.apl"}}}]},
        "operators": {"patterns": [
            {"name": "keyword.operator.apl",
             "match": r"\*\*=?|//=?|==|!=|<=|>=|\+\+|--|\+=|-=|\*=|/=|%=|=>|->|[-+*/%<>=!&|^~]"}]},
    },
}

out = ROOT / "editors/vscode/syntaxes/apl.tmLanguage.json"


def render() -> str:
    return json.dumps(grammar, ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    # --check compares without writing. A generator that always rewrites hides a
    # stale committed file: the run that would have failed instead silently fixes
    # it, and the next run passes. Checks and tests use --check; only an explicit
    # build writes.
    if "--check" in sys.argv[1:]:
        current = out.read_text(encoding="utf-8") if out.is_file() else ""
        if current != render():
            print("STALE: editors/vscode/syntaxes/apl.tmLanguage.json does not match the generator.")
            print("Run python tools/build_grammar.py and commit the result.")
            raise SystemExit(1)
        print("ok:", out.relative_to(ROOT), "matches the generator;", len(LIB_WORDS), "library words")
        raise SystemExit(0)
    out.write_text(render(), encoding="utf-8")
    print(out, out.stat().st_size, "bytes;", len(LIB_WORDS), "library words")
