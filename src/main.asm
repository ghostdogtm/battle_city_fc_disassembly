; Battle City (J) - ca65 disassembly. Build: assemble.bat (or make)

.include "defines.inc"
.include "ram.inc"
.include "const.inc"
.include "text/positions.inc"

.segment "HEADER"
  .incbin "../header.bin"

; PRG ROM, CPU $C000-$FFFF (16KB, NROM-128; the CPU also sees it at $8000-$BFFF), split into src/prg/*.asm (module lines in tools/labels/rom.txt).
; Line comments: flags C = code (CDL), T = code found by static tracing, D = data read (CDL),
;   J = jump target, S = subroutine entry; then file offset, CPU address, bytes.
; Data that neither the CDL nor the tracer reached is marked "unknown".
.segment "PRG"
.include "prg/main.asm"         ; $C000 copyright text, reset, main loop, construction mode, stage select, stage loop, demo
.include "prg/screens.asm"      ; $C44B hi-score screen, hidden message, GAME OVER screen
.include "prg/play_ui.asm"      ; $C642 demo player AI, construction cursor, lives / stage / enemy panels, PAUSE and GAME OVER sprites
.include "prg/title.asm"        ; $C9B0 title menu, stage select screen, base (eagle) drawing, curtain effect
.include "prg/tally.asm"        ; $CCD4 points screen after a stage, extra life, title screen drawing
.include "prg/text.asm"         ; $D284 strings, tile rows, small tables
.include "prg/system.asm"       ; $D400 NMI, random numbers, PPU on/off, cold boot, palettes, joypads
.include "prg/ppu.asm"          ; $D5FB name table addressing, PPU queue, map access, blocks, brick letters
.include "prg/numbers.asm"      ; $D934 score digits, hi-score, number to digits
.include "prg/sprites.asm"      ; $DA2B OAM drawing helpers, block tables
.include "prg/tanks.asm"        ; $DB0B engine sound, spawning, control, movement and drawing of tanks
.include "prg/bullets.asm"      ; $E02E bullet movement, drawing and firing, tanks marked on the map
.include "prg/objects.asm"      ; $E23B power-up, shields, base state, tank creation, stage enemy tables
.include "prg/collision.asm"    ; $E604 bullets against map, tanks and bullets; power-up effects
.include "prg/sound.asm"        ; $EA51 sound engine and sound data
.include "prg/stages.asm"       ; $F000 stage loader and the 36 stage maps

.include "chr.asm"
