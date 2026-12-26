"""Turn a library's `requires` list into real pip package names.

Older library manifests listed Python import paths (textual.app, PIL.Image,
os, ...) instead of packages. pip cannot install those, and a few of them
(os, email, http...) are even different projects on PyPI. This maps every
entry to the package that provides it: the top-level import name, mapped to
its pip name when they differ, with the standard library dropped.
"""
import re
import sys

# import name -> pip package name, when they differ
IMPORT_TO_PIP = {
    'Crypto': 'pycryptodome', 'PIL': 'pillow', 'attr': 'attrs',
    'bs4': 'beautifulsoup4', 'cv2': 'opencv-python',
    'dateutil': 'python-dateutil', 'dotenv': 'python-dotenv',
    'googleapiclient': 'google-api-python-client', 'jwt': 'PyJWT',
    'markdown': 'Markdown', 'markdown_it': 'markdown-it-py', 'nacl': 'PyNaCl',
    'skimage': 'scikit-image', 'sklearn': 'scikit-learn',
    'telegram': 'python-telegram-bot', 'yaml': 'PyYAML',
    'proto': 'proto-plus', 'acp': 'agent-client-protocol', 'rpds': 'rpds-py',
}
GOOGLE_TO_PIP = {
    'api_core': 'google-api-core', 'auth': 'google-auth',
    'oauth2': 'google-auth', 'protobuf': 'protobuf',
}
_EXTRA_STDLIB = {'annotationlib', 'compression', 'tomllib', 'idlelib',
                 'genericpath', 'ntpath', 'nturl2path', 'posixpath'}
_SPEC = re.compile(r'^([A-Za-z0-9][A-Za-z0-9._-]*)(\[[A-Za-z0-9,._-]+\])?(.*)$')

# Dotted names that are real pip packages, not submodule import paths:
# pip_requirements(["ruamel.yaml"]) must install ruamel.yaml, not "ruamel".
DOTTED_PIP = {'ruamel.yaml', 'ruamel.yaml.cmdline', 'discord.py',
              'backports.zoneinfo', 'backports.cached-property',
              'stomp.py', 'svg.path', 'oslo.utils', 'oslo.config',
              'oslo.serialization'}


def _stdlib():
    names = getattr(sys, 'stdlib_module_names', None)
    return set(names or ()) | _EXTRA_STDLIB


def pip_requirements(requires):
    """Return pip package specs for `requires`: no submodules, no stdlib, no repeats."""
    stdlib = _stdlib()
    result, seen = [], set()
    for item in requires or []:
        if not isinstance(item, str) or not item.strip():
            continue
        match = _SPEC.match(item.strip())
        if not match:
            result.append(item.strip())   # odd spec: leave it for the caller's checks
            continue
        name, extras, rest = match.group(1), match.group(2) or '', match.group(3)
        parts = name.split('.')
        top = parts[0]
        if name.lower() in DOTTED_PIP:
            package = name
        elif top in stdlib:
            continue
        elif top == 'google' and len(parts) > 1:
            package = GOOGLE_TO_PIP.get(parts[1], 'googleapis-common-protos')
        elif len(parts) > 1:
            # Keep the whole dotted name unless the first segment is an import name we know how to
            # translate (PIL.Image -> pillow). Shortening a name we do not recognise is not a guess
            # that helps: oslo.context -> oslo, Mastodon.py -> Mastodon, jaraco.collections ->
            # jaraco are packages that do not exist, so pip finds no solution and the library never
            # installs. All 88 distinct dotted requirement names in the catalog exist on PyPI as
            # written (26 Dec).
            package = IMPORT_TO_PIP.get(top, name)
        else:
            package = IMPORT_TO_PIP.get(top, top)
        spec = package + extras + rest
        key = package.lower().replace('_', '-')
        if key in seen:
            continue
        seen.add(key)
        result.append(spec)
    return result
