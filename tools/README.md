# tools/

Scripts run by hand with `python3 -I` (stdlib only unless noted). Each file's first comment says what it does and how
to run it.

- `rom/header.py`: print the cartridge header and verify its checksums.
- `emu/drive.py` + `drive.lua` + `mesen.sh`: headless Mesen 2 driver (boot, buttons, screenshots, RAM poke/dump, states).
- `emu/mss.py`: read a Mesen 2 `.mss` savestate (fields per console).
- `text/dump_script.py`: dump the Japanese script tables to gitignored `reference/text/jp-script.{json,tsv}`; run
  `/usr/bin/python3 -I tools/text/dump_script.py --check` to verify every raw byte, decode/encode round trip and table
  pointer slot against the ROM (names the first failing location; `--rom PATH` overrides the default ROM path).
- `build.py`: the round-trip build into `build/`; the English patch goes here later (IPS-style, as in Another World).
