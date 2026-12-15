#!/bin/bash
# Start the Kerala dashboard: backend (port 8800) serves API + built frontend.
#   GEE_PROJECT=<company project> bash start.sh      (or GEE_AUTH=key bash start.sh for the Sylithe key)
#   DEV=1 bash start.sh   -> also runs Vite dev server on http://localhost:5180 with hot reload
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
PY=/opt/homebrew/opt/python@3.14/bin/python3.14
if [ ! -d "$HERE/frontend/node_modules" ]; then (cd "$HERE/frontend" && npm install); fi
if [ -n "$DEV" ]; then (cd "$HERE/frontend" && npx vite) & else (cd "$HERE/frontend" && npx vite build >/dev/null); fi
echo "Open http://localhost:${DEV:+5180}${DEV:-8800}"
exec $PY "$HERE/backend/server.py"
