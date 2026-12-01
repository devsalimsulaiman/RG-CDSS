#!/usr/bin/env sh
# macOS / Linux launcher. Create the environment once with:
#   python3 -m venv .venv && . .venv/bin/activate && python -m pip install -r requirements-lock.txt
cd "$(dirname "$0")" || exit 1
[ -d .venv ] && . .venv/bin/activate
exec python -m streamlit run app.py --server.address 127.0.0.1
