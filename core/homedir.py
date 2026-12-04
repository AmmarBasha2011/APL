"""مجلد البيت، مع بدائل.

`Path.home()` بيرمي RuntimeError ("Could not determine home directory") لما
مفيش HOME ولا USERPROFILE، وده بيحصل في بيئات الاختبار اللي بتعزل البيت
بمتغير HOME لوحده على ويندوز. اللغة مالهاش دعوة تقع عشان كده: بندوّر على
أي متغير بيت موجود، ولو مفيش خالص بنستخدم مجلد مؤقت.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path


def home() -> Path:
    try:
        return Path.home()
    except (RuntimeError, KeyError):
        pass
    for variable in ("USERPROFILE", "HOME"):
        value = os.environ.get(variable)
        if value:
            return Path(value)
    drive, rest = os.environ.get("HOMEDRIVE"), os.environ.get("HOMEPATH")
    if drive and rest:
        return Path(drive + rest)
    return Path(tempfile.gettempdir())


def apl_home() -> Path:
    """مجلد APL: APL_HOME لو موجود، وإلا ~/.apl."""
    return Path(os.environ.get("APL_HOME") or (home() / ".apl"))
