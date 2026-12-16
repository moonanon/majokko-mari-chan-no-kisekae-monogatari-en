# Headless play (Mesen 2)

`tools/emu/drive.py` runs Mesen 2's headless test runner (`tools/emu/mesen.sh`, no window, no audio) with
`tools/emu/drive.lua`: boot or load a state, press buttons, screenshot every distinct step, poke RAM, dump memory,
save a state. A run of a few hundred frames takes about a second.

    /usr/bin/python3 -I tools/emu/drive.py --wait 400 start none --save title      # power on, wait, Start, save a state
    /usr/bin/python3 -I tools/emu/drive.py --base title a a down a                  # from the saved state
    /usr/bin/python3 -I tools/emu/drive.py --base title none --dump wram,vram --frames 60
    /usr/bin/python3 -I tools/emu/drive.py --base title none --set DF00=0x42        # CPU-bus (gameboyMemory) write
    /usr/bin/python3 -I tools/emu/drive.py --list

Output: `build/drive/<run>/sheet.png`, `uN.png`, `end.png`, `log.txt`, dumps. States: `reference/emu/states/NAME.mss`
(gitignored).

Requirements: Mesen 2 at `~/Applications/Mesen2/Mesen` (override with `MESEN`), `/usr/bin/python3` with Pillow. Mesen's
bundled C++ runtime clashes with the system's, so `mesen.sh` preloads the system libstdc++.
