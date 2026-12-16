#!/usr/bin/env python3
"""Play every reachable screen on the ORIGINAL ROM with the LZ decompressor logged (tools/emu/drive.py --lzlog).

    /usr/bin/python3 -I tools/gfx/routes.py              # all routes
    /usr/bin/python3 -I tools/gfx/routes.py title shop   # some

Each route writes build/drive/g_<name>/ (lz.log, f<frame>.png shots every 30 frames, sheet.png) and the end state
reference/emu/states/gfx_<name>.mss; dump_graphics.py reads both. Bases are states in reference/emu/states/.
 To add a screen: add a route here, run it, then rerun dump_graphics.py.
"""

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

# name: (base, drive args, what it reaches)
ROUTES = {
    'boot': ('boot', '--wait 700 --every 60 start none none', 'logos, title screen, Start menu'),
    'menu': ('title', '--wait 30 --every 60 start none none down a none none b none down down a none none b none',
             'Start menu, continue panel, omake'),
    'omake': ('omake', '--wait 60 --every 60 a none none a none none b none down a none none none b none down a'
              ' none none none b', 'omake entries'),
    'intro': ('menu', '--wait 120 --every 60 a a a a a a a a a a a a a a a a a a a a a a a a a a a a a a',
              'new game intro'),
    'broom': ('broom', '--frames 3200', 'broom flight, night town, name entry'),
    'names': ('nameent', '--wait 90 --every 90 start a none none start a none none none', 'player and cat name'),
    'spring': ('spring', '--wait 30 --every 45 ' + ' '.join(['a'] * 70), 'first day, transformation, outfit tutorial'),
    'status': ('room_free', '--wait 30 --every 60 start none none none a none none b none b none',
               'status screen, level screen'),
    'design': ('room_free', '--wait 30 --every 60 start none none none down a none none none b none b none',
               'design note'),
    'save': ('room_free', '--wait 30 --every 60 start none none none down down a none none b none b none',
             'save menu'),
    'room': ('room_free', '--wait 30 --every 40 left left left left down down down down a none a none a none'
             ' right right right right up up up up a none a none', 'walk the bedroom'),
    'shop': ('shop_menu', '--wait 30 --every 60 down a none none b none none b none none none',
             'shop list and leaving the shop'),
    'world': ('world_map', '--wait 30 --every 40 right right right a none none none down down down a none none'
              ' none left left left a none none none up up a none none none', 'town map'),
    'home': ('home_map', '--wait 30 --every 40 a none none down down a none none up a none none', 'bedroom map'),
    'lesson': ('iti_lesson', '--wait 30 --every 60 a a a a a a a a a a', 'kimono lesson'),
    'dbg_fuku': ('debug_menu_orig', '--wait 30 --every 60 a none none a none none right a none down a none none'
                 ' b none b none b', 'debug outfit list'),
    'dbg_graphic': ('debug_menu_orig', '--wait 30 --every 60 down down down a none none a none right a none down'
                    ' a none b none b none', 'debug GRAGHIC-MODE'),
    'dbg_bgtest': ('debug_menu_orig', '--wait 30 --every 40 down down down down a none none ' +
                   ' '.join(['right none'] * 40) + ' ' + ' '.join(['down none'] * 20), 'debug BG TEST'),
    'dbg_name': ('debug_menu_orig', '--wait 30 --every 60 down a none down down down down down down down down down'
                 ' a none none', 'debug GAMEN entries'),
    'opdemo': ('gamemode_orig', '--wait 30 --every 60 ' + 'down ' * 10 + 'a none none none none none none',
               'OP-DEMO'),
    'dressup': ('menu_icons', '--wait 30 --every 50 right a none none a none none b none b none down a none none'
                ' a none b b none', 'dress-up category, item list, preview'),
    'items': ('item_list', '--wait 30 --every 50 down down a none none a none b none b none b none', 'item list'),
}


def run(name):
    base, args, _ = ROUTES[name]
    cmd = ['/usr/bin/python3', '-I', str(REPO / 'tools/emu/drive.py'), '--jp', '--lzlog', '--shot', '30',
           '--name', f'g_{name}', '--save', f'gfx_{name}'] + (['--base', base] if base != 'boot' else []) + args.split()
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(name, 'ok' if r.returncode == 0 else 'FAILED', r.stdout.strip().splitlines()[-1:])


if __name__ == '__main__':
    for n in sys.argv[1:] or ROUTES:
        run(n)
