#!/bin/bash
# Publishes the working copy of the site to the preview site, then screenshots each changed area
# as it was on main (before) and as it is now (after).
# Usage, from the repo root:  bash _updates/preview.sh [base]   (base defaults to main)
# Prints the preview link and the screenshot paths.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
BASE=${1:-main}
PREVIEW=https://peteowen78.github.io/afterglow-preview/
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
WORK=$(mktemp -d)
SHOTS="${TMPDIR:-/tmp}/afterglow-shots"; rm -rf "$SHOTS"; mkdir -p "$SHOTS"

# 1. Copy the site into the preview repo, marked so it can't be mistaken for (or indexed as) the real site.
git clone -q --depth 1 https://github.com/peteowen78/afterglow-preview.git "$WORK/pv"
rsync -a --delete --exclude .git --exclude .nojekyll --exclude CNAME --exclude _updates --exclude .claude \
  --exclude .gitignore --exclude .DS_Store ./ "$WORK/pv/"
python3 - "$WORK/pv/index.html" <<'EOF'
import sys
p = sys.argv[1]; s = open(p, encoding='utf-8').read()
s = s.replace('<head>', '<head>\n<meta name="robots" content="noindex, nofollow">', 1)
s = s.replace('<body>', '<body>\n<div style="position:fixed;left:0;right:0;bottom:0;z-index:9999;background:#ffd400;color:#000;text-align:center;font:600 14px/1 sans-serif;padding:8px">PREVIEW: not live yet</div>', 1)
open(p, 'w', encoding='utf-8').write(s)
EOF
cd "$WORK/pv"
git add -A
if git diff --cached --quiet; then
  echo "Preview already up to date."
else
  git commit -qm "Preview $(date '+%Y-%m-%d %H:%M')"
  git push -q origin main
  SHA=$(git rev-parse HEAD)
  # 2. Wait (up to 5 minutes) for GitHub Pages to publish this exact version.
  for _ in $(seq 1 30); do
    STATUS=$(gh api repos/peteowen78/afterglow-preview/pages/builds/latest --jq '.status + " " + .commit')
    [ "$STATUS" = "built $SHA" ] && break
    case "$STATUS" in errored*) echo "Preview build failed: $STATUS"; exit 1;; esac
    sleep 10
  done
  [ "$STATUS" = "built $SHA" ] || { echo "Preview still building after 5 minutes: $STATUS"; exit 1; }
fi
cd - >/dev/null

# 3. Screenshot each changed area, before (base version) and after (working copy).
# Headless Chrome won't reliably scroll to a section, so each shot is a copy of the page
# with every other section hidden, rendered from local files.
AREAS=$(python3 - "$BASE" "$SHOTS" "$PWD" <<'EOF'
import re, subprocess, sys
base, shots, root = sys.argv[1:]
R = re.compile(r'<!-- EDITABLE:([\w-]+) -->(.*?)<!-- /EDITABLE:\1 -->', re.S)
pages = {'before': subprocess.run(['git', 'show', base + ':index.html'], capture_output=True, text=True, check=True).stdout,
         'after': open('index.html', encoding='utf-8').read()}
old, new = dict(R.findall(pages['before'])), dict(R.findall(pages['after']))
SECTION = {'event-times': '.hero', 'about': '#about', 'pillars': '#about'}
changed = [k for k in new if new[k] != old.get(k)]
for area in changed:
    keep = SECTION.get(area, '#' + area)
    css = f'<style>body>header,body>footer,main>*:not({keep}){{display:none!important}}</style>'
    for side, html in pages.items():
        html = html.replace('<head>', f'<head><base href="file://{root}/">', 1).replace('</head>', css + '</head>', 1)
        open(f'{shots}/{area}-{side}.html', 'w', encoding='utf-8').write(html)
print(' '.join(changed))
EOF
)
for a in $AREAS; do
  for side in before after; do
    "$CHROME" --headless=new --hide-scrollbars --force-prefers-reduced-motion --allow-file-access-from-files \
      --window-size=1280,900 --virtual-time-budget=4000 \
      --screenshot="$SHOTS/$a-$side.png" "file://$SHOTS/$a-$side.html" >/dev/null 2>&1
  done
done
echo "PREVIEW: $PREVIEW"
echo "CHANGED AREAS: ${AREAS:-none}"
ls "$SHOTS"/*.png 2>/dev/null | sed 's/^/SCREENSHOT: /' || true
rm -rf "$WORK"
