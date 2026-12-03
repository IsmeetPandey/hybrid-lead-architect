#!/usr/bin/env bash
set -euo pipefail

echo "=================================================="
echo "      Installing Hybrid Lead Architect v1.0.0     "
echo "=================================================="

if ! command -v python3 &>/dev/null; then
    echo "Error: python3 is required." >&2
    exit 1
fi

if [ -d "$HOME/.gemini/config/skills" ]; then
    TARGET_DIR="$HOME/.gemini/config/skills/hybrid-lead-architect"
    echo "Detected Google Antigravity environment: $TARGET_DIR"
elif [ -d "$HOME/.claude/skills" ]; then
    TARGET_DIR="$HOME/.claude/skills/hybrid-lead-architect"
    echo "Detected Claude Code environment: $TARGET_DIR"
else
    TARGET_DIR="$HOME/.hybrid-lead-architect"
    echo "Installing to user home: $TARGET_DIR"
fi

mkdir -p "$TARGET_DIR/scripts" "$TARGET_DIR/templates"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cp -f "$SCRIPT_DIR/SKILL.md" "$TARGET_DIR/SKILL.md"
cp -rf "$SCRIPT_DIR/scripts/." "$TARGET_DIR/scripts/"
cp -rf "$SCRIPT_DIR/templates/." "$TARGET_DIR/templates/"

echo "Hybrid Lead Architect installed to $TARGET_DIR"
echo "Optional Excel support: pip install openpyxl"
echo "Open Antigravity and say 'create' or connect your lead sheet link!"
