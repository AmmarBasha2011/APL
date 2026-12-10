#!/usr/bin/env bash
# إعادة بناء بيئة فحص الاستيراد (كانت في ~/rsvenv).
#
# البيئة دي كانت مسطّبة فيها كل حزم الكتالوج اللي بيلفها APL، عشان نشوف
# أي مكتبة بتتكسر عند الاستيراد. اتشالت يوم 2026-12-10 بعد ما وصلت 35.6 جيجا
# والقرص كان فوق الحد، والوصفة دي بتعيدها زي ما كانت.
#
# اللي بنت البيئة: uv 0.13.8 مع CPython 3.11، من غير pip.
# المسار: ~/rsvenv (غيّره بـ SMOKE_VENV=/path).
#
#   bash tools/make_smoke_venv.sh
#
# الملف اللي جنبه smoke-venv-requirements.txt فيه نفس الحزم بالإصدارات
# اللي كانت مسطّبة ساعتها (3832 حزمة). لو البيئة موجودة، السكربت مابيعملش حاجة.
set -euo pipefail

VENV="${SMOKE_VENV:-$HOME/rsvenv}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REQ="$HERE/smoke-venv-requirements.txt"

if [ -x "$VENV/bin/python" ]; then
  echo "البيئة موجودة: $VENV"
  exit 0
fi

uv venv --python 3.11 "$VENV"
uv pip install --python "$VENV/bin/python" -r "$REQ"
echo "تم: $VENV"
