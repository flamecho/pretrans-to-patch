"""Current package locked adapters for the wrap-only Shinobi follow-up."""
import _ptp_source_config_2acd589aad as _ptp_config
from pathlib import Path
import sys
BASE = Path(_ptp_config.value('input_0f7eaa055d'))
sys.path.insert(0, str(BASE))
from project import *
from verify_release_current import MemoryCpk, PREFIX
import zipfile
TASK = Path(__file__).resolve().parent
REPORT_DIR = ROOT / '解析报告/忍び恋うつつ_NS_保留原补丁字体_补译软换行_20261206'
BASELINE = Path(_ptp_config.value('input_419afdbbc2'))
BASELINE_SHA = '84c3e6fb298ba0947a78b4df8fe053ce1574afbbf1e975f1167777527a214c8b'
OUT = BASELINE.parent / '[NS-JP]忍び、恋うつつ_v1.1.1_保留原补丁字体_补译软换行_静态待验收_20261206.zip'

def save(name, value):
    return dump(name, value, TASK)

def record(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f'\n- {stamp}《忍び、恋うつつ NS》{message}\n'
    for path in (TASK / 'progress.md', REPORT_DIR / '进度.md', Path(_ptp_config.value('input_d5253cb5ad'))):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as handle:
            handle.write(line)
    print(message, flush=True)

def text_at(raw, field):
    kind, words, one, length = struct.unpack_from('<4I', raw, field)
    assert kind == 0 and one == 1 and (length == words * 4)
    payload = raw[field + 16:field + 16 + length]
    stop = payload.index(0)
    assert not any(payload[stop:])
    return payload[:stop].decode('utf-8')

def shift_for(raw, targets):
    ends, totals = ([], [])
    delta = 0
    for field, text in sorted(targets.items()):
        old_length = struct.unpack_from('<I', raw, field + 12)[0]
        new_length = len(text.encode('utf-8')) + 4 & ~3
        delta += new_length - old_length
        ends.append(field + 16 + old_length)
        totals.append(delta)

    def shift(position):
        index = bisect_right(ends, position) - 1
        return position + (totals[index] if index >= 0 else 0)
    return shift

def load_baseline():
    assert sha(BASELINE.read_bytes()) == BASELINE_SHA
    with zipfile.ZipFile(BASELINE) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read('PATCH_MANIFEST.json'))
        blobs = {}
        for payload in manifest['payloads']:
            raw = archive.read(payload['path'])
            assert sha(raw) == payload['sha256']
            if payload['path'].endswith('.cpk'):
                blobs[Path(payload['path']).name] = raw
    return (manifest, blobs)
