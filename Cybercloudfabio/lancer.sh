#!/bin/sh
set -e
cd "$(dirname "$0")"
echo "Mes tâches cyber sur http://127.0.0.1:8000 (Ctrl+C pour arrêter)"
exec python3 -m http.server 8000 --bind 127.0.0.1
