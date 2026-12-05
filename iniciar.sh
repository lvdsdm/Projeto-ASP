#!/usr/bin/env sh
# Use: sh iniciar.sh [abrir|recalcular|testar|instalar] [--nao-abrir]
set -eu
TASK_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
for TASK_PYTHON in python3.12 python3.13 python3 python; do
    if command -v "$TASK_PYTHON" >/dev/null 2>&1 &&
       "$TASK_PYTHON" -c 'import sys; sys.exit(0 if sys.version_info[:2] in ((3,12),(3,13)) else 1)' 2>/dev/null; then
        exec "$TASK_PYTHON" "$TASK_ROOT/iniciar.py" "$@"
    fi
done
printf '%s\n' 'Python 3.12 ou 3.13 não encontrado. Instale Python e o pacote venv da sua distribuição.' >&2
exit 1
