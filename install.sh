#!/usr/bin/env bash
# Universal Installer Script for spotify-control Agent Skill
set -e

echo "=== Spotify Agent Skill Universal Installer ==="
HOME_DIR="$HOME"

TARGETS=(
    "$HOME_DIR/.gemini/config/skills/spotify-control"
    "$HOME_DIR/.codex/skills/spotify-control"
    "$HOME_DIR/.claude/skills/spotify-control"
    "$HOME_DIR/.agents/skills/spotify-control"
)

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

for TARGET in "${TARGETS[@]}"; do
    echo "Installing to: $TARGET"
    mkdir -p "$(dirname "$TARGET")"
    mkdir -p "$TARGET"
    cp -r "$SCRIPT_DIR"/* "$TARGET/"
    chmod +x "$TARGET/scripts/"*.py
done

echo ""
echo "✅ Installation complete across all AI platforms (Antigravity, Codex, Claude Code, Agents)!"
