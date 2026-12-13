"""Independently reopen the delivered ZIP, archives, bytecode and native readers."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_11c317c3c7 as _ptp_config
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import zipfile
from audit_final_layout import WORK, REPORT, audit, read_json, save
from freeze_reviewed_layout import progress
from package_release import RELEASE, BASELINE, TITLE_ID, BUILD_ID, EXEFS_DIRECTORY
from prepare_release_cpk import replacements
from cpk_stream_repack import CPK, verify, file_sha
from audit_current import apply_ips
from bws_ffu_font import read_uf, utf8key
from make_font_preview import SAMPLE
from verify_mouju_display import FontCPU
from verify_mouju_prompt_center import PromptCPU
from verify_mouju_memo_native import verify_native
from mouju_memo import TABLES
from inventory_text import KANA, CONTROL
from page_inventory import pages
sys.path.insert(0, _ptp_config.value('input_db1158a5c1'))
from verify_switch_patch_zip import verify as verify_zip

def main():
    result = verify_zip(RELEASE, 'SHA256SUMS.txt', ['atmosphere/'])
    saved = read_json(WORK / 'final/release_identity.json')
    assert file_sha(RELEASE) == saved['sha256']
    directory = WORK / 'final/zip_readback'
    directory.mkdir(exist_ok=False)
    archives, maps = ({}, {})
    reports = {}
    with zipfile.ZipFile(RELEASE) as package:
        manifest = json.loads(package.read('PATCH_MANIFEST.json'))
        runtime_names = {name for name in package.namelist() if name.startswith('atmosphere/')}
        assert runtime_names == set(manifest['payloads']) and len(runtime_names) == 4
        assert manifest['title_id'] == TITLE_ID and manifest['build_id'] == BUILD_ID
        for member, entry in manifest['payloads'].items():
            assert package.getinfo(member).file_size == entry['bytes']
        ips_name = f'atmosphere/exefs_patches/{EXEFS_DIRECTORY}/{BUILD_ID}.ips'
        image, ips_ranges = apply_ips(package.read(ips_name), (WORK / 'source/main.flat').read_bytes())
        assert image == (WORK / 'final/main.patched.flat').read_bytes()
        assert all((a[1] <= b[0] for a, b in zip(ips_ranges, ips_ranges[1:])))
        baseline = (WORK / 'baseline/main.patched.flat').read_bytes()
        native = read_json(WORK / 'final/native_supplements.json')
        p = 0
        for row in sorted(native['rows'], key=lambda row: int(row['offset'], 16)):
            at = int(row['offset'], 16)
            assert image[p:at] == baseline[p:at]
            expected = row['target'].encode('utf-8') + b'\x00'
            assert image[at:at + row['capacity']] == expected.ljust(row['capacity'], b'\x00')
            p = at + row['capacity']
        assert image[p:] == baseline[p:]
        reports['ips'] = {'ranges': len(ips_ranges), 'all_baseline_nonliteral_bytes_preserved': True, 'visible_supplements': native['visible_count'], 'output_diagnostics': native['diagnostic_count']}
        for name in ('GAME_01.cpk', 'GAME_02.cpk', 'SYSTEM.cpk'):
            member = f'atmosphere/contents/{TITLE_ID}/romfs/CONTENTS/{name}'
            target = directory / name
            with package.open(member) as source, target.open('xb') as stream:
                shutil.copyfileobj(source, stream, 8 << 20)
            assert file_sha(target) == manifest['payloads'][member]['sha256']
            reports[name] = verify(WORK / 'baseline' / name, target, replacements(name))
            archives[name] = CPK(str(target))
            maps[name] = {entry['name']: entry for entry in archives[name].entries}
            progress(f'已从最终ZIP取回并核对{name}，继续检查实际封入的文本和字体。')

    def reader(archive, member):
        blob = archives[archive].raw(maps[archive][member])
        assert len(blob) == maps[archive][member]['ExtractSize']
        return blob

    def font_reader(name):
        return reader('SYSTEM.cpk', 'window/font/' + name)
    try:
        resource = audit(reader, image, font_reader, REPORT / '交付包资源独立排版核验.json')
        required = resource['required_characters']
        font_evidence = {}
        approved = read_json(REPORT / '字体方案_系统圆体修订_r2.json')
        for name in ('advfont1.ffu', 'msgfont.ffu', 'sysfont.ffu'):
            blob = font_reader(name)
            face = read_uf(blob)
            sample = read_uf(Path(approved[name]['sample_ffu']).read_bytes())
            assert all((face.glyphs[face.mapping[utf8key(char)]] == sample.glyphs[sample.mapping[utf8key(char)]] for char in SAMPLE))
            cpu = FontCPU(image)
            cpu.load(blob)
            for char in required:
                cpu.decode(char)
                assert cpu.lookup(utf8key(char)) == face.mapping[utf8key(char)]
            font_evidence[name] = {'sha256': hashlib.sha256(blob).hexdigest(), 'glyphs': len(face.glyphs), 'final_required_native_decode_lookup': len(required), 'approved_ten_records_exact': True}
        reports['fonts'] = font_evidence
        prompt = PromptCPU(image)
        prompt.prepare(font_reader('msgfont.ffu'))
        prompt.call(1130192, prompt.context)
        special_count = 0
        for row in read_json(REPORT / '55处原生放大定位文本核验.json'):
            text = re.sub('#Name\\[[12]\\]', '国' * 6, row['text'])
            _, lines, _ = prompt.paint(text, 0, 0, 0)
            assert lines and all((lo >= -0.01 and hi <= 790.8 for lo, hi in lines))
            special_count += 1
        reports['special_native_CPU_rechecked'] = special_count
        reports['native_memo_loaders'] = {}
        for archive, (titles, details, _, _, _) in TABLES.items():
            reports['native_memo_loaders'][archive] = verify_native(image, archive, reader(archive, titles), reader(archive, details))
        kana = []
        for archive in ('GAME_01.cpk', 'GAME_02.cpk'):
            for entry in archives[archive].entries:
                if entry['dir'].lower() != 'script':
                    continue
                blob = reader(archive, entry['name'])
                if not blob.startswith(b'STCM2L'):
                    continue
                for group in pages(blob):
                    text = ''.join((slot[3] for slot in group['slots']))
                    if KANA.search(CONTROL.sub('', text)):
                        kana.append({'archive': archive, 'member': entry['name'], 'owner': group['slots'][0][0], 'text': text})
        reports['remaining_kana_in_display_message_groups'] = kana
        assert not kana, kana[:5]
    finally:
        for archive in archives.values():
            archive.f.close()
    assert file_sha(BASELINE) == '73507697f35121223cffd0083e7b5f1cbad6194da4aa809ffdc25555327a93fe'
    reports.update(zip=result, artifact=saved, status='PASS', runtime_tested=False, full_game_launched=False, old_release_preserved=True)
    save(REPORT / '最终交付独立核验.json', reports)
    save(REPORT / '交付包字库原生查找核验.json', {'fonts': font_evidence, 'runtime_tested': False})
    progress('最终ZIP完整性、四个覆盖资源哈希、三CPK未改成员、正文与表格逆验、3310字原生查找和备忘录原生加载均通过；准备交付说明。')
    print(json.dumps({'status': 'PASS', **saved}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
