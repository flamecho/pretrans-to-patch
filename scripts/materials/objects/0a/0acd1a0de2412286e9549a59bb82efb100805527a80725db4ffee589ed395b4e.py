"""Isolated font-only revision of the two accepted Makai r3 releases."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timezone, timedelta
from pathlib import Path
import hashlib, json, sys
W = Path(__file__).resolve().parent
ROOT = W.parents[1]
SKILL = Path(_ptp_config.value('input_9b526139b1'))
DEP = SKILL / 'dependencies/python'
sys.path[:0] = [str(ROOT / 'work/makai_temptation_ns_20261207/deps'), str(DEP / 'cp313-win_amd64'), str(DEP / 'py3-none-any'), str(SKILL / 'scripts')]
TZ = timezone(timedelta(hours=8))
SERIF = ROOT / 'work/makai_temptation_ns_20261207/final_font_data/Serif600.otf'
SERIF_SHA = 'df339b71f8775476a43798f508387e56bb041a0e44837bc230c10533cd25725a'
FORMAL = Path(_ptp_config.value('input_182c1c4242'))
SOURCE_LICENSE = Path(_ptp_config.value('input_329d7e70a0'))
KEYS = ['adoration', 'captivation']

def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def read(path):
    return json.loads(Path(path).read_text('utf8'))

def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf8')

def progress(text):
    now = datetime.now(TZ).isoformat(timespec='seconds')
    with Path(_ptp_config.value('input_be6fec7c53')).open('a', encoding='utf8') as f:
        f.write(f'\n- {now} NS《魔界王子 甘美/魔性》宋体修订：{text}\n')
    print(now, text, flush=True)

def config(key):
    assert key in KEYS
    old = ROOT / f'work/makai_{key}_ns_20261207'
    out = ROOT / f'outputs/makai_{key}_ns'
    frozen = W / key / 'baseline_accepted_state.json'
    state = read(frozen if frozen.exists() else old / 'project_state.json')
    accepted = read(out / '用户验收记录_20261207.json')
    assert accepted['user_reported_accepted'] and state['phase'] == 'user_accepted'
    installation = read(out / 'Eden安装核验_v1.1.0_r3.json')
    label = '甘美' if key == 'adoration' else '魔性'
    name = f'[NS-JP]魔界王子と魅惑のナイトメア ～{label}の口づけ～_v1.1.1_简体中文补丁_思源宋黑体_A_20261207'
    return dict(key=key, label=label, old_work=old, output=out, work=W / key, accepted_state=state, baseline=Path(state['final_patch']), baseline_sha256=state['final_patch_sha256'], title_id=state['title_id'], build_id=installation['build_id'], old_installation=installation, prefix=f"atmosphere/contents/{state['title_id']}/romfs/", package=out / (name + '.zip'), formal=FORMAL / (name + '.zip'), mod_name=f'Makai_{key.title()}_简体中文_v1.1.1_宋体A')

def verify_tree(root, rows):
    root = Path(root).resolve()
    assert root.is_dir() and (not root.is_symlink())
    actual = {p.relative_to(root).as_posix(): p for p in root.rglob('*') if p.is_file()}
    expected = {r['installed_relative_path']: r for r in rows}
    assert len(expected) == len(rows) and set(actual) == set(expected)
    for name, p in actual.items():
        assert not p.is_symlink() and root in p.resolve().parents, p
        r = expected[name]
        assert p.stat().st_size == r['bytes'] and file_sha(p) == r['sha256'], p
    return len(actual)
