# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Read only the three text carriers from the verified Tengoku Switch NSP.

Requires an explicit local prod.keys path and pycryptodome. No key values or
complete game/native binaries are exported. Feed the output common directory
to tengoku_strayside_extract.py. Existing output files are not overwritten.
"""
import argparse
import hashlib
import json
from pathlib import Path
from _lib.tengoku_romfs import PlainRomfs
TITLE_ID = 72105972943478784
PROGRAM = '6249685da17b145e7273cc4a8e921998.nca'
CARRIERS = {'common/script.memfs': '27b71008ddc586076e03defff5d53d52e85dd9671fa4cbde49719797a7db6057', 'common/script.membody': '7bbfa2fe4e2bb9ff37a8bfecddd0ee9f5e431eafd8c72bae9008c59ac64a327b', 'common/cusvo_serihu.rson': '34184a2156eb6c04b5532d354a84a7a5c9aece3c1974b0ac8ab2f7cae593aa9a'}

def unpack(source, keyset, output):
    if any(((output / name).exists() for name in CARRIERS)):
        raise ValueError('Output text carriers already exist; choose a new workspace')
    romfs = PlainRomfs(source, keyset, TITLE_ID)
    try:
        if romfs.name != PROGRAM:
            raise ValueError('Different source build; reverify before using this adapter')
        files = romfs.files()
        payloads = {}
        for name, expected in CARRIERS.items():
            raw = romfs.read(*files[name])
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError(f'Source resource hash differs: {name}')
            payloads[name] = raw
        for name, raw in payloads.items():
            target = output / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as stream:
                stream.write(raw)
        summary = {'title_id': f'{TITLE_ID:016X}', 'romfs_files': len(files), 'exported': list(payloads)}
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return summary
    finally:
        romfs.close()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--keyset', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    unpack(args.source, args.keyset, args.out)
if __name__ == '__main__':
    main()
