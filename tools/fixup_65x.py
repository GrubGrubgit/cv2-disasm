#!/usr/bin/env python3
"""fixup_65x.py: post-process da65 --cpu 6502x output.
1. `jam` (any KIL opcode) -> `.byte $XX` w/ true ROM byte (ca65 renders
   every `jam` as $02, corrupting non-$02 KILs like $F2).
2. `ahx` -> `.byte ...` from ROM (ca65 6502x has no AHX mnemonic).
3. Minimal-width absolute operands (`lax $C4` for a 3-byte abs) get an
   explicit `a:` override so ca65 AND lift.op_len size them absolute.
Usage: fixup_65x.py ASM_S ROM_BIN BASE_HEX. Rewrites ASM_S in place.
Fails loudly on any address discontinuity or length surprise.
"""
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze as A
# analyze.LEN mis-sizes some 6502x absolute-indexed unofficial RMW (lists the
# abs,Y forms $1B/$3B/$5B/$DB/$FB as 2 bytes instead of 3) and omits the
# abs,X forms ($1F/$3F/$5F/$7F/$DF) and $93 entirely. The walk below needs
# da65-compatible (correct) lengths, so it corrects a private copy here.
# analyze.py itself is intentionally left untouched (range churn is a
# separate, bigger change; see PORTING.md).
LEN = dict(A.LEN)
for _3 in (0x1B, 0x3B, 0x5B, 0xDB, 0xFB, 0x1F, 0x3F, 0x5F, 0x7F, 0xDF,
           0x1C, 0x5C, 0x7C, 0x7B, 0xDC, 0xFC):
    LEN[_3] = 3
for _2 in (0x93, 0x13, 0x33, 0x53, 0xC3, 0xD3, 0xF3):
    LEN[_2] = 2
_missing = [b for b in range(256) if b not in LEN]
assert not _missing, 'LEN still missing: ' + ' '.join('%02X' % b for b in _missing)
HEX = '0123456789ABCDEFabcdef'
BR = set(['bne', 'beq', 'bcc', 'bcs', 'bpl', 'bmi', 'bvs', 'bvc'])
IMP1 = set(['tax', 'tay', 'txa', 'tya', 'tsx', 'txs', 'inx', 'dex', 'iny',
            'dey', 'clc', 'sec', 'cli', 'sei', 'cld', 'sed', 'clv', 'nop',
            'pha', 'php', 'pla', 'plp', 'rts', 'rti', 'brk'])
def labaddr(nm):
    t = nm.strip()
    if t.startswith('entry_'):
        t = t[6:]
    elif t.startswith('L'):
        t = t[1:]
    else:
        raise AssertionError('bad label for addr: ' + nm)
    assert len(t) == 4 and all(c in HEX for c in t), 'bad label: ' + nm
    return int(t, 16)
def main():
    s_path, bin_path, base = sys.argv[1], sys.argv[2], int(sys.argv[3], 16)
    rom = open(bin_path, 'rb').read()
    n = len(rom)
    lines = open(s_path).read().splitlines()
    cur = base  # da65 starts at segment start; leading .byte is normal
    njam = nahx = nnop = neb = 0
    na = 0
    out = []
    for ln in lines:
        code, sep, cmt = ln.partition(';')
        cmt = (sep + cmt) if sep else ''
        s = code.strip()
        if ':=' in code:
            out.append(ln)
            continue
        rest = None
        if s.startswith('.') and not (s.startswith('.byte') or s.startswith('.word')):
            out.append(ln)
            continue
        if code and code[0] not in (' ', chr(9)) and ':' in s:
            nm, rr = s.split(':', 1)
            nm = nm.strip()
            try:
                la = labaddr(nm)
            except AssertionError as e:
                raise AssertionError('unparseable label line: ' + ln)
            assert la == cur, 'label %s at %04X but walk at %04X' % (nm, la, cur)
            cur = la
            rest = rr.strip()
            if not rest:
                out.append(ln)
                continue
            # split `LABEL: body` into a label line plus a normal body line
            # (da65 emits these; dropping the label dangles all refs to it)
            out.append(nm + ':')
            indent = '        '
            s = rest
        else:
            indent = None
        if rest is None and not s:
            out.append(ln)
            continue
        if rest is not None and rest.startswith('.'):
            s_dot = rest
            if s_dot.startswith('.byte'):
                vals = [t.strip() for t in s_dot.split(None, 1)[1].split(',')]
                cur += len(vals)
            elif s_dot.startswith('.word'):
                vals = [t.strip() for t in s_dot.split(None, 1)[1].split(',')]
                cur += 2 * len(vals)
            out.append(indent + s + cmt)
            continue
        if s.startswith('.'):
            if s.startswith('.byte'):
                vals = [t.strip() for t in s.split(None, 1)[1].split(',')]
                cur += len(vals)
            elif s.startswith('.word'):
                vals = [t.strip() for t in s.split(None, 1)[1].split(',')]
                cur += 2 * len(vals)
            out.append(ln)
            continue
        off = cur - base
        assert 0 <= off < n, 'addr out of ROM: %04X' % cur
        opb = rom[off]
        assert opb in LEN, 'no LEN for ROM byte %02X at %04X (asm: %s)' % (opb, cur, s)
        L = LEN[opb]
        p = s.split(None, 1)
        op = p[0]
        arg = p[1].strip() if len(p) > 1 else ''
        rewrote = False
        if op == 'jam':
            assert (opb & 0x0F) == 2 and L == 1, 'jam/ROM mismatch at %04X: %02X' % (cur, opb)
            out.append('        .byte   $%02X%s' % (opb, (' ; was: ' + s) if not cmt else ' ' + cmt.strip() + ' (was: ' + s + ')'))
            cur += 1
            njam += 1
            continue
        # da65 prints every implied NOP ($1A/$3A/$5A/$7A/$DA/$FA as well as
        # $EA) and every DOP/TOP ($80/$82/$89/..., $04/$44/..., $14/$34/...,
        # $1C/$3C/...) as `nop`; ca65 renders each form as its canonical
        # opcode ($EA / $80 / $04 / $14 / $1C), corrupting ROM bytes.
        # Only $EA and unique-$0C `a:`-abs keep mnemonics; rest -> .byte.
        if op == 'sbc' and arg.startswith('#') and opb == 0xEB:
            bs = ','.join('$%02X' % rom[off + k] for k in range(L))
            out.append('        .byte   %s ; was: %s' % (bs, s))
            cur += L
            neb += 1
            continue
        if op == 'nop' and not (arg in ('', 'a') and opb == 0xEA):
            if not arg.startswith('a:'):
                bs = ','.join('$%02X' % rom[off + i] for i in range(L))
                out.append('        .byte   %s ; was: %s' % (bs, s))
                cur += L
                nnop += 1
                continue
            assert opb == 0x0C, 'a:-nop not TOP abs at %04X: %02X' % (cur, opb)
        if op == 'ahx':
            bs = ','.join('$%02X' % rom[off + i] for i in range(L))
            out.append('        .byte   %s ; was: %s' % (bs, s))
            cur += L
            nahx += 1
            continue
        if op in ('jsr', 'jmp'):
            assert L == 3, 'len surprise %s at %04X' % (s, cur)
        elif op in BR:
            assert L == 2, 'len surprise %s at %04X' % (s, cur)
        elif (op in IMP1 and not (op == 'nop' and arg not in ('', 'a'))) or arg in ('', 'a'):
            assert L == 1, 'len surprise %s at %04X' % (s, cur)
        elif arg.startswith('#') or arg.startswith('('):
            assert L == 2, 'len surprise %s at %04X' % (s, cur)
        else:
            base_txt = arg[:-2].strip() if arg.lower().endswith(',x') or arg.lower().endswith(',y') else arg
            m = re.fullmatch(r'\$([0-9A-Fa-f]{1,8})', base_txt)
            if L == 3 and m and len(m.group(1)) <= 2 and not arg.startswith('a:'):
                parts = s.split(None, 1)
                s = parts[0] + ' a:' + parts[1]
                na += 1
                rewrote = True
            elif L == 3 and re.fullmatch(r'\$([0-9A-Fa-f]{3,8})', base_txt):
                pass
            elif L == 2 and m and len(m.group(1)) <= 2:
                pass
            elif re.fullmatch(r'(entry_[0-9A-Fa-f]{4}|L[0-9A-Fa-f]{4})([+-].*)?', base_txt):
                pass
            else:
                assert L in (2, 3), 'len surprise %s at %04X' % (s, cur)
        if rest is not None:
            out.append(indent + s + cmt)
        elif rewrote:
            out.append(ln[:len(ln) - len(code)] + s + cmt)
        else:
            out.append(ln)
        cur += L
    open(s_path, 'w').write(chr(10).join(out) + chr(10))
    print('fixup_65x: jam=%d ahx=%d nopbyte=%d ebdup=%d a-added=%d' % (njam, nahx, nnop, neb, na))
if __name__ == '__main__':
    main()
