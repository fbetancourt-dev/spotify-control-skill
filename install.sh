#!/usr/bin/env bash
# Universal POSIX Installer Script (Linux / macOS) for spotify-control Agent Skill
set -e

echo "=== Spotify Agent Skill Universal Installer (Linux & macOS) ==="

HOME_DIR="$HOME"
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# Target platform directories
GEMINI_DIR="$HOME_DIR/.gemini/config/skills/spotify-control"
CODEX_DIR="$HOME_DIR/.codex/skills/spotify-control"
CLAUDE_DIR="$HOME_DIR/.claude/skills/spotify-control"
AGENTS_DIR="$HOME_DIR/.agents/skills/spotify-control"

TARGETS=()

if [ "$#" -eq 0 ]; then
    # Default: Install across all platforms
    TARGETS+=("$GEMINI_DIR" "$CODEX_DIR" "$CLAUDE_DIR" "$AGENTS_DIR")
else
    for arg in "$@"; do
        case $arg in
            --antigravity|--gemini) TARGETS+=("$GEMINI_DIR") ;;
            --codex) TARGETS+=("$CODEX_DIR") ;;
            --claude) TARGETS+=("$CLAUDE_DIR") ;;
            --agents) TARGETS+=("$AGENTS_DIR") ;;
            --all) TARGETS=("$GEMINI_DIR" "$CODEX_DIR" "$CLAUDE_DIR" "$AGENTS_DIR") ;;
            *) echo "Unknown flag: $arg" ;;
        esac
    done
fi

for TARGET in "${TARGETS[@]}"; do
    echo "Installing to: $TARGET"
    mkdir -p "$(dirname "$TARGET")"
    mkdir -p "$TARGET"
    cp -r "$SCRIPT_DIR"/* "$TARGET/"
    chmod +x "$TARGET/scripts/"*.py
done

echo ""
echo "✅ Installation complete across target AI platforms!"
