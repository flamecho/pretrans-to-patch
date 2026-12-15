"""Preserve accepted Adoration release; intake separate Captivation inputs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json
from pathlib import Path
import shutil
import subprocess
import zipfile
from continue_intake import W, SKILLS, ROOT, TITLE_ID, PATCH, DONOR, TZ, datetime, save, progress, file_sha
ARCHIVE = Path(_ptp_config.value('input_dac63dbdf7'))
OLD = W.parent / 'makai_adoration_ns_20261207'

def accept_previous():
    out = W.parents[1] / 'outputs/makai_adoration_ns'
    path = out / '用户验收记录_20261207.json'
    if path.exists():
        return
    delivered = json.loads((out / '交付核验_v1.1.0_r3.json').read_text('utf8'))
    installed = json.loads((out / 'Eden安装核验_v1.1.0_r3.json').read_text('utf8'))
    assert file_sha(Path(delivered['patch'])) == delivered['sha256']
    root = Path(installed['installed_path'])
    for r in installed['payloads']:
        assert file_sha(root / r['installed_relative_path']) == r['sha256']
    now = datetime.now(TZ).isoformat()
    acceptance = dict(user_statement='已验收 [NS-JP]魔界王子と魅惑のナイトメア ～魔性の口づけ～ 同样', interpretation='User accepts preceding Adoration v1.1.0 r3 and requests the same workflow for separate Captivation edition.', recorded_at=now, accepted_title=delivered['patch'], accepted_sha256=delivered['sha256'], installed_files_reverified=len(installed['payloads']), user_reported_accepted=True, agent_runtime_tested=False, accepted_release_and_installation_unchanged=True, cleanup_performed=False)
    save(path, acceptance)
    save(Path(delivered['durable_audit']) / path.name, acceptance)
    state = json.loads((OLD / 'project_state.json').read_text('utf8'))
    state.update(phase='user_accepted', user_reported_accepted=True, user_acceptance_record=str(path), updated_at=now, runtime_tested=False)
    save(OLD / 'project_state.json', state)
    progress('已记录上一作《甘美》r3用户验收，成品及Eden安装955文件哈希复核未变；本轮独立处理《魔性》，不清理或还原已验收成品。')

def main():
    accept_previous()
    assert ARCHIVE.is_file() and PATCH.is_file() and DONOR.is_file()
    deps = W / 'deps'
    if not deps.exists():
        shutil.copytree(OLD / 'deps', deps)
    import makai_adoration_unpack as unpacker
    import makai_captivation_extract as profile
    from _lib.advrun_csv import extract
    raw = W / 'source_container'
    assert not raw.exists(), 'Inspect prior source extraction before retry.'
    raw.mkdir()
    seven = Path(_ptp_config.value('input_4b50bd408f'))
    listing = subprocess.run([str(seven), 'l', '-slt', *(['-p' + __import__('os').environ['PRETRANS_ARCHIVE_PASSWORD']] if __import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD') else []), str(ARCHIVE)], capture_output=True, check=True)
    (W / 'rar_listing.log').write_bytes(listing.stdout)
    result = subprocess.run([str(seven), 'x', '-y', *(['-p' + __import__('os').environ['PRETRANS_ARCHIVE_PASSWORD']] if __import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD') else []), '-o' + str(raw), str(ARCHIVE), '*.nsp', '-r'], capture_output=True, check=True)
    (W / 'rar_extract.log').write_bytes(result.stdout)
    candidates = list(raw.rglob('*.nsp'))
    assert len(candidates) == 1, candidates
    source = candidates[0]
    assert '[0100E92025CF4000]' in source.name
    inputs = [dict(path=str(p), bytes=p.stat().st_size, sha256=file_sha(p)) for p in [source, PATCH, DONOR, ARCHIVE]]
    save(W / 'source_inputs.json', inputs)
    progress('本作RAR中的唯一NSP及译库/旧补丁身份已冻结，Title ID 0100E92025CF4000；开始按本版资源结构解包，不借用《甘美》的脚本或程序地址。')
    unpacker.unpack(source, Path(_ptp_config.value('input_e3b79319d6')), W / 'source', expected_title_id=TITLE_ID)
    extract(ROOT, W / 'source/romfs_index.json', W / 'extracted_japanese.txt', W / 'extraction_audit', title_id=TITLE_ID, title=profile.TITLE, defaults=profile.DEFAULTS, routes=profile.ROUTES, script_name=profile.SCRIPT_NAME, expected_counts=profile.EXPECTED_COUNTS)
    import contextlib, io, struct
    from Crypto.Cipher import AES
    from Crypto.Util import Counter
    nr = unpacker.nr
    sn = unpacker.sn
    entries = nr.pfs0(str(source))
    info = json.loads((W / 'source/romfs_index.json').read_text('utf8'))
    program = next((e for e in entries if e[0] == info['nca']))
    ticket = next((e for e in entries if e[0].endswith('.tik')), None)
    with source.open('rb') as f:
        if ticket:
            f.seek(ticket[1])
            tib = f.read(ticket[2])
        else:
            tib = None
    with contextlib.redirect_stdout(io.StringIO()):
        nca = nr.Nca(str(source), program[1], sn.load_keys(_ptp_config.value('input_e3b79319d6')), tib)
    try:
        sec = next((i for i, (a, b) in enumerate(nca.secs) if b > a and nca.hdr[1024 + i * 512 + 2] == 1))
        h = nca.hdr[1024 + sec * 512:1536 + sec * 512]
        start, end = nca.secs[sec]
        hi = int.from_bytes(h[320:328], 'little')

        def read(off, size):
            aligned = off & ~15
            pad = off - aligned
            c = AES.new(nca.key, AES.MODE_CTR, counter=Counter.new(128, initial_value=hi << 64 | start + aligned >> 4))
            nca.f.seek(program[1] + start + aligned)
            return c.decrypt(nca.f.read((pad + size + 15) // 16 * 16))[pad:pad + size]
        bs, layers = struct.unpack_from('<II', h, 40)
        assert layers == 2
        ho, hs, do, ds = struct.unpack_from('<4Q', h, 48)
        hashes = read(ho, hs)
        data = read(do, ds)
        import hashlib
        assert hashlib.sha256(hashes).digest() == h[8:40]
        for i in range(0, len(data), bs):
            assert hashlib.sha256(data[i:i + bs]).digest() == hashes[i // bs * 32:i // bs * 32 + 32]
        assert data[:4] == b'PFS0'
        n, ss = struct.unpack_from('<II', data, 4)
        base = 16 + n * 24 + ss
        strings = data[16 + n * 24:base]
        members = []
        for i in range(n):
            off, size, so, _ = struct.unpack_from('<QQII', data, 16 + i * 24)
            name = strings[so:strings.index(b'\x00', so)].decode()
            value = data[base + off:base + off + size]
            assert len(value) == size
            if name in {'main', 'main.npdm'}:
                p = W / 'source/exefs' / name
                p.parent.mkdir(exist_ok=True, parents=True)
                p.write_bytes(value)
            members.append(dict(name=name, bytes=size, sha256=hashlib.sha256(value).hexdigest()))
        save(W / 'exefs_intake.json', dict(section=sec, verified_hash_blocks=len(range(0, len(data), bs)), members=members))
    finally:
        nca.f.close()
    with zipfile.ZipFile(DONOR) as z:
        z.setpassword(__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
        assert z.testzip() is None
        db = W / 'db'
        db.mkdir()
        rows = []
        for inf in z.infolist():
            if inf.is_dir():
                continue
            name = Path(inf.filename).name
            dest = db / ('translation.sqlite' if name.lower().endswith(('.sqlite', '.db')) else name)
            assert not dest.exists()
            v = z.read(inf)
            dest.write_bytes(v)
            rows.append(dict(member=inf.filename, path=str(dest), bytes=len(v)))
        save(W / 'donor_archive.json', rows)
    save(W / 'project_state.json', dict(title=profile.TITLE, title_id=TITLE_ID, phase='intake_extracted', runtime_tested=False, font_scheme_requested='same as user-accepted Adoration v3 optical scheme, subject to actual resource identity and coverage', formal_patch_built=False))
    progress('本版1036份日文脚本、36852条正文/选项已重新提取；RomFS所选块及当前ExeFS哈希通过。继续原字体/界面、译库缺漏和姓名控制盘点。')
if __name__ == '__main__':
    main()
