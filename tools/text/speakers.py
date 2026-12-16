#!/usr/bin/env python3
"""Who says each text box of the dumped script.

    /usr/bin/python3 -I tools/text/speakers.py      # summary; writes reference/text/speakers.json

A box is one {FE}-separated page of a string, id `bank:offset#n`. `{F9:id:50}` puts a face on screen; it stays across
page breaks until `{FA}` switches it off, so the speaker carries over and `{FA}` ends it. Each box gets:
  who    a name, 'system' (prompts and notices), 'choice' (Mari's reply options) or None (no face: see the scene)
  how    'face' (on this box), 'carried' (face still up from an earlier box), 'text' (system/choice) or None
  cast   the named faces used anywhere in the same text table(s)
reference/workflow/speaker-overrides.tsv (`box id<TAB>name`, optional) wins over all of it.
"""
import collections
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAMES = {
    '00': 'Mari', '01': 'Mimi', '02': 'Haruki Ichijo', '03': 'Kanako Hirose', '04': 'Ayaka Kirishima', '05': 'Erika',
    '06': 'Akemi', '07': 'Tsujii', '08': 'Itsuki Sakuragi', '09': 'contest host', '0a': 'Micchi (judge)',
    '0b': 'Ginji (judge)', '0c': 'Ota (judge)', '0d': 'drunk man (judge)', '0e': 'Hanamori (judge)',
}
TOKEN = re.compile(r'\{F9:(\w\w):\w\w\}|(\{FA\})|(\{VAR:\w\w\}|\{ELLIPSIS\}|<\w\w>)|\{FD\}|\{F[BF]\}|(.)', re.S)


def boxes(text):
    """-> [(who, how, visible text)] for every {FE} page of one string."""
    out, face = [], None
    for page in text.replace('{FF}', '').split('{FE}'):
        who = how = None
        seen, shown = False, ''
        for m in TOKEN.finditer(page):
            code, off, var, char = m.groups()
            if code:
                face = code
            elif off:
                face = None
            elif var or char:
                shown += var or char
                if not seen:   # the speaker is whoever's face is up when the first glyph appears
                    seen = True
                    if face:
                        who, how = NAMES[face], 'face' if f'{{F9:{face}' in page else 'carried'
            else:
                shown += ' '
        if how == 'carried' and ('{FA}' in page or '{F9:' in page):   # "Hahaha, {FA}{F9}...": the face changes mid-box
            who, how = (NAMES[face], 'face') if face else (None, None)
        if shown.startswith(('ー', '<AB>')) or 'はい    いいえ' in shown:
            who, how = 'system', 'text'
        elif page.replace('{FA}', '').startswith(' ') and '{FD} ' in page:   # two indented reply options
            who, how = 'choice', 'text'
        out.append((who, how, shown.strip()))
    return out


def load():
    """-> {box id: {who, how, cast}} for the whole dump."""
    d = json.loads((ROOT / 'reference/text/jp-script.json').read_text())
    strings = d['strings']
    cast = collections.defaultdict(set)
    for t in d['tables'].values():
        keys = [s['pointer'] for s in t['slots'] if s['pointer'] in strings]
        here = {NAMES[i] for k in keys for i in re.findall(r'\{F9:(\w\w):', strings[k]['text'])}
        for k in keys:
            cast[k] |= here
    path = ROOT / 'reference/workflow/speaker-overrides.tsv'
    fixed = dict(row.split('\t')[:2] for row in path.read_text().splitlines() if row and not row.startswith('#')) if path.exists() else {}
    out = {}
    for key, v in strings.items():
        for n, (who, how, shown) in enumerate(boxes(v['text'])):
            if not shown:
                continue
            uid = f'{key}#{n}'
            if uid in fixed:
                who, how = fixed[uid], 'override'
            out[uid] = {'who': who, 'how': how, 'cast': sorted(cast[key])}
    return out


def main():
    out = load()
    (ROOT / 'reference/text/speakers.json').write_text(json.dumps(out, ensure_ascii=False, indent=1))
    how = collections.Counter(v['how'] for v in out.values())
    print(f'{len(out)} boxes: {dict(how)}')
    for who, n in collections.Counter(v['who'] for v in out.values()).most_common():
        print(f'  {n:5} {who or "(no face)"}')
    bare = [v for v in out.values() if not v['who']]
    print(f'no face but a named cast in the scene: {sum(bool(v["cast"]) for v in bare)} of {len(bare)}')


if __name__ == '__main__':
    main()
