#!/bin/bash
# The window's checks on a Mac (mac/checks/WindowCheck.swift): its rules and the real window, made but never shown.
# (a) nothing of the page under the four buttons, (b) shrinking and growing back, (c) the compact button there and
# back, (d) no frame in full screen. Run before pushing a change to mac/.
set -euo pipefail
cd "$(dirname "$0")/.."
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT
swiftc -swift-version 5 -parse-as-library mac/window/*.swift mac/checks/WindowCheck.swift \
  -framework AppKit -framework WebKit -o "$out/window-check"
"$out/window-check"
