# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
from __future__ import annotations
import argparse
import contextlib
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import nsp_plainromfs as nr
import switch_nca as sn
from Crypto.Cipher import AES
from Crypto.Util import Counter
TITLE_ID = '010058701CFC4000'
SOURCE_BYTES = 3440739168

def unpack(source: Path, keys_path: Path, output: Path) -> dict:
    if source.stat().st_size != SOURCE_BYTES:
        raise ValueError('Input size differs from the verified MIX DUNK edition')
    entries = nr.pfs0(str(source))
    keys = sn.load_keys(str(keys_path))
    program = next((entry for entry in entries if entry[0] == '8404ba26b235ab9b358364da5481b4b5.nca'))
    tickets = [entry for entry in entries if entry[0].endswith('.tik')]
    if len(tickets) != 1:
        raise ValueError('Expected one ticket')
    with source.open('rb') as stream:
        stream.seek(tickets[0][1])
        ticket = stream.read(tickets[0][2])
    with contextlib.redirect_stdout(io.StringIO()):
        nca = nr.Nca(str(source), program[1], keys, ticket)
    verified = set()
    files_written = []
    try:
        actual_title = f"{struct.unpack_from('<Q', nca.hdr, 528)[0]:016X}"
        if actual_title != TITLE_ID or nca.hdr[517] != 0:
            raise ValueError('Wrong title or content type')
        if any(struct.unpack_from('<QQ', nca.fsh, 376)):
            raise ValueError('Unexpected compression')
        levels = [struct.unpack_from('<QQI', nca.fsh, 24 + index * 24) for index in range(6)]
        view = nr.SecView(nca, levels[-1][0])
        data_size = levels[-1][1]
        block_size = 1 << levels[-1][2]

        def verify_range(offset: int, size: int) -> None:
            if offset < 0 or offset + size > data_size:
                raise ValueError('RomFS range outside the IVFC data layer')
            if not size:
                return
            for block in range(offset // block_size, (offset + size - 1) // block_size + 1):
                if block in verified:
                    continue
                position = block * block_size
                raw = view.read(position, min(block_size, data_size - position))
                digest = hashlib.sha256(raw + b'\x00' * (block_size - len(raw))).digest()
                if digest != nca.read(levels[-2][0] + block * 32, 32):
                    raise ValueError(f'IVFC leaf check failed at {block}')
                verified.add(block)
        verify_range(0, 80)
        header = struct.unpack('<10Q', view.read(0, 80))
        verify_range(header[3], header[4])
        verify_range(header[7], header[8])
        files, data_base = nr.parse_romfs(view)
        for name, offset, size in files:
            is_event = name.startswith('Data/StreamingAssets/ExternalData/Event/')
            is_config = name in {'Data/Managed/Metadata/global-metadata.dat', 'Data/resources.assets', 'Data/globalgamemanagers', 'Data/ScriptingAssemblies.json', 'Data/RuntimeInitializeOnLoads.json', 'Data/StreamingAssets/GameFixed/fixed_choiceData.json', 'Data/StreamingAssets/aa/catalog.bin', 'Data/StreamingAssets/aa/settings.json', 'Data/StreamingAssets/aa/AddressablesLink/link.xml'}
            is_list = '/list_assets_' in name
            is_adv = name.endswith(('packedassetsinternal_assets_adv_pre_adv.bundle', 'packedassetsinternal_assets_adv_pre_advdictmini.bundle', 'packedassetsinternal_assets_adv_pre_advdictpopup.bundle'))
            if not (is_event or is_config or is_list or is_adv):
                continue
            verify_range(offset, size)
            target = (output / 'romfs' / name).resolve()
            if (output / 'romfs').resolve() not in target.parents:
                raise ValueError('Unsafe source member path')
            target.parent.mkdir(parents=True, exist_ok=True)
            raw = view.read(offset, size)
            target.write_bytes(raw)
            files_written.append({'path': name, 'bytes': size, 'sha256': hashlib.sha256(raw).hexdigest()})
        sid = 0
        fs = nca.hdr[1024:1536]
        start = nca.secs[sid][0]
        high = int.from_bytes(fs[320:328], 'little')

        def exefs_read(offset: int, size: int) -> bytes:
            aligned = offset & ~15
            padding = offset - aligned
            cipher = AES.new(nca.key, AES.MODE_CTR, counter=Counter.new(128, initial_value=high << 64 | start + aligned >> 4))
            nca.f.seek(program[1] + start + aligned)
            raw = nca.f.read((padding + size + 15) // 16 * 16)
            return cipher.decrypt(raw)[padding:padding + size]
        pfs_offset, pfs_size = struct.unpack_from('<QQ', fs, 64)
        pfs_header = exefs_read(pfs_offset, 16)
        if pfs_header[:4] != b'PFS0':
            raise ValueError('Invalid ExeFS PFS0')
        count, string_size = struct.unpack_from('<II', pfs_header, 4)
        table = exefs_read(pfs_offset + 16, count * 24 + string_size)
        strings = table[count * 24:]
        content_offset = pfs_offset + 16 + count * 24 + string_size
        exefs = []
        for index in range(count):
            offset, size, name_offset, _ = struct.unpack_from('<QQII', table, index * 24)
            name = strings[name_offset:strings.index(0, name_offset)].decode('utf-8')
            if name not in {'main', 'main.npdm'}:
                continue
            if content_offset - pfs_offset + offset + size > pfs_size:
                raise ValueError('ExeFS member exceeds declared PFS0')
            raw = exefs_read(content_offset + offset, size)
            target = output / 'exefs' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            exefs.append({'path': name, 'bytes': size, 'sha256': hashlib.sha256(raw).hexdigest()})
    finally:
        nca.f.close()
    digest = hashlib.sha256()
    with source.open('rb') as stream:
        for block in iter(lambda: stream.read(8 << 20), b''):
            digest.update(block)
    if digest.hexdigest() != 'e08c28493961163f80c08f36b97c9626f5cae28e4d6b48dd17f64603bf34b23f':
        raise ValueError('NSP SHA-256 differs from the verified MIX DUNK edition')
    result = {'title': 'MIX DUNK KING OF BASKETBALL', 'title_id': TITLE_ID, 'source': str(source), 'source_bytes': SOURCE_BYTES, 'source_sha256': digest.hexdigest(), 'program_nca': program[0], 'romfs_files': len(files), 'verified_IVFC_leaf_blocks': len(verified), 'selected_files': files_written, 'exefs': exefs, 'runtime_tested': False}
    output.mkdir(parents=True, exist_ok=True)
    (output / 'unpack_summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k != 'selected_files'}, ensure_ascii=False, indent=2))
    print(f'Selected text/reader resources: {len(files_written)}')
    return result

def main() -> None:
    parser = argparse.ArgumentParser(description='Read-only MIX DUNK NSP text/reader resource export')
    parser.add_argument('source', type=Path)
    parser.add_argument('--keys', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    unpack(args.source, args.keys, args.out)
if __name__ == '__main__':
    main()
