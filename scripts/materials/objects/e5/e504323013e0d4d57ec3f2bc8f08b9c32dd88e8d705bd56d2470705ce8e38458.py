"""Decrypt script/config resources using captured original CxDec programs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path, PurePosixPath
import argparse
import collections
import hashlib
import json
import struct
import zlib
from codex_capture_core import execute_program
from codex_xp3 import XP3
WORK = Path(__file__).resolve().parent
TEXT_TYPES = {'.ks', '.tjs', '.csv', '.func', '.txt', '.ini'}

class Decoder:

    def __init__(self, bundle):
        self.bundle = bundle
        assert bundle['mask'] == 330 and bundle['offset'] == 558
        self.control = bytes.fromhex(bundle['control'])
        assert len(self.control) == 4096
        self.programs = {p['seed']: p for p in bundle['programs']}
        assert len(self.programs) == len(bundle['programs'])
        self.keys = {}
        for program in self.programs.values():
            result = self.get_keys(program['key'])
            assert result == bytes.fromhex(program['result'])[:11], program['seed']

    def get_keys(self, key):
        if key not in self.keys:
            program = self.programs[key & 127]

            def execute(arg):
                return execute_program(bytes.fromhex(program['code']), program['address'], self.control, self.bundle['control_address'], arg)
            r1 = execute(key >> 7)
            r2 = execute(~(key >> 7) & 4294967295)
            pos1, pos2 = (r2 >> 16, r2 & 65535)
            if pos1 == pos2:
                pos2 += 1
            self.keys[key] = struct.pack('<II', pos1, pos2) + bytes([r1 >> 8 & 255, r1 >> 16 & 255, r1 & 255 or 1])
        return self.keys[key]

    def decrypt(self, data, key):
        boundary = (key & 330) + 558
        output = bytearray(data)
        for low, high, part_key in [(0, min(boundary, len(data)), key), (boundary, len(data), key >> 16 ^ key)]:
            if low >= high:
                continue
            result = self.get_keys(part_key)
            pos1, pos2 = struct.unpack_from('<II', result)
            patch1, patch2, xor_key = result[8:11]
            table = bytes((v ^ xor_key for v in range(256)))
            output[low:high] = output[low:high].translate(table)
            for position, patch in [(pos1, patch1), (pos2, patch2)]:
                if low <= position < high:
                    output[position] ^= patch
        return bytes(output)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, default=WORK / 'codex_runtime_capture/runtime_programs.json')
    parser.add_argument('--game', type=Path, default=Path(_ptp_config.value('input_809bc28478')))
    args = parser.parse_args()
    bundle = json.loads(args.capture.read_text(encoding='utf-8'))
    plugin = args.game / 'plugin/hotokenser.tpm'
    assert hashlib.sha256(plugin.read_bytes()).hexdigest() == bundle['plugin_sha256']
    decoder = Decoder(bundle)
    archive = XP3(args.game / 'data.xp3')
    records = []
    excluded = []
    outroot = WORK / 'codex_verified_dec'
    for entry in archive.entries:
        name = entry['name']
        segment_size = sum((segment[2] for segment in entry['segments']))
        if segment_size != entry['original_size']:
            assert name.startswith('$$$ This is a protected archive. $$$'), name
            excluded.append({'name': name, 'reason': 'archive protection notice; not a game resource', 'declared_size': entry['original_size'], 'segment_size': segment_size})
            continue
        if PurePosixPath(name).suffix.lower() not in TEXT_TYPES:
            continue
        assert not PurePosixPath(name).is_absolute() and '..' not in PurePosixPath(name).parts and ('\x00' not in name)
        data = archive.read(name)
        assert len(data) == entry['original_size'], name
        bootstrap = data if name == 'startup.tjs' else None
        if entry['flags'] & 2147483648:
            data = decoder.decrypt(data, entry['adler'])
        if bootstrap is not None:
            marker = b'//!XP3FIRSTFILE!'
            initial_xor = bootstrap[0] ^ marker[0]
            boundary = (entry['adler'] & bundle['mask']) + bundle['offset']
            first = bytes((v ^ initial_xor for v in bootstrap[:boundary]))
            assert first.startswith(marker), 'Bootstrap marker mismatch'
            data = first + data[boundary:]
        assert zlib.adler32(data) & 4294967295 == entry['adler'], f'Checksum failed: {name}'
        destination = outroot.joinpath(*PurePosixPath(name).parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
        records.append({'name': name, 'size': len(data), 'adler': entry['adler'], **({'bootstrap_xor': initial_xor, 'boundary': boundary} if bootstrap is not None else {}), 'sha256': hashlib.sha256(data).hexdigest()})
    (WORK / 'codex_decryption_audit.json').write_text(json.dumps({'source': str(archive.path), 'capture': str(args.capture), 'capture_sha256': hashlib.sha256(args.capture.read_bytes()).hexdigest(), 'excluded': excluded, 'files': records}, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Verified scripts/configuration:', len(records))
    print('Types:', dict(collections.Counter((PurePosixPath(r['name']).suffix for r in records))))
    print('Output:', outroot)
if __name__ == '__main__':
    main()
