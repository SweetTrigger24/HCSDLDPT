import os, sys, json, subprocess
from concurrent.futures import ThreadPoolExecutor

V1_MANIFEST = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_dataset\scripts\curated_sources.json'
V2_CAND = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_dataset_v2\scripts\yt_candidates_v2.json'
v1_ids = {s['id'] for items in json.load(open(V1_MANIFEST, encoding='utf-8')).values() for s in items}
v2_data = json.load(open(V2_CAND, encoding='utf-8'))
seen = set(v1_ids) | {x['id'] for x in v2_data['mandolin']}

extra_queries = [
    'solo mandolin Bach Partita OR Sonata unaccompanied',
    'unaccompanied solo mandolin classical prelude',
    'solo mandolin jazz OR swing standard',
    'solo mandolin Celtic Irish reel jig unaccompanied',
    'solo mandolin Italian tarantella OR serenade',
    'solo mandolin contemporary modern piece',
]
bad = ['guitar','fiddle','violin','banjo','piano','orchestra','concerto','duet','duo','trio','quartet','band','vocal','lesson','tutorial','backing','review','tab ',' & ']

def run_q(q):
    r = subprocess.run([sys.executable, '-m', 'yt_dlp', '--flat-playlist', '--dump-json', f'ytsearch8:{q}'], capture_output=True, text=True, timeout=45)
    out = []
    for line in r.stdout.splitlines():
        if not line.strip(): continue
        d = json.loads(line)
        t = (d.get('title') or '').lower()
        dur = d.get('duration') or 0
        if 'mandolin' in t and 55 <= dur <= 700 and not any(b in t for b in bad):
            out.append({'id': d['id'], 'title': d.get('title',''), 'channel': d.get('channel') or d.get('uploader') or '', 'duration': dur, 'query': q})
    return out

added = []
with ThreadPoolExecutor(max_workers=6) as ex:
    for res in ex.map(run_q, extra_queries):
        for item in res:
            if item['id'] not in seen:
                seen.add(item['id'])
                added.append(item)
                v2_data['mandolin'].append(item)

json.dump(v2_data, open(V2_CAND, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print(f"Added {len(added)} more mandolin candidates (total now {len(v2_data['mandolin'])})")
for i, x in enumerate(added):
    print(f"  +{i:2d} | {x['id']} | {int(x['duration']):3d}s | {x['channel'][:22]:22s} | {x['title'][:80]}")
