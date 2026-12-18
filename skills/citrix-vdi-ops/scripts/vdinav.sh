#!/bin/bash
# Keyboard-only navigation inside an already focused VDI browser.
set -euo pipefail
umask 077
usage() {
  echo 'usage: vdinav.sh <http(s)://url> [wait_seconds] [--double-return]' >&2
  exit 2
}
[[ $# -ge 1 && $# -le 3 ]] || usage
url=$1
shift
wait_seconds=6
if [[ $# -gt 0 && $1 != --double-return ]]; then
  wait_seconds=$1
  shift
fi
[[ $# -eq 0 || ( $# -eq 1 && $1 == --double-return ) ]] || usage
[[ $wait_seconds =~ ^[0-9]+([.][0-9]+)?$ ]] || usage
[[ $url =~ ^https?://[^/?#[:space:]]+([/?#].*)?$ ]] || usage
[[ ! $url =~ [[:cntrl:][:space:]] ]] || usage
authority=${url#*://}
authority=${authority%%[/?#]*}
[[ $authority != *@* && $authority != *\\* ]] || usage

bin=${BIN_DIR:-"$HOME/.local/bin"}
for tool in "$bin/vdiact" "$bin/vdiwinid" screencapture; do
  command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 1; }
done
wid=$("$bin/vdiwinid")
[[ $wid =~ ^[1-9][0-9]*$ ]] || { echo 'No valid VDI window' >&2; exit 1; }
work=$(mktemp -d "${TMPDIR:-/tmp}/vdinav.XXXXXXXX")
capture="$work/window.png"
trap 'rm -f "$capture"; rmdir "$work" 2>/dev/null || true' EXIT

{
  "$bin/vdiact" key 53
  "$bin/vdiact" key 37 262144  # Ctrl+L selects the current address
  sleep 1
  "$bin/vdiact" type "$url"
  sleep 1
  "$bin/vdiact" key 36
  # A second Return can activate a control on the newly loaded page.
  if [[ $# -eq 1 ]]; then
    sleep 2
    "$bin/vdiact" key 36
  fi
} >&2
sleep "$wait_seconds"
[[ $("$bin/vdiwinid") == "$wid" ]] || { echo 'VDI window changed' >&2; exit 1; }
screencapture -l"$wid" -x -t png "$capture"
[[ -s $capture ]] || { echo 'Empty window capture' >&2; exit 1; }
trap - EXIT
printf '%s\n' "$capture"
