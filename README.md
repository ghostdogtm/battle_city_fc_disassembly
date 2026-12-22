# Battle City (J) - disassembly

Commented ca65 sources of *Battle City* (Namco, Famicom, 1985) that assemble byte for byte into *Battle City (J) [!].nes*
(NROM-128, 16 KB PRG + 8 KB CHR), with named routines, variables and constants, editable stages and texts.

**No ROM and no graphics are included.** You need your own dump of the game; the graphics are extracted from it.

## Quick start

1. Install [cc65](https://cc65.github.io/) (`ca65` and `ld65`) and Python 3, both in PATH.
2. Copy your dump into this folder as `Battle City (J) [!].nes`
   (SHA-1 without the 16 byte header: `65185a71dbbc4c2be3cdb80182b10f761d75e848`).
3. Extract the graphics and build:

```
python tools/extract_graphics.py   dump -> src/chr/*.chr, gfx/sheet_00.png (another path: add it to the command)
assemble.bat                       build game.nes; Linux, macOS: make
compare.bat                        build and compare with the dump: IDENTICAL; Linux, macOS: make check
```

`make` and `assemble.bat` extract the graphics themselves when they are missing. For work on the disassembly:

```
python tools/disasm.py --build     regenerate src/ and the graphics, assemble game.nes, compare with the dump
make test                          compare, label lint, relocation test, self-test
```

`src/` is generated from the ROM, the code/data log (`.cdl`) and the label files. Edit the label files, not `src/`.

## Label files (`tools/labels`)

- `rom.txt`: `AAAA Name ; comment`, `code|data|words|text AAAA-BBBB`, `table AAAA-BBBB n`, `include AAAA-BBBB path [n]`,
  `fill AAAA-BBBB`, `dbyt`, `noimm`, `bitskip`, `note`,
  `module AAAA name`. The full list is in the docstring of `load_rom_labels` in `tools/disasm.py`.
- `ram.txt`: `ADDR name [size] ; comment`
- `const.txt`: `NAME = EXPR [@variable]`, `use AAAA... EXPR` (operand of an instruction), `data AAAA EXPR, ...` (table bytes).
  Every expression is checked against the ROM byte.

Stages: `maps/stages.txt` (see "Editing the stages"). Texts: `texts/strings.txt` (see "Editing the texts").

Graphics: `tools/extract_graphics.py` (dump -> `gfx/sheet_00.png`, `src/chr/*.chr`); edit the PNG, keeping its four palette
indices, then `python tools/chr_tool.py png2chr` and `assemble.bat`.

## Modules (`src/prg`)

| File | Content |
|---|---|
| main | reset, main loop, construction mode, stage loop, demo |
| screens | hi-score, hidden message, GAME OVER |
| play_ui | demo player AI, cursor, side panel, PAUSE |
| title | menu, stage selection, base drawing, curtain |
| tally | points screen, extra life, title drawing |
| text | strings and tile rows |
| system | NMI, random numbers, palettes, joypads, cold boot |
| ppu | map buffer, PPU queue, blocks, brick letters |
| numbers | scores |
| sprites | OAM helpers, block tables |
| tanks, bullets, objects, collision | game objects |
| sound | sound engine and data |
| stages | stage loader and maps |

## How the game works

- **Frame**: NMI copies OAM, flushes `ppuQueue` (`hi, lo, tiles..., $FF`), reads the pads and runs the sound engine. The main
  program waits with `WaitFrame`. `ticks64` counts periods of 64 frames.
- **Map**: `mapBuffer` (`$0400`) is a copy of the name table and the collision map. Brick tiles `$00-$0F` have one bit per 4x4
  quarter. Tiles 1-`$1F` stop tanks, tiles below `$12` stop bullets. Bit 7 is set while a tank stands on a tile.
- **Tanks**: slots 0-1 players, 2-7 enemies. The high nibble of `tankState` selects the handler (exploding, halt, turn, move, go
  to the base / player 1 / player 2, spawn star). Enemies move at random first, then hunt the players, then the base
  (`ChooseEnemyTarget`, depending on the time in the stage).
- **Bullets**: 8 + a second one for each player (two stars). Power tanks and one-star players have fast bullets, three stars also
  destroy steel.
- **Power-ups**: helmet, clock, shovel, star, grenade, tank. Enemies 4, 11 and 18 of a stage carry one. The random table gives
  star and grenade twice as often. Type 6 (`PowerupGun`) is unused: it has a picture of a pistol and gives 500 points like the
  others, but no effect.
- **Tank level**: `playerUpgrade` keeps the stars of a player, `InitTankType` copies it to `tankType` after the spawn star. To
  start with a better tank change `START_TANK_TYPE` (new game and after a lost life). Do not change the `LDA #$00` in
  `SpawnTank` for this: its value is also ORed into the type of the enemies ($60 turns them into armor tanks).

### Stage maps

`StageMaps`: 36 maps of 91 bytes (stages 1-35 and the demo), 13 rows of 7 bytes, one block per nibble: 0-3 brick
right/bottom/left/top half, 4 brick, 5-8 steel halves, 9 steel, A water, B trees, C ice, D empty. The last nibble of a row is
not shown. `StageEnemyTypes` and `StageEnemyCounts` hold four groups per stage (always 20 tanks). After stage 35 the maps
repeat with the enemies of stage 35, after stage 70 the counter returns to 1.

#### Editing the stages

`maps/stages.txt` holds all maps and enemy groups as text (one character per block, legend at the top of the file):

```
python tools/stage_tool.py import     maps/stages.txt -> src/stages/*.inc, then assemble.bat (both: make maps)
python tools/stage_tool.py export     ROM -> maps/stages.txt; --rom FILE reads a ROM changed by a level editor
```

`import` checks the size, the symbols and that each stage has 20 tanks. `export` does not replace an edited file without `--force`.
`disasm.py` writes the original stages into `src/stages/` again, so run `import` after it. `compare.py` reports DIFFERENT
as long as changed stages are in `src/`.

### Measured behaviour

Measured in MesenCE with `tools/mesen/measure.lua` and a scripted game; a second is 64 frames.

| What | Result |
|---|---|
| Player tanks | move in 3 of 4 frames, 1 pixel per step |
| Fast enemies / other enemies | every frame / every second frame |
| Bullets | 2 pixels per frame, 4 for the power tank and from one star on |
| Enemy fire, new target, turning round when blocked | 1 of 32 frames, 1 of 16 tile crossings, 1 of 4 |
| Time between enemies | 190 - 4 * stage (stage 35 at most), 20 less with two players, + 1 frame |
| Helmet, clock, shovel | 10, 10 and 20 seconds, minus up to one; steel blinks in the last 3 seconds |
| Player hit by the other player | stopped for 267 frames |
| Player tank destroyed | all stars are lost |
| Grenade | enemies give no points and are not counted on the points screen |
| Demo | starts after 577 to 640 frames in the menu |
| End of a stage | 128 frames, 256 when the base or all lives are lost |

### Texts

Strings are tile numbers ended by `$FF`; the font uses ASCII codes, except `-` `.` `!` (`.charmap` in `src/text/*.inc`). `DrawText`
puts a string into `ppuQueue`, `DrawBrickText` builds letters of 32x32 pixels from the font tiles.

#### Editing the texts

`texts/strings.txt` holds the texts of all screens with their places (`at column,row`, or `at center,row`):

```
python tools/text_tool.py import      texts/strings.txt -> src/text/*.inc, then assemble.bat (both: make texts)
python tools/text_tool.py export      ROM -> texts/strings.txt
```

Strings may change their length: the code uses labels, and all texts together may grow by 35 bytes. The font has no X and Z; new
letters are drawn in `gfx/sheet_00.png` and named with `char Z = $80` in the file. The places become constants
(`TxtTotal_X`, `TxtTotal_Y`, ... in `src/text/positions.inc`). `TxtPts`, `TxtDot`, the menu cursor and the Namco logo have fixed
places (constants such as `TALLY_PTS1_COL`, `DOTS_COL`, `MENU_CURSOR_X` in `const.txt`), and colours belong to areas of the screen (attribute table), not to the texts. As with the stages, `disasm.py` brings the original texts back into `src/`.

### Sound data

`SoundTable` points to 28 sounds: `channel, reg 0, reg 1, reg 3 [, reg 2 for noise]`, then a stream: `$00-$5F` note * 8 + octave
(`NOTE_C+3`), `$60-$E7` length of the next notes (`LEN+n` frames), `$E8-$F9` commands (`SND_*`). Loop and jump positions are offsets
from the start of the sound. A sound starts when 1 is written to its flag in `sndTrigger...`.

## Curiosities

- **Hidden message** "THIS PROGRAM WAS WRITTEN BY OPEN-REACH WHO LOVES NORIKO" (`HiddenMessageScreen`). Verified with
  real button input: enter the construction mode and leave it with Start 7 times; in the menu hold Down on pad 1 and press A on pad 2 8 times;
  hold Right on pad 1 and press B on pad 2 12 times; press Start.
- **Programmer credits** at `$C040` ("RYOUITI OOKUBO  TAKEFUMI HYOUDOUJUNKO OZAWA"). The first 16 bytes double as the
  signature that tells a reset (hi-score kept) from a power-on.
- **Kanji picture** (`KanjiArt`, 512 bytes after the maps): 32x16 characters, "Ookubo" (the programmer) and "Utakawa" / "Udagawa"
  according to The Cutting Room Floor. The game never reads it.
- **Free space** (`$FF`): 139 bytes after the sound data, 10 before the picture, 170 (`FreeSpace`) before the vectors, 35 after the
  strings. The `.res` lines of the `fill` directive compute their size, so code added to these modules does not move the next one.
- **Dead code**: `DebugShowZeroPage` (on-screen zero page viewer; Game Genie `IIOKYXAZ` calls it instead of `IsStageOver`: Select
  +1, B -1, A +16, but A also ends the stage) and `SetBrickQuarter`; `SndUnused08` is never started.
- **Code the emulator has not executed** (156 bytes): the two dead routines, three `INC sndRecPtr+1` that cannot be reached (the
  sound records never leave page 3) and the handlers of the sound commands `SND_DUTY`, `SND_ENVELOPE`, `SND_SWEEP` and
  `SND_LENGTH`, which no sound uses. Everything else has run in MesenCE.
- **PPU queue escape**: `$FF, $FF` in a record writes the byte `$FF` (needed for attribute bytes), a single `$FF` ends it.
- **Harmless bug**: the bonus sound is started with three flags, but only `sndBonus` exists; the other two writes hit the first
  two bytes of `sndRecords` (record of the pause sound). `slideTimer` is cleared with 8 bytes although it has 2, which also
  clears the variables of the moving GAME OVER text.

## Legal

Battle City is a trademark and copyrighted work of its owner (Namco, today Bandai Namco Entertainment). This is an unofficial
project for study and preservation, not affiliated with or endorsed by them. The [MIT license](LICENSE) covers the original
work of this repository: the tools, the names, comments and documentation. It gives no rights to the game itself: its code,
stage maps, texts, music and graphics. Do not distribute ROMs built from these sources.
