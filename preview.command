#!/bin/bash
# Bấm đúp: dựng lại trang rồi mở trong trình duyệt.
cd "$(dirname "$0")" || exit 1
[ -x .venv/bin/python ] || python3 -m venv .venv || exit 1
.venv/bin/python -c "import markdown, yaml, PIL" 2>/dev/null || .venv/bin/pip install -q -r requirements.txt || exit 1
.venv/bin/python build.py && open out/index.html
