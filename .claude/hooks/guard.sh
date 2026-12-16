#!/usr/bin/env bash
# Hook PreToolUse (matcher: Bash) — bloque les commandes listées dans blocked-commands.txt.
# Reçoit le JSON de l'appel d'outil sur stdin. Exit 2 = bloqué (exit 1 ne bloque PAS).
HOOK_DIR="$(cd "$(dirname "$0")" && pwd)"
LIST="$HOOK_DIR/blocked-commands.txt"
INPUT="$(cat)"

extract() {
  local out=""
  if command -v jq >/dev/null 2>&1; then
    out="$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty' 2>/dev/null)"
  fi
  if [ -z "$out" ]; then
    for py in python3 python py; do
      command -v "$py" >/dev/null 2>&1 || continue
      out="$(printf '%s' "$INPUT" | "$py" -c 'import sys,json; print(json.load(sys.stdin).get("tool_input",{}).get("command",""))' 2>/dev/null)" && [ -n "$out" ] && break
    done
  fi
  # Sans jq ni Python : extraction du champ avec sed.
  if [ -z "$out" ]; then
    out="$(printf '%s' "$INPUT" | sed -n 's/.*"command"[[:space:]]*:[[:space:]]*"\(\([^"\\]\|\\.\)*\)".*/\1/p' | sed 's/\\"/"/g; s/\\\\/\\/g')"
  fi
  # Repli prudent : si rien n'a pu être extrait, on teste le JSON brut
  # (le hook ne doit jamais laisser passer par simple incapacité à lire l'entrée).
  [ -z "$out" ] && out="$INPUT"
  printf '%s' "$out"
}

CMD="$(extract)"
[ ! -f "$LIST" ] && exit 0
[ -z "$CMD" ] && exit 0

while IFS= read -r pattern || [ -n "$pattern" ]; do
  case "$pattern" in ''|\#*) continue ;; esac
  if printf '%s' "$CMD" | grep -Eq -- "$pattern"; then
    echo "Bloqué par le hook guard.sh : la commande correspond à la règle « $pattern » (.claude/hooks/blocked-commands.txt). Ne la relance pas ; trouve une autre approche ou demande à l'utilisateur." >&2
    exit 2
  fi
done < "$LIST"
exit 0
