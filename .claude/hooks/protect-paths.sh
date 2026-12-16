#!/usr/bin/env bash
# Hook PreToolUse (matcher: Edit|Write|MultiEdit|NotebookEdit) — bloque l'écriture
# dans les chemins listés dans protected-paths.txt. Exit 2 = bloqué.
HOOK_DIR="$(cd "$(dirname "$0")" && pwd)"
LIST="$HOOK_DIR/protected-paths.txt"
INPUT="$(cat)"

extract() {
  local out=""
  if command -v jq >/dev/null 2>&1; then
    out="$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // .tool_input.notebook_path // empty' 2>/dev/null)"
  fi
  if [ -z "$out" ]; then
    for py in python3 python py; do
      command -v "$py" >/dev/null 2>&1 || continue
      out="$(printf '%s' "$INPUT" | "$py" -c 'import sys,json; t=json.load(sys.stdin).get("tool_input",{}); print(t.get("file_path") or t.get("notebook_path") or "")' 2>/dev/null)" && [ -n "$out" ] && break
    done
  fi
  # Sans jq ni Python : extraction du champ avec sed.
  if [ -z "$out" ]; then
    out="$(printf '%s' "$INPUT" | sed -n 's/.*"file_path"[[:space:]]*:[[:space:]]*"\(\([^"\\]\|\\.\)*\)".*/\1/p' | sed 's/\\"/"/g; s/\\\\/\\/g')"
  fi
  # Repli prudent : si rien n'a pu être extrait, on teste le JSON brut
  # (le hook ne doit jamais laisser passer par simple incapacité à lire l'entrée).
  [ -z "$out" ] && out="$INPUT"
  printf '%s' "$out"
}

FILE="$(extract)"
[ ! -f "$LIST" ] && exit 0
[ -z "$FILE" ] && exit 0

while IFS= read -r pattern || [ -n "$pattern" ]; do
  case "$pattern" in ''|\#*) continue ;; esac
  if printf '%s' "$FILE" | grep -Eq -- "$pattern"; then
    echo "Bloqué par le hook protect-paths.sh : « $FILE » est protégé par la règle « $pattern » (.claude/hooks/protected-paths.txt). Ne modifie pas ce fichier ; demande à l'utilisateur." >&2
    exit 2
  fi
done < "$LIST"
exit 0
