# APL Runner Package
#
# The names below used to be imported here, which loaded the whole translator
# (about 2500 regexes) even for a program whose translation was cached. They load
# on first use now (PEP 562).
_EXPORTS = {
    "patterns": ("TYPE_ALIASES", "_TYPE_PATTERN", "_INLINE_FUNCS", "_INLINE_FUNC_PATTERN",
                 "_METHOD_ALIASES", "_METHOD_PATTERN", "_TYPE_NAMES", "_CONSTANTS",
                 "_CONSTANT_PATTERN", "_LOGICAL_PATTERNS", "_KW_ALIASES", "_KW_ALIASES_CALL", "_IO_ALIASES", "_IO_PATTERN"),
    "inline_replacer": ("_inline_replace", "_replace_type_names"),
    "transpiler": ("transpile_line",),
    "main": ("run_file", "transpile_to_code", "run_repl", "print_help"),
}
_WHERE = {name: module for module, names in _EXPORTS.items() for name in names}


def __getattr__(name):
    module = _WHERE.get(name)
    if module is None:
        raise AttributeError(f"module 'core.runner' has no attribute {name!r}")
    import importlib
    value = getattr(importlib.import_module(f"core.runner.{module}"), name)
    globals()[name] = value
    return value


def __dir__():
    return sorted([*globals(), *_WHERE])
