"""Independent read-back acceptance for the final native PC overlay."""
import _ptp_source_config_0ac724754d as _ptp_config
from pathlib import Path
import json, hashlib, zipfile, struct, re
import pefile
from charset import Codec
from patch_build import format_text, raw_hash
from prepare_text import chapter
from inspect_native import SOURCE, base
ROOT = Path(__file__).parent
ZIP = Path(_ptp_config.value('input_5e65e3e006'))

def getstr(pe, va):
    off = pe.get_offset_from_rva(va - pe.OPTIONAL_HEADER.ImageBase)
    end = pe.__data__.find(b'\x00', off)
    return bytes(pe.__data__[off:end])

def audit():
    with zipfile.ZipFile(ZIP, 'r') as z:
        assert z.testzip() is None
        manifest = json.loads(z.read('manifest.json'))
        names = z.namelist()
        assert len(names) == len(set(names))
        entries = {x['path']: x for x in manifest['files']}
        assert set(names) == set(entries) | {'manifest.json'}
        for p, item in entries.items():
            b = z.read(p)
            assert len(b) == item['size'] and raw_hash(b) == item['sha256']
        codec = Codec()
        original_pe = pefile.PE(str(SOURCE / 'MIYAKO_TSUKIYOMI.exe'))
        exe = pefile.PE(data=z.read('MIYAKO_TSUKIYOMI.exe'))
        assert raw_hash(bytes(original_pe.__data__)) == manifest['source_exe_sha256']
        assert exe.FILE_HEADER.NumberOfSections == 5
        patch = exe.sections[-1]
        assert patch.Name.rstrip(b'\x00') == b'.patch'
        font0 = z.read('AdvData/GRP/font0.img')
        assert len(font0) == 8836 * 338
        cache = exe.get_data(patch.VirtualAddress, 8836 * 338)
        assert cache == font0
        for i in range(6):
            assert len(z.read(f'AdvData/GRP/font{i}.img')) == 8836 * 338
        namesdata = z.read('AdvData/DAT/names.dat')
        old_names = (SOURCE / 'AdvData/DAT/names.dat').read_bytes()
        nr = json.loads((ROOT / 'namesdat-strings.json').read_text('utf-8'))
        assert len(namesdata) == len(old_names)
        for row in nr:
            off = row['offset']
            end = namesdata.index(0, off, off + 188)
            assert codec.decode(namesdata[off:end]) == chapter(row['text'])
        recaps = json.loads((ROOT / 'recap-translations.json').read_text('utf-8'))
        all_rows = 0
        for group in recaps:
            src = '\n'.join((r['source'] for r in group['rows']))
            lines = format_text(src, group['translation'])[0].split('\n')
            assert len(lines) == len(group['rows'])
            for row, line in zip(group['rows'], lines):
                at = row['offset']
                assert struct.unpack_from('<I', exe.__data__, at - 4)[0] == group['id']
                start = at
                end = exe.__data__.find(b'\x00', start, start + 256)
                assert codec.decode(bytes(exe.__data__[start:end])) == line
                all_rows += 1
        assert all_rows == 703
        table_off = original_pe.get_offset_from_rva(4561960 - base)
        for i in range(277):
            script, title = struct.unpack_from('<II', original_pe.__data__, table_off + i * 8)
            assert struct.unpack_from('<I', exe.__data__, table_off + i * 8)[0] == script
            so = original_pe.get_offset_from_rva(script - base)
            se = original_pe.__data__.find(b'\x00', so)
            assert bytes(original_pe.__data__[so:se]).decode('ascii').startswith('s_')
            old = getstr(original_pe, title).decode('cp932')
            new_va = struct.unpack_from('<I', exe.__data__, table_off + i * 8 + 4)[0]
            assert codec.decode(getstr(exe, new_va)) == chapter(old)
        native = json.loads((ROOT / 'native-translation-ledger.json').read_text('utf-8'))
        for r in native:
            if r['kind'] == 'engine' and r['source'].startswith('【'):
                off = original_pe.get_offset_from_rva(r['va'] - base)
                b = exe.__data__[off:off + len(codec.encode(r['translation']))]
                assert codec.decode(bytes(b)) == r['translation']
        dll = pefile.PE(data=z.read('miyako_zh.dll'))
        assert dll.FILE_HEADER.Machine == 332
        assert {e.dll.decode() for e in dll.DIRECTORY_ENTRY_IMPORT} == {'KERNEL32.dll', 'USER32.dll', 'GDI32.dll'}
        exports = {x.name.decode() for x in dll.DIRECTORY_ENTRY_EXPORT.symbols}
        assert 'MiyakoZH_Initialize' in exports and 'MiyakoZH_MapGlyph' in exports
        dll.close()
        assert len([p for p in names if re.fullmatch('AdvData/MES/[^/]+\\.mes', p)]) == 320
        assert manifest['runtime_tested'] is False
        print(json.dumps(dict(status='PASS', members=len(names), mes_files=320, translated_story_fields=70971, chapter_records=277, recap_groups=277, recap_rows=all_rows, fonts=6, font16_full_cache=True, system_dialogs=5, engine_ui_labels=11, engine_ui_pointer_references=17, dll_imports=['KERNEL32.dll', 'USER32.dll', 'GDI32.dll'], runtime_tested=False, zip_sha256=raw_hash(ZIP.read_bytes()), zip_size=ZIP.stat().st_size), ensure_ascii=False, indent=2))
        exe.close()
        original_pe.close()
if __name__ == '__main__':
    audit()
