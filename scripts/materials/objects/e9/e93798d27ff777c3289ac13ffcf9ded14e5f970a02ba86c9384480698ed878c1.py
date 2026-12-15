"""Verify Wind inputs and make isolated, read-only-derived resource inventories."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
from datetime import datetime
import hashlib
import importlib.util
import json
import re
import sqlite3
import struct
import zipfile
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_a31ac4bb2b'))
SOURCE = Path(_ptp_config.value('input_19dc4658fc'))
DONOR = Path(_ptp_config.value('input_f864b78ef9'))
SKILL = Path(_ptp_config.value('input_43735b7e26'))

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(name, value):
    (REPORT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')

def progress(text):
    line = f"\n- {datetime.now().astimezone().isoformat(timespec='seconds')} [Solomon 水 PSP] {text}\n"
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_f402125459'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)

def typed_rows(blob):
    count, cols = struct.unpack_from('<II', blob)
    types = struct.unpack_from(f'<{cols}I', blob, 8)
    base = 8 + 4 * cols
    result = []
    for i in range(count):
        offset_word = base + 4 * i
        row = offset_word + struct.unpack_from('<I', blob, offset_word)[0]
        fields = []
        for j, kind in enumerate(types):
            field = row + 4 * j
            pointer = field + struct.unpack_from('<I', blob, field)[0]
            if kind == 0:
                fields.append(blob[pointer:blob.index(0, pointer)].decode('cp932'))
            else:
                fields.append(struct.unpack_from({1: '<f', 2: '<I', 3: '<H', 4: '<B'}[kind], blob, pointer)[0])
        result.append(fields)
    return (types, result)

def parse_sfo(blob):
    assert blob[:4] == b'\x00PSF'
    key_base, value_base, count = struct.unpack_from('<III', blob, 8)
    rows = {}
    for i in range(count):
        key, kind, length, limit, offset = struct.unpack_from('<HHIII', blob, 20 + i * 16)
        start = key_base + key
        name = blob[start:blob.index(0, start)].decode('utf-8')
        value = blob[value_base + offset:value_base + offset + length]
        rows[name] = struct.unpack('<I', value)[0] if kind == 1028 else value.rstrip(b'\x00').decode('utf-8')
    return rows

def main():
    import pycdlib
    REPORT.mkdir(exist_ok=True)
    result = {'iso': {'path': str(SOURCE), 'bytes': SOURCE.stat().st_size, 'sha256': sha(SOURCE)}, 'donor': {'path': str(DONOR), 'bytes': DONOR.stat().st_size, 'sha256': sha(DONOR)}, 'runtime_tested': False}
    out = WORK / 'original'
    out.mkdir(exist_ok=True)
    iso = pycdlib.PyCdlib()
    iso.open(str(SOURCE))
    members = []
    for root, dirs, files in iso.walk(iso_path='/'):
        for name in files:
            full = root.rstrip('/') + '/' + name
            record = iso.get_record(iso_path=full)
            row = {'path': full, 'lba': record.extent_location(), 'bytes': record.data_length}
            members.append(row)
            clean = full.split(';')[0].upper()
            if '/UPDATE/' not in clean and (clean.endswith(('/DATA.DAT', '/EBOOT.BIN', '/BOOT.BIN', '/PARAM.SFO', '/LIBCCC.PRX')) or clean == '/UMD_DATA.BIN'):
                dest = out / clean.lstrip('/')
                dest.parent.mkdir(parents=True, exist_ok=True)
                if not dest.exists():
                    iso.get_file_from_iso(str(dest), iso_path=full)
                assert dest.stat().st_size == record.data_length
                row['extracted_sha256'] = sha(dest)
    iso.close()
    result['iso_members'] = members
    result['sfo'] = parse_sfo((out / 'PSP_GAME/PARAM.SFO').read_bytes())
    donor_out = WORK / 'donor'
    donor_out.mkdir(exist_ok=True)
    with zipfile.ZipFile(DONOR) as archive:
        result['donor_members'] = [{'name': x.filename, 'bytes': x.file_size} for x in archive.infolist()]
        seen = set()
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = Path(info.filename).name
            assert name not in seen and '..' not in Path(info.filename).parts
            seen.add(name)
            blob = archive.read(info, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
            target = donor_out / name
            if target.exists():
                assert target.read_bytes() == blob
            else:
                target.write_bytes(blob)
    result['donor_schema'] = []
    for path in donor_out.iterdir():
        if path.read_bytes()[:16] != b'SQLite format 3\x00':
            continue
        conn = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)
        tables = conn.execute("SELECT name,sql FROM sqlite_master WHERE type='table'").fetchall()
        result['donor_schema'].append({'path': str(path), 'tables': tables, 'rows': conn.execute('SELECT COUNT(*) FROM artificialtrans').fetchone()[0], 'sample': conn.execute('SELECT * FROM artificialtrans LIMIT 3').fetchall()})
        conn.close()
    save('source-intake.json', result)
    spec = importlib.util.spec_from_file_location('solomon_extract', SKILL / 'scripts/solomon_extract.py')
    extractor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(extractor)
    data = (out / 'PSP_GAME/USRDIR/DATA.DAT').read_bytes()
    entries = extractor.read_entries(data)
    directory = data[entries[1][0]:sum(entries[1])]
    if struct.unpack_from('<II', directory)[1] > 64:
        message_index = extractor.find_mess_entry(data, entries)
        assert message_index is not None
        inventory = []
        member_out = WORK / 'members'
        member_out.mkdir(exist_ok=True)
        for i, (offset, size) in enumerate(entries):
            blob = data[offset:offset + size]
            logical = 'inferred/pct_mess.dat' if i == message_index else ''
            inventory.append({'index': i, 'offset': offset, 'size': size, 'name': logical, 'name_index': None, 'magic': blob[:32].hex(), 'sha256': hashlib.sha256(blob).hexdigest()})
            if i < 18 or i == message_index or (message_index < i < message_index + 50 and blob[4:8] == b'(\x00\x00\x00'):
                target = member_out / f"{i:05d}_{('pct_mess.dat' if i == message_index else 'unnamed.bin')}"
                if not target.exists():
                    target.write_bytes(blob)
                else:
                    assert target.read_bytes() == blob
        save('resource-inventory.json', {'selector': None, 'mapping': 'Anonymous archive; no typed pathname table at entry1', 'entries': inventory, 'directory_bytes': entries[0][0], 'data_sha256': hashlib.sha256(data).hexdigest(), 'tail_bytes': len(data) - max((o + s for o, s in entries)), 'message_index': message_index})
        print(json.dumps({'disc': result['sfo'], 'source': result['iso'], 'donor_members': result['donor_members'], 'donor_schema': result['donor_schema'], 'entries': len(entries), 'first_entries': inventory[:18], 'message': inventory[message_index]}, ensure_ascii=False, indent=2))
        progress(f"水之章原盘与译库已记录SHA256；DISC_ID={result['sfo'].get('DISC_ID')}。匿名归档{len(entries)}项，正文定位成员{message_index}，无可套用的路径表；改按实际载荷与原生读取消费者核定字体/公共表。")
        return
    name_types, name_rows = typed_rows(directory)
    assert name_types == (0, 2, 2)
    raw_names = [r[0] for r in name_rows]
    if result['sfo']['DISC_ID'] == 'ULJM06203':
        assert len(entries) == 14592 and len(name_rows) == 14428
        hits = 0
        for ni, (name, _, _) in enumerate(name_rows[8:], 8):
            off, size = entries[ni + 10]
            if size and name.endswith(('.at3', '.tx')):
                assert data[off:off + 4] == (b'RIFF' if name.endswith('.at3') else b'xt.\x00'), (ni, name)
                hits += 1
        assert hits == 3265
        assert all((pair == (0, 0) for pair in entries[14438:]))
        message_index = extractor.find_mess_entry(data, entries)
        assert message_index == 506 and name_rows[496][0].endswith('/pct_mess.dat')
        inventory = []
        member_out = WORK / 'members'
        member_out.mkdir(exist_ok=True)
        for i, (off, size) in enumerate(entries):
            ni = i - 10 if 18 <= i < 14438 else None
            name = name_rows[ni][0] if ni is not None else ''
            blob = data[off:off + size]
            inventory.append({'index': i, 'offset': off, 'size': size, 'name': name, 'name_index': ni, 'magic': blob[:16].hex(), 'sha256': hashlib.sha256(blob).hexdigest()})
            if i < 18 or any((k in name.lower() for k in ('font', 'pct_mess', 'script_', 'sysscn', 'name'))):
                target = member_out / f"{i:05d}_{Path(name).name or 'unnamed.bin'}"
                if target.exists():
                    assert target.read_bytes() == blob
                else:
                    target.write_bytes(blob)
        save('resource-inventory.json', {'mapping': 'names>=8 map+10; first 18 members independently unnamed pending native tracing', 'entries': inventory, 'directory_bytes': entries[0][0], 'message_index': message_index, 'signature_hits': hits, 'trailing_zero_entries': 154, 'disc_table': typed_rows(data[entries[0][0]:sum(entries[0])])[1], 'data_sha256': hashlib.sha256(data).hexdigest(), 'tail_bytes': len(data) - max((o + s for o, s in entries))})
        progress(f"{_ptp_config.value('text_data_a3de4283e8')}")
        print(json.dumps({'sfo': result['sfo'], 'entries': len(entries), 'message_index': message_index, 'signature_hits': hits}, ensure_ascii=False))
        return
    scores = []
    for selector in sorted({r[1] for r in name_rows} - {255}):
        selected = [(i, r) for i, r in enumerate(name_rows) if r[1] in (255, selector)]
        prefix = len(entries) - len(selected)
        hits = total = 0
        for j, (_, (name, _, _)) in enumerate(selected):
            off, size = entries[prefix + j]
            if not size:
                continue
            head = data[off:off + 4]
            if name.endswith(('.at3', '.tx')):
                total += 1
                hits += head == (b'RIFF' if name.endswith('.at3') else b'xt.\x00')
        scores.append((hits, total, selector, prefix))
    boot_off, boot_size = entries[0]
    boot_types, boot_rows = typed_rows(data[boot_off:boot_off + boot_size])
    selectors = [i for i, row in enumerate(boot_rows) if row[0] == result['sfo']['DISC_ID']]
    assert len(selectors) == 1, 'Require an unambiguous current-disc chapter selector'
    best = next((s for s in scores if s[2] == selectors[0]))
    assert best[0] == best[1] and best[0] > 100
    selector, prefix = best[2:]
    selected = [(i, r) for i, r in enumerate(name_rows) if r[1] in (255, selector)]
    inventory = []
    member_out = WORK / 'members'
    member_out.mkdir(exist_ok=True)
    for i, (off, size) in enumerate(entries):
        name_index, name_row = selected[i - prefix] if i >= prefix else (None, ['', None, None])
        name = name_row[0]
        blob = data[off:off + size]
        inventory.append({'index': i, 'offset': off, 'size': size, 'name': name, 'name_index': name_index, 'magic': blob[:16].hex(), 'sha256': hashlib.sha256(blob).hexdigest()})
        if i < 12 or any((k in name.lower() for k in ('font', 'pct_mess', 'script_', 'sysscn', 'name'))):
            target = member_out / f"{i:05d}_{Path(name).name or 'unnamed.bin'}"
            if target.exists():
                assert target.read_bytes() == blob
            else:
                target.write_bytes(blob)
    save('resource-inventory.json', {'selector': selector, 'selector_source': 'entry0 DISC_ID exact match', 'disc_table': boot_rows, 'unnamed_prefix': prefix, 'signature_scores': scores, 'entries': inventory, 'data_sha256': hashlib.sha256(data).hexdigest(), 'directory_bytes': entries[0][0], 'tail_bytes': len(data) - max((o + s for o, s in entries))})
    message = [x for x in inventory if x['name'].endswith('/pct_mess.dat')]
    assert len(message) == 1
    print(json.dumps({'disc': result['sfo'], 'iso_sha256': result['iso']['sha256'], 'donor_members': result['donor_members'], 'donor_schema': result['donor_schema'], 'archive_entries': len(entries), 'selector': selector, 'unnamed_prefix': prefix, 'message': message, 'first_members': inventory[:12]}, ensure_ascii=False, indent=2))
    progress(f"ISO 与译库已读取并记录 SHA256；DISC_ID={result['sfo'].get('DISC_ID')}，归档{len(entries)}项；固定Δ映射检查失败后已改为按类型表章节选择器{selector}、匿名前缀{prefix}解析，{best[0]}项签名全部吻合；继续核对字库/消费者。")
if __name__ == '__main__':
    main()
