"""Stage a versioned manual overlay; never install or overwrite a release."""
import _ptp_source_config_fdbd0264e7 as _ptp_config
from common import *
from copy import deepcopy
import shutil
import zipfile
NAME = 'TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.2.3_字库内存优化_待实机复测_20261207.zip'
STAGE = W / 'release_v023'
ZIP = W / NAME

def main():
    assert not STAGE.exists() and (not ZIP.exists()) and (not (RELEASES / NAME).exists())
    assert sha(BASE) == BASE_SHA
    built = json.loads((W / 'candidate_v023/build_report.json').read_text('utf8'))
    assert built['status'].startswith('PASS') and built['all_rgba_pixels_identical']
    STAGE.mkdir()
    oldmanifest = None
    with zipfile.ZipFile(BASE) as z:
        assert z.testzip() is None
        oldmanifest = json.loads(z.read('manifest.json'))
        for rel, digest in PAYLOAD.items():
            data = z.read(f'app/{TITLE}/{rel}')
            assert sha(data) == digest
            if rel == 'archive.psarc':
                data = (W / 'candidate_v023/archive.psarc').read_bytes()
            target = STAGE / 'app' / TITLE / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        for name in ['字体来源.json', '寒蝉全圆体许可.txt', '译库来源说明.txt', '源版本SFO.json', '原生模块双视图封装核验.json']:
            target = STAGE / '说明与许可' / name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(z.read('说明与许可/' + name))
    for source, name in [(DOC / 'v0.2.3_字库构建回读.json', '本次字库静态核验.json'), (DOC / 'v0.2.3_原生双通道依据.json', '原生格式依据.json'), (DOC / 'v0.2.3_实际字库像素对照.png', '字库对照_静态还原.png')]:
        shutil.copyfile(source, STAGE / '说明与许可' / name)
    instructions = f"{_ptp_config.value('text_data_1aa6fc1743')}"
    (STAGE / '使用说明.txt').write_text(instructions, 'utf8')
    old_entries = {i['path']: i for i in oldmanifest['files']}
    entries = []
    for path in sorted(STAGE.rglob('*')):
        if not path.is_file():
            continue
        rel = path.relative_to(STAGE).as_posix()
        runtime = rel.startswith('app/')
        item = dict(path=rel, size=path.stat().st_size, sha256=sha(path), runtime_payload=runtime)
        if runtime:
            previous = old_entries[rel]
            item.update(supported_original_sha256=previous['supported_original_sha256'], supported_previous_v022_sha256=previous['sha256'])
        entries.append(item)
    manifest = dict(game=oldmanifest['game'], title_id=TITLE, version='0.2.3', baseline_version='0.2.2', baseline_zip_sha256=BASE_SHA, platform='Native PSV / PCSG01048', deployment='manual_app_three_file_overlay', direct_update_baseline='v0.2.2 exact paired runtime hashes', runtime_whitelist=oldmanifest['runtime_whitelist'], revision_scope='Font texture storage only; native9 LA88 streamed resource', font_glyphs=14613, font_texture_bytes=33554432, only_runtime_file_changed_against_v022='archive.psarc', preserved_font_visuals_and_metrics=True, runtime_tested=False, game_installed=False, hardware_repatch_verified=False, save_error_fixed=False, peak_memory_measured=False, files=entries)
    save(STAGE / 'manifest.json', manifest)
    with zipfile.ZipFile(ZIP, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(STAGE.rglob('*')):
            if path.is_file():
                z.write(path, path.relative_to(STAGE).as_posix())
    record = dict(status='STAGED_PENDING_INDEPENDENT_FINAL_ZIP_VERIFICATION', stage_zip=str(ZIP), intended_release=str(RELEASES / NAME), bytes=ZIP.stat().st_size, sha256=sha(ZIP), runtime_tested=False, game_installed=False)
    save(W / 'package-staged.json', record)
    log('v0.2.3候选ZIP已暂存工作目录，完整三文件组合已锁定；正在独立回读最终ZIP、PSARC、外置流及全部字形，核验后才复制交付目录。')
    print(json.dumps(record, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
