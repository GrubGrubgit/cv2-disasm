# Toolchain smoke test

Tool: da65 V2.18 (cc65, Termux aarch64) -- same as ng-disasm.

Fixed-bank vectors, both variants (end of prg7):
- NMI   C046
- RESET FFD0
- IRQ   C096

First rebuilds 2026-12-03 (unseeded pipeline, no tentries):
- base: 8/8 PARITY-OK + ROM-PARITY-OK (262160B, sha1 d6b96fd9...f7)
- eng: 8/8 PARITY-OK + ROM-PARITY-OK (262160B, sha1 17280cce...20)
- discovery base: b0 15.0% b1 15.0% b2 0.0% b3 13.8% b4 9.0%
  b5 0.0% b6 0.0% b7 59.3% (fixed refs: 52)
- discovery eng: b0 16.2% b1 19.2% b2 0.0% b3 21.8% b4 9.7%
  b5 3.3% b6 8.7% b7 55.9% (fixed refs: 80)
- static survey: ind-jmp=0 in all banks both variants (computed
  dispatch lives in undiscovered code or uses RTS trampolines --
  fixed-bank helpers + RTS discipline expected, same as NG).
- static mmc1-area writes: base b0=4 b1=1 b4=1 b7=5; eng b0=4
  b1=1 b4=1 b6=2 b7=8 (MMC1 serial idiom to confirm by tracer).
- vectors identical across variants; PRG/CHR diffs per canonical
  translation config (text banks + font; MAP/SRAM code absent).

Conclusion: dumps genuine, da65+ca65/ld65 chain usable (full ROM
rebuilds byte-identical via make for both variants). MMC1, no SRAM.
