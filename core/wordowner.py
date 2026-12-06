"""مين بيوفّر الكلمة فعلًا لما أكتر من مكتبة مسطبة تعرّفها.

كل مكتبة مسطبة بتحقن كلماتها في الكود بالترتيب اللي `registry.ENTRIES` بيرجّعه،
وأول مكتبة بتستبدل الكلمة هي اللي بتكسب: اللي بعدها بيدوّر على الكلمة فمش
بيلاقيها. فلو مكتبتين عرّفوا نفس الكلمة، المستخدم لازم يعرف مين اللي اشتغل
فعلًا وإزاي يوصل للتانية بالاسم الكامل.
"""
from __future__ import annotations


def owners(word):
    """المكتبات المسطبة اللي بتعرّف الكلمة، بترتيب التطبيق (الأول بيكسب)."""
    word = (word or '').strip()
    if not word:
        return []
    from core import wordhelp
    from core.libraries import registry
    found = []
    for entry in registry.ENTRIES:
        table, target = wordhelp.find(word, wordhelp.rows(entry))
        if not target:
            continue
        found.append({'library': entry.get('name') or entry.get('module') or '',
                      'module': entry.get('module') or '',
                      'table': table, 'target': target})
    return found


def winner(word):
    """المكتبة اللي الكلمة بتتحول ليها فعلًا، أو None."""
    found = owners(word)
    return found[0] if found else None


def explain(word, out=print):
    """يطبع مين بيكسب ومين بيتغطّى. بيرجع عدد المكتبات اللي بتعرّف الكلمة."""
    found = owners(word)
    if len(found) < 2:
        return len(found)
    names = '، '.join(item['library'] for item in found)
    out(f'  الكلمة دي موجودة في {len(found)} مكتبات مسطبة: {names}.')
    first = found[0]
    out(f'  اللي بيشتغل فعلًا: {first["library"]} (بتتحول لـ {first["target"]}).')
    for item in found[1:]:
        out(f'  للوصول لمكتبة {item["library"]} اكتب الاسم الكامل: {item["target"]}')
    return len(found)
