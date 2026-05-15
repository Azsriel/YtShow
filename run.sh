#!/usr/bin/env bash
# YTShow - Install & Run Script
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  YTShow — YouTube Show Manager"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Check Python
if ! command -v python3 &>/dev/null; then
    echo "❌ Python 3 is required. Install with: sudo apt install python3"
    exit 1
fi

# Check pip
if ! command -v pip3 &>/dev/null; then
    echo "❌ pip3 is required. Install with: sudo apt install python3-pip"
    exit 1
fi

echo "📦 Installing Python dependencies…"
pip3 install --user yt-dlp mpv 2>/dev/null || true

echo "🔍 Checking system dependencies…"

# GTK4 + libadwaita
check_dep() {
    if ! python3 -c "import gi; gi.require_version('$1', '$2'); from gi.repository import $1" 2>/dev/null; then
        echo "  ⚠ Missing: $1 $2"
        echo "  Install with: sudo apt install $3"
        return 1
    else
        echo "  ✓ $1 $2"
    fi
}

check_dep Gtk 4.0 "python3-gi gir1.2-gtk-4.0" || MISSING=1
check_dep Adw 1   "python3-gi gir1.2-adw-1"   || MISSING=1

# libmpv
if python3 -c "import mpv" 2>/dev/null; then
    echo "  ✓ python-mpv"
else
    echo "  ⚠ python-mpv not found (needed for playback)"
    echo "  Install: pip3 install mpv  AND  sudo apt install libmpv-dev"
fi

if [ -n "$MISSING" ]; then
    echo ""
    echo "Install missing dependencies with:"
    echo "  sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 libmpv-dev"
    echo "  pip3 install yt-dlp mpv"
    exit 1
fi

echo ""
echo "🚀 Launching YTShow…"
cd "$SCRIPT_DIR"
python3 main.py "$@"
