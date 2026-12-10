#!/usr/bin/env bash
# Builds cc65 V2.19 (ca65, ld65, da65) into ~/.local, no sudo needed.
set -euo pipefail
VERSION=V2.19
SRC="$HOME/.local/src/cc65"
if [ ! -d "$SRC/.git" ]; then
  git clone --depth 1 --branch "$VERSION" https://github.com/cc65/cc65 "$SRC"
fi
git -C "$SRC" describe --tags --exact-match | grep -qx "$VERSION"
# Only the tools are needed, not the target libraries
# (their parallel build fails on a race in ar65).
make -C "$SRC" bin -j"$(nproc)"
mkdir -p "$HOME/.local/bin"
for tool in ca65 ld65 da65 od65 ar65; do
  install -m755 "$SRC/bin/$tool" "$HOME/.local/bin/$tool"
done
"$HOME/.local/bin/ca65" --version
