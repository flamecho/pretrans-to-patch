"""Conservative native literal supplements over the accepted IPS, with reference audit."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
import json
import struct
import re
from bisect import bisect_left
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from a64_refs import refs
from build_yamiiro_native_ui import apply_ips, make_ips, CONTROL, FORMAT
from native_supplements import SUPPLEMENTS
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

def encode_ref(word, position, target):
    if word & 2667577344 == 268435456:
        delta = target - position
        assert -(1 << 20) <= delta < 1 << 20
        return word & ~1627389920 | (delta & 3) << 29 | (delta >> 2 & 524287) << 5
    assert word & 4286578688 == 2432696320
    assert not word & 1 << 22
    return word & ~(4095 << 10) | (target & 4095) << 10
if __name__ == '__main__':
    original = (WORK / 'main.flat').read_bytes()
    current = bytearray(apply_ips(original, next((WORK / 'baseline/atmosphere/exefs_patches').rglob('*.ips')).read_bytes()))
    nso = (WORK / 'main').read_bytes()
    text_size = struct.unpack_from('<I', nso, 24)[0]
    _, left, length = struct.unpack_from('<III', nso, 32)
    lookups = refs(original, text_size)
    target_map = {}
    for position, target in lookups.items():
        target_map.setdefault(target, []).append(position)
    targets = sorted(target_map)
    rows = []
    cursor = left
    while cursor < left + length:
        end = original.find(b'\x00', cursor, left + length)
        if end < 0:
            break
        try:
            text = original[cursor:end].decode('utf-8')
        except UnicodeDecodeError:
            text = ''
        if text:
            inside = targets[bisect_left(targets, cursor):bisect_left(targets, end + 1)]
            rows.append({'offset': cursor, 'end': end, 'source': text, 'refs': [(t, p) for t in inside for p in target_map[t]]})
        cursor = end + 1
    by_source = {}
    for row in rows:
        by_source.setdefault(row['source'], []).append(row)
    provenance = []
    for source, translation in SUPPLEMENTS.items():
        assert source in by_source, source
        a, b = (source.encode('utf-8'), translation.encode('utf-8'))
        assert len(b) <= len(a), (source, translation, len(a), len(b))
        assert CONTROL.findall(source) == CONTROL.findall(translation), (source, 'controls')
        assert FORMAT.findall(source) == FORMAT.findall(translation), (source, 'formats')
        for row in by_source[source]:
            start, end = (row['offset'], row['end'])
            interior = [(t, p) for t, p in row['refs'] if start < t < end]
            assert not interior, (source, interior)
            assert original[start:end + 1] == a + b'\x00'
            current[start:end + 1] = b + bytes(len(a) + 1 - len(b))
            provenance.append({**row, 'translation': translation, 'provenance': '本次直接补译；保留控制码及格式字段'})
    family_at = 3321978
    family_source = 'スターニス'.encode('utf-16le')
    family_target = '斯塔尼斯'.encode('utf-16le')
    assert original[family_at:family_at + len(family_source) + 2] == family_source + b'\x00\x00'
    current[family_at:family_at + len(family_source) + 2] = family_target + bytes(len(family_source) + 2 - len(family_target))
    assert struct.unpack_from('<I', original, 2512840)[0] == 2432706824
    struct.pack_into('<I', current, 2512840, 2432704776)
    provenance.append({'offset': family_at, 'source': 'スターニス', 'translation': '斯塔尼斯', 'encoding': 'UTF-16LE', 'provenance': '默认姓氏初始化字段，与默认称呼莉卡分别核对；保留动态姓名机制'})
    pointer_edits = []
    for row in rows:
        start, end = (row['offset'], row['end'])
        old = original[start:end]
        new_end = current.find(0, start, end + 1)
        if new_end == end or current[start:new_end] == old:
            continue
        for target, position in row['refs']:
            word = struct.unpack_from('<I', original, position)[0]
            if target == end:
                changed = encode_ref(word, position, new_end)
                struct.pack_into('<I', current, position, changed)
                pointer_edits.append({'address': position, 'kind': 'direct_end_reference', 'source_end': end, 'new_end': new_end})
            if target != start:
                continue
            reg = word & 31
            for p in range(position + 4, min(position + 40, text_size), 4):
                inst = struct.unpack_from('<I', original, p)[0]
                if inst & 4286578688 == 2432696320 and inst >> 5 & 31 == reg:
                    amount = inst >> 10 & 4095
                    if amount == len(old) and (not inst & 1 << 22):
                        changed = inst & ~(4095 << 10) | new_end - start << 10
                        struct.pack_into('<I', current, p, changed)
                        pointer_edits.append({'address': p, 'kind': 'derived_end_pointer', 'old_length': amount, 'new_length': new_end - start})
                if inst & 31 == reg:
                    break
                if inst >> 26 in (37, 5) or inst & 4294966303 == 3596550144:
                    break
    utf16 = []
    for target in targets:
        if not left <= target < left + length or target & 1:
            continue
        end = target
        while end + 2 <= min(target + 180, left + length) and original[end:end + 2] != b'\x00\x00':
            end += 2
        if end == target or end + 2 > min(target + 180, left + length):
            continue
        try:
            text = original[target:end].decode('utf-16le')
        except UnicodeDecodeError:
            continue
        if re.search('[ぁ-ゖァ-ヺ]', text) and (not any((ord(c) < 32 for c in text))):
            utf16.append({'offset': target, 'source': text, 'refs': target_map[target], 'baseline': bytes(current[target:end]).decode('utf-16le', errors='replace')})
    assert bytes(current[3318240:3318244]).decode('utf-16le') == '莉卡'
    deltas = {}
    i = 0
    while i < len(original):
        if original[i] == current[i]:
            i += 1
            continue
        start = i
        while i < len(original) and original[i] != current[i] and (i - start < 60000):
            i += 1
        deltas[start] = bytes(current[start:i])
    ips = make_ips(deltas)
    assert apply_ips(original, ips) == current
    out = WORK / 'native_ready'
    out.mkdir(exist_ok=True)
    (out / f'{nso[64:96].hex().upper()}.ips').write_bytes(ips)
    (out / 'main.patched.flat').write_bytes(current)
    (out / 'proof.json').write_text(json.dumps({'supplements': provenance, 'pointer_edits': pointer_edits, 'utf16_candidates': utf16, 'ips_bytes': len(ips), 'runtime_tested': False}, ensure_ascii=False, indent=2), encoding='utf-8')
    print('NATIVE READY', len(provenance), 'end pointers', len(pointer_edits), 'UTF16', utf16, flush=True)
