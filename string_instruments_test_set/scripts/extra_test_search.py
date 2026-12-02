import sys, json, subprocess
from concurrent.futures import ThreadPoolExecutor

V1 = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_dataset\scripts\curated_sources.json'
V2 = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_dataset_v2\scripts\curated_sources_v2.json'
TC = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_test_set\scripts\test_candidates.json'
excl = {s['id'] for p in [V1, V2] for items in json.load(open(p, encoding='utf-8')).values() for s in items}
tc = json.load(open(TC, encoding='utf-8'))
for items in tc.values():
    for x in items:
        excl.add(x['id'])

qs = [
    ('lute', 'Paul ODette OR Hopkinson Smith OR Nigel North lute solo'),
    ('lute', 'baroque lute solo suite unaccompanied'),
    ('double_bass_arco', 'solo double bass arco classical piece unaccompanied'),
    ('double_bass_arco', 'Bach Cello Suite solo contrabass bowed'),
]
bad = ['piano','orchestra','concerto','duet','duo','trio','quartet','vocal','sing','lesson','tutorial','guitar','violin','cello and']

def run_one(pair):
    k, q = pair
    r = subprocess.run([sys.executable, '-m', 'yt_dlp', '--flat-playlist', '--dump-json', f'ytsearch8:{q}'], capture_output=True, text=True, timeout=45)
    out = []
    for line in r.stdout.splitlines():
        if not line.strip(): continue
        d = json.loads(line)
        t = (d.get('title') or '').lower()
        dur = d.get('duration') or 0
        if d['id'] not in excl and 50 <= dur <= 700 and not any(b in t for b in bad):
            if (k == 'lute' and any(w in t for w in ['lute','luth','laute'])) or (k == 'double_bass_arco' and any(w in t for w in ['double bass','contrabass','bass'])):
                out.append((k, d['id'], int(dur), (d.get('channel') or '')[:22], d.get('title','')[:80]))
    return out

with ThreadPoolExecutor(max_workers=4) as ex:
    for res in ex.map(run_one, qs):
        for row in res:
            print(f"{row[0]:18s} | {row[1]} | {row[2]:3d}s | {row[3]:22s} | {row[4]}")
