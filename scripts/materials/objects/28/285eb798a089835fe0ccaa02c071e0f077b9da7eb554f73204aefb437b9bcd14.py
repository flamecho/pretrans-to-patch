"""Read product display version from this NSP's Control NCA, without launch."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import contextlib, hashlib, io, json, struct
from pathlib import Path
from continue_intake import W, save, progress
import nsp_plainromfs as nr
import switch_nca as sn
from Crypto.Cipher import AES

def main():
    source = Path(json.loads((W / 'source_inputs.json').read_text('utf8'))[0]['path'])
    entries = nr.pfs0(str(source))
    keys = sn.load_keys(_ptp_config.value('input_f6e04aae09'))
    ticket = next((e for e in entries if e[0].endswith('.tik')), None)
    with source.open('rb') as f:
        if ticket:
            f.seek(ticket[1])
            tik = f.read(ticket[2])
        else:
            tik = None
    found = []
    for name, offset, size in entries:
        if not name.endswith('.nca') or name.endswith('.cnmt.nca') or size > 100000000:
            continue
        with contextlib.redirect_stdout(io.StringIO()):
            nca = nr.Nca(str(source), offset, keys, tik)
        try:
            if nca.hdr[517] != 2:
                continue
            if not any(nca.rights):
                generation = max(nca.hdr[519], nca.gen - 1)
                area_key = bytes.fromhex(keys[f'key_area_key_application_{generation:02x}'])
                nca.key = AES.new(area_key, AES.MODE_ECB).decrypt(nca.hdr[800:816])
            levels = [struct.unpack_from('<QQI', nca.fsh, 24 + i * 24) for i in range(6)]
            view = nr.SecView(nca, levels[-1][0])
            header = view.read(0, 80)
            assert struct.unpack_from('<Q', header)[0] == 80, 'Wrong Control RomFS/key/section.'
            files, _ = nr.parse_romfs(view)
            member, off, n = next((r for r in files if r[0] == 'control.nacp'))
            data = view.read(off, n)
            assert len(data) == 16384
            block = 1 << levels[-1][2]
            verified = []
            for number in range(off // block, (off + n - 1) // block + 1):
                at = number * block
                value = view.read(at, min(block, levels[-1][1] - at))
                digest = hashlib.sha256(value + b'\x00' * (block - len(value))).digest()
                assert digest == nca.read(levels[-2][0] + 32 * number, 32)
                verified.append(number)
            found.append(dict(nca=name, title_id=f"{struct.unpack_from('<Q', nca.hdr, 528)[0]:016X}", product_display_version=data[12384:12400].split(b'\x00', 1)[0].decode(), verified_ivfc_blocks=verified, control_sha256=hashlib.sha256(data).hexdigest(), runtime_tested=False))
        finally:
            nca.f.close()
    assert len(found) == 1
    save(W / 'source_product_version.json', found[0])
    progress('已从本NSP的Control NCA核对实际显示版本：' + found[0]['product_display_version'] + '，不按旧补丁文件名猜测。')
    print(found[0])
if __name__ == '__main__':
    main()
