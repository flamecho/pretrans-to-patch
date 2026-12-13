"""Repack the three native override archives; retain all other packed data."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from audit_final_layout import WORK, REPORT, read_json, save
from freeze_reviewed_layout import progress
from cpk_stream_repack import repack, file_sha

def replacements(archive):
    root = WORK / 'final/members' / archive
    result = {path.relative_to(root).as_posix(): path for path in root.rglob('*') if path.is_file()}
    if archive == 'SYSTEM.cpk':
        assert not result
        result = {'window/font/' + path.name: path for path in (WORK / 'final/fonts').glob('*.ffu')}
        assert len(result) == 3
    return result

def main():
    audit = read_json(REPORT / '最终资源独立排版核验.json')
    assert not audit['aggregate_BODY_over_three_before_WAIT']
    assert not audit['punctuation_line_start_candidates']
    fonts = read_json(WORK / 'final/font_report.json')
    for name, entry in fonts['fonts'].items():
        retained = {row['char'] for row in entry['dormant_retained_originals']}
        assert not set(audit['required_characters']) & retained, name
    directory = WORK / 'final/cpk'
    directory.mkdir(exist_ok=False)
    reports = {}
    for archive in ('GAME_01.cpk', 'GAME_02.cpk', 'SYSTEM.cpk'):
        paths = replacements(archive)
        report = repack(WORK / 'baseline' / archive, directory / archive, paths)
        reports[archive] = {**report, 'source_sha256': file_sha(WORK / 'baseline' / archive), 'replacement_members': {member: file_sha(path) for member, path in sorted(paths.items())}}
        save(REPORT / 'CPK重建与未改成员核验.json', reports)
        progress(f"{archive}已封装并重开核验：替换{report['updated']}成员，其余{report['unchanged_packed_members']}成员的原压缩字节保持一致。")
    save(WORK / 'final/cpk_manifest.json', reports)
if __name__ == '__main__':
    main()
