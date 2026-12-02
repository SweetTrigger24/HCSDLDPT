"""Package source or source+dataset without local credentials and virtualenv."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path
from src.config import ROOT


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--with-data',action='store_true')
    args=parser.parse_args();out=ROOT/'dist';out.mkdir(exist_ok=True)
    target=out/('cbar_strings_complete.zip' if args.with_data else 'cbar_strings_source.zip')
    excluded={'.venv','.git','__pycache__','.pytest_cache','dist','.browser_profile','tmp'}
    paths=[]
    # Do not recurse into virtualenv or archives while collecting files.
    import os
    for current,dirs,files in os.walk(ROOT):
        dirs[:]=[d for d in dirs if d not in excluded]
        # Historical backups are retained locally; packages contain the current corpus.
        if Path(current)==ROOT/'outputs':dirs[:]=[d for d in dirs if d!='history']
        for name in files:
            p=Path(current)/name;rel=p.relative_to(ROOT)
            if name=='.env' or name.endswith(('.log','.pyc')):continue
            if not args.with_data:
                if p.suffix=='.wav' or (rel.parts[0]=='outputs' and p.suffix=='.zip'):continue
            paths.append(p)
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in sorted(paths):z.write(p,'cbar_strings/'+p.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(target) as z:
        bad=z.testzip()
        if bad:raise ValueError('Archive CRC failure: '+bad)
        if any(n.rsplit('/',1)[-1]=='.env' for n in z.namelist()):raise AssertionError('Credential file included')
    record={'archive':target.name,'files':len(paths),'bytes':target.stat().st_size,
        'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'includes_audio':args.with_data,'includes_credentials':False}
    target.with_suffix('.json').write_text(json.dumps(record,indent=2),encoding='utf-8');print(json.dumps(record,indent=2))


if __name__=='__main__':main()
