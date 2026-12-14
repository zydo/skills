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

sessions=$(pgrep -fl agent-browser-darwin | wc -l | tr -d ' ')
if [ "$sessions" -gt 1 ]; then
  agent-browser close --all >/dev/null 2>&1 || true
fi

scale=2
if [ "$width" -gt 1200 ]; then
  scale=1
fi
slice=700

agent-browser open "file://$abs" >/dev/null
agent-browser set viewport "$width" "$slice" "$scale" >/dev/null
agent-browser eval 'document.head.insertAdjacentHTML("beforeend","<style>::-webkit-scrollbar{display:none}html{scrollbar-width:none}</style>")' >/dev/null || true
if ! agent-browser wait --fn "document.fonts.status === 'loaded'" --timeout 20000 >/dev/null 2>&1; then
  echo "warning: webfonts not confirmed loaded; the PNG may show a fallback face" >&2
fi
height=$(agent-browser eval "document.body.scrollHeight" | tail -1 | tr -d '" ')

# A viewport sized to the full page at 2x comes back tiled. Short pages stay
# in the slice viewport and are cropped. Without magick, fall back to 1x.
if ! command -v magick >/dev/null 2>&1; then
  echo "warning: stitching needs magick; captured at 1x to avoid a tiled image" >&2
  agent-browser set viewport "$width" "$height" 1 >/dev/null
  agent-browser screenshot "$out" >/dev/null
  agent-browser close >/dev/null
  echo "$out"
  exit 0
fi
if [ "$height" -le "$slice" ]; then
  agent-browser screenshot "$out" >/dev/null
  magick "$out" -crop "x$(((height + 8) * scale))+0+0" +repage "$out"
  agent-browser close >/dev/null
  echo "$out"
  exit 0
fi

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"; agent-browser close >/dev/null 2>&1 || true' EXIT
y=0
i=0
while [ "$y" -lt "$height" ]; do
  agent-browser eval "window.scrollTo(0, $y)" >/dev/null
  shot="$tmp/$(printf '%03d' "$i").png"
  agent-browser screenshot "$shot" >/dev/null
  remain=$((height - y))
  if [ "$remain" -lt "$slice" ]; then
    keep=$(((remain + 8) * scale))
    magick "$shot" -gravity South -crop "x${keep}+0+0" +repage "$shot"
  fi
  y=$((y + slice))
  i=$((i + 1))
done
magick "$tmp"/*.png -append "$out"
agent-browser close >/dev/null
trap - EXIT
rm -rf "$tmp"
echo "$out"
