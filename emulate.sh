#!/bin/bash
# CEPAS Card Emulator — one-click wrapper around tools/cepas_emulate.py.
# Usage: ./emulate.sh [PUPI]      (default: the user's school card DC5984D9)
#
# Delegates to the Python tool so there is one code path for ATQB building,
# CLI-path resolution (tools/_chameleon, no /tmp dependency) and input validation.
set -euo pipefail
PUPI="${1:-DC5984D9}"
exec python3 "$(dirname "$0")/tools/cepas_emulate.py" emulate "$PUPI"
