# Battle City (J) - disassembly

Byte-exact ca65/ld65 disassembly of **Battle City (J) [!].nes** (Namco, Famicom, mapper 0 NROM-128: 16 KB PRG at
`$C000-$FFFF`, mirrored at `$8000`; 8 KB CHR ROM). Vectors: NMI `$D400`, RESET and IRQ `$C070`.

## Build and check

```
python tools/disasm.py --build    # labels -> src/, assemble, compare: must print IDENTICAL
python tools/lint_labels.py       # 0 problems
python tools/reloc_test.py        # 0 pointers that did not move
python tools/selftest.py          # OK
make test PYTHON=python           # all of them (on Windows plain python3 may be the Microsoft Store stub)
```

No graphics in git: `python tools/extract_graphics.py` takes them from the user's dump (`src/chr/`, `gfx/` are ignored).

## Rules

- The hand-edited sources are `tools/labels/rom.txt`, `ram.txt` and `const.txt`. **`disasm.py` overwrites `src/`**;
  never edit `src/` by hand (or use `--out DIR` afterwards).
- Stages are edited in `maps/stages.txt` (`tools/stage_tool.py import`), texts in `texts/strings.txt`
  (`tools/text_tool.py import`); commit the original ones unless the user wants a hack.
- Run all four checks after every change.
- No magic numbers: name immediates and data in `const.txt` (`@var`, `use`, `data`). Left numeric on purpose: 0/1 flags,
  negation, frame masks, rounding and nibble masks, 8/16 pixel offsets between the halves of a sprite.
- Every routine and RAM variable has a comment in `rom.txt` / `ram.txt`. Branch targets of longer routines are named there too
  (`AAAA @name`, unique between two global labels); the others get `@loop`, `@skip`, `@rts` automatically.
- Language of docs, comments and labels: English. Answer the user in their language.
- git: never commit ROMs, extracted graphics, `.mhtml` pages, `soft/` or the emulator; push only when the user asks for it.
- Emulator: `mcp__mesen__*` tools (`.mcp.json`), one instance at a time; docs: `read_doc`, or a local copy in
  `docs/mesen-agents/` (not in git).
  Coverage: `power_cycle`, `run_lua` with `tools/mesen/bot.lua` (keep=true), `run_frames`, `save_cdl`.
  Player 2: the tool `set_input` with `port: 1` works. In Lua `emu.setInput(t, 1)` overwrote player 1 in our setup, so
  `bot.lua` writes `padHeld+1` / `padNew+1` instead.
- `(?)` marks an assumption in the label files; there are none at the moment.
