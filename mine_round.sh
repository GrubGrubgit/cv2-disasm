#!/bin/sh
# mine_round.sh: mine edges, verify rebuild, auto-delete bulky artifacts.
# Usage: ./mine_round.sh <edge-base>...
# Example: ./mine_round.sh doorall btalk
# For each base it mines work/cv2traces/<base>.edge, runs the full rebuild,
# and only if the rebuild reports ROM-PARITY-OK does it delete the bulky
# artifacts (<base>.edge, <base>W.edge, <base>W.log, <base>.log).
# Tapes and .snp files are always kept: edges are reproducible from tapes.
set -e
D="$(cd "$(dirname "$0")" && pwd)"
if [ "$#" -eq 0 ]; then
  echo "usage: ./mine_round.sh <edge-base>..." 1>&2
  exit 1
fi
for b in "$@"; do
  echo "== $b =="
  python3 "$D/../cv2-recomp/tools/re/mine_edges.py" "$D/../work/cv2traces/$b.edge" "$D/tentries/"
done
echo "== rebuild =="
OUT="$D/../work/cv2traces/rebuild_last.log"
sh "$D/tools/rebuild.sh" 2>&1 | tee "$OUT"
grep -q "ROM-PARITY-OK" "$OUT"
echo "== cleanup =="
for b in "$@"; do
  rm -f "$D/../work/cv2traces/$b.edge" "$D/../work/cv2traces/${b}W.edge" "$D/../work/cv2traces/${b}W.log" "$D/../work/cv2traces/$b.log"
  echo "cleaned $b"
done
df -h /storage/emulated | tail -1
