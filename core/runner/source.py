from pathlib import Path
"""Source-spanning literal protection and source-map markers."""
import os
import re

MARKER = re.compile(r"^\s*# apl-source:(\d+)\s*$")


# A plain string that contains "{name}" is a formatted string: the user wrote
# "أهلاً {الاسم}" and expects the value, not the braces.
_INTERPOLATION = re.compile(r"(?<!\{)\{([^\W\d]\w*)\}(?!\})", re.UNICODE)

# The same placeholder with a format spec, so "{س:>5}" sets the width and the
# alignment inside a plain string, with no f in front of it. The spec is ASCII
# only and has to hold a real format character: Arabic prose after a colon
# ("{ملاحظة: مهم}") and a quoted key ("{\"a\": 1}") stay ordinary text.
_NAME = r"[^\W\d]\w*(?:\.[^\W\d]\w*)*"
# Python's own format-spec grammar, in the order the mini-language defines it:
# [[fill]align][sign][#][0][width][,][.precision][type]. Spelling it out is what
# makes "03d" and ".2f" placeholders instead of text: the old pattern allowed a
# single type character or a run of punctuation, so neither matched, and the
# braces went to the user untouched.
_SPEC_BODY = (r"(?:[^{}][<>=^]|[<>=^])?"   # fill + align, or align alone
              r"[+\- ]?"               # sign
              r"#?"                    # alternate form
              r"0?"                    # zero padding
              r"\d*"                   # width
              r"[,_]?"                 # thousands grouping
              r"(?:\.\d+)?"            # precision
              r"[bcdeEfFgGnosxX%]?")   # type
_FORMAT_SPEC = "(?:" + _SPEC_BODY + ")"
# A placeholder that looks like a format spec but is not one. ASCII only, so
# Arabic prose after a colon ("{ملاحظة: مهم}") stays ordinary text, and the
# message can point at the spec the user actually typed.
_MAYBE_SPEC = re.compile(
    r"(?<!\{)\{(" + _NAME + r"):([^{}\u0600-\u06FF]*)\}(?!\})", re.UNICODE)
_SPEC_ONLY = re.compile("^" + _SPEC_BODY + "$")
_FORMAT_INTERPOLATION = re.compile(
    r"(?<!\{)\{" + _NAME + r":" + _FORMAT_SPEC + r"\}(?!\})", re.UNICODE)
# Either kind of placeholder, in one pass over a promoted literal.
_PLACEHOLDER = re.compile(
    r"(?<!\{)(?:\{" + _NAME + r"\}|\{" + _NAME + r":" + _FORMAT_SPEC + r"\})(?!\})",
    re.UNICODE)


def unsupported_spec(literal):
    """First format spec in a plain literal that is not a Python format spec.

    Returns (spec, placeholder) or None. "03d" and ".2f" are supported; "qq" is
    not, and a plain string is not the place to leave it: the user would see
    their own braces printed back at them with a zero exit code.
    """
    if len(literal) < 3 or literal[0] not in "\"'":
        return None
    if len(literal) > 5 and literal[:3] in ('"""', "'''"):
        body = literal[3:-3]
    else:
        body = literal[1:-1]
    for match in _MAYBE_SPEC.finditer(body):
        spec = match.group(2)
        if not spec.strip() or _SPEC_ONLY.match(spec):
            continue
        return spec, match.group(0)
    return None

def _wants_interpolation(literal_prefix, literal):
    """True when a plain literal holds a {identifier} placeholder."""
    if literal_prefix or len(literal) < 3:
        return False
    quote = literal[0]
    if quote not in "\"'":
        return False
    body = literal[1:-1] if len(literal) > 1 else ''
    return bool(_INTERPOLATION.search(body))


def _escape_stray_braces(body):
    """Double the braces of a body that are not placeholders."""
    out, pos = [], 0
    for match in _PLACEHOLDER.finditer(body):
        out.append(body[pos:match.start()].replace('{', '{{').replace('}', '}}'))
        out.append(match.group(0))
        pos = match.end()
    out.append(body[pos:].replace('{', '{{').replace('}', '}}'))
    return ''.join(out)


def _promote_for_format(literal_prefix, literal):
    """Rebuild a plain literal as a formatted one when it holds a format spec.

    A literal promoted for a format spec keeps every other brace as text, so
    JSON pasted into the same string still prints as it was typed. Returns
    None when the literal holds no format placeholder.
    """
    if literal_prefix or len(literal) < 3:
        return None
    quote = literal[0]
    if quote not in "\"'":
        return None
    if len(literal) > 5 and literal[:3] in ('"""', "'''"):
        body = literal[3:-3]
        if not _FORMAT_INTERPOLATION.search(body):
            return None
        return quote * 3 + body + quote * 3
    body = literal[1:-1]
    if not _FORMAT_INTERPOLATION.search(body):
        return None
    return quote + _escape_stray_braces(body) + quote


# Escapes a string literal may use: \n \r \t \\ \" \' \0, and \x \u \U \N{...}.
# Anything else keeps its backslash, so a Windows path the user pasted works as
# written: "C:\Users\me\AppData" stays a path instead of turning \a into a bell,
# and \U before "sers" is no longer a "truncated" unicodeescape error.
_SIMPLE_ESCAPES = set("\\'\"nrt0")
_HEX_ESCAPES = {"x": 2, "u": 4, "U": 8}


def _escape_is_known(body, i):
    """Is body[i] the start of a real escape? Returns its length or 0."""
    nxt = body[i + 1] if i + 1 < len(body) else ""
    if not nxt:
        return 0
    if nxt in _SIMPLE_ESCAPES:
        return 2
    if nxt in _HEX_ESCAPES:
        count = _HEX_ESCAPES[nxt]
        digits = body[i + 2:i + 2 + count]
        if len(digits) == count and all(c in "0123456789abcdefABCDEF" for c in digits):
            return 2 + count
        return 0
    if nxt == "N" and body.startswith("N{", i + 1):
        end = body.find("}", i + 3)
        if end > 0:
            import unicodedata
            try:
                unicodedata.lookup(body[i + 3:end])
            except KeyError:
                return 0
            return end + 1 - i
        return 0
    if nxt in "01234567":
        j = i + 1
        while j < len(body) and j < i + 4 and body[j] in "01234567":
            j += 1
        return j - i
    return 0


def _normalize_escapes(literal):
    """Make a literal safe for Python without changing what it means.

    Escape by escape: a known escape stays as it is, an unknown one becomes a
    doubled backslash so the backslash itself survives. A pasted Windows path
    keeps its text, while the usual newline and tab escapes still work.
    """
    if not literal:
        return literal
    quote = literal[0] * (3 if literal[:3] in ('"""', "'''") else 1)
    if not literal.startswith(quote):
        return literal
    if len(literal) < 2 * len(quote) or not literal.endswith(quote):
        return literal
    body = literal[len(quote):len(literal) - len(quote)]
    out = []
    i = 0
    while i < len(body):
        ch = body[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        size = _escape_is_known(body, i)
        if size:
            out.append(body[i:i + size])
            i += size
        else:
            out.append("\\\\")
            i += 1
    return quote + "".join(out) + quote


def protect(source):
    """Hide literals/comments before any keyword or library substitution.

    Literal spelling is restored only after optimization. F-string expressions
    use Python syntax, as before; no substitutions happen inside a literal.
    """
    prefix = "_APL_LITERAL_" + os.urandom(16).hex() + "_"
    values, out, origins = {}, [], [1]
    i, line = 0, 1
    while i < len(source):
        ch = source[i]
        if ch == '#':
            end = source.find('\n', i)
            if end < 0:
                end = len(source)
            # Retain a comment marker so comment-only lines remain comments.
            key = prefix + str(len(values)) + '_END_'
            values[key] = source[i:end]
            out.append('# ' + key)
            i = end
            continue
        if ch in "\"'":
            quote = ch * (3 if source.startswith(ch * 3, i) else 1)
            j = i + len(quote)
            while j < len(source):
                if source[j] == '\\':
                    if len(quote) == 1 and source.startswith(quote, j + 1):
                        # A path ending in a backslash: "C:\dir\". When no other
                        # quote follows on the line, this one closes the literal
                        # and the backslash is just a backslash.
                        eol = source.find('\n', j + 2)
                        rest = source[j + 2:eol if eol >= 0 else len(source)]
                        if quote not in rest:
                            j += 2
                            break
                    j += 2
                    continue
                if source.startswith(quote, j):
                    j += len(quote)
                    break
                if source[j] == '\n' and len(quote) == 1:
                    raise SyntaxError('unterminated string literal', ('<apl>', line, 1, source.splitlines()[line - 1]))
                j += 1
            else:
                raise SyntaxError('unterminated string literal', ('<apl>', line, 1, source.splitlines()[line - 1]))
            # Prefix letters already emitted belong to the literal too.
            before = ''.join(out)
            match = re.search(r'(?<!\w)([rRuUbBfF]{1,2})$', before)
            literal_prefix = ''
            if match:
                literal_prefix = match.group(1)
                joined = before[:-len(literal_prefix)]
                out = [joined]
            key = prefix + str(len(values)) + '_END_'
            literal = source[i:j]
            if not literal_prefix:
                bad = unsupported_spec(literal)
                if bad is not None:
                    raise ValueError(
                        f"unsupported format spec '{bad[0]}' in '{bad[1]}'")
            formatted = _promote_for_format(literal_prefix, literal)
            if formatted is not None:
                literal_prefix = 'f'
                literal = formatted
            elif _wants_interpolation(literal_prefix, literal):
                literal_prefix = 'f'
            if literal_prefix.lower() in ("r", "b"):
                # raw and bytes literals keep Python's own rules
                values[key] = literal_prefix + literal
            else:
                values[key] = literal_prefix + _normalize_escapes(literal)
            out.append(key)
            line += literal.count('\n')
            i = j
            continue
        out.append(ch)
        if ch == '\n':
            line += 1
            origins.append(line)
        i += 1
    return ''.join(out), values, origins


def restore(code, values):
    for key, literal in values.items():
        if re.match(r"(?i)^f[\"']", literal):
            from core.runner.inline_replacer import _inline_replace
            literal = _inline_replace(literal)
        code = code.replace('# ' + key, literal) if literal.startswith('#') else code.replace(key, literal)
    return code


def source_line(code, generated_line):
    current = 1
    for line in code.splitlines()[:generated_line]:
        match = MARKER.match(line)
        if match:
            current = int(match.group(1))
    return current


def read_source(path):
    """يقرأ ملف APL كنص UTF-8 وبيشيل BOM لو موجود.

    Notepad على ويندوز بيكتب BOM في أول الملف، وده كان بيطلع
    "invalid non-printable character U+FEFF" بدل ما البرنامج يشتغل.
    """
    data = Path(path).read_bytes()
    text = data.decode("utf-8-sig")
    # سطور ويندوز (CRLF) بتخلي المدقق شايف مسافة زيادة في آخر كل سطر.
    return text.replace("\r\n", "\n").replace("\r", "\n")
