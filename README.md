# CV2 (USA) -- disassembly repo

Device-local 6502 disassembly of Castlevania II: Simon's Quest (USA)
(NES, mapper 1/MMC1, no battery). Target: a ca65/ld65-reassemblable
disassembly that rebuilds byte-identical ROM.

ROMs (never committed; live at ../work/roms-new/):
- cv2-usa.nes: 262160B, sha1 d6b96fd98ae480c694a103fe9a5d7d84eeafb6f7
  (base dump; vectors NMI C046 RESET FFD0 IRQ C096)
- cv2-eng-mm1-notrans.nes: 262160B, sha1 17280cce0372c5aa33c591d5726a69293e663204
  (canonical twin variant: Bisqwit retranslation 2.12.1.1, NTSC, English,
  MMC1, MAP off, SRAM off -- translation only; generated ourselves from
  the site patcher onto the base dump, reproducible, known provenance.
  Vectors identical to base. See cv2-recomp HANDOFF for config.)
Both: PRG 8x16KB = 131072B, CHR 16x8KB = 131072B, mapper 1 (MMC1),
no battery. Last 16KB PRG bank fixed at $C000.

Ground truth (external, read-only):
- DataCrystal CV2 RAM map (game modes, transitions, objects table $0300,
  Simon/enemy state, sound regs) -- parsed copy in project notes.
- No DataCrystal ROM map or text table (both 404). No public CV2
  disassembly found (GitHub search empty 2026-12-03); the retranslation
  has no published source (site patcher only). Binary-variant flow only.

Pipeline (tools/rebuild.sh, reproducible from either ROM alone): same
mechanism as ng-disasm -- split_rom.py -> harvest.py -> analyze.py ->
da65 V2.18 -> ca65 -> ld65 -> per-bank cmp -> full ROM cmp. No
game-specific entry seeds yet; bank 7 starts from harvest entries +
fixed-bank refs + iNES vectors. Variant support: SUFFIX/ROM env select
the work dir + source ROM (default SUFFIX=cv base; SUFFIX=cv-eng runs
the retranslation twin into banks-cv-eng + info-cv-eng).

tools/trace/ngtrace.c is the NG MMC1 tracer, copied as the port starting
point (rename to cv2trace + adapt at first use; NOT run for CV2 yet).
