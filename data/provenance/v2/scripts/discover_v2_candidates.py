import os
import sys
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed

V1_MANIFEST = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_dataset\scripts\curated_sources.json'
V2_BASE = r'C:\Users\hoang\.gemini\antigravity\scratch\string_instruments_dataset_v2'
os.makedirs(os.path.join(V2_BASE, 'scripts'), exist_ok=True)

# Load all v1 IDs so v2 is 100% disjoint
v1_data = json.load(open(V1_MANIFEST, encoding='utf-8'))
V1_IDS = {src['id'] for items in v1_data.values() for src in items}
print(f"Loaded {len(V1_IDS)} v1 source IDs to strictly exclude.", flush=True)

BLACKLIST = [
    'piano', 'orchestra', 'concerto', 'symphony', 'quartet', 'quintet', 'trio', 'duet', 'duo',
    'ensemble', 'band', 'choir', 'vocal', 'singing', 'lyrics', 'backing track', 'jam track',
    'lesson', 'tutorial', 'how to', 'review', 'unboxing', 'comparison', ' vs ', 'vs.',
    'synth', 'midi', 'vst', 'plugin', 'sample pack', 'loop pack', 'rain', 'nature', 'sleep',
    'meditation', 'study music', '1 hour', '2 hour', '3 hours', '10 hours', 'relaxing music',
    'pedal steel', 'lap steel', 'electric guitar', 'electric bass', 'bass guitar', 'fretless',
    'harpsichord', 'organ', 'flute', 'clarinet', 'oboe', 'trumpet', 'saxophone', 'drums', 'percussion',
    'viola da gamba', "viola d'amore", 'jaw harp', 'mouth harp', "jew's harp", 'harmonica',
    'bouzouki', 'ukulele', 'banjo', 'lute', 'balalaika', 'oud', 'sitar', 'koto', 'guzheng',
    'erhu', 'accordion', 'with guitar', 'with piano', 'with cello', 'with violin',
    'with viola', 'and guitar', 'and piano', 'and cello', 'and violin', 'and viola', 'and harp',
    'and mandolin', 'and bass', 'accompaniment', 'accompanied', 'karaoke', 'talk', 'interview',
    'podcast', 'masterclass', 'explained', 'reaction', 'tuning', 'tuner', 'metronome',
    'type beat', 'beat ', 'feat.', 'ft.', ' & ', ' + '
]

# Completely fresh, wide-genre queries across eras, countries, and styles
SEARCH_QUERIES = {
    'violin': [
        'Prokofiev Sonata for solo violin op 115',
        'Bartok Sonata for solo violin Sz 117',
        'Ernst Last Rose of Summer solo violin',
        'Kreisler Recitativo and Scherzo solo violin',
        'Milstein Paganiniana solo violin',
        'Biber Passacaglia solo violin',
        'Scottish fiddle solo unaccompanied strathspey reel',
        'Appalachian old time fiddle solo unaccompanied',
        'Scandinavian Swedish folk fiddle solo unaccompanied',
        'Klezmer OR Gypsy solo violin unaccompanied',
    ],
    'viola': [
        'Gyorgy Ligeti Sonata for solo viola',
        'Krzysztof Penderecki Cadenza for solo viola',
        'Max Reger Suite No 2 for solo viola op 131d',
        'Bach Cello Suite No 4 OR No 5 OR No 6 solo viola',
        'Aram Khachaturian Sonata Song for solo viola',
        'Igor Stravinsky Elegy for solo viola',
        'Paul Hindemith Sonata for solo viola op 11 no 5',
        'Gyorgy Kurtag Signs Games Messages solo viola',
        'Garth Knox Viola Spaces solo viola',
        'unaccompanied folk OR contemporary solo viola performance',
    ],
    'cello': [
        'Gyorgy Ligeti Sonata for solo cello',
        'Max Reger Suite for solo cello op 131c',
        'George Crumb Sonata for solo cello',
        'Eugene Ysaye Sonata for solo cello op 28',
        'Paul Hindemith Sonata for solo cello op 25 no 3',
        'Bach Cello Suite No 2 OR No 3 OR No 4 OR No 5 solo cello',
        'Bach Cello Suite No 6 solo cello unaccompanied',
        'Giovanni Sollima Lamentatio solo cello',
        'Nordic OR Scottish folk solo cello unaccompanied',
        'Gaspar Cassado Requiebros OR solo cello contemporary',
    ],
    'double_bass_arco': [
        'Bach Cello Suite No 2 OR No 3 solo double bass arco',
        'Dragonetti Waltz for solo double bass',
        'Vincent Persichetti Parable for solo double bass',
        'Stefano Scodanibbio solo double bass',
        'Frank Proto solo double bass unaccompanied',
        'Hans Fryba Suite Allemande OR Sarabande OR Gigue double bass',
        'David Anderson OR Emil Tabakov Motivy solo double bass',
        'Bottesini Capriccio di Bravura OR Nel Cor Piu solo double bass',
        'Gubaidulina OR Penderecki solo double bass',
        'unaccompanied classical bowed double bass solo piece',
    ],
    'double_bass_pizzicato': [
        'Autumn Leaves solo upright bass jazz unaccompanied',
        'All The Things You Are solo double bass unaccompanied',
        'Giant Steps OR Cherokee solo upright bass unaccompanied',
        'Misty OR My Funny Valentine solo upright bass jazz',
        'Summertime OR Fly Me To The Moon solo upright bass',
        'unaccompanied jazz double bass solo blues walking',
        'bossa nova OR samba solo upright bass unaccompanied',
        'Niels Henning Orsted Pedersen OR Dave Holland solo bass unaccompanied',
        'Christian McBride OR Avishai Cohen solo upright bass unaccompanied',
        'solo contrabass pizzicato jazz improvisation',
    ],
    'classical_guitar': [
        'Leo Brouwer Etude OR Un Dia de Noviembre classical guitar solo',
        'Roland Dyens Tango en Skai OR Fuoco classical guitar solo',
        'Mauro Giuliani Rossiniana OR Sonata classical guitar solo',
        'Matteo Carcassi Etude Op 60 classical guitar solo',
        'Domenico Scarlatti Sonata classical guitar solo',
        'John Dowland Fantasia OR Lachrimae classical guitar solo',
        'Manuel Ponce Variations OR Prelude classical guitar solo',
        'Antonio Lauro Vals Venezolano classical guitar solo',
        'Joaquin Rodrigo Invocacion y Danza OR En los Trigales classical guitar',
        'Gaspar Sanz Canarios OR Pavanas classical guitar solo',
    ],
    'steel_string_acoustic_guitar': [
        'Andy McKee Drifting OR Rylynn solo acoustic guitar',
        'Don Ross OR Antoine Dufour solo fingerstyle acoustic guitar',
        'Michael Hedges Aerial Boundaries solo acoustic guitar',
        'Mike Dawes OR Calum Graham solo acoustic guitar fingerstyle',
        'Mississippi John Hurt OR Piedmont ragtime acoustic guitar solo',
        'Doc Watson OR Tony Rice OR Bryan Sutton solo flatpicking acoustic guitar',
        'open D OR open G tuning acoustic guitar fingerstyle solo',
        'chord melody jazz solo steel string acoustic guitar',
        'Sungha Jung solo fingerstyle acoustic guitar cover',
        'country fingerpicking Chet Atkins OR Merle Travis style acoustic solo',
    ],
    'harp': [
        'Gabriel Faure Impromptu OR Chatelaine solo harp',
        'Marcel Tournier solo harp performance',
        'Paul Hindemith Sonata for harp solo',
        'Benjamin Britten Suite for harp op 83 solo',
        'Domenico Scarlatti Sonata solo harp',
        'Handel Theme and Variations OR Chaconne solo harp',
        'Elias Parish Alvars OR Louis Spohr solo harp',
        'Paraguayan harp solo traditional instrumental',
        'Scottish clarsach OR Welsh triple harp solo traditional',
        'Ludovico Einaudi OR Joe Hisaishi solo harp cover',
    ],
    'mandolin': [
        'Giuseppe Pettine OR Giovanni Gioviale solo mandolin',
        'Silvio Ranieri OR Emanuele Barbella solo mandolin',
        'Chris Thile solo mandolin unaccompanied live',
        'Mike Marshall OR David Grisman solo mandolin unaccompanied',
        'Bill Monroe OR Sam Bush solo bluegrass mandolin unaccompanied',
        'Brazilian choro solo mandolin bandolim unaccompanied',
        'Scottish OR Swedish folk solo mandolin unaccompanied',
        'Neapolitan Italian folk solo mandolin unaccompanied',
        'Bach Partita No 2 OR No 3 on solo mandolin',
        'Vivaldi OR Scarlatti solo mandolin unaccompanied',
    ]
}


def is_clean_title(title, inst):
    t = title.lower()
    for bad in BLACKLIST:
        if bad in t:
            return False
    if inst == 'viola' and ('violin' in t or ('cello' in t and 'suite' not in t and 'viola' not in t)):
        return False
    if inst == 'viola' and 'viola' not in t and 'bratsche' not in t:
        return False
    if inst == 'violin' and ('viola' in t or 'cello' in t or 'mandolin' in t or 'guitar' in t):
        return False
    if inst == 'violin' and ('violin' not in t and 'fiddle' not in t):
        return False
    if inst == 'cello' and ('violin' in t or 'viola' in t or 'guitar' in t or 'mandolin' in t or 'double bass' in t):
        return False
    if inst == 'cello' and 'cello' not in t and 'violoncello' not in t:
        return False
    if inst.startswith('double_bass'):
        if 'cello' in t and 'suite' not in t:
            return False
        if not any(w in t for w in ['double bass', 'upright bass', 'contrabass', 'arco bass', 'jazz bass', 'solo bass', 'bass solo']):
            return False
    if inst == 'classical_guitar' and ('steel' in t or 'electric' in t or 'ukulele' in t or 'harp' in t):
        return False
    if inst == 'steel_string_acoustic_guitar' and ('classical' in t or 'nylon' in t or 'ukulele' in t):
        return False
    if inst == 'mandolin' and ('guitar' in t or 'fiddle' in t or 'violin' in t or 'banjo' in t):
        return False
    if inst == 'mandolin' and 'mandolin' not in t and 'bandolim' not in t:
        return False
    if inst == 'harp' and ('guitar' in t or 'flute' in t or 'violin' in t or 'cello' in t):
        return False
    if inst == 'harp' and 'harp' not in t and 'clarsach' not in t and 'harpe' not in t:
        return False
    return True


def search_yt(query, n=10):
    cmd = [sys.executable, '-m', 'yt_dlp', '--flat-playlist', '--dump-json', f'ytsearch{n}:{query}']
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    items = []
    for line in res.stdout.splitlines():
        if not line.strip():
            continue
        try:
            d = json.loads(line)
            dur = d.get('duration') or 0
            if 55 <= dur <= 900:
                items.append({
                    'id': d.get('id'),
                    'title': d.get('title', ''),
                    'channel': d.get('channel') or d.get('uploader') or '',
                    'duration': dur,
                })
        except Exception:
            pass
    return items


def search_inst(inst, queries):
    seen = set(V1_IDS)
    kept = []
    for q in queries:
        try:
            for item in search_yt(q, n=8):
                if not item['id'] or item['id'] in seen:
                    continue
                if is_clean_title(item['title'], inst):
                    seen.add(item['id'])
                    item['query'] = q
                    kept.append(item)
        except Exception as e:
            print(f'  [{inst}] err on {q}: {e}', flush=True)
    print(f'[{inst}] found {len(kept)} NEW clean candidates (0 overlap with v1)', flush=True)
    return inst, kept


def main():
    all_candidates = {}
    with ThreadPoolExecutor(max_workers=9) as ex:
        futs = [ex.submit(search_inst, inst, qs) for inst, qs in SEARCH_QUERIES.items()]
        for f in as_completed(futs):
            inst, kept = f.result()
            all_candidates[inst] = kept

    out_path = os.path.join(V2_BASE, 'scripts', 'yt_candidates_v2.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(all_candidates, f, ensure_ascii=False, indent=2)

    # Also write readable table
    tbl_path = os.path.join(V2_BASE, 'scripts', 'candidates_v2_table.txt')
    with open(tbl_path, 'w', encoding='utf-8') as f:
        for k in ['violin','viola','cello','double_bass_arco','double_bass_pizzicato','classical_guitar','steel_string_acoustic_guitar','harp','mandolin']:
            f.write(f'\n=== {k} ({len(all_candidates[k])}) ===\n')
            for i, x in enumerate(all_candidates[k]):
                ch = (x.get('channel') or '')[:22]
                ti = (x.get('title') or '')[:85]
                f.write(f"{i:2d} | {x['id']} | {int(x['duration']):3d}s | {ch:22s} | {ti}\n")
    print('Saved candidates and readable table to', tbl_path, flush=True)


if __name__ == '__main__':
    main()
