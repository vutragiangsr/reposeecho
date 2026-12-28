#!/bin/bash
# Bấm đúp: mở trang viết bài trong trình duyệt. Viết xong thì đóng cửa sổ này.
cd "$(dirname "$0")" || exit 1
[ -x .venv/bin/python ] || python3 -m venv .venv || exit 1
.venv/bin/python -c "import markdown, yaml, PIL" 2>/dev/null || .venv/bin/pip install -q -r requirements.txt || exit 1
exec .venv/bin/python editor/server.py
