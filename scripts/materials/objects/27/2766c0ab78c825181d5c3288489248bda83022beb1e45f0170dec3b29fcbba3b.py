"""Bind a wrap-only revision to the shipped JNFILES2 release and inspect text."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile
ROOT = Path(__file__).resolve().parent.parent
OLD = Path(_ptp_config.value('input_185fdcefef'))
ZIP = Path(_ptp_config.value('input_7ad0740536'))
sys.path.insert(0, str(OLD / 'adapters'))
sys.path.insert(0, str(OLD / 'sources'))
sys.path.insert(0, str(OLD / 'gui_tool_v130'))
sys.path.insert(0, _ptp_config.value('input_971421bff7'))
from cpk import CPK
import text_inventory as inventory
from layout_and_write import decode, encode, measure, native_count
from stcm2l_jewelic import u, layout
from gui_harness import read_resource
import numpy as np

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    with Path(_ptp_config.value('input_140e7fd466')).open('a', encoding='utf-8') as stream:
        stream.write(f'\n### {stamp} Jewelic软换行修订\n{message}\n')

def text_object(data, pointer):
    if not 80 <= pointer < len(data) - 16:
        return None
    if u(data, pointer) != 0 or u(data, pointer + 8) != 1:
        return None
    length = u(data, pointer + 12)
    if not 0 < length <= 65536 or length != u(data, pointer + 4) * 4:
        return None
    raw = data[pointer + 16:pointer + 16 + length]
    if b'\x00' not in raw:
        return None
    end = raw.index(0)
    if any(raw[end:]):
        return None
    return decode(raw[:end])

def main():
    (ROOT / 'reports').mkdir(exist_ok=True)
    baseline = ROOT / 'baseline'
    baseline.mkdir(exist_ok=False)
    progress(_ptp_config.value('text_data_592f99fa7d'))
    assert sha(ZIP) == '749517f9eb163d5a6eb4be3c606957a379986133b2474e8fc59eaa7106d923fc'
    with zipfile.ZipFile(ZIP) as archive:
        assert archive.testzip() is None
        root = 'Jewelic_Nightmare_PSP_简体中文补丁_20261206/'
        manifest_bytes = archive.read(root + '构建源码/file_manifest.json')
        manifest = json.loads(manifest_bytes)
        executable = baseline / 'published_v130.exe'
        with executable.open('xb') as stream:
            stream.write(archive.read(root + 'Jewelic_Nightmare_SC_Patcher.exe'))
        (baseline / 'published_file_manifest.json').write_bytes(manifest_bytes)
    assert sha(executable) == '254efa51e281df5c548c06c717863d774ece6146c9d94b781282f386b0a59c4b'
    payload = read_resource(executable, 101, 10)
    assert len(payload) == manifest['payload_bytes']
    assert hashlib.sha256(payload).hexdigest() == manifest['payload_sha256']
    identity = next((row for row in manifest['files'] if row['path'] == 'PSP_GAME/INSDIR/INSTALL.DNS'))
    source = (OLD / 'original/INSTALL.DNS').read_bytes()
    target = (OLD / 'build/INSTALL.rebuilt.DNS').read_bytes()
    assert len(source) == identity['source_size'] and hashlib.sha256(source).hexdigest() == identity['source_sha256']
    assert len(target) == identity['target_size'] and hashlib.sha256(target).hexdigest() == identity['target_sha256']
    mask = payload[identity['payload_offset']:identity['payload_offset'] + len(target)]
    assert np.bitwise_xor(np.frombuffer(source.ljust(len(target), b'\x00'), np.uint8), np.frombuffer(mask, np.uint8)).tobytes() == target
    crypto = json.loads((OLD / 'reports/crypto_readback_proof.json').read_text('utf-8'))['rebuilt']
    cpk_path = OLD / 'build/INSTALL.rebuilt.cpk'
    assert sha(cpk_path) == crypto['plaintext_sha256']
    assert crypto['sha256'] == identity['target_sha256'] and crypto['plaintext_exact']
    cpk = CPK(str(cpk_path))
    entries = {entry['name']: entry for entry in cpk.entries}
    inventory.object_text = text_object
    old_ledger = defaultdict(list)
    for line in (OLD / 'reports/layout_ledger.jsonl').read_text('utf-8').splitlines():
        row = json.loads(line)
        old_ledger[row['member'], row['role']].append(row)
    scripts = baseline / 'scripts'
    scripts.mkdir()
    groups, files = ([], [])
    roles, controls, cut_kinds, row_counts = (Counter(), Counter(), Counter(), Counter())
    risks = []
    for name, entry in entries.items():
        if not name.startswith('script/'):
            continue
        data = cpk.raw(entry)
        path = scripts / name.split('/')[1]
        path.write_bytes(data)
        current, details = inventory.inventory_file(path)
        grouped = defaultdict(list)
        for row in current:
            grouped[row['role']].append(row)
        for role, rows in grouped.items():
            expected = old_ledger[name, role]
            assert len(rows) == len(expected), (name, role, len(rows), len(expected))
            for index, (new, old) in enumerate(zip(rows, expected)):
                assert new['source'] == old['target_frozen'], old['id']
                if role in ('body', 'body_variant'):
                    assert new['source_parts'] == old['soft_rows'], old['id']
                new.update(stable_id=old['id'], role_index=index, baseline_rows=new.pop('source_parts'), flat=new.pop('source'), old_source_fields=old['fields'])
                roles[role] += 1
                groups.append(new)
                if role not in ('body', 'body_variant'):
                    continue
                controls.update(re.findall('#[A-Za-z_]+(?:\\[[^]]*\\])?', new['flat']))
                row_counts[len(new['baseline_rows'])] += 1
                for left, right in zip(new['baseline_rows'], new['baseline_rows'][1:]):
                    kind = 'punctuation' if left[-1:] in '。！？，、；：,.!?;:' else 'pause' if left[-1:] in '…—―' else 'phrase'
                    cut_kinds[kind] += 1
                    short = len(re.sub('#[A-Za-z_]+\\[[^]]*\\]|[\\W_]', '', right)) <= 3
                    if short or kind == 'phrase':
                        risks.append(dict(id=new['stable_id'], old=new['baseline_rows'], kind=kind, short_tail=short, flat=new['flat']))
        files.append(dict(member=name, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), **details))
    assert len(groups) == 44868
    (ROOT / 'reports/baseline_groups.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in groups)), encoding='utf-8')
    (ROOT / 'reports/baseline_risks.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in risks)), encoding='utf-8')
    proof = dict(baseline_zip=str(ZIP), baseline_zip_sha256=sha(ZIP), baseline_exe_sha256=sha(executable), embedded_payload_sha256=manifest['payload_sha256'], embedded_INSTALL_xor_exact=True, target_INSTALL_sha256=identity['target_sha256'], plaintext_cpk_sha256=sha(cpk_path), plaintext_binding='Matches prior independently authenticated/decrypted release evidence', role_counts=roles, body_row_counts=row_counts, cut_kinds=cut_kinds, control_counts=controls, risk_cuts=len(risks), scripts=files, baseline_text_and_soft_rows_identical=True, runtime_tested=False)
    (ROOT / 'reports/baseline_proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({key: value for key, value in proof.items() if key not in ('scripts', 'control_counts')}, ensure_ascii=True, indent=2))
    print('CONTROLS', json.dumps(controls, ensure_ascii=True))
if __name__ == '__main__':
    main()
