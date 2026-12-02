#!/bin/sh
cd "$(dirname "$0")"
export PYTHONPATH=src
(sleep 1; xdg-open http://127.0.0.1:8000 2>/dev/null || open http://127.0.0.1:8000) &
python3 -m sgb web
