"""Read verified files directly from a Switch NSP/XCI without expanding its media."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import argparse
import json
import re
import struct
import sys
SKILL = Path(_ptp_config.value('input_2003b8787c'))
sys.path.insert(0, str(SKILL))
import bktr_romfs as B
from _lib.hoshioji_romfs import Romfs
from nca_stream_romfs import SecRomfs, parse_romfs

class ResourceReader:

    def __init__(self, source, work):
        self.source = Path(source)
        self.work = Path(work)
        self.work.mkdir(parents=True, exist_ok=True)
        self.keys = B.load_keys(_ptp_config.value('input_97b7265277'))
        with self.source.open('rb') as f:
            magic = f.read(4)
        if magic == b'PFS0':
            entries = B.pfs0_list(str(self.source))
        else:
            from nca_stream_romfs import parse_xci
            entries = parse_xci(str(self.source))
        candidates = [e for e in entries if e[0].endswith('.nca')]
        name, off, size = max(candidates, key=lambda e: e[2])
        ticket = None
        for tn, to, tl in entries:
            if tn.endswith('.tik'):
                with self.source.open('rb') as f:
                    f.seek(to)
                    ticket = self.work / 'source.tik'
                    ticket.write_bytes(f.read(tl))
                break
        self.nca = B.Nca(str(self.source), self.keys, str(ticket) if ticket else None, off=off, size=size)
        (self.work / 'title.txt').write_text(f'{self.nca.title_id:016X}\n', encoding='ascii')
        sid, = [i for i, f in enumerate(self.nca.fsh) if f[8:12] == b'IVFC']
        fs = self.nca.fsh[sid]
        levels = [struct.unpack_from('<QQI', fs, 24 + i * 24) for i in range(6)]
        raw = B.pick_romfs_reader(self.nca, sid)
        self.verified = Romfs(raw.read, levels, fs[200:232])
        outer = self

        class View:

            def read(self, section, offset, length):
                return outer.verified.read(offset - levels[-1][0], length)
        view = View()
        view.levels = {sid: (b'IVFC', levels, struct.unpack_from('<QQ', fs, 376))}
        self.fs = SecRomfs(view, sid)
        entries, _ = parse_romfs(self.fs)
        self.entries = {n: (o, l) for n, o, l in entries}

    def read(self, name):
        return self.fs.read(*self.entries[name])

    def close(self):
        self.nca.f.close()

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path)
    ap.add_argument('work', type=Path)
    ap.add_argument('--select', help='Regular expression selecting RomFS names')
    ap.add_argument('--max-size', type=int, default=80000000)
    args = ap.parse_args()
    rr = ResourceReader(args.source, args.work)
    try:
        listing = {n: length for n, (_, length) in rr.entries.items()}
        (args.work / 'romfs_files.json').write_text(json.dumps(listing, ensure_ascii=False, indent=2), encoding='utf-8')
        print('RomFS files', len(listing))
        for name, length in listing.items():
            if args.select and re.search(args.select, name, re.I) and (length <= args.max_size):
                dst = args.work / 'resources' / name
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(rr.read(name))
                print(length, name)
    finally:
        rr.close()
if __name__ == '__main__':
    main()
