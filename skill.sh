#!/usr/bin/env sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
SKILL_SRC="$ROOT_DIR/skills/preflight-build-or-borrow"
TARGET_ROOT="${CODEX_HOME:-$HOME/.codex}/skills"
TARGET_DIR="$TARGET_ROOT/preflight-build-or-borrow"

print_help() {
  cat <<EOF
Preflight skill helper

Usage:
  ./skill.sh install      Copy the skill into the default Codex skills directory
  ./skill.sh path         Print the source skill path
  ./skill.sh examples     List bundled example files
  ./skill.sh help         Show this message
EOF
}

command="${1:-help}"

case "$command" in
  install)
    mkdir -p "$TARGET_ROOT"
    rm -rf "$TARGET_DIR"
    cp -R "$SKILL_SRC" "$TARGET_DIR"
    printf 'Installed to %s\n' "$TARGET_DIR"
    ;;
  path)
    printf '%s\n' "$SKILL_SRC"
    ;;
  examples)
    find "$ROOT_DIR/examples" -maxdepth 1 -type f | sort
    ;;
  help|--help|-h)
    print_help
    ;;
  *)
    print_help
    exit 1
    ;;
esac
