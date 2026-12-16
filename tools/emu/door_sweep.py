"""Town door sweep, step 2: for every group in build/sweep/groups.json, teleport the player in front of it (facing up from
below, facing down from above), press the direction and A, and keep the screen in build/drive/sNNu|d/end.png.
Needs the state door2 (reference/emu/states, any town state without a prompt) and a built ROM."""
import json,subprocess,os
G=json.load(open('build/sweep/groups.json'))
for i,g in enumerate(G):
    cm=(g['c0']+g['c1'])//2
    X=8*cm+4
    for dirn in ('up','down'):
        Y=8*g['r1']+16 if dirn=='up' else 8*g['r0']-6
        name=f"s{i:02d}{dirn[0]}"
        hi,lo=g['ptr']>>8,g['ptr']&255
        cmd=['/usr/bin/python3','-I','tools/emu/drive.py','--base','door2','--name',name,
             '--set',f'C323={hi},C324={lo},C31B:h={X},C31D:h={Y}',
             '--wait','5','--every','25','--hold','6','--frames','230',dirn,'a']
        subprocess.run(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
print('done')
