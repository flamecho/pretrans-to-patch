"""Create a versioned native Switch patch ZIP after audited CPK rebuilding."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
from pathlib import Path
import zipfile
from audit_final_layout import WORK, REPORT, read_json, save
from freeze_reviewed_layout import progress
from cpk_stream_repack import file_sha
OUT = Path(_ptp_config.value('input_5c04ff9d5c'))
RELEASE = OUT / '[NS-JP]猛獣使いと王子様 ～Flower ＆ Snow～_v1.0.1_简体中文补丁_寒蝉全圆_20261205.zip'
BASELINE = OUT / '[NS-JP]猛獣使いと王子様_v1.0.0_简体中文补丁_霞鹜文楷_20261124.zip'
TITLE_ID = '01001B900C0E2000'
BUILD_ID = 'E83B0905A8E9D80082186F2C2C5611BB00000000000000000000000000000000'
EXEFS_DIRECTORY = 'Mouju_zh_101_ChillRound'
FONT_DIR = WORK.parent / 'resources/fonts/MoujuFlowerSnow_candidates_20261205'
README = f"# 猛獣使いと王子様 ～Flower ＆ Snow～ 简体中文补丁 v1.0.1\n\n适用平台：Nintendo Switch 日版游戏本体 1.0.0（内部版本 0）。\nTitle ID：{TITLE_ID}\nBuild ID：{BUILD_ID}{_ptp_config.value('text_data_88b6b51830')}{EXEFS_DIRECTORY}{_ptp_config.value('text_data_ffae8f262c')}"

def main():
    assert file_sha(BASELINE) == '73507697f35121223cffd0083e7b5f1cbad6194da4aa809ffdc25555327a93fe'
    cpks = read_json(WORK / 'final/cpk_manifest.json')
    audit = read_json(REPORT / '最终资源独立排版核验.json')
    assert not audit['aggregate_BODY_over_three_before_WAIT']
    assert not any(audit['missing_glyphs'].values()) and (not any(audit['blank_required_glyphs'].values()))
    payloads = {}
    with zipfile.ZipFile(BASELINE) as old:
        for archive, row in cpks.items():
            path = WORK / 'final/cpk' / archive
            assert file_sha(path) == row['output_sha256']
            names = [name for name in old.namelist() if name.endswith('/' + archive)]
            assert len(names) == 1
            name, = names
            assert name == f'atmosphere/contents/{TITLE_ID}/romfs/CONTENTS/{archive}'
            payloads[name] = path
        baseline_license = old.read('LICENSE')
    payloads[f'atmosphere/exefs_patches/{EXEFS_DIRECTORY}/{BUILD_ID}.ips'] = WORK / 'final/system.ips'
    manifest = {'release': 'v1.0.1', 'game': '猛獣使いと王子様 ～Flower ＆ Snow～', 'platform': 'Nintendo Switch', 'title_id': TITLE_ID, 'game_version': '1.0.0', 'internal_version': 0, 'build_id': BUILD_ID, 'original_program_nca_sha256': '80e0e54378de4f8c9c3c6e84a4879460ce8631f06799849c548bded27a0ca7d9', 'baseline_patch': BASELINE.name, 'baseline_sha256': file_sha(BASELINE), 'payloads': {name: {'bytes': path.stat().st_size, 'sha256': file_sha(path)} for name, path in sorted(payloads.items())}, 'fonts': {name: {key: row[key] for key in ('spec', 'sha256', 'glyphs', 'stats', 'input_vu')} for name, row in read_json(WORK / 'final/font_report.json')['fonts'].items()}, 'runtime_tested': False}
    donors = read_json(REPORT / '文本结构与译库初查.json')['databases']
    font_sources = _ptp_config.value('text_mapping_92c38d89bc')
    build_report = _ptp_config.value('text_mapping_1b92d6276f')
    docs = {'README_安装说明.md': README.encode('utf-8'), 'PATCH_MANIFEST.json': (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode(), 'BUILD_REPORT.json': (json.dumps(build_report, ensure_ascii=False, indent=2) + '\n').encode(), 'FONT_SOURCES.json': (json.dumps(font_sources, ensure_ascii=False, indent=2) + '\n').encode(), 'licenses/ChillRound_LICENSE.txt': (FONT_DIR / 'ChillRound_LICENSE.txt').read_bytes(), 'licenses/translation_baseline_LICENSE.txt': baseline_license, 'licenses/translation_source_说明.txt': donors[0]['source_description']['说明.txt'].encode('utf-8')}
    docs['SHA256SUMS.txt'] = ''.join((f"{entry['sha256']}  {name}\n" for name, entry in manifest['payloads'].items())).encode()
    with zipfile.ZipFile(RELEASE, mode='x', compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as package:
        for name, path in sorted(payloads.items()):
            package.write(path, name)
            progress(f"新版ZIP已写入{name.rsplit('/', 1)[-1]}，继续完成封包。")
        for name, data in docs.items():
            package.writestr(name, data)
    save(WORK / 'final/release_identity.json', {'path': str(RELEASE), 'sha256': file_sha(RELEASE), 'bytes': RELEASE.stat().st_size, 'runtime_tested': False})
    progress('新版ZIP已另存，开始从ZIP取回资源进行最终独立核验；原v1.0.0保留。')
if __name__ == '__main__':
    main()
