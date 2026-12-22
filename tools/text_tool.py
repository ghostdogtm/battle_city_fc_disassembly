#!/usr/bin/env python3
"""Texts <-> text file.

  python tools/text_tool.py export [--rom ROM] [--texts FILE] [--force]   ROM -> texts/strings.txt
  python tools/text_tool.py import [--texts FILE] [--out DIR]             texts/strings.txt -> src/text/*.inc

import checks the characters, the places, the room on the screen and the total size. Strings may become longer or shorter: they are
referenced by labels and the filler behind them shrinks or grows. export reads ROMs with the strings at their original
addresses (the original or one changed with a hex editor), and does not overwrite an edited file without --force.
tools/disasm.py writes the original src/text/*.inc again: run import after it.
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from stage_tool import ROOT, ROM_NAME, StageError as ToolError, read_prg  # noqa: E402

END = 0xFF
SPARE = 35                                    # filler bytes at the end of the text module
FILES = ('text/strings1.inc', 'text/strings2.inc')
# (file, address, name, max length, brick letters?, comment); max length 0: tiles, not a text, kept as they are
STRINGS = [
    (0, 0xD284, 'TxtWrittenBy', 24, 0, 'hidden message, line 2'),
    (0, 0xD28F, 'TxtNamcotLogo', 0, 0, ''),
    (0, 0xD299, 'TxtBattle', 7, 1, 'title and demo'),
    (0, 0xD2A0, 'TxtCity', 6, 1, 'title and demo'),
    (0, 0xD2A5, 'TxtPlayer1Dash', 2, 0, 'title, before the score of player 1'),
    (0, 0xD2A8, 'TxtPlayer2Dash', 2, 0, 'title, before the score of player 2'),
    (0, 0xD2AB, 'TxtPlayer1Lives', 0, 0, ''),
    (0, 0xD2AE, 'TxtPlayer2Lives', 0, 0, ''),
    (0, 0xD2B1, 'TxtHiDash', 3, 0, 'title, before the hi-score'),
    (0, 0xD2B5, 'TxtHiscoreBig', 7, 1, 'new hi-score screen'),
    (0, 0xD2BD, 'TxtHiScore', 10, 0, 'points screen; the colour changes after 8 characters'),
    (0, 0xD2C6, 'Txt1Player', 21, 0, 'title menu'),
    (0, 0xD2CF, 'Txt2Players', 21, 0, 'title menu'),
    (0, 0xD2D9, 'TxtPlayer1', 12, 0, 'points screen, left'),
    (0, 0xD2E2, 'TxtPlayer2', 11, 0, 'points screen, right'),
    (0, 0xD2EB, 'TxtConstruction', 21, 0, 'title menu'),
    (0, 0xD2F8, 'TxtCopyright', 28, 0, 'title'),
    (0, 0xD30F, 'TxtThisProgramWas', 24, 0, 'hidden message, line 1'),
    (0, 0xD320, 'TxtAllRights', 26, 0, 'title'),
    (0, 0xD334, 'TxtOpenReach', 24, 0, 'hidden message, line 3'),
    (0, 0xD33F, 'TxtDot', 1, 0, 'hidden message, line 5: drawn 5 times'),
    (0, 0xD341, 'TxtLifeIcon', 0, 0, ''),
    (0, 0xD343, 'TxtGame', 6, 1, 'GAME OVER screen'),
    (0, 0xD348, 'TxtOver', 6, 1, 'GAME OVER screen'),
    (0, 0xD34D, 'TxtWhoLovesNoriko', 24, 0, 'hidden message, line 4'),
    (0, 0xD35E, 'TxtPts', 4, 0, 'points screen'),
    (0, 0xD362, 'TxtEnemyIcon', 0, 0, ''),
    (0, 0xD365, 'TxtFlagTop', 0, 0, ''),
    (0, 0xD368, 'TxtFlagBottom', 0, 0, ''),
    (0, 0xD36B, 'TxtEnemyIconGone', 0, 0, ''),
    (1, 0xD3B1, 'TxtArrowLeft', 0, 0, ''),
    (1, 0xD3B3, 'TxtArrowRight', 0, 0, ''),
    (1, 0xD3B5, 'TxtTotal', 6, 0, 'points screen'),
    (1, 0xD3BB, 'TxtLine', 0, 0, ''),
    (1, 0xD3C4, 'TxtBonus', 10, 0, 'points screen, 2 players'),
    (1, 0xD3CB, 'TxtStage', 6, 0, 'points screen'),
]
ENDS = (0xD36D, 0xD3D1)
POSITIONS_INC = 'text/positions.inc'
# name: [(addresses of LDX #column, addresses of LDY #row), ...]; brick letters: pixels. One pair per place on a screen.
# Not here: TxtPts and TxtDot, whose places belong to a table of numbers and to an animation.
SITES = {
    'TxtBattle': [((0xD189,), (0xD18D,)), ((0xC3E3,), (0xC3E7,))],
    'TxtCity': [((0xD19C,), (0xD1A0,)), ((0xC3F6,), (0xC3FA,))],
    'TxtPlayer1Dash': [((0xD1C1,), (0xD1C3,))],
    'TxtPlayer2Dash': [((0xD1FB,), (0xD1FD,))],
    'TxtHiDash': [((0xD1DC,), (0xD1DE,))],
    'TxtHiscoreBig': [((0xC45B,), (0xC45F,))],
    'TxtHiScore': [((0xCF29,), (0xCF2B,))],
    'Txt1Player': [((0xD21D,), (0xD21F,))],
    'Txt2Players': [((0xD22C,), (0xD22E,))],
    'TxtPlayer1': [((0xCF67,), (0xCF69,))],
    'TxtPlayer2': [((0xCFC5,), (0xCFC7,))],
    'TxtConstruction': [((0xD23B,), (0xD23D,))],
    'TxtCopyright': [((0xD25C,), (0xD25E,))],
    'TxtAllRights': [((0xD26E,), (0xD270,))],
    'TxtThisProgramWas': [((0xC4C0,), (0xC4C2,))],
    'TxtWrittenBy': [((0xC4D2,), (0xC4D4,))],
    'TxtOpenReach': [((0xC4E4,), (0xC4E6,))],
    'TxtWhoLovesNoriko': [((0xC4F6,), (0xC4F8,))],
    'TxtGame': [((0xC5E9,), (0xC5ED,))],
    'TxtOver': [((0xC5FC,), (0xC600,))],
    'TxtTotal': [((0xD0B0,), (0xD0B2,))],
    'TxtBonus': [((0xCE66,), (0xCE68,)), ((0xCEC1,), (0xCEC3,))],
    'TxtStage': [((0xCF44,), (0xCF46,))],
    'NumTitleScore1': [((0xD1CA,), (0xD1CF,))],
    'NumTitleHiScore': [((0xD1E5,), (0xD1EA,))],
    'NumTitleScore2': [((0xD204,), (0xD209,))],
    'NumHiScore': [((0xCF32,), (0xCF37,))],
    'NumStage': [((0xCF52,), (0xCF57,))],
    'NumScore1': [((0xCF70, 0xCD60, 0xCE48), (0xCF75, 0xCD65, 0xCE4D))],
    'NumScore2': [((0xCFCE, 0xCD9F, 0xCEA3), (0xCFD3, 0xCDA4, 0xCEA8))],
}
NUMBERS = {'NumTitleScore1': 'title: score of player 1', 'NumTitleHiScore': 'title: hi-score',
           'NumTitleScore2': 'title: score of player 2', 'NumHiScore': 'points screen: hi-score',
           'NumStage': 'points screen: stage number', 'NumScore1': 'points screen: score of player 1',
           'NumScore2': 'points screen: score of player 2'}
DIGITS = 6                                    # columns of a number (right-aligned)
NAMES = {                                     # tiles printed by name in the .inc files
    0x11: 'TILE_BORDER', 0x13: 'TILE_LIFE', 0x14: 'TILE_TANK_ICON', 0x40: 'TILE_COPYRIGHT', 0x58: 'TILE_ONE_GREY',
    0x5A: 'TILE_TWO_GREY', 0x5B: 'TILE_ARROW_LEFT', 0x5C: 'TILE_LINE', 0x5D: 'TILE_ARROW_RIGHT', 0x5E: 'TILE_ROMAN1',
    0x5F: 'TILE_ROMAN2', 0x6A: 'TILE_ENEMY_ICON', 0x6C: 'TILE_FLAG', 0x6D: 'TILE_FLAG+1', 0xFC: 'TILE_FLAG_RIGHT',
    0xFD: 'TILE_FLAG_RIGHT+1'}
NAMES.update({0x60 + k: 'TILE_NAMCOT+%d' % k for k in range(9)})
MAPPED = {'-': (0x6B, 'TILE_DASH'), '.': (0x69, 'TILE_DOT'), '!': (0x15, 'TILE_EXCLAMATION')}
CHARS = {c: ord(c) for c in ' 0123456789ABCDEFGHIJKLMNOPQRSTUVWY'}         # the font has no X and no Z
CHARS.update({c: t for c, (t, _) in MAPPED.items()})
ESCAPES = {'P1': 0x5E, 'P2': 0x5F, 'C': 0x40}
HEADER = '''; Battle City texts. Edit, then: python tools/text_tool.py import, assemble.bat (or: make texts)
;
; Characters: A-W, Y, 0-9, space, "-", ".", "!". The font has no X and Z: their tiles hold other pictures.
; {P1} {P2} = Roman I and II of the players, {C} = copyright sign, {$41} = any tile of the background table by number.
; "at column,row" is the place of the first character (32 columns, 30 rows); pixels for brick letters (256 x 240).
; "at center,row" computes the column. TxtBattle, TxtCity: title, then demo; TxtBonus: player 1, then player 2.
; Colours belong to areas of the screen and do not move with a text.
; New letters: draw the tile (gfx/sheet_00.png, lower half) and name it before the texts, e.g.   char Z = $80
; "max" is the room at the original place. All texts together may grow by %d bytes.
; Brick letters are 32 pixels wide and are built from the same font (tiles below $80 only).
; Not here because they are graphics: the Namco logo, PAUSE, GAME OVER in the field and STAGE before a stage.
''' % SPARE


def from_prg(prg):
    """-> {name: list of tiles without the end mark}"""
    out = {}
    for k, (part, addr, name, _, _, _) in enumerate(STRINGS):
        last = k + 1 == len(STRINGS) or STRINGS[k + 1][0] != part
        end = (ENDS[part] if last else STRINGS[k + 1][1]) - 0xC000
        data = prg[addr - 0xC000:end]
        if data[-1] != END:
            raise ToolError('%s: no end mark, the strings of this ROM are not at the original addresses' % name)
        out[name] = list(data[:data.index(END)])
    return out


def positions_from_prg(prg):
    """-> {name: [(x, y), ...]}"""
    out = {}
    for name, sites in SITES.items():
        out[name] = []
        for xs, ys in sites:
            for addrs, opcode in ((xs, 0xA2), (ys, 0xA0)):
                if any(prg[a - 0xC000] != opcode or prg[a - 0xBFFF] != prg[addrs[0] - 0xBFFF] for a in addrs):
                    raise ToolError('%s: the code of this ROM differs at $%04X' % (name, addrs[0]))
            out[name].append((prg[xs[0] - 0xBFFF], prg[ys[0] - 0xBFFF]))
    return out


def site_names(name):
    """prefixes of the position constants: TxtBattle (_X, _Y), TxtBattle2, ..."""
    return [name + (str(k + 1) if k else '') for k in range(len(SITES[name]))]


def position_consts(prg):
    """-> [(constant, value, addresses of the instructions)] for tools/disasm.py"""
    out = []
    for name, places in positions_from_prg(prg).items():
        for n, (x, y), (xs, ys) in zip(site_names(name), places, SITES[name]):
            out += [(n + '_X', x, xs), (n + '_Y', y, ys)]
    return out


def at_text(places):
    return ' at ' + ' '.join('%d,%d' % p for p in places)


def parse_places(spec, name, length, brick, where):
    places = []
    for part in spec.split():
        m = re.match(r'(\d+|center),(\d+)$', part)
        if not m:
            raise ToolError('%s: "%s", expected column,row or center,row' % (where, part))
        if m.group(1) != 'center':
            x = int(m.group(1))
        elif name in NUMBERS:
            raise ToolError('%s: a number has no "center"' % where)
        else:                                 # the original brick words are centred at pixel 120
            x = max(0, 122 - 16 * length) if brick else (32 - length) // 2
        places.append((x, int(m.group(2))))
    if len(places) != len(SITES[name]):
        raise ToolError('%s: %s needs %d place(s)' % (where, name, len(SITES[name])))
    for x, y in places:
        if (x + 32 * length - 4 > 256 or y > 212) if brick else (x + length > 32 or y > 29):
            raise ToolError('%s: %s does not fit on the screen at %d,%d' % (where, name, x, y))
    return places


def to_text(strings, places):
    back = {t: c for c, t in CHARS.items()}
    back.update({t: '{%s}' % n for n, t in ESCAPES.items()})
    out = [HEADER]
    for _, _, name, room, brick, where in STRINGS:
        if room:
            text = ''.join(back.get(t, '{$%02X}' % t) for t in strings[name])
            at = at_text(places[name]) if name in SITES else ''
            out.append('%-17s = %-43s ; max %d: %s%s' % (name, '"%s"%s' % (text, at), room, where,
                                                         ', brick letters' if brick else ''))
    out += ['', '; Numbers drawn next to the texts: the place of the first of %d digits (right-aligned)' % DIGITS]
    out += ['%-17s%-46s ; %s' % (n, at_text(places[n]), c) for n, c in NUMBERS.items()]
    return '\n'.join(out) + '\n'


def from_text(text, original, original_places):
    """-> (strings, places); original...: values of the ROM, for everything that is not in the file"""
    chars, found, places = dict(CHARS), {}, dict(original_places)
    seen = set()
    info = {s[2]: s for s in STRINGS if s[3]}
    for ln, line in enumerate(text.lstrip('\ufeff').splitlines(), 1):
        if not line.strip() or line.lstrip().startswith(';'):
            continue
        m = re.match(r'\s*char\s+(\S)\s*=\s*\$([0-9A-Fa-f]{2})\s*(;.*)?$', line)
        if m:
            t = int(m.group(2), 16)
            if t == END or m.group(1) in '{}"':
                raise ToolError('line %d: this character or tile cannot be used' % ln)
            chars[m.group(1)] = t
            continue
        m = re.match(r'\s*(Num\w+)\s+at\s+([^;]+?)\s*(;.*)?$', line)
        if m:
            if m.group(1) not in NUMBERS or m.group(1) in seen:
                raise ToolError('line %d: unknown or repeated number %s' % (ln, m.group(1)))
            seen.add(m.group(1))
            places[m.group(1)] = parse_places(m.group(2), m.group(1), DIGITS, 0, 'line %d' % ln)
            continue
        m = re.match(r'\s*(\w+)\s*=\s*"([^"]*)"(?:\s+at\s+([^;]+?))?\s*(;.*)?$', line)
        if not m or m.group(1) not in info or m.group(1) in found:
            raise ToolError('line %d: expected Name = "TEXT" with a known name, once: %s' % (ln, line.strip()))
        name, s = m.group(1), m.group(2)
        tiles = []
        for part in re.findall(r'\{[^}]*\}|.', s):
            if part in chars:
                t = chars[part]
            elif part[1:-1] in ESCAPES:
                t = ESCAPES[part[1:-1]]
            elif re.match(r'\{\$[0-9A-Fa-f]{2}\}$', part):
                t = int(part[2:4], 16)
            else:
                raise ToolError('line %d: the font has no character %s' % (ln, part))
            if t == END or (info[name][4] and t >= 0x80):
                raise ToolError('line %d: tile $%02X cannot be used here' % (ln, t))
            tiles.append(t)
        moved = False
        if m.group(3):
            if name not in SITES:
                raise ToolError('line %d: the place of %s is fixed' % (ln, name))
            places[name] = parse_places(m.group(3), name, len(tiles), info[name][4], 'line %d' % ln)
            moved = all(p != q for p, q in zip(places[name], original_places[name]))
        if len(tiles) > info[name][3] and not moved:
            raise ToolError('line %d: %s has %d characters, room for %d' % (ln, name, len(tiles), info[name][3]))
        found[name] = tiles
    missing = [n for n in info if n not in found]
    if missing:
        raise ToolError('missing: ' + ', '.join(missing))
    out = {s[2]: found.get(s[2], original[s[2]]) for s in STRINGS}
    grown = sum(len(out[n]) - len(original[n]) for n in out)
    if grown > SPARE:
        raise ToolError('the texts are %d bytes longer than the original, only %d bytes are free' % (grown, SPARE))
    return out, places


def expr(tiles):
    """tiles as operands of .byte, for the .charmap in to_inc()"""
    plain = {ord(c): c for c in CHARS if c not in MAPPED}
    plain.update({t: c for c, (t, _) in MAPPED.items()})
    parts, run = [], ''
    for t in tiles:
        if t in plain:
            run += plain[t]
            continue
        if run:
            parts.append('"%s"' % run)
            run = ''
        parts.append(NAMES.get(t, '$%02X' % t))
    if run:
        parts.append('"%s"' % run)
    return ', '.join(parts + ['TEXT_END'])


def to_inc(strings):
    head = '; Generated by tools/disasm.py (original) or tools/text_tool.py import (texts/strings.txt)\n'
    out = [[head] + ['.charmap $%02X, %s ; %s' % (ord(c), n, c) for c, (_, n) in MAPPED.items()] + [''] for _ in FILES]
    first = {s[0]: s[2] for s in reversed(STRINGS)}
    for part, _, name, _, _, _ in STRINGS:
        if name != first[part]:               # the first label of a file is in src/prg/text.asm
            out[part].append(name + ':')
        out[part].append('  .byte ' + expr(strings[name]))
    for o in out:
        o += [''] + ['.charmap $%02X, $%02X' % (ord(c), ord(c)) for c in MAPPED]
    return {f: '\n'.join(o) + '\n' for f, o in zip(FILES, out)}


def positions_inc(places):
    out = ['; Places of the texts: column, row (brick letters: pixels). Generated by tools/disasm.py (original)',
           '; or tools/text_tool.py import (texts/strings.txt)', '']
    for name, ps in places.items():
        for n, (x, y) in zip(site_names(name), ps):
            out += ['%-22s = %d' % (n + '_X', x), '%-22s = %d' % (n + '_Y', y)]
    return '\n'.join(out) + '\n'


def write_inc(strings, places, out):
    for path, text in {**to_inc(strings), POSITIONS_INC: positions_inc(places)}.items():
        p = os.path.join(out, 'src', path)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['export', 'import'])
    ap.add_argument('--rom', default=os.path.join(ROOT, ROM_NAME))
    ap.add_argument('--texts', default=os.path.join(ROOT, 'texts', 'strings.txt'))
    ap.add_argument('--out', default=ROOT)
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    prg = read_prg(a.rom)
    strings, places = from_prg(prg), positions_from_prg(prg)
    if a.cmd == 'import':
        write_inc(*from_text(open(a.texts, encoding='utf-8').read(), strings, places), a.out)
        print('imported %s -> src/text/*.inc' % a.texts)
        return
    text = to_text(strings, places)
    if os.path.exists(a.texts) and not a.force and open(a.texts, encoding='utf-8').read() != text:
        raise ToolError('%s has other content; use --force to overwrite it' % a.texts)
    os.makedirs(os.path.dirname(os.path.abspath(a.texts)), exist_ok=True)
    with open(a.texts, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('exported -> %s' % a.texts)


if __name__ == '__main__':
    try:
        main()
    except ToolError as e:
        sys.exit('text_tool: %s' % e)
