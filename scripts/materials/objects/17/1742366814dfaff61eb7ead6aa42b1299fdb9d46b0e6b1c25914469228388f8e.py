"""Resume approved Makai Adoration work; read-only native/UI investigation."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter
import contextlib
from datetime import datetime, timezone, timedelta
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import sys
import zipfile
W = Path(__file__).resolve().parent
SKILLS = Path(_ptp_config.value('input_c2f07e9251'))
sys.path[:0] = [str(W / 'deps'), str(SKILLS / 'pretrans-to-patch/dependencies/python/cp313-win_amd64'), str(SKILLS / 'pretrans-to-patch/dependencies/python/py3-none-any'), str(SKILLS / 'vn-custom-bytecode-text/scripts')]
from Crypto.Cipher import AES
from Crypto.Util import Counter as CryptoCounter
import nsp_plainromfs as nr
import switch_nca as sn
TZ = timezone(timedelta(hours=8))
ROOT = W / 'source/romfs'
PREFIX = 'atmosphere/contents/0100050025CF6000/romfs/'
INPUTS = json.loads((W / 'source_inputs.json').read_text('utf-8'))
SOURCE = Path(INPUTS[0]['path'])
PATCH = Path(INPUTS[1]['path'])

def sha(data):
    return hashlib.sha256(data).hexdigest()

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def progress(message):
    now = datetime.now(TZ).isoformat(timespec='seconds')
    with Path(_ptp_config.value('input_f9d8072444')).open('a', encoding='utf-8') as f:
        f.write(f'\n- {now} NS《魔界王子 甘美の口づけ》{message}\n')
    print(now, message, flush=True)

def approve():
    path = W / 'font_approval_v3.json'
    if path.exists():
        return
    state = json.loads((W / 'project_state.json').read_text('utf-8'))
    evidence = [Path(x) for x in state['previews']] + [W / 'font_preview_audit_v3.json']
    data = dict(user_response='可以', approved_at=datetime.now(TZ).isoformat(), version='v3', mapping=state['proposed_weight_mapping'], evidence=[dict(path=str(p), sha256=sha(p.read_bytes())) for p in evidence], approval_scope='font scheme and continuation of patch build; not final acceptance or cleanup')
    save(path, data)
    state.update(phase='approved_font_supplement_and_layout', font_confirmation_pending=False, approved_candidate='v3', updated_at=data['approved_at'])
    state['remaining'] = state['remaining'][1:]
    save(W / 'project_state.json', state)
    progress('用户确认v3字体方案；已锁定两份预览及审计哈希、五组光学字重。继续全界面补译与原生排版核对，尚非最终验收，未清理或启动游戏。')

def exefs():
    dest = W / 'source/exefs/main'
    if dest.exists():
        print('Use retained ExeFS', len(dest.read_bytes()), flush=True)
        return
    ents = nr.pfs0(str(SOURCE))
    content = next((x for x in ents if x[0] == 'be8b7f738387c1a1ec4b2f39493bcb5d.nca'))
    ticket = next((x for x in ents if x[0].endswith('.tik')), None)
    with SOURCE.open('rb') as f:
        if ticket:
            f.seek(ticket[1])
            tib = f.read(ticket[2])
        else:
            tib = None
    with contextlib.redirect_stdout(io.StringIO()):
        nca = nr.Nca(str(SOURCE), content[1], sn.load_keys(_ptp_config.value('input_fda1c5183b')), tib)
    try:
        sec = 0
        h = nca.hdr[1024:1536]
        start, end = nca.secs[sec]
        hi = int.from_bytes(h[320:328], 'little')

        def read(off, size):
            aligned = off & ~15
            pad = off - aligned
            cipher = AES.new(nca.key, AES.MODE_CTR, counter=CryptoCounter.new(128, initial_value=hi << 64 | start + aligned >> 4))
            nca.f.seek(nca.off + start + aligned)
            return cipher.decrypt(nca.f.read((size + pad + 15) // 16 * 16))[pad:pad + size]
        block_size, layers = struct.unpack_from('<II', h, 40)
        regions = [struct.unpack_from('<QQ', h, 48 + i * 16) for i in range(layers)]
        assert layers == 2 and h[3] == 2, (layers, h[3])
        hash_off, hash_size = regions[0]
        data_off, data_size = regions[1]
        hashes = read(hash_off, hash_size)
        assert sha(hashes) == h[8:40].hex(), 'ExeFS root hash mismatch'
        data = read(data_off, data_size)
        for i in range(0, len(data), block_size):
            assert hashlib.sha256(data[i:i + block_size]).digest() == hashes[i // block_size * 32:i // block_size * 32 + 32], i
        assert data[:4] == b'PFS0'
        n, ss = struct.unpack_from('<II', data, 4)
        base = 16 + n * 24 + ss
        st = data[16 + n * 24:base]
        rows = []
        for i in range(n):
            off, size, so, _ = struct.unpack_from('<QQII', data, 16 + i * 24)
            name = st[so:st.index(b'\x00', so)].decode()
            raw = data[base + off:base + off + size]
            assert len(raw) == size and name == Path(name).name
            if name in {'main', 'main.npdm'}:
                p = W / 'source/exefs' / name
                p.parent.mkdir(parents=True, exist_ok=True)
                assert not p.exists()
                p.write_bytes(raw)
            rows.append(dict(name=name, bytes=size, sha256=sha(raw), exported=name in {'main', 'main.npdm'}))
        save(W / 'exefs_intake.json', dict(section=sec, hierarchical_sha256_blocks=len(range(0, len(data), block_size)), hashes_verified=True, members=rows))
        print('ExeFS', json.dumps(rows, ensure_ascii=False), flush=True)
    finally:
        nca.f.close()

def analyze():
    inv = json.loads((W / 'original_font_and_ui_inventory.json').read_text('utf-8'))
    ui = []
    for x in inv['texts']:
        ui.append({k: x.get(k) for k in ['member', 'path_id', 'game_object_name', 'text', 'font_data', 'rect_transform']})
    save(W / 'ui_text_review.json', ui)
    print('UI text', json.dumps(ui, ensure_ascii=False, indent=2))
    with zipfile.ZipFile(PATCH) as z:
        print('OLD PATCH', len(z.namelist()), sum((x.file_size for x in z.infolist())), z.namelist()[:18])
        metadata = ROOT / 'Data/Managed/Metadata/global-metadata.dat'
        raw = metadata.read_bytes()
        old = z.read(PREFIX + 'Data/Managed/Metadata/global-metadata.dat')
        print('METADATA', raw[:64].hex(), len(raw), len(old))
        offset, size, pool, ps = struct.unpack_from('<4I', raw, 8)
        rows = []
        for i in range(size // 8):
            length, pos = struct.unpack_from('<II', raw, offset + i * 8)
            s = raw[pool + pos:pool + pos + length].decode('utf-8')
            if re.search('[\u3040-ヿ㐀-鿿]', s):
                olen, opos = struct.unpack_from('<II', old, struct.unpack_from('<I', old, 8)[0] + i * 8)
                opool = struct.unpack_from('<I', old, 16)[0]
                cur = old[opool + opos:opool + opos + olen].decode('utf-8')
                rows.append(dict(index=i, source=s, current=cur))
        save(W / 'metadata_japanese_candidates.json', rows)
        print('NATIVE LITERALS', json.dumps(rows, ensure_ascii=False, indent=2))
        for name in ['Data/StreamingAssets/localize.csv', 'Data/StreamingAssets/localize_name.csv', 'Data/StreamingAssets/album_data.csv']:
            print('RESOURCE', name, (ROOT / name).read_text('utf-8-sig')[:12000])
            if PREFIX + name in z.namelist():
                print('CURRENT', z.read(PREFIX + name).decode('utf-8-sig')[:12000])
if __name__ == '__main__':
    approve()
    exefs()
    analyze()
