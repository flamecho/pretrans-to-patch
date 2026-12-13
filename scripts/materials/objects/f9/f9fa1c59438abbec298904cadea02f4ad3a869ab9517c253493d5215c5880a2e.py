"""Record bounded preview evidence and leave patch production approval-gated."""
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone, timedelta
import hashlib
import json
import shutil
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_7e596d5c1a'))
SHARED = Path(_ptp_config.value('input_a09926bcb9'))
PREVIEW = WORK / 'font_previews/proposal_v2'

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def main():
    REPORT.mkdir(parents=True, exist_ok=True)
    selected = json.loads((WORK / 'selected_members.json').read_text(encoding='utf-8'))
    for row in selected:
        source = WORK / row['path']
        assert source.stat().st_size == row['bytes'] and digest(source.read_bytes()) == row['sha256']
    manifest = json.loads((PREVIEW / 'preview_manifest.json').read_text(encoding='utf-8'))
    assert manifest['sample'] == '少女王子物語夢愛希望' and manifest['characters'] == 10
    assert manifest['approval'] == 'pending' and (not manifest['runtime_tested'])
    for face in manifest['fonts']:
        assert digest(Path(face['candidate_sample']).read_bytes()) == face['candidate_sample_sha256']
        assert digest(Path(face['source_font']).read_bytes()) == face['source_font_sha256']
        assert len(face['records']) == 20
    targets = [WORK / 'source_identity.json', WORK / 'original_font_inventory.json', WORK / 'preview_source_analysis.json', WORK / 'font_sources.json']
    targets += list(PREVIEW.glob('*'))
    copied = []
    for source in targets:
        relative = Path('字体预览_v2') / source.name if source.parent == PREVIEW else Path(source.name)
        dest = REPORT / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        raw = source.read_bytes()
        if dest.exists():
            assert dest.read_bytes() == raw, ('Do not overwrite prior stage evidence', str(dest))
        else:
            shutil.copyfile(source, dest)
        assert dest.read_bytes() == raw
        copied.append({'path': str(dest), 'bytes': len(raw), 'sha256': digest(raw)})
    title = json.loads((WORK / 'source_identity.json').read_text(encoding='utf-8'))
    counts = Counter((Path(row['member']).suffix.lower() for row in selected))
    state = {'stage': 'font_preview_pending_approval', 'title_id': title['title_id'], 'selected_members_verified': len(selected), 'selected_bytes': sum((row['bytes'] for row in selected)), 'selected_extension_counts': dict(counts), 'font_preview': str(REPORT / '字体预览_v2/三套字体_十字对比.png'), 'shared_fonts': str(SHARED), 'source_and_previous_release_preserved': True, 'new_patch_built': False, 'full_fonts_baked': False, 'cleanup_performed': False, 'runtime_tested': False, 'evidence': copied}
    (REPORT / '阶段状态_字体预览_v2.json').write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    note = _ptp_config.value('input_b334fa8461')
    (REPORT / '阶段报告_字体待确认.md').write_text(note, encoding='utf-8')
    timestamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    progress = f'- {timestamp}《忍び、恋うつつ NS》三套原字格十字对比v2已写入UF并独立解码核验，官方字体许可及来源已留存；选取的477项资源复验SHA256通过。预览与参数保存至{REPORT}。当前等待本作字体方案确认；未制作新版补丁、未烘焙完整字库、未清理，runtime_tested:false。\n'
    for path in (WORK / 'progress.md', Path(_ptp_config.value('input_126021232f'))):
        with path.open('a', encoding='utf-8') as handle:
            handle.write('\n' + progress)
    print(json.dumps({k: v for k, v in state.items() if k != 'evidence'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
