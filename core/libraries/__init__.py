"""APL library compatibility API, backed by the unified registry."""
from .registry import ENTRIES, loaded, module
from . import lazy
lazy.install()



def __getattr__(name):
    """Load installed libraries on first use: a program that never touches one
    should not pay to import every library the user ever installed."""
    if name == 'LIBRARIES':
        # مكتبة مش قادرة تتحمّل بتتخطى بدل ما توقف كل البرامج.
        value = {entry['name']: mod for entry in ENTRIES
                 if (mod := loaded(entry)) is not None}
    else:
        entry = next((item for item in ENTRIES if item['module'] == name), None)
        if entry is None:
            raise AttributeError(f"module 'core.libraries' has no attribute {name!r}")
        value = module(entry)
    globals()[name] = value
    return value


def get_all_funcs():
    """Return a dict of {pattern_name: (funcs_dict, pattern, import_info)}"""
    result = {}
    for name, mod in __getattr__('LIBRARIES').items():
        pattern_name = name.upper() + "_PATTERN"
        result[name] = {
            "funcs": getattr(mod, name.upper() + "_FUNCS"),
            "pattern": getattr(mod, pattern_name),
            "import_name": mod.IMPORT_NAME,
            "import_check": mod.IMPORT_CHECK,
            "import_statement": mod.IMPORT_STATEMENT,
        }
    return result

def get_all_help():
    """Return help text lines for all libraries"""
    lines = []
    for name, mod in __getattr__('LIBRARIES').items():
        lines.append(f"# {name} library")
        for help_line in mod.HELP:
            lines.append(help_line)
        lines.append("")
    return lines

