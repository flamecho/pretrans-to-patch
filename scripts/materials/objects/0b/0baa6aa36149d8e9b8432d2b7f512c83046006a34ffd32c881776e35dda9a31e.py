"""Extract this base build's script bundles, catalog, and native method image."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
import hashlib
from pathlib import Path
import struct
import sys
WORK = Path(__file__).resolve().parent
SCRIPTS = Path(_ptp_config.value('input_9559c30c56'))
TOOLS = Path(_ptp_config.value('input_1c8db5d9b1'))
sys.path[:0] = [str(WORK / 'deps'), str(SCRIPTS), str(TOOLS)]
import bktr_romfs as bktr
from _lib.hoshioji_romfs import Romfs
from nca_stream_romfs import SecRomfs, parse_romfs
from sins_kaleido_assets import _script_bundle_map

def main():
    base, = Path(_ptp_config.value('input_0f587dbb2e')).rglob('*KALEIDO*.nsp')
    dest = WORK / 'original'
    bundles = dest / 'scripts'
    bundles.mkdir(parents=True, exist_ok=True)
    entries = {name: (offset, size) for name, offset, size in bktr.pfs0_list(str(base))}
    offset, size = entries['ea5aa8dd08c3c0d812d2dda8fd7e31a5.nca']
    ticket_offset, ticket_size = entries['010090802801a0000000000000000016.tik']
    with base.open('rb') as container:
        container.seek(ticket_offset)
        ticket = container.read(ticket_size)

    class Program(bktr.Nca):

        def _titlekey(self, _):
            from Crypto.Cipher import AES
            title_kek = self.keys[f'titlekek_{self.crypto_type2 - 1:02x}']
            return AES.new(bytes.fromhex(title_kek), AES.MODE_ECB).decrypt(ticket[384:400])
    keys = bktr.load_keys(_ptp_config.value('input_93febc6fc9'))
    program = Program(str(base), keys, off=offset, size=size)
    assert program.title_id == 72216474139336704
    with program.f:
        sid, = [i for i, header in enumerate(program.fsh) if header[8:12] == b'IVFC']
        fs = program.fsh[sid]
        levels = [struct.unpack_from('<QQI', fs, 24 + i * 24) for i in range(6)]
        verified = Romfs(bktr.pick_romfs_reader(program, sid).read, levels, fs[200:232])

        class VerifiedSection:

            def read(self, section, offset, size):
                assert section == sid
                return verified.read(offset - levels[-1][0], size)
        reader = VerifiedSection()
        reader.levels = {sid: (b'IVFC', levels, struct.unpack_from('<QQ', fs, 376))}
        romfs = SecRomfs(reader, sid)
        files, _ = parse_romfs(romfs)
        by_name = {name: (offset, size) for name, offset, size in files}
        catalog = romfs.read(*by_name['Data/StreamingAssets/aa/catalog.bin'])
        (dest / 'catalog.bin').write_bytes(catalog)
        (dest / 'global-metadata.dat').write_bytes(romfs.read(*by_name['Data/Managed/Metadata/global-metadata.dat']))
        by_bundle = {Path(name).name: (offset, size) for name, offset, size in files if name.endswith('.bundle')}
        for name in _script_bundle_map(catalog):
            (bundles / name).write_bytes(romfs.read(*by_bundle[name]))
        for section, fs in enumerate(program.fsh):
            if fs[3] != 2 or fs[2] != 1 or (not program.section_size(section)):
                continue
            pfs_offset, pfs_size = struct.unpack_from('<QQ', fs, 64)
            exefs = bktr.SecReader(program, section)
            magic, count, strings_size, _ = struct.unpack('<4sIII', exefs.read(pfs_offset, 16))
            assert magic == b'PFS0' and 0 < count < 30
            entries_size = count * 24
            directory = exefs.read(pfs_offset + 16, entries_size + strings_size)
            strings = directory[entries_size:]
            for i in range(count):
                offset, size, name_at = struct.unpack_from('<QQI', directory, i * 24)
                name = strings[name_at:strings.index(b'\x00', name_at)]
                if name == b'main':
                    relative = 16 + entries_size + strings_size + offset
                    assert relative + size <= pfs_size
                    nso = exefs.read(pfs_offset + relative, size)
                    assert nso[:4] == b'NSO0' and nso[64:96] == bytes.fromhex('aef1fb44a4223fba3cc364199ce3aa67').ljust(32, b'\x00'), nso[64:96].hex()
                    checksum = hashlib.sha256(nso).hexdigest()
                    assert checksum == '996d0db5520970108648dfd12177b6b10366e5f1d73388a58f6cf0c3b526e477'
                    (dest / 'main').write_bytes(nso)
                    print('Original main:', checksum)
                    break
            if (dest / 'main').is_file():
                break
        if not (dest / 'main').is_file():
            raise ValueError('main not found in the audited base build')
    print('Verified script bundles:', len(list(bundles.glob('*.bundle'))))
if __name__ == '__main__':
    main()
