#!/usr/bin/env python3
"""Build the English ROM from the original in roms/.

    python3 -I tools/build.py [--en EXTRA.json ...]

Inserts every translated string from src/text/*.json (plus any --en file) with tools/text/insert.py;
strings without English stay Japanese. The Japanese dump is made from the ROM first if it is missing.

Steps: check roms/ for the original (size and md5), copy it to build/ (a reflink where the file system has them).
The English patches will be applied here as each text/graphics path is cracked.

No game files are committed; roms/ and build/ are gitignored.
"""

import hashlib
import shutil
import subprocess
import sys
import argparse
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'tools' / 'text'))
NAME = 'Majokko Mari-chan no Kisekae Monogatari'
ORIG = REPO / 'roms' / 'Majokko Mari-chan no Kisekae Monogatari (Japan) (Rev 1) (SGB Enhanced) (GB Compatible).gbc'
ORIG_MD5 = 'c9a5171978e3587475bd6ffb17300b75'
ORIG_SIZE = 2097152
BUILD = REPO / 'build'
OUT = BUILD / f'{NAME} (English).gbc'


def md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 22), b''):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    if not ORIG.exists():
        raise SystemExit(f'put the original dump in roms/: missing {ORIG.name}')
    if ORIG.stat().st_size != ORIG_SIZE:
        raise SystemExit(f'{ORIG.name}: {ORIG.stat().st_size} bytes, expected {ORIG_SIZE}')
    got = md5(ORIG)
    if got != ORIG_MD5:
        raise SystemExit(f'{ORIG.name}: md5 {got}, expected {ORIG_MD5}')
    BUILD.mkdir(exist_ok=True)
    if subprocess.run(['cp', '--reflink=auto', str(ORIG), str(OUT)]).returncode != 0:
        shutil.copyfile(ORIG, OUT)
    if OUT.stat().st_size != ORIG_SIZE:
        raise SystemExit('copy has the wrong size')
    dump = REPO / 'reference' / 'text' / 'jp-script.json'
    if not dump.exists():
        subprocess.run([sys.executable, '-I', str(REPO / 'tools/text/dump_script.py')], check=True)
    extra = [x for e in ARGS.en for x in ('--en', e)]
    subprocess.run([sys.executable, '-I', str(REPO / 'tools/text/insert.py'), '--rom', str(OUT)] + extra, check=True)
    for name in ARGS.qol:
        import qol
        variant = BUILD / f'{NAME} (English, {name.replace("-", " ")}).gbc'
        qol.apply(OUT, variant, [name])
        print(f'OK  {variant.relative_to(REPO)}')
    print(f'OK  original {got}')
    print(f'OK  {OUT.relative_to(REPO)}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--qol', action='append', default=[], choices=['keep-outfit', 'map-paths'],
                    help='also write an optional-patch variant (tools/text/qol.py), e.g. keep-outfit')
    ap.add_argument('--en', action='append', default=[], help='extra English file (later wins)')
    ARGS = ap.parse_args()
    main()
