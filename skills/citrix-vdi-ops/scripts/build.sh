#!/bin/bash
# Build VDI automation tools into ~/.local/bin (or $BIN_DIR).
# Requires: Xcode command line tools (swiftc). macOS only.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
BIN_DIR="${BIN_DIR:-$HOME/.local/bin}"
mkdir -p "$BIN_DIR"

swiftc -O "$DIR/vdiwinid.swift" -o "$BIN_DIR/vdiwinid"
swiftc -O "$DIR/vdiact.swift"   -o "$BIN_DIR/vdiact"
swiftc -O "$DIR/ocr.swift"      -o "$BIN_DIR/ocr"
echo "built: $BIN_DIR/{vdiwinid,vdiact,ocr}"
echo "NOTE: grant Screen Recording (screencapture) and Accessibility (CGEvents) to your terminal/agent app."
