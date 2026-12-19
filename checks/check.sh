#!/usr/bin/env bash
# Définition de « terminé » du projet.
# Sort en 0 si tout passe, non-zéro sinon. Affiche clairement ce qui échoue :
# le juge de /goal ne voit que cette sortie.
set -uo pipefail
cd "$(dirname "$0")/.."

FAIL=0
step() {
  local name="$1"; shift
  echo "▶ $name"
  if "$@"; then
    echo "  ✅ $name"
  else
    echo "  ❌ $name"
    FAIL=1
  fi
}

# --- Étapes (à adapter à la stack) ---
step "Lint" uv run ruff check .
step "Format" uv run ruff format --check .
step "Tests" uv run pytest -q
step "Types du site" npm --prefix web run -s typecheck

echo
if [ "$FAIL" -eq 0 ]; then
  echo "CHECK: PASS"
else
  echo "CHECK: FAIL"
fi
exit "$FAIL"
