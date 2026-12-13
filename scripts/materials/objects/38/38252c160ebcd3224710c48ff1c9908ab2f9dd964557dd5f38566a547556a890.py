"""Read-only inventory of Shinigami display fields and the current Eden installation."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
import configparser
import json
import os
from pathlib import Path
import re
import struct
from audit_shini_translation import shini
from prepare_shini import archive, B
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_8d16dcd09b')
JP = re.compile('[\\u3040-\\u30ff\\u3400-\\u9fff]')

def main():
    profile = Path(os.environ['APPDATA']) / 'eden'
    config = configparser.ConfigParser(interpolation=None, strict=False)
    config.read(profile / 'config/qt-config.ini', encoding='utf-8-sig')
    load = Path(config['Data%20Storage']['load_directory'])
    tid = '0100AFA01750C000'
    disabled = []
    for key, value in config['DisabledAddOns'].items():
        if key.endswith('\\title_id') and value == str(int(tid, 16)):
            prefix = key.split('\\')[0] + '\\'
            disabled.append({k: v for k, v in config['DisabledAddOns'].items() if k.startswith(prefix)})
    installed = []
    nand = Path(config['Data%20Storage']['nand_directory'])
    installed_ncas = {p.name.lower(): str(p) for p in (nand / 'user/Contents/registered').rglob('*') if p.name.lower().endswith('.nca')}
    for source in WORK.glob('*.nsp'):
        entries = B.pfs0_list(str(source))
        matches = [{'nca': name, 'installed': installed_ncas.get(name.lower())} for name, offset, size in entries if name.endswith('.nca')]
        installed.append({'source': source.name, 'ncas': matches})
    installation = {'load': str(load), 'title_directory_exists': (load / tid).exists(), 'installed_mod_files': [str(p) for p in (load / tid).rglob('*') if p.is_file()], 'disabled': disabled, 'installed_official_content': installed}
    (WORK / 'eden_repair_before.json').write_text(json.dumps(installation, ensure_ascii=False, indent=2), encoding='utf-8')
    print('EDEN', json.dumps(installation, ensure_ascii=False))
    entries, data = archive.load(WORK / 'resources/SCRDATA.BIN', WORK / 'resources/SCRDATA.ARC')
    counts, samples, rows = (Counter(), defaultdict(list), [])
    scripts = {}
    for entry in entries:
        name = entry['name']
        blob = archive.unpack_entry(data, entry)
        scripts[name] = blob
        ops, err = shini.D.disasm(blob)
        assert not err
        for offset, op, size, ident, args in ops:
            for index, (kind, text) in enumerate(args):
                if kind != 3 or not JP.search(text):
                    continue
                key = hex(op)
                counts[key] += 1
                row = {'script': name, 'offset': offset, 'op': op, 'id': ident, 'operand': index, 'text': text, 'args': args}
                if op not in shini.MSG_OPS | {shini.OPT_OP}:
                    rows.append(row)
                if len(samples[key]) < 4:
                    samples[key].append(row)
    inventory = {'counts': dict(counts), 'samples': dict(samples), 'non_story_rows': rows}
    (WORK / 'display_inventory.json').write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding='utf-8')
    for op, count in sorted(counts.items(), key=lambda item: int(item[0], 16)):
        print('OP', op, count, [(r['script'], r['id'], r['text'][:70]) for r in samples[op]])
    print('PRG_NAME')
    for name in ('INIT', 'AUTOEXEC', 'PRG_NAME', 'PRG_PLATE', 'PRG_TEXT', 'PRG_ROUTE'):
        ops, err = shini.D.disasm(scripts[name])
        for offset, op, size, ident, args in ops:
            texts = [v for k, v in args if k == 3 and JP.search(v)]
            if texts:
                print(name, hex(op), ident, texts[:3])
    native = (WORK / 'main.flat').read_bytes()
    native_rows = []
    for match in re.finditer(b'[^\\0]{1,4096}\\0', native[419236:527960]):
        try:
            text = match[0][:-1].decode('utf-8')
        except UnicodeError:
            continue
        if JP.search(text):
            native_rows.append({'offset': 419236 + match.start(), 'text': text})
    (WORK / 'native_japanese_strings.json').write_text(json.dumps(native_rows, ensure_ascii=False, indent=2), encoding='utf-8')
    print('NATIVE JP', len(native_rows))
    for row in native_rows:
        if any((word in row['text'] for word in ('セーブ', 'ロード', '名前', '終了', '設定', 'よろしい', 'タイトル', '確認'))):
            print('NATIVE', hex(row['offset']), repr(row['text']))
    for name in ('RUBYFILE', 'SOFKEY'):
        blob = (WORK / (name + '.bin')).read_bytes()
        print('FONT RESOURCE', name, len(blob), blob[:80].hex())
if __name__ == '__main__':
    main()
