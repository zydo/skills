#!/bin/sh
# Render HTML to PNG with agent-browser.
#
#   ./render.sh page.html out.png [width]
#
# Width defaults to 1000 CSS px. A full-page viewport at 2x is returned tiled
# by the compositor, so the page is captured in short slices and stitched.
set -eu

html=$1
out=${2:-${html%.html}.png}
width=${3:-1000}

case $html in
  /*) abs=$html ;;
  *) abs=$(cd "$(dirname "$html")" && pwd)/$(basename "$html") ;;
esac

# Ignore configuration that could attach to an existing browser or profile.
tmp=$(mktemp -d)
session="font-${tmp##*/}"
unset AGENT_BROWSER_SESSION_NAME AGENT_BROWSER_RESTORE AGENT_BROWSER_PROFILE \
  AGENT_BROWSER_AUTO_CONNECT AGENT_BROWSER_CDP AGENT_BROWSER_PROVIDER AGENT_BROWSER_STATE
printf '{}\n' > "$tmp/config.json"
browser() {
  agent-browser --session "$session" --config "$tmp/config.json" "$@"
}
cleanup() {
  browser close >/dev/null 2>&1 || true
  rm -rf "$tmp"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM

scale=2
if [ "$width" -gt 1200 ]; then
  scale=1
fi
slice=700

browser open "file://$abs" >/dev/null
browser set viewport "$width" "$slice" "$scale" >/dev/null
browser eval 'document.head.insertAdjacentHTML("beforeend","<style>::-webkit-scrollbar{display:none}html{scrollbar-width:none}</style>")' >/dev/null || true
if ! result=$(browser eval --stdin < "$(dirname "$0")/check-fonts.js") || [ "$result" != true ]; then
  echo "warning: unverified fonts, check for fallback in the PNG ($result)" >&2
fi
height=$(browser eval "document.body.scrollHeight" | tail -1 | tr -d '" ')

# A viewport sized to the full page at 2x comes back tiled. Short pages stay
# in the slice viewport and are cropped. Without magick, fall back to 1x.
if ! command -v magick >/dev/null 2>&1; then
  echo "warning: stitching needs magick; captured at 1x to avoid a tiled image" >&2
  browser set viewport "$width" "$height" 1 >/dev/null
  browser screenshot "$out" >/dev/null
  echo "$out"
  exit 0
fi
if [ "$height" -le "$slice" ]; then
  browser screenshot "$out" >/dev/null
  magick "$out" -crop "x$(((height + 8) * scale))+0+0" +repage "$out"
  echo "$out"
  exit 0
fi

y=0
i=0
while [ "$y" -lt "$height" ]; do
  browser eval "window.scrollTo(0, $y)" >/dev/null
  shot="$tmp/$(printf '%03d' "$i").png"
  browser screenshot "$shot" >/dev/null
  remain=$((height - y))
  if [ "$remain" -lt "$slice" ]; then
    keep=$(((remain + 8) * scale))
    magick "$shot" -gravity South -crop "x${keep}+0+0" +repage "$shot"
  fi
  y=$((y + slice))
  i=$((i + 1))
done
magick "$tmp"/*.png -append "$out"
echo "$out"
