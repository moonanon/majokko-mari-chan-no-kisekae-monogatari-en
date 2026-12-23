#!/usr/bin/env python3
"""List boxes that split a sentence across two boxes, and lines left with one word.

    python3 -I tools/text/wrapcheck.py count|mid|orphan
"""
import sys, json, re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(ROOT/'tools/text')); import insert as ins, dump_script as ds
orig=ds.load_rom(ds.ORIG); _,ins.ENC=ds.build_codec(orig)
rom=bytearray(orig); ins.patch_font(rom)
en=ins.load_english([ins.ROOT/'src/text/script-en.json'])
dump=json.load(open(ROOT/'reference/text/jp-script.json'))
inv={v:k for k,v in ins.ENGLISH.items()}; inv[0x9b]=' '
def txt(l): return ''.join(inv.get(c,'') if c<0xe7 or c>0xf8 else '·' for c in l)
midsplit=[]; orphan=[]; weird=[]
for loc,s in dump['strings'].items():
    if s.get('source')!='engine': continue
    for k,jb in enumerate(s['text'].removesuffix('{FF}').split('{FE}')):
        key=f'{loc}#{k}'
        if key not in en: continue
        t=ins.norm(en[key])
        if ins.credits_box(loc,jb,t) or ins.choice_box(jb,t) or ins.reply_box(jb,t): continue
        lead=len(re.match(r'(\{FD\})*', re.sub(r'\{F9:\w\w:\w\w\}|\{FA\}','',jb))[0])//4
        pages=ins.paginate(t,ins.LINE_PX,ins.LINES-lead)
        for i,p in enumerate(pages):
            lines=[txt(l) for l in p]
            if i<len(pages)-1 and not re.search(r'[.!?…♥]["\']?$', lines[-1]): midsplit.append((key,[[txt(l) for l in q] for q in pages],t))
            if len(lines)>1 and len(lines[-1].split())<2: orphan.append((key,lines))
mode=sys.argv[1]
if mode=='count': print('midsplit',len({m[0] for m in midsplit}),'orphan',len(orphan))
if mode=='orphan':
    for o in orphan: print(o[0], ' / '.join(o[1]))
if mode=='mid':
    seen=set()
    for k,p,t in midsplit:
        if k in seen: continue
        seen.add(k); print(k, ' || '.join(' / '.join(q) for q in p))
