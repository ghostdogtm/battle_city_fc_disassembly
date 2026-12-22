#!/usr/bin/env python3
"""Stage maps and enemies <-> text file.

  python tools/stage_tool.py export [--rom ROM] [--maps FILE] [--force]   ROM -> maps/stages.txt
  python tools/stage_tool.py import [--maps FILE] [--out DIR]             maps/stages.txt -> src/stages/*.inc

export also reads a ROM changed by a level editor, as long as the tables are at their original addresses. It does not
overwrite a maps file with other content unless --force is given.
tools/disasm.py writes the original src/stages/*.inc again: run import after it.

One section per stage: 13 rows of 13 blocks and the 4 enemy groups in the order they appear (20 tanks in total).
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ROM_NAME = 'Battle City (J) [!].nes'
STAGES, MAPS, SIDE, GROUPS, TANKS = 35, 36, 13, 4, 20
ROW_BYTES = 7
AT_TYPES, AT_COUNTS, AT_MAPS = 0xE4EC - 0xC000, 0xE578 - 0xC000, 0xF07A - 0xC000
EMPTY = 13
SYMBOLS = 'rblt#RBLT@~%-.'                   # position = block type (BLOCK_* in tools/labels/const.txt)
TYPES = {0x80: 'basic', 0xA0: 'fast', 0xC0: 'power', 0xE0: 'armor'}
HEADER = '''; Battle City stage maps. Edit, then: python tools/stage_tool.py import, assemble.bat (or: make maps)
;
; .  empty     #  brick     r b l t  brick, only the right / bottom / left / top half
; ~  water     @  steel     R B L T  steel, only the right / bottom / left / top half
; %  trees     -  ice
;
; enemies: 4 groups in the order they appear, 20 tanks in total; types basic, fast, power, armor.
; The game draws the base over the bottom centre and clears the block under every tank that appears
; (top left, top centre, top right; bottom row left and right of the base).
; "demo" is the map of the attract mode (its enemies are those of stage 35).
'''


class StageError(Exception):
    pass


def section_name(k):
    return 'stage %d' % (k + 1) if k < STAGES else 'demo'


def label(k):
    return 'Stage%02d' % (k + 1) if k < STAGES else 'StageDemo'


def from_prg(prg):
    """-> ([(rows, groups or None)], number of blocks changed to the standard form)"""
    stages, normalised = [], 0
    for k in range(MAPS):
        rows = []
        for y in range(SIDE):
            at = AT_MAPS + (k * SIDE + y) * ROW_BYTES
            cells = [n for b in prg[at:at + ROW_BYTES] for n in (b >> 4, b & 15)]
            normalised += sum(c > EMPTY for c in cells[:SIDE]) + (cells[SIDE] != EMPTY)
            rows.append([min(c, EMPTY) for c in cells[:SIDE]])
        groups = None
        if k < STAGES:
            groups = []
            for g in range(GROUPS):
                t, n = prg[AT_TYPES + k * GROUPS + g], prg[AT_COUNTS + k * GROUPS + g]
                if t not in TYPES:
                    raise StageError('%s: enemy type $%02X is not supported' % (section_name(k), t))
                groups.append((t, n))
        stages.append((rows, groups))
    return stages, normalised


def to_text(stages):
    out = [HEADER]
    for k, (rows, groups) in enumerate(stages):
        out.append('[%s]' % section_name(k))
        if groups:
            out.append('enemies: ' + ', '.join('%d %s' % (n, TYPES[t]) for t, n in groups))
        out += [''.join(SYMBOLS[c] for c in row) for row in rows] + ['']
    return '\n'.join(out)


def from_text(text):
    sections, cur = {}, None
    names = {section_name(k): k for k in range(MAPS)}
    types = {v: t for t, v in TYPES.items()}
    for ln, line in enumerate(text.splitlines(), 1):
        line = line.split(';')[0].strip()
        if not line:
            continue
        m = re.match(r'\[(.+)\]$', line)
        if m:
            k = names.get(m.group(1).strip())
            if k is None or k in sections:
                raise StageError('line %d: unknown or repeated section %s' % (ln, line))
            cur = sections[k] = [[], None]
        elif cur is None:
            raise StageError('line %d: text before the first section' % ln)
        elif line.startswith('enemies:'):
            groups = []
            for part in line[8:].split(','):
                m = re.match(r'(\d+)\s+(\w+)$', part.strip())
                if not m or m.group(2) not in types:
                    raise StageError('line %d: "%s", expected e.g. "18 basic"' % (ln, part.strip()))
                groups.append((types[m.group(2)], int(m.group(1))))
            if len(groups) != GROUPS or sum(n for _, n in groups) != TANKS:
                raise StageError('line %d: need %d groups with %d tanks in total' % (ln, GROUPS, TANKS))
            cur[1] = groups
        else:
            bad = [c for c in line if c not in SYMBOLS]
            if len(line) != SIDE or bad:
                raise StageError('line %d: a row needs %d blocks from %s, got "%s"' % (ln, SIDE, SYMBOLS, line))
            cur[0].append([SYMBOLS.index(c) for c in line])
    for name, k in names.items():
        if k not in sections:
            raise StageError('section [%s] is missing' % name)
        if len(sections[k][0]) != SIDE:
            raise StageError('[%s] has %d rows instead of %d' % (name, len(sections[k][0]), SIDE))
        if (sections[k][1] is None) != (k >= STAGES):
            raise StageError('[%s]: the enemies line is %s' % (name, 'missing' if k < STAGES else 'not used here'))
    return [tuple(sections[k]) for k in range(MAPS)]


def to_inc(stages):
    """{path below src/: text} of the three tables"""
    head = '; Generated by tools/disasm.py (original) or tools/stage_tool.py import (maps/stages.txt)\n'
    maps = [head, '.define STAGE_SYMBOLS "%s"      ; position = block type (BLOCK_*)' % SYMBOLS, '''
.macro stage_block line, col            ; blockCode = type of the block in column col, the 14th is not shown
  blockCode .set BLOCK_EMPTY
  .if (col) < .strlen(line)
    blockCode .set $FF
    .repeat .strlen(STAGE_SYMBOLS), k
      .if .strat(line, col) = .strat(STAGE_SYMBOLS, k)
        blockCode .set k
      .endif
    .endrepeat
    .if blockCode = $FF
      .error "unknown block symbol"
    .endif
  .endif
.endmacro

.macro stage_row line                   ; 13 blocks -> 7 bytes, high nibble first
  .if .strlen(line) <> 13
    .error "a stage row needs 13 blocks"
  .endif
  .repeat 7, pair
    stage_block line, pair*2
    blockHigh .set blockCode
    stage_block line, pair*2+1
    .byte blockHigh<<4 | blockCode
  .endrepeat
.endmacro
''']
    for k, (rows, _) in enumerate(stages):
        maps.append('; stage 1' if k == 0 else label(k) + ':')
        maps += ['  stage_row "%s"' % ''.join(SYMBOLS[c] for c in row) for row in rows]
    types, counts = [head], [head]
    for k, (_, groups) in enumerate(stages[:STAGES]):
        types.append('  %-46s ; stage %d' % ('.byte ' + ', '.join('TYPE_' + TYPES[t].upper() for t, _ in groups), k + 1))
        counts.append('  %-46s ; stage %d' % ('.byte ' + ', '.join('%d' % n for _, n in groups), k + 1))
    return {'stages/maps.inc': '\n'.join(maps) + '\n', 'stages/enemy_types.inc': '\n'.join(types) + '\n',
            'stages/enemy_counts.inc': '\n'.join(counts) + '\n'}


def write_inc(stages, out):
    for path, text in to_inc(stages).items():
        p = os.path.join(out, 'src', path)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)


def read_prg(path):
    d = open(path, 'rb').read()
    if d[:4] != b'NES\x1a' or d[4] != 1 or len(d) != 16 + 0x4000 + 0x2000:
        raise StageError('%s: not a 16 KB PRG + 8 KB CHR ROM' % path)
    return d[16:16 + 0x4000]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['export', 'import'])
    ap.add_argument('--rom', default=os.path.join(ROOT, ROM_NAME))
    ap.add_argument('--maps', default=os.path.join(ROOT, 'maps', 'stages.txt'))
    ap.add_argument('--out', default=ROOT)
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    if a.cmd == 'import':
        write_inc(from_text(open(a.maps, encoding='utf-8').read()), a.out)
        print('imported %s -> src/stages/*.inc' % a.maps)
        return
    stages, normalised = from_prg(read_prg(a.rom))
    text = to_text(stages)
    if os.path.exists(a.maps) and not a.force and open(a.maps, encoding='utf-8').read() != text:
        raise StageError('%s has other content; use --force to overwrite it' % a.maps)
    os.makedirs(os.path.dirname(os.path.abspath(a.maps)), exist_ok=True)
    with open(a.maps, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('exported %d maps -> %s' % (len(stages), a.maps))
    if normalised:
        print('  note: %d empty or hidden blocks with unusual codes were written as "."' % normalised)


if __name__ == '__main__':
    try:
        main()
    except StageError as e:
        sys.exit('stage_tool: %s' % e)
