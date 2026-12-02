import os
import sys
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed

V1_MANIFEST = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_dataset\scripts\curated_sources.json'
V2_MANIFEST = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_dataset_v2\scripts\curated_sources_v2.json'
TEST_BASE = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_test_set'
os.makedirs(os.path.join(TEST_BASE, 'scripts'), exist_ok=True)

# Strictly exclude ALL v1 + v2 source IDs!
EXCLUDE_IDS = set()
for p in [V1_MANIFEST, V2_MANIFEST]:
    if os.path.exists(p):
        d = json.load(open(p, encoding='utf-8'))
        for items in d.values():
            for src in items:
                EXCLUDE_IDS.add(src['id'])
# Also exclude earlier 3 eval_external IDs
EXCLUDE_IDS.update({'poo_IKoyOw8', 'thqUc1bf8IU', 'SR3eHELsQzM'})
print(f"Loaded {len(EXCLUDE_IDS)} excluded IDs (v1 + v2 + eval_external).", flush=True)

BLACKLIST = [
    'piano', 'orchestra', 'concerto', 'symphony', 'quartet', 'quintet', 'trio', 'duet', 'duo',
    'ensemble', 'band', 'choir', 'vocal', 'singing', 'lyrics', 'backing track', 'jam track',
    'lesson', 'tutorial', 'how to', 'review', 'unboxing', 'comparison', ' vs ', 'vs.',
    'synth', 'midi', 'vst', 'plugin', 'sample pack', 'loop pack', 'rain', 'nature', 'sleep',
    'meditation', 'study music', '1 hour', '2 hour', '3 hours', '10 hours', 'relaxing music',
    'pedal steel', 'lap steel', 'electric guitar', 'electric bass', 'bass guitar', 'fretless',
    'harpsichord', 'organ', 'flute', 'clarinet', 'oboe', 'trumpet', 'saxophone', 'drums', 'percussion',
    'viola da gamba', "viola d'amore", 'jaw harp', 'mouth harp', "jew's harp", 'harmonica',
    'accordion', 'with guitar', 'with piano', 'with cello', 'with violin', 'with viola',
    'and guitar', 'and piano', 'and cello', 'and violin', 'and viola', 'and harp',
    'and mandolin', 'and bass', 'accompaniment', 'accompanied', 'karaoke', 'talk', 'interview',
    'podcast', 'masterclass', 'explained', 'reaction', 'tuning', 'tuner', 'metronome',
    'type beat', 'feat.', 'ft.', ' & ', ' + ', 'tab ', 'tabs'
]

QUERIES = {
    # 8 In-distribution classes (completely fresh composers/pieces!)
    'violin': [
        'Bach Partita No 3 in E major BWV 1006 solo violin',
        'Paganini Caprice No 1 OR No 9 OR No 16 solo violin',
        'Locatelli Caprice solo violin unaccompanied',
    ],
    'viola': [
        'Bach Cello Suite No 4 OR No 5 solo viola unaccompanied',
        'Telemann Fantasia No 3 OR No 9 OR No 12 solo viola',
        'Max Reger Suite No 3 Op 131d solo viola',
    ],
    'cello': [
        'Bach Cello Suite No 3 OR No 4 OR No 5 solo cello',
        'Piatti Caprice No 4 OR No 12 solo cello',
        'Max Reger Suite No 2 OR No 3 Op 131c solo cello',
    ],
    'double_bass_arco': [
        'Bach Cello Suite No 3 OR No 5 on solo double bass',
        'Bottesini Study OR Capriccio solo double bass unaccompanied',
        'Hans Fryba Suite Sarabande OR Gavotte double bass',
    ],
    'double_bass_pizzicato': [
        'All The Things You Are solo upright bass unaccompanied',
        'There Will Never Be Another You solo upright bass',
        'Blue Monk OR Billie Bounce solo double bass pizzicato',
    ],
    'classical_guitar': [
        'Heitor Villa-Lobos Etude No 7 OR No 11 OR No 12 classical guitar',
        'Francisco Tarrega Recuerdos de la Alhambra classical guitar solo',
        'Mauro Giuliani Sonata Op 15 OR Etude classical guitar',
    ],
    'steel_string_acoustic_guitar': [
        'fingerstyle acoustic guitar solo steel string original instrumental',
        'DADGAD acoustic guitar solo folk instrumental',
        'acoustic guitar flatpicking solo bluegrass traditional',
    ],
    'harp': [
        'Debussy Arabesque OR Girl with Flaxen Hair solo harp',
        'Alphonse Hasselmans Etude OR Guitare solo harp',
        'Celtic harp solo traditional Irish Scottish instrumental',
    ],
    'mandolin': [
        'Bach Partita No 1 OR No 3 solo mandolin unaccompanied',
        'Raffaele Calace Prelude No 5 OR No 6 OR No 11 solo mandolin',
        'solo mandolin bluegrass folk tune unaccompanied',
    ],
    # 5 Out-of-Distribution (OOD) similar string instruments
    'ukulele': [
        'solo fingerstyle ukulele instrumental classical OR folk',
        'classical ukulele solo Bach OR Tarrega unaccompanied',
        'fingerstyle ukulele solo cover instrumental no vocals',
    ],
    'banjo': [
        'clawhammer banjo solo unaccompanied traditional folk',
        '5-string bluegrass banjo solo unaccompanied instrumental',
        'classical OR melodic banjo solo unaccompanied',
    ],
    'erhu': [
        'solo erhu unaccompanied Chinese traditional music',
        'erhu solo Horse Racing OR Moon Reflected Erquan unaccompanied',
        'unaccompanied solo erhu performance',
    ],
    'guzheng': [
        'solo guzheng unaccompanied traditional Chinese music',
        'guzheng solo Fighting the Typhoon OR High Mountain Flowing Water',
        'dan tranh solo traditional Vietnamese unaccompanied',
    ],
    'lute': [
        'Renaissance lute solo John Dowland unaccompanied',
        'Baroque lute solo Sylvius Leopold Weiss OR Bach unaccompanied',
        'solo lute classical piece unaccompanied',
    ],
}

REQUIRED_TOKENS = {
    'violin': ['violin', 'fiddle'],
    'viola': ['viola', 'bratsche'],
    'cello': ['cello', 'violoncello'],
    'double_bass_arco': ['double bass', 'contrabass', 'upright bass', 'bass'],
    'double_bass_pizzicato': ['double bass', 'upright bass', 'contrabass', 'bass solo', 'solo bass'],
    'classical_guitar': ['guitar', 'guitarra', 'klassische'],
    'steel_string_acoustic_guitar': ['guitar', 'fingerstyle', 'flatpicking'],
    'harp': ['harp', 'harpe', 'clarsach'],
    'mandolin': ['mandolin', 'mandolino', 'bandolim'],
    'ukulele': ['ukulele', 'uke'],
    'banjo': ['banjo'],
    'erhu': ['erhu', '二胡'],
    'guzheng': ['guzheng', '古筝', '古箏', 'dan tranh', 'đàn tranh'],
    'lute': ['lute', 'luth', 'laute', 'liuto'],
}

FORBID_BY_INST = {
    'violin': ['viola', 'cello', 'mandolin', 'guitar', 'erhu'],
    'viola': ['violin', 'mandolin', 'guitar'],
    'cello': ['violin', 'viola', 'guitar', 'mandolin', 'double bass'],
    'double_bass_arco': ['guitar', 'ukulele', 'banjo'],
    'double_bass_pizzicato': ['guitar', 'ukulele', 'banjo', 'violin'],
    'classical_guitar': ['steel', 'electric', 'ukulele', 'harp', 'lute', 'banjo'],
    'steel_string_acoustic_guitar': ['classical', 'nylon', 'ukulele', 'banjo', 'lute'],
    'harp': ['guitar', 'violin', 'cello', 'guzheng', 'lute'],
    'mandolin': ['guitar', 'violin', 'fiddle', 'banjo', 'ukulele'],
    'ukulele': ['guitar', 'banjo', 'mandolin', 'harp'],
    'banjo': ['guitar', 'fiddle', 'mandolin', 'violin', 'ukulele'],
    'erhu': ['guitar', 'guzheng', 'pipa', 'violin', 'cello'],
    'guzheng': ['erhu', 'pipa', 'dizi', 'guitar', 'harp', 'violin'],
    'lute': ['guitar', 'harp', 'mandolin', 'violin', 'cello'],
}


def is_clean(title, inst):
    t = title.lower()
    if any(b in t for b in BLACKLIST):
        return False
    if not any(req in t for req in REQUIRED_TOKENS[inst]):
        return False
    if any(fb in t for fb in FORBID_BY_INST.get(inst, [])):
        return False
    return True


def search_one(inst, qs):
    seen = set(EXCLUDE_IDS)
    kept = []
    for q in qs:
        try:
            r = subprocess.run(
                [sys.executable, '-m', 'yt_dlp', '--flat-playlist', '--dump-json', f'ytsearch8:{q}'],
                capture_output=True, text=True, timeout=50
            )
            for line in r.stdout.splitlines():
                if not line.strip():
                    continue
                d = json.loads(line)
                vid = d.get('id')
                dur = d.get('duration') or 0
                title = d.get('title') or ''
                if not vid or vid in seen or not (50 <= dur <= 700):
                    continue
                if is_clean(title, inst):
                    seen.add(vid)
                    kept.append({
                        'id': vid, 'title': title,
                        'channel': d.get('channel') or d.get('uploader') or '',
                        'duration': dur, 'query': q
                    })
        except Exception as e:
            print(f"  [{inst}] err: {e}", flush=True)
    print(f"[{inst:28s}] found {len(kept):2d} NEW clean candidates", flush=True)
    return inst, kept


def main():
    out = {}
    with ThreadPoolExecutor(max_workers=14) as ex:
        futs = [ex.submit(search_one, k, qs) for k, qs in QUERIES.items()]
        for f in as_completed(futs):
            k, kept = f.result()
            out[k] = kept

    json_path = os.path.join(TEST_BASE, 'scripts', 'test_candidates.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    tbl_path = os.path.join(TEST_BASE, 'scripts', 'test_candidates_table.txt')
    with open(tbl_path, 'w', encoding='utf-8') as f:
        for k in QUERIES.keys():
            f.write(f"\n=== {k} ({len(out[k])}) ===\n")
            for i, x in enumerate(out[k][:12]):
                ch = (x.get('channel') or '')[:22]
                ti = (x.get('title') or '')[:82]
                f.write(f"{i:2d} | {x['id']} | {int(x['duration']):3d}s | {ch:22s} | {ti}\n")
    print("Saved table to", tbl_path, flush=True)


if __name__ == '__main__':
    main()
