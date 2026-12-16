"""Town door sweep, step 1: list the trigger groups (value 1..0x3f) of the four district grids at 09:61a6/65e6/6a26/6e66.
Run from the repo root: /usr/bin/python3 -I tools/emu/door_groups.py  (writes build/sweep/groups.json)."""
import os
os.makedirs("build/sweep", exist_ok=True)
import json
rom=open('roms/Majokko Mari-chan no Kisekae Monogatari (Japan) (Rev 1) (SGB Enhanced) (GB Compatible).gbc','rb').read()
BASES=[0x61a6,0x65e6,0x6a26,0x6e66]
out=[]
for d,p in enumerate(BASES):
    a=9*0x4000+p-0x4000
    g=rom[a:a+1024]
    seen=set()
    for r in range(32):
        for c in range(32):
            v=g[r*32+c]
            if 1<=v<0x40 and (r,c) not in seen:
                st=[(r,c)];cells=[]
                while st:
                    y,x=st.pop()
                    if (y,x) in seen or not(0<=y<32 and 0<=x<32) or g[y*32+x]!=v: continue
                    seen.add((y,x));cells.append((y,x))
                    st+= [(y+1,x),(y-1,x),(y,x+1),(y,x-1)]
                ys=[y for y,_ in cells];xs=[x for _,x in cells]
                out.append(dict(d=d,ptr=p,val=v,r0=min(ys),r1=max(ys),c0=min(xs),c1=max(xs),n=len(cells)))
json.dump(out,open('build/sweep/groups.json','w'))
print(len(out))
for o in out: print(o)
