"""Isolated manual overlay checks and durable verified release records."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from context import *
import shutil

def main():
    verification = json.loads((TASK / 'final_zip_verification.json').read_text('utf-8'))
    assert verification['status'] == 'PASS' and verification['archive_sha256'] == sha(OUT.read_bytes())
    isolated = TASK / 'manual_overlay_check'
    assert not isolated.exists()
    paths = verification['runtime_files']
    baseline, copied, restored = ({}, {}, {})
    with zipfile.ZipFile(TEXT_SOURCE) as source, zipfile.ZipFile(OUT) as final:
        for name in paths:
            target = isolated / 'sdcard' / name
            backup = isolated / 'backup' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            backup.parent.mkdir(parents=True, exist_ok=True)
            raw = source.read(name)
            target.write_bytes(raw)
            backup.write_bytes(raw)
            baseline[name] = sha(raw)
        for name in paths:
            target = isolated / 'sdcard' / name
            target.write_bytes(final.read(name))
            copied[name] = sha(target.read_bytes())
        expected = {row['path']: row['sha256'] for row in json.loads(final.read('PATCH_MANIFEST.json'))['payloads']}
        assert copied == expected
        for name in paths:
            target = isolated / 'sdcard' / name
            shutil.copyfile(isolated / 'backup' / name, target)
            restored[name] = sha(target.read_bytes())
        assert restored == baseline
        assert all((sha((isolated / 'backup' / name).read_bytes()) == baseline[name] for name in paths))
    overlay = dict(status='PASS', baseline=baseline, installed=copied, restored=restored, backup_retained=True, test_directory=str(isolated), live_game_modified=False, runtime_tested=False)
    save('manual_overlay_verification.json', overlay)
    dump('隔离手工覆盖及恢复验证.json', overlay, REPORT_DIR)
    native = json.loads((TASK / 'native_font_verification.json').read_text('utf-8'))
    summary = json.loads((TASK / 'planner_summary.json').read_text('utf-8'))
    result = dict(archive=str(OUT), bytes=OUT.stat().st_size, sha256=sha(OUT.read_bytes()), version='1.1.3', static_verification='PASS', overlay_verification='PASS', runtime_tested=False, translated_text_source=str(TEXT_SOURCE), translated_text_source_sha256=TEXT_SOURCE_SHA, font_outline_sha256=FONT_SHA, report_directory=str(REPORT_DIR), previews=native['previews'], cleanup_performed=False, prior_outputs_preserved=True)
    save('release_final.json', result)
    dump('交付记录.json', result, REPORT_DIR)
    sidecar = OUT.with_name(OUT.stem + '_交付记录.json')
    assert not sidecar.exists()
    sidecar.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = f"# 忍び、恋うつつ NS v1.1.3 交付核验\n\n补丁：{OUT}\n\n文件大小：{result['bytes']} 字节。SHA-256：{result['sha256']}。\n\n本轮按用户“继续”完成同源中文字体全量重新栅格化，并保留已确认的白色笔画和黑色描边粗细。全部实际选用非空白字形从同一源TTF生成，三套字库各{len(json.loads((TASK / 'required_characters.json').read_text('utf-8')))}{_ptp_config.value('text_data_4e808eb9c8')}{summary['changed_variants']}个显示分支、{summary['changed_fields']}个字段、{summary['changed_files']}{_ptp_config.value('text_data_12ed14a37e')}{summary['maximums']['width']}{_ptp_config.value('text_data_616edb25f9')}"
    (REPORT_DIR / '交付说明与限制.md').write_text(report, encoding='utf-8')
    record(_ptp_config.value('text_data_eeb8057bb7'))
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
