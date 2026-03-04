#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_EXE="${PROJECT_ROOT}/.venv/bin/python"

if [[ ! -x "${PYTHON_EXE}" ]]; then
  echo "Python executable not found: ${PYTHON_EXE}" >&2
  exit 1
fi

cd "${PROJECT_ROOT}"
export PYTHONPATH="src"
"${PYTHON_EXE}" -m jit.main