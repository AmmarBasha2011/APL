"""تحويل كود بايثون لـ APL: `عمار من-بايثون برنامج.py`.

مش مترجم كامل: بيحوّل الجزء الشائع اللي المبتدئ بيكتبه (متغيرات، شروط، حلقات،
دوال، قوائم وقواميس، نصوص، حسابات، استيراد) وبيقول بصراحة أي سطر مش عارفه
بدل ما يخرّج كود غلط. السطر اللي مش مدعوم بيتكتب تعليق في الناتج وفي التقرير.

    python -m core.frompython program.py -o program.apl
"""
from __future__ import annotations

import ast
import sys

#: دوال بايثون الجاهزة اللي ليها كلمة في اللغة.
CALLS = {
    "print": "اطبع",
    "len": "طول",
    "range": "نطاق",
    "int": "صحيح",
    "float": "عشري",
    "str": "نص",
    "bool": "منطق",
    "input": "ادخل",
}

#: عمليات بايثون اللي ليها كلمة.
OPS = {
    "and": "و",
    "or": "أو",
    "not": "ليس",
    "in": "في",
    "not in": "ليس في",
    "is": "هو",
    "is not": "مش هو",
}

COMPARE = {"==": "==", "!=": "!=", "<": "<", ">": ">", "<=": "<=", ">=": ">=",
           "in": "في", "not in": "ليس في", "is": "هو", "is not": "مش هو"}

#: أدوات بايثون اللي ليها بديل عربي.
CONSTANTS = {True: "صواب", False: "خطأ", None: "لا_شيء"}


class Conversion:
    """ناتج التحويل: النص، وتحذيرات الأسطر اللي ماتحولتش."""

    def __init__(self, text="", warnings=None, converted=0):
        self.text = text
        self.warnings = warnings or []
        self.converted = converted

    @property
    def ok(self):
        return not self.warnings


class _Converter:
    def __init__(self, source, filename="<python>"):
        self.source = source
        self.filename = filename
        self.lines = []
        self.warnings = []
        self.converted = 0
        self.scopes = [set()]  # الأسماء اللي اتعرّفت في كل نطاق

    # ---------- مساعدات ----------

    def warn(self, node, message):
        line = getattr(node, "lineno", 0)
        self.warnings.append(f"سطر {line}: {message}")
        self.lines.append("    " * (len(self.scopes) - 1) + f"# TODO (سطر {line}): {message}")

    def declare(self, name):
        """أول إسناد لاسم في النطاق الحالي بياخد 'المتغير'."""
        if name in self.scopes[-1]:
            return ""
        self.scopes[-1].add(name)
        return "المتغير "

    def block(self, body):
        """جسم بلوك: بند واحد على الأقل، وإلا سطر تعويضي."""
        self.scopes.append(set())
        start = len(self.lines)
        for statement in body:
            self.statement(statement)
        if len(self.lines) == start:
            self.lines.append("    " * (len(self.scopes) - 1) + "_ = 0")
        self.scopes.pop()

    def wrapped(self, node):
        """تعبير جوه عملية: بيتقفل بين قوسين لو هو نفسه عملية، علشان الأولوية."""
        text = self.expr(node)
        if isinstance(node, (ast.BinOp, ast.BoolOp, ast.Compare, ast.UnaryOp, ast.IfExp)):
            return f"({text})"
        return text

    def expr(self, node):
        """تعبير بايثون كنص APL."""
        if isinstance(node, ast.Constant):
            return self.constant(node.value)
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.JoinedStr):  # f"..."
            return self.fstring(node)
        if isinstance(node, ast.BinOp):
            return f"{self.wrapped(node.left)} {self.binop(node.op)} {self.wrapped(node.right)}"
        if isinstance(node, ast.BoolOp):
            word = OPS["and"] if isinstance(node.op, ast.And) else OPS["or"]
            return f" {word} ".join(self.wrapped(value) for value in node.values)
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.Not):
                return OPS["not"] + " " + self.wrapped(node.operand)
            if isinstance(node.op, ast.USub):
                return "-" + self.expr(node.operand)
            if isinstance(node.op, ast.UAdd):
                return "+" + self.expr(node.operand)
            raise ValueError("عملية أحادية مش مدعومة")
        if isinstance(node, ast.Compare):
            parts = [self.wrapped(node.left)]
            for op, right in zip(node.ops, node.comparators):
                word = COMPARE.get(type(op).__name__ if not isinstance(op, (ast.In, ast.NotIn, ast.Is, ast.IsNot)) else "")
                if isinstance(op, ast.Eq):
                    word = "=="
                elif isinstance(op, ast.NotEq):
                    word = "!="
                elif isinstance(op, ast.Lt):
                    word = "<"
                elif isinstance(op, ast.LtE):
                    word = "<="
                elif isinstance(op, ast.Gt):
                    word = ">"
                elif isinstance(op, ast.GtE):
                    word = ">="
                elif isinstance(op, ast.In):
                    word = OPS["in"]
                elif isinstance(op, ast.NotIn):
                    word = OPS["not in"]
                elif isinstance(op, ast.Is):
                    word = OPS["is"]
                elif isinstance(op, ast.IsNot):
                    word = OPS["is not"]
                parts.append(word)
                parts.append(self.wrapped(right))
            return " ".join(parts)
        if isinstance(node, ast.Call):
            return self.call(node)
        if isinstance(node, ast.Attribute):
            return f"{self.expr(node.value)}.{node.attr}"
        if isinstance(node, ast.Subscript):
            return f"{self.expr(node.value)}[{self.slice(node.slice)}]"
        if isinstance(node, ast.List):
            return "[" + ", ".join(self.expr(item) for item in node.elts) + "]"
        if isinstance(node, ast.Tuple):
            return "(" + ", ".join(self.expr(item) for item in node.elts) + ")"
        if isinstance(node, ast.Dict):
            if any(key is None for key in node.keys):
                raise ValueError("قاموس فيه ** غير مدعوم")
            pairs = [f"{self.expr(key)}: {self.expr(value)}" for key, value in zip(node.keys, node.values)]
            return "{" + ", ".join(pairs) + "}"
        if isinstance(node, ast.Set):
            return "{" + ", ".join(self.expr(item) for item in node.elts) + "}"
        if isinstance(node, ast.ListComp):
            return self.listcomp(node)
        raise ValueError(f"تعبير مش مدعوم ({type(node).__name__})")

    def slice(self, node):
        if isinstance(node, ast.Slice):
            lower = self.expr(node.lower) if node.lower else ""
            upper = self.expr(node.upper) if node.upper else ""
            step = self.expr(node.step) if node.step else ""
            return f"{lower}:{upper}" + (f":{step}" if step else "")
        return self.expr(node)

    def constant(self, value):
        if value is True or value is False or value is None:
            return CONSTANTS[value]
        if isinstance(value, str):
            return '"' + value.replace('"', '\\"') + '"'
        if isinstance(value, bytes):
            raise ValueError("بايتات مش مدعومة")
        return repr(value)

    def fstring(self, node):
        parts = []
        for piece in node.values:
            if isinstance(piece, ast.Constant):
                parts.append(str(piece.value).replace('"', '\\"'))
            else:
                parts.append("{" + self.expr(piece.value) + "}")
        return '"' + "".join(parts) + '"'

    def listcomp(self, node):
        if len(node.generators) != 1:
            raise ValueError("فهم قوائم بأكتر من حلقة مش مدعوم")
        generator = node.generators[0]
        if not isinstance(generator.target, ast.Name):
            raise ValueError("فهم قوائم بهدف مش اسم مش مدعوم")
        condition = ""
        if generator.ifs:
            condition = " لو " + " و ".join(self.expr(item) for item in generator.ifs)
        return f"[{self.expr(node.elt)} لكل {generator.target.id} في {self.expr(generator.iter)}{condition}]"

    @staticmethod
    def binop(op):
        return {
            ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/",
            ast.FloorDiv: "//", ast.Mod: "%", ast.Pow: "**",
        }.get(type(op), "?")

    def call(self, node):
        if isinstance(node.func, ast.Name):
            name = CALLS.get(node.func.id, node.func.id)
            return f"{name}(" + ", ".join(self.expr(arg) for arg in node.args) + ")"
        if isinstance(node.func, ast.Attribute):
            # طريقة على قيمة: بتفضل بنفس الاسم (اللغة عندها أسماء عربية لدوال كثيرة)
            return f"{self.expr(node.func)}({', '.join(self.expr(a) for a in node.args)})"
        raise ValueError("نداء دالة مش مدعوم")

    # ---------- الجمل ----------

    def statement(self, node):
        indent = "    " * (len(self.scopes) - 1)
        self.converted += 1
        try:
            if isinstance(node, ast.Assign):
                self.assign(node, indent)
            elif isinstance(node, ast.AugAssign):
                target = self.expr(node.target)
                self.lines.append(f"{indent}{target} {self.binop(node.op)}= {self.expr(node.value)}")
            elif isinstance(node, ast.AnnAssign):
                if node.value is None:
                    raise ValueError("تعريف نوع بدون قيمة مش مدعوم")
                self.lines.append(f"{indent}{self.declare(self.expr(node.target))}{self.expr(node.target)} = {self.expr(node.value)}")
            elif isinstance(node, ast.Expr):
                if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    # نص في أول دالة أو ملف: تعليق
                    for line in str(node.value.value).strip().splitlines():
                        self.lines.append(f"{indent}# {line}")
                else:
                    self.lines.append(f"{indent}{self.expr(node.value)}")
            elif isinstance(node, ast.If):
                self.if_chain(node, indent)
            elif isinstance(node, ast.While):
                if node.orelse:
                    raise ValueError("طالما ... والا مش مدعوم")
                self.lines.append(f"{indent}طالما {self.expr(node.test)}:")
                self.block(node.body)
            elif isinstance(node, ast.For):
                if node.orelse:
                    raise ValueError("لكل ... والا مش مدعوم")
                if not isinstance(node.target, ast.Name):
                    raise ValueError("لكل بهدف مش اسم مش مدعوم")
                self.lines.append(f"{indent}لكل {node.target.id} في {self.expr(node.iter)}:")
                self.scopes[-1].add(node.target.id)
                self.block(node.body)
            elif isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
                self.function(node, indent)
            elif isinstance(node, ast.Return):
                self.lines.append(f"{indent}ارجع {self.expr(node.value)}" if node.value else f"{indent}ارجع")
            elif isinstance(node, ast.Break):
                self.lines.append(f"{indent}توقف")
            elif isinstance(node, ast.Continue):
                self.lines.append(f"{indent}اكمل")
            elif isinstance(node, ast.Pass):
                self.lines.append(f"{indent}_ = 0")
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.asname:
                        raise ValueError("استيراد باسم تاني مش مدعوم")
                    self.lines.append(f"{indent}استورد {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    raise ValueError("استيراد نسبي مش مدعوم")
                names = ", ".join(alias.name for alias in node.names if not alias.asname)
                if len(names.split(", ")) != len(node.names):
                    raise ValueError("استيراد باسم تاني مش مدعوم")
                self.lines.append(f"{indent}من {node.module} استورد {names}")
            elif isinstance(node, ast.Try):
                self.try_block(node, indent)
            elif isinstance(node, ast.ClassDef):
                self.lines.append(f"{indent}صنف {node.name}:")
                self.scopes.append(set())
                self.block(node.body)
                self.scopes.pop()
            elif isinstance(node, ast.Raise):
                raise ValueError("رفع استثناء مش مدعوم")
            else:
                raise ValueError(f"جملة مش مدعومة ({type(node).__name__})")
        except (ValueError, SyntaxError) as error:
            self.converted -= 1
            self.warn(node, str(error))

    def assign(self, node, indent):
        if len(node.targets) != 1:
            raise ValueError("إسناد متعدد مش مدعوم")
        target = node.targets[0]
        if isinstance(target, ast.Name):
            prefix = self.declare(target.id)
            self.lines.append(f"{indent}{prefix}{target.id} = {self.expr(node.value)}")
        elif isinstance(target, (ast.Attribute, ast.Subscript)):
            self.lines.append(f"{indent}{self.expr(target)} = {self.expr(node.value)}")
        elif isinstance(target, ast.Tuple):
            names = [self.expr(item) for item in target.elts]
            self.lines.append(f"{indent}{', '.join(names)} = {self.expr(node.value)}")
        else:
            raise ValueError("هدف إسناد مش مدعوم")

    def if_chain(self, node, indent):
        self.lines.append(f"{indent}لو {self.expr(node.test)}:")
        self.block(node.body)
        orelse = node.orelse
        while len(orelse) == 1 and isinstance(orelse[0], ast.If):
            self.lines.append(f"{indent}والا لو {self.expr(orelse[0].test)}:")
            self.block(orelse[0].body)
            orelse = orelse[0].orelse
        if orelse:
            self.lines.append(f"{indent}والا:")
            self.block(orelse)

    def function(self, node, indent):
        args = [arg.arg for arg in node.args.args]
        if node.args.vararg or node.args.kwarg or node.args.kwonlyargs:
            raise ValueError("وسائط * أو ** مش مدعومة")
        if node.decorator_list:
            raise ValueError("مزخرفات مش مدعومة")
        self.lines.append(f"{indent}دالة {node.name}({', '.join(args)}):")
        self.scopes.append(set(args))
        start = len(self.lines)
        for statement in node.body:
            self.statement(statement)
        if len(self.lines) == start:
            self.lines.append("    " * (len(self.scopes) - 1) + "_ = 0")
        self.scopes.pop()

    def try_block(self, node, indent):
        if node.orelse:
            raise ValueError("حاول ... والا مش مدعوم")
        self.lines.append(f"{indent}حاول:")
        self.block(node.body)
        for handler in node.handlers:
            self.lines.append(f"{indent}امسك مثل خطأ:")
            self.block(handler.body)
        if node.finalbody:
            self.lines.append(f"{indent}أخيراً:")
            self.block(node.finalbody)

    def run(self):
        try:
            tree = ast.parse(self.source, self.filename)
        except SyntaxError as error:
            raise ValueError(f"الكود مش بايثون سليم: {error.msg} (سطر {error.lineno})")
        self.lines.append("# اتحوّل من بايثون بأمر: عمار من-بايثون")
        for node in tree.body:
            self.statement(node)
        return Conversion("\n".join(self.lines) + "\n", self.warnings, self.converted)


def convert(source, filename="<python>"):
    """يحوّل نص بايثون لنص APL. بيرمي ValueError لو الكود نفسه مش سليم."""
    return _Converter(source, filename).run()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    from pathlib import Path
    source_path = None
    output = None
    index = 0
    while index < len(argv):
        item = argv[index]
        if item in ("-o", "--إلى", "--to") and index + 1 < len(argv):
            output = Path(argv[index + 1])
            index += 2
            continue
        if not item.startswith("-"):
            source_path = Path(item)
        index += 1
    if source_path is None or not source_path.is_file():
        print("حدد ملف بايثون. مثال: عمار من-بايثون برنامج.py -o برنامج.apl", file=sys.stderr)
        return 2
    try:
        result = convert(source_path.read_text(encoding="utf-8"), str(source_path))
    except ValueError as error:
        print(f"تعذر التحويل: {error}", file=sys.stderr)
        return 1
    if output:
        output.write_text(result.text, encoding="utf-8")
        print(f"اتكتب {output} ({result.converted} جملة اتحولت)")
    else:
        print(result.text, end="")
    for warning in result.warnings:
        print("تنبيه: " + warning, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
