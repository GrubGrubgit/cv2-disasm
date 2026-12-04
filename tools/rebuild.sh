#!/bin/sh
# Full disassembly + reassembly pipeline for CV2 (USA) (cv2-usa.nes).
# Exits nonzero on any parity failure. Usage: rebuild.sh (run from repo root)
set -e
D="$(cd "$(dirname "$0")/.." && pwd)"
SUF="cv"
if [ -n "$SUFFIX" ]; then SUF="$SUFFIX"; fi
R="$D/../work/roms-new/cv2-usa.nes"
if [ -n "$ROM" ]; then R="$ROM"; fi
W="$D/../work/banks-$SUF"
# 6502x post-process: jam/ahx/DOP-TOP -> byte-exact .byte, minimal-width
# abs operands get explicit a: (ca65 canonicalizes some unofficial opcodes,
# so the raw da65 output would reassemble to different bytes).
fixup_65x() {
  if [ "$1" = 7 ]; then BB="C000"; else BB="8000"; fi
  python3 "$D/tools/fixup_65x.py" "$W/prg${1}_auto.s" "$W/prg${1}.bin" "$BB"
}
INFODIR="$D/info"
if [ "$SUF" != "cv" ]; then INFODIR="$D/info-$SUF"; fi
mkdir -p "$INFODIR"
echo "== split =="
python3 "$D/tools/split_rom.py" "$R" "$W"
TDIR="$D/tentries"
if [ "$SUF" != "cv" ]; then TDIR="$D/tentries-$SUF"; fi
for i in 0 1 2 3 4 5 6 7; do
  if [ -f "$TDIR/prg${i}.tentries" ]; then
    cp "$TDIR/prg${i}.tentries" "$W/prg${i}.bin.tentries"
  fi
done
echo "== banks 0-6 =="
for i in 0 1 2 3 4 5 6; do
  python3 "$D/tools/harvest.py" "$W/prg${i}.bin" 8000 > /dev/null
  E=$(cat "$W/prg${i}.bin.entries")
  if [ -f "$W/prg${i}.bin.tentries" ]; then E="$E $(cat "$W/prg${i}.bin.tentries")"; fi
  EXCL=""
  python3 "$D/tools/analyze.py" "$W/prg${i}.bin" 8000 $E $EXCL --info "$INFODIR/prg${i}_auto.info" | head -n 1
  da65 --start-addr '$8000' --info "$INFODIR/prg${i}_auto.info" "$W/prg${i}.bin" -o "$W/prg${i}_auto.s"
  fixup_65x "$i"
  ca65 --cpu 6502x "$W/prg${i}_auto.s" -o "$W/prg${i}_auto.o"
  ld65 -C "$D/cfg/bank8000.cfg" -o "$W/prg${i}_auto.bin" "$W/prg${i}_auto.o"
  cmp "$W/prg${i}_auto.bin" "$W/prg${i}.bin" && echo "PARITY-OK-prg${i}"
done
echo "== collect fixed-bank refs =="
python3 - > "$W/fixed_entries.txt" <<PYEOF
import sys
sys.path.insert(0, '$D/tools')
import analyze as A
W = '$W/'
allc = set()
for i in range(7):
    e = open(W + 'prg%d.bin.entries' % i).read().split()
    d = open(W + 'prg%d.bin' % i, 'rb').read()
    st, ex = A.descend(d, 0x8000, [int(x, 16) for x in e])
    for t in ex:
        if 0xC000 <= t <= 0xFFFF:
            allc.add(t)
open(W + 'fixed_entries.txt', 'w').write(' '.join('%04X' % t for t in sorted(allc)))
import sys as _s
print('fixed refs:', len(allc), file=_s.stderr)
PYEOF
echo "== bank 7 =="
python3 "$D/tools/harvest.py" "$W/prg7.bin" C000 > /dev/null
(tr ' ' '\n' < "$W/prg7.bin.entries"; echo; tr ' ' '\n' < "$W/fixed_entries.txt"; echo; if [ -f "$W/prg7.bin.tentries" ]; then tr ' ' '\n' < "$W/prg7.bin.tentries"; echo; fi) | grep -v '^$' | sort -u | tr '\n' ' ' > "$W/bank7_entries.txt"
E=$(cat "$W/bank7_entries.txt")
python3 "$D/tools/analyze.py" "$W/prg7.bin" C000 $E --info "$INFODIR/prg7_auto.info" --vword FFFA FFFF | head -n 1
da65 --start-addr '$C000' --info "$INFODIR/prg7_auto.info" "$W/prg7.bin" -o "$W/prg7_auto.s"
fixup_65x 7
ca65 --cpu 6502x "$W/prg7_auto.s" -o "$W/prg7_auto.o"
ld65 -C "$D/cfg/prg7.cfg" -o "$W/prg7_auto.bin" "$W/prg7_auto.o"
cmp "$W/prg7_auto.bin" "$W/prg7.bin" && echo "PARITY-OK-prg7"
echo "== full ROM =="
python3 - <<PYEOF
hdr = open('$R', 'rb').read()[:16]
parts = [hdr]
for i in range(8):
    parts.append(open('$W/prg%d_auto.bin' % i, 'rb').read())
parts.append(open('$W/chr.bin', 'rb').read())
out = b''.join(parts)
open('$W/../rebuilt-$SUF.nes', 'wb').write(out)
print('rebuilt bytes:', len(out))
PYEOF
cmp "$W/../rebuilt-$SUF.nes" "$R" && echo "ROM-PARITY-OK"
