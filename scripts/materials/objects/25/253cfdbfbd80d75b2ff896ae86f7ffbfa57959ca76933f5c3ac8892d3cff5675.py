"""Extract only analysis executables, verify NSO segments, list unknown strings."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
from Crypto.Cipher import AES
from Crypto.Util import Counter
import lz4.block
import UnityPy
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from inspect_baseline import ROOT, NSP, nsp_nca_romfs, progress, safe_write
from audit_consumers import RELS, schemas, tree_for

def pfs_members(payload, start):
    assert payload[start:start + 4] == b'PFS0'
    count, table_size = struct.unpack_from('<II', payload, start + 4)
    names = start + 16 + count * 24
    data = names + table_size
    result = {}
    for i in range(count):
        off, size, nameoff, reserved = struct.unpack_from('<QQII', payload, start + 16 + i * 24)
        name = payload[names + nameoff:payload.index(b'\x00', names + nameoff)].decode()
        assert data + off + size <= len(payload)
        result[name] = payload[data + off:data + off + size]
    return result

def main():
    nsp, program, header, romfs = nsp_nca_romfs.open_romfs(str(NSP), nsp_nca_romfs.load_keys(str(ROOT / _ptp_config.value('credentials_ff6b18e5eb'))))
    try:
        start, end = (v * 512 for v in struct.unpack_from('<II', header, 576))
        fsh = header[1024:1536]
        assert fsh[2] == 1 and fsh[4] == 3
        ctr_high = int.from_bytes(fsh[321:329], 'big')
        encrypted = nsp.read(program[1] + start, end - start)
        payload = AES.new(romfs.titlekey, AES.MODE_CTR, counter=Counter.new(128, initial_value=ctr_high << 64 | start // 16)).decrypt(encrypted)
        pfs_off, pfs_size = struct.unpack_from('<QQ', fsh, 64)
        assert pfs_off + pfs_size <= len(payload)
        members = pfs_members(payload, pfs_off)
    finally:
        nsp.f.close()
    report = {'title_id': '01006530151F0000', 'source_nsp': str(NSP), 'exefs_members': [], 'nso': []}
    for name, payload in members.items():
        report['exefs_members'].append({'name': name, 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()})
        if payload[:4] != b'NSO0':
            continue
        safe_write(WORK / 'native/exefs', name, payload)
        flags = struct.unpack_from('<I', payload, 12)[0]
        segments = []
        image = bytearray()
        for i in range(3):
            fileoff, memoff, size = struct.unpack_from('<III', payload, 16 + i * 16)
            comp_size = struct.unpack_from('<I', payload, 96 + i * 4)[0]
            raw = payload[fileoff:fileoff + (comp_size if flags & 1 << i else size)]
            decoded = lz4.block.decompress(raw, uncompressed_size=size) if flags & 1 << i else raw
            assert len(decoded) == size
            digest = hashlib.sha256(decoded).digest()
            assert not flags & 1 << i + 3 or digest == payload[160 + i * 32:192 + i * 32]
            if len(image) < memoff + size:
                image.extend(bytes(memoff + size - len(image)))
            image[memoff:memoff + size] = decoded
            segments.append({'memory_offset': memoff, 'bytes': size, 'sha256': digest.hex()})
        safe_write(WORK / 'native', name + '.memory.bin', bytes(image))
        report['nso'].append({'name': name, 'build_id': payload[64:96].hex().upper(), 'segments': segments})
    (WORK / 'reports/exefs_identity.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    progress('已提取原版ExeFS至隔离分析目录，并校验全部NSO段哈希与Build ID；未修改可执行文件。继续追踪运行时字体和默认姓名。')
    donors = schemas()
    unknown = []
    for rel in RELS:
        env = UnityPy.load(str(WORK / 'baseline' / rel))
        objmap = {(obj.assets_file.name, obj.path_id): obj for obj in env.objects}
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            try:
                tree_for(obj, donors)
                continue
            except Exception:
                pass
            raw = obj.get_raw_data()
            script_file, script_id = struct.unpack_from('<iq', raw, 16)
            owner = obj.assets_file.name if not script_file else Path(obj.assets_file.externals[script_file - 1].name).name
            script_obj = objmap.get((owner, script_id))
            script = script_obj.read_typetree() if script_obj else {}
            found = []
            for off in range(28, len(raw) - 4, 4):
                size = struct.unpack_from('<I', raw, off)[0]
                if not 1 <= size <= 4096 or off + 4 + size > len(raw):
                    continue
                try:
                    value = raw[off + 4:off + 4 + size].decode('utf-8')
                except UnicodeDecodeError:
                    continue
                if value and all((ord(ch) >= 32 or ch in '\r\n\t' for ch in value)):
                    found.append({'offset': off, 'text': value})
            unknown.append({'bundle': rel, 'file': obj.assets_file.name, 'id': obj.path_id, 'class': script.get('m_ClassName'), 'bytes': len(raw), 'strings': found})
    (WORK / 'reports/unknown_component_strings.json').write_text(json.dumps(unknown, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'nso': [(r['name'], r['build_id']) for r in report['nso']], 'unknown': len(unknown), 'unknown_with_strings': sum((bool(r['strings']) for r in unknown))}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
